#include <chrono>
#include <cstdint>
#include <deque>
#include <functional>
#include <memory>
#include <mutex>
#include <stdexcept>
#include <string>

#include "rclcpp/rclcpp.hpp"

#include "std_srvs/srv/trigger.hpp"

#include "humanoid_audio_msgs/msg/audio_frame.hpp"
#include "humanoid_audio_msgs/msg/speaker_state.hpp"

#include "humanoid_audio_msgs/srv/set_speaker_gain.hpp"
#include "humanoid_audio_msgs/srv/set_speaker_mute.hpp"
#include "humanoid_audio_msgs/srv/speaker_status.hpp"


class SpeakerOutput : public rclcpp::Node
{
public:
  using AudioFrame = humanoid_audio_msgs::msg::AudioFrame;

  SpeakerOutput()
  : Node("speaker_output")
  {
    declare_parameters();
    load_parameters();
    validate_parameters();

    create_ros_interfaces();

    RCLCPP_INFO(
      get_logger(),
      "Layer 02-07.03 speaker_output started");

    RCLCPP_INFO(
      get_logger(),
      "PCM contract: %d Hz, %d channel(s), "
      "%d samples/channel, %s, %zu bytes/frame",
      sample_rate_,
      channels_,
      samples_per_channel_,
      encoding_.c_str(),
      expected_payload_bytes());

    RCLCPP_INFO(
      get_logger(),
      "Input age limit: %d ms",
      max_frame_age_ms_);

    RCLCPP_INFO(
      get_logger(),
      "Playback queue capacity: %d frame(s), "
      "drop policy=DROP_OLDEST",
      max_queue_frames_);

    RCLCPP_INFO(
      get_logger(),
      "Configured backend='%s', device='%s'",
      backend_.c_str(),
      alsa_device_.c_str());

    RCLCPP_WARN(
      get_logger(),
      "02-07.03 has no playback backend yet. "
      "Accepted frames remain in the bounded queue; "
      "device_connected=false and frames_played=0 are expected.");
  }

private:
  enum class ValidationResult
  {
    OK,
    WRONG_SAMPLE_RATE,
    WRONG_CHANNELS,
    WRONG_SAMPLES_PER_CHANNEL,
    WRONG_ENCODING,
    WRONG_PAYLOAD_SIZE,
    ZERO_TIMESTAMP,
    STALE_TIMESTAMP,
    FUTURE_TIMESTAMP
  };


  void declare_parameters()
  {
    declare_parameter<std::string>("backend", "virtual");

    declare_parameter<int>("sample_rate", 16000);
    declare_parameter<int>("channels", 1);
    declare_parameter<int>("samples_per_channel", 320);
    declare_parameter<std::string>("encoding", "S16_LE");

    declare_parameter<double>("gain", 0.70);
    declare_parameter<bool>("mute", false);

    declare_parameter<int>("max_queue_frames", 10);
    declare_parameter<int>("max_frame_age_ms", 200);

    declare_parameter<std::string>("alsa_device", "default");
    declare_parameter<int>("reconnect_period_ms", 1000);

    declare_parameter<double>("state_rate_hz", 10.0);
  }


  void load_parameters()
  {
    backend_ = get_parameter("backend").as_string();

    sample_rate_ =
      static_cast<int>(
      get_parameter("sample_rate").as_int());

    channels_ =
      static_cast<int>(
      get_parameter("channels").as_int());

    samples_per_channel_ =
      static_cast<int>(
      get_parameter("samples_per_channel").as_int());

    encoding_ =
      get_parameter("encoding").as_string();

    gain_ =
      get_parameter("gain").as_double();

    muted_ =
      get_parameter("mute").as_bool();

    max_queue_frames_ =
      static_cast<int>(
      get_parameter("max_queue_frames").as_int());

    max_frame_age_ms_ =
      static_cast<int>(
      get_parameter("max_frame_age_ms").as_int());

    alsa_device_ =
      get_parameter("alsa_device").as_string();

    reconnect_period_ms_ =
      static_cast<int>(
      get_parameter("reconnect_period_ms").as_int());

    state_rate_hz_ =
      get_parameter("state_rate_hz").as_double();
  }


