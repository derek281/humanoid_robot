#include "humanoid_speaker/pcm_processor.hpp"
#include "humanoid_speaker/speaker_backend.hpp"
#include "humanoid_speaker/virtual_speaker_backend.hpp"
#include "humanoid_speaker/alsa_speaker_backend.hpp"

#include "humanoid_audio_msgs/msg/audio_frame.hpp"
#include "humanoid_audio_msgs/msg/speaker_state.hpp"

#include "humanoid_audio_msgs/srv/set_speaker_gain.hpp"
#include "humanoid_audio_msgs/srv/set_speaker_mute.hpp"
#include "humanoid_audio_msgs/srv/speaker_status.hpp"

#include "rclcpp/rclcpp.hpp"
#include "std_srvs/srv/trigger.hpp"

#include <algorithm>
#include <chrono>
#include <cmath>
#include <condition_variable>
#include <cstddef>
#include <cstdint>
#include <deque>
#include <functional>
#include <iomanip>
#include <memory>
#include <mutex>
#include <sstream>
#include <stdexcept>
#include <string>
#include <thread>
#include <utility>
#include <vector>

namespace humanoid_speaker
{

class SpeakerOutput : public rclcpp::Node
{
public:
  using AudioFrame =
    humanoid_audio_msgs::msg::AudioFrame;

  using SpeakerState =
    humanoid_audio_msgs::msg::SpeakerState;

  using SpeakerStatus =
    humanoid_audio_msgs::srv::SpeakerStatus;

  using SetSpeakerGain =
    humanoid_audio_msgs::srv::SetSpeakerGain;

  using SetSpeakerMute =
    humanoid_audio_msgs::srv::SetSpeakerMute;

  using Trigger =
    std_srvs::srv::Trigger;

