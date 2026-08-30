#include "humanoid_audio_msgs/msg/audio_frame.hpp"

#include "diagnostic_msgs/msg/diagnostic_array.hpp"
#include "diagnostic_msgs/msg/diagnostic_status.hpp"

#include "rclcpp/rclcpp.hpp"

#include <chrono>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <memory>
#include <string>
#include <unordered_map>
#include <vector>

namespace humanoid_speaker
{

class SpeakerFaultInjectionTest : public rclcpp::Node
{
public:
  using AudioFrame =
    humanoid_audio_msgs::msg::AudioFrame;

  using DiagnosticArray =
    diagnostic_msgs::msg::DiagnosticArray;

  using DiagnosticStatus =
    diagnostic_msgs::msg::DiagnosticStatus;

  enum class Phase : uint8_t
  {
    WAIT_HEALTHY = 0,
    BAD_ENCODING,
    RECOVER_BAD_ENCODING,
    STALE_TIMESTAMP,
    RECOVER_STALE_TIMESTAMP,
    OVERLOAD,
    RECOVER_OVERLOAD,
    DONE,
    FAILED
  };

  SpeakerFaultInjectionTest()
  : Node("speaker_fault_injection_test")
  {
    audio_topic_ =
      declare_parameter<std::string>(
      "audio_topic",
      "/speaker/audio/playback");

    diagnostics_topic_ =
      declare_parameter<std::string>(
      "diagnostics_topic",
      "/diagnostics");

    sample_rate_ =
      static_cast<uint32_t>(
      declare_parameter<int64_t>(
        "sample_rate",
        16000));

    samples_per_channel_ =
      static_cast<uint32_t>(
      declare_parameter<int64_t>(
        "samples_per_channel",
        320));

    frequency_hz_ =
      declare_parameter<double>(
      "frequency_hz",
      440.0);

    normal_rate_hz_ =
      declare_parameter<double>(
      "normal_rate_hz",
      50.0);

    overload_rate_hz_ =
      declare_parameter<double>(
      "overload_rate_hz",
      500.0);

    stale_age_ms_ =
      declare_parameter<int64_t>(
      "stale_age_ms",
      1000);

    required_recovery_cycles_ =
      static_cast<uint32_t>(
      declare_parameter<int64_t>(
        "required_recovery_cycles",
        3));

    timeout_sec_ =
      declare_parameter<double>(
      "timeout_sec",
      45.0);

    auto audio_qos =
      rclcpp::QoS(
      rclcpp::KeepLast(5));

    audio_qos.reliable();
    audio_qos.durability_volatile();

    auto diagnostic_qos =
      rclcpp::QoS(
      rclcpp::KeepLast(10));

    diagnostic_qos.reliable();
    diagnostic_qos.durability_volatile();

    audio_pub_ =
      create_publisher<AudioFrame>(
      audio_topic_,
      audio_qos);

    diagnostics_sub_ =
      create_subscription<DiagnosticArray>(
      diagnostics_topic_,
      diagnostic_qos,
      std::bind(
        &SpeakerFaultInjectionTest::diagnostics_callback,
        this,
        std::placeholders::_1));

    //
    // 1-ms scheduler.
    //
    // Actual publish interval is controlled by the active phase.
    //
    publish_timer_ =
      create_wall_timer(
      std::chrono::milliseconds(1),
      std::bind(
        &SpeakerFaultInjectionTest::publish_tick,
        this));

    timeout_timer_ =
      create_wall_timer(
      std::chrono::milliseconds(100),
      std::bind(
        &SpeakerFaultInjectionTest::timeout_tick,
        this));

    start_time_ =
      std::chrono::steady_clock::now();

    last_publish_time_ =
      start_time_;

    RCLCPP_INFO(
      get_logger(),
      "====================================================");

    RCLCPP_INFO(
      get_logger(),
      "LAYER 02-07.09 FAULT INJECTION TEST STARTED");

    RCLCPP_INFO(
      get_logger(),
      "Phase 1: waiting for healthy baseline");

    RCLCPP_INFO(
      get_logger(),
      "====================================================");
  }

  bool success() const noexcept
  {
    return success_;
  }

private:
  static bool is_non_ok(
    uint8_t level)
  {
    return
      level !=
      DiagnosticStatus::OK;
  }

