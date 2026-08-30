#include "humanoid_audio_msgs/msg/audio_frame.hpp"

#include "rclcpp/rclcpp.hpp"

#include <chrono>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <functional>
#include <memory>
#include <stdexcept>
#include <string>
#include <vector>

namespace humanoid_speaker
{

class SpeakerVirtualFixture : public rclcpp::Node
{
public:
  using AudioFrame =
    humanoid_audio_msgs::msg::AudioFrame;

  SpeakerVirtualFixture()
  : Node("speaker_virtual_fixture")
  {
    //
    // ============================================================
    // Parameters
    // ============================================================
    //

    output_topic_ =
      declare_parameter<std::string>(
      "output_topic",
      "/speaker/audio/playback");

    frame_id_ =
      declare_parameter<std::string>(
      "frame_id",
      "speaker_virtual_fixture");

    sample_rate_ =
      static_cast<uint32_t>(
      declare_parameter<int64_t>(
        "sample_rate",
        16000));

    channels_ =
      static_cast<uint16_t>(
      declare_parameter<int64_t>(
        "channels",
        1));

    samples_per_channel_ =
      static_cast<uint32_t>(
      declare_parameter<int64_t>(
        "samples_per_channel",
        320));

    encoding_ =
      declare_parameter<std::string>(
      "encoding",
      "S16_LE");

    frequency_hz_ =
      declare_parameter<double>(
      "frequency_hz",
      440.0);

    amplitude_fraction_ =
      declare_parameter<double>(
      "amplitude_fraction",
      0.25);

    publish_rate_hz_ =
      declare_parameter<double>(
      "publish_rate_hz",
      50.0);

    //
    // ============================================================
    // Validation
    // ============================================================
    //

    if (sample_rate_ == 0U)
    {
      throw std::runtime_error(
              "sample_rate must be greater than zero");
    }

    if (channels_ != 1U)
    {
      throw std::runtime_error(
              "Layer 02-07 virtual fixture requires channels=1");
    }

    if (samples_per_channel_ == 0U)
    {
      throw std::runtime_error(
              "samples_per_channel must be greater than zero");
    }

    if (encoding_ != "S16_LE")
    {
      throw std::runtime_error(
              "Layer 02-07 virtual fixture requires S16_LE");
    }

    if (
      frequency_hz_ <= 0.0 ||
      frequency_hz_ >=
        static_cast<double>(sample_rate_) / 2.0)
    {
      throw std::runtime_error(
              "frequency_hz must be between 0 and Nyquist");
    }

    if (
      amplitude_fraction_ < 0.0 ||
      amplitude_fraction_ > 1.0)
    {
      throw std::runtime_error(
              "amplitude_fraction must be in range 0.0 .. 1.0");
    }

    if (publish_rate_hz_ <= 0.0)
    {
      throw std::runtime_error(
              "publish_rate_hz must be greater than zero");
    }

    //
    // Canonical frame relationship:
    //
    // 16000 / 320 = 50 Hz
    //
    const double natural_frame_rate =
      static_cast<double>(sample_rate_) /
      static_cast<double>(samples_per_channel_);

    if (
      std::abs(
        natural_frame_rate -
        publish_rate_hz_) > 0.1)
    {
      throw std::runtime_error(
              "publish_rate_hz does not match "
              "sample_rate / samples_per_channel");
    }

    //
    // ============================================================
    // QoS
    // ============================================================
    //

    auto qos =
      rclcpp::QoS(
      rclcpp::KeepLast(5));

    qos.reliable();
    qos.durability_volatile();

    publisher_ =
      create_publisher<AudioFrame>(
      output_topic_,
      qos);

    //
    // ============================================================
    // Sine-wave constants
    // ============================================================
    //

    constexpr double pi =
      3.14159265358979323846;

    phase_step_ =
      2.0 *
      pi *
      frequency_hz_ /
      static_cast<double>(
        sample_rate_);

    amplitude_counts_ =
      amplitude_fraction_ *
      32767.0;

    //
    // ============================================================
    // 50 Hz timer
    // ============================================================
    //

    const auto period =
      std::chrono::duration_cast<
      std::chrono::nanoseconds>(
      std::chrono::duration<double>(
        1.0 / publish_rate_hz_));

    timer_ =
      create_wall_timer(
      period,
      std::bind(
        &SpeakerVirtualFixture::publish_frame,
        this));

    RCLCPP_INFO(
      get_logger(),
      "Layer 02-07 virtual speaker fixture started");

    RCLCPP_INFO(
      get_logger(),
      "Publishing %.1f Hz sine: "
      "%u Hz, %u channel, %u samples, %s, %.1f frame/s",
      frequency_hz_,
      sample_rate_,
      static_cast<unsigned int>(
        channels_),
      samples_per_channel_,
      encoding_.c_str(),
      publish_rate_hz_);
  }

private:
  static void encode_s16_le(
    std::vector<uint8_t> & data,
    std::size_t sample_index,
    int16_t sample)
  {
    const uint16_t encoded =
      static_cast<uint16_t>(
      sample);

    const std::size_t offset =
      sample_index * 2U;

    data[offset] =
      static_cast<uint8_t>(
      encoded & 0xFFU);

    data[offset + 1U] =
      static_cast<uint8_t>(
      (encoded >> 8U) & 0xFFU);
  }

