// Offline speech-to-text node.
//
//   /stt/audio/input (AudioFrame, 16 kHz mono S16_LE, 320 samples/frame)
//     -> frame validation -> RMS-energy VAD with hysteresis
//     -> at most one pending utterance (latest speech wins)
//     -> worker thread -> ONE whisper_full() in the fixed language (ko/en)
//     -> /stt/transcript, /stt/result, /stt/final, /stt/status,
//        /stt/diagnostics   (/stt/partial is reserved and stays silent)
//
// Hardware independent: it never subscribes to a microphone topic, only
// to the canonical selector output. STT only turns audio into text.

#include <sys/stat.h>
#include <unistd.h>

#include <algorithm>
#include <array>
#include <atomic>
#include <cerrno>
#include <chrono>
#include <cmath>
#include <condition_variable>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <deque>
#include <memory>
#include <mutex>
#include <optional>
#include <stdexcept>
#include <string>
#include <thread>
#include <utility>
#include <vector>

#include "rclcpp/rclcpp.hpp"
#include "rcl_interfaces/msg/set_parameters_result.hpp"
#include "std_msgs/msg/string.hpp"
#include "humanoid_audio_msgs/msg/audio_frame.hpp"

#include "whisper.h"

using humanoid_audio_msgs::msg::AudioFrame;
using std_msgs::msg::String;
using SteadyClock = std::chrono::steady_clock;


namespace
{

// Canonical STT audio contract.
constexpr uint32_t kSampleRate = WHISPER_SAMPLE_RATE;  // 16000
constexpr uint16_t kChannels = 1;
constexpr uint32_t kSamplesPerFrame = 320;
constexpr size_t kFrameBytes = kSamplesPerFrame * sizeof(int16_t);  // 640
constexpr const char * kEncoding = "S16_LE";
constexpr int kFrameMs = 1000 * kSamplesPerFrame / kSampleRate;  // 20
constexpr int64_t kFrameNs = 1000000LL * kFrameMs;

constexpr int kWatchdogPeriodMs = 100;
constexpr int kWarnThrottleMs = 5000;

// Silence kept after the last voiced frame of an utterance.
constexpr int kTrailingSilenceKeepMs = 200;

using Frame = std::array<int16_t, kSamplesPerFrame>;

struct BufferedFrame
{
  Frame samples;
  int64_t stamp_ns;
};

struct Utterance
{
  uint64_t id{0};
  std::vector<int16_t> pcm;
  int64_t start_stamp_ns{0};
  int64_t speech_start_stamp_ns{0};
  std::string source_frame_id;
  std::string language;
  // When the last voiced frame arrived (local clock): the user stopped
  // speaking here. Used for the end-of-speech -> /stt/final latency.
  SteadyClock::time_point speech_end_time{};
};

// Languages the recognizer may be configured for (fixed, no detection).
bool is_supported_language(const std::string & language)
{
  return language == "ko" || language == "en";
}


int64_t to_ns(const builtin_interfaces::msg::Time & stamp)
{
  return static_cast<int64_t>(stamp.sec) * 1000000000LL + static_cast<int64_t>(stamp.nanosec);
}

double samples_to_sec(size_t samples)
{
  return static_cast<double>(samples) / static_cast<double>(kSampleRate);
}

std::string trim(const std::string & text)
{
  const char * ws = " \t\r\n";
  const auto begin = text.find_first_not_of(ws);
  if (begin == std::string::npos) {
    return "";
  }
  const auto end = text.find_last_not_of(ws);
  return text.substr(begin, end - begin + 1);
}

// True when the whole text is a sound-event annotation such as
// "[KNOCKING ON DOOR]", "(crying)", "*music*" or "♪ ... ♪", which whisper
// emits for non-speech audio. Such text is not speech.
bool is_non_speech_annotation(const std::string & text)
{
  static const std::string kNote = "\xE2\x99\xAA";  // U+266A
  auto wrapped = [&text](const std::string & open, const std::string & close) {
      return text.size() >= open.size() + close.size() &&
             text.compare(0, open.size(), open) == 0 &&
             text.compare(text.size() - close.size(), close.size(), close) == 0;
    };
  return wrapped("[", "]") || wrapped("(", ")") || wrapped("*", "*") || wrapped(kNote, kNote);
}

// Escapes a UTF-8 string for a JSON string literal (UTF-8 passes through).
std::string json_str(const std::string & text)
{
  std::string out;
  out.reserve(text.size() + 2);
  out += '"';
  for (const unsigned char c : text) {
    switch (c) {
      case '"': out += "\\\""; break;
      case '\\': out += "\\\\"; break;
      case '\n': out += "\\n"; break;
      case '\r': out += "\\r"; break;
      case '\t': out += "\\t"; break;
      default:
        if (c < 0x20) {
          char buf[8];
          std::snprintf(buf, sizeof(buf), "\\u%04x", c);
          out += buf;
        } else {
          out += static_cast<char>(c);
        }
    }
  }
  out += '"';
  return out;
}

std::string json_num(double value, int decimals)
{
  char buf[64];
  std::snprintf(buf, sizeof(buf), "%.*f", decimals, value);
  return buf;
}

const char * json_bool(bool value)
{
  return value ? "true" : "false";
}

// Set once shutdown begins: the deliberate abort of an in-flight
// whisper_full() then logs "failed to encode", which is expected.
std::atomic<bool> g_shutting_down{false};

// whisper.cpp / ggml log output -> ROS logging. Its per-run INFO chatter
// goes to DEBUG; warnings and errors stay visible.
void whisper_log_to_ros(ggml_log_level level, const char * text, void *)
{
  if (text == nullptr) {
    return;
  }
  std::string line(text);
  while (!line.empty() && (line.back() == '\n' || line.back() == '\r')) {
    line.pop_back();
  }
  if (line.empty()) {
    return;
  }
  const auto logger = rclcpp::get_logger("stt_node.whisper");
  if (g_shutting_down.load()) {
    RCLCPP_DEBUG(logger, "%s", line.c_str());
  } else if (level == GGML_LOG_LEVEL_ERROR) {
    RCLCPP_ERROR(logger, "%s", line.c_str());
  } else if (level == GGML_LOG_LEVEL_WARN) {
    RCLCPP_WARN(logger, "%s", line.c_str());
  } else {
    RCLCPP_DEBUG(logger, "%s", line.c_str());
  }
}

}  // namespace


