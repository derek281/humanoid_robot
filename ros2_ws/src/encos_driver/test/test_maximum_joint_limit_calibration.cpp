#include <cmath>
#include <cstddef>
#include <iostream>
#include <limits>
#include <string>

#include "encos_driver/calibration_record.hpp"
#include "encos_driver/generated_virtual_motor_manifest.hpp"
#include "encos_driver/maximum_joint_limit_calibration.hpp"
#include "encos_driver/virtual_dual_can_backend.hpp"

using encos_driver::calibration::CalibrationRecord;
using encos_driver::calibration::CalibrationState;
using encos_driver::calibration::MappingStatus;
using encos_driver::calibration::MaximumJointLimitCalibration;
using encos_driver::calibration::MaximumJointLimitConfig;
using encos_driver::calibration::MaximumJointLimitObservation;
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


CalibrationRecord make_min_calibrated(
  const std::string & joint_name,
  const std::string & bus_name,
  int motor_id,
  int direction_sign,
  double encoder_zero,
  double ros_zero,
  double mechanical_min)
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

  record.mechanical_min =
    mechanical_min;

  record.calibration_state =
    CalibrationState::
      MIN_LIMIT_CALIBRATED;

  record.verification_state =
    VerificationState::NOT_VERIFIED;

  return record;
}

}  // namespace