  SpeakerOutput()
  : Node("speaker_output")
  {
    //
    // ------------------------------------------------------------
    // Parameters
    // ------------------------------------------------------------
    //

    backend_parameter_ =
      this->declare_parameter<std::string>(
      "backend",
      "virtual");

    sample_rate_ =
      static_cast<uint32_t>(
      this->declare_parameter<int64_t>(
        "sample_rate",
        16000));

    channels_ =
      static_cast<uint16_t>(
      this->declare_parameter<int64_t>(
        "channels",
        1));

    samples_per_channel_ =
      static_cast<uint32_t>(
      this->declare_parameter<int64_t>(
        "samples_per_channel",
        320));

    encoding_ =
      this->declare_parameter<std::string>(
      "encoding",
      "S16_LE");

    gain_ =
      this->declare_parameter<double>(
      "gain",
      0.70);

    muted_ =
      this->declare_parameter<bool>(
      "mute",
      false);

    max_queue_frames_ =
      static_cast<std::size_t>(
      this->declare_parameter<int64_t>(
        "max_queue_frames",
        10));

    max_frame_age_ms_ =
      this->declare_parameter<int64_t>(
      "max_frame_age_ms",
      200);

    alsa_device_ =
      this->declare_parameter<std::string>(
      "alsa_device",
      "default");

    reconnect_period_ms_ =
      this->declare_parameter<int64_t>(
      "reconnect_period_ms",
      1000);

    state_rate_hz_ =
      this->declare_parameter<double>(
      "state_rate_hz",
      10.0);

    //
    // Basic parameter sanity checks.
    //

    if (sample_rate_ == 0U) {
      throw std::runtime_error(
              "sample_rate must be greater than zero");
    }

    if (channels_ == 0U) {
      throw std::runtime_error(
              "channels must be greater than zero");
    }

    if (samples_per_channel_ == 0U) {
      throw std::runtime_error(
              "samples_per_channel must be greater than zero");
    }

    if (encoding_ != "S16_LE") {
      throw std::runtime_error(
              "Layer 02-07 currently requires encoding=S16_LE");
    }

    if (
      !std::isfinite(gain_) ||
      gain_ < 0.0 ||
      gain_ > 1.0)
    {
      throw std::runtime_error(
              "gain must be in range 0.0 .. 1.0");
    }

    if (max_queue_frames_ == 0U) {
      throw std::runtime_error(
              "max_queue_frames must be greater than zero");
    }

    if (max_frame_age_ms_ <= 0) {
      throw std::runtime_error(
              "max_frame_age_ms must be greater than zero");
    }

    if (reconnect_period_ms_ <= 0) {
      throw std::runtime_error(
              "reconnect_period_ms must be greater than zero");
    }

    if (state_rate_hz_ <= 0.0) {
      throw std::runtime_error(
              "state_rate_hz must be greater than zero");
    }

    //
    // ------------------------------------------------------------
    // Layer 02-07.05 backend-independent configuration
    // ------------------------------------------------------------
    //
    // There is NO concrete backend yet.
    //
    // backend_ intentionally remains nullptr during 02-07.05.
    //
    // 02-07.06 will create VirtualSpeakerBackend.
    // 02-07.10 will create AlsaSpeakerBackend.
    //

    backend_config_.sample_rate =
      sample_rate_;

    backend_config_.channels =
      channels_;

    backend_config_.samples_per_channel =
      samples_per_channel_;

    backend_config_.encoding =
      encoding_;

    //
    // Layer 02-07.06:
    //
    // Instantiate the deterministic virtual hardware backend
    // when backend=virtual.
    //
    // backend=alsa is deliberately left unimplemented until
    // Layer 02-07.10.
    //

    if (backend_parameter_ == "virtual")
    {
      backend_config_.device =
        "virtual:speaker0";

      backend_ =
        std::make_unique<VirtualSpeakerBackend>();

      std::string backend_message;

      if (
        !backend_->configure(
          backend_config_,
          backend_message))
      {
        throw std::runtime_error(
                "VirtualSpeakerBackend configure failed: " +
                backend_message);
      }

      if (
        !backend_->open(
          backend_message))
      {
        throw std::runtime_error(
                "VirtualSpeakerBackend open failed: " +
                backend_message);
      }

      device_connected_ =
        backend_->is_open() &&
        backend_->healthy();

      status_ =
        device_connected_ ?
        "VIRTUAL_BACKEND_READY" :
        "VIRTUAL_BACKEND_NOT_READY";
    }
    else if (backend_parameter_ == "alsa")
    {
      backend_config_.device =
        alsa_device_;

      backend_ =
        std::make_unique<
        humanoid_speaker::AlsaSpeakerBackend>();

      std::string backend_error;

      if (
        !backend_->configure(
          backend_config_,
          backend_error))
      {
        throw std::runtime_error(
                "ALSA backend configure failed: " +
                backend_error);
      }

      //
      // Missing hardware is not fatal.
      //
      // speaker_output remains alive and retries later when
      // audio frames arrive.
      //
      if (
        !backend_->open(
          backend_error))
      {
        std::lock_guard<std::mutex> lock(
          state_mutex_);

        device_connected_ =
          false;

        playback_active_ =
          false;

        status_ =
          "ALSA_DISCONNECTED_RETRYING";

        RCLCPP_WARN(
          get_logger(),
          "ALSA backend initial open failed for '%s': %s",
          backend_config_.device.c_str(),
          backend_error.c_str());
      }
      else
      {
        std::lock_guard<std::mutex> lock(
          state_mutex_);

        device_connected_ =
          true;

        playback_active_ =
          false;

        status_ =
          "ALSA_BACKEND_READY";

        RCLCPP_INFO(
          get_logger(),
          "ALSA backend opened device '%s'",
          backend_config_.device.c_str());
      }
    }
    else
    {
      throw std::runtime_error(
              "backend must be either 'virtual' or 'alsa'");
    }

    //
    // ------------------------------------------------------------
    // QoS
    // ------------------------------------------------------------
    //

    auto audio_qos =
      rclcpp::QoS(
      rclcpp::KeepLast(5));

    audio_qos.reliable();
    audio_qos.durability_volatile();

    auto state_qos =
      rclcpp::QoS(
      rclcpp::KeepLast(1));

    state_qos.reliable();
    state_qos.durability_volatile();

    //
    // ------------------------------------------------------------
    // Subscription
    // ------------------------------------------------------------
    //

    audio_subscription_ =
      this->create_subscription<AudioFrame>(
      "/speaker/audio/playback",
      audio_qos,
      std::bind(
        &SpeakerOutput::audio_callback,
        this,
        std::placeholders::_1));

    //
    // ------------------------------------------------------------
    // State publisher
    // ------------------------------------------------------------
    //

    state_publisher_ =
      this->create_publisher<SpeakerState>(
      "/speaker/state",
      state_qos);

    //
    // ------------------------------------------------------------
    // Services
    // ------------------------------------------------------------
    //

    status_service_ =
      this->create_service<SpeakerStatus>(
      "/speaker/get_status",
      std::bind(
        &SpeakerOutput::get_status_callback,
        this,
        std::placeholders::_1,
        std::placeholders::_2));

    gain_service_ =
      this->create_service<SetSpeakerGain>(
      "/speaker/set_gain",
      std::bind(
        &SpeakerOutput::set_gain_callback,
        this,
        std::placeholders::_1,
        std::placeholders::_2));

    mute_service_ =
      this->create_service<SetSpeakerMute>(
      "/speaker/set_mute",
      std::bind(
        &SpeakerOutput::set_mute_callback,
        this,
        std::placeholders::_1,
        std::placeholders::_2));

    stop_service_ =
      this->create_service<Trigger>(
      "/speaker/stop",
      std::bind(
        &SpeakerOutput::stop_callback,
        this,
        std::placeholders::_1,
        std::placeholders::_2));

    //
    // ------------------------------------------------------------
    // State publication timer
    // ------------------------------------------------------------
    //

    const auto state_period =
      std::chrono::duration_cast<std::chrono::nanoseconds>(
      std::chrono::duration<double>(
        1.0 / state_rate_hz_));

    state_timer_ =
      this->create_wall_timer(
      state_period,
      std::bind(
        &SpeakerOutput::publish_state,
        this));

    //
    // ------------------------------------------------------------
    // Playback worker
    // ------------------------------------------------------------
    //

    playback_worker_thread_ =
      std::thread(
      &SpeakerOutput::playback_worker,
      this);

    RCLCPP_INFO(
      this->get_logger(),
      "Layer 02-07 speaker_output started");

    RCLCPP_INFO(
      this->get_logger(),
      "PCM contract: %u Hz, %u channel(s), %u samples/channel, %s",
      sample_rate_,
      static_cast<unsigned int>(channels_),
      samples_per_channel_,
      encoding_.c_str());

    RCLCPP_INFO(
      this->get_logger(),
      "Queue: max=%zu frames, max_frame_age=%ld ms",
      max_queue_frames_,
      static_cast<long>(max_frame_age_ms_));

    RCLCPP_INFO(
      this->get_logger(),
      "Layer 02-07.06 backend=%s device=%s connected=%s",
      backend_parameter_.c_str(),
      backend_config_.device.c_str(),
      device_connected_ ? "true" : "false");
  }

