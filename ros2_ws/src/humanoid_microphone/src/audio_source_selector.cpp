// Audio source selector.
//
// Relays exactly ONE of the ASR-ready microphone streams
//   /microphone_array/audio/asr   (XVF3800 / ReSpeaker)
//   /pc_microphone/audio/asr      (WSLg PC microphone)
// unchanged to /stt/audio/input. The source is chosen explicitly with the
// `selected_source` parameter ("xvf3800", "pc" or "none") and can be changed at
// runtime. No mixing, no failover, no audio processing.

#include <atomic>
#include <cstdint>
#include <memory>
#include <mutex>
#include <stdexcept>
#include <string>
#include <vector>

#include "rclcpp/rclcpp.hpp"
#include "rcl_interfaces/msg/parameter_descriptor.hpp"
#include "rcl_interfaces/msg/set_parameters_result.hpp"
#include "humanoid_audio_msgs/msg/audio_frame.hpp"

using humanoid_audio_msgs::msg::AudioFrame;


namespace
{

enum class Source
{
  kNone,
  kXvf3800,
  kPc,
};

const char * to_string(Source source)
{
  switch (source) {
    case Source::kXvf3800:
      return "xvf3800";
    case Source::kPc:
      return "pc";
    case Source::kNone:
    default:
      return "none";
  }
}

// Exact, case-sensitive match against the allowed values.
bool parse_source(const std::string & text, Source & out)
{
  if (text == "xvf3800") {
    out = Source::kXvf3800;
    return true;
  }
  if (text == "pc") {
    out = Source::kPc;
    return true;
  }
  if (text == "none") {
    out = Source::kNone;
    return true;
  }
  return false;
}

constexpr const char * kAllowedSources = "\"xvf3800\", \"pc\", \"none\"";

// Minimum interval between repeated warnings about malformed frames.
constexpr int kInvalidFrameWarnPeriodMs = 5000;

}  // namespace


class AudioSourceSelector : public rclcpp::Node
{
public:
  AudioSourceSelector()
  : Node("audio_source_selector")
  {
    rcl_interfaces::msg::ParameterDescriptor source_desc;
    source_desc.description =
      std::string("Microphone stream relayed to the output topic. One of ") + kAllowedSources;

    rcl_interfaces::msg::ParameterDescriptor fixed_desc;
    fixed_desc.read_only = true;
    fixed_desc.description = "Fixed at startup";

    const std::string initial_source =
      declare_parameter<std::string>("selected_source", "none", source_desc);

    xvf3800_topic_ = declare_parameter<std::string>(
      "xvf3800_topic", "/microphone_array/audio/asr", fixed_desc);
    pc_topic_ = declare_parameter<std::string>(
      "pc_topic", "/pc_microphone/audio/asr", fixed_desc);
    output_topic_ = declare_parameter<std::string>(
      "output_topic", "/stt/audio/input", fixed_desc);

    expected_sample_rate_ = declare_parameter<int>("expected_sample_rate", 16000, fixed_desc);
    expected_channels_ = declare_parameter<int>("expected_channels", 1, fixed_desc);
    expected_samples_per_channel_ =
      declare_parameter<int>("expected_samples_per_channel", 320, fixed_desc);
    expected_encoding_ =
      declare_parameter<std::string>("expected_encoding", "S16_LE", fixed_desc);

    if (!parse_source(initial_source, selected_source_)) {
      throw std::invalid_argument(
              "invalid parameter: selected_source=\"" + initial_source +
              "\"; allowed values are " + kAllowedSources);
    }
    validate_fixed_parameters();

    expected_bytes_ =
      static_cast<size_t>(expected_samples_per_channel_) *
      static_cast<size_t>(expected_channels_) *
      sizeof(int16_t);

    parameter_callback_ = add_on_set_parameters_callback(
      [this](const std::vector<rclcpp::Parameter> & params) {
        return on_set_parameters(params);
      });

    output_pub_ = create_publisher<AudioFrame>(output_topic_, rclcpp::SensorDataQoS());

    xvf3800_sub_ = create_subscription<AudioFrame>(
      xvf3800_topic_, rclcpp::SensorDataQoS(),
      [this](AudioFrame::ConstSharedPtr msg) {
        xvf_frames_received_.fetch_add(1);
        relay(Source::kXvf3800, *msg);
      });

    pc_sub_ = create_subscription<AudioFrame>(
      pc_topic_, rclcpp::SensorDataQoS(),
      [this](AudioFrame::ConstSharedPtr msg) {
        pc_frames_received_.fetch_add(1);
        relay(Source::kPc, *msg);
      });

    RCLCPP_INFO(get_logger(), "========================================");
    RCLCPP_INFO(get_logger(), "Audio source selector started");
    RCLCPP_INFO(get_logger(), "  XVF3800 input   : %s", xvf3800_sub_->get_topic_name());
    RCLCPP_INFO(get_logger(), "  PC input        : %s", pc_sub_->get_topic_name());
    RCLCPP_INFO(get_logger(), "  Output          : %s (SensorDataQoS)",
      output_pub_->get_topic_name());
    RCLCPP_INFO(get_logger(), "  Frame contract  : %d Hz, %d ch, %d samples, %s, %zu bytes",
      expected_sample_rate_, expected_channels_, expected_samples_per_channel_,
      expected_encoding_.c_str(), expected_bytes_);
    RCLCPP_INFO(get_logger(), "  Selected source : %s", to_string(selected_source_));
    RCLCPP_INFO(get_logger(), "========================================");
  }