class SttNode : public rclcpp::Node
{
public:
  SttNode()
  : Node("stt_node"),
    whisper_ctx_(nullptr, &whisper_free)
  {
    declare_and_validate_parameters();
    validate_model_file();
    load_model();

    // The input watchdog starts once the model is loaded.
    start_time_ = SteadyClock::now();

    transcript_pub_ = create_publisher<String>(transcript_topic_, 10);
    result_pub_ = create_publisher<String>(result_topic_, 10);
    final_pub_ = create_publisher<String>(final_topic_, 10);
    // Reserved: whole-utterance decoding produces no genuine partials.
    partial_pub_ = create_publisher<String>(partial_topic_, 10);
    // Latched so a late subscriber sees the current state.
    status_pub_ = create_publisher<String>(
      status_topic_, rclcpp::QoS(1).reliable().transient_local());
    diagnostics_pub_ = create_publisher<String>(diagnostics_topic_, 10);

    audio_sub_ = create_subscription<AudioFrame>(
      input_topic_, rclcpp::SensorDataQoS(),
      [this](AudioFrame::ConstSharedPtr msg) {on_audio_frame(*msg);});

    watchdog_timer_ = create_wall_timer(
      std::chrono::milliseconds(kWatchdogPeriodMs), [this]() {on_watchdog();});

    diagnostics_timer_ = create_wall_timer(
      std::chrono::duration<double>(diagnostics_period_sec_), [this]() {publish_diagnostics();});

    // `language` may be switched at runtime (ko/en, no model reload);
    // every other parameter only takes effect at startup.
    parameter_callback_ = add_on_set_parameters_callback(
      [this](const std::vector<rclcpp::Parameter> & params) {return on_set_parameters(params);});

    worker_ = std::thread(&SttNode::recognition_worker, this);

    update_status();

    RCLCPP_INFO(get_logger(), "========================================");
    RCLCPP_INFO(get_logger(), "STT node started (whisper.cpp, %s)", use_gpu_ ? "GPU" : "CPU");
    RCLCPP_INFO(get_logger(), "  input            : %s (SensorDataQoS)",
      audio_sub_->get_topic_name());
    RCLCPP_INFO(get_logger(), "  outputs          : %s, %s, %s",
      transcript_topic_.c_str(), result_topic_.c_str(), final_topic_.c_str());
    RCLCPP_INFO(get_logger(), "  status / diag    : %s, %s",
      status_topic_.c_str(), diagnostics_topic_.c_str());
    RCLCPP_INFO(get_logger(), "  model            : %s", model_path_.c_str());
    RCLCPP_INFO(get_logger(), "  language         : %s (fixed, no detection, translate=false)",
      current_language().c_str());
    const std::string decoding =
      whisper_beam_size_ > 1 ? "beam " + std::to_string(whisper_beam_size_) : "greedy";
    RCLCPP_INFO(get_logger(), "  decoding         : %s, threads=%d, audio_ctx=%d%s",
      decoding.c_str(), whisper_threads_, whisper_audio_ctx_,
      whisper_audio_ctx_ == 0 ? " (full 30 s)" : "");
    RCLCPP_INFO(get_logger(), "  VAD              : start rms>=%.1f for %dms, continue rms>=%.1f, "
      "end after %dms silence, pre_roll=%dms", vad_start_rms_threshold_, vad_start_ms_,
      vad_continue_rms_threshold_, vad_end_silence_ms_, vad_pre_roll_ms_);
    RCLCPP_INFO(get_logger(), "  utterance        : %d..%d ms, pending limit %d (latest speech wins)",
      min_utterance_ms_, max_utterance_ms_, max_recognition_queue_);
    RCLCPP_INFO(get_logger(), "  input timeout    : %.1f s", input_timeout_sec_);
    RCLCPP_INFO(get_logger(), "========================================");
  }

  ~SttNode() override
  {
    // Stop the worker (aborting an in-flight whisper_full) before the
    // context and publishers it uses are destroyed.
    g_shutting_down.store(true);
    stopping_.store(true);
    queue_cv_.notify_all();
    if (worker_.joinable()) {
      worker_.join();
    }

    RCLCPP_INFO(get_logger(),
      "STT node stopped: frames_accepted=%llu utterances_completed=%llu "
      "recognitions_completed=%llu final_results_published=%llu",
      ull(frames_accepted_), ull(utterances_completed_), ull(recognitions_completed_),
      ull(final_results_published_));
  }

private:
  // ---------------------------------------------------------------
  // Parameters / model
  // ---------------------------------------------------------------