  ~SpeakerOutput() override
  {
    //
    // Invalidate any frame currently outside the queue.
    //

    {
      std::lock_guard<std::mutex> lock(
        state_mutex_);

      shutdown_requested_ = true;

      ++stop_epoch_;

      audio_queue_.clear();

      playback_active_ = false;
    }

    queue_cv_.notify_all();

    //
    // Wait for playback worker to stop.
    //

    if (playback_worker_thread_.joinable()) {
      playback_worker_thread_.join();
    }

    //
    // Layer 02-07.05:
    // Close backend if a later implementation instantiated one.
    //

    {
      std::lock_guard<std::mutex> backend_lock(
        backend_mutex_);

      if (backend_) {
        backend_->close();
      }
    }
  }

private:
  //
  // ============================================================
  // PCM contract helpers
  // ============================================================
  //

  std::size_t expected_payload_bytes() const
  {
    //
    // S16_LE:
    // 2 bytes per sample.
    //

    constexpr std::size_t bytes_per_sample = 2U;

    return
      static_cast<std::size_t>(
      samples_per_channel_) *
      static_cast<std::size_t>(
      channels_) *
      bytes_per_sample;
  }

  bool timestamp_is_zero(
    const AudioFrame & frame) const
  {
    return
      frame.header.stamp.sec == 0 &&
      frame.header.stamp.nanosec == 0U;
  }

  //
  // ============================================================
  // Audio callback
  // ============================================================
  //

