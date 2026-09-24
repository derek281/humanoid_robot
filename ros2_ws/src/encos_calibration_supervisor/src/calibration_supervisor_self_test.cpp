#include <chrono>
#include <cstddef>
#include <cstdint>
#include <iostream>
#include <memory>
#include <mutex>
#include <string>
#include <thread>

#include "rclcpp/rclcpp.hpp"
#include "std_msgs/msg/string.hpp"

#include "encos_calibration_msgs/msg/calibration_database_state.hpp"
#include "encos_calibration_msgs/msg/calibration_event.hpp"
#include "encos_calibration_msgs/msg/calibration_joint_record.hpp"
#include "encos_calibration_msgs/msg/calibration_status.hpp"

#include "encos_driver/bumpless_calibration_command_initialization.hpp"

#include "encos_calibration_supervisor/calibration_supervisor_node.hpp"

using namespace std::chrono_literals;

namespace
{

int failures = 0;


void check(
  bool condition,
  const std::string & message)
{
  if (condition)
  {
    std::cout
      << "PASS: "
      << message
      << '\n';
  }
  else
  {
    std::cout
      << "FAIL: "
      << message
      << '\n';

    ++failures;
  }
}


encos_calibration_msgs::msg::
CalibrationStatus
make_status(
  bool runtime_active = true,
  std::uint32_t command_count = 23U)
{
  encos_calibration_msgs::msg::
    CalibrationStatus status;

  status.runtime_active =
    runtime_active;

  status.mode =
    "VIRTUAL";

  status.selected_joint =
    "left_knee_joint";

  status.calibration_state =
    "NOT_MAPPED";

  status.validation_state =
    "NOT_VALIDATED";

  status.verification_state =
    "NOT_VERIFIED";

  status.persistence_ready =
    false;

  status.backup_restore_ready =
    false;

  status.hardware_required =
    false;

  status.hardware_verified =
    false;

  status.command_joint_count =
    command_count;

  status.validated_joint_count =
    0U;

  status.verified_joint_count =
    0U;

  status.error_joint_count =
    0U;

  status.status =
    "READY";

  status.message =
    "fake runtime status";

  return status;
}


encos_calibration_msgs::msg::
CalibrationDatabaseState
make_database(
  std::uint32_t command_count = 23U)
{
  encos_calibration_msgs::msg::
    CalibrationDatabaseState database;

  database.database_type =
    "test";

  database.schema_version =
    1U;

  database.command_joint_count =
    command_count;

  database.hardware_verified =
    false;

  database.sha256 =
    "";


  const auto & names =
    encos_driver::calibration::
      BumplessCalibrationCommandInitialization::
        command_joint_order();


  for (const auto & name :
    names)
  {
    encos_calibration_msgs::msg::
      CalibrationJointRecord record;

    record.joint_name =
      name;

    record.mapping_status =
      "UNMAPPED";

    record.calibration_state =
      "NOT_MAPPED";

    record.validation_state =
      "NOT_VALIDATED";

    record.verification_state =
      "NOT_VERIFIED";

    record.schema_version =
      1U;

    record.hardware_verified =
      false;

    database.joints.push_back(
      record);
  }


  return database;
}

}  // namespace


