#include "encos_calibration_diagnostics/calibration_diagnostics_node.hpp"

#include <algorithm>
#include <array>
#include <cctype>
#include <cmath>
#include <cstddef>
#include <sstream>
#include <string>

#include "encos_driver/bumpless_calibration_command_initialization.hpp"

namespace encos_calibration_diagnostics
{

namespace
{

constexpr const char *
kHardwareId =
  "encos_calibration";


constexpr const char *
kSummaryName =
  "Layer 09-10 / Calibration / Summary";


constexpr const char *
kSupervisorName =
  "Layer 09-10 / Calibration / Supervisor";


constexpr const char *
kRuntimeName =
  "Layer 09-10 / Calibration / Runtime";


constexpr const char *
kDatabaseName =
  "Layer 09-10 / Calibration / Database";


constexpr const char *
kAuthorizationName =
  "Layer 09-10 / Calibration / Authorization Policy";

}  // namespace


CalibrationDiagnosticsNode::
CalibrationDiagnosticsNode(
  const rclcpp::NodeOptions & options)
: rclcpp::Node(
    "encos_calibration_diagnostics",
    options)
{
  supervisor_timeout_sec_ =
    declare_parameter<double>(
      "supervisor_timeout_sec",
      1.0);

  runtime_status_timeout_sec_ =
    declare_parameter<double>(
      "runtime_status_timeout_sec",
      1.0);

  database_timeout_sec_ =
    declare_parameter<double>(
      "database_timeout_sec",
      2.0);

  publish_rate_hz_ =
    declare_parameter<double>(
      "publish_rate_hz",
      2.0);


  if (
    !std::isfinite(
      supervisor_timeout_sec_) ||
    supervisor_timeout_sec_ <= 0.0)
  {
    supervisor_timeout_sec_ =
      1.0;
  }


  if (
    !std::isfinite(
      runtime_status_timeout_sec_) ||
    runtime_status_timeout_sec_ <= 0.0)
  {
    runtime_status_timeout_sec_ =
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
      2.0;
  }


  auto snapshot_qos =
    rclcpp::QoS(
      rclcpp::KeepLast(1));

  snapshot_qos.reliable();

  snapshot_qos.transient_local();


  supervisor_subscription_ =
    create_subscription<
      std_msgs::msg::String>(
        "/humanoid/calibration/"
        "supervisor_status",
        snapshot_qos,
        [this](
          std_msgs::msg::String::
            SharedPtr message)
        {
          on_supervisor_status(
            message);
        });


  runtime_status_subscription_ =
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
            on_runtime_status(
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


  auto diagnostics_qos =
    rclcpp::QoS(
      rclcpp::KeepLast(10));

  diagnostics_qos.reliable();

  diagnostics_qos.durability_volatile();


  diagnostics_publisher_ =
    create_publisher<
      diagnostic_msgs::msg::
        DiagnosticArray>(
          "/diagnostics",
          diagnostics_qos);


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
        publish_diagnostics();
      });


  publish_diagnostics();
}


void
CalibrationDiagnosticsNode::
on_supervisor_status(
  const std_msgs::msg::String::
    SharedPtr message)
{
  std::string state =
    "UNKNOWN";

  bool healthy =
    false;

  bool sequence_valid =
    true;

  std::uint64_t last_sequence =
    0U;


  const bool state_ok =
    parse_json_string(
      message->data,
      "state",
      state);


  const bool healthy_ok =
    parse_json_bool(
      message->data,
      "healthy",
      healthy);


  const bool sequence_ok =
    parse_json_bool(
      message->data,
      "event_sequence_valid",
      sequence_valid);


  const bool last_sequence_ok =
    parse_json_uint64(
      message->data,
      "last_event_sequence",
      last_sequence);


  std::lock_guard<std::mutex>
    lock(
      mutex_);


  supervisor_received_ =
    true;

  last_supervisor_receive_time_ =
    SteadyClock::now();

  supervisor_state_ =
    state_ok ?
      state :
      "UNKNOWN";

  supervisor_healthy_ =
    healthy_ok ?
      healthy :
      false;

  supervisor_event_sequence_valid_ =
    sequence_ok ?
      sequence_valid :
      false;

  supervisor_last_event_sequence_ =
    last_sequence_ok ?
      last_sequence :
      0U;
}


void
CalibrationDiagnosticsNode::
on_runtime_status(
  const encos_calibration_msgs::msg::
    CalibrationStatus::SharedPtr message)
{
  std::lock_guard<std::mutex>
    lock(
      mutex_);


  runtime_status_received_ =
    true;

  last_runtime_status_receive_time_ =
    SteadyClock::now();

  runtime_active_ =
    message->runtime_active;

  runtime_hardware_verified_ =
    message->hardware_verified;

  runtime_command_joint_count_ =
    message->command_joint_count;

  runtime_status_text_ =
    message->status;

  runtime_message_ =
    message->message;
}


