#include <chrono>
#include <cmath>
#include <cstdint>
#include <memory>
#include <sstream>
#include <string>
#include <vector>

#include "rclcpp/rclcpp.hpp"

#include "diagnostic_msgs/msg/diagnostic_array.hpp"
#include "diagnostic_msgs/msg/diagnostic_status.hpp"
#include "diagnostic_msgs/msg/key_value.hpp"

#include "std_msgs/msg/bool.hpp"

#include "humanoid_audio_msgs/msg/audio_frame.hpp"
#include "humanoid_audio_msgs/msg/direction_of_arrival.hpp"
#include "humanoid_audio_msgs/srv/microphone_status.hpp"

using diagnostic_msgs::msg::DiagnosticArray;
using diagnostic_msgs::msg::DiagnosticStatus;
using diagnostic_msgs::msg::KeyValue;
using humanoid_audio_msgs::msg::AudioFrame;
using humanoid_audio_msgs::msg::DirectionOfArrival;
using humanoid_audio_msgs::srv::MicrophoneStatus;


class MicrophoneArraySupervisor : public rclcpp::Node
{
public:
  MicrophoneArraySupervisor()
  : Node("microphone_array_supervisor")
  {
    asr_topic_ = declare_parameter<std::string>(
      "asr_topic",
      "/microphone_array/audio/asr");

    conference_topic_ = declare_parameter<std::string>(
      "conference_topic",
      "/microphone_array/audio/conference");

    raw_topic_ = declare_parameter<std::string>(
      "raw_topic",
      "/microphone_array/audio/raw");

    doa_topic_ = declare_parameter<std::string>(
      "doa_topic",
      "/microphone_array/doa");

    vad_topic_ = declare_parameter<std::string>(
      "vad_topic",
      "/microphone_array/vad");

    expected_sample_rate_ =
      declare_parameter<int>("expected_sample_rate", 16000);

    expected_samples_per_channel_ =
      declare_parameter<int>(
        "expected_samples_per_channel",
        320);

    expected_asr_channels_ =
      declare_parameter<int>("expected_asr_channels", 1);

    expected_conference_channels_ =
      declare_parameter<int>(
        "expected_conference_channels",
        1);

    expected_raw_channels_ =
      declare_parameter<int>("expected_raw_channels", 4);

    expected_rate_hz_ =
      declare_parameter<double>(
        "expected_rate_hz",
        50.0);

    rate_tolerance_hz_ =
      declare_parameter<double>(
        "rate_tolerance_hz",
        10.0);

    expected_encoding_ =
      declare_parameter<std::string>(
        "expected_encoding",
        "S16_LE");

    stale_timeout_sec_ =
      declare_parameter<double>(
        "stale_timeout_sec",
        0.15);

    max_header_age_sec_ =
      declare_parameter<double>(
        "max_header_age_sec",
        0.50);

    future_tolerance_sec_ =
      declare_parameter<double>(
        "future_tolerance_sec",
        0.20);

    diagnostics_period_ms_ =
      declare_parameter<int>(
        "diagnostics_period_ms",
        100);

    diagnostic_pub_ =
      create_publisher<DiagnosticArray>(
        "/diagnostics",
        10);

    status_service_ =
      create_service<MicrophoneStatus>(
        "/microphone/get_status",
        [this](
          const std::shared_ptr<
            MicrophoneStatus::Request> request,
          std::shared_ptr<
            MicrophoneStatus::Response> response)
        {
          (void)request;
          handle_get_status(response);
        });

    auto qos = rclcpp::SensorDataQoS();

    asr_sub_ =
      create_subscription<AudioFrame>(
        asr_topic_,
        qos,
        [this](const AudioFrame::SharedPtr msg)
        {
          process_audio(
            *msg,
            asr_state_,
            expected_asr_channels_);
        });

    conference_sub_ =
      create_subscription<AudioFrame>(
        conference_topic_,
        qos,
        [this](const AudioFrame::SharedPtr msg)
        {
          process_audio(
            *msg,
            conference_state_,
            expected_conference_channels_);
        });

    raw_sub_ =
      create_subscription<AudioFrame>(
        raw_topic_,
        qos,
        [this](const AudioFrame::SharedPtr msg)
        {
          process_audio(
            *msg,
            raw_state_,
            expected_raw_channels_);
        });

    doa_sub_ =
      create_subscription<DirectionOfArrival>(
        doa_topic_,
        qos,
        [this](const DirectionOfArrival::SharedPtr msg)
        {
          process_doa(*msg);
        });

    vad_sub_ =
      create_subscription<std_msgs::msg::Bool>(
        vad_topic_,
        qos,
        [this](const std_msgs::msg::Bool::SharedPtr msg)
        {
          vad_received_ = true;
          vad_value_ = msg->data;
          vad_last_receive_ns_ = now().nanoseconds();
        });

    diagnostic_timer_ =
      create_wall_timer(
        std::chrono::milliseconds(
          diagnostics_period_ms_),
        [this]()
        {
          publish_diagnostics();
        });

    RCLCPP_INFO(
      get_logger(),
      "Microphone array supervisor started");

    RCLCPP_INFO(
      get_logger(),
      "Expected: %d Hz, %d samples/frame, "
      "ASR=%d ch, conference=%d ch, RAW=%d ch",
      expected_sample_rate_,
      expected_samples_per_channel_,
      expected_asr_channels_,
      expected_conference_channels_,
      expected_raw_channels_);
  }

private:
  struct AudioState
  {
    bool received{false};

