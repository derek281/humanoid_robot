#include <chrono>
#include <cstddef>
#include <cstdint>
#include <iostream>
#include <memory>
#include <mutex>
#include <string>
#include <thread>

#include "diagnostic_msgs/msg/diagnostic_array.hpp"
#include "diagnostic_msgs/msg/diagnostic_status.hpp"
#include "rclcpp/rclcpp.hpp"
#include "std_msgs/msg/string.hpp"

#include "encos_calibration_msgs/msg/calibration_database_state.hpp"
#include "encos_calibration_msgs/msg/calibration_joint_record.hpp"
#include "encos_calibration_msgs/msg/calibration_status.hpp"

#include "encos_driver/bumpless_calibration_command_initialization.hpp"

#include "encos_calibration_diagnostics/calibration_diagnostics_node.hpp"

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


const diagnostic_msgs::msg::
DiagnosticStatus *
find_status(
  const diagnostic_msgs::msg::
    DiagnosticArray & array,
  const std::string & name)
{
  for (const auto & item :
    array.status)
  {
    if (item.name == name)
    {
      return &item;
    }
  }

  return nullptr;
}


encos_calibration_msgs::msg::
CalibrationStatus
make_runtime_status(
  bool active = true,
  std::uint32_t command_count = 23U)
{
  encos_calibration_msgs::msg::
    CalibrationStatus status;

  status.runtime_active =
    active;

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
    "fake runtime healthy";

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


std_msgs::msg::String
make_supervisor(
  const std::string & state,
  bool healthy,
  bool sequence_valid = true,
  std::uint64_t sequence = 12U)
{
  std_msgs::msg::String message;

  message.data =
    std::string("{")
    + "\"schema\":1,"
    + "\"healthy\":"
    + (healthy ? "true" : "false")
    + ",\"state\":\""
    + state
    + "\",\"status_received\":true"
    + ",\"database_received\":true"
    + ",\"status_fresh\":true"
    + ",\"database_fresh\":true"
    + ",\"runtime_active\":true"
    + ",\"status_contract_valid\":true"
    + ",\"database_contract_valid\":true"
    + ",\"event_sequence_valid\":"
    + (sequence_valid ? "true" : "false")
    + ",\"last_event_sequence\":"
    + std::to_string(sequence)
    + ",\"authorization_policy\":"
      "\"JOINT_LIMIT_ONLY\""
    + "}";

  return message;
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
    << " LAYER 09-10.29 — CALIBRATION DIAGNOSTICS TEST\n"
    << "============================================================\n";


  rclcpp::NodeOptions
    options;

  options.parameter_overrides(
    {
      rclcpp::Parameter(
        "supervisor_timeout_sec",
        0.30),

      rclcpp::Parameter(
        "runtime_status_timeout_sec",
        0.30),

      rclcpp::Parameter(
        "database_timeout_sec",
        0.50),

      rclcpp::Parameter(
        "publish_rate_hz",
        20.0),
    });


  auto diagnostics =
    std::make_shared<
      encos_calibration_diagnostics::
        CalibrationDiagnosticsNode>(
          options);


  auto fixture =
    std::make_shared<rclcpp::Node>(
      "layer09_10_29_fake_calibration_sources");


  auto snapshot_qos =
    rclcpp::QoS(
      rclcpp::KeepLast(1));

  snapshot_qos.reliable();

  snapshot_qos.transient_local();


  auto supervisor_pub =
    fixture->create_publisher<
      std_msgs::msg::String>(
        "/humanoid/calibration/"
        "supervisor_status",
        snapshot_qos);


  auto runtime_pub =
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


  std::mutex received_mutex;

  diagnostic_msgs::msg::
    DiagnosticArray latest_received;


  auto diagnostics_sub =
    fixture->create_subscription<
      diagnostic_msgs::msg::
        DiagnosticArray>(
          "/diagnostics",
          10,
          [&received_mutex, &latest_received](
            diagnostic_msgs::msg::
              DiagnosticArray::SharedPtr
                message)
          {
            std::lock_guard<std::mutex>
              lock(
                received_mutex);

            latest_received =
              *message;
          });


  rclcpp::executors::
    MultiThreadedExecutor executor;

  executor.add_node(
    diagnostics);

  executor.add_node(
    fixture);


  std::thread spin_thread(
    [&executor]()
    {
      executor.spin();
    });


  std::this_thread::sleep_for(
    120ms);


  auto initial =
    diagnostics->
      snapshot_for_test();


  const auto initial_summary =
    find_status(
      initial,
      "Layer 09-10 / Calibration / Summary");


  check(
    initial.status.size() == 5U,
    "exactly five diagnostic entries emitted");


  check(
    initial_summary != nullptr,
    "summary diagnostic exists");


  check(
    initial_summary != nullptr &&
    initial_summary->level ==
      diagnostic_msgs::msg::
        DiagnosticStatus::STALE,
    "missing inputs initially produce STALE summary");


  auto supervisor =
    make_supervisor(
      "HEALTHY",
      true);

  auto runtime =
    make_runtime_status();

  auto database =
    make_database();


  for (int i = 0; i < 4; ++i)
  {
    supervisor_pub->publish(
      supervisor);

    runtime_pub->publish(
      runtime);

    database_pub->publish(
      database);

    std::this_thread::sleep_for(
      50ms);
  }


  auto healthy =
    diagnostics->
      snapshot_for_test();


  const auto healthy_summary =
    find_status(
      healthy,
      "Layer 09-10 / Calibration / Summary");


  const auto healthy_supervisor =
    find_status(
      healthy,
      "Layer 09-10 / Calibration / Supervisor");


  const auto healthy_runtime =
    find_status(
      healthy,
      "Layer 09-10 / Calibration / Runtime");


  const auto healthy_database =
    find_status(
      healthy,
      "Layer 09-10 / Calibration / Database");


  const auto healthy_auth =
    find_status(
      healthy,
      "Layer 09-10 / Calibration / Authorization Policy");


  check(
    healthy_summary != nullptr &&
    healthy_summary->level ==
      diagnostic_msgs::msg::
        DiagnosticStatus::OK,
    "healthy inputs produce summary OK");


  check(
    healthy_supervisor != nullptr &&
    healthy_supervisor->level ==
      diagnostic_msgs::msg::
        DiagnosticStatus::OK,
    "supervisor diagnostic OK");


  check(
    healthy_runtime != nullptr &&
    healthy_runtime->level ==
      diagnostic_msgs::msg::
        DiagnosticStatus::OK,
    "runtime diagnostic OK");


  check(
    healthy_database != nullptr &&
    healthy_database->level ==
      diagnostic_msgs::msg::
        DiagnosticStatus::OK,
    "database diagnostic OK");


  check(
    healthy_auth != nullptr &&
    healthy_auth->level ==
      diagnostic_msgs::msg::
        DiagnosticStatus::OK,
    "authorization-policy diagnostic OK");


  bool auth_policy_value_found =
    false;


  if (healthy_auth != nullptr)
  {
    for (const auto & kv :
      healthy_auth->values)
    {
      if (
        kv.key ==
          "authorization_policy" &&
        kv.value ==
          "JOINT_LIMIT_ONLY")
      {
        auth_policy_value_found =
          true;
      }
    }
  }


  check(
    auth_policy_value_found,
    "authorization diagnostic reports JOINT_LIMIT_ONLY");


  auto initializing =
    make_supervisor(
      "INITIALIZING",
      false);


  supervisor_pub->publish(
    initializing);

  runtime_pub->publish(
    runtime);

  database_pub->publish(
    database);

  std::this_thread::sleep_for(
    100ms);


  auto initializing_array =
    diagnostics->
      snapshot_for_test();


  const auto initializing_diag =
    find_status(
      initializing_array,
      "Layer 09-10 / Calibration / Supervisor");


  check(
    initializing_diag != nullptr &&
    initializing_diag->level ==
      diagnostic_msgs::msg::
        DiagnosticStatus::WARN,
    "INITIALIZING maps to WARN");


  auto mismatch =
    make_supervisor(
      "CONTRACT_MISMATCH",
      false);


  supervisor_pub->publish(
    mismatch);

  runtime_pub->publish(
    runtime);

  database_pub->publish(
    database);

  std::this_thread::sleep_for(
    100ms);


  auto mismatch_array =
    diagnostics->
      snapshot_for_test();


  const auto mismatch_diag =
    find_status(
      mismatch_array,
      "Layer 09-10 / Calibration / Supervisor");


  check(
    mismatch_diag != nullptr &&
    mismatch_diag->level ==
      diagnostic_msgs::msg::
        DiagnosticStatus::ERROR,
    "CONTRACT_MISMATCH maps to ERROR");


  auto event_error =
    make_supervisor(
      "EVENT_SEQUENCE_ERROR",
      false,
      false,
      12U);


  supervisor_pub->publish(
    event_error);

  runtime_pub->publish(
    runtime);

  database_pub->publish(
    database);

  std::this_thread::sleep_for(
    100ms);


  auto event_array =
    diagnostics->
      snapshot_for_test();


  const auto event_diag =
    find_status(
      event_array,
      "Layer 09-10 / Calibration / Supervisor");


  check(
    event_diag != nullptr &&
    event_diag->level ==
      diagnostic_msgs::msg::
        DiagnosticStatus::ERROR,
    "EVENT_SEQUENCE_ERROR maps to ERROR");


  // Recover source state before testing database fault.
  supervisor_pub->publish(
    supervisor);

  runtime_pub->publish(
    runtime);


  auto bad_database =
    make_database(
      22U);


  database_pub->publish(
    bad_database);

  std::this_thread::sleep_for(
    100ms);


  auto bad_db_array =
    diagnostics->
      snapshot_for_test();


  const auto bad_db_diag =
    find_status(
      bad_db_array,
      "Layer 09-10 / Calibration / Database");


  check(
    bad_db_diag != nullptr &&
    bad_db_diag->level ==
      diagnostic_msgs::msg::
        DiagnosticStatus::ERROR,
    "database command-joint mismatch maps to ERROR");


  database_pub->publish(
    database);


  auto inactive_runtime =
    make_runtime_status(
      false,
      23U);


  runtime_pub->publish(
    inactive_runtime);

  supervisor_pub->publish(
    supervisor);

  std::this_thread::sleep_for(
    100ms);


  auto inactive_array =
    diagnostics->
      snapshot_for_test();


  const auto inactive_diag =
    find_status(
      inactive_array,
      "Layer 09-10 / Calibration / Runtime");


  check(
    inactive_diag != nullptr &&
    inactive_diag->level ==
      diagnostic_msgs::msg::
        DiagnosticStatus::ERROR,
    "runtime_active=false maps to ERROR");


  // Fresh healthy inputs, then allow supervisor and runtime
  // to become stale while refreshing only database.
  runtime_pub->publish(
    runtime);

  supervisor_pub->publish(
    supervisor);

  database_pub->publish(
    database);

  std::this_thread::sleep_for(
    80ms);


  for (int i = 0; i < 5; ++i)
  {
    database_pub->publish(
      database);

    std::this_thread::sleep_for(
      70ms);
  }


  auto stale_array =
    diagnostics->
      snapshot_for_test();


  const auto stale_supervisor =
    find_status(
      stale_array,
      "Layer 09-10 / Calibration / Supervisor");


  const auto stale_runtime =
    find_status(
      stale_array,
      "Layer 09-10 / Calibration / Runtime");


  check(
    stale_supervisor != nullptr &&
    stale_supervisor->level ==
      diagnostic_msgs::msg::
        DiagnosticStatus::STALE,
    "stale supervisor input maps to STALE");


  check(
    stale_runtime != nullptr &&
    stale_runtime->level ==
      diagnostic_msgs::msg::
        DiagnosticStatus::STALE,
    "stale runtime input maps to STALE");


  {
    std::lock_guard<std::mutex>
      lock(
        received_mutex);

    check(
      !latest_received.status.empty(),
      "/diagnostics publisher is active");
  }


  check(
    diagnostics_sub != nullptr,
    "diagnostics subscriber endpoint created");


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
      << " LAYER 09-10.29 CALIBRATION DIAGNOSTICS: FAIL\n"
      << " FAILURE_COUNT="
      << failures
      << '\n'
      << "============================================================\n";

    rclcpp::shutdown();

    return 1;
  }


  std::cout
    << " LAYER 09-10.29 CALIBRATION DIAGNOSTICS: PASS\n"
    << "============================================================\n";


  rclcpp::shutdown();

  return 0;
}
