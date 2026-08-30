#include "humanoid_audio_msgs/msg/audio_frame.hpp"
#include "humanoid_audio_msgs/msg/speaker_state.hpp"

#include "diagnostic_msgs/msg/diagnostic_array.hpp"
#include "diagnostic_msgs/msg/diagnostic_status.hpp"
#include "diagnostic_msgs/msg/key_value.hpp"

#include "rclcpp/rclcpp.hpp"

#include <algorithm>
#include <chrono>
#include <cstddef>
#include <cstdint>
#include <functional>
#include <memory>
#include <mutex>
#include <stdexcept>
#include <string>

namespace humanoid_speaker
{

class SpeakerSupervisor : public rclcpp::Node
{
public:
  using AudioFrame =
    humanoid_audio_msgs::msg::AudioFrame;

  using SpeakerState =
    humanoid_audio_msgs::msg::SpeakerState;

  using DiagnosticArray =
    diagnostic_msgs::msg::DiagnosticArray;

  using DiagnosticStatus =
    diagnostic_msgs::msg::DiagnosticStatus;

  using KeyValue =
    diagnostic_msgs::msg::KeyValue;

  SpeakerSupervisor()
  : Node("speaker_supervisor")
  {
    //
    // ============================================================
    // Topics
    // ============================================================
    //

    audio_topic_ =
      declare_parameter<std::string>(
      "audio_topic",
      "/speaker/audio/playback");

    state_topic_ =
      declare_parameter<std::string>(
      "state_topic",
      "/speaker/state");

    diagnostics_topic_ =
      declare_parameter<std::string>(
      "diagnostics_topic",
      "/diagnostics");

    //
    // ============================================================
    // Timing
    // ============================================================
    //

    state_timeout_ms_ =
      declare_parameter<int64_t>(
      "state_timeout_ms",
      500);

    max_frame_age_ms_ =
      declare_parameter<int64_t>(
      "max_frame_age_ms",
      200);

    diagnostic_rate_hz_ =
      declare_parameter<double>(
      "diagnostic_rate_hz",
      2.0);

    //
    // ============================================================
    // Expected Layer 02-07 PCM contract
    // ============================================================
    //

    expected_sample_rate_ =
      static_cast<uint32_t>(
      declare_parameter<int64_t>(
        "expected_sample_rate",
        16000));

    expected_channels_ =
      static_cast<uint16_t>(
      declare_parameter<int64_t>(
        "expected_channels",
        1));

    expected_samples_per_channel_ =
      static_cast<uint32_t>(
      declare_parameter<int64_t>(
        "expected_samples_per_channel",
        320));

    expected_encoding_ =
      declare_parameter<std::string>(
      "expected_encoding",
      "S16_LE");

    //
    // ============================================================
    // Queue / counter limits
    // ============================================================
    //

    max_queue_frames_ =
      static_cast<uint32_t>(
      declare_parameter<int64_t>(
        "max_queue_frames",
        10));

    max_dropped_frames_warn_ =
      static_cast<uint64_t>(
      declare_parameter<int64_t>(
        "max_dropped_frames_warn",
        0));

    max_stale_frames_warn_ =
      static_cast<uint64_t>(
      declare_parameter<int64_t>(
        "max_stale_frames_warn",
        0));

    max_underruns_warn_ =
      static_cast<uint64_t>(
      declare_parameter<int64_t>(
        "max_underruns_warn",
        0));

    //
    // ============================================================
    // Parameter validation
    // ============================================================
    //

    if (state_timeout_ms_ <= 0)
    {
      throw std::runtime_error(
              "state_timeout_ms must be > 0");
    }

    if (max_frame_age_ms_ <= 0)
    {
      throw std::runtime_error(
              "max_frame_age_ms must be > 0");
    }

    if (diagnostic_rate_hz_ <= 0.0)
    {
      throw std::runtime_error(
              "diagnostic_rate_hz must be > 0");
    }

    if (expected_sample_rate_ == 0U)
    {
      throw std::runtime_error(
              "expected_sample_rate must be > 0");
    }

    if (expected_channels_ == 0U)
    {
      throw std::runtime_error(
              "expected_channels must be > 0");
    }

    if (expected_samples_per_channel_ == 0U)
    {
      throw std::runtime_error(
              "expected_samples_per_channel must be > 0");
    }

    if (max_queue_frames_ == 0U)
    {
      throw std::runtime_error(
              "max_queue_frames must be > 0");
    }

    //
    // ============================================================
    // QoS
    // ============================================================
    //

    //
    // Must match /speaker/audio/playback:
    //
    // RELIABLE
    // VOLATILE
    // KEEP_LAST(5)
    //
    auto audio_qos =
      rclcpp::QoS(
      rclcpp::KeepLast(5));

    audio_qos.reliable();
    audio_qos.durability_volatile();

    //
    // /speaker/state
    //
    auto state_qos =
      rclcpp::QoS(
      rclcpp::KeepLast(1));

    state_qos.reliable();
    state_qos.durability_volatile();

    //
    // /diagnostics
    //
    auto diagnostic_qos =
      rclcpp::QoS(
      rclcpp::KeepLast(10));

    diagnostic_qos.reliable();
    diagnostic_qos.durability_volatile();

    //
    // ============================================================
    // Subscribers
    // ============================================================
    //

    audio_sub_ =
      create_subscription<AudioFrame>(
      audio_topic_,
      audio_qos,
      std::bind(
        &SpeakerSupervisor::audio_callback,
        this,
        std::placeholders::_1));

    state_sub_ =
      create_subscription<SpeakerState>(
      state_topic_,
      state_qos,
      std::bind(
        &SpeakerSupervisor::state_callback,
        this,
        std::placeholders::_1));

    //
    // ============================================================
    // Diagnostics publisher
    // ============================================================
    //

    diagnostics_pub_ =
      create_publisher<DiagnosticArray>(
      diagnostics_topic_,
      diagnostic_qos);

    //
    // ============================================================
    // Diagnostics timer
    // ============================================================
    //

    const auto period =
      std::chrono::duration_cast<
      std::chrono::nanoseconds>(
      std::chrono::duration<double>(
        1.0 / diagnostic_rate_hz_));

    last_diagnostic_ns_ =
      now().nanoseconds();

    diagnostic_timer_ =
      create_wall_timer(
      period,
      std::bind(
        &SpeakerSupervisor::publish_diagnostics,
        this));

    RCLCPP_INFO(
      get_logger(),
      "Layer 02-07 speaker supervisor started");

    RCLCPP_INFO(
      get_logger(),
      "audio=%s state=%s diagnostics=%s",
      audio_topic_.c_str(),
      state_topic_.c_str(),
      diagnostics_topic_.c_str());
  }

private:
  //
  // ============================================================
  // Snapshot
  // ============================================================
  //