    int64_t last_receive_ns{0};
    int64_t last_header_ns{0};

    bool monotonic{true};
    bool zero_timestamp{false};
    bool future_timestamp{false};

    bool sample_rate_ok{false};
    bool channels_ok{false};
    bool samples_ok{false};
    bool encoding_ok{false};
    bool payload_ok{false};

    bool rate_known{false};
    double rate_hz{0.0};

    uint32_t sample_rate{0};
    uint16_t channels{0};
    uint32_t samples_per_channel{0};
    size_t payload_bytes{0};
    std::string encoding;
  };


  static KeyValue kv(
    const std::string & key,
    const std::string & value)
  {
    KeyValue item;
    item.key = key;
    item.value = value;
    return item;
  }


  static std::string bool_string(bool value)
  {
    return value ? "true" : "false";
  }


  void process_audio(
    const AudioFrame & msg,
    AudioState & state,
    int expected_channels)
  {
    const int64_t current_ns =
      now().nanoseconds();

    const int64_t header_ns =
      rclcpp::Time(msg.header.stamp).nanoseconds();

    if (state.received) {
      const int64_t delta_ns =
        current_ns - state.last_receive_ns;

      if (delta_ns > 0) {
        const double instantaneous_rate =
          1.0e9 /
          static_cast<double>(delta_ns);

        if (!state.rate_known) {
          state.rate_hz = instantaneous_rate;
        } else {
          // Small EMA to reduce scheduler jitter.
          state.rate_hz =
            (0.90 * state.rate_hz) +
            (0.10 * instantaneous_rate);
        }

        state.rate_known = true;
      }

      state.monotonic =
        header_ns > state.last_header_ns;
    } else {
      state.monotonic = true;
    }

    state.received = true;

    state.last_receive_ns = current_ns;
    state.last_header_ns = header_ns;

    state.zero_timestamp =
      (header_ns == 0);

    const int64_t future_limit_ns =
      current_ns +
      static_cast<int64_t>(
        future_tolerance_sec_ * 1.0e9);

    state.future_timestamp =
      header_ns > future_limit_ns;

    state.sample_rate =
      msg.sample_rate;

    state.channels =
      msg.channels;

    state.samples_per_channel =
      msg.samples_per_channel;

    state.encoding =
      msg.encoding;

    state.payload_bytes =
      msg.data.size();

    state.sample_rate_ok =
      static_cast<int>(msg.sample_rate) ==
      expected_sample_rate_;

    state.channels_ok =
      static_cast<int>(msg.channels) ==
      expected_channels;

    state.samples_ok =
      static_cast<int>(
        msg.samples_per_channel) ==
      expected_samples_per_channel_;

    state.encoding_ok =
      msg.encoding == expected_encoding_;

    // S16_LE = 2 bytes per sample.
    const size_t expected_bytes =
      static_cast<size_t>(
        msg.samples_per_channel) *
      static_cast<size_t>(
        msg.channels) *
      2U;

    state.payload_ok =
      msg.data.size() == expected_bytes;
  }


