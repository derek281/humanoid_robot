cleae// PC microphone node (WinDevPC / WSLg).
//
// Captures the Windows PC microphone that WSLg exposes through PulseAudio
// (source "RDPSource") with a dedicated, PID-owned `parec` child process and
// publishes fixed-size PCM16 frames as humanoid_audio_msgs/msg/AudioFrame on
// /pc_microphone/audio/asr.
//
// Independent of the XVF3800 microphone-array nodes and topics.

#include <fcntl.h>
#include <poll.h>
#include <signal.h>
#include <sys/prctl.h>
#include <sys/types.h>
#include <sys/wait.h>
#include <unistd.h>

#include <algorithm>
#include <array>
#include <atomic>
#include <cerrno>
#include <chrono>
#include <cstdint>
#include <cstring>
#include <memory>
#include <stdexcept>
#include <string>
#include <thread>
#include <vector>

#include "rclcpp/rclcpp.hpp"
#include "humanoid_audio_msgs/msg/audio_frame.hpp"

using humanoid_audio_msgs::msg::AudioFrame;
using namespace std::chrono_literals;


namespace
{

// Upper bound on how long any blocking wait in the capture thread lasts
// before it re-checks the stop flag and rclcpp::ok().
constexpr int kPollSliceMs = 200;

// Grace period between SIGTERM and SIGKILL for the owned parec child.
constexpr auto kTerminateGracePeriod = 1000ms;

constexpr size_t kReadChunkBytes = 4096;


pid_t waitpid_retry(pid_t pid, int * status, int options)
{
  pid_t result;
  do {
    result = waitpid(pid, status, options);
  } while (result < 0 && errno == EINTR);
  return result;
}


std::string describe_exit_status(int status)
{
  if (WIFEXITED(status)) {
    const int code = WEXITSTATUS(status);
    std::string text = "exited with status " + std::to_string(code);
    if (code == 127) {
      text += " (could not exec parec)";
    }
    return text;
  }
  if (WIFSIGNALED(status)) {
    const int sig = WTERMSIG(status);
    return "terminated by signal " + std::to_string(sig) +
           " (" + std::string(strsignal(sig)) + ")";
  }
  return "ended with raw status " + std::to_string(status);
}

}  // namespace