  void declare_and_validate_parameters()
  {
    input_topic_ = declare_parameter<std::string>("input_topic", "/stt/audio/input");
    transcript_topic_ = declare_parameter<std::string>("transcript_topic", "/stt/transcript");
    result_topic_ = declare_parameter<std::string>("result_topic", "/stt/result");
    final_topic_ = declare_parameter<std::string>("final_topic", "/stt/final");
    partial_topic_ = declare_parameter<std::string>("partial_topic", "/stt/partial");
    status_topic_ = declare_parameter<std::string>("status_topic", "/stt/status");
    diagnostics_topic_ = declare_parameter<std::string>("diagnostics_topic", "/stt/diagnostics");

    model_path_ = declare_parameter<std::string>(
      "model_path", HUMANOID_STT_DEFAULT_MODEL_PATH);
    language_ = declare_parameter<std::string>("language", "ko");
    use_gpu_ = declare_parameter<bool>("use_gpu", false);
    whisper_threads_ = declare_parameter<int>("whisper_threads", 10);
    whisper_beam_size_ = declare_parameter<int>("whisper_beam_size", 1);
    whisper_audio_ctx_ = declare_parameter<int>("whisper_audio_ctx", 0);

    vad_start_rms_threshold_ = declare_parameter<double>("vad_start_rms_threshold", 700.0);
    vad_continue_rms_threshold_ = declare_parameter<double>("vad_continue_rms_threshold", 200.0);
    vad_start_ms_ = declare_parameter<int>("vad_start_ms", 100);
    vad_end_silence_ms_ = declare_parameter<int>("vad_end_silence_ms", 400);
    vad_pre_roll_ms_ = declare_parameter<int>("vad_pre_roll_ms", 300);
    min_utterance_ms_ = declare_parameter<int>("min_utterance_ms", 400);
    max_utterance_ms_ = declare_parameter<int>("max_utterance_ms", 15000);

    duplicate_suppression_sec_ = declare_parameter<double>("duplicate_suppression_seconds", 2.0);
    input_timeout_sec_ = declare_parameter<double>("input_timeout_sec", 2.0);
    diagnostics_period_sec_ = declare_parameter<double>("diagnostics_period_sec", 1.0);
    max_recognition_queue_ = declare_parameter<int>("max_recognition_queue", 1);

    auto fail = [this](const std::string & what) {
        RCLCPP_FATAL(get_logger(), "Invalid parameter: %s", what.c_str());
        throw std::invalid_argument("invalid parameter: " + what);
      };

    for (const auto * topic : {&input_topic_, &transcript_topic_, &result_topic_, &final_topic_,
        &partial_topic_, &status_topic_, &diagnostics_topic_})
    {
      if (topic->empty()) {
        fail("topic names must not be empty");
      }
    }
    if (model_path_.empty()) {
      fail("model_path must not be empty");
    }
    if (!is_supported_language(language_)) {
      fail("language must be \"ko\" or \"en\" (fixed; no auto detection), got \"" +
        language_ + "\"");
    }
    if (whisper_threads_ < 1 || whisper_threads_ > 64) {
      fail("whisper_threads must be in [1, 64]");
    }
    if (whisper_beam_size_ < 1 || whisper_beam_size_ > 16) {
      fail("whisper_beam_size must be in [1, 16]");
    }
    if (!(vad_start_rms_threshold_ > 0.0 && vad_start_rms_threshold_ < 32768.0)) {
      fail("vad_start_rms_threshold must be in (0, 32768)");
    }
    if (!(vad_continue_rms_threshold_ > 0.0 &&
      vad_continue_rms_threshold_ <= vad_start_rms_threshold_))
    {
      fail("vad_continue_rms_threshold must be in (0, vad_start_rms_threshold]");
    }
    if (vad_start_ms_ < kFrameMs || vad_start_ms_ > 2000) {
      fail("vad_start_ms must be in [20, 2000]");
    }
    if (vad_end_silence_ms_ < 100 || vad_end_silence_ms_ > 5000) {
      fail("vad_end_silence_ms must be in [100, 5000]");
    }
    if (vad_pre_roll_ms_ < 0 || vad_pre_roll_ms_ > 2000) {
      fail("vad_pre_roll_ms must be in [0, 2000]");
    }
    if (min_utterance_ms_ < 100) {
      fail("min_utterance_ms must be >= 100 (whisper minimum input)");
    }
    if (max_utterance_ms_ <= min_utterance_ms_ || max_utterance_ms_ > 30000) {
      fail("max_utterance_ms must be in (min_utterance_ms, 30000]");
    }
    // Each encoder position covers 20 ms; a smaller context must still
    // hold the longest utterance, or its end would never be decoded.
    if (whisper_audio_ctx_ != 0 &&
      (whisper_audio_ctx_ > 1500 || whisper_audio_ctx_ * 20 < max_utterance_ms_))
    {
      fail("whisper_audio_ctx must be 0 (full) or in [max_utterance_ms/20, 1500], got " +
        std::to_string(whisper_audio_ctx_));
    }
    if (!std::isfinite(duplicate_suppression_sec_) || duplicate_suppression_sec_ < 0.0) {
      fail("duplicate_suppression_seconds must be finite and >= 0");
    }
    if (!(input_timeout_sec_ > 0.0)) {
      fail("input_timeout_sec must be > 0");
    }
    if (!(diagnostics_period_sec_ > 0.0)) {
      fail("diagnostics_period_sec must be > 0");
    }
    if (max_recognition_queue_ < 1 || max_recognition_queue_ > 100) {
      fail("max_recognition_queue must be in [1, 100]");
    }

    // Pre-roll plus the frames that confirm the speech start.
    preroll_capacity_ = static_cast<size_t>(
      vad_pre_roll_ms_ / kFrameMs + (vad_start_ms_ + kFrameMs - 1) / kFrameMs);
  }

  std::string current_language() const
  {
    std::lock_guard<std::mutex> lock(language_mutex_);
    return language_;
  }

  rcl_interfaces::msg::SetParametersResult on_set_parameters(
    const std::vector<rclcpp::Parameter> & params)
  {
    rcl_interfaces::msg::SetParametersResult result;
    result.successful = true;

    std::string requested_language;
    for (const auto & param : params) {
      if (param.get_name() == "use_sim_time") {
        continue;
      }
      if (param.get_name() != "language") {
        result.successful = false;
        result.reason = "'" + param.get_name() + "' is applied only at startup; "
          "change it in stt.yaml and restart stt_node";
        break;
      }
      if (param.get_type() != rclcpp::ParameterType::PARAMETER_STRING ||
        !is_supported_language(param.as_string()))
      {
        result.successful = false;
        result.reason = "language must be \"ko\" or \"en\" (fixed; no auto detection)";
        break;
      }
      requested_language = param.as_string();
    }

    if (!result.successful) {
      RCLCPP_WARN(get_logger(), "Parameter change rejected: %s", result.reason.c_str());
      return result;
    }

    if (!requested_language.empty()) {
      std::string previous;
      {
        std::lock_guard<std::mutex> lock(language_mutex_);
        previous = language_;
        language_ = requested_language;
      }
      if (previous != requested_language) {
        RCLCPP_INFO(get_logger(),
          "Recognition language changed: %s -> %s (applies from the next utterance)",
          previous.c_str(), requested_language.c_str());
      }
    }
    return result;
  }

