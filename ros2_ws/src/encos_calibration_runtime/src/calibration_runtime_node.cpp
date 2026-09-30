#include "encos_calibration_runtime/calibration_runtime_node.hpp"
#include "encos_driver/encos_motor_map.hpp"

#include <algorithm>
#include <chrono>
#include <cstddef>
#include <cstdlib>
#include <stdexcept>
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
  // ----------------------------------------------------------
  // LAYER 09-10.60E.23B
  //
  // Initialize fixed ENCOS wiring identity using the shared
  // hardware motor-map contract.
  //
  // This does NOT perform interactive mapping discovery.
  // It does NOT establish direction, zero, limits,
  // validation or hardware verification.
  // ----------------------------------------------------------

  std::size_t fixed_mapping_count =
    0U;

  for (const auto & entry :
    encos_driver::kEncosMotorMap)
  {
    const std::string bus_name =
      encos_driver::logical_bus_name(
        entry.bus_index);

    const bool initialized =
      virtual_workflow_.
        initialize_fixed_mapping_identity(
          entry.joint_name,
          bus_name,
          entry.motor_id);

    if (!initialized)
    {
      RCLCPP_ERROR(
        get_logger(),
        "Failed to initialize fixed ENCOS identity: "
        "joint=%s bus=%s motor_id=%u",
        entry.joint_name,
        bus_name.c_str(),
        static_cast<unsigned int>(
          entry.motor_id));

      continue;
    }

    ++fixed_mapping_count;
  }

  if (
    fixed_mapping_count !=
      encos_driver::kEncosMotorMap.size())
  {
    RCLCPP_ERROR(
      get_logger(),
      "Fixed ENCOS identity initialization incomplete: "
      "%zu/%zu.",
      fixed_mapping_count,
      encos_driver::kEncosMotorMap.size());
  }
  else
  {
    RCLCPP_INFO(
      get_logger(),
      "Initialized fixed ENCOS identity for all "
      "%zu actuated joints.",
      fixed_mapping_count);
  }

  const char * home = std::getenv("HOME");
  database_path_ = declare_parameter<std::string>(
    "calibration_database_path",
    home ? std::string(home) +
      "/robot_project/humanoid_robot/config/encos_calibration_database.yaml" : "");
  if (database_path_.empty())
  {
    throw std::runtime_error("HOME or calibration_database_path must be set");
  }
  load_database();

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

  publish_database();

  publish_status();

  // LAYER_09_10_38_DATABASE_HEARTBEAT_FIX2
  // /humanoid/calibration/database is TRANSIENT_LOCAL, but the
  // supervisor also enforces receive-time freshness. Republish the
  // current database snapshot at 2 Hz while the NanoPC runtime lives.
  database_heartbeat_timer_ = this->create_wall_timer(
    std::chrono::milliseconds(500),
    [this]()
    {
      this->publish_database();
    });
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
make_joint_record(
  const std::string & joint_name) const
{
  CalibrationJointRecord message;

  message.header.stamp =
    now();

  const auto * source =
    virtual_workflow_.record(
      joint_name);

  if (source == nullptr)
  {
    message.joint_name =
      joint_name;

    message.mapping_status =
      "UNMAPPED";

    message.calibration_state =
      "NOT_MAPPED";

    message.validation_state =
      "NOT_VALIDATED";

    message.verification_state =
      "NOT_VERIFIED";

    message.schema_version =
      1U;

    message.hardware_verified =
      false;

    return message;
  }

  message.joint_name =
    source->joint_name;

  message.bus_name_known =
    source->bus_name.has_value();

  message.bus_name =
    source->bus_name.value_or("");

  message.motor_id_known =
    source->motor_id.has_value();

  message.motor_id =
    source->motor_id.has_value() ?
      static_cast<std::uint16_t>(
        *source->motor_id) :
      0U;

  message.mapping_status =
    encos_driver::calibration::
      VirtualJointByJointCalibrationWorkflow::
        mapping_status_name(
          source->mapping_status);

  message.direction_sign_known =
    source->direction_sign.has_value();

  message.direction_sign =
    source->direction_sign.has_value() ?
      static_cast<std::int8_t>(
        *source->direction_sign) :
      0;

  message.encoder_zero_known =
    source->encoder_zero.has_value();

  message.encoder_zero =
    source->encoder_zero.value_or(
      0.0);

  message.ros_zero_known =
    source->ros_zero.has_value();

  message.ros_zero =
    source->ros_zero.value_or(
      0.0);

  message.zero_offset_known =
    source->zero_offset.has_value();

  message.zero_offset =
    source->zero_offset.value_or(
      0.0);

  message.mechanical_min_known =
    source->mechanical_min.has_value();

  message.mechanical_min =
    source->mechanical_min.value_or(
      0.0);

  message.mechanical_max_known =
    source->mechanical_max.has_value();

  message.mechanical_max =
    source->mechanical_max.value_or(
      0.0);

  message.operating_min_known =
    source->operating_min.has_value();

  message.operating_min =
    source->operating_min.value_or(
      0.0);

  message.operating_max_known =
    source->operating_max.has_value();

  message.operating_max =
    source->operating_max.value_or(
      0.0);

  message.calibration_state =
    encos_driver::calibration::
      VirtualJointByJointCalibrationWorkflow::
        calibration_state_name(
          source->calibration_state);

  message.validation_state =
    encos_driver::calibration::
      VirtualJointByJointCalibrationWorkflow::
        validation_state_name(
          source->validation_state);

  message.verification_state =
    encos_driver::calibration::
      VirtualJointByJointCalibrationWorkflow::
        verification_state_name(
          source->verification_state);

  message.timestamp =
    source->timestamp.value_or(
      "");

  message.schema_version =
    source->schema_version;

  message.hardware_verified =
    encos_driver::calibration::
      VirtualJointByJointCalibrationWorkflow::
        hardware_verified(
          *source);

  return message;
}