  struct Snapshot
  {
    bool have_state{false};

    SpeakerState state{};

    int64_t last_state_rx_ns{0};

    bool have_audio{false};

    uint32_t sample_rate{0U};

    uint16_t channels{0U};

    uint32_t samples_per_channel{0U};

    std::string encoding{};

    bool timestamp_zero{false};

    double timestamp_age_ms{0.0};

    uint64_t frames_interval{0U};
  };

  //
  // ============================================================
  // Diagnostic helper functions
  // ============================================================
  //

  static KeyValue make_value(
    const std::string & key,
    const std::string & text)
  {
    KeyValue result;

    result.key =
      key;

    result.value =
      text;

    return result;
  }

  static std::string bool_string(
    bool value)
  {
    return value ?
      "true" :
      "false";
  }

  static std::string level_string(
    uint8_t level)
  {
    if (level == DiagnosticStatus::OK)
    {
      return "OK";
    }

    if (level == DiagnosticStatus::WARN)
    {
      return "WARN";
    }

    if (level == DiagnosticStatus::ERROR)
    {
      return "ERROR";
    }

    if (level == DiagnosticStatus::STALE)
    {
      return "STALE";
    }

    return "UNKNOWN";
  }

  static DiagnosticStatus make_status(
    const std::string & name)
  {
    DiagnosticStatus status;

    status.name =
      name;

    status.hardware_id =
      "humanoid_speaker";

    status.level =
      DiagnosticStatus::OK;

    status.message =
      "OK";

    return status;
  }