class PcMicrophoneNode : public rclcpp::Node
{
public:
  PcMicrophoneNode()
  : Node("pc_microphone_node")
  {
    source_device_ = declare_parameter<std::string>("source_device", "RDPSource");
    sample_rate_ = declare_parameter<int>("sample_rate", 16000);
    channels_ = declare_parameter<int>("channels", 1);
    samples_per_frame_ = declare_parameter<int>("samples_per_frame", 320);
    encoding_ = declare_parameter<std::string>("encoding", "S16_LE");
    frame_id_ = declare_parameter<std::string>("frame_id", "pc_microphone");
    output_topic_ = declare_parameter<std::string>("output_topic", "/pc_microphone/audio/asr");
    reconnect_delay_ms_ = declare_parameter<int>("reconnect_delay_ms", 1000);
    // Restart parec if it stays alive but delivers no audio for this long.
    // 0 disables the watchdog.
    stall_timeout_ms_ = declare_parameter<int>("stall_timeout_ms", 3000);

    validate_parameters();

    frame_bytes_ =
      static_cast<size_t>(samples_per_frame_) *
      static_cast<size_t>(channels_) *
      sizeof(int16_t);

    publisher_ = create_publisher<AudioFrame>(output_topic_, rclcpp::SensorDataQoS());

    // Self-pipe used to wake the capture thread out of poll() on shutdown.
    int wake_fds[2];
    if (pipe2(wake_fds, O_CLOEXEC | O_NONBLOCK) != 0) {
      throw std::runtime_error(
              std::string("pipe2() for wake pipe failed: ") + std::strerror(errno));
    }
    wake_read_fd_ = wake_fds[0];
    wake_write_fd_ = wake_fds[1];

    const double frame_rate_hz =
      static_cast<double>(sample_rate_) / static_cast<double>(samples_per_frame_);

    RCLCPP_INFO(get_logger(), "========================================");
    RCLCPP_INFO(get_logger(), "PC microphone node started");
    RCLCPP_INFO(get_logger(), "  source device     : %s (PulseAudio, via parec)",
      source_device_.c_str());
    RCLCPP_INFO(get_logger(), "  output topic      : %s (SensorDataQoS)",
      publisher_->get_topic_name());
    RCLCPP_INFO(get_logger(), "  sample rate       : %d Hz", sample_rate_);
    RCLCPP_INFO(get_logger(), "  channels          : %d", channels_);
    RCLCPP_INFO(get_logger(), "  encoding          : %s", encoding_.c_str());
    RCLCPP_INFO(get_logger(), "  samples/frame     : %d", samples_per_frame_);
    RCLCPP_INFO(get_logger(), "  bytes/frame       : %zu", frame_bytes_);
    RCLCPP_INFO(get_logger(), "  expected rate     : %.1f Hz (%.1f ms/frame)",
      frame_rate_hz, 1000.0 / frame_rate_hz);
    RCLCPP_INFO(get_logger(), "  reconnect delay   : %d ms", reconnect_delay_ms_);
    RCLCPP_INFO(get_logger(), "  stall timeout     : %d ms%s", stall_timeout_ms_,
      stall_timeout_ms_ == 0 ? " (disabled)" : "");
    RCLCPP_INFO(get_logger(), "========================================");

    running_.store(true);
    capture_thread_ = std::thread(&PcMicrophoneNode::capture_loop, this);
  }

  ~PcMicrophoneNode() override
  {
    // 1. Signal the capture loop to stop and wake it out of poll().
    running_.store(false);
    wake_capture_thread();

    // 2-4. The capture thread exclusively owns the pipe and the parec child;
    // on exit it closes the pipe, terminates and reaps that exact PID.
    // 5. Join it before any member it touches is destroyed.
    if (capture_thread_.joinable()) {
      capture_thread_.join();
    }

    // Defensive: nothing should be left, but the thread is gone so this is
    // race-free.
    stop_capture_process();

    if (wake_read_fd_ >= 0) {
      close(wake_read_fd_);
    }
    if (wake_write_fd_ >= 0) {
      close(wake_write_fd_);
    }

    RCLCPP_INFO(get_logger(), "PC microphone node stopped (%llu frames published)",
      static_cast<unsigned long long>(frames_published_.load()));
  }

private:
  void validate_parameters()
  {
    auto fail = [](const std::string & what) {
        throw std::invalid_argument("invalid parameter: " + what);
      };

    if (source_device_.empty()) {
      fail("source_device must not be empty");
    }
    if (sample_rate_ < 8000 || sample_rate_ > 192000) {
      fail("sample_rate must be in [8000, 192000], got " + std::to_string(sample_rate_));
    }
    if (channels_ != 1) {
      fail("channels must be 1 (mono STT stream), got " + std::to_string(channels_));
    }
    if (samples_per_frame_ <= 0 || samples_per_frame_ > sample_rate_) {
      fail("samples_per_frame must be in [1, sample_rate], got " +
        std::to_string(samples_per_frame_));
    }
    if (encoding_ != "S16_LE") {
      fail("encoding must be \"S16_LE\" (parec --format=s16le), got \"" + encoding_ + "\"");
    }
    if (frame_id_.empty()) {
      fail("frame_id must not be empty");
    }
    if (output_topic_.empty()) {
      fail("output_topic must not be empty");
    }
    if (reconnect_delay_ms_ < 100 || reconnect_delay_ms_ > 60000) {
      fail("reconnect_delay_ms must be in [100, 60000], got " +
        std::to_string(reconnect_delay_ms_));
    }
    if (stall_timeout_ms_ != 0 && (stall_timeout_ms_ < 500 || stall_timeout_ms_ > 600000)) {
      fail("stall_timeout_ms must be 0 (disabled) or in [500, 600000], got " +
        std::to_string(stall_timeout_ms_));
    }

    if (sample_rate_ != 16000 || samples_per_frame_ != 320) {
      RCLCPP_WARN(get_logger(),
        "Format %d Hz / %d samples per frame differs from the STT contract "
        "(16000 Hz / 320 samples)", sample_rate_, samples_per_frame_);
    }
  }