  void validate_parameters()
  {
    if (backend_ != "virtual" &&
      backend_ != "alsa")
    {
      throw std::runtime_error(
              "backend must be 'virtual' or 'alsa'");
    }

    if (sample_rate_ <= 0) {
      throw std::runtime_error(
              "sample_rate must be greater than zero");
    }

    if (channels_ <= 0) {
      throw std::runtime_error(
              "channels must be greater than zero");
    }

    if (samples_per_channel_ <= 0) {
      throw std::runtime_error(
              "samples_per_channel must be greater than zero");
    }

    if (encoding_ != "S16_LE") {
      throw std::runtime_error(
              "02-07 currently supports only S16_LE");
    }

    if (gain_ < 0.0 || gain_ > 1.0) {
      throw std::runtime_error(
              "gain must be in range 0.0 ... 1.0");
    }

    if (max_queue_frames_ <= 0) {
      throw std::runtime_error(
              "max_queue_frames must be greater than zero");
    }

    if (max_frame_age_ms_ <= 0) {
      throw std::runtime_error(
              "max_frame_age_ms must be greater than zero");
    }

    if (alsa_device_.empty()) {
      throw std::runtime_error(
              "alsa_device cannot be empty");
    }

    if (reconnect_period_ms_ <= 0) {
      throw std::runtime_error(
              "reconnect_period_ms must be greater than zero");
    }

    if (state_rate_hz_ <= 0.0) {
      throw std::runtime_error(
              "state_rate_hz must be greater than zero");
    }
  }


  std::size_t expected_payload_bytes() const
  {
    /*
     * S16_LE = 16 bits = 2 bytes/sample.
     */
    constexpr std::size_t bytes_per_sample = 2U;

    return
      static_cast<std::size_t>(samples_per_channel_) *
      static_cast<std::size_t>(channels_) *
      bytes_per_sample;
  }


  void create_ros_interfaces()
  {
    auto playback_qos =
      rclcpp::QoS(rclcpp::KeepLast(5));

    playback_qos.reliable();
    playback_qos.durability_volatile();

    audio_sub_ =
      create_subscription<AudioFrame>(
      "/speaker/audio/playback",
      playback_qos,
      std::bind(
        &SpeakerOutput::audio_callback,
        this,
        std::placeholders::_1));


    auto state_qos =
      rclcpp::QoS(rclcpp::KeepLast(1));

    state_qos.reliable();
    state_qos.durability_volatile();

    state_pub_ =
      create_publisher<
      humanoid_audio_msgs::msg::SpeakerState>(
      "/speaker/state",
      state_qos);


    status_service_ =
      create_service<
      humanoid_audio_msgs::srv::SpeakerStatus>(
      "/speaker/get_status",
      std::bind(
        &SpeakerOutput::status_callback,
        this,
        std::placeholders::_1,
        std::placeholders::_2));


    gain_service_ =
      create_service<
      humanoid_audio_msgs::srv::SetSpeakerGain>(
      "/speaker/set_gain",
      std::bind(
        &SpeakerOutput::gain_callback,
        this,
        std::placeholders::_1,
        std::placeholders::_2));


    mute_service_ =
      create_service<
      humanoid_audio_msgs::srv::SetSpeakerMute>(
      "/speaker/set_mute",
      std::bind(
        &SpeakerOutput::mute_callback,
        this,
        std::placeholders::_1,
        std::placeholders::_2));


    stop_service_ =
      create_service<std_srvs::srv::Trigger>(
      "/speaker/stop",
      std::bind(
        &SpeakerOutput::stop_callback,
        this,
        std::placeholders::_1,
        std::placeholders::_2));


    auto period_ms =
      static_cast<int64_t>(
      1000.0 / state_rate_hz_);

    if (period_ms < 1) {
      period_ms = 1;
    }

    state_timer_ =
      create_wall_timer(
      std::chrono::milliseconds(period_ms),
      std::bind(
        &SpeakerOutput::publish_state,
        this));
  }


