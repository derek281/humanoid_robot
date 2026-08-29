#include <chrono>
#include <cstdlib>
#include <memory>
#include <string>

#include "rclcpp/rclcpp.hpp"
#include "diagnostic_msgs/msg/diagnostic_array.hpp"
#include "diagnostic_msgs/msg/diagnostic_status.hpp"

using diagnostic_msgs::msg::DiagnosticArray;
using diagnostic_msgs::msg::DiagnosticStatus;


class MicrophoneArrayAcceptance : public rclcpp::Node
{
public:
  MicrophoneArrayAcceptance()
  : Node("microphone_array_acceptance"),
    start_time_(std::chrono::steady_clock::now())
  {
    summary_name_ =
      declare_parameter<std::string>(
        "summary_name",
        "layer02-06/microphone/summary");

    timeout_sec_ =
      declare_parameter<double>(
        "timeout_sec",
        30.0);

    required_consecutive_ok_ =
      declare_parameter<int>(
        "required_consecutive_ok",
        5);

    diagnostics_topic_ =
      declare_parameter<std::string>(
        "diagnostics_topic",
        "/diagnostics");

    diagnostic_sub_ =
      create_subscription<DiagnosticArray>(
        diagnostics_topic_,
        10,
        std::bind(
          &MicrophoneArrayAcceptance::diagnostic_callback,
          this,
          std::placeholders::_1));

    timeout_timer_ =
      create_wall_timer(
        std::chrono::milliseconds(100),
        std::bind(
          &MicrophoneArrayAcceptance::check_timeout,
          this));

    RCLCPP_INFO(
      get_logger(),
      "Microphone acceptance gate started");

    RCLCPP_INFO(
      get_logger(),
      "summary='%s', required_consecutive_ok=%d, timeout=%.1f sec",
      summary_name_.c_str(),
      required_consecutive_ok_,
      timeout_sec_);
  }


  int exit_code() const
  {
    return exit_code_;
  }


private:
  void diagnostic_callback(
    const DiagnosticArray::SharedPtr msg)
  {
    if (finished_) {
      return;
    }

    for (const auto & status : msg->status) {

      if (status.name != summary_name_) {
        continue;
      }

      summary_seen_ = true;

      if (status.level == DiagnosticStatus::OK) {

        ++consecutive_ok_;

        RCLCPP_INFO(
          get_logger(),
          "Acceptance sample OK: %d/%d",
          consecutive_ok_,
          required_consecutive_ok_);

        if (consecutive_ok_ >=
            required_consecutive_ok_)
        {
          pass();
        }

      } else {

        if (consecutive_ok_ > 0) {
          RCLCPP_WARN(
            get_logger(),
            "Acceptance OK sequence reset");
        }

        consecutive_ok_ = 0;

        RCLCPP_WARN(
          get_logger(),
          "Summary unhealthy: level=%u message='%s'",
          static_cast<unsigned int>(status.level),
          status.message.c_str());
      }

      return;
    }
  }


  void check_timeout()
  {
    if (finished_) {
      return;
    }

    const auto now =
      std::chrono::steady_clock::now();

    const double elapsed_sec =
      std::chrono::duration<double>(
        now - start_time_).count();

    if (elapsed_sec >= timeout_sec_) {
      fail_timeout();
    }
  }


  void pass()
  {
    if (finished_) {
      return;
    }

    finished_ = true;
    exit_code_ = 0;

    RCLCPP_INFO(
      get_logger(),
      "========================================");

    RCLCPP_INFO(
      get_logger(),
      "LAYER 02-06 MICROPHONE ACCEPTANCE: PASS");

    RCLCPP_INFO(
      get_logger(),
      "Received %d consecutive healthy samples",
      consecutive_ok_);

    RCLCPP_INFO(
      get_logger(),
      "========================================");

    rclcpp::shutdown();
  }


  void fail_timeout()
  {
    if (finished_) {
      return;
    }

    finished_ = true;
    exit_code_ = 2;

    RCLCPP_ERROR(
      get_logger(),
      "========================================");

    RCLCPP_ERROR(
      get_logger(),
      "LAYER 02-06 MICROPHONE ACCEPTANCE: FAIL");

    if (!summary_seen_) {
      RCLCPP_ERROR(
        get_logger(),
        "Reason: summary diagnostic was never received");
    } else {
      RCLCPP_ERROR(
        get_logger(),
        "Reason: did not receive %d consecutive OK samples",
        required_consecutive_ok_);
    }

    RCLCPP_ERROR(
      get_logger(),
      "========================================");

    rclcpp::shutdown();
  }


  std::string summary_name_;
  std::string diagnostics_topic_;

  double timeout_sec_;
  int required_consecutive_ok_;

  int consecutive_ok_{0};

  bool summary_seen_{false};
  bool finished_{false};

  int exit_code_{2};

  std::chrono::steady_clock::time_point
    start_time_;

  rclcpp::Subscription<
    DiagnosticArray>::SharedPtr
    diagnostic_sub_;

  rclcpp::TimerBase::SharedPtr
    timeout_timer_;
};


int main(int argc, char * argv[])
{
  rclcpp::init(argc, argv);

  auto node =
    std::make_shared<
      MicrophoneArrayAcceptance>();

  rclcpp::spin(node);

  return node->exit_code();
}