  void validate_model_file()
  {
    auto fail = [this](const std::string & what) {
        RCLCPP_FATAL(get_logger(), "Whisper model unusable: %s", what.c_str());
        RCLCPP_FATAL(get_logger(), "No fallback model is used; fix model_path and restart.");
        throw std::runtime_error("whisper model unusable: " + what);
      };

    struct stat st {};
    if (stat(model_path_.c_str(), &st) != 0) {
      fail("'" + model_path_ + "' does not exist (" + std::strerror(errno) + ")");
    }
    if (!S_ISREG(st.st_mode)) {
      fail("'" + model_path_ + "' is not a regular file");
    }
    if (access(model_path_.c_str(), R_OK) != 0) {
      fail("'" + model_path_ + "' is not readable (" + std::strerror(errno) + ")");
    }
    if (st.st_size <= 0) {
      fail("'" + model_path_ + "' is empty");
    }
  }

  void load_model()
  {
    whisper_log_set(whisper_log_to_ros, nullptr);

    whisper_context_params cparams = whisper_context_default_params();
    cparams.use_gpu = use_gpu_;  // false on the PC: CPU-only whisper.cpp build.

    RCLCPP_INFO(get_logger(), "Loading whisper model %s ...", model_path_.c_str());
    const auto t0 = SteadyClock::now();

    whisper_ctx_.reset(whisper_init_from_file_with_params(model_path_.c_str(), cparams));

    if (!whisper_ctx_) {
      RCLCPP_FATAL(get_logger(), "whisper_init_from_file_with_params failed for %s",
        model_path_.c_str());
      throw std::runtime_error("failed to load whisper model " + model_path_);
    }

    // Korean recognition and runtime language switching need a multilingual model.
    if (!whisper_is_multilingual(whisper_ctx_.get())) {
      RCLCPP_FATAL(get_logger(),
        "%s is an English-only model; language ko/en requires a multilingual model",
        model_path_.c_str());
      throw std::runtime_error("model is not multilingual");
    }

    RCLCPP_INFO(get_logger(), "Whisper model loaded in %.2f s (multilingual=yes, use_gpu=%s)",
      std::chrono::duration<double>(SteadyClock::now() - t0).count(),
      use_gpu_ ? "true" : "false");
  }

  // ---------------------------------------------------------------
  // Audio input + VAD (executor thread)
  // ---------------------------------------------------------------

  static std::string invalid_reason(const AudioFrame & msg)
  {
    if (msg.sample_rate != kSampleRate) {
      return "sample_rate=" + std::to_string(msg.sample_rate);
    }
    if (msg.channels != kChannels) {
      return "channels=" + std::to_string(msg.channels);
    }
    if (msg.samples_per_channel != kSamplesPerFrame) {
      return "samples_per_channel=" + std::to_string(msg.samples_per_channel);
    }
    if (msg.encoding != kEncoding) {
      return "encoding=\"" + msg.encoding + "\"";
    }
    if (msg.data.size() != kFrameBytes) {
      return "data.size()=" + std::to_string(msg.data.size());
    }
    return "";
  }

  void on_audio_frame(const AudioFrame & msg)
  {
    frames_received_.fetch_add(1);

    const std::string reason = invalid_reason(msg);
    if (!reason.empty()) {
      frames_rejected_.fetch_add(1);
      RCLCPP_WARN_THROTTLE(get_logger(), *get_clock(), kWarnThrottleMs,
        "Rejecting AudioFrame from \"%s\": %s (expected 16000 Hz, 1 ch, 320 samples, "
        "S16_LE, 640 bytes; %llu rejected so far)",
        msg.header.frame_id.c_str(), reason.c_str(), ull(frames_rejected_));
      return;
    }
    frames_accepted_.fetch_add(1);

    Frame frame;
    for (size_t i = 0; i < kSamplesPerFrame; ++i) {
      frame[i] = static_cast<int16_t>(
        static_cast<uint16_t>(msg.data[2 * i]) |
        static_cast<uint16_t>(static_cast<uint16_t>(msg.data[2 * i + 1]) << 8));
    }

    double sum_sq = 0.0;
    for (const int16_t s : frame) {
      sum_sq += static_cast<double>(s) * static_cast<double>(s);
    }
    const double rms = std::sqrt(sum_sq / static_cast<double>(kSamplesPerFrame));

    int64_t stamp_ns = to_ns(msg.header.stamp);
    if (stamp_ns <= 0) {
      // Only when the source left the stamp unset.
      stamp_ns = now().nanoseconds();
    }

    {
      std::lock_guard<std::mutex> lock(input_mutex_);

      last_frame_time_ = SteadyClock::now();
      last_audio_stamp_ns_ = stamp_ns;
      last_frame_rms_ = rms;
      const bool had_input = have_input_.exchange(true);

      if (input_timed_out_.load()) {
        input_timed_out_.store(false);
        input_recoveries_.fetch_add(1);
        RCLCPP_INFO(get_logger(), "Audio input recovered on %s (frame_id=\"%s\")",
          input_topic_.c_str(), msg.header.frame_id.c_str());
      }

      if (msg.header.frame_id != source_frame_id_) {
        if (had_input) {
          RCLCPP_INFO(get_logger(), "Audio source changed: \"%s\" -> \"%s\"",
            source_frame_id_.c_str(), msg.header.frame_id.c_str());
          // Never splice two sources into one utterance.
          if (speech_active_.load()) {
            end_utterance("audio source changed");
          }
          reset_vad();
        }
        source_frame_id_ = msg.header.frame_id;
      }

      process_vad(frame, stamp_ns, rms);
    }

    update_status();
  }

