#pragma once

#include <chrono>
#include <cstdint>
#include <memory>
#include <mutex>
#include <string>

#include "diagnostic_msgs/msg/diagnostic_array.hpp"
#include "diagnostic_msgs/msg/diagnostic_status.hpp"
#include "diagnostic_msgs/msg/key_value.hpp"
#include "rclcpp/rclcpp.hpp"
#include "std_msgs/msg/string.hpp"

#include "encos_calibration_msgs/msg/calibration_database_state.hpp"
#include "encos_calibration_msgs/msg/calibration_status.hpp"

namespace encos_calibration_diagnostics
{

class CalibrationDiagnosticsNode
: public rclcpp::Node
{
public:
  explicit CalibrationDiagnosticsNode(
    const rclcpp::NodeOptions & options =
      rclcpp::NodeOptions());


  [[nodiscard]]
  diagnostic_msgs::msg::DiagnosticArray
  snapshot_for_test() const;


private:
  using SteadyClock =
    std::chrono::steady_clock;


  void on_supervisor_status(
    const std_msgs::msg::String::
      SharedPtr message);


  void on_runtime_status(
    const encos_calibration_msgs::msg::
      CalibrationStatus::SharedPtr message);


  void on_database(
    const encos_calibration_msgs::msg::
      CalibrationDatabaseState::SharedPtr message);


  void publish_diagnostics();


  [[nodiscard]]
  diagnostic_msgs::msg::DiagnosticArray
  build_diagnostics_locked(
    SteadyClock::time_point now) const;


  [[nodiscard]]
  diagnostic_msgs::msg::DiagnosticStatus
  build_supervisor_diagnostic(
    SteadyClock::time_point now) const;


  [[nodiscard]]
  diagnostic_msgs::msg::DiagnosticStatus
  build_runtime_diagnostic(
    SteadyClock::time_point now) const;


  [[nodiscard]]
  diagnostic_msgs::msg::DiagnosticStatus
  build_database_diagnostic(
    SteadyClock::time_point now) const;


  [[nodiscard]]
  diagnostic_msgs::msg::DiagnosticStatus
  build_authorization_diagnostic() const;


  [[nodiscard]]
  static diagnostic_msgs::msg::DiagnosticStatus
  build_summary(
    const diagnostic_msgs::msg::DiagnosticStatus &
      supervisor,
    const diagnostic_msgs::msg::DiagnosticStatus &
      runtime,
    const diagnostic_msgs::msg::DiagnosticStatus &
      database,
    const diagnostic_msgs::msg::DiagnosticStatus &
      authorization);


  [[nodiscard]]
  bool validate_database_contract(
    const encos_calibration_msgs::msg::
      CalibrationDatabaseState & message) const;


  [[nodiscard]]
  static std::uint8_t
  level_for_supervisor_state(
    const std::string & state);


  [[nodiscard]]
  static std::string
  level_text(
    std::uint8_t level);


  [[nodiscard]]
  static diagnostic_msgs::msg::KeyValue
  kv(
    const std::string & key,
    const std::string & value);


  [[nodiscard]]
  static bool
  parse_json_bool(
    const std::string & text,
    const std::string & field,
    bool & value);


  [[nodiscard]]
  static bool
  parse_json_string(
    const std::string & text,
    const std::string & field,
    std::string & value);


  [[nodiscard]]
  static bool
  parse_json_uint64(
    const std::string & text,
    const std::string & field,
    std::uint64_t & value);


  double supervisor_timeout_sec_{1.0};

  double runtime_status_timeout_sec_{1.0};

  double database_timeout_sec_{2.0};

  double publish_rate_hz_{2.0};


  mutable std::mutex mutex_;


  bool supervisor_received_{false};

  bool runtime_status_received_{false};

  bool database_received_{false};


  std::string supervisor_state_{
    "INITIALIZING"};

  bool supervisor_healthy_{false};

  bool supervisor_event_sequence_valid_{true};

  std::uint64_t supervisor_last_event_sequence_{0U};


  bool runtime_active_{false};

  bool runtime_hardware_verified_{false};

  std::uint32_t runtime_command_joint_count_{0U};

  std::string runtime_status_text_;

  std::string runtime_message_;


  bool database_contract_valid_{false};

  bool database_hardware_verified_{false};

  std::uint32_t database_command_joint_count_{0U};

  std::size_t database_record_count_{0U};

  std::string database_type_;


  SteadyClock::time_point
    last_supervisor_receive_time_{};

  SteadyClock::time_point
    last_runtime_status_receive_time_{};

  SteadyClock::time_point
    last_database_receive_time_{};


  rclcpp::Subscription<
    std_msgs::msg::String>::SharedPtr
      supervisor_subscription_;

  rclcpp::Subscription<
    encos_calibration_msgs::msg::
      CalibrationStatus>::SharedPtr
        runtime_status_subscription_;

  rclcpp::Subscription<
    encos_calibration_msgs::msg::
      CalibrationDatabaseState>::SharedPtr
        database_subscription_;


  rclcpp::Publisher<
    diagnostic_msgs::msg::
      DiagnosticArray>::SharedPtr
        diagnostics_publisher_;


  rclcpp::TimerBase::SharedPtr
    publish_timer_;
};

}  // namespace encos_calibration_diagnostics
