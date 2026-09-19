#include <cmath>
#include <cstddef>
#include <iostream>
#include <limits>
#include <string>

#include "encos_driver/calibration_record.hpp"
#include "encos_driver/generated_virtual_motor_manifest.hpp"
#include "encos_driver/minimum_joint_limit_calibration.hpp"
#include "encos_driver/virtual_dual_can_backend.hpp"

using encos_driver::calibration::CalibrationRecord;
using encos_driver::calibration::CalibrationState;
using encos_driver::calibration::MappingStatus;
using encos_driver::calibration::MinimumJointLimitCalibration;
using encos_driver::calibration::MinimumJointLimitObservation;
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


CalibrationRecord make_zero_calibrated(
  const std::string & joint_name,
  const std::string & bus_name,
  int motor_id,
  int direction_sign,
  double encoder_zero,
  double ros_zero)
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

  record.encoder_zero =
    encoder_zero;

  record.ros_zero =
    ros_zero;

  record.zero_offset =
    ros_zero -
    static_cast<double>(
      direction_sign) *
    encoder_zero;

  record.calibration_state =
    CalibrationState::
      ZERO_CALIBRATED;

  record.verification_state =
    VerificationState::NOT_VERIFIED;

  return record;
}

}  // namespace


int main()
{
  std::cout
    << "============================================================\n"
    << " LAYER 09-10.12 — MINIMUM JOINT-LIMIT CALIBRATION TEST\n"
    << "============================================================\n";


  VirtualDualCanBackend backend;

  MinimumJointLimitCalibration calibration(
    backend);


  check(
    calibration.joint_is_command_joint(
      "left_hip_pitch_joint"),
    "command joint recognized");


  check(
    !calibration.joint_is_command_joint(
      "left_wrist_yaw_joint"),
    "state-only wrist rejected as command joint");


  const auto plus_transform =
    MinimumJointLimitCalibration::
      motor_to_ros(
        1,
        -0.75,
        -0.25);


  check(
    plus_transform.has_value() &&
    near(*plus_transform, -1.0),
    "+1 direction minimum transform correct");


  const auto minus_transform =
    MinimumJointLimitCalibration::
      motor_to_ros(
        -1,
        1.20,
        0.40);


  check(
    minus_transform.has_value() &&
    near(*minus_transform, -0.80),
    "-1 direction minimum transform correct");


  const auto inverse =
    MinimumJointLimitCalibration::
      ros_to_motor(
        1,
        -1.0,
        -0.25);


  check(
    inverse.has_value() &&
    near(*inverse, -0.75),
    "minimum-limit inverse transform correct");


  check(
    !MinimumJointLimitCalibration::
      motor_to_ros(
        0,
        0.0,
        0.0).has_value(),
    "invalid direction rejected");


  check(
    !MinimumJointLimitCalibration::
      motor_to_ros(
        1,
        std::numeric_limits<double>::
          quiet_NaN(),
        0.0).has_value(),
    "NaN motor position rejected");


  CalibrationRecord plus_record =
    make_zero_calibrated(
      "left_hip_pitch_joint",
      "virtual_can0",
      4,
      1,
      0.25,
      0.0);


  check(
    MinimumJointLimitCalibration::
      zero_contract_valid(
        plus_record),
    "valid +1 zero prerequisite accepted");


  const auto plus_result =
    calibration.calibrate(
      plus_record,
      MinimumJointLimitObservation{
        -0.75
      });


  check(
    plus_result.accepted,
    "+1 minimum limit calibration accepted");


  check(
    plus_record.mechanical_min.has_value() &&
    near(
      *plus_record.mechanical_min,
      -1.0),
    "+1 mechanical_min stored in ROS coordinates");


  check(
    plus_record.calibration_state ==
      CalibrationState::
        MIN_LIMIT_CALIBRATED,
    "+1 record transitions to MIN_LIMIT_CALIBRATED");


  check(
    plus_record.direction_sign.has_value() &&
    *plus_record.direction_sign == 1,
    "direction remains unchanged");


  check(
    plus_record.encoder_zero.has_value() &&
    near(*plus_record.encoder_zero, 0.25),
    "encoder_zero remains unchanged");


  check(
    plus_record.ros_zero.has_value() &&
    near(*plus_record.ros_zero, 0.0),
    "ros_zero remains unchanged");


  check(
    plus_record.zero_offset.has_value() &&
    near(*plus_record.zero_offset, -0.25),
    "zero_offset remains unchanged");


  check(
    !plus_record.mechanical_max.has_value(),
    "mechanical_max remains unknown");


  check(
    !plus_record.operating_min.has_value() &&
    !plus_record.operating_max.has_value(),
    "operating limits remain unknown");


  check(
    plus_record.verification_state ==
      VerificationState::NOT_VERIFIED,
    "minimum calibration does not claim verification");


  CalibrationRecord minus_record =
    make_zero_calibrated(
      "right_hip_pitch_joint",
      "virtual_can1",
      4,
      -1,
      0.40,
      0.0);


  const auto minus_result =
    calibration.calibrate(
      minus_record,
      MinimumJointLimitObservation{
        1.20
      });


  check(
    minus_result.accepted,
    "-1 minimum limit calibration accepted");


  check(
    minus_record.mechanical_min.has_value() &&
    near(
      *minus_record.mechanical_min,
      -0.80),
    "-1 mechanical_min stored correctly");


  check(
    minus_record.calibration_state ==
      CalibrationState::
        MIN_LIMIT_CALIBRATED,
    "-1 record transitions to MIN_LIMIT_CALIBRATED");


  CalibrationRecord nonzero_ros =
    make_zero_calibrated(
      "left_knee_joint",
      "virtual_can0",
      7,
      1,
      0.30,
      0.10);


  const auto nonzero_result =
    calibration.calibrate(
      nonzero_ros,
      MinimumJointLimitObservation{
        -0.40
      });


  check(
    nonzero_result.accepted,
    "non-zero ROS reference minimum calibration accepted");


  check(
    nonzero_ros.mechanical_min.has_value() &&
    near(
      *nonzero_ros.mechanical_min,
      -0.60),
    "non-zero ROS reference minimum converted correctly");


  CalibrationRecord corrupted_zero =
    make_zero_calibrated(
      "neck_pitch_joint",
      "virtual_can0",
      11,
      1,
      0.20,
      0.0);

  corrupted_zero.zero_offset =
    0.50;


  check(
    !MinimumJointLimitCalibration::
      zero_contract_valid(
        corrupted_zero),
    "corrupted zero prerequisite detected");


  const auto corrupted_result =
    calibration.calibrate(
      corrupted_zero,
      MinimumJointLimitObservation{
        -0.50
      });


  check(
    !corrupted_result.accepted,
    "corrupted zero prerequisite rejected");


  check(
    !corrupted_zero.mechanical_min.has_value(),
    "corrupted prerequisite does not write minimum");


  check(
    corrupted_zero.calibration_state ==
      CalibrationState::
        ZERO_CALIBRATED,
    "corrupted prerequisite preserves state");


  CalibrationRecord bad_identity =
    make_zero_calibrated(
      "left_hip_pitch_joint",
      "virtual_can0",
      5,
      1,
      0.0,
      0.0);


  const auto bad_identity_result =
    calibration.calibrate(
      bad_identity,
      MinimumJointLimitObservation{
        -0.50
      });


  check(
    !bad_identity_result.accepted,
    "incorrect mapped motor identity rejected");


  check(
    !bad_identity.mechanical_min.has_value(),
    "bad motor identity does not write minimum");


  CalibrationRecord invalid_nan =
    make_zero_calibrated(
      "right_knee_joint",
      "virtual_can1",
      7,
      1,
      0.0,
      0.0);


  const auto nan_result =
    calibration.calibrate(
      invalid_nan,
      MinimumJointLimitObservation{
        std::numeric_limits<double>::
          quiet_NaN()
      });


  check(
    !nan_result.accepted,
    "non-finite minimum observation rejected");


  check(
    !invalid_nan.mechanical_min.has_value(),
    "non-finite minimum does not mutate record");


  CalibrationRecord wrist =
    make_zero_calibrated(
      "left_wrist_yaw_joint",
      "virtual_can0",
      1,
      1,
      0.0,
      0.0);


  const auto wrist_result =
    calibration.calibrate(
      wrist,
      MinimumJointLimitObservation{
        -0.25
      });


  check(
    !wrist_result.accepted,
    "state-only wrist minimum calibration rejected");


  CalibrationRecord wrong_state =
    make_zero_calibrated(
      "left_elbow_joint",
      "virtual_can0",
      3,
      1,
      0.0,
      0.0);

  wrong_state.calibration_state =
    CalibrationState::
      MIN_LIMIT_CALIBRATED;

  wrong_state.mechanical_min =
    -0.5;


  const auto wrong_state_result =
    calibration.calibrate(
      wrong_state,
      MinimumJointLimitObservation{
        -0.6
      });


  check(
    !wrong_state_result.accepted,
    "already minimum-calibrated record rejected");


  CalibrationRecord premature_max =
    make_zero_calibrated(
      "neck_yaw_joint",
      "virtual_can0",
      12,
      1,
      0.0,
      0.0);

  premature_max.mechanical_max =
    1.0;


  const auto premature_max_result =
    calibration.calibrate(
      premature_max,
      MinimumJointLimitObservation{
        -1.0
      });


  check(
    !premature_max_result.accepted,
    "premature mechanical_max rejected in minimum layer");


  VirtualDualCanBackend full_backend;

  MinimumJointLimitCalibration full_calibration(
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
      0.02 *
      static_cast<double>(
        index + 1U);


    const double ros_zero =
      0.0;


    CalibrationRecord record =
      make_zero_calibrated(
        entry.joint_name,
        entry.bus_name,
        static_cast<int>(
          entry.motor_id),
        direction,
        encoder_zero,
        ros_zero);


    const double expected_min =
      -0.50 -
      0.01 *
      static_cast<double>(
        index);


    const double motor_observation =
      static_cast<double>(
        direction) *
      (
        expected_min -
        *record.zero_offset
      );


    const auto result =
      full_calibration.calibrate(
        record,
        MinimumJointLimitObservation{
          motor_observation
        });


    if (
      result.accepted &&
      record.mechanical_min.has_value() &&
      near(
        *record.mechanical_min,
        expected_min) &&
      !record.mechanical_max.has_value() &&
      record.calibration_state ==
        CalibrationState::
          MIN_LIMIT_CALIBRATED &&
      record.verification_state ==
        VerificationState::
          NOT_VERIFIED)
    {
      ++full_pass_count;
    }
    else
    {
      std::cout
        << "FAIL: full 23-joint minimum calibration rejected for "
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
    "all 23 virtual command joints reach MIN_LIMIT_CALIBRATED");


  std::cout
    << "============================================================\n";


  if (failures != 0)
  {
    std::cout
      << " LAYER 09-10.12 MINIMUM JOINT-LIMIT CALIBRATION: FAIL\n"
      << " FAILURE_COUNT="
      << failures
      << '\n'
      << "============================================================\n";

    return 1;
  }


  std::cout
    << " LAYER 09-10.12 MINIMUM JOINT-LIMIT CALIBRATION: PASS\n"
    << "============================================================\n";


  return 0;
}