  ~AudioSourceSelector() override
  {
    log_counters("Audio source selector stopped");
  }

private:
  void validate_fixed_parameters() const
  {
    auto fail = [](const std::string & what) {
        throw std::invalid_argument("invalid parameter: " + what);
      };

    if (xvf3800_topic_.empty() || pc_topic_.empty() || output_topic_.empty()) {
      fail("xvf3800_topic, pc_topic and output_topic must not be empty");
    }
    if (xvf3800_topic_ == pc_topic_) {
      fail("xvf3800_topic and pc_topic must be different topics");
    }
    if (output_topic_ == xvf3800_topic_ || output_topic_ == pc_topic_) {
      fail("output_topic must differ from both input topics");
    }
    if (expected_sample_rate_ <= 0) {
      fail("expected_sample_rate must be > 0");
    }
    if (expected_channels_ <= 0) {
      fail("expected_channels must be > 0");
    }
    if (expected_samples_per_channel_ <= 0) {
      fail("expected_samples_per_channel must be > 0");
    }
    if (expected_encoding_ != "S16_LE") {
      fail("expected_encoding must be \"S16_LE\", got \"" + expected_encoding_ + "\"");
    }
  }

  rcl_interfaces::msg::SetParametersResult on_set_parameters(
    const std::vector<rclcpp::Parameter> & params)
  {
    rcl_interfaces::msg::SetParametersResult result;
    result.successful = true;

    // Validate everything first so a rejected batch changes nothing.
    bool source_requested = false;
    Source requested = Source::kNone;

    for (const auto & param : params) {
      if (param.get_name() != "selected_source") {
        continue;
      }
      if (param.get_type() != rclcpp::ParameterType::PARAMETER_STRING) {
        result.successful = false;
        result.reason = std::string("selected_source must be a string: one of ") +
          kAllowedSources;
        break;
      }
      const std::string value = param.as_string();
      if (!parse_source(value, requested)) {
        result.successful = false;
        result.reason = "rejected selected_source=\"" + value + "\"; allowed values are " +
          kAllowedSources;
        break;
      }
      source_requested = true;
    }

    if (!result.successful) {
      std::lock_guard<std::mutex> lock(source_mutex_);
      RCLCPP_WARN(get_logger(), "%s (keeping selected_source=%s)",
        result.reason.c_str(), to_string(selected_source_));
      return result;
    }

    if (source_requested) {
      Source previous;
      {
        // Same lock as relay(): once this returns, no frame from the
        // previous source can still be published.
        std::lock_guard<std::mutex> lock(source_mutex_);
        previous = selected_source_;
        selected_source_ = requested;
        first_frame_logged_ = false;
      }

      if (previous != requested) {
        RCLCPP_INFO(get_logger(), "Audio source changed: %s (was %s)",
          to_string(requested), to_string(previous));
        log_counters("Counters at switch");
      }
    }

    return result;
  }