void
CalibrationDiagnosticsNode::
on_database(
  const encos_calibration_msgs::msg::
    CalibrationDatabaseState::SharedPtr
      message)
{
  const bool contract_valid =
    validate_database_contract(
      *message);


  std::lock_guard<std::mutex>
    lock(
      mutex_);


  database_received_ =
    true;

  last_database_receive_time_ =
    SteadyClock::now();

  database_contract_valid_ =
    contract_valid;

  database_hardware_verified_ =
    message->hardware_verified;

  database_command_joint_count_ =
    message->command_joint_count;

  database_record_count_ =
    message->joints.size();

  database_type_ =
    message->database_type;
}


bool
CalibrationDiagnosticsNode::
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


std::uint8_t
CalibrationDiagnosticsNode::
level_for_supervisor_state(
  const std::string & state)
{
  using Status =
    diagnostic_msgs::msg::
      DiagnosticStatus;


  if (state == "HEALTHY")
  {
    return Status::OK;
  }


  if (state == "INITIALIZING")
  {
    return Status::WARN;
  }


  if (
    state ==
      "RUNTIME_STATUS_STALE" ||
    state ==
      "DATABASE_STALE")
  {
    return Status::STALE;
  }


  return Status::ERROR;
}


std::string
CalibrationDiagnosticsNode::
level_text(
  std::uint8_t level)
{
  using Status =
    diagnostic_msgs::msg::
      DiagnosticStatus;


  if (level == Status::OK)
  {
    return "OK";
  }


  if (level == Status::WARN)
  {
    return "WARN";
  }


  if (level == Status::ERROR)
  {
    return "ERROR";
  }


  if (level == Status::STALE)
  {
    return "STALE";
  }


  return "UNKNOWN";
}


diagnostic_msgs::msg::KeyValue
CalibrationDiagnosticsNode::
kv(
  const std::string & key,
  const std::string & value)
{
  diagnostic_msgs::msg::
    KeyValue item;

  item.key =
    key;

  item.value =
    value;

  return item;
}


diagnostic_msgs::msg::DiagnosticStatus
CalibrationDiagnosticsNode::
build_supervisor_diagnostic(
  SteadyClock::time_point now) const
{
  using Status =
    diagnostic_msgs::msg::
      DiagnosticStatus;


  Status result;

  result.name =
    kSupervisorName;

  result.hardware_id =
    kHardwareId;


  if (!supervisor_received_)
  {
    result.level =
      Status::STALE;

    result.message =
      "Calibration supervisor status not received";

    result.values.push_back(
      kv(
        "received",
        "false"));

    return result;
  }


  const auto age_sec =
    std::chrono::duration<double>(
      now -
      last_supervisor_receive_time_).
        count();


  if (
    age_sec >
    supervisor_timeout_sec_)
  {
    result.level =
      Status::STALE;

    result.message =
      "Calibration supervisor status stale";
  }
  else
  {
    result.level =
      level_for_supervisor_state(
        supervisor_state_);

    result.message =
      "Supervisor state: " +
      supervisor_state_;
  }


  result.values.push_back(
    kv(
      "received",
      "true"));


  result.values.push_back(
    kv(
      "age_sec",
      std::to_string(
        age_sec)));


  result.values.push_back(
    kv(
      "state",
      supervisor_state_));


  result.values.push_back(
    kv(
      "healthy",
      supervisor_healthy_ ?
        "true" :
        "false"));


  result.values.push_back(
    kv(
      "event_sequence_valid",
      supervisor_event_sequence_valid_ ?
        "true" :
        "false"));


  result.values.push_back(
    kv(
      "last_event_sequence",
      std::to_string(
        supervisor_last_event_sequence_)));


  return result;
}