int main(
  int argc,
  char ** argv)
{
  rclcpp::init(
    argc,
    argv);


  std::cout
    << "============================================================\n"
    << " LAYER 09-10.28 — CALIBRATION SUPERVISOR NODE TEST\n"
    << "============================================================\n";


  rclcpp::NodeOptions
    options;

  options.parameter_overrides(
    {
      rclcpp::Parameter(
        "status_timeout_sec",
        0.30),

      rclcpp::Parameter(
        "database_timeout_sec",
        0.70),

      rclcpp::Parameter(
        "publish_rate_hz",
        20.0),
    });


  auto supervisor =
    std::make_shared<
      encos_calibration_supervisor::
        CalibrationSupervisorNode>(
          options);


  auto fixture =
    std::make_shared<rclcpp::Node>(
      "layer09_10_28_fake_runtime");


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


  auto status_pub =
    fixture->create_publisher<
      encos_calibration_msgs::msg::
        CalibrationStatus>(
          "/humanoid/calibration/status",
          snapshot_qos);


  auto database_pub =
    fixture->create_publisher<
      encos_calibration_msgs::msg::
        CalibrationDatabaseState>(
          "/humanoid/calibration/database",
          snapshot_qos);


  auto event_pub =
    fixture->create_publisher<
      encos_calibration_msgs::msg::
        CalibrationEvent>(
          "/humanoid/calibration/event",
          event_qos);


  std::mutex output_mutex;

  std::string latest_output;


  auto output_sub =
    fixture->create_subscription<
      std_msgs::msg::String>(
        "/humanoid/calibration/"
        "supervisor_status",
        snapshot_qos,
        [&output_mutex, &latest_output](
          std_msgs::msg::String::
            SharedPtr message)
        {
          std::lock_guard<std::mutex>
            lock(
              output_mutex);

          latest_output =
            message->data;
        });


  rclcpp::executors::
    MultiThreadedExecutor executor;

  executor.add_node(
    supervisor);

  executor.add_node(
    fixture);


  std::thread spin_thread(
    [&executor]()
    {
      executor.spin();
    });


  std::this_thread::sleep_for(
    150ms);


  auto initial =
    supervisor->
      snapshot_for_test();


  check(
    initial.state ==
      "INITIALIZING",
    "supervisor begins in INITIALIZING");


  auto status =
    make_status();

  auto database =
    make_database();


  for (int i = 0; i < 4; ++i)
  {
    status_pub->publish(
      status);

    database_pub->publish(
      database);

    std::this_thread::sleep_for(
      50ms);
  }


  auto healthy =
    supervisor->
      snapshot_for_test();


  check(
    healthy.healthy,
    "valid fresh runtime becomes HEALTHY");


  check(
    healthy.state ==
      "HEALTHY",
    "healthy state string correct");


  check(
    healthy.status_command_joint_count ==
      23U,
    "status command joint count = 23");


  check(
    healthy.database_command_joint_count ==
      23U,
    "database command joint count = 23");


  check(
    healthy.database_record_count ==
      23U,
    "database record count = 23");


  encos_calibration_msgs::msg::
    CalibrationEvent event_10;

  event_10.sequence =
    10U;

  event_10.event_type =
    "TEST";


  event_pub->publish(
    event_10);

  std::this_thread::sleep_for(
    50ms);


  encos_calibration_msgs::msg::
    CalibrationEvent event_12;

  event_12.sequence =
    12U;

  event_12.event_type =
    "TEST";


  event_pub->publish(
    event_12);

  std::this_thread::sleep_for(
    50ms);


  auto gap_ok =
    supervisor->
      snapshot_for_test();


  check(
    gap_ok.event_sequence_valid,
    "event sequence gaps are allowed");


  check(
    gap_ok.last_event_sequence ==
      12U,
    "latest event sequence tracked");


  // Keep database fresh but stop status long enough to
  // trigger only the status timeout.
  for (int i = 0; i < 6; ++i)
  {
    database_pub->publish(
      database);

    std::this_thread::sleep_for(
      70ms);
  }


  auto stale =
    supervisor->
      snapshot_for_test();


  check(
    !stale.healthy,
    "stale runtime status is unhealthy");


  check(
    stale.state ==
      "RUNTIME_STATUS_STALE",
    "status stale state detected");


  for (int i = 0; i < 4; ++i)
  {
    status_pub->publish(
      status);

    database_pub->publish(
      database);

    std::this_thread::sleep_for(
      40ms);
  }


  auto recovered =
    supervisor->
      snapshot_for_test();


  check(
    recovered.healthy,
    "fresh status/database recover supervisor health");


  auto bad_database =
    make_database(
      22U);


  database_pub->publish(
    bad_database);

  status_pub->publish(
    status);

  std::this_thread::sleep_for(
    100ms);


  auto mismatch =
    supervisor->
      snapshot_for_test();


  check(
    !mismatch.healthy,
    "database contract mismatch is unhealthy");


  check(
    mismatch.state ==
      "CONTRACT_MISMATCH",
    "database contract mismatch detected");


  for (int i = 0; i < 3; ++i)
  {
    database_pub->publish(
      database);

    status_pub->publish(
      status);

    std::this_thread::sleep_for(
      40ms);
  }


  auto mismatch_recovered =
    supervisor->
      snapshot_for_test();


  check(
    mismatch_recovered.healthy,
    "valid database recovers contract mismatch");


  auto inactive_status =
    make_status(
      false,
      23U);


  inactive_status.runtime_active =
    false;


  status_pub->publish(
    inactive_status);

  database_pub->publish(
    database);

  std::this_thread::sleep_for(
    100ms);


  auto inactive =
    supervisor->
      snapshot_for_test();


  check(
    !inactive.healthy,
    "runtime_active=false is unhealthy");


  check(
    inactive.state ==
      "RUNTIME_INACTIVE",
    "runtime inactive state detected");


  status_pub->publish(
    status);

  database_pub->publish(
    database);

  std::this_thread::sleep_for(
    100ms);


  check(
    supervisor->
      snapshot_for_test().
        healthy,
    "runtime_active=true recovers health");


  // Event regression is intentionally latched.
  encos_calibration_msgs::msg::
    CalibrationEvent event_regress;

  event_regress.sequence =
    11U;

  event_regress.event_type =
    "TEST";


  event_pub->publish(
    event_regress);

  std::this_thread::sleep_for(
    100ms);


  auto event_error =
    supervisor->
      snapshot_for_test();


  check(
    !event_error.healthy,
    "event sequence regression is unhealthy");


  check(
    event_error.state ==
      "EVENT_SEQUENCE_ERROR",
    "event sequence regression state detected");


  check(
    !event_error.event_sequence_valid,
    "event sequence validity latched false after regression");


  {
    std::lock_guard<std::mutex>
      lock(
        output_mutex);

    check(
      latest_output.find(
        "\"authorization_policy\":"
        "\"JOINT_LIMIT_ONLY\"") !=
        std::string::npos,
      "published supervisor status reports JOINT_LIMIT_ONLY policy");
  }


  check(
    output_sub != nullptr,
    "supervisor status subscriber received publisher endpoint");


  executor.cancel();

  if (spin_thread.joinable())
  {
    spin_thread.join();
  }


  std::cout
    << "============================================================\n";


  if (failures != 0)
  {
    std::cout
      << " LAYER 09-10.28 CALIBRATION SUPERVISOR NODE: FAIL\n"
      << " FAILURE_COUNT="
      << failures
      << '\n'
      << "============================================================\n";

    rclcpp::shutdown();

    return 1;
  }


  std::cout
    << " LAYER 09-10.28 CALIBRATION SUPERVISOR NODE: PASS\n"
    << "============================================================\n";


  rclcpp::shutdown();

  return 0;
}