  void process_doa(
    const DirectionOfArrival & msg)
  {
    const int64_t current_ns =
      now().nanoseconds();

    const int64_t header_ns =
      rclcpp::Time(msg.header.stamp).nanoseconds();

    if (doa_received_) {
      doa_monotonic_ =
        header_ns > doa_last_header_ns_;
    } else {
      doa_monotonic_ = true;
    }

    doa_received_ = true;

    doa_last_receive_ns_ = current_ns;
    doa_last_header_ns_ = header_ns;

    doa_zero_timestamp_ =
      (header_ns == 0);

    const int64_t future_limit_ns =
      current_ns +
      static_cast<int64_t>(
        future_tolerance_sec_ * 1.0e9);

    doa_future_timestamp_ =
      header_ns > future_limit_ns;

    doa_azimuth_deg_ =
      msg.azimuth_deg;

    doa_valid_flag_ =
      msg.valid;

    doa_speech_detected_ =
      msg.speech_detected;
  }


  double seconds_since(
    int64_t timestamp_ns) const
  {
    if (timestamp_ns <= 0) {
      return 1.0e9;
    }

    return
      static_cast<double>(
        now().nanoseconds() - timestamp_ns) /
      1.0e9;
  }


  bool rate_ok(
    const AudioState & state) const
  {
    if (!state.rate_known) {
      return true;
    }

    return
      std::fabs(
        state.rate_hz -
        expected_rate_hz_) <=
      rate_tolerance_hz_;
  }


  DiagnosticStatus make_audio_status(
    const std::string & diagnostic_name,
    const std::string & topic,
    const AudioState & state,
    int expected_channels)
  {
    DiagnosticStatus status;

    status.name = diagnostic_name;
    status.hardware_id =
      "microphone_array";

    std::vector<std::string> issues;

    const size_t publisher_count =
      count_publishers(topic);

    const double receive_age =
      seconds_since(
        state.last_receive_ns);

    const double header_age =
      seconds_since(
        state.last_header_ns);

    if (!state.received) {
      issues.emplace_back("no messages received");
    }

    if (publisher_count == 0) {
      issues.emplace_back("no publisher");
    } else if (publisher_count > 1) {
      issues.emplace_back(
        "duplicate publishers");
    }

    if (state.received &&
        receive_age > stale_timeout_sec_)
    {
      issues.emplace_back(
        "stream stale");
    }

    if (state.received &&
        state.zero_timestamp)
    {
      issues.emplace_back(
        "zero timestamp");
    }

    if (state.received &&
        !state.monotonic)
    {
      issues.emplace_back(
        "non-monotonic timestamp");
    }

    if (state.received &&
        state.future_timestamp)
    {
      issues.emplace_back(
        "future timestamp");
    }

    if (state.received &&
        !state.zero_timestamp &&
        header_age > max_header_age_sec_)
    {
      issues.emplace_back(
        "header timestamp stale");
    }

    if (state.received &&
        !state.sample_rate_ok)
    {
      issues.emplace_back(
        "wrong sample rate");
    }

    if (state.received &&
        !state.channels_ok)
    {
      issues.emplace_back(
        "wrong channel count");
    }

    if (state.received &&
        !state.samples_ok)
    {
      issues.emplace_back(
        "wrong samples/frame");
    }

    if (state.received &&
        !state.encoding_ok)
    {
      issues.emplace_back(
        "wrong encoding");
    }

    if (state.received &&
        !state.payload_ok)
    {
      issues.emplace_back(
        "wrong payload size");
    }

    if (state.received &&
        !rate_ok(state))
    {
      issues.emplace_back(
        "wrong stream rate");
    }

    if (issues.empty()) {
      status.level =
        DiagnosticStatus::OK;

      status.message =
        "Audio stream healthy";
    } else if (
      !state.received ||
      publisher_count == 0 ||
      receive_age > stale_timeout_sec_)
    {
      status.level =
        DiagnosticStatus::STALE;

      status.message =
        issues.front();
    } else {
      status.level =
        DiagnosticStatus::ERROR;

      status.message =
        issues.front();
    }

    status.values.push_back(
      kv(
        "topic",
        topic));

    status.values.push_back(
      kv(
        "publisher_count",
        std::to_string(
          publisher_count)));

    status.values.push_back(
      kv(
        "received",
        bool_string(
          state.received)));

    status.values.push_back(
      kv(
        "sample_rate",
        std::to_string(
          state.sample_rate)));

    status.values.push_back(
      kv(
        "expected_sample_rate",
        std::to_string(
          expected_sample_rate_)));

    status.values.push_back(
      kv(
        "channels",
        std::to_string(
          state.channels)));

    status.values.push_back(
      kv(
        "expected_channels",
        std::to_string(
          expected_channels)));

    status.values.push_back(
      kv(
        "samples_per_channel",
        std::to_string(
          state.samples_per_channel)));

    status.values.push_back(
      kv(
        "expected_samples_per_channel",
        std::to_string(
          expected_samples_per_channel_)));

    status.values.push_back(
      kv(
        "encoding",
        state.encoding));

    status.values.push_back(
      kv(
        "payload_bytes",
        std::to_string(
          state.payload_bytes)));

    status.values.push_back(
      kv(
        "rate_hz",
        std::to_string(
          state.rate_hz)));

    status.values.push_back(
      kv(
        "receive_age_sec",
        std::to_string(
          receive_age)));

    status.values.push_back(
      kv(
        "header_age_sec",
        std::to_string(
          header_age)));

    status.values.push_back(
      kv(
        "timestamp_monotonic",
        bool_string(
          state.monotonic)));

    return status;
  }


