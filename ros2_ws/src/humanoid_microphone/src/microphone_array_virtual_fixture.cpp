#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <memory>
#include <string>
#include <vector>

#include "rclcpp/rclcpp.hpp"
#include "std_msgs/msg/bool.hpp"

#include "humanoid_audio_msgs/msg/audio_frame.hpp"
#include "humanoid_audio_msgs/msg/direction_of_arrival.hpp"

using namespace std::chrono_literals;

class MicrophoneArrayVirtualFixture : public rclcpp::Node
{
public:
  MicrophoneArrayVirtualFixture()
  : Node("microphone_array_virtual_fixture"),
    phase_(0.0),
    frame_counter_(0)
  {
    sample_rate_ =
      declare_parameter<int>("sample_rate", 16000);

    frame_duration_ms_ =
      declare_parameter<int>("frame_duration_ms", 20);

    asr_channels_ =
      declare_parameter<int>("asr_channels", 1);

    conference_channels_ =
      declare_parameter<int>("conference_channels", 1);

    raw_channels_ =
      declare_parameter<int>("raw_channels", 4);

    tone_frequency_hz_ =
      declare_parameter<double>("tone_frequency_hz", 440.0);

    amplitude_ =
      declare_parameter<double>("amplitude", 0.15);

    doa_deg_ =
      declare_parameter<double>("doa_deg", 45.0);

    vad_active_ =
      declare_parameter<bool>("vad_active", true);

    frame_id_ =
      declare_parameter<std::string>(
        "frame_id",
        "microphone_array_link");

    fault_mode_ =
      declare_parameter<std::string>(
        "fault_mode",
        "nominal");

    samples_per_channel_ =
      static_cast<uint32_t>(
        sample_rate_ * frame_duration_ms_ / 1000);

    asr_pub_ =
      create_publisher<humanoid_audio_msgs::msg::AudioFrame>(
        "/microphone_array/audio/asr", 10);

    conference_pub_ =
      create_publisher<humanoid_audio_msgs::msg::AudioFrame>(
        "/microphone_array/audio/conference", 10);

    raw_pub_ =
      create_publisher<humanoid_audio_msgs::msg::AudioFrame>(
        "/microphone_array/audio/raw", 10);

    doa_pub_ =
      create_publisher<
        humanoid_audio_msgs::msg::DirectionOfArrival>(
        "/microphone_array/doa", 10);

    vad_pub_ =
      create_publisher<std_msgs::msg::Bool>(
        "/microphone_array/vad", 10);

    timer_ = create_wall_timer(
      std::chrono::milliseconds(frame_duration_ms_),
      std::bind(
        &MicrophoneArrayVirtualFixture::publish_frame,
        this));

    RCLCPP_INFO(
      get_logger(),
      "Microphone virtual fixture started");

    RCLCPP_INFO(
      get_logger(),
      "sample_rate=%d Hz frame=%d ms samples=%u raw_channels=%d fault_mode=%s",
      sample_rate_,
      frame_duration_ms_,
      samples_per_channel_,
      raw_channels_,
      fault_mode_.c_str());
  }

private:
  builtin_interfaces::msg::Time make_stamp()
  {
    if (fault_mode_ == "zero_timestamp") {
      builtin_interfaces::msg::Time stamp;
      stamp.sec = 0;
      stamp.nanosec = 0;
      return stamp;
    }

    if (fault_mode_ == "future_timestamp") {
      auto stamp = now();
      stamp = stamp + rclcpp::Duration::from_seconds(10.0);
      return stamp;
    }

    return now();
  }

  std::vector<uint8_t> generate_pcm(
    uint16_t channels,
    uint32_t samples)
  {
    std::vector<uint8_t> data;

    data.reserve(
      static_cast<size_t>(channels) *
      samples *
      sizeof(int16_t));

    const double two_pi =
      2.0 * 3.14159265358979323846;

    const double phase_increment =
      two_pi * tone_frequency_hz_ /
      static_cast<double>(sample_rate_);

    for (uint32_t i = 0; i < samples; ++i) {
      for (uint16_t channel = 0;
           channel < channels;
           ++channel)
      {
        // Slight channel-dependent phase offset lets the
        // raw 4-channel stream remain distinguishable.
        const double channel_phase =
          phase_ +
          static_cast<double>(channel) * 0.10;

        const double value =
          amplitude_ *
          std::sin(channel_phase);

        const double limited =
          std::clamp(value, -1.0, 1.0);

        const int16_t pcm =
          static_cast<int16_t>(
            limited * 32767.0);

        // S16_LE
        data.push_back(
          static_cast<uint8_t>(
            pcm & 0xFF));

        data.push_back(
          static_cast<uint8_t>(
            (pcm >> 8) & 0xFF));
      }

      phase_ += phase_increment;

      if (phase_ >= two_pi) {
        phase_ -= two_pi;
      }
    }

    return data;
  }