  //
  // ============================================================
  // /speaker/audio/playback callback
  // ============================================================
  //

  void audio_callback(
    const AudioFrame::SharedPtr msg)
  {
    if (!msg)
    {
      return;
    }

    const auto receive_time =
      now();

    const bool zero_stamp =
      msg->header.stamp.sec == 0 &&
      msg->header.stamp.nanosec == 0U;

    double age_ms = 0.0;

    if (!zero_stamp)
    {
      const rclcpp::Time source_time(
        msg->header.stamp,
        receive_time.get_clock_type());

      age_ms =
        static_cast<double>(
        (
          receive_time -
          source_time
        ).nanoseconds()) /
        1000000.0;
    }

    std::lock_guard<std::mutex> lock(
      mutex_);

    have_audio_ =
      true;

    latest_sample_rate_ =
      msg->sample_rate;

    latest_channels_ =
      msg->channels;

    latest_samples_per_channel_ =
      msg->samples_per_channel;

    latest_encoding_ =
      msg->encoding;

    latest_timestamp_zero_ =
      zero_stamp;

    latest_timestamp_age_ms_ =
      age_ms;

    ++frames_since_diagnostic_;
  }

  //
  // ============================================================
  // /speaker/state callback
  // ============================================================
  //

  void state_callback(
    const SpeakerState::SharedPtr msg)
  {
    if (!msg)
    {
      return;
    }

    const int64_t receive_ns =
      now().nanoseconds();

    std::lock_guard<std::mutex> lock(
      mutex_);

    latest_state_ =
      *msg;

    have_state_ =
      true;

    last_state_rx_ns_ =
      receive_ns;
  }

  //
  // ============================================================
  // Take thread-safe snapshot
  // ============================================================
  //

  Snapshot take_snapshot()
  {
    std::lock_guard<std::mutex> lock(
      mutex_);

    Snapshot result;

    result.have_state =
      have_state_;

    result.state =
      latest_state_;

    result.last_state_rx_ns =
      last_state_rx_ns_;

    result.have_audio =
      have_audio_;

    result.sample_rate =
      latest_sample_rate_;

    result.channels =
      latest_channels_;

    result.samples_per_channel =
      latest_samples_per_channel_;

    result.encoding =
      latest_encoding_;

    result.timestamp_zero =
      latest_timestamp_zero_;

    result.timestamp_age_ms =
      latest_timestamp_age_ms_;

    result.frames_interval =
      frames_since_diagnostic_;

    //
    // Rate measurement is interval based.
    //
    frames_since_diagnostic_ =
      0U;

    return result;
  }

  //
  // ============================================================
  // State freshness
  // ============================================================
  //

  bool state_is_fresh(
    const Snapshot & data,
    int64_t current_ns,
    double & state_age_ms) const
  {
    if (!data.have_state)
    {
      state_age_ms =
        0.0;

      return false;
    }

    state_age_ms =
      static_cast<double>(
      current_ns -
      data.last_state_rx_ns) /
      1000000.0;

    return
      state_age_ms <=
      static_cast<double>(
        state_timeout_ms_);
  }

  //
  // ============================================================
  // INPUT diagnostic
  // ============================================================
  //