diagnostic_msgs::msg::DiagnosticStatus
CalibrationDiagnosticsNode::
build_runtime_diagnostic(
  SteadyClock::time_point now) const
{
  using Status =
    diagnostic_msgs::msg::
      DiagnosticStatus;


  Status result;

  result.name =
    kRuntimeName;

  result.hardware_id =
    kHardwareId;


  if (!runtime_status_received_)
  {
    result.level =
      Status::STALE;

    result.message =
      "Calibration runtime status not received";

    result.values.push_back(
      kv(
        "received",
        "false"));

    return result;
  }


  const auto age_sec =
    std::chrono::duration<double>(
      now -
      last_runtime_status_receive_time_).
        count();


  if (
    age_sec >
    runtime_status_timeout_sec_)
  {
    result.level =
      Status::STALE;

    result.message =
      "Calibration runtime status stale";
  }
  else if (
    runtime_command_joint_count_ !=
      23U)
  {
    result.level =
      Status::ERROR;

    result.message =
      "Calibration runtime command-joint contract mismatch";
  }
  else if (!runtime_active_)
  {
    result.level =
      Status::ERROR;

    result.message =
      "Calibration runtime inactive";
  }
  else
  {
    result.level =
      Status::OK;

    result.message =
      "Calibration runtime healthy";
  }


  result.values.push_back(
    kv(
      "received",
      "true"));


  result.values.push_back(
    kv(
      "age_sec",
      std::to_string(
        age_sec)));


  result.values.push_back(
    kv(
      "runtime_active",
      runtime_active_ ?
        "true" :
        "false"));


  result.values.push_back(
    kv(
      "command_joint_count",
      std::to_string(
        runtime_command_joint_count_)));


  result.values.push_back(
    kv(
      "hardware_verified",
      runtime_hardware_verified_ ?
        "true" :
        "false"));


  result.values.push_back(
    kv(
      "runtime_status",
      runtime_status_text_));


  result.values.push_back(
    kv(
      "runtime_message",
      runtime_message_));


  return result;
}


diagnostic_msgs::msg::DiagnosticStatus
CalibrationDiagnosticsNode::
build_database_diagnostic(
  SteadyClock::time_point now) const
{
  using Status =
    diagnostic_msgs::msg::
      DiagnosticStatus;


  Status result;

  result.name =
    kDatabaseName;

  result.hardware_id =
    kHardwareId;


  if (!database_received_)
  {
    result.level =
      Status::STALE;

    result.message =
      "Calibration database snapshot not received";

    result.values.push_back(
      kv(
        "received",
        "false"));

    return result;
  }


  const auto age_sec =
    std::chrono::duration<double>(
      now -
      last_database_receive_time_).
        count();


  if (
    age_sec >
    database_timeout_sec_)
  {
    result.level =
      Status::STALE;

    result.message =
      "Calibration database snapshot stale";
  }
  else if (!database_contract_valid_)
  {
    result.level =
      Status::ERROR;

    result.message =
      "Calibration database contract mismatch";
  }
  else
  {
    result.level =
      Status::OK;

    result.message =
      "Calibration database contract healthy";
  }


  result.values.push_back(
    kv(
      "received",
      "true"));


  result.values.push_back(
    kv(
      "age_sec",
      std::to_string(
        age_sec)));


  result.values.push_back(
    kv(
      "database_type",
      database_type_));


  result.values.push_back(
    kv(
      "command_joint_count",
      std::to_string(
        database_command_joint_count_)));


  result.values.push_back(
    kv(
      "record_count",
      std::to_string(
        database_record_count_)));


  result.values.push_back(
    kv(
      "contract_valid",
      database_contract_valid_ ?
        "true" :
        "false"));


  result.values.push_back(
    kv(
      "hardware_verified",
      database_hardware_verified_ ?
        "true" :
        "false"));


  return result;
}


diagnostic_msgs::msg::DiagnosticStatus
CalibrationDiagnosticsNode::
build_authorization_diagnostic() const
{
  using Status =
    diagnostic_msgs::msg::
      DiagnosticStatus;


  Status result;

  result.name =
    kAuthorizationName;

  result.hardware_id =
    kHardwareId;

  result.level =
    Status::OK;

  result.message =
    "Software authorization policy contract: JOINT_LIMIT_ONLY";


  result.values.push_back(
    kv(
      "authorization_policy",
      "JOINT_LIMIT_ONLY"));


  result.values.push_back(
    kv(
      "only_authorization_input",
      "joint_limit_ok"));


  result.values.push_back(
    kv(
      "diagnostics_is_authorization_source",
      "false"));


  result.values.push_back(
    kv(
      "diagnostics_can_block_commands",
      "false"));


  result.values.push_back(
    kv(
      "diagnostics_can_enable_commands",
      "false"));


  result.values.push_back(
    kv(
      "estop_software_interlock",
      "false"));


  result.values.push_back(
    kv(
      "fall_software_interlock",
      "false"));


  result.values.push_back(
    kv(
      "thermal_software_interlock",
      "false"));


  return result;
}


diagnostic_msgs::msg::DiagnosticStatus
CalibrationDiagnosticsNode::
build_summary(
  const diagnostic_msgs::msg::
    DiagnosticStatus & supervisor,
  const diagnostic_msgs::msg::
    DiagnosticStatus & runtime,
  const diagnostic_msgs::msg::
    DiagnosticStatus & database,
  const diagnostic_msgs::msg::
    DiagnosticStatus & authorization)
{
  using Status =
    diagnostic_msgs::msg::
      DiagnosticStatus;


  Status result;

  result.name =
    kSummaryName;

  result.hardware_id =
    kHardwareId;


  result.level =
    std::max(
      std::max(
        supervisor.level,
        runtime.level),
      std::max(
        database.level,
        authorization.level));


  result.message =
    "Calibration diagnostics summary: " +
    level_text(
      result.level);


  result.values.push_back(
    kv(
      "supervisor_level",
      level_text(
        supervisor.level)));


  result.values.push_back(
    kv(
      "runtime_level",
      level_text(
        runtime.level)));


  result.values.push_back(
    kv(
      "database_level",
      level_text(
        database.level)));


  result.values.push_back(
    kv(
      "authorization_policy_level",
      level_text(
        authorization.level)));


  return result;
}