  DiagnosticStatus make_doa_status()
  {
    DiagnosticStatus status;

    status.name =
      "layer02-06/microphone/doa";

    status.hardware_id =
      "microphone_array";

    std::vector<std::string> issues;

    const size_t publisher_count =
      count_publishers(doa_topic_);

    const double receive_age =
      seconds_since(
        doa_last_receive_ns_);

    const double header_age =
      seconds_since(
        doa_last_header_ns_);

    if (!doa_received_) {
      issues.emplace_back(
        "no DoA received");
    }

    if (publisher_count == 0) {
      issues.emplace_back(
        "no DoA publisher");
    } else if (publisher_count > 1) {
      issues.emplace_back(
        "duplicate DoA publishers");
    }

    if (doa_received_ &&
        receive_age > stale_timeout_sec_)
    {
      issues.emplace_back(
        "DoA stale");
    }

    if (doa_received_ &&
        doa_zero_timestamp_)
    {
      issues.emplace_back(
        "zero timestamp");
    }

    if (doa_received_ &&
        !doa_monotonic_)
    {
      issues.emplace_back(
        "non-monotonic timestamp");
    }

    if (doa_received_ &&
        doa_future_timestamp_)
    {
      issues.emplace_back(
        "future timestamp");
    }

    if (doa_received_ &&
        !doa_zero_timestamp_ &&
        header_age > max_header_age_sec_)
    {
      issues.emplace_back(
        "DoA header stale");
    }

    const bool azimuth_ok =
      std::isfinite(doa_azimuth_deg_) &&
      doa_azimuth_deg_ >= 0.0 &&
      doa_azimuth_deg_ < 360.0;

    if (doa_received_ &&
        !azimuth_ok)
    {
      issues.emplace_back(
        "DoA out of range");
    }

    if (doa_received_ &&
        !doa_valid_flag_)
    {
      issues.emplace_back(
        "DoA valid flag false");
    }

    if (issues.empty()) {
      status.level =
        DiagnosticStatus::OK;

      status.message =
        "DoA healthy";
    } else if (
      !doa_received_ ||
      publisher_count == 0 ||
      receive_age > stale_timeout_sec_)
    {
      status.level =
        DiagnosticStatus::STALE;

      status.message =
        issues.front();
    } else {
      status.level =
        DiagnosticStatus::ERROR;

      status.message =
        issues.front();
    }

    status.values.push_back(
      kv(
        "publisher_count",
        std::to_string(
          publisher_count)));

    status.values.push_back(
      kv(
        "azimuth_deg",
        std::to_string(
          doa_azimuth_deg_)));

    status.values.push_back(
      kv(
        "valid",
        bool_string(
          doa_valid_flag_)));

    status.values.push_back(
      kv(
        "speech_detected",
        bool_string(
          doa_speech_detected_)));

    status.values.push_back(
      kv(
        "receive_age_sec",
        std::to_string(
          receive_age)));

    return status;
  }