  void audio_callback(
    const AudioFrame::SharedPtr msg)
  {
    if (!msg) {
      return;
    }

    //
    // frames_received means:
    //
    // every ROS message that reached this callback,
    // whether valid or invalid.
    //

    {
      std::lock_guard<std::mutex> lock(
        state_mutex_);

      ++frames_received_;
    }

    //
    // ----------------------------------------------------------
    // PCM format validation
    // ----------------------------------------------------------
    //

    if (msg->sample_rate != sample_rate_) {
      reject_frame(
        "sample_rate mismatch");

      return;
    }

    if (msg->channels != channels_) {
      reject_frame(
        "channel count mismatch");

      return;
    }

    if (
      msg->samples_per_channel !=
      samples_per_channel_)
    {
      reject_frame(
        "samples_per_channel mismatch");

      return;
    }

    if (msg->encoding != encoding_) {
      reject_frame(
        "encoding mismatch");

      return;
    }

    const std::size_t expected_bytes =
      expected_payload_bytes();

    if (msg->data.size() != expected_bytes) {
      reject_frame(
        "PCM payload size mismatch");

      return;
    }

    //
    // ----------------------------------------------------------
    // Timestamp validation
    // ----------------------------------------------------------
    //

    if (timestamp_is_zero(*msg)) {
      reject_frame(
        "zero timestamp");

      return;
    }

    const rclcpp::Time now =
      this->get_clock()->now();

    const rclcpp::Time frame_time(
      msg->header.stamp,
      now.get_clock_type());

    const rclcpp::Duration age =
      now - frame_time;

    const int64_t age_ns =
      age.nanoseconds();

    const int64_t max_age_ns =
      max_frame_age_ms_ *
      1000000LL;

    //
    // Old frame.
    //

    if (age_ns > max_age_ns) {
      {
        std::lock_guard<std::mutex> lock(
          state_mutex_);

        ++stale_frames_;
        ++dropped_frames_;
      }

      return;
    }

    //
    // Frame timestamp too far in the future.
    //
    // We use the same 200 ms tolerance currently frozen
    // for Layer 02-07.
    //

    if (age_ns < -max_age_ns) {
      reject_frame(
        "future timestamp");

      return;
    }

    //
    // ----------------------------------------------------------
    // Bounded application queue
    // ----------------------------------------------------------
    //

    {
      std::lock_guard<std::mutex> lock(
        state_mutex_);

      //
      // DROP_OLDEST policy.
      //

      if (
        audio_queue_.size() >=
        max_queue_frames_)
      {
        audio_queue_.pop_front();

        ++dropped_frames_;
      }

      audio_queue_.push_back(*msg);
    }

    queue_cv_.notify_one();
  }

  //
  // ============================================================
  // Rejected-frame helper
  // ============================================================
  //

  void reject_frame(
    const std::string & reason)
  {
    {
      std::lock_guard<std::mutex> lock(
        state_mutex_);

      ++dropped_frames_;
    }

    RCLCPP_WARN_THROTTLE(
      this->get_logger(),
      *this->get_clock(),
      2000,
      "Rejected /speaker/audio/playback frame: %s",
      reason.c_str());
  }

  //
  // ============================================================
  // Layer 02-07.05
  //
  // Processed PCM -> SpeakerBackend boundary
  // ============================================================
  //