  // Hysteresis VAD: speech must reach vad_start_rms_threshold to start,
  // and then stays active down to vad_continue_rms_threshold, so room
  // noise does not start utterances but quiet syllables do not end them.
  // Caller holds input_mutex_.
  void process_vad(const Frame & frame, int64_t stamp_ns, double rms)
  {
    if (!speech_active_.load()) {
      preroll_.push_back(BufferedFrame{frame, stamp_ns});
      while (preroll_.size() > preroll_capacity_) {
        preroll_.pop_front();
      }

      voiced_run_ms_ = rms >= vad_start_rms_threshold_ ? voiced_run_ms_ + kFrameMs : 0;
      if (voiced_run_ms_ >= vad_start_ms_) {
        start_utterance();
      }
      return;
    }

    current_.pcm.insert(current_.pcm.end(), frame.begin(), frame.end());

    if (rms >= vad_continue_rms_threshold_) {
      silence_run_ms_ = 0;
      last_voiced_samples_ = current_.pcm.size();
      last_voiced_time_ = last_frame_time_;
    } else {
      silence_run_ms_ += kFrameMs;
    }

    if (silence_run_ms_ >= vad_end_silence_ms_) {
      end_utterance("end of speech");
    } else if (samples_to_sec(current_.pcm.size()) * 1000.0 >= max_utterance_ms_) {
      end_utterance("max_utterance_ms reached");
    }
  }

  // Caller holds input_mutex_.
  void start_utterance()
  {
    current_ = Utterance{};
    current_.id = next_utterance_id_++;
    current_.source_frame_id = source_frame_id_;
    current_.language = current_language();
    current_.start_stamp_ns = preroll_.front().stamp_ns;
    const size_t first_voiced_frame = preroll_.size() - voiced_run_ms_ / kFrameMs;
    speech_start_samples_ = first_voiced_frame * kSamplesPerFrame;
    current_.speech_start_stamp_ns = preroll_[first_voiced_frame].stamp_ns;
    for (const auto & buffered : preroll_) {
      current_.pcm.insert(current_.pcm.end(), buffered.samples.begin(), buffered.samples.end());
    }
    last_voiced_samples_ = current_.pcm.size();
    last_voiced_time_ = last_frame_time_;
    silence_run_ms_ = 0;
    preroll_.clear();
    voiced_run_ms_ = 0;

    speech_active_.store(true);
    current_utterance_id_.store(current_.id);
    utterances_started_.fetch_add(1);

    RCLCPP_INFO(get_logger(), "Speech started (utterance %llu, source \"%s\")",
      ull(current_.id), current_.source_frame_id.c_str());
  }

  // Caller holds input_mutex_.
  void end_utterance(const char * why)
  {
    speech_active_.store(false);
    voiced_run_ms_ = 0;
    silence_run_ms_ = 0;

    const double speech_ms = samples_to_sec(last_voiced_samples_ - speech_start_samples_) * 1000.0;

    if (speech_ms < min_utterance_ms_) {
      utterances_discarded_.fetch_add(1);
      RCLCPP_INFO(get_logger(), "Utterance %llu discarded (%s): %.0f ms < min_utterance_ms=%d",
        ull(current_.id), why, speech_ms, min_utterance_ms_);
      current_ = Utterance{};
      return;
    }

    const size_t keep = std::min(
      current_.pcm.size(),
      last_voiced_samples_ + static_cast<size_t>(kTrailingSilenceKeepMs * kSampleRate / 1000));
    current_.pcm.resize(keep);
    current_.speech_end_time = last_voiced_time_;

    utterances_completed_.fetch_add(1);
    RCLCPP_INFO(get_logger(), "Speech ended (utterance %llu, %s): %.2f s queued for recognition",
      ull(current_.id), why, samples_to_sec(current_.pcm.size()));

    enqueue(std::move(current_));
    current_ = Utterance{};
  }

  // Caller holds input_mutex_.
  void reset_vad()
  {
    preroll_.clear();
    voiced_run_ms_ = 0;
    silence_run_ms_ = 0;
  }

  void enqueue(Utterance && utterance)
  {
    {
      std::lock_guard<std::mutex> lock(queue_mutex_);
      // Latest speech wins: at most max_recognition_queue utterances wait
      // behind the one being recognized; older pending ones are replaced
      // so a stale command is never recognized long after it was spoken.
      while (queue_.size() >= static_cast<size_t>(max_recognition_queue_)) {
        const uint64_t dropped = queue_.front().id;
        queue_.pop_front();
        utterances_dropped_.fetch_add(1);
        RCLCPP_WARN(get_logger(),
          "Recognizer busy: pending utterance %llu replaced by newer utterance %llu "
          "(latest speech wins)", ull(dropped), ull(utterance.id));
      }
      queue_.push_back(std::move(utterance));
      queue_size_.store(queue_.size());
    }
    queue_cv_.notify_one();
  }

  void on_watchdog()
  {
    {
      std::lock_guard<std::mutex> lock(input_mutex_);

      const auto reference = have_input_.load() ? last_frame_time_ : start_time_;
      const double age = std::chrono::duration<double>(SteadyClock::now() - reference).count();

      if (!input_timed_out_.load() && age > input_timeout_sec_) {
        input_timed_out_.store(true);
        input_timeouts_.fetch_add(1);
        RCLCPP_WARN(get_logger(),
          "INPUT_TIMEOUT: no audio on %s for %.1f s; staying alive and waiting for audio",
          input_topic_.c_str(), age);
        // Audio stopped: what was captured so far is the utterance.
        if (speech_active_.load()) {
          end_utterance("input timeout");
        }
        reset_vad();
      }
    }

    update_status();
  }

  // ---------------------------------------------------------------
  // Recognition (worker thread)
  // ---------------------------------------------------------------

  void recognition_worker()
  {
    while (true) {
      Utterance utterance;
      {
        std::unique_lock<std::mutex> lock(queue_mutex_);
        queue_cv_.wait(lock, [this]() {return stopping_.load() || !queue_.empty();});
        if (stopping_.load()) {
          return;
        }
        utterance = std::move(queue_.front());
        queue_.pop_front();
        queue_size_.store(queue_.size());
        recognition_busy_.store(true);
      }

      update_status();
      recognize(utterance);
      recognition_busy_.store(false);
      update_status();
    }
  }

