#include <cmath>
#include <cstddef>
#include <iostream>
#include <limits>
#include <string>

#include "encos_driver/calibration_record.hpp"
#include "encos_driver/generated_virtual_motor_manifest.hpp"
#include "encos_driver/mechanical_zero_calibration.hpp"
#include "encos_driver/virtual_dual_can_backend.hpp"

using encos_driver::calibration::CalibrationRecord;
using encos_driver::calibration::CalibrationState;
using encos_driver::calibration::MappingStatus;
using encos_driver::calibration::MechanicalZeroCalibration;
using encos_driver::calibration::MechanicalZeroObservation;
using encos_driver::calibration::VerificationState;
using encos_driver::virtual_backend::VirtualDualCanBackend;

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


CalibrationRecord make_direction_calibrated(
  const std::string & joint_name,
  const std::string & bus_name,
  int motor_id,
  int direction_sign)
{
  CalibrationRecord record;

  record.joint_name =
    joint_name;

  record.bus_name =
    bus_name;

  record.motor_id =
    motor_id;

  record.mapping_status =
    MappingStatus::MAPPED;

  record.direction_sign =
    direction_sign;

  record.calibration_state =
    CalibrationState::
      DIRECTION_CALIBRATED;

  record.verification_state =
    VerificationState::NOT_VERIFIED;

  return record;
}

}  // namespace