  void publish_frame()
  {
    AudioFrame msg;

    msg.header.stamp =
      now();

    msg.header.frame_id =
      frame_id_;

    msg.sample_rate =
      sample_rate_;

    msg.channels =
      channels_;

    msg.samples_per_channel =
      samples_per_channel_;

    msg.encoding =
      encoding_;

    //
    // Mono S16_LE:
    //
    // 320 samples * 2 bytes = 640 bytes.
    //
    msg.data.resize(
      static_cast<std::size_t>(
        samples_per_channel_) *
      2U);

    constexpr double two_pi =
      6.28318530717958647692;

    for (
      std::size_t i = 0U;
      i <
      static_cast<std::size_t>(
        samples_per_channel_);
      ++i)
    {
      const auto sample =
        static_cast<int16_t>(
        std::lround(
          amplitude_counts_ *
          std::sin(
            phase_)));

      encode_s16_le(
        msg.data,
        i,
        sample);

      phase_ +=
        phase_step_;

      if (phase_ >= two_pi)
      {
        phase_ =
          std::fmod(
          phase_,
          two_pi);
      }
    }

    publisher_->publish(
      msg);

    ++frames_published_;

    if (
      frames_published_ % 250U ==
      0U)
    {
      RCLCPP_INFO(
        get_logger(),
        "Virtual speaker fixture published %lu frames",
        static_cast<unsigned long>(
          frames_published_));
    }
  }

  rclcpp::Publisher<AudioFrame>::SharedPtr
    publisher_;

  rclcpp::TimerBase::SharedPtr
    timer_;

  std::string output_topic_{
    "/speaker/audio/playback"};

  std::string frame_id_{
    "speaker_virtual_fixture"};

  uint32_t sample_rate_{
    16000U};

  uint16_t channels_{
    1U};

  uint32_t samples_per_channel_{
    320U};

  std::string encoding_{
    "S16_LE"};

  double frequency_hz_{
    440.0};

  double amplitude_fraction_{
    0.25};

  double publish_rate_hz_{
    50.0};

  double amplitude_counts_{
    0.0};

  double phase_{
    0.0};

  double phase_step_{
    0.0};

  uint64_t frames_published_{
    0U};
};

}  // namespace humanoid_speaker

int main(
  int argc,
  char * argv[])
{
  rclcpp::init(
    argc,
    argv);

  auto node =
    std::make_shared<
    humanoid_speaker::SpeakerVirtualFixture>();

  rclcpp::spin(
    node);

  rclcpp::shutdown();

  return 0;
}