  void recognize(const Utterance & utterance)
  {
    const auto t0 = SteadyClock::now();
    whisper_context * ctx = whisper_ctx_.get();

    std::vector<float> pcm(utterance.pcm.size());
    for (size_t i = 0; i < pcm.size(); ++i) {
      pcm[i] = static_cast<float>(utterance.pcm[i]) / 32768.0f;
    }
    const int n_samples = static_cast<int>(pcm.size());

    // Fixed, configured language: whisper_full() is the only inference
    // (one encoder pass); no language detection is run.
    const std::string & language = utterance.language;

    whisper_full_params params = whisper_full_default_params(
      whisper_beam_size_ > 1 ? WHISPER_SAMPLING_BEAM_SEARCH : WHISPER_SAMPLING_GREEDY);
    params.n_threads = whisper_threads_;
    params.translate = false;
    params.language = language.c_str();
    params.detect_language = false;
    params.no_context = true;  // every utterance is independent
    params.no_timestamps = true;
    params.audio_ctx = whisper_audio_ctx_;  // 0 = full 30 s window
    // Do not generate non-speech tokens ("[KNOCKING ON DOOR]", "(crying)").
    params.suppress_nst = true;
    params.print_progress = false;
    params.print_realtime = false;
    params.print_special = false;
    params.print_timestamps = false;
    if (whisper_beam_size_ > 1) {
      params.beam_search.beam_size = whisper_beam_size_;
    }
    params.abort_callback = [](void * self) {
        return static_cast<SttNode *>(self)->stopping_.load();
      };
    params.abort_callback_user_data = this;

    const int rc = whisper_full(ctx, params, pcm.data(), n_samples);

    if (stopping_.load()) {
      return;
    }
    if (rc != 0) {
      recognition_failed(utterance, "whisper_full returned " + std::to_string(rc));
      return;
    }

    std::string text;
    const int n_segments = whisper_full_n_segments(ctx);
    for (int i = 0; i < n_segments; ++i) {
      text += whisper_full_get_segment_text(ctx, i);
    }
    text = trim(text);

    const double recognition_ms =
      std::chrono::duration<double, std::milli>(SteadyClock::now() - t0).count();

    recognitions_completed_.fetch_add(1);
    last_recognition_failed_.store(false);
    {
      std::lock_guard<std::mutex> lock(stats_mutex_);
      last_language_ = language;
      last_recognition_ms_ = recognition_ms;
    }

    if (text.empty() || is_non_speech_annotation(text)) {
      recognitions_empty_.fetch_add(1);
      RCLCPP_INFO(get_logger(), "Utterance %llu: no speech recognized%s%s (%.1f s)",
        ull(utterance.id), text.empty() ? "" : ", ignored non-speech annotation ",
        text.c_str(), recognition_ms / 1000.0);
      return;
    }

    publish_final(utterance, text, language, recognition_ms);
  }

  void recognition_failed(const Utterance & utterance, const std::string & what)
  {
    if (stopping_.load()) {
      return;
    }
    recognition_failures_.fetch_add(1);
    last_recognition_failed_.store(true);
    RCLCPP_ERROR(get_logger(), "Recognition of utterance %llu failed: %s",
      ull(utterance.id), what.c_str());
  }

  void publish_final(
    const Utterance & utterance, const std::string & text, const std::string & language,
    double recognition_ms)
  {
    const double duration_sec = samples_to_sec(utterance.pcm.size());
    const int64_t start_ns = utterance.start_stamp_ns;
    const int64_t end_ns = start_ns + static_cast<int64_t>(std::llround(duration_sec * 1e9));

    // Compare voice onset, since pre-roll can overlap the previous result.
    const double gap_sec = (utterance.speech_start_stamp_ns - last_final_end_ns_) / 1e9;
    const bool duplicate =
      have_last_final_ && duplicate_suppression_sec_ > 0.0 &&
      text == last_final_text_ && language == last_final_language_ &&
      utterance.source_frame_id == last_final_source_ &&
      gap_sec >= 0.0 && gap_sec <= duplicate_suppression_sec_;

    last_final_text_ = text;
    last_final_language_ = language;
    last_final_source_ = utterance.source_frame_id;
    last_final_end_ns_ = end_ns;
    have_last_final_ = true;

    std::string json;
    json += "{\"schema\": 2";
    json += ", \"result_type\": \"final\"";
    json += ", \"is_final\": true";
    json += ", \"utterance_id\": " + std::to_string(utterance.id);
    json += ", \"text\": " + json_str(text);
    // User-visible latency: last voiced frame received -> publication
    // (end-of-speech silence wait + pending wait + inference).
    const double end_to_final_ms =
      std::chrono::duration<double, std::milli>(SteadyClock::now() - utterance.speech_end_time)
      .count();

    json += ", \"language\": " + json_str(language);
    json += ", \"language_mode\": \"fixed\"";
    // No detection is run, so there is no measured confidence.
    json += ", \"language_probability\": 0.0";
    json += ", \"audio_duration_sec\": " + json_num(duration_sec, 3);
    json += ", \"start_stamp_ns\": " + std::to_string(start_ns);
    json += ", \"end_stamp_ns\": " + std::to_string(end_ns);
    json += ", \"source_frame_id\": " + json_str(utterance.source_frame_id);
    json += ", \"duplicate\": " + std::string(json_bool(duplicate));
    json += ", \"recognition_ms\": " + json_num(recognition_ms, 1);
    json += ", \"end_to_final_ms\": " + json_num(end_to_final_ms, 1);
    json += "}";

    {
      std::lock_guard<std::mutex> lock(stats_mutex_);
      last_end_to_final_ms_ = end_to_final_ms;
    }

    try {
      if (duplicate) {
        duplicates_suppressed_.fetch_add(1);
      } else {
        String transcript;
        transcript.data = text;
        transcript_pub_->publish(transcript);
        transcripts_published_.fetch_add(1);
      }

      String result;
      result.data = json;
      result_pub_->publish(result);
      final_pub_->publish(result);
      final_results_published_.fetch_add(1);
    } catch (const std::exception & e) {
      if (!stopping_.load()) {
        RCLCPP_ERROR(get_logger(), "Failed to publish STT result: %s", e.what());
      }
      return;
    }

    RCLCPP_INFO(get_logger(),
      "Final [%llu] %s (%.2f s audio, recognition %.0f ms, end-of-speech->final %.0f ms)%s: %s",
      ull(utterance.id), language.c_str(), duration_sec, recognition_ms, end_to_final_ms,
      duplicate ? " DUPLICATE" : "", text.c_str());
  }

