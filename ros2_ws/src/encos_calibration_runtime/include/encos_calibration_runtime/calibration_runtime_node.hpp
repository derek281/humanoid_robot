#pragma once

#include <cstdint>
#include <memory>
#include <string>

#include "rclcpp/rclcpp.hpp"
#include "sensor_msgs/msg/joint_state.hpp"
#include "std_msgs/msg/string.hpp"

#include "encos_calibration_msgs/msg/calibration_database_state.hpp"
#include "encos_calibration_msgs/msg/calibration_event.hpp"
#include "encos_calibration_msgs/msg/calibration_joint_record.hpp"
#include "encos_calibration_msgs/msg/calibration_status.hpp"

#include "encos_calibration_msgs/srv/apply_calibration_step.hpp"
#include "encos_calibration_msgs/srv/create_calibration_backup.hpp"
#include "encos_calibration_msgs/srv/end_calibration_session.hpp"
#include "encos_calibration_msgs/srv/get_calibration_database.hpp"
#include "encos_calibration_msgs/srv/get_calibration_status.hpp"
#include "encos_calibration_msgs/srv/reset_calibration_joint.hpp"
#include "encos_calibration_msgs/srv/restore_calibration_backup.hpp"
#include "encos_calibration_msgs/srv/rollback_calibration_database.hpp"
#include "encos_calibration_msgs/srv/save_calibration_database.hpp"
#include "encos_calibration_msgs/srv/start_calibration_session.hpp"

#include "encos_driver/bumpless_calibration_command_initialization.hpp"
#include "encos_driver/calibration_request_validation.hpp"
#include "encos_driver/calibration_safety_interlocks.hpp"
#include "encos_driver/calibration_session_manager.hpp"
#include "encos_driver/virtual_joint_by_joint_calibration_workflow.hpp"

#include "encos_calibration_control/calibration_jtc_action_client.hpp"