diagnostic_msgs::msg::DiagnosticArray
CalibrationDiagnosticsNode::
build_diagnostics_locked(
  SteadyClock::time_point now) const
{
  diagnostic_msgs::msg::
    DiagnosticArray array;


  const auto supervisor =
    build_supervisor_diagnostic(
      now);


  const auto runtime =
    build_runtime_diagnostic(
      now);


  const auto database =
    build_database_diagnostic(
      now);


  const auto authorization =
    build_authorization_diagnostic();


  const auto summary =
    build_summary(
      supervisor,
      runtime,
      database,
      authorization);


  array.status.push_back(
    summary);

  array.status.push_back(
    supervisor);

  array.status.push_back(
    runtime);

  array.status.push_back(
    database);

  array.status.push_back(
    authorization);


  return array;
}


diagnostic_msgs::msg::DiagnosticArray
CalibrationDiagnosticsNode::
snapshot_for_test() const
{
  const auto now =
    SteadyClock::now();


  std::lock_guard<std::mutex>
    lock(
      mutex_);


  auto array =
    build_diagnostics_locked(
      now);


  array.header.stamp =
    this->now();


  return array;
}


void
CalibrationDiagnosticsNode::
publish_diagnostics()
{
  diagnostics_publisher_->
    publish(
      snapshot_for_test());
}


bool
CalibrationDiagnosticsNode::
parse_json_bool(
  const std::string & text,
  const std::string & field,
  bool & value)
{
  const auto key =
    std::string("\"") +
    field +
    "\"";


  const auto key_pos =
    text.find(
      key);


  if (
    key_pos ==
    std::string::npos)
  {
    return false;
  }


  const auto colon =
    text.find(
      ':',
      key_pos +
      key.size());


  if (
    colon ==
    std::string::npos)
  {
    return false;
  }


  const auto start =
    text.find_first_not_of(
      " \t\r\n",
      colon + 1U);


  if (
    start ==
    std::string::npos)
  {
    return false;
  }


  if (
    text.compare(
      start,
      4U,
      "true") == 0)
  {
    value =
      true;

    return true;
  }


  if (
    text.compare(
      start,
      5U,
      "false") == 0)
  {
    value =
      false;

    return true;
  }


  return false;
}


bool
CalibrationDiagnosticsNode::
parse_json_string(
  const std::string & text,
  const std::string & field,
  std::string & value)
{
  const auto key =
    std::string("\"") +
    field +
    "\"";


  const auto key_pos =
    text.find(
      key);


  if (
    key_pos ==
    std::string::npos)
  {
    return false;
  }


  const auto colon =
    text.find(
      ':',
      key_pos +
      key.size());


  if (
    colon ==
    std::string::npos)
  {
    return false;
  }


  const auto quote_begin =
    text.find(
      '"',
      colon + 1U);


  if (
    quote_begin ==
    std::string::npos)
  {
    return false;
  }


  const auto quote_end =
    text.find(
      '"',
      quote_begin + 1U);


  if (
    quote_end ==
    std::string::npos)
  {
    return false;
  }


  value =
    text.substr(
      quote_begin + 1U,
      quote_end -
      quote_begin -
      1U);


  return true;
}


bool
CalibrationDiagnosticsNode::
parse_json_uint64(
  const std::string & text,
  const std::string & field,
  std::uint64_t & value)
{
  const auto key =
    std::string("\"") +
    field +
    "\"";


  const auto key_pos =
    text.find(
      key);


  if (
    key_pos ==
    std::string::npos)
  {
    return false;
  }


  const auto colon =
    text.find(
      ':',
      key_pos +
      key.size());


  if (
    colon ==
    std::string::npos)
  {
    return false;
  }


  const auto start =
    text.find_first_of(
      "0123456789",
      colon + 1U);


  if (
    start ==
    std::string::npos)
  {
    return false;
  }


  auto end =
    start;


  while (
    end < text.size() &&
    std::isdigit(
      static_cast<unsigned char>(
        text[end])))
  {
    ++end;
  }


  try
  {
    value =
      static_cast<std::uint64_t>(
        std::stoull(
          text.substr(
            start,
            end - start)));
  }
  catch (...)
  {
    return false;
  }


  return true;
}

}  // namespace encos_calibration_diagnostics