  ValidationResult validate_audio_frame(
    const AudioFrame & msg,
    std::string & reason)
  {
    if (msg.sample_rate !=
      static_cast<uint32_t>(sample_rate_))
    {
      reason =
        "sample_rate=" +
        std::to_string(msg.sample_rate) +
        ", expected=" +
        std::to_string(sample_rate_);

      return ValidationResult::WRONG_SAMPLE_RATE;
    }


    if (msg.channels !=
      static_cast<uint16_t>(channels_))
    {
      reason =
        "channels=" +
        std::to_string(msg.channels) +
        ", expected=" +
        std::to_string(channels_);

      return ValidationResult::WRONG_CHANNELS;
    }


    if (msg.samples_per_channel !=
      static_cast<uint32_t>(samples_per_channel_))
    {
      reason =
        "samples_per_channel=" +
        std::to_string(msg.samples_per_channel) +
        ", expected=" +
        std::to_string(samples_per_channel_);

      return ValidationResult::
             WRONG_SAMPLES_PER_CHANNEL;
    }


    if (msg.encoding != encoding_) {
      reason =
        "encoding='" +
        msg.encoding +
        "', expected='" +
        encoding_ +
        "'";

      return ValidationResult::WRONG_ENCODING;
    }


    if (msg.data.size() !=
      expected_payload_bytes())
    {
      reason =
        "payload_bytes=" +
        std::to_string(msg.data.size()) +
        ", expected=" +
        std::to_string(expected_payload_bytes());

      return ValidationResult::WRONG_PAYLOAD_SIZE;
    }


    if (
      msg.header.stamp.sec == 0 &&
      msg.header.stamp.nanosec == 0)
    {
      reason =
        "header.stamp is zero";

      return ValidationResult::ZERO_TIMESTAMP;
    }


    const rclcpp::Time frame_time(
      msg.header.stamp);

    const rclcpp::Time current_time =
      now();

    const int64_t age_ns =
      (current_time - frame_time).nanoseconds();

    const int64_t limit_ns =
      static_cast<int64_t>(max_frame_age_ms_) *
      1000000LL;


    if (age_ns > limit_ns) {
      reason =
        "frame age=" +
        std::to_string(age_ns / 1000000LL) +
        " ms, max=" +
        std::to_string(max_frame_age_ms_) +
        " ms";

      return ValidationResult::STALE_TIMESTAMP;
    }


    /*
     * Use the same configured tolerance for
     * unexpectedly future-dated frames.
     *
     * Example:
     * max_frame_age_ms = 200
     *
     * A frame more than 200 ms into the future
     * is rejected.
     */
    if (age_ns < -limit_ns) {
      reason =
        "frame timestamp is " +
        std::to_string(
        (-age_ns) / 1000000LL) +
        " ms in the future";

      return ValidationResult::FUTURE_TIMESTAMP;
    }


    reason = "OK";

    return ValidationResult::OK;
  }


  bool is_stale_result(
    ValidationResult result) const
  {
    return
      result ==
      ValidationResult::STALE_TIMESTAMP;
  }


  void audio_callback(
    const AudioFrame::SharedPtr msg)
  {
    /*
     * frames_received means:
     * every frame reaching this ROS callback,
     * regardless of whether it is valid.
     */
    {
      std::lock_guard<std::mutex> lock(
        state_mutex_);

      ++frames_received_;
    }


    std::string validation_reason;

    const ValidationResult result =
      validate_audio_frame(
      *msg,
      validation_reason);


    if (result != ValidationResult::OK) {
      {
        std::lock_guard<std::mutex> lock(
          state_mutex_);

        ++dropped_frames_;

        if (is_stale_result(result)) {
          ++stale_frames_;
        }

        ++invalid_frames_internal_;
      }

      RCLCPP_WARN(
        get_logger(),
        "Rejected AudioFrame: %s",
        validation_reason.c_str());

      return;
    }


    bool dropped_oldest = false;

    {
      std::lock_guard<std::mutex> lock(
        state_mutex_);

      /*
       * Queue is strictly bounded.
       *
       * When full, remove the oldest audio so
       * newer speech is preferred over stale speech.
       */
      if (
        playback_queue_.size() >=
        static_cast<std::size_t>(
        max_queue_frames_))
      {
        playback_queue_.pop_front();

        ++dropped_frames_;
        ++queue_overflow_drops_internal_;

        dropped_oldest = true;
      }

      playback_queue_.push_back(*msg);

      queue_frames_ =
        static_cast<uint32_t>(
        playback_queue_.size());
    }


    if (dropped_oldest) {
      RCLCPP_WARN(
        get_logger(),
        "Playback queue full: dropped oldest frame; "
        "capacity=%d",
        max_queue_frames_);
    }
  }


  void publish_state()
  {
    humanoid_audio_msgs::msg::SpeakerState state;

    state.header.stamp = now();
    state.header.frame_id = "speaker";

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
        static_cast<float>(gain_);

      state.queue_frames =
        queue_frames_;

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
        static_cast<uint32_t>(
        sample_rate_);

      state.channels =
        static_cast<uint16_t>(
        channels_);

      state.samples_per_channel =
        static_cast<uint32_t>(
        samples_per_channel_);

      state.encoding =
        encoding_;

      state.backend =
        backend_;

      state.device =
        alsa_device_;

      state.status =
        status_;
    }