  bool keep_running() const
  {
    return running_.load() && rclcpp::ok();
  }

  void wake_capture_thread()
  {
    if (wake_write_fd_ >= 0) {
      const char byte = 1;
      // Non-blocking; if the pipe is already full the thread is already woken.
      [[maybe_unused]] const ssize_t ignored = write(wake_write_fd_, &byte, 1);
    }
  }

  // Sleeps up to `delay_ms`, returning early if a stop is requested.
  void wait_for_stop(int delay_ms)
  {
    const auto deadline = std::chrono::steady_clock::now() + std::chrono::milliseconds(delay_ms);

    while (keep_running()) {
      const auto remaining = std::chrono::duration_cast<std::chrono::milliseconds>(
        deadline - std::chrono::steady_clock::now()).count();
      if (remaining <= 0) {
        return;
      }

      pollfd wake{wake_read_fd_, POLLIN, 0};
      const int timeout = static_cast<int>(std::min<int64_t>(remaining, kPollSliceMs));
      if (poll(&wake, 1, timeout) > 0) {
        return;
      }
    }
  }

  bool start_capture_process()
  {
    // Build argv before fork(): in a multi-threaded process the child may only
    // call async-signal-safe functions, so no allocation after fork().
    std::string device_arg = "--device=" + source_device_;
    std::string format_arg = "--format=s16le";
    std::string rate_arg = "--rate=" + std::to_string(sample_rate_);
    std::string channels_arg = "--channels=" + std::to_string(channels_);
    std::string program = "parec";

    std::array<char *, 6> argv = {
      program.data(),
      device_arg.data(),
      format_arg.data(),
      rate_arg.data(),
      channels_arg.data(),
      nullptr,
    };

    int pipe_fds[2];
    if (pipe2(pipe_fds, O_CLOEXEC) != 0) {
      RCLCPP_ERROR(get_logger(), "pipe2() failed: %s", std::strerror(errno));
      return false;
    }

    const pid_t parent_pid = getpid();
    const pid_t pid = fork();

    if (pid < 0) {
      RCLCPP_ERROR(get_logger(), "fork() failed: %s", std::strerror(errno));
      close(pipe_fds[0]);
      close(pipe_fds[1]);
      return false;
    }

    if (pid == 0) {
      // ---- child: async-signal-safe calls only ----

      // Own process group: a terminal Ctrl+C reaches only the node, which then
      // stops this child itself (no race with a parallel SIGINT to parec).
      setpgid(0, 0);

      // If the node dies without cleanup (e.g. SIGKILL), take parec with it.
      prctl(PR_SET_PDEATHSIG, SIGTERM);
      if (getppid() != parent_pid) {
        _exit(1);
      }

      sigset_t empty_mask;
      sigemptyset(&empty_mask);
      sigprocmask(SIG_SETMASK, &empty_mask, nullptr);
      signal(SIGPIPE, SIG_DFL);

      const int null_fd = open("/dev/null", O_RDONLY);
      if (null_fd >= 0) {
        dup2(null_fd, STDIN_FILENO);
      }

      if (dup2(pipe_fds[1], STDOUT_FILENO) < 0) {
        _exit(126);
      }

      // Do not leak the node's descriptors (DDS sockets, etc.) into parec.
      close_range(3, ~0U, 0);

      execvp(argv[0], argv.data());
      _exit(127);
    }

    // ---- parent ----
    close(pipe_fds[1]);

    capture_pid_ = pid;
    capture_fd_ = pipe_fds[0];

    RCLCPP_INFO(get_logger(), "parec capture started: pid=%d (%s %s %s %s %s)",
      static_cast<int>(pid), argv[0], argv[1], argv[2], argv[3], argv[4]);

    return true;
  }

