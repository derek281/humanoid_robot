#include "diagnostic_msgs/msg/diagnostic_array.hpp"
#include "diagnostic_msgs/msg/diagnostic_status.hpp"

#include "rclcpp/rclcpp.hpp"

#include <chrono>
#include <cstddef>
#include <cstdint>
#include <functional>
#include <memory>
#include <stdexcept>
#include <string>
#include <unordered_map>
#include <vector>

namespace humanoid_speaker
{

class SpeakerAcceptance : public rclcpp::Node
{
public:
  using DiagnosticArray =
    diagnostic_msgs::msg::DiagnosticArray;

  using DiagnosticStatus =
    diagnostic_msgs::msg::DiagnosticStatus;

  SpeakerAcceptance()
  : Node("speaker_acceptance")
  {
    diagnostics_topic_ =
      declare_parameter<std::string>(
      "diagnostics_topic",
      "/diagnostics");

    timeout_sec_ =
      declare_parameter<double>(
      "timeout_sec",
      30.0);

    required_consecutive_ok_ =
      static_cast<uint32_t>(
      declare_parameter<int64_t>(
        "required_consecutive_ok",
        5));

    result_label_ =
      declare_parameter<std::string>(
      "result_label",
      "LAYER 02-07 VIRTUAL ACCEPTANCE");

    const std::vector<std::string>
    default_required_names =
    {
      "layer02-07/speaker/summary",
      "layer02-07/speaker/input",
      "layer02-07/speaker/device",
      "layer02-07/speaker/playback",
      "layer02-07/speaker/buffer"
    };

    required_status_names_ =
      declare_parameter<
      std::vector<std::string>>(
      "required_status_names",
      default_required_names);

    if (timeout_sec_ <= 0.0)
    {
      throw std::runtime_error(
              "timeout_sec must be greater than zero");
    }

    if (required_consecutive_ok_ == 0U)
    {
      throw std::runtime_error(
              "required_consecutive_ok must be greater than zero");
    }

    if (required_status_names_.empty())
    {
      throw std::runtime_error(
              "required_status_names must not be empty");
    }

    auto qos =
      rclcpp::QoS(
      rclcpp::KeepLast(10));

    qos.reliable();
    qos.durability_volatile();

    diagnostics_sub_ =
      create_subscription<DiagnosticArray>(
      diagnostics_topic_,
      qos,
      std::bind(
        &SpeakerAcceptance::diagnostics_callback,
        this,
        std::placeholders::_1));

    timeout_timer_ =
      create_wall_timer(
      std::chrono::milliseconds(100),
      std::bind(
        &SpeakerAcceptance::timeout_check,
        this));

    start_time_ =
      std::chrono::steady_clock::now();

    RCLCPP_INFO(
      get_logger(),
      "Layer 02-07 speaker acceptance started");

    RCLCPP_INFO(
      get_logger(),
      "Need %u consecutive healthy diagnostic cycles; "
      "timeout=%.1f sec",
      required_consecutive_ok_,
      timeout_sec_);
  }

  bool success() const noexcept
  {
    return success_;
  }

private:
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

    bool all_present =
      true;

    bool all_ok =
      true;

    std::string first_problem;

    for (
      const auto & required_name :
      required_status_names_)
    {
      const auto it =
        levels.find(
        required_name);

      if (it == levels.end())
      {
        all_present =
          false;

        all_ok =
          false;

        first_problem =
          "missing diagnostic: " +
          required_name;

        break;
      }

      if (
        it->second !=
        DiagnosticStatus::OK)
      {
        all_ok =
          false;

        first_problem =
          "diagnostic not OK: " +
          required_name;

        break;
      }
    }

    if (
      all_present &&
      all_ok)
    {
      ++consecutive_ok_;

      RCLCPP_INFO(
        get_logger(),
        "Healthy diagnostic cycle %u/%u",
        consecutive_ok_,
        required_consecutive_ok_);

      if (
        consecutive_ok_ >=
        required_consecutive_ok_)
      {
        finish(
          true,
          "required consecutive healthy "
          "diagnostic cycles reached");
      }

      return;
    }

    if (consecutive_ok_ > 0U)
    {
      RCLCPP_WARN(
        get_logger(),
        "Healthy sequence reset after %u cycle(s): %s",
        consecutive_ok_,
        first_problem.c_str());
    }

    consecutive_ok_ =
      0U;
  }

  void timeout_check()
  {
    if (done_)
    {
      return;
    }

    const auto elapsed =
      std::chrono::duration<double>(
      std::chrono::steady_clock::now() -
      start_time_).count();

    if (elapsed >= timeout_sec_)
    {
      finish(
        false,
        "acceptance timeout before reaching "
        "required consecutive healthy cycles");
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

    if (success_)
    {
      RCLCPP_INFO(
        get_logger(),
        "====================================================");

      RCLCPP_INFO(
        get_logger(),
        "%s: PASS",
        result_label_.c_str());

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
      RCLCPP_ERROR(
        get_logger(),
        "====================================================");

      RCLCPP_ERROR(
        get_logger(),
        "%s: FAIL",
        result_label_.c_str());

      RCLCPP_ERROR(
        get_logger(),
        "%s",
        reason.c_str());

      RCLCPP_ERROR(
        get_logger(),
        "====================================================");
    }

    //
    // This shuts down only the acceptance executable process.
    // Other launch processes continue running.
    //
    rclcpp::shutdown();
  }

  rclcpp::Subscription<
    DiagnosticArray>::SharedPtr
    diagnostics_sub_;

  rclcpp::TimerBase::SharedPtr
    timeout_timer_;

  std::string diagnostics_topic_{
    "/diagnostics"};

  std::string result_label_{
    "LAYER 02-07 VIRTUAL ACCEPTANCE"};

  double timeout_sec_{
    30.0};

  uint32_t required_consecutive_ok_{
    5U};

  std::vector<std::string>
    required_status_names_;

  uint32_t consecutive_ok_{
    0U};

  bool done_{
    false};

  bool success_{
    false};

  std::chrono::steady_clock::time_point
    start_time_;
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
    humanoid_speaker::SpeakerAcceptance>();

  rclcpp::spin(
    node);

  const bool success =
    node->success();

  if (rclcpp::ok())
  {
    rclcpp::shutdown();
  }

  return success ?
    0 :
    2;
}