int main()
{
  std::cout
    << "============================================================\n"
    << " LAYER 09-10.13 — MAXIMUM JOINT-LIMIT CALIBRATION TEST\n"
    << "============================================================\n";


  VirtualDualCanBackend backend;

  MaximumJointLimitCalibration calibration(
    backend);


  check(
    near(
      calibration.config().minimum_range_rad,
      1.0e-6),
    "minimum allowed mechanical range = 1e-6 rad");


  check(
    calibration.joint_is_command_joint(
      "left_hip_pitch_joint"),
    "command joint recognized");


  check(
    !calibration.joint_is_command_joint(
      "left_wrist_yaw_joint"),
    "state-only wrist rejected as command joint");


  const auto plus_transform =
    MaximumJointLimitCalibration::
      motor_to_ros(
        1,
        1.25,
        -0.25);


  check(
    plus_transform.has_value() &&
    near(*plus_transform, 1.0),
    "+1 direction maximum transform correct");


  const auto minus_transform =
    MaximumJointLimitCalibration::
      motor_to_ros(
        -1,
        -0.60,
        0.40);


  check(
    minus_transform.has_value() &&
    near(*minus_transform, 1.0),
    "-1 direction maximum transform correct");


  const auto inverse =
    MaximumJointLimitCalibration::
      ros_to_motor(
        1,
        1.0,
        -0.25);


  check(
    inverse.has_value() &&
    near(*inverse, 1.25),
    "maximum-limit inverse transform correct");


  check(
    calibration.range_valid(
      -1.0,
      1.0),
    "valid min/max ordering accepted");


  check(
    !calibration.range_valid(
      1.0,
      1.0),
    "equal minimum and maximum rejected");


  check(
    !calibration.range_valid(
      1.0,
      -1.0),
    "reversed minimum and maximum rejected");


  check(
    !calibration.range_valid(
      0.0,
      0.5e-6),
    "range below minimum threshold rejected");


  CalibrationRecord plus_record =
    make_min_calibrated(
      "left_hip_pitch_joint",
      "virtual_can0",
      4,
      1,
      0.25,
      0.0,
      -1.0);


  const auto plus_result =
    calibration.calibrate(
      plus_record,
      MaximumJointLimitObservation{
        1.25
      });


  check(
    plus_result.accepted,
    "+1 maximum limit calibration accepted");


  check(
    plus_record.mechanical_max.has_value() &&
    near(
      *plus_record.mechanical_max,
      1.0),
    "+1 mechanical_max stored in ROS coordinates");


  check(
    plus_result.mechanical_range.has_value() &&
    near(
      *plus_result.mechanical_range,
      2.0),
    "+1 mechanical range returned");


  check(
    plus_record.calibration_state ==
      CalibrationState::
        MAX_LIMIT_CALIBRATED,
    "+1 record transitions to MAX_LIMIT_CALIBRATED");


  check(
    plus_record.mechanical_min.has_value() &&
    near(*plus_record.mechanical_min, -1.0),
    "mechanical_min remains unchanged");


  check(
    !plus_record.operating_min.has_value() &&
    !plus_record.operating_max.has_value(),
    "operating limits remain unknown");


  check(
    plus_record.verification_state ==
      VerificationState::NOT_VERIFIED,
    "maximum calibration does not claim verification");


  CalibrationRecord minus_record =
    make_min_calibrated(
      "right_hip_pitch_joint",
      "virtual_can1",
      4,
      -1,
      0.40,
      0.0,
      -0.80);


  const auto minus_result =
    calibration.calibrate(
      minus_record,
      MaximumJointLimitObservation{
        -0.60
      });


  check(
    minus_result.accepted,
    "-1 maximum limit calibration accepted");


  check(
    minus_record.mechanical_max.has_value() &&
    near(
      *minus_record.mechanical_max,
      1.0),
    "-1 mechanical_max stored correctly");


  check(
    minus_record.calibration_state ==
      CalibrationState::
        MAX_LIMIT_CALIBRATED,
    "-1 record transitions to MAX_LIMIT_CALIBRATED");


  CalibrationRecord equal_limit =
    make_min_calibrated(
      "left_knee_joint",
      "virtual_can0",
      7,
      1,
      0.0,
      0.0,
      0.5);


  const auto equal_result =
    calibration.calibrate(
      equal_limit,
      MaximumJointLimitObservation{
        0.5
      });


  check(
    !equal_result.accepted,
    "equal mechanical maximum rejected");


  check(
    !equal_limit.mechanical_max.has_value(),
    "equal maximum does not mutate record");


  check(
    equal_limit.calibration_state ==
      CalibrationState::
        MIN_LIMIT_CALIBRATED,
    "equal maximum preserves input state");


  CalibrationRecord reversed_limit =
    make_min_calibrated(
      "left_shoulder_pitch_joint",
      "virtual_can0",
      8,
      1,
      0.0,
      0.0,
      0.5);


  const auto reversed_result =
    calibration.calibrate(
      reversed_limit,
      MaximumJointLimitObservation{
        0.4
      });


  check(
    !reversed_result.accepted,
    "reversed mechanical maximum rejected");


  check(
    !reversed_limit.mechanical_max.has_value(),
    "reversed maximum does not mutate record");


  CalibrationRecord corrupted_zero =
    make_min_calibrated(
      "neck_pitch_joint",
      "virtual_can0",
      11,
      1,
      0.20,
      0.0,
      -0.5);

  corrupted_zero.zero_offset =
    0.30;


  const auto corrupted_result =
    calibration.calibrate(
      corrupted_zero,
      MaximumJointLimitObservation{
        1.0
      });


  check(
    !corrupted_result.accepted,
    "corrupted zero prerequisite rejected");


  check(
    !corrupted_zero.mechanical_max.has_value(),
    "corrupted zero does not write maximum");


  CalibrationRecord missing_min =
    make_min_calibrated(
      "neck_yaw_joint",
      "virtual_can0",
      12,
      1,
      0.0,
      0.0,
      -0.5);

  missing_min.mechanical_min.reset();


  const auto missing_min_result =
    calibration.calibrate(
      missing_min,
      MaximumJointLimitObservation{
        0.5
      });


  check(
    !missing_min_result.accepted,
    "missing mechanical_min rejected");


  CalibrationRecord bad_identity =
    make_min_calibrated(
      "left_hip_pitch_joint",
      "virtual_can0",
      5,
      1,
      0.0,
      0.0,
      -1.0);


  const auto bad_identity_result =
    calibration.calibrate(
      bad_identity,
      MaximumJointLimitObservation{
        1.0
      });


  check(
    !bad_identity_result.accepted,
    "incorrect mapped motor identity rejected");


  CalibrationRecord invalid_nan =
    make_min_calibrated(
      "right_knee_joint",
      "virtual_can1",
      7,
      1,
      0.0,
      0.0,
      -1.0);


  const auto nan_result =
    calibration.calibrate(
      invalid_nan,
      MaximumJointLimitObservation{
        std::numeric_limits<double>::
          quiet_NaN()
      });


  check(
    !nan_result.accepted,
    "non-finite maximum observation rejected");


  check(
    !invalid_nan.mechanical_max.has_value(),
    "non-finite maximum does not mutate record");


  CalibrationRecord wrist =
    make_min_calibrated(
      "left_wrist_yaw_joint",
      "virtual_can0",
      1,
      1,
      0.0,
      0.0,
      -1.0);


  const auto wrist_result =
    calibration.calibrate(
      wrist,
      MaximumJointLimitObservation{
        1.0
      });


  check(
    !wrist_result.accepted,
    "state-only wrist maximum calibration rejected");


  CalibrationRecord already_max =
    make_min_calibrated(
      "left_elbow_joint",
      "virtual_can0",
      3,
      1,
      0.0,
      0.0,
      -1.0);

  already_max.mechanical_max =
    1.0;

  already_max.calibration_state =
    CalibrationState::
      MAX_LIMIT_CALIBRATED;


  const auto already_max_result =
    calibration.calibrate(
      already_max,
      MaximumJointLimitObservation{
        1.1
      });


  check(
    !already_max_result.accepted,
    "already maximum-calibrated record rejected");


  VirtualDualCanBackend full_backend;

  MaximumJointLimitCalibration full_calibration(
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


    const double mechanical_min =
      -0.80 -
      0.01 *
      static_cast<double>(
        index);


    const double mechanical_max =
      0.80 +
      0.01 *
      static_cast<double>(
        index);


    CalibrationRecord record =
      make_min_calibrated(
        entry.joint_name,
        entry.bus_name,
        static_cast<int>(
          entry.motor_id),
        direction,
        encoder_zero,
        ros_zero,
        mechanical_min);


    const double motor_observation =
      static_cast<double>(
        direction) *
      (
        mechanical_max -
        *record.zero_offset
      );


    const auto result =
      full_calibration.calibrate(
        record,
        MaximumJointLimitObservation{
          motor_observation
        });


    if (
      result.accepted &&
      record.mechanical_min.has_value() &&
      record.mechanical_max.has_value() &&
      near(
        *record.mechanical_min,
        mechanical_min) &&
      near(
        *record.mechanical_max,
        mechanical_max) &&
      *record.mechanical_max >
        *record.mechanical_min &&
      !record.operating_min.has_value() &&
      !record.operating_max.has_value() &&
      record.calibration_state ==
        CalibrationState::
          MAX_LIMIT_CALIBRATED &&
      record.verification_state ==
        VerificationState::
          NOT_VERIFIED)
    {
      ++full_pass_count;
    }
    else
    {
      std::cout
        << "FAIL: full 23-joint maximum calibration rejected for "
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
    "all 23 virtual command joints reach MAX_LIMIT_CALIBRATED");


  std::cout
    << "============================================================\n";


  if (failures != 0)
  {
    std::cout
      << " LAYER 09-10.13 MAXIMUM JOINT-LIMIT CALIBRATION: FAIL\n"
      << " FAILURE_COUNT="
      << failures
      << '\n'
      << "============================================================\n";

    return 1;
  }


  std::cout
    << " LAYER 09-10.13 MAXIMUM JOINT-LIMIT CALIBRATION: PASS\n"
    << "============================================================\n";


  return 0;
}
