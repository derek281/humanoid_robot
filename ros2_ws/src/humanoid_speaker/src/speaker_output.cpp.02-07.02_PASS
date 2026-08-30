#include <chrono>
#include <cstdint>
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
  SpeakerOutput()
  : Node("speaker_output")
  {
    declare_parameters();
    load_parameters();
    validate_parameters();
    create_ros_interfaces();

    RCLCPP_INFO(get_logger(), "Layer 02-07 speaker_output core started");
    RCLCPP_INFO(
      get_logger(),
      "PCM contract: %d Hz, %d channel(s), %d samples/channel, %s",
      sample_rate_, channels_, samples_per_channel_, encoding_.c_str());
    RCLCPP_INFO(
      get_logger(),
      "Configured backend='%s', device='%s'",
      backend_.c_str(), alsa_device_.c_str());
    RCLCPP_WARN(
      get_logger(),
      "02-07.02 core mode: no speaker backend is active yet. "
      "device_connected=false and frames_played=0 are expected.");
  }

private:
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
    sample_rate_ = static_cast<int>(get_parameter("sample_rate").as_int());
    channels_ = static_cast<int>(get_parameter("channels").as_int());
    samples_per_channel_ =
      static_cast<int>(get_parameter("samples_per_channel").as_int());
    encoding_ = get_parameter("encoding").as_string();
    gain_ = get_parameter("gain").as_double();
    muted_ = get_parameter("mute").as_bool();
    max_queue_frames_ =
      static_cast<int>(get_parameter("max_queue_frames").as_int());
    max_frame_age_ms_ =
      static_cast<int>(get_parameter("max_frame_age_ms").as_int());
    alsa_device_ = get_parameter("alsa_device").as_string();
    reconnect_period_ms_ =
      static_cast<int>(get_parameter("reconnect_period_ms").as_int());
    state_rate_hz_ = get_parameter("state_rate_hz").as_double();
  }

  void validate_parameters()
  {
    if (backend_ != "virtual" && backend_ != "alsa") {
      throw std::runtime_error("Parameter 'backend' must be 'virtual' or 'alsa'");
    }
    if (sample_rate_ <= 0) {
      throw std::runtime_error("sample_rate must be greater than zero");
    }
    if (channels_ <= 0) {
      throw std::runtime_error("channels must be greater than zero");
    }
    if (samples_per_channel_ <= 0) {
      throw std::runtime_error("samples_per_channel must be greater than zero");
    }
    if (encoding_ != "S16_LE") {
      throw std::runtime_error("02-07 currently supports only S16_LE");
    }
    if (gain_ < 0.0 || gain_ > 1.0) {
      throw std::runtime_error("gain must be in range 0.0 ... 1.0");
    }
    if (max_queue_frames_ <= 0) {
      throw std::runtime_error("max_queue_frames must be greater than zero");
    }
    if (max_frame_age_ms_ <= 0) {
      throw std::runtime_error("max_frame_age_ms must be greater than zero");
    }
    if (alsa_device_.empty()) {
      throw std::runtime_error("alsa_device cannot be empty");
    }
    if (reconnect_period_ms_ <= 0) {
      throw std::runtime_error("reconnect_period_ms must be greater than zero");
    }
    if (state_rate_hz_ <= 0.0) {
      throw std::runtime_error("state_rate_hz must be greater than zero");
    }
  }

  void create_ros_interfaces()
  {
    auto playback_qos = rclcpp::QoS(rclcpp::KeepLast(5));
    playback_qos.reliable();
    playback_qos.durability_volatile();

    audio_sub_ = create_subscription<humanoid_audio_msgs::msg::AudioFrame>(
      "/speaker/audio/playback",
      playback_qos,
      std::bind(&SpeakerOutput::audio_callback, this, std::placeholders::_1));

    auto state_qos = rclcpp::QoS(rclcpp::KeepLast(1));
    state_qos.reliable();
    state_qos.durability_volatile();

    state_pub_ = create_publisher<humanoid_audio_msgs::msg::SpeakerState>(
      "/speaker/state", state_qos);

    status_service_ = create_service<humanoid_audio_msgs::srv::SpeakerStatus>(
      "/speaker/get_status",
      std::bind(
        &SpeakerOutput::status_callback,
        this,
        std::placeholders::_1,
        std::placeholders::_2));

    gain_service_ = create_service<humanoid_audio_msgs::srv::SetSpeakerGain>(
      "/speaker/set_gain",
      std::bind(
        &SpeakerOutput::gain_callback,
        this,
        std::placeholders::_1,
        std::placeholders::_2));

    mute_service_ = create_service<humanoid_audio_msgs::srv::SetSpeakerMute>(
      "/speaker/set_mute",
      std::bind(
        &SpeakerOutput::mute_callback,
        this,
        std::placeholders::_1,
        std::placeholders::_2));

    stop_service_ = create_service<std_srvs::srv::Trigger>(
      "/speaker/stop",
      std::bind(
        &SpeakerOutput::stop_callback,
        this,
        std::placeholders::_1,
        std::placeholders::_2));

    auto period_ms = static_cast<int64_t>(1000.0 / state_rate_hz_);
    if (period_ms < 1) {
      period_ms = 1;
    }

    state_timer_ = create_wall_timer(
      std::chrono::milliseconds(period_ms),
      std::bind(&SpeakerOutput::publish_state, this));
  }

  void audio_callback(const humanoid_audio_msgs::msg::AudioFrame::SharedPtr msg)
  {
    (void)msg;

    uint64_t count = 0;
    {
      std::lock_guard<std::mutex> lock(state_mutex_);
      ++frames_received_;
      count = frames_received_;
    }

    // PCM validation and the bounded playback queue are added in 02-07.03.
    if ((count % 100U) == 0U) {
      RCLCPP_INFO(
        get_logger(),
        "Received %llu AudioFrame messages",
        static_cast<unsigned long long>(count));
    }
  }

  void publish_state()
  {
    humanoid_audio_msgs::msg::SpeakerState state;
    state.header.stamp = now();
    state.header.frame_id = "speaker";

    {
      std::lock_guard<std::mutex> lock(state_mutex_);
      state.device_connected = device_connected_;
      state.playback_active = playback_active_;
      state.muted = muted_;
      state.gain = static_cast<float>(gain_);
      state.queue_frames = queue_frames_;
      state.frames_received = frames_received_;
      state.frames_played = frames_played_;
      state.dropped_frames = dropped_frames_;
      state.stale_frames = stale_frames_;
      state.underrun_count = underrun_count_;
      state.reconnect_count = reconnect_count_;
      state.sample_rate = static_cast<uint32_t>(sample_rate_);
      state.channels = static_cast<uint16_t>(channels_);
      state.samples_per_channel = static_cast<uint32_t>(samples_per_channel_);
      state.encoding = encoding_;
      state.backend = backend_;
      state.device = alsa_device_;
      state.status = status_;
    }

    state_pub_->publish(state);
  }

  void status_callback(
    const std::shared_ptr<humanoid_audio_msgs::srv::SpeakerStatus::Request> request,
    std::shared_ptr<humanoid_audio_msgs::srv::SpeakerStatus::Response> response)
  {
    (void)request;
    std::lock_guard<std::mutex> lock(state_mutex_);

    response->success = true;
    response->device_connected = device_connected_;
    response->playback_active = playback_active_;
    response->muted = muted_;
    response->gain = static_cast<float>(gain_);
    response->queue_frames = queue_frames_;
    response->frames_received = frames_received_;
    response->frames_played = frames_played_;
    response->dropped_frames = dropped_frames_;
    response->stale_frames = stale_frames_;
    response->underrun_count = underrun_count_;
    response->reconnect_count = reconnect_count_;
    response->sample_rate = static_cast<uint32_t>(sample_rate_);
    response->channels = static_cast<uint16_t>(channels_);
    response->samples_per_channel = static_cast<uint32_t>(samples_per_channel_);
    response->encoding = encoding_;
    response->backend = backend_;
    response->device = alsa_device_;
    response->status = status_;
    response->message =
      "speaker_output core is healthy; playback backend is not implemented in 02-07.02";
  }

  void gain_callback(
    const std::shared_ptr<humanoid_audio_msgs::srv::SetSpeakerGain::Request> request,
    std::shared_ptr<humanoid_audio_msgs::srv::SetSpeakerGain::Response> response)
  {
    std::lock_guard<std::mutex> lock(state_mutex_);

    if (request->gain < 0.0F || request->gain > 1.0F) {
      response->success = false;
      response->applied_gain = static_cast<float>(gain_);
      response->message = "gain rejected: valid range is 0.0 ... 1.0";
      return;
    }

    gain_ = static_cast<double>(request->gain);
    response->success = true;
    response->applied_gain = request->gain;
    response->message = "speaker software gain updated";

    RCLCPP_INFO(get_logger(), "Speaker gain set to %.3f", gain_);
  }

  void mute_callback(
    const std::shared_ptr<humanoid_audio_msgs::srv::SetSpeakerMute::Request> request,
    std::shared_ptr<humanoid_audio_msgs::srv::SetSpeakerMute::Response> response)
  {
    std::lock_guard<std::mutex> lock(state_mutex_);

    muted_ = request->mute;
    response->success = true;
    response->muted = muted_;
    response->message = muted_ ? "speaker muted" : "speaker unmuted";

    RCLCPP_INFO(get_logger(), "Speaker mute = %s", muted_ ? "true" : "false");
  }

  void stop_callback(
    const std::shared_ptr<std_srvs::srv::Trigger::Request> request,
    std::shared_ptr<std_srvs::srv::Trigger::Response> response)
  {
    (void)request;
    std::lock_guard<std::mutex> lock(state_mutex_);

    // The real queue clear and backend flush are added in later sections.
    queue_frames_ = 0;
    playback_active_ = false;

    response->success = true;
    response->message = "speaker core stopped; no playback backend exists yet";
    RCLCPP_INFO(get_logger(), "Speaker stop requested");
  }

  std::mutex state_mutex_;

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

  std::string status_{"CORE_READY_BACKEND_NOT_IMPLEMENTED"};

  rclcpp::Subscription<humanoid_audio_msgs::msg::AudioFrame>::SharedPtr audio_sub_;
  rclcpp::Publisher<humanoid_audio_msgs::msg::SpeakerState>::SharedPtr state_pub_;
  rclcpp::Service<humanoid_audio_msgs::srv::SpeakerStatus>::SharedPtr status_service_;
  rclcpp::Service<humanoid_audio_msgs::srv::SetSpeakerGain>::SharedPtr gain_service_;
  rclcpp::Service<humanoid_audio_msgs::srv::SetSpeakerMute>::SharedPtr mute_service_;
  rclcpp::Service<std_srvs::srv::Trigger>::SharedPtr stop_service_;
  rclcpp::TimerBase::SharedPtr state_timer_;
};

int main(int argc, char * argv[])
{
  rclcpp::init(argc, argv);

  try {
    auto node = std::make_shared<SpeakerOutput>();
    rclcpp::spin(node);
  } catch (const std::exception & e) {
    RCLCPP_FATAL(
      rclcpp::get_logger("speaker_output"),
      "Fatal startup error: %s",
      e.what());
    rclcpp::shutdown();
    return 2;
  }

  rclcpp::shutdown();
  return 0;
}