  double active_publish_rate_hz() const
  {
    if (phase_ == Phase::OVERLOAD)
    {
      return overload_rate_hz_;
    }

    return normal_rate_hz_;
  }

  void publish_tick()
  {
    if (
      done_ ||
      phase_ == Phase::DONE ||
      phase_ == Phase::FAILED)
    {
      return;
    }

    const auto now_steady =
      std::chrono::steady_clock::now();

    const double rate =
      active_publish_rate_hz();

    const auto required_period =
      std::chrono::duration<double>(
      1.0 / rate);

    if (
      now_steady -
      last_publish_time_ <
      required_period)
    {
      return;
    }

    last_publish_time_ =
      now_steady;

    publish_audio_frame();
  }

  void publish_audio_frame()
  {
    AudioFrame msg;

    //
    // ------------------------------------------------------------
    // Timestamp
    // ------------------------------------------------------------
    //

    if (
      phase_ ==
      Phase::STALE_TIMESTAMP)
    {
      const int64_t current_ns =
        now().nanoseconds();

      const int64_t stale_ns =
        current_ns -
        stale_age_ms_ *
        1000000LL;

      msg.header.stamp.sec =
        static_cast<int32_t>(
        stale_ns /
        1000000000LL);

      msg.header.stamp.nanosec =
        static_cast<uint32_t>(
        stale_ns %
        1000000000LL);
    }
    else
    {
      msg.header.stamp =
        now();
    }

    msg.header.frame_id =
      "speaker_fault_injection_test";

    //
    // ------------------------------------------------------------
    // PCM metadata
    // ------------------------------------------------------------
    //

    msg.sample_rate =
      sample_rate_;

    msg.channels =
      1U;

    msg.samples_per_channel =
      samples_per_channel_;

    if (
      phase_ ==
      Phase::BAD_ENCODING)
    {
      //
      // Deliberately invalid.
      //
      msg.encoding =
        "BAD_ENCODING";
    }
    else
    {
      msg.encoding =
        "S16_LE";
    }

    //
    // ------------------------------------------------------------
    // Valid 440-Hz PCM payload
    // ------------------------------------------------------------
    //

    msg.data.resize(
      static_cast<std::size_t>(
        samples_per_channel_) *
      2U);

    constexpr double two_pi =
      6.28318530717958647692;

    const double phase_step =
      two_pi *
      frequency_hz_ /
      static_cast<double>(
        sample_rate_);

    const double amplitude =
      0.25 *
      32767.0;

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
          amplitude *
          std::sin(
            phase_oscillator_)));

      const uint16_t encoded =
        static_cast<uint16_t>(
        sample);

      const std::size_t offset =
        i * 2U;

      msg.data[offset] =
        static_cast<uint8_t>(
        encoded &
        0xFFU);

      msg.data[offset + 1U] =
        static_cast<uint8_t>(
        (encoded >> 8U) &
        0xFFU);

      phase_oscillator_ +=
        phase_step;