  DiagnosticStatus make_vad_status()
  {
    DiagnosticStatus status;

    status.name =
      "layer02-06/microphone/vad";

    status.hardware_id =
      "microphone_array";

    const size_t publisher_count =
      count_publishers(vad_topic_);

    const double age =
      seconds_since(
        vad_last_receive_ns_);

    if (!vad_received_ ||
        publisher_count == 0 ||
        age > stale_timeout_sec_)
    {
      status.level =
        DiagnosticStatus::STALE;

      status.message =
        "VAD stale or unavailable";
    } else if (publisher_count > 1) {
      status.level =
        DiagnosticStatus::ERROR;

      status.message =
        "Duplicate VAD publishers";
    } else {
      status.level =
        DiagnosticStatus::OK;

      status.message =
        "VAD healthy";
    }

    status.values.push_back(
      kv(
        "publisher_count",
        std::to_string(
          publisher_count)));

    status.values.push_back(
      kv(
        "received",
        bool_string(
          vad_received_)));

    status.values.push_back(
      kv(
        "speech_detected",
        bool_string(
          vad_value_)));

    status.values.push_back(
      kv(
        "receive_age_sec",
        std::to_string(
          age)));

    return status;
  }


  void handle_get_status(
    std::shared_ptr<
      MicrophoneStatus::Response> response)
  {
    const auto asr =
      make_audio_status(
        "layer02-06/microphone/asr",
        asr_topic_,
        asr_state_,
        expected_asr_channels_);

    const auto conference =
      make_audio_status(
        "layer02-06/microphone/conference",
        conference_topic_,
        conference_state_,
        expected_conference_channels_);

    const auto raw =
      make_audio_status(
        "layer02-06/microphone/raw",
        raw_topic_,
        raw_state_,
        expected_raw_channels_);

    const auto doa =
      make_doa_status();

    const auto vad =
      make_vad_status();


    uint8_t worst_level =
      DiagnosticStatus::OK;

    const std::vector<DiagnosticStatus> statuses{
      asr,
      conference,
      raw,
      doa,
      vad
    };

    for (const auto & status : statuses) {
      if (status.level > worst_level) {
        worst_level = status.level;
      }
    }


    response->healthy =
      worst_level == DiagnosticStatus::OK;

    response->level =
      worst_level;

    response->message =
      response->healthy ?
      "Microphone array healthy" :
      "Microphone array health check failed";


    response->asr_ok =
      asr.level ==
      DiagnosticStatus::OK;

    response->conference_ok =
      conference.level ==
      DiagnosticStatus::OK;

    response->raw_ok =
      raw.level ==
      DiagnosticStatus::OK;

    response->doa_ok =
      doa.level ==
      DiagnosticStatus::OK;

    response->vad_ok =
      vad.level ==
      DiagnosticStatus::OK;


    response->sample_rate =
      asr_state_.sample_rate;

    response->samples_per_channel =
      asr_state_.samples_per_channel;


    response->asr_channels =
      asr_state_.channels;

    response->conference_channels =
      conference_state_.channels;

    response->raw_channels =
      raw_state_.channels;


    response->asr_rate_hz =
      static_cast<float>(
        asr_state_.rate_hz);

    response->conference_rate_hz =
      static_cast<float>(
        conference_state_.rate_hz);

    response->raw_rate_hz =
      static_cast<float>(
        raw_state_.rate_hz);


    response->doa_azimuth_deg =
      static_cast<float>(
        doa_azimuth_deg_);

    response->doa_valid =
      doa_valid_flag_;

    response->speech_detected =
      vad_value_;


    response->asr_publisher_count =
      static_cast<uint32_t>(
        count_publishers(
          asr_topic_));

    response->conference_publisher_count =
      static_cast<uint32_t>(
        count_publishers(
          conference_topic_));

    response->raw_publisher_count =
      static_cast<uint32_t>(
        count_publishers(
          raw_topic_));

    response->doa_publisher_count =
      static_cast<uint32_t>(
        count_publishers(
          doa_topic_));

    response->vad_publisher_count =
      static_cast<uint32_t>(
        count_publishers(
          vad_topic_));


    response->asr_age_sec =
      static_cast<float>(
        seconds_since(
          asr_state_.last_receive_ns));

    response->conference_age_sec =
      static_cast<float>(
        seconds_since(
          conference_state_.
            last_receive_ns));

    response->raw_age_sec =
      static_cast<float>(
        seconds_since(
          raw_state_.last_receive_ns));

    response->doa_age_sec =
      static_cast<float>(
        seconds_since(
          doa_last_receive_ns_));

    response->vad_age_sec =
      static_cast<float>(
        seconds_since(
          vad_last_receive_ns_));
  }