  // ---------------------------------------------------------------
  // Status / diagnostics
  // ---------------------------------------------------------------

  const char * current_state() const
  {
    if (!have_input_.load() && !input_timed_out_.load()) {
      return "STARTING";
    }
    if (input_timed_out_.load()) {
      return "INPUT_TIMEOUT";
    }
    if (speech_active_.load()) {
      return "RECORDING";
    }
    if (recognition_busy_.load() || queue_size_.load() > 0) {
      return "PROCESSING";
    }
    return "LISTENING";
  }

  const char * current_health() const
  {
    if (!have_input_.load() && !input_timed_out_.load()) {
      return "STARTING";
    }
    if (input_timed_out_.load()) {
      return "INPUT_TIMEOUT";
    }
    if (last_recognition_failed_.load()) {
      return "ERROR";
    }
    if (recognition_busy_.load() || queue_size_.load() > 0) {
      return "PROCESSING";
    }
    return "OK";
  }

  // Publishes /stt/status when the state changes. Called from the
  // executor and worker threads.
  void update_status()
  {
    std::lock_guard<std::mutex> lock(status_mutex_);

    const std::string state = current_state();
    if (state == last_state_) {
      return;
    }

    std::string json;
    json += "{\"schema\": 1";
    json += ", \"state\": " + json_str(state);
    json += ", \"previous_state\": " + json_str(last_state_.empty() ? "NONE" : last_state_);
    json += ", \"utterance_id\": " + std::to_string(current_utterance_id_.load());
    json += ", \"recognition_busy\": " + std::string(json_bool(recognition_busy_.load()));
    json += ", \"recognition_queue_size\": " + std::to_string(queue_size_.load());
    json += ", \"stamp_ns\": " + std::to_string(now().nanoseconds());
    json += "}";

    last_state_ = state;

    try {
      String msg;
      msg.data = json;
      status_pub_->publish(msg);
    } catch (const std::exception &) {
      // Context shutting down.
    }

    RCLCPP_DEBUG(get_logger(), "STT state: %s", state.c_str());
  }

  void publish_diagnostics()
  {
    std::string source_frame_id;
    std::string input_age = "null";
    int64_t last_audio_stamp_ns = 0;
    double last_frame_rms = 0.0;
    {
      std::lock_guard<std::mutex> lock(input_mutex_);
      source_frame_id = source_frame_id_;
      last_audio_stamp_ns = last_audio_stamp_ns_;
      last_frame_rms = last_frame_rms_;
      if (have_input_.load()) {
        input_age = json_num(
          std::chrono::duration<double>(SteadyClock::now() - last_frame_time_).count(), 3);
      }
    }

    std::string last_language;
    double last_recognition_ms = 0.0;
    double last_end_to_final_ms = 0.0;
    {
      std::lock_guard<std::mutex> lock(stats_mutex_);
      last_language = last_language_;
      last_recognition_ms = last_recognition_ms_;
      last_end_to_final_ms = last_end_to_final_ms_;
    }

    std::string j;
    j += "{\"schema\": 1";
    j += ", \"health\": " + json_str(current_health());
    j += ", \"state\": " + json_str(current_state());
    j += ", \"input_topic\": " + json_str(input_topic_);
    j += ", \"source_frame_id\": " + json_str(source_frame_id);
    j += ", \"input_age_sec\": " + input_age;
    j += ", \"input_timeout_sec\": " + json_num(input_timeout_sec_, 3);
    j += ", \"input_timed_out\": " + std::string(json_bool(input_timed_out_.load()));
    j += ", \"last_audio_stamp_ns\": " + std::to_string(last_audio_stamp_ns);
    j += ", \"last_frame_rms\": " + json_num(last_frame_rms, 1);
    j += ", \"vad_start_rms_threshold\": " + json_num(vad_start_rms_threshold_, 1);
    j += ", \"vad_continue_rms_threshold\": " + json_num(vad_continue_rms_threshold_, 1);
    j += ", \"speech_active\": " + std::string(json_bool(speech_active_.load()));
    j += ", \"recognition_busy\": " + std::string(json_bool(recognition_busy_.load()));
    j += ", \"recognition_queue_size\": " + std::to_string(queue_size_.load());
    j += ", \"recognition_queue_limit\": " + std::to_string(max_recognition_queue_);
    j += ", \"frames_received\": " + std::to_string(frames_received_.load());
    j += ", \"frames_accepted\": " + std::to_string(frames_accepted_.load());
    j += ", \"frames_rejected\": " + std::to_string(frames_rejected_.load());
    j += ", \"input_timeouts\": " + std::to_string(input_timeouts_.load());
    j += ", \"input_recoveries\": " + std::to_string(input_recoveries_.load());
    j += ", \"utterances_started\": " + std::to_string(utterances_started_.load());
    j += ", \"utterances_completed\": " + std::to_string(utterances_completed_.load());
    j += ", \"utterances_discarded\": " + std::to_string(utterances_discarded_.load());
    j += ", \"utterances_dropped\": " + std::to_string(utterances_dropped_.load());
    j += ", \"recognitions_completed\": " + std::to_string(recognitions_completed_.load());
    j += ", \"recognitions_empty\": " + std::to_string(recognitions_empty_.load());
    j += ", \"recognition_failures\": " + std::to_string(recognition_failures_.load());
    j += ", \"transcripts_published\": " + std::to_string(transcripts_published_.load());
    j += ", \"duplicates_suppressed\": " + std::to_string(duplicates_suppressed_.load());
    j += ", \"final_results_published\": " + std::to_string(final_results_published_.load());
    j += ", \"language\": " + json_str(current_language());
    j += ", \"language_mode\": \"fixed\"";
    j += ", \"last_language\": " + json_str(last_language);
    j += ", \"last_recognition_ms\": " + json_num(last_recognition_ms, 1);
    j += ", \"last_end_to_final_ms\": " + json_num(last_end_to_final_ms, 1);
    j += ", \"model_path\": " + json_str(model_path_);
    j += ", \"use_gpu\": " + std::string(json_bool(use_gpu_));
    j += ", \"whisper_threads\": " + std::to_string(whisper_threads_);
    j += ", \"whisper_beam_size\": " + std::to_string(whisper_beam_size_);
    j += ", \"whisper_audio_ctx\": " + std::to_string(whisper_audio_ctx_);
    j += ", \"stamp_ns\": " + std::to_string(now().nanoseconds());
    j += "}";

    String msg;
    msg.data = j;
    diagnostics_pub_->publish(msg);
  }