      if (
        phase_oscillator_ >=
        two_pi)
      {
        phase_oscillator_ =
          std::fmod(
          phase_oscillator_,
          two_pi);
      }
    }

    audio_pub_->publish(
      msg);
  }

  bool status_level(
    const std::unordered_map<
      std::string,
      uint8_t> & levels,
    const std::string & name,
    uint8_t & result) const
  {
    const auto it =
      levels.find(
      name);

    if (it == levels.end())
    {
      return false;
    }

    result =
      it->second;

    return true;
  }

  bool all_required_ok(
    const std::unordered_map<
      std::string,
      uint8_t> & levels) const
  {
    static const std::vector<std::string>
    names =
    {
      "layer02-07/speaker/summary",
      "layer02-07/speaker/input",
      "layer02-07/speaker/device",
      "layer02-07/speaker/playback",
      "layer02-07/speaker/buffer"
    };

    for (
      const auto & name :
      names)
    {
      const auto it =
        levels.find(
        name);

      if (
        it == levels.end() ||
        it->second !=
        DiagnosticStatus::OK)
      {
        return false;
      }
    }

    return true;
  }

  void diagnostics_callback(
    const DiagnosticArray::SharedPtr msg)
  {
    if (
      !msg ||
      done_)
    {
      return;
    }

    std::unordered_map<
      std::string,
      uint8_t> levels;

    for (
      const auto & status :
      msg->status)
    {
      levels[status.name] =
        status.level;
    }

    uint8_t summary_level = 255U;
    uint8_t input_level = 255U;
    uint8_t buffer_level = 255U;

    const bool have_summary =
      status_level(
      levels,
      "layer02-07/speaker/summary",
      summary_level);

    const bool have_input =
      status_level(
      levels,
      "layer02-07/speaker/input",
      input_level);

    const bool have_buffer =
      status_level(
      levels,
      "layer02-07/speaker/buffer",
      buffer_level);

    if (
      !have_summary ||
      !have_input ||
      !have_buffer)
    {
      return;
    }

    switch (phase_)
    {
      //
      // ==========================================================
      // PHASE 1: establish healthy baseline
      // ==========================================================
      //
      case Phase::WAIT_HEALTHY:
      {
        if (all_required_ok(levels))
        {
          ++healthy_cycles_;

          if (
            healthy_cycles_ >=
            required_recovery_cycles_)
          {
            RCLCPP_INFO(
              get_logger(),
              "[PASS] healthy baseline established");

            transition_to(
              Phase::BAD_ENCODING);

            RCLCPP_INFO(
              get_logger(),
              "Phase 2: injecting BAD_ENCODING");
          }
        }
        else
        {
          healthy_cycles_ =
            0U;
        }

        break;
      }

      //
      // ==========================================================
      // PHASE 2: invalid encoding
      // ==========================================================
      //
      case Phase::BAD_ENCODING:
      {
        if (
          input_level ==
            DiagnosticStatus::ERROR &&
          summary_level ==
            DiagnosticStatus::ERROR)
        {
          RCLCPP_INFO(
            get_logger(),
            "[PASS] bad encoding detected by supervisor");

          transition_to(
            Phase::RECOVER_BAD_ENCODING);

          RCLCPP_INFO(
            get_logger(),
            "Phase 3: recovering from BAD_ENCODING");
        }

        break;
      }

      //
      // ==========================================================
      // PHASE 3: recovery
      // ==========================================================
      //
      case Phase::RECOVER_BAD_ENCODING:
      {
        if (
          evaluate_recovery(
            levels))
        {
          RCLCPP_INFO(
            get_logger(),
            "[PASS] recovered from bad encoding");

          transition_to(
            Phase::STALE_TIMESTAMP);

          RCLCPP_INFO(
            get_logger(),
            "Phase 4: injecting stale timestamps");
        }

        break;
      }

      //
      // ==========================================================
      // PHASE 4: stale timestamp
      // ==========================================================
      //
      case Phase::STALE_TIMESTAMP:
      {
        if (
          input_level ==
            DiagnosticStatus::ERROR &&
          summary_level ==
            DiagnosticStatus::ERROR)
        {
          RCLCPP_INFO(
            get_logger(),
            "[PASS] stale timestamp detected by supervisor");

          transition_to(
            Phase::RECOVER_STALE_TIMESTAMP);

          RCLCPP_INFO(
            get_logger(),
            "Phase 5: recovering from stale timestamps");
        }

        break;
      }

      //
      // ==========================================================
      // PHASE 5: recovery
      // ==========================================================
      //
      case Phase::RECOVER_STALE_TIMESTAMP:
      {
        if (
          evaluate_recovery(
            levels))
        {
          RCLCPP_INFO(
            get_logger(),
            "[PASS] recovered from stale timestamp fault");

          transition_to(
            Phase::OVERLOAD);

          RCLCPP_INFO(
            get_logger(),
            "Phase 6: injecting queue overload at %.1f Hz",
            overload_rate_hz_);
        }

        break;
      }

      //
      // ==========================================================
      // PHASE 6: overload
      // ==========================================================
      //
      case Phase::OVERLOAD:
      {
        if (
          is_non_ok(
            buffer_level) &&
          is_non_ok(
            summary_level))
        {
          RCLCPP_INFO(
            get_logger(),
            "[PASS] overload/drop condition detected");

          transition_to(
            Phase::RECOVER_OVERLOAD);

          RCLCPP_INFO(
            get_logger(),
            "Phase 7: returning to nominal 50-Hz stream");
        }

        break;
      }

      //
      // ==========================================================
      // PHASE 7: recovery
      // ==========================================================
      //
      case Phase::RECOVER_OVERLOAD:
      {
        if (
          evaluate_recovery(
            levels))
        {
          RCLCPP_INFO(
            get_logger(),
            "[PASS] recovered from overload fault");

          finish(
            true,
            "all software fault-injection scenarios passed");
        }

        break;
      }

      case Phase::DONE:
      case Phase::FAILED:
      default:
        break;
    }
  }

  bool evaluate_recovery(
    const std::unordered_map<
      std::string,
      uint8_t> & levels)
  {
    if (
      all_required_ok(
        levels))
    {
      ++healthy_cycles_;
    }
    else
    {
      healthy_cycles_ =
        0U;
    }

    return
      healthy_cycles_ >=
      required_recovery_cycles_;
  }

  void transition_to(
    Phase next_phase)
  {
    phase_ =
      next_phase;

    healthy_cycles_ =
      0U;

    phase_start_time_ =
      std::chrono::steady_clock::now();

    //
    // Allow the new rate/mode to publish immediately.
    //
    last_publish_time_ =
      std::chrono::steady_clock::time_point{};
  }

  void timeout_tick()
  {
    if (done_)
    {
      return;
    }

    const double global_elapsed =
      std::chrono::duration<double>(
      std::chrono::steady_clock::now() -
      start_time_).count();

    if (
      global_elapsed >=
      timeout_sec_)
    {
      finish(
        false,
        "global fault-injection timeout");
    }
  }

  void finish(
    bool success,
    const std::string & reason)
  {
    if (done_)
    {
      return;
    }

    done_ =
      true;

    success_ =
      success;

    if (success)
    {
      phase_ =
        Phase::DONE;

      RCLCPP_INFO(
        get_logger(),
        "====================================================");

      RCLCPP_INFO(
        get_logger(),
        "LAYER 02-07.09 FAULT INJECTION + RECOVERY: PASS");

      RCLCPP_INFO(
        get_logger(),
        "%s",
        reason.c_str());

      RCLCPP_INFO(
        get_logger(),
        "====================================================");
    }
    else
    {
      phase_ =
        Phase::FAILED;

      RCLCPP_ERROR(
        get_logger(),
        "====================================================");

      RCLCPP_ERROR(
        get_logger(),
        "LAYER 02-07.09 FAULT INJECTION + RECOVERY: FAIL");

      RCLCPP_ERROR(
        get_logger(),
        "%s",
        reason.c_str());

      RCLCPP_ERROR(
        get_logger(),
        "====================================================");
    }

    rclcpp::shutdown();
  }

  rclcpp::Publisher<
    AudioFrame>::SharedPtr
    audio_pub_;

  rclcpp::Subscription<
    DiagnosticArray>::SharedPtr
    diagnostics_sub_;

  rclcpp::TimerBase::SharedPtr
    publish_timer_;

  rclcpp::TimerBase::SharedPtr
    timeout_timer_;

  std::string audio_topic_{
    "/speaker/audio/playback"};

  std::string diagnostics_topic_{
    "/diagnostics"};

  uint32_t sample_rate_{
    16000U};

  uint32_t samples_per_channel_{
    320U};

  double frequency_hz_{
    440.0};

  double normal_rate_hz_{
    50.0};

  double overload_rate_hz_{
    500.0};

  int64_t stale_age_ms_{
    1000};

  uint32_t required_recovery_cycles_{
    3U};

  double timeout_sec_{
    45.0};

  Phase phase_{
    Phase::WAIT_HEALTHY};

  uint32_t healthy_cycles_{
    0U};

  double phase_oscillator_{
    0.0};

  bool done_{
    false};

  bool success_{
    false};

  std::chrono::steady_clock::time_point
    start_time_;

  std::chrono::steady_clock::time_point
    phase_start_time_;

  std::chrono::steady_clock::time_point
    last_publish_time_;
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
    humanoid_speaker::SpeakerFaultInjectionTest>();

  rclcpp::spin(
    node);

  const bool success =
    node->success();

  if (
    rclcpp::ok())
  {
    rclcpp::shutdown();
  }

  return success ?
    0 :
    2;
}
