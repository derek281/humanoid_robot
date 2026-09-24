#include "encos_calibration_supervisor/calibration_supervisor_node.hpp"

#include <algorithm>
#include <array>
#include <cmath>
#include <cstddef>
#include <iomanip>
#include <sstream>
#include <string>

#include "encos_driver/bumpless_calibration_command_initialization.hpp"

namespace encos_calibration_supervisor
{

CalibrationSupervisorNode::
CalibrationSupervisorNode(
  const rclcpp::NodeOptions & options)
: rclcpp::Node(
    "encos_calibration_supervisor",
    options)
{
  status_timeout_sec_ =
    declare_parameter<double>(
      "status_timeout_sec",
      1.0);

  database_timeout_sec_ =
    declare_parameter<double>(
      "database_timeout_sec",
      2.0);

  publish_rate_hz_ =
    declare_parameter<double>(
      "publish_rate_hz",
      5.0);


  if (
    !std::isfinite(
      status_timeout_sec_) ||
    status_timeout_sec_ <= 0.0)
  {
    status_timeout_sec_ =
      1.0;
  }


  if (
    !std::isfinite(
      database_timeout_sec_) ||
    database_timeout_sec_ <= 0.0)
  {
    database_timeout_sec_ =
      2.0;
  }


  if (
    !std::isfinite(
      publish_rate_hz_) ||
    publish_rate_hz_ <= 0.0)
  {
    publish_rate_hz_ =
      5.0;
  }


  auto snapshot_qos =
    rclcpp::QoS(
      rclcpp::KeepLast(1));

  snapshot_qos.reliable();

  snapshot_qos.transient_local();


  auto event_qos =
    rclcpp::QoS(
      rclcpp::KeepLast(100));

  event_qos.reliable();

  event_qos.durability_volatile();


  status_subscription_ =
    create_subscription<
      encos_calibration_msgs::msg::
        CalibrationStatus>(
          "/humanoid/calibration/status",
          snapshot_qos,
          [this](
            encos_calibration_msgs::msg::
              CalibrationStatus::SharedPtr
                message)
          {
            on_status(
              message);
          });


  database_subscription_ =
    create_subscription<
      encos_calibration_msgs::msg::
        CalibrationDatabaseState>(
          "/humanoid/calibration/database",
          snapshot_qos,
          [this](
            encos_calibration_msgs::msg::
              CalibrationDatabaseState::
                SharedPtr message)
          {
            on_database(
              message);
          });


  event_subscription_ =
    create_subscription<
      encos_calibration_msgs::msg::
        CalibrationEvent>(
          "/humanoid/calibration/event",
          event_qos,
          [this](
            encos_calibration_msgs::msg::
              CalibrationEvent::SharedPtr
                message)
          {
            on_event(
              message);
          });


  supervisor_status_publisher_ =
    create_publisher<
      std_msgs::msg::String>(
        "/humanoid/calibration/"
        "supervisor_status",
        snapshot_qos);


  const auto period =
    std::chrono::duration<double>(
      1.0 /
      publish_rate_hz_);


  publish_timer_ =
    create_wall_timer(
      std::chrono::duration_cast<
        std::chrono::milliseconds>(
          period),
      [this]()
      {
        evaluate_and_publish();
      });


  evaluate_and_publish();
}


void
CalibrationSupervisorNode::
on_status(
  const encos_calibration_msgs::msg::
    CalibrationStatus::SharedPtr message)
{
  const auto now =
    SteadyClock::now();

  std::lock_guard<std::mutex>
    lock(
      mutex_);


  status_received_ =
    true;

  last_status_receive_time_ =
    now;

  runtime_active_ =
    message->runtime_active;

  status_command_joint_count_ =
    message->command_joint_count;

  status_contract_valid_ =
    message->command_joint_count ==
      23U;
}


void
CalibrationSupervisorNode::
on_database(
  const encos_calibration_msgs::msg::
    CalibrationDatabaseState::SharedPtr
      message)
{
  const auto now =
    SteadyClock::now();

  const bool valid =
    validate_database_contract(
      *message);


  std::lock_guard<std::mutex>
    lock(
      mutex_);


  database_received_ =
    true;

  last_database_receive_time_ =
    now;

  database_command_joint_count_ =
    message->command_joint_count;

  database_record_count_ =
    message->joints.size();

  database_contract_valid_ =
    valid;
}


void
CalibrationSupervisorNode::
on_event(
  const encos_calibration_msgs::msg::
    CalibrationEvent::SharedPtr message)
{
  std::lock_guard<std::mutex>
    lock(
      mutex_);


  if (!event_seen_)
  {
    event_seen_ =
      true;

    last_event_sequence_ =
      message->sequence;

    return;
  }


  if (
    message->sequence <=
    last_event_sequence_)
  {
    event_sequence_valid_ =
      false;

    return;
  }


  last_event_sequence_ =
    message->sequence;
}


bool
CalibrationSupervisorNode::
validate_database_contract(
  const encos_calibration_msgs::msg::
    CalibrationDatabaseState &
      message) const
{
  if (
    message.command_joint_count !=
      23U ||
    message.joints.size() !=
      23U)
  {
    return false;
  }


  const auto & expected =
    encos_driver::calibration::
      BumplessCalibrationCommandInitialization::
        command_joint_order();


  for (
    std::size_t i = 0U;
    i < expected.size();
    ++i)
  {
    if (
      message.joints[i].joint_name !=
      expected[i])
    {
      return false;
    }


    if (
      message.joints[i].joint_name ==
        "left_wrist_yaw_joint" ||
      message.joints[i].joint_name ==
        "right_wrist_yaw_joint")
    {
      return false;
    }
  }


  return true;
}


CalibrationSupervisorSnapshot
CalibrationSupervisorNode::
evaluate_locked(
  SteadyClock::time_point now) const
{
  CalibrationSupervisorSnapshot
    snapshot;


  snapshot.status_received =
    status_received_;

  snapshot.database_received =
    database_received_;

  snapshot.runtime_active =
    runtime_active_;

  snapshot.status_contract_valid =
    status_contract_valid_;

  snapshot.database_contract_valid =
    database_contract_valid_;

  snapshot.event_sequence_valid =
    event_sequence_valid_;

  snapshot.last_event_sequence =
    last_event_sequence_;

  snapshot.status_command_joint_count =
    status_command_joint_count_;

  snapshot.database_command_joint_count =
    database_command_joint_count_;

  snapshot.database_record_count =
    database_record_count_;


  if (status_received_)
  {
    const auto age =
      std::chrono::duration<double>(
        now -
        last_status_receive_time_).
          count();

    snapshot.status_fresh =
      age <=
      status_timeout_sec_;
  }


  if (database_received_)
  {
    const auto age =
      std::chrono::duration<double>(
        now -
        last_database_receive_time_).
          count();

    snapshot.database_fresh =
      age <=
      database_timeout_sec_;
  }


  if (!event_sequence_valid_)
  {
    snapshot.state =
      "EVENT_SEQUENCE_ERROR";
  }
  else if (
    status_received_ &&
    !status_contract_valid_)
  {
    snapshot.state =
      "CONTRACT_MISMATCH";
  }
  else if (
    database_received_ &&
    !database_contract_valid_)
  {
    snapshot.state =
      "CONTRACT_MISMATCH";
  }
  else if (
    !status_received_ ||
    !database_received_)
  {
    snapshot.state =
      "INITIALIZING";
  }
  else if (!snapshot.status_fresh)
  {
    snapshot.state =
      "RUNTIME_STATUS_STALE";
  }
  else if (!snapshot.database_fresh)
  {
    snapshot.state =
      "DATABASE_STALE";
  }
  else if (!runtime_active_)
  {
    snapshot.state =
      "RUNTIME_INACTIVE";
  }
  else
  {
    snapshot.state =
      "HEALTHY";
  }


  snapshot.healthy =
    snapshot.state ==
    "HEALTHY";


  return snapshot;
}


CalibrationSupervisorSnapshot
CalibrationSupervisorNode::
snapshot_for_test() const
{
  const auto now =
    SteadyClock::now();

  std::lock_guard<std::mutex>
    lock(
      mutex_);

  return
    evaluate_locked(
      now);
}


std::string
CalibrationSupervisorNode::
to_json(
  const CalibrationSupervisorSnapshot &
    snapshot)
{
  std::ostringstream stream;

  stream
    << std::boolalpha
    << "{"
    << "\"schema\":1,"
    << "\"healthy\":"
    << snapshot.healthy
    << ",\"state\":\""
    << snapshot.state
    << "\""
    << ",\"status_received\":"
    << snapshot.status_received
    << ",\"database_received\":"
    << snapshot.database_received
    << ",\"status_fresh\":"
    << snapshot.status_fresh
    << ",\"database_fresh\":"
    << snapshot.database_fresh
    << ",\"runtime_active\":"
    << snapshot.runtime_active
    << ",\"status_contract_valid\":"
    << snapshot.status_contract_valid
    << ",\"database_contract_valid\":"
    << snapshot.database_contract_valid
    << ",\"event_sequence_valid\":"
    << snapshot.event_sequence_valid
    << ",\"last_event_sequence\":"
    << snapshot.last_event_sequence
    << ",\"status_command_joint_count\":"
    << snapshot.status_command_joint_count
    << ",\"database_command_joint_count\":"
    << snapshot.database_command_joint_count
    << ",\"database_record_count\":"
    << snapshot.database_record_count
    << ",\"authorization_policy\":"
    << "\"JOINT_LIMIT_ONLY\""
    << "}";

  return stream.str();
}


void
CalibrationSupervisorNode::
evaluate_and_publish()
{
  const auto snapshot =
    snapshot_for_test();


  std_msgs::msg::String
    message;

  message.data =
    to_json(
      snapshot);


  supervisor_status_publisher_->
    publish(
      message);
}

}  // namespace encos_calibration_supervisor
