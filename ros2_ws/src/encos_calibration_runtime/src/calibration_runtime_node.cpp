#include "encos_calibration_runtime/calibration_runtime_node.hpp"

#include <algorithm>
#include <chrono>
#include <cstddef>
#include <functional>
#include <memory>
#include <string>
#include <utility>

using namespace std::chrono_literals;

namespace encos_calibration_runtime
{

CalibrationRuntimeNode::
CalibrationRuntimeNode(
  const rclcpp::NodeOptions & options)
: rclcpp::Node(
    "encos_calibration_runtime_node",
    options)
{
  create_publishers();

  create_subscriptions();

  create_services();

  status_timer_ =
    create_wall_timer(
      200ms,
      std::bind(
        &CalibrationRuntimeNode::
          publish_status,
        this));

  publish_bootstrap_database();

  publish_status();
}


void
CalibrationRuntimeNode::
initialize_action_client(
  const rclcpp::Node::SharedPtr & owner)
{
  action_client_ =
    std::make_unique<
      encos_calibration_control::
        CalibrationJtcActionClient>(
          owner,
          "/humanoid/control/"
          "follow_joint_trajectory");
}


bool
CalibrationRuntimeNode::
action_client_configured() const noexcept
{
  return
    action_client_ != nullptr;
}


bool
CalibrationRuntimeNode::
joint_limit_ok_for_test() const noexcept
{
  return
    safety_.authorization().
      joint_limit_ok;
}


bool
CalibrationRuntimeNode::
has_complete_joint_state_for_test() const noexcept
{
  return
    has_complete_joint_state_;
}


std::uint64_t
CalibrationRuntimeNode::
event_sequence_for_test() const noexcept
{
  return event_sequence_;
}


void
CalibrationRuntimeNode::
create_publishers()
{
  auto snapshot_qos =
    rclcpp::QoS(
      rclcpp::KeepLast(1));

  snapshot_qos.reliable();

  snapshot_qos.transient_local();


  auto joint_qos =
    rclcpp::QoS(
      rclcpp::KeepLast(25));

  joint_qos.reliable();

  joint_qos.transient_local();


  auto event_qos =
    rclcpp::QoS(
      rclcpp::KeepLast(100));

  event_qos.reliable();

  event_qos.durability_volatile();


  status_publisher_ =
    create_publisher<
      CalibrationStatus>(
        "/humanoid/calibration/status",
        snapshot_qos);


  database_publisher_ =
    create_publisher<
      CalibrationDatabaseState>(
        "/humanoid/calibration/database",
        snapshot_qos);


  joint_record_publisher_ =
    create_publisher<
      CalibrationJointRecord>(
        "/humanoid/calibration/joint_record",
        joint_qos);


  event_publisher_ =
    create_publisher<
      CalibrationEvent>(
        "/humanoid/calibration/event",
        event_qos);
}


void
CalibrationRuntimeNode::
create_subscriptions()
{
  joint_state_subscription_ =
    create_subscription<
      sensor_msgs::msg::JointState>(
        "/joint_states",
        rclcpp::QoS(10),
        std::bind(
          &CalibrationRuntimeNode::
            on_joint_state,
          this,
          std::placeholders::_1));


  gate_status_subscription_ =
    create_subscription<
      std_msgs::msg::String>(
        "/humanoid/safety/"
        "position_trajectory_gate_status",
        rclcpp::QoS(10),
        std::bind(
          &CalibrationRuntimeNode::
            on_gate_status,
          this,
          std::placeholders::_1));
}


void
CalibrationRuntimeNode::
create_services()
{
  using std::placeholders::_1;
  using std::placeholders::_2;


  get_status_service_ =
    create_service<
      encos_calibration_msgs::srv::
        GetCalibrationStatus>(
          "/humanoid/calibration/get_status",
          std::bind(
            &CalibrationRuntimeNode::
              on_get_status,
            this,
            _1,
            _2));


  get_database_service_ =
    create_service<
      encos_calibration_msgs::srv::
        GetCalibrationDatabase>(
          "/humanoid/calibration/get_database",
          std::bind(
            &CalibrationRuntimeNode::
              on_get_database,
            this,
            _1,
            _2));


  start_session_service_ =
    create_service<
      encos_calibration_msgs::srv::
        StartCalibrationSession>(
          "/humanoid/calibration/session/start",
          std::bind(
            &CalibrationRuntimeNode::
              on_start_session,
            this,
            _1,
            _2));


  end_session_service_ =
    create_service<
      encos_calibration_msgs::srv::
        EndCalibrationSession>(
          "/humanoid/calibration/session/end",
          std::bind(
            &CalibrationRuntimeNode::
              on_end_session,
            this,
            _1,
            _2));


  apply_step_service_ =
    create_service<
      encos_calibration_msgs::srv::
        ApplyCalibrationStep>(
          "/humanoid/calibration/apply_step",
          std::bind(
            &CalibrationRuntimeNode::
              on_apply_step,
            this,
            _1,
            _2));


  save_service_ =
    create_service<
      encos_calibration_msgs::srv::
        SaveCalibrationDatabase>(
          "/humanoid/calibration/save",
          std::bind(
            &CalibrationRuntimeNode::
              on_save,
            this,
            _1,
            _2));


  backup_service_ =
    create_service<
      encos_calibration_msgs::srv::
        CreateCalibrationBackup>(
          "/humanoid/calibration/backup",
          std::bind(
            &CalibrationRuntimeNode::
              on_backup,
            this,
            _1,
            _2));


  restore_service_ =
    create_service<
      encos_calibration_msgs::srv::
        RestoreCalibrationBackup>(
          "/humanoid/calibration/restore",
          std::bind(
            &CalibrationRuntimeNode::
              on_restore,
            this,
            _1,
            _2));


  rollback_service_ =
    create_service<
      encos_calibration_msgs::srv::
        RollbackCalibrationDatabase>(
          "/humanoid/calibration/rollback",
          std::bind(
            &CalibrationRuntimeNode::
              on_rollback,
            this,
            _1,
            _2));


  reset_joint_service_ =
    create_service<
      encos_calibration_msgs::srv::
        ResetCalibrationJoint>(
          "/humanoid/calibration/reset_joint",
          std::bind(
            &CalibrationRuntimeNode::
              on_reset_joint,
            this,
            _1,
            _2));
}


CalibrationRuntimeNode::
CalibrationJointRecord
CalibrationRuntimeNode::
make_bootstrap_joint_record(
  const std::string & joint_name) const
{
  CalibrationJointRecord record;

  record.header.stamp =
    now();

  record.joint_name =
    joint_name;

  record.bus_name_known =
    false;

  record.bus_name =
    "";

  record.motor_id_known =
    false;

  record.motor_id =
    0U;

  record.mapping_status =
    "UNMAPPED";

  record.direction_sign_known =
    false;

  record.direction_sign =
    0;

  record.encoder_zero_known =
    false;

  record.ros_zero_known =
    false;

  record.zero_offset_known =
    false;

  record.mechanical_min_known =
    false;

  record.mechanical_max_known =
    false;

  record.operating_min_known =
    false;

  record.operating_max_known =
    false;

  record.calibration_state =
    "NOT_MAPPED";

  record.validation_state =
    "NOT_VALIDATED";

  record.verification_state =
    "NOT_VERIFIED";

  record.timestamp =
    "";

  record.schema_version =
    1U;

  record.hardware_verified =
    false;

  return record;
}


CalibrationRuntimeNode::
CalibrationDatabaseState
CalibrationRuntimeNode::
make_bootstrap_database_message() const
{
  CalibrationDatabaseState database;

  database.header.stamp =
    now();

  database.database_type =
    "runtime_bootstrap_uncommissioned_view";

  database.schema_version =
    1U;

  database.command_joint_count =
    23U;

  database.mapped_joint_count =
    0U;

  database.direction_calibrated_joint_count =
    0U;

  database.zero_calibrated_joint_count =
    0U;

  database.min_limit_calibrated_joint_count =
    0U;

  database.max_limit_calibrated_joint_count =
    0U;

  database.validated_joint_count =
    0U;

  database.verified_joint_count =
    0U;

  database.error_joint_count =
    0U;

  database.hardware_verified =
    false;

  database.sha256 =
    "";

  const auto & names =
    encos_driver::calibration::
      BumplessCalibrationCommandInitialization::
        command_joint_order();

  database.joints.reserve(
    names.size());

  for (const auto & name :
    names)
  {
    database.joints.push_back(
      make_bootstrap_joint_record(
        name));
  }

  return database;
}


CalibrationRuntimeNode::
CalibrationStatus
CalibrationRuntimeNode::
make_status_message() const
{
  CalibrationStatus status;

  status.header.stamp =
    now();

  status.runtime_active =
    true;

  if (
    session_manager_.session().
      has_value())
  {
    status.mode =
      session_manager_.session()->
        mode;

    status.selected_joint =
      session_manager_.session()->
        selected_joint;
  }
  else
  {
    status.mode =
      "IDLE";

    status.selected_joint =
      "";
  }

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
    23U;

  status.validated_joint_count =
    0U;

  status.verified_joint_count =
    0U;

  status.error_joint_count =
    0U;

  status.status =
    safety_.authorization().
      effective_authorization ?
      "READY" :
      "JOINT_LIMIT_NOT_OK";

  status.message =
    has_complete_joint_state_ ?
      "runtime active; complete 25-joint state captured; operation dispatch deferred to Layer 09-10.31" :
      "runtime active; waiting for complete 25-joint state; operation dispatch deferred to Layer 09-10.31";

  return status;
}


void
CalibrationRuntimeNode::
publish_bootstrap_database()
{
  const auto database =
    make_bootstrap_database_message();

  database_publisher_->publish(
    database);

  for (const auto & record :
    database.joints)
  {
    joint_record_publisher_->
      publish(
        record);
  }
}


void
CalibrationRuntimeNode::
publish_status()
{
  status_publisher_->publish(
    make_status_message());
}


void
CalibrationRuntimeNode::
publish_event(
  const std::string & event_type,
  const std::string & operation,
  const std::string & joint_name,
  bool success,
  const std::string & previous_state,
  const std::string & current_state,
  const std::string & message)
{
  CalibrationEvent event;

  event.header.stamp =
    now();

  event.sequence =
    ++event_sequence_;

  event.event_type =
    event_type;

  event.operation =
    operation;

  event.joint_name =
    joint_name;

  event.success =
    success;

  event.previous_state =
    previous_state;

  event.current_state =
    current_state;

  event.message =
    message;

  event_publisher_->publish(
    event);
}


void
CalibrationRuntimeNode::
on_joint_state(
  const sensor_msgs::msg::JointState::
    SharedPtr message)
{
  encos_driver::calibration::
    JointStateSnapshotView snapshot;

  snapshot.names =
    message->name;

  snapshot.positions =
    message->position;

  const auto reference =
    encos_driver::calibration::
      BumplessCalibrationCommandInitialization::
        initialize(
          snapshot);

  if (!reference.accepted)
  {
    has_complete_joint_state_ =
      false;

    return;
  }

  latest_bumpless_reference_ =
    reference;

  has_complete_joint_state_ =
    true;
}


bool
CalibrationRuntimeNode::
parse_json_bool_field(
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

  if (key_pos ==
      std::string::npos)
  {
    return false;
  }

  const auto colon_pos =
    text.find(
      ':',
      key_pos +
      key.size());

  if (colon_pos ==
      std::string::npos)
  {
    return false;
  }

  const auto value_pos =
    text.find_first_not_of(
      " \t\r\n",
      colon_pos + 1U);

  if (value_pos ==
      std::string::npos)
  {
    return false;
  }

  if (
    text.compare(
      value_pos,
      4U,
      "true") == 0)
  {
    value =
      true;

    return true;
  }

  if (
    text.compare(
      value_pos,
      5U,
      "false") == 0)
  {
    value =
      false;

    return true;
  }

  return false;
}


void
CalibrationRuntimeNode::
on_gate_status(
  const std_msgs::msg::String::
    SharedPtr message)
{
  bool joint_limit_ok =
    true;

  if (
    parse_json_bool_field(
      message->data,
      "joint_limit_ok",
      joint_limit_ok))
  {
    const auto authorization =
      safety_.
        update_joint_limit_status(
          joint_limit_ok);

    (void)authorization;
  }
}


void
CalibrationRuntimeNode::
on_get_status(
  const std::shared_ptr<
    encos_calibration_msgs::srv::
      GetCalibrationStatus::Request>,
  std::shared_ptr<
    encos_calibration_msgs::srv::
      GetCalibrationStatus::Response>
        response)
{
  response->success =
    true;

  response->status =
    make_status_message();

  response->message =
    "calibration runtime status";
}


void
CalibrationRuntimeNode::
on_get_database(
  const std::shared_ptr<
    encos_calibration_msgs::srv::
      GetCalibrationDatabase::Request>,
  std::shared_ptr<
    encos_calibration_msgs::srv::
      GetCalibrationDatabase::Response>
        response)
{
  response->success =
    true;

  response->database =
    make_bootstrap_database_message();

  response->message =
    "bootstrap runtime database view; persistent runtime database wiring deferred to Layer 09-10.31";
}


void
CalibrationRuntimeNode::
on_start_session(
  const std::shared_ptr<
    encos_calibration_msgs::srv::
      StartCalibrationSession::Request>
        request,
  std::shared_ptr<
    encos_calibration_msgs::srv::
      StartCalibrationSession::Response>
        response)
{
  encos_driver::calibration::
    StartCalibrationSessionRequestView
      view;

  view.requested_mode =
    request->requested_mode;

  view.requested_joint =
    request->requested_joint;

  const auto result =
    session_manager_.
      start_session(
        view);

  response->success =
    result.accepted;

  response->session_id =
    result.session_id;

  if (
    session_manager_.session().
      has_value())
  {
    response->mode =
      session_manager_.session()->
        mode;

    response->selected_joint =
      session_manager_.session()->
        selected_joint;
  }

  response->message =
    result.message;

  publish_event(
    "SESSION_START",
    "START_SESSION",
    response->selected_joint,
    result.accepted,
    "IDLE",
    result.state,
    result.message);

  publish_status();
}


void
CalibrationRuntimeNode::
on_end_session(
  const std::shared_ptr<
    encos_calibration_msgs::srv::
      EndCalibrationSession::Request>
        request,
  std::shared_ptr<
    encos_calibration_msgs::srv::
      EndCalibrationSession::Response>
        response)
{
  encos_driver::calibration::
    EndCalibrationSessionRequestView
      view;

  view.session_id =
    request->session_id;

  view.save_before_close =
    request->save_before_close;

  const auto result =
    session_manager_.
      end_session(
        view);

  if (result.save_required)
  {
    const auto restored =
      session_manager_.
        complete_pending_save(
          request->session_id,
          false);

    response->success =
      false;

    response->saved =
      false;

    response->final_state =
      restored.state;

    response->message =
      "save-before-close requested but persistent runtime bridge is deferred to Layer 09-10.31; session returned to ACTIVE";

    publish_event(
      "SESSION_END_DEFERRED",
      "END_SESSION",
      "",
      false,
      "END_PENDING_SAVE",
      restored.state,
      response->message);

    publish_status();

    return;
  }

  response->success =
    result.accepted;

  response->saved =
    false;

  response->final_state =
    result.state;

  response->message =
    result.message;

  publish_event(
    "SESSION_END",
    "END_SESSION",
    "",
    result.accepted,
    "ACTIVE",
    result.state,
    result.message);

  publish_status();
}


void
CalibrationRuntimeNode::
on_apply_step(
  const std::shared_ptr<
    encos_calibration_msgs::srv::
      ApplyCalibrationStep::Request>
        request,
  std::shared_ptr<
    encos_calibration_msgs::srv::
      ApplyCalibrationStep::Response>
        response)
{
  encos_driver::calibration::
    ApplyCalibrationStepRequestView
      view;

  view.session_id =
    request->session_id;

  view.operation =
    request->operation;

  view.joint_name =
    request->joint_name;

  view.bus_name_known =
    request->bus_name_known;

  view.bus_name =
    request->bus_name;

  view.motor_id_known =
    request->motor_id_known;

  view.motor_id =
    request->motor_id;

  view.ros_reference_deltas =
    request->ros_reference_deltas;

  view.motor_position_deltas =
    request->motor_position_deltas;

  view.measured_motor_position_known =
    request->
      measured_motor_position_known;

  view.measured_motor_position_rad =
    request->
      measured_motor_position_rad;

  view.desired_ros_reference_known =
    request->
      desired_ros_reference_known;

  view.desired_ros_reference_rad =
    request->
      desired_ros_reference_rad;

  view.lower_margin_known =
    request->lower_margin_known;

  view.lower_margin_rad =
    request->lower_margin_rad;

  view.upper_margin_known =
    request->upper_margin_known;

  view.upper_margin_rad =
    request->upper_margin_rad;


  response->operation =
    request->operation;

  response->joint_name =
    request->joint_name;


  const auto syntax =
    encos_driver::calibration::
      CalibrationRequestValidation::
        validate_apply_step(
          view);

  if (!syntax.accepted)
  {
    response->accepted =
      false;

    response->message =
      syntax.reason;

    publish_event(
      "APPLY_STEP_REJECTED",
      request->operation,
      request->joint_name,
      false,
      "",
      "",
      syntax.reason);

    return;
  }


  if (
    !session_manager_.
      owns_session(
        request->session_id))
  {
    response->accepted =
      false;

    response->message =
      "foreign or stale session_id";

    publish_event(
      "APPLY_STEP_REJECTED",
      request->operation,
      request->joint_name,
      false,
      "",
      "",
      response->message);

    return;
  }


  if (
    !session_manager_.
      joint_allowed(
        request->session_id,
        request->joint_name))
  {
    response->accepted =
      false;

    response->message =
      "selected joint is not allowed by active session";

    publish_event(
      "APPLY_STEP_REJECTED",
      request->operation,
      request->joint_name,
      false,
      "",
      "",
      response->message);

    return;
  }


  encos_driver::calibration::
    CalibrationWorkflowPreconditions
      preconditions;

  preconditions.request_valid =
    true;

  preconditions.active_matching_session =
    true;

  preconditions.joint_target_valid =
    true;


  const auto execution =
    safety_.evaluate_execution(
      preconditions);

  if (!execution.execution_eligible)
  {
    response->accepted =
      false;

    response->message =
      execution.reason;

    publish_event(
      "APPLY_STEP_REJECTED",
      request->operation,
      request->joint_name,
      false,
      "",
      "",
      execution.reason);

    return;
  }


  response->accepted =
    false;

  response->previous_state =
    "";

  response->current_state =
    "";

  response->message =
    "OPERATION_DISPATCH_DEFERRED_TO_LAYER_09_10_31";

  publish_event(
    "APPLY_STEP_DEFERRED",
    request->operation,
    request->joint_name,
    false,
    "",
    "",
    response->message);
}


void
CalibrationRuntimeNode::
on_save(
  const std::shared_ptr<
    encos_calibration_msgs::srv::
      SaveCalibrationDatabase::Request>
        request,
  std::shared_ptr<
    encos_calibration_msgs::srv::
      SaveCalibrationDatabase::Response>
        response)
{
  encos_driver::calibration::
    SaveCalibrationDatabaseRequestView
      view;

  view.session_id =
    request->session_id;

  const auto syntax =
    encos_driver::calibration::
      CalibrationRequestValidation::
        validate_save(
          view);

  response->success =
    false;

  response->sha256 =
    "";

  response->database_path =
    "";

  response->message =
    syntax.accepted &&
    session_manager_.
      owns_session(
        request->session_id) ?
      "PERSISTENCE_RUNTIME_BRIDGE_DEFERRED_TO_LAYER_09_10_31" :
      "invalid or foreign session_id";
}


void
CalibrationRuntimeNode::
on_backup(
  const std::shared_ptr<
    encos_calibration_msgs::srv::
      CreateCalibrationBackup::Request>
        request,
  std::shared_ptr<
    encos_calibration_msgs::srv::
      CreateCalibrationBackup::Response>
        response)
{
  encos_driver::calibration::
    CreateCalibrationBackupRequestView
      view;

  view.session_id =
    request->session_id;

  view.label =
    request->label;

  const auto syntax =
    encos_driver::calibration::
      CalibrationRequestValidation::
        validate_backup(
          view);

  response->success =
    false;

  response->backup_path =
    "";

  response->sha256 =
    "";

  response->message =
    syntax.accepted &&
    session_manager_.
      owns_session(
        request->session_id) ?
      "BACKUP_RUNTIME_BRIDGE_DEFERRED_TO_LAYER_09_10_31" :
      "invalid backup request or foreign session_id";
}


void
CalibrationRuntimeNode::
on_restore(
  const std::shared_ptr<
    encos_calibration_msgs::srv::
      RestoreCalibrationBackup::Request>
        request,
  std::shared_ptr<
    encos_calibration_msgs::srv::
      RestoreCalibrationBackup::Response>
        response)
{
  encos_driver::calibration::
    RestoreCalibrationBackupRequestView
      view;

  view.session_id =
    request->session_id;

  view.backup_path =
    request->backup_path;

  view.create_rollback_point =
    request->create_rollback_point;

  const auto syntax =
    encos_driver::calibration::
      CalibrationRequestValidation::
        validate_restore(
          view);

  response->success =
    false;

  response->rollback_path =
    "";

  response->restored_sha256 =
    "";

  response->message =
    syntax.accepted &&
    session_manager_.
      owns_session(
        request->session_id) ?
      "RESTORE_RUNTIME_BRIDGE_DEFERRED_TO_LAYER_09_10_31" :
      "invalid restore request or foreign session_id";
}


void
CalibrationRuntimeNode::
on_rollback(
  const std::shared_ptr<
    encos_calibration_msgs::srv::
      RollbackCalibrationDatabase::Request>
        request,
  std::shared_ptr<
    encos_calibration_msgs::srv::
      RollbackCalibrationDatabase::Response>
        response)
{
  encos_driver::calibration::
    RollbackCalibrationDatabaseRequestView
      view;

  view.session_id =
    request->session_id;

  const auto syntax =
    encos_driver::calibration::
      CalibrationRequestValidation::
        validate_rollback(
          view);

  response->success =
    false;

  response->rollback_path =
    "";

  response->restored_sha256 =
    "";

  response->message =
    syntax.accepted &&
    session_manager_.
      owns_session(
        request->session_id) ?
      "ROLLBACK_RUNTIME_BRIDGE_DEFERRED_TO_LAYER_09_10_31" :
      "invalid rollback request or foreign session_id";
}


void
CalibrationRuntimeNode::
on_reset_joint(
  const std::shared_ptr<
    encos_calibration_msgs::srv::
      ResetCalibrationJoint::Request>
        request,
  std::shared_ptr<
    encos_calibration_msgs::srv::
      ResetCalibrationJoint::Response>
        response)
{
  encos_driver::calibration::
    ResetCalibrationJointRequestView
      view;

  view.session_id =
    request->session_id;

  view.joint_name =
    request->joint_name;

  view.confirm_reset =
    request->confirm_reset;

  const auto syntax =
    encos_driver::calibration::
      CalibrationRequestValidation::
        validate_reset_joint(
          view);

  response->success =
    false;

  response->previous_state =
    "";

  response->current_state =
    "";

  response->message =
    syntax.accepted &&
    session_manager_.
      joint_allowed(
        request->session_id,
        request->joint_name) ?
      "RESET_RUNTIME_BRIDGE_DEFERRED_TO_LAYER_09_10_31" :
      "invalid reset request, session, or joint target";
}

}  // namespace encos_calibration_runtime