  bool ensure_backend_ready_locked()
  {
    if (!backend_)
    {
      return false;
    }

    if (
      backend_->is_open() &&
      backend_->healthy())
    {
      return true;
    }

    //
    // Virtual backend should already be open.
    //
    // Reconnection logic belongs only to ALSA.
    //
    if (backend_parameter_ != "alsa")
    {
      return false;
    }

    const auto current_time =
      std::chrono::steady_clock::now();

    if (have_reconnect_attempt_time_)
    {
      const auto elapsed_ms =
        std::chrono::duration_cast<
        std::chrono::milliseconds>(
          current_time -
          last_reconnect_attempt_time_
        ).count();

      if (
        elapsed_ms <
        reconnect_period_ms_)
      {
        return false;
      }
    }

    have_reconnect_attempt_time_ =
      true;

    last_reconnect_attempt_time_ =
      current_time;

    std::string error;

    if (!backend_->open(error))
    {
      {
        std::lock_guard<std::mutex> lock(
          state_mutex_);

        device_connected_ =
          false;

        playback_active_ =
          false;

        status_ =
          "ALSA_DISCONNECTED_RETRYING";
      }

      RCLCPP_WARN(
        get_logger(),
        "ALSA reconnect failed for '%s': %s",
        backend_config_.device.c_str(),
        error.c_str());

      return false;
    }

    {
      std::lock_guard<std::mutex> lock(
        state_mutex_);

      device_connected_ =
        true;

      playback_active_ =
        false;

      ++reconnect_count_;

      status_ =
        "ALSA_BACKEND_READY";

      have_reconnect_attempt_time_ =
        false;
    }

    RCLCPP_INFO(
      get_logger(),
      "ALSA reconnect succeeded for '%s'",
      backend_config_.device.c_str());

    return true;
  }



  void write_processed_frame_to_backend(
    const std::vector<uint8_t> & pcm,
    uint64_t frame_stop_epoch)
  {
    //
    // IMPORTANT:
    //
    // During 02-07.05 backend_ is intentionally nullptr.
    //
    // Therefore this function currently stops here.
    //
    // 02-07.06 will instantiate VirtualSpeakerBackend.
    // 02-07.10 will instantiate AlsaSpeakerBackend.
    //

    if (!backend_) {
      return;
    }

    //
    // Backend operations have their own mutex.
    //
    // Do NOT hold state_mutex_ while performing a potentially
    // blocking hardware call.
    //

    std::lock_guard<std::mutex> backend_lock(
      backend_mutex_);

    if (!ensure_backend_ready_locked())
    {
      return;
    }


    //
    // Check stop epoch immediately before crossing the backend
    // boundary.
    //
    // If /speaker/stop happened after this frame was dequeued,
    // this frame must not be passed to the backend.
    //

    {
      std::lock_guard<std::mutex> state_lock(
        state_mutex_);

      if (
        frame_stop_epoch !=
        stop_epoch_)
      {
        return;
      }
    }

    //
    // Hardware-independent backend call.
    //
    // This is the important Layer 02-07.05 abstraction.
    //

    const SpeakerWriteResult write_result =
      backend_->write(
      pcm.data(),
      pcm.size());

    //
    // Hardware call is finished.
    //
    // Update ROS-visible counters/state according to the
    // backend result.
    //

    std::lock_guard<std::mutex> state_lock(
      state_mutex_);

    switch (write_result.status)
    {
      case SpeakerWriteStatus::OK:
      {
        //
        // Count the frame as played only when the complete PCM
        // payload was consumed.
        //

        if (
          write_result.bytes_consumed ==
          pcm.size())
        {
          ++frames_played_;

          device_connected_ = true;
          playback_active_ = true;

          status_ =
            backend_parameter_ == "alsa" ?
            "ALSA_BACKEND_READY" :
            "VIRTUAL_BACKEND_READY";
        } else {
          ++dropped_frames_;

          playback_active_ = false;
        }

        break;
      }

      case SpeakerWriteStatus::UNDERRUN:
      {
        ++underrun_count_;

        device_connected_ =
          backend_->is_open() &&
          backend_->healthy();

        playback_active_ =
          false;

        status_ =
          device_connected_ ?
          "ALSA_BACKEND_READY" :
          "ALSA_DISCONNECTED_RETRYING";

        break;
      }

      case SpeakerWriteStatus::DISCONNECTED:
      {
        device_connected_ = false;

        playback_active_ = false;

        status_ =
          backend_parameter_ == "alsa" ?
          "ALSA_DISCONNECTED_RETRYING" :
          "BACKEND_DISCONNECTED";

        break;
      }

      case SpeakerWriteStatus::NOT_OPEN:
      {
        device_connected_ = false;

        playback_active_ = false;

        status_ =
          backend_parameter_ == "alsa" ?
          "ALSA_DISCONNECTED_RETRYING" :
          "BACKEND_NOT_OPEN";

        break;
      }

      case SpeakerWriteStatus::INVALID_ARGUMENT:
      {
        ++dropped_frames_;

        playback_active_ = false;

        status_ =
          "BACKEND_INVALID_ARGUMENT";

        break;
      }

      case SpeakerWriteStatus::IO_ERROR:
      default:
      {
        device_connected_ =
          false;

        playback_active_ =
          false;

        status_ =
          backend_parameter_ == "alsa" ?
          "ALSA_DISCONNECTED_RETRYING" :
          "BACKEND_IO_ERROR";

        break;
      }
    }
  }