  DiagnosticStatus make_input_status(
    const Snapshot & data,
    std::size_t publisher_count,
    double observed_rate_hz)
  {
    auto status =
      make_status(
      "layer02-07/speaker/input");

    status.values.push_back(
      make_value(
        "publisher_count",
        std::to_string(
          publisher_count)));

    status.values.push_back(
      make_value(
        "observed_rate_hz",
        std::to_string(
          observed_rate_hz)));

    status.values.push_back(
      make_value(
        "frame_seen",
        bool_string(
          data.have_audio)));

    //
    // No publisher:
    //
    // WARN rather than ERROR.
    //
    // The speaker can be physically healthy while no TTS/audio
    // publisher currently exists.
    //
    if (publisher_count == 0U)
    {
      status.level =
        DiagnosticStatus::WARN;

      status.message =
        "no /speaker/audio/playback publisher";

      return status;
    }

    //
    // Production contract:
    // exactly one canonical publisher.
    //
    if (publisher_count > 1U)
    {
      status.level =
        DiagnosticStatus::ERROR;

      status.message =
        "multiple /speaker/audio/playback publishers";

      return status;
    }

    if (!data.have_audio)
    {
      status.level =
        DiagnosticStatus::WARN;

      status.message =
        "publisher present but no AudioFrame received";

      return status;
    }

    status.values.push_back(
      make_value(
        "sample_rate",
        std::to_string(
          data.sample_rate)));

    status.values.push_back(
      make_value(
        "channels",
        std::to_string(
          data.channels)));

    status.values.push_back(
      make_value(
        "samples_per_channel",
        std::to_string(
          data.samples_per_channel)));

    status.values.push_back(
      make_value(
        "encoding",
        data.encoding));

    status.values.push_back(
      make_value(
        "timestamp_zero",
        bool_string(
          data.timestamp_zero)));

    status.values.push_back(
      make_value(
        "timestamp_age_ms_at_receive",
        std::to_string(
          data.timestamp_age_ms)));

    //
    // PCM contract.
    //
    if (
      data.sample_rate !=
      expected_sample_rate_)
    {
      status.level =
        DiagnosticStatus::ERROR;

      status.message =
        "speaker input sample rate mismatch";

      return status;
    }

    if (
      data.channels !=
      expected_channels_)
    {
      status.level =
        DiagnosticStatus::ERROR;

      status.message =
        "speaker input channel mismatch";

      return status;
    }

    if (
      data.samples_per_channel !=
      expected_samples_per_channel_)
    {
      status.level =
        DiagnosticStatus::ERROR;

      status.message =
        "speaker input samples_per_channel mismatch";

      return status;
    }

    if (
      data.encoding !=
      expected_encoding_)
    {
      status.level =
        DiagnosticStatus::ERROR;

      status.message =
        "speaker input encoding mismatch";

      return status;
    }

    //
    // Timestamp.
    //
    if (data.timestamp_zero)
    {
      status.level =
        DiagnosticStatus::ERROR;

      status.message =
        "speaker input timestamp is zero";

      return status;
    }

    if (
      data.timestamp_age_ms >
      static_cast<double>(
        max_frame_age_ms_))
    {
      status.level =
        DiagnosticStatus::ERROR;

      status.message =
        "speaker input frame is stale";

      return status;
    }

    if (
      data.timestamp_age_ms <
      -static_cast<double>(
        max_frame_age_ms_))
    {
      status.level =
        DiagnosticStatus::ERROR;

      status.message =
        "speaker input timestamp too far in future";

      return status;
    }

    status.level =
      DiagnosticStatus::OK;

    status.message =
      "speaker input contract healthy";

    return status;
  }

  //
  // ============================================================
  // DEVICE diagnostic
  // ============================================================
  //

  DiagnosticStatus make_device_status(
    const Snapshot & data,
    bool state_fresh,
    double state_age_ms)
  {
    auto status =
      make_status(
      "layer02-07/speaker/device");

    status.values.push_back(
      make_value(
        "state_seen",
        bool_string(
          data.have_state)));

    status.values.push_back(
      make_value(
        "state_age_ms",
        std::to_string(
          state_age_ms)));

    if (!data.have_state)
    {
      status.level =
        DiagnosticStatus::STALE;

      status.message =
        "no /speaker/state received";

      return status;
    }

    if (!state_fresh)
    {
      status.level =
        DiagnosticStatus::STALE;

      status.message =
        "/speaker/state is stale";

      return status;
    }

    const auto & state =
      data.state;

    status.values.push_back(
      make_value(
        "device_connected",
        bool_string(
          state.device_connected)));

    status.values.push_back(
      make_value(
        "backend",
        state.backend));

    status.values.push_back(
      make_value(
        "device",
        state.device));

    status.values.push_back(
      make_value(
        "status",
        state.status));

    status.values.push_back(
      make_value(
        "sample_rate",
        std::to_string(
          state.sample_rate)));

    status.values.push_back(
      make_value(
        "channels",
        std::to_string(
          state.channels)));

    status.values.push_back(
      make_value(
        "samples_per_channel",
        std::to_string(
          state.samples_per_channel)));

    status.values.push_back(
      make_value(
        "encoding",
        state.encoding));

    //
    // State contract must also match.
    //
    if (
      state.sample_rate !=
      expected_sample_rate_ ||
      state.channels !=
      expected_channels_ ||
      state.samples_per_channel !=
      expected_samples_per_channel_ ||
      state.encoding !=
      expected_encoding_)
    {
      status.level =
        DiagnosticStatus::ERROR;

      status.message =
        "speaker state PCM contract mismatch";

      return status;
    }

    if (!state.device_connected)
    {
      status.level =
        DiagnosticStatus::ERROR;

      status.message =
        "speaker playback device disconnected";

      return status;
    }

    status.level =
      DiagnosticStatus::OK;

    status.message =
      "speaker backend/device healthy";

    return status;
  }