  template<typename T>
  static unsigned long long ull(const std::atomic<T> & value)
  {
    return static_cast<unsigned long long>(value.load());
  }

  static unsigned long long ull(uint64_t value)
  {
    return static_cast<unsigned long long>(value);
  }

  // Parameters.
  std::string input_topic_;
  std::string transcript_topic_;
  std::string result_topic_;
  std::string final_topic_;
  std::string partial_topic_;
  std::string status_topic_;
  std::string diagnostics_topic_;
  std::string model_path_;
  bool use_gpu_{false};
  int whisper_threads_{10};
  int whisper_beam_size_{1};
  int whisper_audio_ctx_{0};
  double vad_start_rms_threshold_{700.0};
  double vad_continue_rms_threshold_{200.0};
  int vad_start_ms_{100};
  int vad_end_silence_ms_{400};
  int vad_pre_roll_ms_{300};
  int min_utterance_ms_{400};
  int max_utterance_ms_{15000};
  double duplicate_suppression_sec_{2.0};
  double input_timeout_sec_{2.0};
  double diagnostics_period_sec_{1.0};
  int max_recognition_queue_{1};
  size_t preroll_capacity_{20};

  // Fixed recognition language ("ko"/"en"); captured when speech starts.
  mutable std::mutex language_mutex_;
  std::string language_;
  OnSetParametersCallbackHandle::SharedPtr parameter_callback_;

  SteadyClock::time_point start_time_{};

  std::unique_ptr<whisper_context, decltype(&whisper_free)> whisper_ctx_;

  // Input / VAD state, guarded by input_mutex_ (the flags are atomic so
  // status/diagnostics can read them from any thread).
  std::mutex input_mutex_;
  SteadyClock::time_point last_frame_time_{};
  int64_t last_audio_stamp_ns_{0};
  double last_frame_rms_{0.0};
  std::string source_frame_id_;
  std::deque<BufferedFrame> preroll_;
  int voiced_run_ms_{0};
  int silence_run_ms_{0};
  size_t speech_start_samples_{0};
  size_t last_voiced_samples_{0};
  SteadyClock::time_point last_voiced_time_{};
  Utterance current_;
  uint64_t next_utterance_id_{1};
  std::atomic<bool> have_input_{false};
  std::atomic<bool> input_timed_out_{false};
  std::atomic<bool> speech_active_{false};
  std::atomic<uint64_t> current_utterance_id_{0};

  // Recognition queue.
  std::mutex queue_mutex_;
  std::condition_variable queue_cv_;
  std::deque<Utterance> queue_;
  std::atomic<size_t> queue_size_{0};
  std::atomic<bool> recognition_busy_{false};
  std::atomic<bool> last_recognition_failed_{false};
  std::atomic<bool> stopping_{false};

  // Worker-only duplicate state.
  std::string last_final_text_;
  std::string last_final_language_;
  std::string last_final_source_;
  int64_t last_final_end_ns_{0};
  bool have_last_final_{false};

  std::mutex stats_mutex_;
  std::string last_language_;
  double last_recognition_ms_{0.0};
  double last_end_to_final_ms_{0.0};

  std::mutex status_mutex_;
  std::string last_state_;

  // Counters.
  std::atomic<uint64_t> frames_received_{0};
  std::atomic<uint64_t> frames_accepted_{0};
  std::atomic<uint64_t> frames_rejected_{0};
  std::atomic<uint64_t> input_timeouts_{0};
  std::atomic<uint64_t> input_recoveries_{0};
  std::atomic<uint64_t> utterances_started_{0};
  std::atomic<uint64_t> utterances_completed_{0};
  std::atomic<uint64_t> utterances_discarded_{0};
  std::atomic<uint64_t> utterances_dropped_{0};
  std::atomic<uint64_t> recognitions_completed_{0};
  std::atomic<uint64_t> recognitions_empty_{0};
  std::atomic<uint64_t> recognition_failures_{0};
  std::atomic<uint64_t> transcripts_published_{0};
  std::atomic<uint64_t> duplicates_suppressed_{0};
  std::atomic<uint64_t> final_results_published_{0};

  rclcpp::Publisher<String>::SharedPtr transcript_pub_;
  rclcpp::Publisher<String>::SharedPtr result_pub_;
  rclcpp::Publisher<String>::SharedPtr final_pub_;
  rclcpp::Publisher<String>::SharedPtr partial_pub_;
  rclcpp::Publisher<String>::SharedPtr status_pub_;
  rclcpp::Publisher<String>::SharedPtr diagnostics_pub_;
  rclcpp::Subscription<AudioFrame>::SharedPtr audio_sub_;
  rclcpp::TimerBase::SharedPtr watchdog_timer_;
  rclcpp::TimerBase::SharedPtr diagnostics_timer_;

  // Declared last: started at the end of the constructor and joined in
  // the destructor before any member above is destroyed.
  std::thread worker_;
};


int main(int argc, char * argv[])
{
  rclcpp::init(argc, argv);

  int exit_code = 0;

  try {
    auto node = std::make_shared<SttNode>();
    rclcpp::spin(node);
  } catch (const std::exception & e) {
    RCLCPP_FATAL(rclcpp::get_logger("stt_node"), "stt_node failed to start: %s", e.what());
    exit_code = 1;
  }

  rclcpp::shutdown();

  return exit_code;
}