  // Closes the owned pipe and terminates/reaps the owned parec child.
  // Returns a description of how the child ended (empty if there was none).
  std::string stop_capture_process()
  {
    if (capture_fd_ >= 0) {
      close(capture_fd_);
      capture_fd_ = -1;
    }

    if (capture_pid_ <= 0) {
      return "";
    }

    // The PID cannot be recycled until we reap it, so signalling it only ever
    // reaches our own child.
    const pid_t pid = capture_pid_;
    capture_pid_ = -1;

    int status = 0;
    pid_t result = waitpid_retry(pid, &status, WNOHANG);

    if (result == 0) {
      kill(pid, SIGTERM);

      const auto deadline = std::chrono::steady_clock::now() + kTerminateGracePeriod;
      while (result == 0 && std::chrono::steady_clock::now() < deadline) {
        std::this_thread::sleep_for(20ms);
        result = waitpid_retry(pid, &status, WNOHANG);
      }

      if (result == 0) {
        RCLCPP_WARN(get_logger(), "parec pid=%d ignored SIGTERM; sending SIGKILL",
          static_cast<int>(pid));
        kill(pid, SIGKILL);
        result = waitpid_retry(pid, &status, 0);
      }
    }

    if (result < 0) {
      return std::string("waitpid() failed: ") + std::strerror(errno);
    }

    return "parec pid=" + std::to_string(pid) + " " + describe_exit_status(status);
  }

  // Reads PCM from the running parec child and publishes complete frames.
  // Returns when the stream ends, fails, stalls, or a stop is requested;
  // the return value is the reason.
  std::string pump_capture_stream()
  {
    std::vector<uint8_t> pending;
    pending.reserve(frame_bytes_ + kReadChunkBytes);

    std::array<uint8_t, kReadChunkBytes> chunk{};
    auto last_data_time = std::chrono::steady_clock::now();
    bool first_frame_logged = false;

    while (keep_running()) {
      std::array<pollfd, 2> fds = {{
        {capture_fd_, POLLIN, 0},
        {wake_read_fd_, POLLIN, 0},
      }};

      const int ready = poll(fds.data(), fds.size(), kPollSliceMs);

      if (ready < 0) {
        if (errno == EINTR) {
          continue;
        }
        return std::string("poll() failed: ") + std::strerror(errno);
      }

      if (fds[1].revents != 0) {
        break;  // stop requested
      }

      if (ready == 0) {
        if (stall_timeout_ms_ > 0) {
          const auto silent_ms = std::chrono::duration_cast<std::chrono::milliseconds>(
            std::chrono::steady_clock::now() - last_data_time).count();
          if (silent_ms >= stall_timeout_ms_) {
            return "no audio data from parec for " + std::to_string(silent_ms) + " ms";
          }
        }
        continue;
      }

      if (fds[0].revents & POLLNVAL) {
        return "capture pipe descriptor became invalid";
      }

      if ((fds[0].revents & (POLLIN | POLLHUP | POLLERR)) == 0) {
        continue;
      }

      const ssize_t count = read(capture_fd_, chunk.data(), chunk.size());

      if (count < 0) {
        if (errno == EINTR || errno == EAGAIN) {
          continue;
        }
        return std::string("read() failed: ") + std::strerror(errno);
      }

      if (count == 0) {
        return "parec stream closed (EOF)";
      }

      last_data_time = std::chrono::steady_clock::now();

      // parec delivers arbitrary-sized chunks; assemble exact frames and keep
      // any remainder for the next read.
      pending.insert(pending.end(), chunk.begin(), chunk.begin() + count);

      size_t offset = 0;
      while (pending.size() - offset >= frame_bytes_) {
        publish_frame(pending.data() + offset);
        offset += frame_bytes_;

        if (!first_frame_logged) {
          first_frame_logged = true;
          RCLCPP_INFO(get_logger(), "Publishing PC microphone audio on %s",
            publisher_->get_topic_name());
        }
      }

      if (offset > 0) {
        pending.erase(pending.begin(), pending.begin() + static_cast<std::ptrdiff_t>(offset));
      }
    }

    // A trailing partial frame is dropped: it is never published short and
    // never spliced onto data from a later parec instance.
    return "stop requested";
  }