  //
  // ============================================================
  // PLAYBACK diagnostic
  // ============================================================
  //

  DiagnosticStatus make_playback_status(
    const Snapshot & data,
    bool state_fresh)
  {
    auto status =
      make_status(
      "layer02-07/speaker/playback");

    if (
      !data.have_state ||
      !state_fresh)
    {
      status.level =
        DiagnosticStatus::STALE;

      status.message =
        "speaker playback state unavailable";

      return status;
    }

    const auto & state =
      data.state;

    status.values.push_back(
      make_value(
        "playback_active",
        bool_string(
          state.playback_active)));

    status.values.push_back(
      make_value(
        "muted",
        bool_string(
          state.muted)));

    status.values.push_back(
      make_value(
        "gain",
        std::to_string(
          state.gain)));

    status.values.push_back(
      make_value(
        "frames_received",
        std::to_string(
          state.frames_received)));

    status.values.push_back(
      make_value(
        "frames_played",
        std::to_string(
          state.frames_played)));

    //
    // Impossible counter condition.
    //
    if (
      state.frames_played >
      state.frames_received)
    {
      status.level =
        DiagnosticStatus::ERROR;

      status.message =
        "frames_played exceeds frames_received";

      return status;
    }

    //
    // Audio entered /speaker_output but nothing has ever reached
    // the backend.
    //
    if (
      state.frames_received > 0U &&
      state.frames_played == 0U &&
      state.device_connected)
    {
      status.level =
        DiagnosticStatus::WARN;

      status.message =
        "audio received but no frame has been played";

      return status;
    }

    //
    // IMPORTANT:
    //
    // playback_active=false does NOT mean failure.
    //
    // An idle speaker is healthy.
    //
    status.level =
      DiagnosticStatus::OK;

    status.message =
      state.playback_active ?
      "speaker playback active and healthy" :
      "speaker playback idle and healthy";

    return status;
  }

  //
  // ============================================================
  // BUFFER diagnostic
  // ============================================================
  //