  // Why the frame breaks the contract, or empty if it is valid.
  std::string invalid_reason(const AudioFrame & msg) const
  {
    if (msg.sample_rate != static_cast<uint32_t>(expected_sample_rate_)) {
      return "sample_rate=" + std::to_string(msg.sample_rate);
    }
    if (msg.channels != static_cast<uint16_t>(expected_channels_)) {
      return "channels=" + std::to_string(msg.channels);
    }
    if (msg.samples_per_channel != static_cast<uint32_t>(expected_samples_per_channel_)) {
      return "samples_per_channel=" + std::to_string(msg.samples_per_channel);
    }
    if (msg.encoding != expected_encoding_) {
      return "encoding=\"" + msg.encoding + "\"";
    }
    if (msg.data.size() != expected_bytes_) {
      return "data.size()=" + std::to_string(msg.data.size());
    }
    return "";
  }

  void relay(Source source, const AudioFrame & msg)
  {
    std::lock_guard<std::mutex> lock(source_mutex_);

    if (source != selected_source_) {
      frames_ignored_unselected_.fetch_add(1);
      return;
    }

    const std::string reason = invalid_reason(msg);
    if (!reason.empty()) {
      const uint64_t dropped = frames_dropped_invalid_.fetch_add(1) + 1;
      RCLCPP_WARN_THROTTLE(get_logger(), *get_clock(), kInvalidFrameWarnPeriodMs,
        "Dropping malformed frame from %s (frame_id=\"%s\"): %s; expected %d Hz, %d ch, "
        "%d samples, %s, %zu bytes (%llu dropped so far)",
        to_string(source), msg.header.frame_id.c_str(), reason.c_str(),
        expected_sample_rate_, expected_channels_, expected_samples_per_channel_,
        expected_encoding_.c_str(), expected_bytes_,
        static_cast<unsigned long long>(dropped));
      return;
    }

    // Forward the complete frame unchanged (header, stamp, frame_id, payload).
    output_pub_->publish(msg);
    frames_forwarded_.fetch_add(1);

    if (!first_frame_logged_) {
      first_frame_logged_ = true;
      RCLCPP_INFO(get_logger(), "Forwarding %s audio (frame_id=\"%s\") to %s",
        to_string(source), msg.header.frame_id.c_str(), output_pub_->get_topic_name());
    }
  }

  void log_counters(const char * prefix) const
  {
    RCLCPP_INFO(get_logger(),
      "%s: xvf_frames_received=%llu pc_frames_received=%llu frames_forwarded=%llu "
      "frames_dropped_invalid=%llu frames_ignored_unselected=%llu",
      prefix,
      static_cast<unsigned long long>(xvf_frames_received_.load()),
      static_cast<unsigned long long>(pc_frames_received_.load()),
      static_cast<unsigned long long>(frames_forwarded_.load()),
      static_cast<unsigned long long>(frames_dropped_invalid_.load()),
      static_cast<unsigned long long>(frames_ignored_unselected_.load()));
  }

  std::string xvf3800_topic_;
  std::string pc_topic_;
  std::string output_topic_;

  int expected_sample_rate_{16000};
  int expected_channels_{1};
  int expected_samples_per_channel_{320};
  std::string expected_encoding_;
  size_t expected_bytes_{640};

  // Guards selected_source_ and first_frame_logged_, and is held across the
  // source check and publish so two sources can never interleave.
  std::mutex source_mutex_;
  Source selected_source_{Source::kNone};
  bool first_frame_logged_{false};

  std::atomic<uint64_t> xvf_frames_received_{0};
  std::atomic<uint64_t> pc_frames_received_{0};
  std::atomic<uint64_t> frames_forwarded_{0};
  std::atomic<uint64_t> frames_dropped_invalid_{0};
  std::atomic<uint64_t> frames_ignored_unselected_{0};

  OnSetParametersCallbackHandle::SharedPtr parameter_callback_;
  rclcpp::Publisher<AudioFrame>::SharedPtr output_pub_;
  rclcpp::Subscription<AudioFrame>::SharedPtr xvf3800_sub_;
  rclcpp::Subscription<AudioFrame>::SharedPtr pc_sub_;
};


int main(int argc, char * argv[])
{
  rclcpp::init(argc, argv);

  int exit_code = 0;

  try {
    auto node = std::make_shared<AudioSourceSelector>();
    rclcpp::spin(node);
  } catch (const std::exception & e) {
    RCLCPP_FATAL(rclcpp::get_logger("audio_source_selector"),
      "audio_source_selector failed to start: %s", e.what());
    exit_code = 1;
  }

  rclcpp::shutdown();

  return exit_code;
}