    state_pub_->publish(state);
  }


  void status_callback(
    const std::shared_ptr<
      humanoid_audio_msgs::srv::
      SpeakerStatus::Request> request,
    std::shared_ptr<
      humanoid_audio_msgs::srv::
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
      static_cast<float>(gain_);

    response->queue_frames =
      queue_frames_;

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
      static_cast<uint32_t>(
      sample_rate_);

    response->channels =
      static_cast<uint16_t>(
      channels_);

    response->samples_per_channel =
      static_cast<uint32_t>(
      samples_per_channel_);

    response->encoding =
      encoding_;

    response->backend =
      backend_;

    response->device =
      alsa_device_;

    response->status =
      status_;

    response->message =
      "PCM validation and bounded queue healthy; "
      "playback backend is not implemented yet";
  }


  void gain_callback(
    const std::shared_ptr<
      humanoid_audio_msgs::srv::
      SetSpeakerGain::Request> request,
    std::shared_ptr<
      humanoid_audio_msgs::srv::
      SetSpeakerGain::Response> response)
  {
    std::lock_guard<std::mutex> lock(
      state_mutex_);

    if (
      request->gain < 0.0F ||
      request->gain > 1.0F)
    {
      response->success = false;

      response->applied_gain =
        static_cast<float>(gain_);

      response->message =
        "gain rejected: valid range "
        "is 0.0 ... 1.0";

      return;
    }

    gain_ =
      static_cast<double>(
      request->gain);

    response->success = true;

    response->applied_gain =
      request->gain;

    response->message =
      "speaker software gain updated";

    RCLCPP_INFO(
      get_logger(),
      "Speaker gain set to %.3f",
      gain_);
  }


  void mute_callback(
    const std::shared_ptr<
      humanoid_audio_msgs::srv::
      SetSpeakerMute::Request> request,
    std::shared_ptr<
      humanoid_audio_msgs::srv::
      SetSpeakerMute::Response> response)
  {
    std::lock_guard<std::mutex> lock(
      state_mutex_);

    muted_ =
      request->mute;

    response->success = true;

    response->muted =
      muted_;

    response->message =
      muted_ ?
      "speaker muted" :
      "speaker unmuted";

    RCLCPP_INFO(
      get_logger(),
      "Speaker mute = %s",
      muted_ ? "true" : "false");
  }


  void stop_callback(
    const std::shared_ptr<
      std_srvs::srv::Trigger::Request> request,
    std::shared_ptr<
      std_srvs::srv::Trigger::Response> response)
  {
    (void)request;

    std::lock_guard<std::mutex> lock(
      state_mutex_);

    playback_queue_.clear();

    queue_frames_ = 0;

    playback_active_ = false;

    response->success = true;

    response->message =
      "speaker queue cleared; "
      "no playback backend exists yet";

    RCLCPP_INFO(
      get_logger(),
      "Speaker stop requested: "
      "playback queue cleared");
  }


  std::mutex state_mutex_;

  std::deque<AudioFrame>
  playback_queue_;


  std::string backend_;
  std::string encoding_;
  std::string alsa_device_;

  int sample_rate_{16000};
  int channels_{1};
  int samples_per_channel_{320};

  double gain_{0.70};
  bool muted_{false};

  int max_queue_frames_{10};
  int max_frame_age_ms_{200};

  int reconnect_period_ms_{1000};
  double state_rate_hz_{10.0};


  bool device_connected_{false};
  bool playback_active_{false};

  uint32_t queue_frames_{0};

  uint64_t frames_received_{0};
  uint64_t frames_played_{0};

  uint64_t dropped_frames_{0};
  uint64_t stale_frames_{0};

  uint64_t underrun_count_{0};
  uint64_t reconnect_count_{0};


  /*
   * Internal counters are intentionally not part
   * of the frozen SpeakerState interface.
   */
  uint64_t invalid_frames_internal_{0};
  uint64_t queue_overflow_drops_internal_{0};


  std::string status_{
    "QUEUE_READY_BACKEND_NOT_IMPLEMENTED"};


  rclcpp::Subscription<
    AudioFrame>::SharedPtr
  audio_sub_;

  rclcpp::Publisher<
    humanoid_audio_msgs::msg::
    SpeakerState>::SharedPtr
  state_pub_;

  rclcpp::Service<
    humanoid_audio_msgs::srv::
    SpeakerStatus>::SharedPtr
  status_service_;

  rclcpp::Service<
    humanoid_audio_msgs::srv::
    SetSpeakerGain>::SharedPtr
  gain_service_;

  rclcpp::Service<
    humanoid_audio_msgs::srv::
    SetSpeakerMute>::SharedPtr
  mute_service_;

  rclcpp::Service<
    std_srvs::srv::Trigger>::SharedPtr
  stop_service_;

  rclcpp::TimerBase::SharedPtr
  state_timer_;
};


int main(int argc, char * argv[])
{
  rclcpp::init(argc, argv);

  try {
    auto node =
      std::make_shared<SpeakerOutput>();

    rclcpp::spin(node);

  } catch (const std::exception & e) {

    RCLCPP_FATAL(
      rclcpp::get_logger(
        "speaker_output"),
      "Fatal startup error: %s",
      e.what());

    rclcpp::shutdown();

    return 2;
  }

  rclcpp::shutdown();

  return 0;
}