  DiagnosticStatus make_buffer_status(
    const Snapshot & data,
    bool state_fresh)
  {
    auto status =
      make_status(
      "layer02-07/speaker/buffer");

    if (
      !data.have_state ||
      !state_fresh)
    {
      status.level =
        DiagnosticStatus::STALE;

      status.message =
        "speaker buffer state unavailable";

      return status;
    }

    const auto & state =
      data.state;

    //
    // ============================================================
    // Recent fault deltas
    // ============================================================
    //
    // SpeakerState counters are cumulative over the lifetime of
    // /speaker_output.
    //
    // Diagnostics must detect NEW faults but must also be able to
    // recover after the fault condition disappears.
    //

    uint64_t dropped_delta = 0U;
    uint64_t stale_delta = 0U;
    uint64_t underrun_delta = 0U;

    if (have_counter_baseline_)
    {
      dropped_delta =
        state.dropped_frames >= previous_dropped_frames_ ?
        state.dropped_frames - previous_dropped_frames_ :
        state.dropped_frames;

      stale_delta =
        state.stale_frames >= previous_stale_frames_ ?
        state.stale_frames - previous_stale_frames_ :
        state.stale_frames;

      underrun_delta =
        state.underrun_count >= previous_underrun_count_ ?
        state.underrun_count - previous_underrun_count_ :
        state.underrun_count;
    }

    previous_dropped_frames_ =
      state.dropped_frames;

    previous_stale_frames_ =
      state.stale_frames;

    previous_underrun_count_ =
      state.underrun_count;

    have_counter_baseline_ =
      true;

    status.values.push_back(
      make_value(
        "dropped_frames_delta",
        std::to_string(
          dropped_delta)));

    status.values.push_back(
      make_value(
        "stale_frames_delta",
        std::to_string(
          stale_delta)));

    status.values.push_back(
      make_value(
        "underrun_delta",
        std::to_string(
          underrun_delta)));

    status.values.push_back(
      make_value(
        "queue_frames",
        std::to_string(
          state.queue_frames)));

    status.values.push_back(
      make_value(
        "max_queue_frames",
        std::to_string(
          max_queue_frames_)));

    status.values.push_back(
      make_value(
        "dropped_frames",
        std::to_string(
          state.dropped_frames)));

    status.values.push_back(
      make_value(
        "stale_frames",
        std::to_string(
          state.stale_frames)));

    status.values.push_back(
      make_value(
        "underrun_count",
        std::to_string(
          state.underrun_count)));

    status.values.push_back(
      make_value(
        "reconnect_count",
        std::to_string(
          state.reconnect_count)));

    if (
      state.queue_frames >
      max_queue_frames_)
    {
      status.level =
        DiagnosticStatus::ERROR;

      status.message =
        "speaker queue exceeds configured maximum";

      return status;
    }

    if (
      dropped_delta >
      max_dropped_frames_warn_)
    {
      status.level =
        DiagnosticStatus::WARN;

      status.message =
        "speaker dropped frames detected";

      return status;
    }

    if (
      stale_delta >
      max_stale_frames_warn_)
    {
      status.level =
        DiagnosticStatus::WARN;

      status.message =
        "speaker stale frames detected";

      return status;
    }

    if (
      underrun_delta >
      max_underruns_warn_)
    {
      status.level =
        DiagnosticStatus::WARN;

      status.message =
        "speaker underrun detected";

      return status;
    }

    status.level =
      DiagnosticStatus::OK;

    status.message =
      "speaker queue and counters healthy";

    return status;
  }

  //
  // ============================================================
  // SUMMARY diagnostic
  // ============================================================
  //

  DiagnosticStatus make_summary_status(
    const DiagnosticStatus & input,
    const DiagnosticStatus & device,
    const DiagnosticStatus & playback,
    const DiagnosticStatus & buffer)
  {
    auto status =
      make_status(
      "layer02-07/speaker/summary");

    //
    // ROS diagnostic levels:
    //
    // 0 = OK
    // 1 = WARN
    // 2 = ERROR
    // 3 = STALE
    //
    // Therefore numerical max gives the worst status.
    //
    status.level =
      std::max(
      std::max(
        input.level,
        device.level),
      std::max(
        playback.level,
        buffer.level));

    status.values.push_back(
      make_value(
        "input",
        level_string(
          input.level)));

    status.values.push_back(
      make_value(
        "device",
        level_string(
          device.level)));

    status.values.push_back(
      make_value(
        "playback",
        level_string(
          playback.level)));

    status.values.push_back(
      make_value(
        "buffer",
        level_string(
          buffer.level)));

    if (
      status.level ==
      DiagnosticStatus::OK)
    {
      status.message =
        "speaker subsystem healthy";
    }
    else
    {
      status.message =
        "one or more speaker diagnostics are not OK";
    }

    return status;
  }

  //
  // ============================================================
  // Diagnostics timer callback
  // ============================================================
  //