  //
  // ============================================================
  // Playback worker
  // ============================================================
  //

  void playback_worker()
  {
    while (true)
    {
      AudioFrame frame;

      double frame_gain = 1.0;

      bool frame_muted = false;

      uint64_t frame_stop_epoch = 0U;

      //
      // --------------------------------------------------------
      // Wait for one queued frame
      // --------------------------------------------------------
      //

      {
        std::unique_lock<std::mutex> lock(
          state_mutex_);

        queue_cv_.wait(
          lock,
          [this]()
          {
            return
              shutdown_requested_ ||
              !audio_queue_.empty();
          });

        if (
          shutdown_requested_ &&
          audio_queue_.empty())
        {
          break;
        }

        if (audio_queue_.empty()) {
          continue;
        }

        frame =
          std::move(
          audio_queue_.front());

        audio_queue_.pop_front();

        //
        // Snapshot software audio controls at the time
        // this frame leaves the queue.
        //

        frame_gain =
          gain_;

        frame_muted =
          muted_;

        //
        // Snapshot stop generation.
        //

        frame_stop_epoch =
          stop_epoch_;
      }

      //
      // --------------------------------------------------------
      // PCM processing
      // --------------------------------------------------------
      //
      // PcmProcessor modifies frame.data in place.
      //
      // Example:
      //
      // input sample = 10000
      // gain = 0.7
      //
      // frame.data after processing = 7000
      //

      PcmProcessResult process_result;

      try {
        process_result =
          PcmProcessor::process_s16_le(
          frame.data,
          frame_gain,
          frame_muted);
      } catch (
        const std::exception & exception)
      {
        {
          std::lock_guard<std::mutex> lock(
            state_mutex_);

          ++dropped_frames_;
        }

        RCLCPP_ERROR(
          this->get_logger(),
          "PCM processing failed: %s",
          exception.what());

        continue;
      }

      //
      // --------------------------------------------------------
      // Stop-epoch check after PCM processing
      // --------------------------------------------------------
      //

      {
        std::lock_guard<std::mutex> lock(
          state_mutex_);

        //
        // /speaker/stop happened while this frame was outside
        // the queue and being processed.
        //
        // Do not allow it to proceed toward the backend.
        //

        if (
          frame_stop_epoch !=
          stop_epoch_)
        {
          continue;
        }

        ++frames_processed_internal_;

        last_processed_peak_internal_ =
          process_result.peak_abs;

        last_processed_rms_internal_ =
          process_result.rms;
      }

      //
      // --------------------------------------------------------
      // NEW IN 02-07.05
      //
      // Cross the hardware-independent SpeakerBackend boundary.
      // --------------------------------------------------------
      //

      write_processed_frame_to_backend(
        frame.data,
        frame_stop_epoch);
    }
  }

  //
  // ============================================================
  // /speaker/get_status
  // ============================================================
  //

  void get_status_callback(
    const std::shared_ptr<
      SpeakerStatus::Request> request,
    std::shared_ptr<
      SpeakerStatus::Response> response)
  {
    (void)request;

    std::lock_guard<std::mutex> lock(
      state_mutex_);

    response->success = true;

    response->device_connected =
      device_connected_;

    response->playback_active =
      playback_active_;

    response->muted =
      muted_;

    response->gain =
      static_cast<float>(
      gain_);

    response->queue_frames =
      static_cast<uint32_t>(
      audio_queue_.size());

    response->frames_received =
      frames_received_;

    response->frames_played =
      frames_played_;

    response->dropped_frames =
      dropped_frames_;

    response->stale_frames =
      stale_frames_;

    response->underrun_count =
      underrun_count_;

    response->reconnect_count =
      reconnect_count_;

    response->sample_rate =
      sample_rate_;

    response->channels =
      channels_;

    response->samples_per_channel =
      samples_per_channel_;

    response->encoding =
      encoding_;

    response->backend =
      backend_parameter_;

    response->device =
      backend_config_.device;

    response->status =
      status_;

    std::ostringstream message;

    message
      << "PCM worker healthy; "
      << "processed_frames="
      << frames_processed_internal_
      << ", last_peak="
      << last_processed_peak_internal_
      << ", last_rms="
      << std::fixed
      << std::setprecision(3)
      << last_processed_rms_internal_
      << ", frames_played="
      << frames_played_;

    message
      << "; backend="
      << backend_parameter_
      << "; device="
      << backend_config_.device
      << "; status="
      << status_;

    response->message =
      message.str();
  }