CalibrationRuntimeNode::
CalibrationDatabaseState
CalibrationRuntimeNode::
make_database_message() const
{
  CalibrationDatabaseState database;

  database.header.stamp =
    now();

  database.database_type =
    "persistent_runtime_calibration";

  database.schema_version =
    1U;

  database.command_joint_count =
    23U;

  database.hardware_verified =
    false;

  database.sha256 =
    database_sha256_;

  const auto & names =
    encos_driver::calibration::
      BumplessCalibrationCommandInitialization::
        command_joint_order();

  database.joints.reserve(
    names.size());

  for (const auto & name : names)
  {
    auto record =
      make_joint_record(
        name);

    if (
      record.mapping_status ==
        "MAPPED")
    {
      ++database.mapped_joint_count;
    }

    if (
      record.direction_sign_known)
    {
      ++database.direction_calibrated_joint_count;
    }

    if (
      record.encoder_zero_known &&
      record.ros_zero_known &&
      record.zero_offset_known)
    {
      ++database.zero_calibrated_joint_count;
    }

    if (
      record.mechanical_min_known)
    {
      ++database.min_limit_calibrated_joint_count;
    }

    if (
      record.mechanical_max_known)
    {
      ++database.max_limit_calibrated_joint_count;
    }

    if (
      record.validation_state ==
        "VALID")
    {
      ++database.validated_joint_count;
    }

    if (
      record.calibration_state ==
        "VERIFIED")
    {
      ++database.verified_joint_count;
    }

    if (
      record.calibration_state ==
        "ERROR")
    {
      ++database.error_joint_count;
    }

    database.joints.push_back(
      std::move(
        record));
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

  std::string selected_joint;

  if (
    session_manager_.session().
      has_value())
  {
    status.mode =
      session_manager_.session()->
        mode;

    selected_joint =
      session_manager_.session()->
        selected_joint;

    status.selected_joint =
      selected_joint;
  }
  else
  {
    status.mode =
      "IDLE";

    status.selected_joint =
      "";
  }

  if (!selected_joint.empty())
  {
    const auto selected =
      make_joint_record(
        selected_joint);

    status.calibration_state =
      selected.calibration_state;

    status.validation_state =
      selected.validation_state;

    status.verification_state =
      selected.verification_state;

    status.hardware_verified =
      selected.hardware_verified;
  }
  else
  {
    status.calibration_state =
      "NOT_MAPPED";

    status.validation_state =
      "NOT_VALIDATED";

    status.verification_state =
      "NOT_VERIFIED";

    status.hardware_verified =
      false;
  }

  status.persistence_ready =
    true;

  status.backup_restore_ready =
    false;

  status.hardware_required =
    false;

  status.command_joint_count =
    23U;

  const auto database =
    make_database_message();

  status.validated_joint_count =
    database.validated_joint_count;

  status.verified_joint_count =
    database.verified_joint_count;

  status.error_joint_count =
    database.error_joint_count;

  const auto authorization =
    safety_.authorization();

  status.status =
    authorization.
      effective_authorization ?
      "READY" :
      "JOINT_LIMIT_NOT_OK";

  status.message =
    authorization.
      effective_authorization ?
      "Layer 09-10.31 virtual calibration workflow ready; "
      "software authorization remains JOINT_LIMIT_ONLY" :
      "Layer 09-10.31 virtual calibration workflow blocked "
      "because joint_limit_ok=false";

  return status;
}



void
CalibrationRuntimeNode::
publish_database()
{
  const auto database =
    make_database_message();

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
    make_database_message();

  response->message =
    "persistent ENCOS calibration runtime database";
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
    std::string error;
    const bool saved = save_database(error);
    const auto completed = session_manager_.complete_pending_save(request->session_id, saved);
    response->success = completed.accepted;
    response->saved = saved;
    response->final_state = completed.state;
    response->message = saved ? completed.message : error;
    publish_database();
    publish_event(
      "SESSION_END", "END_SESSION", "", saved,
      "END_PENDING_SAVE", completed.state, response->message);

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


  const auto * target = virtual_workflow_.record(request->joint_name);
  const auto previous_record = *target;
  auto workflow_result =
    virtual_workflow_.apply(
      view);

  if (workflow_result.accepted)
  {
    // Commit every successful mutation so limits and verification survive too.
    std::string error;
    if (!save_database(error))
    {
      *virtual_workflow_.mutable_record(request->joint_name) = previous_record;
      workflow_result.accepted = false;
      workflow_result.current_state = workflow_result.previous_state;
      workflow_result.message = "calibration change rolled back: " + error;
    }
  }

  response->accepted =
    workflow_result.accepted;

  response->previous_state =
    workflow_result.previous_state;

  response->current_state =
    workflow_result.current_state;

  response->message =
    workflow_result.message;

  response->joint_record =
    make_joint_record(
      request->joint_name);

  if (workflow_result.accepted)
  {
    const auto dirty_result =
      session_manager_.mark_dirty(
        request->session_id);

    if (!dirty_result.accepted)
    {
      response->message +=
        "; warning: active-session dirty tracking rejected";
    }

    joint_record_publisher_->
      publish(
        response->joint_record);

    database_publisher_->
      publish(
        make_database_message());
  }

  publish_event(
    workflow_result.accepted ?
      "APPLY_STEP_ACCEPTED" :
      "APPLY_STEP_REJECTED",
    request->operation,
    request->joint_name,
    workflow_result.accepted,
    workflow_result.previous_state,
    workflow_result.current_state,
    workflow_result.message);

  publish_status();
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

  response->database_path = database_path_;
  if (!syntax.accepted || !session_manager_.request_allowed(request->session_id))
  {
    response->success = false;
    response->message = "invalid or foreign session_id";
    return;
  }
  std::string error;
  response->success = save_database(error);
  response->sha256 = response->success ? database_sha256_ : "";
  response->message = response->success ? "Saved ENCOS calibration database" : error;
  if (response->success)
  {
    (void)session_manager_.mark_clean_after_save(request->session_id);
  }
  publish_database();
  publish_status();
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