  void publish_diagnostics()
  {
    const auto current_time =
      now();

    const int64_t current_ns =
      current_time.nanoseconds();

    //
    // Copy ROS observations while holding the internal mutex only
    // briefly.
    //
    const Snapshot data =
      take_snapshot();

    //
    // Determine how many publishers currently exist for the
    // canonical speaker playback stream.
    //
    const std::size_t publisher_count =
      get_publishers_info_by_topic(
      audio_topic_).size();

    //
    // Calculate interval rate.
    //
    double elapsed_seconds =
      0.0;

    if (
      current_ns >
      last_diagnostic_ns_)
    {
      elapsed_seconds =
        static_cast<double>(
        current_ns -
        last_diagnostic_ns_) /
        1000000000.0;
    }

    last_diagnostic_ns_ =
      current_ns;

    double observed_rate_hz =
      0.0;

    if (elapsed_seconds > 0.0)
    {
      observed_rate_hz =
        static_cast<double>(
        data.frames_interval) /
        elapsed_seconds;
    }

    //
    // Check state freshness.
    //
    double state_age_ms =
      0.0;

    const bool state_fresh =
      state_is_fresh(
      data,
      current_ns,
      state_age_ms);

    //
    // Generate individual diagnostics.
    //
    const auto input =
      make_input_status(
      data,
      publisher_count,
      observed_rate_hz);

    const auto device =
      make_device_status(
      data,
      state_fresh,
      state_age_ms);

    const auto playback =
      make_playback_status(
      data,
      state_fresh);

    const auto buffer =
      make_buffer_status(
      data,
      state_fresh);

    const auto summary =
      make_summary_status(
      input,
      device,
      playback,
      buffer);

    //
    // Publish one DiagnosticArray containing exactly the five
    // Layer 02-07 diagnostics.
    //
    DiagnosticArray array;

    array.header.stamp =
      current_time;

    //
    // Keep summary first.
    //
    array.status.push_back(
      summary);

    array.status.push_back(
      input);

    array.status.push_back(
      device);

    array.status.push_back(
      playback);

    array.status.push_back(
      buffer);

    diagnostics_pub_->publish(
      array);
  }

  //
  // ============================================================
  // ROS interfaces
  // ============================================================
  //

  rclcpp::Subscription<AudioFrame>::SharedPtr
    audio_sub_;

  rclcpp::Subscription<SpeakerState>::SharedPtr
    state_sub_;

  rclcpp::Publisher<DiagnosticArray>::SharedPtr
    diagnostics_pub_;

  rclcpp::TimerBase::SharedPtr
    diagnostic_timer_;

  //
  // ============================================================
  // Parameters
  // ============================================================
  //

  std::string audio_topic_;

  std::string state_topic_;

  std::string diagnostics_topic_;

  int64_t state_timeout_ms_{
    500};

  int64_t max_frame_age_ms_{
    200};

  double diagnostic_rate_hz_{
    2.0};

  uint32_t expected_sample_rate_{
    16000U};

  uint16_t expected_channels_{
    1U};

  uint32_t expected_samples_per_channel_{
    320U};

  std::string expected_encoding_{
    "S16_LE"};

  uint32_t max_queue_frames_{
    10U};

  uint64_t max_dropped_frames_warn_{
    0U};

  uint64_t max_stale_frames_warn_{
    0U};

  uint64_t max_underruns_warn_{
    0U};

  //
  // ============================================================
  // Runtime observations
  // ============================================================
  //

  //
  // ============================================================
  // Recent cumulative-counter baseline
  // ============================================================
  //

  bool have_counter_baseline_{
    false};

  uint64_t previous_dropped_frames_{
    0U};

  uint64_t previous_stale_frames_{
    0U};

  uint64_t previous_underrun_count_{
    0U};

  std::mutex mutex_;

  bool have_state_{
    false};

  SpeakerState latest_state_{};

  int64_t last_state_rx_ns_{
    0};

  bool have_audio_{
    false};

  uint32_t latest_sample_rate_{
    0U};

  uint16_t latest_channels_{
    0U};

  uint32_t latest_samples_per_channel_{
    0U};

  std::string latest_encoding_{};

  bool latest_timestamp_zero_{
    false};

  double latest_timestamp_age_ms_{
    0.0};

  uint64_t frames_since_diagnostic_{
    0U};

  int64_t last_diagnostic_ns_{
    0};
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
    humanoid_speaker::SpeakerSupervisor>();

  rclcpp::spin(
    node);

  rclcpp::shutdown();

  return 0;
}