  //
  // ============================================================
  // /speaker/set_gain
  // ============================================================
  //

  void set_gain_callback(
    const std::shared_ptr<
      SetSpeakerGain::Request> request,
    std::shared_ptr<
      SetSpeakerGain::Response> response)
  {
    const double requested_gain =
      static_cast<double>(
      request->gain);

    if (
      !std::isfinite(requested_gain) ||
      requested_gain < 0.0 ||
      requested_gain > 1.0)
    {
      response->success = false;

      {
        std::lock_guard<std::mutex> lock(
          state_mutex_);

        response->applied_gain =
          static_cast<float>(
          gain_);
      }

      response->message =
        "gain must be in range 0.0 .. 1.0";

      return;
    }

    {
      std::lock_guard<std::mutex> lock(
        state_mutex_);

      gain_ =
        requested_gain;

      response->applied_gain =
        static_cast<float>(
        gain_);
    }

    response->success = true;

    response->message =
      "speaker gain updated";
  }

  //
  // ============================================================
  // /speaker/set_mute
  // ============================================================
  //

  void set_mute_callback(
    const std::shared_ptr<
      SetSpeakerMute::Request> request,
    std::shared_ptr<
      SetSpeakerMute::Response> response)
  {
    {
      std::lock_guard<std::mutex> lock(
        state_mutex_);

      muted_ =
        request->mute;

      response->muted =
        muted_;
    }

    response->success = true;

    response->message =
      muted_ ?
      "speaker muted" :
      "speaker unmuted";
  }

  //
  // ============================================================
  // /speaker/stop
  // ============================================================
  //

  void stop_callback(
    const std::shared_ptr<
      Trigger::Request> request,
    std::shared_ptr<
      Trigger::Response> response)
  {
    (void)request;

    //
    // ----------------------------------------------------------
    // First invalidate application-side audio.
    // ----------------------------------------------------------
    //

    {
      std::lock_guard<std::mutex> lock(
        state_mutex_);

      //
      // Every frame already dequeued by the worker contains the
      // old epoch and will therefore fail its epoch check.
      //

      ++stop_epoch_;

      audio_queue_.clear();

      playback_active_ = false;

      last_processed_peak_internal_ = 0;

      last_processed_rms_internal_ = 0.0;
    }

    queue_cv_.notify_all();

    //
    // ----------------------------------------------------------
    // Then flush future backend/device audio.
    //
    // IMPORTANT:
    // state_mutex_ is NOT held while calling backend->flush().
    // ----------------------------------------------------------
    //

    if (backend_) {
      std::string flush_message;

      std::lock_guard<std::mutex> backend_lock(
        backend_mutex_);

      backend_->flush(
        flush_message);
    }

    response->success = true;

    response->message =
      "speaker processing queue flushed; "
      "current pre-backend frame invalidated";
  }

  //
  // ============================================================
  // /speaker/state publisher
  // ============================================================
  //

  void publish_state()
  {
    SpeakerState state;

    state.header.stamp =
      this->get_clock()->now();

    state.header.frame_id =
      "speaker_output";

    {
      std::lock_guard<std::mutex> lock(
        state_mutex_);

      state.device_connected =
        device_connected_;

      state.playback_active =
        playback_active_;

      state.muted =
        muted_;

      state.gain =
        static_cast<float>(
        gain_);

      state.queue_frames =
        static_cast<uint32_t>(
        audio_queue_.size());

      state.frames_received =
        frames_received_;

      state.frames_played =
        frames_played_;

      state.dropped_frames =
        dropped_frames_;

      state.stale_frames =
        stale_frames_;

      state.underrun_count =
        underrun_count_;

      state.reconnect_count =
        reconnect_count_;

      state.sample_rate =
        sample_rate_;

      state.channels =
        channels_;

      state.samples_per_channel =
        samples_per_channel_;

      state.encoding =
        encoding_;

      state.backend =
        backend_parameter_;

      state.device =
        backend_config_.device;

      state.status =
        status_;
    }

    state_publisher_->publish(
      state);
  }