  humanoid_audio_msgs::msg::AudioFrame make_audio_frame(
    uint16_t channels)
  {
    humanoid_audio_msgs::msg::AudioFrame msg;

    msg.header.stamp = make_stamp();
    msg.header.frame_id = frame_id_;

    msg.sample_rate =
      static_cast<uint32_t>(sample_rate_);

    msg.channels = channels;

    msg.samples_per_channel =
      samples_per_channel_;

    msg.encoding = "S16_LE";

    msg.data = generate_pcm(
      channels,
      samples_per_channel_);

    return msg;
  }

  void publish_frame()
  {
    ++frame_counter_;

    // Simulate complete loss of audio data.
    if (fault_mode_ == "no_audio") {
      publish_metadata();
      return;
    }

    // Simulate stale / low-rate audio.
    // At 50 Hz nominal, this emits only once every 25 frames:
    // approximately 2 Hz.
    if (fault_mode_ == "stale_audio") {
      if ((frame_counter_ % 25U) != 0U) {
        publish_metadata();
        return;
      }
    }

    uint16_t asr_channels =
      static_cast<uint16_t>(asr_channels_);

    uint16_t conference_channels =
      static_cast<uint16_t>(conference_channels_);

    uint16_t raw_channels =
      static_cast<uint16_t>(raw_channels_);

    if (fault_mode_ == "wrong_channel_count") {
      raw_channels = 3;
    }

    auto asr =
      make_audio_frame(asr_channels);

    auto conference =
      make_audio_frame(conference_channels);

    auto raw =
      make_audio_frame(raw_channels);

    if (fault_mode_ == "wrong_sample_rate") {
      asr.sample_rate = 8000;
      conference.sample_rate = 8000;
      raw.sample_rate = 8000;
    }

    asr_pub_->publish(asr);
    conference_pub_->publish(conference);
    raw_pub_->publish(raw);

    publish_metadata();
  }

  void publish_metadata()
  {
    if (fault_mode_ != "no_doa") {
      humanoid_audio_msgs::msg::DirectionOfArrival doa;

      doa.header.stamp = make_stamp();
      doa.header.frame_id = frame_id_;

      doa.azimuth_deg =
        static_cast<float>(doa_deg_);

      doa.speech_detected =
        vad_active_;

      doa.valid = true;

      if (fault_mode_ == "invalid_doa") {
        doa.azimuth_deg = 999.0F;
        doa.valid = false;
      }

      doa_pub_->publish(doa);
    }

    std_msgs::msg::Bool vad;
    vad.data = vad_active_;

    vad_pub_->publish(vad);
  }

  int sample_rate_;
  int frame_duration_ms_;
  int asr_channels_;
  int conference_channels_;
  int raw_channels_;

  uint32_t samples_per_channel_;

  double tone_frequency_hz_;
  double amplitude_;
  double doa_deg_;

  bool vad_active_;

  std::string frame_id_;
  std::string fault_mode_;

  double phase_;
  uint64_t frame_counter_;

  rclcpp::Publisher<
    humanoid_audio_msgs::msg::AudioFrame>::SharedPtr
    asr_pub_;

  rclcpp::Publisher<
    humanoid_audio_msgs::msg::AudioFrame>::SharedPtr
    conference_pub_;

  rclcpp::Publisher<
    humanoid_audio_msgs::msg::AudioFrame>::SharedPtr
    raw_pub_;

  rclcpp::Publisher<
    humanoid_audio_msgs::msg::DirectionOfArrival>::SharedPtr
    doa_pub_;

  rclcpp::Publisher<
    std_msgs::msg::Bool>::SharedPtr
    vad_pub_;

  rclcpp::TimerBase::SharedPtr timer_;
};


int main(int argc, char * argv[])
{
  rclcpp::init(argc, argv);

  rclcpp::spin(
    std::make_shared<
      MicrophoneArrayVirtualFixture>());

  rclcpp::shutdown();

  return 0;
}