  void publish_diagnostics()
  {
    DiagnosticArray array;
    array.header.stamp = now();

    auto asr =
      make_audio_status(
        "layer02-06/microphone/asr",
        asr_topic_,
        asr_state_,
        expected_asr_channels_);

    auto conference =
      make_audio_status(
        "layer02-06/microphone/conference",
        conference_topic_,
        conference_state_,
        expected_conference_channels_);

    auto raw =
      make_audio_status(
        "layer02-06/microphone/raw",
        raw_topic_,
        raw_state_,
        expected_raw_channels_);

    auto doa =
      make_doa_status();

    auto vad =
      make_vad_status();

    DiagnosticStatus summary;

    summary.name =
      "layer02-06/microphone/summary";

    summary.hardware_id =
      "microphone_array";

    const std::vector<DiagnosticStatus> children{
      asr,
      conference,
      raw,
      doa,
      vad};

    uint8_t worst_level =
      DiagnosticStatus::OK;

    int unhealthy_count = 0;

    for (const auto & child : children) {
      if (child.level !=
          DiagnosticStatus::OK)
      {
        ++unhealthy_count;
      }

      if (child.level > worst_level) {
        worst_level = child.level;
      }
    }

    summary.level = worst_level;

    if (unhealthy_count == 0) {
      summary.message =
        "Microphone array healthy";
    } else {
      summary.message =
        "Microphone array health check failed";
    }

    summary.values.push_back(
      kv(
        "unhealthy_status_count",
        std::to_string(
          unhealthy_count)));

    array.status.push_back(summary);
    array.status.push_back(asr);
    array.status.push_back(conference);
    array.status.push_back(raw);
    array.status.push_back(doa);
    array.status.push_back(vad);

    diagnostic_pub_->publish(array);
  }


  std::string asr_topic_;
  std::string conference_topic_;
  std::string raw_topic_;
  std::string doa_topic_;
  std::string vad_topic_;

  int expected_sample_rate_;
  int expected_samples_per_channel_;
  int expected_asr_channels_;
  int expected_conference_channels_;
  int expected_raw_channels_;

  double expected_rate_hz_;
  double rate_tolerance_hz_;

  std::string expected_encoding_;

  double stale_timeout_sec_;
  double max_header_age_sec_;
  double future_tolerance_sec_;

  int diagnostics_period_ms_;

  AudioState asr_state_;
  AudioState conference_state_;
  AudioState raw_state_;

  bool doa_received_{false};
  int64_t doa_last_receive_ns_{0};
  int64_t doa_last_header_ns_{0};

  bool doa_monotonic_{true};
  bool doa_zero_timestamp_{false};
  bool doa_future_timestamp_{false};

  double doa_azimuth_deg_{0.0};
  bool doa_valid_flag_{false};
  bool doa_speech_detected_{false};

  bool vad_received_{false};
  bool vad_value_{false};
  int64_t vad_last_receive_ns_{0};

  rclcpp::Publisher<
    DiagnosticArray>::SharedPtr
    diagnostic_pub_;

  rclcpp::Service<
    MicrophoneStatus>::SharedPtr
    status_service_;

  rclcpp::Subscription<
    AudioFrame>::SharedPtr
    asr_sub_;

  rclcpp::Subscription<
    AudioFrame>::SharedPtr
    conference_sub_;

  rclcpp::Subscription<
    AudioFrame>::SharedPtr
    raw_sub_;

  rclcpp::Subscription<
    DirectionOfArrival>::SharedPtr
    doa_sub_;

  rclcpp::Subscription<
    std_msgs::msg::Bool>::SharedPtr
    vad_sub_;

  rclcpp::TimerBase::SharedPtr
    diagnostic_timer_;
};


int main(int argc, char * argv[])
{
  rclcpp::init(argc, argv);

  rclcpp::spin(
    std::make_shared<
      MicrophoneArraySupervisor>());

  rclcpp::shutdown();

  return 0;
}