  //
  // ============================================================
  // ROS interfaces
  // ============================================================
  //

  rclcpp::Subscription<AudioFrame>::SharedPtr
    audio_subscription_;

  rclcpp::Publisher<SpeakerState>::SharedPtr
    state_publisher_;

  rclcpp::Service<SpeakerStatus>::SharedPtr
    status_service_;

  rclcpp::Service<SetSpeakerGain>::SharedPtr
    gain_service_;

  rclcpp::Service<SetSpeakerMute>::SharedPtr
    mute_service_;

  rclcpp::Service<Trigger>::SharedPtr
    stop_service_;

  rclcpp::TimerBase::SharedPtr
    state_timer_;

  //
  // ============================================================
  // Configuration
  // ============================================================
  //

  std::string backend_parameter_{
    "virtual"};

  uint32_t sample_rate_{
    16000U};

  uint16_t channels_{
    1U};

  uint32_t samples_per_channel_{
    320U};

  std::string encoding_{
    "S16_LE"};

  double gain_{
    0.70};

  bool muted_{
    false};

  std::size_t max_queue_frames_{
    10U};

  int64_t max_frame_age_ms_{
    200};

  std::string alsa_device_{
    "default"};

  int64_t reconnect_period_ms_{
    1000};

  double state_rate_hz_{
    10.0};

  //
  // ============================================================
  // Application state
  // ============================================================
  //

  std::mutex state_mutex_;

  std::condition_variable queue_cv_;

  std::deque<AudioFrame>
    audio_queue_;

  bool shutdown_requested_{
    false};

  uint64_t stop_epoch_{
    0U};

  //
  // ============================================================
  // Playback worker
  // ============================================================
  //

  std::thread
    playback_worker_thread_;

  //
  // ============================================================
  // Layer 02-07.05 SpeakerBackend ownership
  // ============================================================
  //
  // CURRENT:
  //
  // backend_ == nullptr
  //
  // FUTURE 02-07.06:
  //
  // backend_ =
  //   std::make_unique<VirtualSpeakerBackend>();
  //
  // FUTURE 02-07.10:
  //
  // backend_ =
  //   std::make_unique<AlsaSpeakerBackend>();
  //

  std::unique_ptr<SpeakerBackend>
    backend_;

  bool have_reconnect_attempt_time_{
    false};

  std::chrono::steady_clock::time_point
    last_reconnect_attempt_time_{};



  std::mutex
    backend_mutex_;

  SpeakerBackendConfig
    backend_config_;

  //
  // ============================================================
  // Public counters
  // ============================================================
  //

  uint64_t frames_received_{
    0U};

  uint64_t frames_played_{
    0U};

  uint64_t dropped_frames_{
    0U};

  uint64_t stale_frames_{
    0U};

  uint64_t underrun_count_{
    0U};

  uint64_t reconnect_count_{
    0U};

  //
  // ============================================================
  // Public state
  // ============================================================
  //

  bool device_connected_{
    false};

  bool playback_active_{
    false};

  std::string status_{
    "STARTING"};

  //
  // ============================================================
  // Internal 02-07.04 PCM processing telemetry
  // ============================================================
  //

  uint64_t frames_processed_internal_{
    0U};

  int32_t last_processed_peak_internal_{
    0};

  double last_processed_rms_internal_{
    0.0};
};

}  // namespace humanoid_speaker

//
// =============================================================
// main()
// =============================================================
//

int main(
  int argc,
  char * argv[])
{
  rclcpp::init(
    argc,
    argv);

  auto node =
    std::make_shared<
    humanoid_speaker::SpeakerOutput>();

  rclcpp::spin(
    node);

  rclcpp::shutdown();

  return 0;
}