int main()
{
  std::cout
    << "============================================================\n"
    << " LAYER 09-10.11 — MECHANICAL ZERO CALIBRATION TEST\n"
    << "============================================================\n";


  VirtualDualCanBackend backend;

  MechanicalZeroCalibration calibration(
    backend);


  check(
    calibration.joint_is_command_joint(
      "left_hip_pitch_joint"),
    "command joint recognized");


  check(
    !calibration.joint_is_command_joint(
      "left_wrist_yaw_joint"),
    "state-only wrist rejected as command joint");


  const auto offset_plus =
    MechanicalZeroCalibration::
      calculate_zero_offset(
        1,
        0.25,
        0.0);


  check(
    offset_plus.has_value() &&
    near(*offset_plus, -0.25),
    "+1 direction zero offset equation correct");


  const auto offset_minus =
    MechanicalZeroCalibration::
      calculate_zero_offset(
        -1,
        0.25,
        0.0);


  check(
    offset_minus.has_value() &&
    near(*offset_minus, +0.25),
    "-1 direction zero offset equation correct");


  const auto offset_nonzero_ros =
    MechanicalZeroCalibration::
      calculate_zero_offset(
        1,
        0.20,
        0.10);


  check(
    offset_nonzero_ros.has_value() &&
    near(*offset_nonzero_ros, -0.10),
    "non-zero ROS reference offset equation correct");


  const auto ros_transform =
    MechanicalZeroCalibration::
      transform_motor_to_ros(
        1,
        0.25,
        -0.25);


  check(
    ros_transform.has_value() &&
    near(*ros_transform, 0.0),
    "motor-to-ROS transform reproduces zero");


  const auto motor_inverse =
    MechanicalZeroCalibration::
      transform_ros_to_motor(
        1,
        0.0,
        -0.25);


  check(
    motor_inverse.has_value() &&
    near(*motor_inverse, 0.25),
    "ROS-to-motor inverse reproduces encoder zero");


  check(
    !MechanicalZeroCalibration::
      calculate_zero_offset(
        0,
        0.25,
        0.0).has_value(),
    "invalid direction sign rejected");


  check(
    !MechanicalZeroCalibration::
      calculate_zero_offset(
        1,
        std::numeric_limits<double>::
          quiet_NaN(),
        0.0).has_value(),
    "NaN encoder zero rejected");


  CalibrationRecord plus_record =
    make_direction_calibrated(
      "left_hip_pitch_joint",
      "virtual_can0",
      4,
      1);


  const auto plus_result =
    calibration.calibrate(
      plus_record,
      MechanicalZeroObservation{
        0.25,
        0.0
      });


  check(
    plus_result.accepted,
    "+1 mechanical zero calibration accepted");


  check(
    plus_record.encoder_zero.has_value() &&
    near(*plus_record.encoder_zero, 0.25),
    "+1 encoder_zero stored");


  check(
    plus_record.ros_zero.has_value() &&
    near(*plus_record.ros_zero, 0.0),
    "+1 ros_zero stored");


  check(
    plus_record.zero_offset.has_value() &&
    near(*plus_record.zero_offset, -0.25),
    "+1 zero_offset stored");


  check(
    plus_record.direction_sign.has_value() &&
    *plus_record.direction_sign == 1,
    "+1 direction remains unchanged");


  check(
    plus_record.calibration_state ==
      CalibrationState::
        ZERO_CALIBRATED,
    "+1 record transitions to ZERO_CALIBRATED");


  check(
    plus_record.mapping_status ==
      MappingStatus::MAPPED,
    "mapping remains MAPPED");


  check(
    !plus_record.mechanical_min.has_value() &&
    !plus_record.mechanical_max.has_value(),
    "mechanical limits remain unknown");


  check(
    !plus_record.operating_min.has_value() &&
    !plus_record.operating_max.has_value(),
    "operating limits remain unknown");


  check(
    plus_record.verification_state ==
      VerificationState::NOT_VERIFIED,
    "zero calibration does not claim verification");


  CalibrationRecord minus_record =
    make_direction_calibrated(
      "right_hip_pitch_joint",
      "virtual_can1",
      4,
      -1);


  const auto minus_result =
    calibration.calibrate(
      minus_record,
      MechanicalZeroObservation{
        0.40,
        0.0
      });


  check(
    minus_result.accepted,
    "-1 mechanical zero calibration accepted");


  check(
    minus_record.zero_offset.has_value() &&
    near(*minus_record.zero_offset, 0.40),
    "-1 zero_offset stored correctly");


  check(
    minus_record.calibration_state ==
      CalibrationState::
        ZERO_CALIBRATED,
    "-1 record transitions to ZERO_CALIBRATED");


  CalibrationRecord nonzero_reference =
    make_direction_calibrated(
      "left_knee_joint",
      "virtual_can0",
      7,
      1);


  const auto nonzero_result =
    calibration.calibrate(
      nonzero_reference,
      MechanicalZeroObservation{
        0.30,
        -0.15
      });


  check(
    nonzero_result.accepted,
    "non-zero ROS mechanical reference accepted");


  check(
    nonzero_reference.zero_offset.has_value() &&
    near(
      *nonzero_reference.zero_offset,
      -0.45),
    "non-zero ROS reference produces correct offset");


  CalibrationRecord bad_identity =
    make_direction_calibrated(
      "left_hip_pitch_joint",
      "virtual_can0",
      5,
      1);


  const auto bad_identity_result =
    calibration.calibrate(
      bad_identity,
      MechanicalZeroObservation{
        0.25,
        0.0
      });


  check(
    !bad_identity_result.accepted,
    "incorrect mapped motor identity rejected");


  check(
    !bad_identity.encoder_zero.has_value() &&
    !bad_identity.ros_zero.has_value() &&
    !bad_identity.zero_offset.has_value(),
    "bad identity does not mutate zero fields");


  check(
    bad_identity.calibration_state ==
      CalibrationState::
        DIRECTION_CALIBRATED,
    "bad identity preserves input state");


  CalibrationRecord missing_direction =
    make_direction_calibrated(
      "neck_pitch_joint",
      "virtual_can0",
      11,
      1);

  missing_direction.direction_sign.reset();


  const auto missing_direction_result =
    calibration.calibrate(
      missing_direction,
      MechanicalZeroObservation{
        0.10,
        0.0
      });


  check(
    !missing_direction_result.accepted,
    "missing direction rejected");


  check(
    missing_direction.calibration_state ==
      CalibrationState::
        DIRECTION_CALIBRATED,
    "missing direction preserves state");


  CalibrationRecord invalid_direction =
    make_direction_calibrated(
      "neck_yaw_joint",
      "virtual_can0",
      12,
      1);

  invalid_direction.direction_sign =
    2;


  const auto invalid_direction_result =
    calibration.calibrate(
      invalid_direction,
      MechanicalZeroObservation{
        0.10,
        0.0
      });


  check(
    !invalid_direction_result.accepted,
    "direction sign outside {-1,+1} rejected");


  CalibrationRecord invalid_nan =
    make_direction_calibrated(
      "right_knee_joint",
      "virtual_can1",
      7,
      1);


  const auto nan_result =
    calibration.calibrate(
      invalid_nan,
      MechanicalZeroObservation{
        std::numeric_limits<double>::
          quiet_NaN(),
        0.0
      });


  check(
    !nan_result.accepted,
    "non-finite motor zero observation rejected");


  check(
    !invalid_nan.encoder_zero.has_value() &&
    !invalid_nan.zero_offset.has_value(),
    "non-finite observation does not mutate record");


  CalibrationRecord wrist =
    make_direction_calibrated(
      "left_wrist_yaw_joint",
      "virtual_can0",
      1,
      1);


  const auto wrist_result =
    calibration.calibrate(
      wrist,
      MechanicalZeroObservation{
        0.0,
        0.0
      });


  check(
    !wrist_result.accepted,
    "state-only wrist zero calibration rejected");


  CalibrationRecord already_zero =
    make_direction_calibrated(
      "left_elbow_joint",
      "virtual_can0",
      3,
      1);

  already_zero.encoder_zero =
    0.0;

  already_zero.ros_zero =
    0.0;

  already_zero.zero_offset =
    0.0;

  already_zero.calibration_state =
    CalibrationState::
      ZERO_CALIBRATED;


  const auto already_zero_result =
    calibration.calibrate(
      already_zero,
      MechanicalZeroObservation{
        0.0,
        0.0
      });


  check(
    !already_zero_result.accepted,
    "already-zero-calibrated record rejected");


  VirtualDualCanBackend full_backend;

  MechanicalZeroCalibration full_calibration(
    full_backend);


  std::size_t full_pass_count =
    0U;


  std::size_t index =
    0U;


  for (const auto & entry :
    encos_driver::virtual_backend::
      kVirtualMotorManifest)
  {
    const int direction =
      (index % 2U == 0U) ?
      1 :
      -1;


    const double encoder_zero =
      0.01 *
      static_cast<double>(
        index + 1U);


    CalibrationRecord record =
      make_direction_calibrated(
        entry.joint_name,
        entry.bus_name,
        static_cast<int>(
          entry.motor_id),
        direction);


    const auto result =
      full_calibration.calibrate(
        record,
        MechanicalZeroObservation{
          encoder_zero,
          0.0
        });


    const double expected_offset =
      -static_cast<double>(
        direction) *
      encoder_zero;


    if (
      result.accepted &&
      record.encoder_zero.has_value() &&
      record.ros_zero.has_value() &&
      record.zero_offset.has_value() &&
      near(
        *record.encoder_zero,
        encoder_zero) &&
      near(
        *record.ros_zero,
        0.0) &&
      near(
        *record.zero_offset,
        expected_offset) &&
      record.calibration_state ==
        CalibrationState::
          ZERO_CALIBRATED &&
      record.verification_state ==
        VerificationState::
          NOT_VERIFIED)
    {
      ++full_pass_count;
    }
    else
    {
      std::cout
        << "FAIL: full 23-joint zero calibration rejected for "
        << entry.joint_name
        << ": "
        << result.reason
        << '\n';

      ++failures;
    }


    ++index;
  }


  check(
    full_pass_count == 23U,
    "all 23 virtual command joints reach ZERO_CALIBRATED");


  std::cout
    << "============================================================\n";


  if (failures != 0)
  {
    std::cout
      << " LAYER 09-10.11 MECHANICAL ZERO CALIBRATION: FAIL\n"
      << " FAILURE_COUNT="
      << failures
      << '\n'
      << "============================================================\n";

    return 1;
  }


  std::cout
    << " LAYER 09-10.11 MECHANICAL ZERO CALIBRATION: PASS\n"
    << "============================================================\n";


  return 0;
}
