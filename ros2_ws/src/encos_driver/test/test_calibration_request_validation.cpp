#include <cmath>
#include <iostream>
#include <limits>
#include <string>

#include "encos_driver/calibration_request_validation.hpp"

using encos_driver::calibration::
  ApplyCalibrationStepRequestView;
using encos_driver::calibration::
  CalibrationRequestValidation;
using encos_driver::calibration::
  CreateCalibrationBackupRequestView;
using encos_driver::calibration::
  EndCalibrationSessionRequestView;
using encos_driver::calibration::
  ResetCalibrationJointRequestView;
using encos_driver::calibration::
  RestoreCalibrationBackupRequestView;
using encos_driver::calibration::
  RollbackCalibrationDatabaseRequestView;
using encos_driver::calibration::
  SaveCalibrationDatabaseRequestView;
using encos_driver::calibration::
  StartCalibrationSessionRequestView;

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


ApplyCalibrationStepRequestView
base_apply(
  const std::string & operation,
  const std::string & joint_name =
    "left_hip_pitch_joint")
{
  ApplyCalibrationStepRequestView request;

  request.session_id =
    "cal_session_001";

  request.operation =
    operation;

  request.joint_name =
    joint_name;

  return request;
}

}  // namespace


int main()
{
  std::cout
    << "============================================================\n"
    << " LAYER 09-10.21 — CALIBRATION REQUEST VALIDATION TEST\n"
    << "============================================================\n";


  check(
    CalibrationRequestValidation::
      joint_is_command_joint(
        "left_hip_pitch_joint"),
    "command joint recognized");


  check(
    !CalibrationRequestValidation::
      joint_is_command_joint(
        "left_wrist_yaw_joint"),
    "state-only wrist rejected");


  check(
    CalibrationRequestValidation::
      session_id_valid(
        "cal_session-001"),
    "valid session ID accepted");


  check(
    !CalibrationRequestValidation::
      session_id_valid(
        ""),
    "empty session ID rejected");


  check(
    !CalibrationRequestValidation::
      session_id_valid(
        "bad session"),
    "session ID with whitespace rejected");


  check(
    CalibrationRequestValidation::
      backup_label_valid(
        ""),
    "empty backup label accepted");


  check(
    CalibrationRequestValidation::
      backup_label_valid(
        "before_limit_update-01"),
    "safe backup label accepted");


  check(
    !CalibrationRequestValidation::
      backup_label_valid(
        "../bad"),
    "unsafe backup label rejected");


  check(
    CalibrationRequestValidation::
      restore_path_valid(
        "/tmp/calibration_backup.yaml"),
    "absolute YAML restore path accepted");


  check(
    !CalibrationRequestValidation::
      restore_path_valid(
        "relative.yaml"),
    "relative restore path rejected");


  check(
    !CalibrationRequestValidation::
      restore_path_valid(
        "/tmp/../etc/bad.yaml"),
    "restore parent traversal rejected");


  check(
    !CalibrationRequestValidation::
      restore_path_valid(
        "/tmp/backup.txt"),
    "non-YAML restore path rejected");


  const auto virtual_session =
    CalibrationRequestValidation::
      validate_start_session(
        StartCalibrationSessionRequestView{
          "VIRTUAL",
          "left_knee_joint"
        });


  check(
    virtual_session.accepted,
    "VIRTUAL start session accepted");


  const auto hardware_session =
    CalibrationRequestValidation::
      validate_start_session(
        StartCalibrationSessionRequestView{
          "HARDWARE",
          ""
        });


  check(
    hardware_session.accepted,
    "HARDWARE mode is syntactically accepted for later policy evaluation");


  const auto bad_mode =
    CalibrationRequestValidation::
      validate_start_session(
        StartCalibrationSessionRequestView{
          "AUTO",
          ""
        });


  check(
    !bad_mode.accepted,
    "unsupported session mode rejected");


  const auto wrist_session =
    CalibrationRequestValidation::
      validate_start_session(
        StartCalibrationSessionRequestView{
          "VIRTUAL",
          "right_wrist_yaw_joint"
        });


  check(
    !wrist_session.accepted,
    "state-only wrist session target rejected");


  const auto end_ok =
    CalibrationRequestValidation::
      validate_end_session(
        EndCalibrationSessionRequestView{
          "cal_session_001",
          true
        });


  check(
    end_ok.accepted,
    "valid end-session request accepted");


  auto map =
    base_apply(
      "MAP");

  map.bus_name_known =
    true;

  map.bus_name =
    "virtual_can0";

  map.motor_id_known =
    true;

  map.motor_id =
    4U;


  check(
    CalibrationRequestValidation::
      validate_apply_step(
        map).accepted,
    "valid MAP request accepted");


  auto map_missing_bus =
    map;

  map_missing_bus.bus_name_known =
    false;

  map_missing_bus.bus_name =
    "";


  check(
    !CalibrationRequestValidation::
      validate_apply_step(
        map_missing_bus).accepted,
    "MAP without known bus rejected");


  auto map_extra =
    map;

  map_extra.measured_motor_position_known =
    true;

  map_extra.measured_motor_position_rad =
    0.1;


  check(
    !CalibrationRequestValidation::
      validate_apply_step(
        map_extra).accepted,
    "MAP with forbidden endpoint payload rejected");


  auto direction =
    base_apply(
      "CALIBRATE_DIRECTION");

  direction.ros_reference_deltas =
    {0.01, 0.02, 0.03};

  direction.motor_position_deltas =
    {0.01, 0.02, 0.03};


  check(
    CalibrationRequestValidation::
      validate_apply_step(
        direction).accepted,
    "valid direction request accepted");


  auto direction_short =
    direction;

  direction_short.ros_reference_deltas =
    {0.01, 0.02};

  direction_short.motor_position_deltas =
    {0.01, 0.02};


  check(
    !CalibrationRequestValidation::
      validate_apply_step(
        direction_short).accepted,
    "direction request with fewer than 3 samples rejected");


  auto direction_mismatch =
    direction;

  direction_mismatch.motor_position_deltas =
    {0.01, 0.02};


  check(
    !CalibrationRequestValidation::
      validate_apply_step(
        direction_mismatch).accepted,
    "direction arrays with unequal lengths rejected");


  auto direction_nan =
    direction;

  direction_nan.motor_position_deltas[1] =
    std::numeric_limits<double>::
      quiet_NaN();


  check(
    !CalibrationRequestValidation::
      validate_apply_step(
        direction_nan).accepted,
    "non-finite direction sample rejected");


  auto zero =
    base_apply(
      "CALIBRATE_ZERO");

  zero.measured_motor_position_known =
    true;

  zero.measured_motor_position_rad =
    0.25;

  zero.desired_ros_reference_known =
    true;

  zero.desired_ros_reference_rad =
    0.0;


  check(
    CalibrationRequestValidation::
      validate_apply_step(
        zero).accepted,
    "valid zero-calibration request accepted");


  auto zero_missing_reference =
    zero;

  zero_missing_reference.
    desired_ros_reference_known =
      false;

  zero_missing_reference.
    desired_ros_reference_rad =
      0.0;


  check(
    !CalibrationRequestValidation::
      validate_apply_step(
        zero_missing_reference).accepted,
    "zero request missing desired ROS reference rejected");


  auto minimum =
    base_apply(
      "CAPTURE_MINIMUM_LIMIT");

  minimum.measured_motor_position_known =
    true;

  minimum.measured_motor_position_rad =
    -1.2;


  check(
    CalibrationRequestValidation::
      validate_apply_step(
        minimum).accepted,
    "valid minimum-limit capture request accepted");


  auto maximum =
    base_apply(
      "CAPTURE_MAXIMUM_LIMIT");

  maximum.measured_motor_position_known =
    true;

  maximum.measured_motor_position_rad =
    1.2;


  check(
    CalibrationRequestValidation::
      validate_apply_step(
        maximum).accepted,
    "valid maximum-limit capture request accepted");


  auto endpoint_nan =
    minimum;

  endpoint_nan.measured_motor_position_rad =
    std::numeric_limits<double>::
      infinity();


  check(
    !CalibrationRequestValidation::
      validate_apply_step(
        endpoint_nan).accepted,
    "non-finite endpoint rejected");


  auto margins =
    base_apply(
      "GENERATE_OPERATING_LIMITS");

  margins.lower_margin_known =
    true;

  margins.lower_margin_rad =
    0.05;

  margins.upper_margin_known =
    true;

  margins.upper_margin_rad =
    0.05;


  check(
    CalibrationRequestValidation::
      validate_apply_step(
        margins).accepted,
    "valid operating-limit margins accepted");


  auto negative_margin =
    margins;

  negative_margin.lower_margin_rad =
    -0.05;


  check(
    !CalibrationRequestValidation::
      validate_apply_step(
        negative_margin).accepted,
    "negative operating margin rejected");


  auto validate =
    base_apply(
      "VALIDATE");


  check(
    CalibrationRequestValidation::
      validate_apply_step(
        validate).accepted,
    "empty-payload VALIDATE request accepted");


  auto validate_extra =
    validate;

  validate_extra.lower_margin_known =
    true;

  validate_extra.lower_margin_rad =
    0.05;


  check(
    !CalibrationRequestValidation::
      validate_apply_step(
        validate_extra).accepted,
    "VALIDATE with extra payload rejected");


  auto unknown_operation =
    base_apply(
      "DO_SOMETHING");


  check(
    !CalibrationRequestValidation::
      validate_apply_step(
        unknown_operation).accepted,
    "unknown operation rejected");


  auto wrist_apply =
    base_apply(
      "VALIDATE",
      "left_wrist_yaw_joint");


  check(
    !CalibrationRequestValidation::
      validate_apply_step(
        wrist_apply).accepted,
    "state-only wrist apply-step rejected");


  auto inconsistent_flag =
    base_apply(
      "VALIDATE");

  inconsistent_flag.measured_motor_position_rad =
    0.5;


  check(
    !CalibrationRequestValidation::
      validate_apply_step(
        inconsistent_flag).accepted,
    "false known flag with non-default numeric payload rejected");


  check(
    CalibrationRequestValidation::
      validate_save(
        SaveCalibrationDatabaseRequestView{
          "cal_session_001"
        }).accepted,
    "valid save request accepted");


  check(
    CalibrationRequestValidation::
      validate_backup(
        CreateCalibrationBackupRequestView{
          "cal_session_001",
          "before_zero_update"
        }).accepted,
    "valid backup request accepted");


  check(
    !CalibrationRequestValidation::
      validate_backup(
        CreateCalibrationBackupRequestView{
          "cal_session_001",
          "bad label"
        }).accepted,
    "backup label with whitespace rejected");


  check(
    CalibrationRequestValidation::
      validate_restore(
        RestoreCalibrationBackupRequestView{
          "cal_session_001",
          "/tmp/humanoid_layer09_10_18/backups/backup.yaml",
          true
        }).accepted,
    "valid restore request accepted");


  check(
    !CalibrationRequestValidation::
      validate_restore(
        RestoreCalibrationBackupRequestView{
          "cal_session_001",
          "/tmp/humanoid_layer09_10_18/backups/backup.yaml",
          false
        }).accepted,
    "restore without rollback-point request rejected");


  check(
    CalibrationRequestValidation::
      validate_rollback(
        RollbackCalibrationDatabaseRequestView{
          "cal_session_001"
        }).accepted,
    "valid rollback request accepted");


  check(
    CalibrationRequestValidation::
      validate_reset_joint(
        ResetCalibrationJointRequestView{
          "cal_session_001",
          "right_knee_joint",
          true
        }).accepted,
    "confirmed reset request accepted");


  check(
    !CalibrationRequestValidation::
      validate_reset_joint(
        ResetCalibrationJointRequestView{
          "cal_session_001",
          "right_knee_joint",
          false
        }).accepted,
    "unconfirmed reset rejected");


  check(
    !CalibrationRequestValidation::
      validate_reset_joint(
        ResetCalibrationJointRequestView{
          "cal_session_001",
          "right_wrist_yaw_joint",
          true
        }).accepted,
    "state-only wrist reset rejected");


  std::size_t command_count =
    0U;

  for (const auto & entry :
    encos_driver::virtual_backend::
      kVirtualMotorManifest)
  {
    auto request =
      base_apply(
        "VALIDATE",
        entry.joint_name);

    if (
      CalibrationRequestValidation::
        validate_apply_step(
          request).accepted)
    {
      ++command_count;
    }
  }


  check(
    command_count == 23U,
    "all 23 command joints accepted by name-based target validation");


  std::cout
    << "============================================================\n";


  if (failures != 0)
  {
    std::cout
      << " LAYER 09-10.21 CALIBRATION REQUEST VALIDATION: FAIL\n"
      << " FAILURE_COUNT="
      << failures
      << '\n'
      << "============================================================\n";

    return 1;
  }


  std::cout
    << " LAYER 09-10.21 CALIBRATION REQUEST VALIDATION: PASS\n"
    << "============================================================\n";


  return 0;
}