namespace encos_calibration_runtime
{

class CalibrationRuntimeNode
: public rclcpp::Node
{
public:
  using CalibrationStatus =
    encos_calibration_msgs::msg::
      CalibrationStatus;

  using CalibrationDatabaseState =
    encos_calibration_msgs::msg::
      CalibrationDatabaseState;

  using CalibrationJointRecord =
    encos_calibration_msgs::msg::
      CalibrationJointRecord;

  using CalibrationEvent =
    encos_calibration_msgs::msg::
      CalibrationEvent;


  explicit CalibrationRuntimeNode(
    const rclcpp::NodeOptions & options =
      rclcpp::NodeOptions());


  void initialize_action_client(
    const rclcpp::Node::SharedPtr & owner);


  [[nodiscard]]
  bool action_client_configured() const noexcept;


  [[nodiscard]]
  bool joint_limit_ok_for_test() const noexcept;


  [[nodiscard]]
  bool has_complete_joint_state_for_test() const noexcept;


  [[nodiscard]]
  std::uint64_t event_sequence_for_test() const noexcept;



  // LAYER_09_10_33_RUNTIME_FAULT_TEST_HOOKS
  // C++ qualification only; no ROS service/topic/dashboard API.
  void inject_virtual_calibration_fault_for_test(
    encos_driver::calibration::CalibrationMotorCanFault fault,
    const std::string & joint_name,
    const std::string & bus_name)
  {
    virtual_workflow_.inject_motor_can_fault_for_test(fault, joint_name, bus_name);
  }

  void clear_virtual_calibration_fault_for_test() noexcept
  {
    virtual_workflow_.clear_motor_can_fault_for_test();
  }

  [[nodiscard]] encos_driver::calibration::CalibrationMotorCanFault
  active_virtual_calibration_fault_for_test() const noexcept
  {
    return virtual_workflow_.active_motor_can_fault_for_test();
  }

private:
  void load_database();

  bool save_database(std::string & error);

  std::string database_path_;
  std::string database_sha256_;

  void create_publishers();

  void create_subscriptions();

  void create_services();

  void publish_database();

  void publish_status();

  void publish_event(
    const std::string & event_type,
    const std::string & operation,
    const std::string & joint_name,
    bool success,
    const std::string & previous_state,
    const std::string & current_state,
    const std::string & message);


  CalibrationStatus make_status_message() const;

  CalibrationDatabaseState
  make_database_message() const;

  CalibrationJointRecord
  make_joint_record(
    const std::string & joint_name) const;


  void on_joint_state(
    const sensor_msgs::msg::JointState::
      SharedPtr message);

  void on_gate_status(
    const std_msgs::msg::String::
      SharedPtr message);


  static bool parse_json_bool_field(
    const std::string & text,
    const std::string & field,
    bool & value);


  void on_get_status(
    const std::shared_ptr<
      encos_calibration_msgs::srv::
        GetCalibrationStatus::Request> request,
    std::shared_ptr<
      encos_calibration_msgs::srv::
        GetCalibrationStatus::Response> response);


  void on_get_database(
    const std::shared_ptr<
      encos_calibration_msgs::srv::
        GetCalibrationDatabase::Request> request,
    std::shared_ptr<
      encos_calibration_msgs::srv::
        GetCalibrationDatabase::Response> response);


  void on_start_session(
    const std::shared_ptr<
      encos_calibration_msgs::srv::
        StartCalibrationSession::Request> request,
    std::shared_ptr<
      encos_calibration_msgs::srv::
        StartCalibrationSession::Response> response);


  void on_end_session(
    const std::shared_ptr<
      encos_calibration_msgs::srv::
        EndCalibrationSession::Request> request,
    std::shared_ptr<
      encos_calibration_msgs::srv::
        EndCalibrationSession::Response> response);


  void on_apply_step(
    const std::shared_ptr<
      encos_calibration_msgs::srv::
        ApplyCalibrationStep::Request> request,
    std::shared_ptr<
      encos_calibration_msgs::srv::
        ApplyCalibrationStep::Response> response);


  void on_save(
    const std::shared_ptr<
      encos_calibration_msgs::srv::
        SaveCalibrationDatabase::Request> request,
    std::shared_ptr<
      encos_calibration_msgs::srv::
        SaveCalibrationDatabase::Response> response);


  void on_backup(
    const std::shared_ptr<
      encos_calibration_msgs::srv::
        CreateCalibrationBackup::Request> request,
    std::shared_ptr<
      encos_calibration_msgs::srv::
        CreateCalibrationBackup::Response> response);


  void on_restore(
    const std::shared_ptr<
      encos_calibration_msgs::srv::
        RestoreCalibrationBackup::Request> request,
    std::shared_ptr<
      encos_calibration_msgs::srv::
        RestoreCalibrationBackup::Response> response);


  void on_rollback(
    const std::shared_ptr<
      encos_calibration_msgs::srv::
        RollbackCalibrationDatabase::Request> request,
    std::shared_ptr<
      encos_calibration_msgs::srv::
        RollbackCalibrationDatabase::Response> response);


  void on_reset_joint(
    const std::shared_ptr<
      encos_calibration_msgs::srv::
        ResetCalibrationJoint::Request> request,
    std::shared_ptr<
      encos_calibration_msgs::srv::
        ResetCalibrationJoint::Response> response);


  template<typename ResponseT>
  void reject_deferred(
    ResponseT & response,
    const std::string & operation,
    const std::string & message);


  encos_driver::calibration::
    CalibrationSessionManager
      session_manager_;

  encos_driver::calibration::
    CalibrationSafetyInterlocks
      safety_;

  encos_driver::calibration::
    VirtualJointByJointCalibrationWorkflow
      virtual_workflow_;

  bool has_complete_joint_state_{
    false};

  encos_driver::calibration::
    BumplessCommandReference
      latest_bumpless_reference_;

  std::uint64_t event_sequence_{0U};


  rclcpp::Publisher<
    CalibrationStatus>::SharedPtr
      status_publisher_;

  rclcpp::Publisher<
    CalibrationDatabaseState>::SharedPtr
      database_publisher_;

  rclcpp::Publisher<
    CalibrationJointRecord>::SharedPtr
      joint_record_publisher_;

  rclcpp::Publisher<
    CalibrationEvent>::SharedPtr
      event_publisher_;


  rclcpp::Subscription<
    sensor_msgs::msg::JointState>::
      SharedPtr joint_state_subscription_;

  rclcpp::Subscription<
    std_msgs::msg::String>::
      SharedPtr gate_status_subscription_;


  rclcpp::Service<
    encos_calibration_msgs::srv::
      GetCalibrationStatus>::SharedPtr
        get_status_service_;

  rclcpp::Service<
    encos_calibration_msgs::srv::
      GetCalibrationDatabase>::SharedPtr
        get_database_service_;

  rclcpp::Service<
    encos_calibration_msgs::srv::
      StartCalibrationSession>::SharedPtr
        start_session_service_;

  rclcpp::Service<
    encos_calibration_msgs::srv::
      EndCalibrationSession>::SharedPtr
        end_session_service_;

  rclcpp::Service<
    encos_calibration_msgs::srv::
      ApplyCalibrationStep>::SharedPtr
        apply_step_service_;

  rclcpp::Service<
    encos_calibration_msgs::srv::
      SaveCalibrationDatabase>::SharedPtr
        save_service_;

  rclcpp::Service<
    encos_calibration_msgs::srv::
      CreateCalibrationBackup>::SharedPtr
        backup_service_;

  rclcpp::Service<
    encos_calibration_msgs::srv::
      RestoreCalibrationBackup>::SharedPtr
        restore_service_;

  rclcpp::Service<
    encos_calibration_msgs::srv::
      RollbackCalibrationDatabase>::SharedPtr
        rollback_service_;

  rclcpp::Service<
    encos_calibration_msgs::srv::
      ResetCalibrationJoint>::SharedPtr
        reset_joint_service_;


  rclcpp::TimerBase::SharedPtr
    status_timer_;
  // LAYER_09_10_38_DATABASE_HEARTBEAT_FIX2
  // Periodic database snapshot heartbeat for supervisor freshness.
  rclcpp::TimerBase::SharedPtr database_heartbeat_timer_;



  std::unique_ptr<
    encos_calibration_control::
      CalibrationJtcActionClient>
        action_client_;
};

}  // namespace encos_calibration_runtime