  void publish_frame(const uint8_t * frame_data)
  {
    AudioFrame msg;
    msg.header.stamp = now();
    msg.header.frame_id = frame_id_;
    msg.sample_rate = static_cast<uint32_t>(sample_rate_);
    msg.channels = static_cast<uint16_t>(channels_);
    msg.samples_per_channel = static_cast<uint32_t>(samples_per_frame_);
    msg.encoding = encoding_;
    msg.data.assign(frame_data, frame_data + frame_bytes_);

    try {
      publisher_->publish(msg);
      frames_published_.fetch_add(1);
    } catch (const std::exception & e) {
      // Can happen while the context is shutting down; never let it escape
      // the capture thread.
      if (keep_running()) {
        RCLCPP_WARN_THROTTLE(get_logger(), *get_clock(), 5000,
          "Failed to publish audio frame: %s", e.what());
      }
    }
  }

  void capture_loop()
  {
    while (keep_running()) {
      if (!start_capture_process()) {
        RCLCPP_WARN(get_logger(), "Could not start parec; retrying in %d ms",
          reconnect_delay_ms_);
        wait_for_stop(reconnect_delay_ms_);
        continue;
      }

      const std::string reason = pump_capture_stream();
      const std::string child_status = stop_capture_process();

      if (!keep_running()) {
        RCLCPP_INFO(get_logger(), "PC microphone capture stopped: %s",
          child_status.c_str());
        break;
      }

      RCLCPP_WARN(get_logger(),
        "PC microphone capture disconnected: %s; %s. Restarting parec in %d ms",
        reason.c_str(), child_status.c_str(), reconnect_delay_ms_);

      wait_for_stop(reconnect_delay_ms_);
    }

    // Never leave a child behind when the loop exits.
    stop_capture_process();
  }

  std::string source_device_;
  std::string encoding_;
  std::string frame_id_;
  std::string output_topic_;

  int sample_rate_{16000};
  int channels_{1};
  int samples_per_frame_{320};
  int reconnect_delay_ms_{1000};
  int stall_timeout_ms_{3000};

  size_t frame_bytes_{640};

  std::atomic<bool> running_{false};
  std::atomic<uint64_t> frames_published_{0};

  std::thread capture_thread_;

  int wake_read_fd_{-1};
  int wake_write_fd_{-1};

  // Owned exclusively by the capture thread while it runs.
  pid_t capture_pid_{-1};
  int capture_fd_{-1};

  rclcpp::Publisher<AudioFrame>::SharedPtr publisher_;
};


int main(int argc, char * argv[])
{
  rclcpp::init(argc, argv);

  int exit_code = 0;

  try {
    auto node = std::make_shared<PcMicrophoneNode>();
    rclcpp::spin(node);
    // node is destroyed here, before rclcpp::shutdown(): capture thread is
    // joined and parec is reaped.
  } catch (const std::exception & e) {
    RCLCPP_FATAL(rclcpp::get_logger("pc_microphone_node"),
      "pc_microphone_node failed to start: %s", e.what());
    exit_code = 1;
  }

  rclcpp::shutdown();

  return exit_code;
}
