#include <cmath>
#include <iostream>
#include <string>

#include "encos_driver/calibration_request_validation.hpp"
#include "encos_driver/virtual_joint_by_joint_calibration_workflow.hpp"

using encos_driver::calibration::
  ApplyCalibrationStepRequestView;

using encos_driver::calibration::
  CalibrationState;

using encos_driver::calibration::
  ValidationState;

using encos_driver::calibration::
  VerificationState;

using encos_driver::calibration::
  VirtualJointByJointCalibrationWorkflow;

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

bool near(
  double lhs,
  double rhs,
  double tolerance = 1.0e-12)
{
  return
    std::abs(
      lhs - rhs) <=
    tolerance;
}

ApplyCalibrationStepRequestView
base_request(
  const std::string & operation)
{
  ApplyCalibrationStepRequestView request;

  request.session_id =
    "cal_session_layer09_10_31";

  request.operation =
    operation;

  request.joint_name =
    "left_knee_joint";

  return request;
}

}  // namespace


int main()
{
  std::cout
    << "============================================================\n"
    << " LAYER 09-10.31 — PURE VIRTUAL JOINT WORKFLOW TEST\n"
    << "============================================================\n";


  VirtualJointByJointCalibrationWorkflow
    workflow;


  check(
    workflow.record_count() == 23U,
    "workflow owns exactly 23 command-joint records");


  check(
    workflow.record(
      "left_wrist_yaw_joint") == nullptr,
    "left wrist yaw excluded");


  check(
    workflow.record(
      "right_wrist_yaw_joint") == nullptr,
    "right wrist yaw excluded");


  {
    auto request =
      base_request(
        "CALIBRATE_DIRECTION");

    request.ros_reference_deltas =
      {0.05, 0.04, -0.05};

    request.motor_position_deltas =
      {0.04, 0.03, -0.04};

    const auto result =
      workflow.apply(
        request);

    check(
      !result.accepted,
      "out-of-order direction rejected");

    check(
      result.current_state ==
        "NOT_MAPPED",
      "out-of-order rejection preserves NOT_MAPPED");
  }


  {
    auto request =
      base_request(
        "MAP");

    request.bus_name_known =
      true;

    request.bus_name =
      "virtual_can0";

    request.motor_id_known =
      true;

    request.motor_id =
      7U;

    const auto result =
      workflow.apply(
        request);

    check(
      result.accepted,
      "MAP accepted");

    check(
      result.previous_state ==
        "NOT_MAPPED" &&
      result.current_state ==
        "MAPPED",
      "MAP transition NOT_MAPPED -> MAPPED");
  }


  {
    auto request =
      base_request(
        "CALIBRATE_DIRECTION");

    request.ros_reference_deltas =
      {0.05, 0.04, -0.05};

    request.motor_position_deltas =
      {0.04, 0.03, -0.04};

    const auto result =
      workflow.apply(
        request);

    check(
      result.accepted,
      "CALIBRATE_DIRECTION accepted");

    check(
      result.current_state ==
        "DIRECTION_CALIBRATED",
      "state = DIRECTION_CALIBRATED");

    check(
      result.record.direction_sign.has_value() &&
      *result.record.direction_sign == 1,
      "direction_sign = +1");
  }


  {
    auto request =
      base_request(
        "CALIBRATE_ZERO");

    request.measured_motor_position_known =
      true;

    request.measured_motor_position_rad =
      0.25;

    request.desired_ros_reference_known =
      true;

    request.desired_ros_reference_rad =
      0.0;

    const auto result =
      workflow.apply(
        request);

    check(
      result.accepted,
      "CALIBRATE_ZERO accepted");

    check(
      result.current_state ==
        "ZERO_CALIBRATED",
      "state = ZERO_CALIBRATED");

    check(
      result.record.zero_offset.has_value() &&
      near(
        *result.record.zero_offset,
        -0.25),
      "zero_offset = -0.25 rad");
  }


  {
    auto request =
      base_request(
        "CAPTURE_MINIMUM_LIMIT");

    request.measured_motor_position_known =
      true;

    request.measured_motor_position_rad =
      -0.75;

    const auto result =
      workflow.apply(
        request);

    check(
      result.accepted,
      "CAPTURE_MINIMUM_LIMIT accepted");

    check(
      result.current_state ==
        "MIN_LIMIT_CALIBRATED",
      "state = MIN_LIMIT_CALIBRATED");

    check(
      result.record.mechanical_min.has_value() &&
      near(
        *result.record.mechanical_min,
        -1.0),
      "mechanical_min = -1.0 rad");
  }


  {
    auto request =
      base_request(
        "CAPTURE_MAXIMUM_LIMIT");

    request.measured_motor_position_known =
      true;

    request.measured_motor_position_rad =
      1.25;

    const auto result =
      workflow.apply(
        request);

    check(
      result.accepted,
      "CAPTURE_MAXIMUM_LIMIT accepted");

    check(
      result.current_state ==
        "MAX_LIMIT_CALIBRATED",
      "state = MAX_LIMIT_CALIBRATED");

    check(
      result.record.mechanical_max.has_value() &&
      near(
        *result.record.mechanical_max,
        1.0),
      "mechanical_max = 1.0 rad");
  }


  {
    auto request =
      base_request(
        "GENERATE_OPERATING_LIMITS");

    request.lower_margin_known =
      true;

    request.lower_margin_rad =
      0.05;

    request.upper_margin_known =
      true;

    request.upper_margin_rad =
      0.05;

    const auto result =
      workflow.apply(
        request);

    check(
      result.accepted,
      "GENERATE_OPERATING_LIMITS accepted");

    check(
      result.current_state ==
        "VALIDATED",
      "state = VALIDATED");

    check(
      result.record.validation_state ==
        ValidationState::VALID,
      "validation_state = VALID");

    check(
      result.record.operating_min.has_value() &&
      near(
        *result.record.operating_min,
        -0.95),
      "operating_min = -0.95 rad");

    check(
      result.record.operating_max.has_value() &&
      near(
        *result.record.operating_max,
        0.95),
      "operating_max = 0.95 rad");
  }


  {
    auto request =
      base_request(
        "VALIDATE");

    const auto result =
      workflow.apply(
        request);

    check(
      result.accepted,
      "final virtual verification accepted");

    check(
      result.previous_state ==
        "VALIDATED" &&
      result.current_state ==
        "VERIFIED",
      "VALIDATED -> VERIFIED");

    check(
      result.record.calibration_state ==
        CalibrationState::VERIFIED,
      "calibration_state = VERIFIED");

    check(
      result.record.validation_state ==
        ValidationState::VALID,
      "validation_state remains VALID");

    check(
      result.record.verification_state ==
        VerificationState::VIRTUAL_VERIFIED,
      "verification_state = VIRTUAL_VERIFIED");

    check(
      !VirtualJointByJointCalibrationWorkflow::
        hardware_verified(
          result.record),
      "virtual verification does not claim hardware verification");
  }


  {
    auto request =
      base_request(
        "VALIDATE");

    const auto result =
      workflow.apply(
        request);

    check(
      !result.accepted,
      "duplicate final verification rejected");

    check(
      result.current_state ==
        "VERIFIED",
      "duplicate rejection preserves VERIFIED");
  }


  std::cout
    << "============================================================\n";

  if (failures != 0)
  {
    std::cout
      << " LAYER 09-10.31 PURE VIRTUAL JOINT WORKFLOW: FAIL\n"
      << " FAILURE_COUNT="
      << failures
      << '\n'
      << "============================================================\n";

    return 1;
  }

  std::cout
    << " LAYER 09-10.31 PURE VIRTUAL JOINT WORKFLOW: PASS\n"
    << "============================================================\n";

  return 0;
}
