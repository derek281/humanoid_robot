#pragma once

#include <chrono>
#include <cstdint>
#include <memory>
#include <mutex>
#include <string>

#include "rclcpp/rclcpp.hpp"
#include "std_msgs/msg/string.hpp"

#include "encos_calibration_msgs/msg/calibration_database_state.hpp"
#include "encos_calibration_msgs/msg/calibration_event.hpp"
#include "encos_calibration_msgs/msg/calibration_status.hpp"

namespace encos_calibration_supervisor
{

struct CalibrationSupervisorSnapshot
{
  bool healthy{false};

  std::string state{
    "INITIALIZING"};

  bool status_received{false};

  bool database_received{false};

  bool status_fresh{false};

  bool database_fresh{false};

  bool runtime_active{false};

  bool status_contract_valid{false};

  bool database_contract_valid{false};

  bool event_sequence_valid{true};

  std::uint64_t last_event_sequence{0U};

  std::uint32_t status_command_joint_count{0U};

  std::uint32_t database_command_joint_count{0U};

  std::size_t database_record_count{0U};
};


class CalibrationSupervisorNode
: public rclcpp::Node
{
public:
  explicit CalibrationSupervisorNode(
    const rclcpp::NodeOptions & options =
      rclcpp::NodeOptions());


  [[nodiscard]]
  CalibrationSupervisorSnapshot
  snapshot_for_test() const;


private:
  using SteadyClock =
    std::chrono::steady_clock;


  void on_status(
    const encos_calibration_msgs::msg::
      CalibrationStatus::SharedPtr message);


  void on_database(
    const encos_calibration_msgs::msg::
      CalibrationDatabaseState::SharedPtr message);


  void on_event(
    const encos_calibration_msgs::msg::
      CalibrationEvent::SharedPtr message);


  void evaluate_and_publish();


  [[nodiscard]]
  bool validate_database_contract(
    const encos_calibration_msgs::msg::
      CalibrationDatabaseState & message) const;


  [[nodiscard]]
  CalibrationSupervisorSnapshot
  evaluate_locked(
    SteadyClock::time_point now) const;


  [[nodiscard]]
  static std::string
  to_json(
    const CalibrationSupervisorSnapshot &
      snapshot);


  double status_timeout_sec_{1.0};

  double database_timeout_sec_{2.0};

  double publish_rate_hz_{5.0};


  mutable std::mutex mutex_;


  bool status_received_{false};

  bool database_received_{false};

  bool runtime_active_{false};

  bool status_contract_valid_{false};

  bool database_contract_valid_{false};

  bool event_sequence_valid_{true};

  bool event_seen_{false};


  std::uint64_t
    last_event_sequence_{0U};

  std::uint32_t
    status_command_joint_count_{0U};

  std::uint32_t
    database_command_joint_count_{0U};

  std::size_t
    database_record_count_{0U};


  SteadyClock::time_point
    last_status_receive_time_{};

  SteadyClock::time_point
    last_database_receive_time_{};


  rclcpp::Subscription<
    encos_calibration_msgs::msg::
      CalibrationStatus>::SharedPtr
        status_subscription_;

  rclcpp::Subscription<
    encos_calibration_msgs::msg::
      CalibrationDatabaseState>::SharedPtr
        database_subscription_;

  rclcpp::Subscription<
    encos_calibration_msgs::msg::
      CalibrationEvent>::SharedPtr
        event_subscription_;


  rclcpp::Publisher<
    std_msgs::msg::String>::SharedPtr
      supervisor_status_publisher_;


  rclcpp::TimerBase::SharedPtr
    publish_timer_;
};

}  // namespace encos_calibration_supervisor
