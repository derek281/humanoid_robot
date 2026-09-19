#include <cmath>
#include <cstddef>
#include <iostream>
#include <limits>
#include <string>
#include <vector>

#include "encos_driver/calibration_record.hpp"
#include "encos_driver/direction_calibration.hpp"
#include "encos_driver/generated_virtual_motor_manifest.hpp"
#include "encos_driver/virtual_dual_can_backend.hpp"

using encos_driver::calibration::CalibrationRecord;
using encos_driver::calibration::CalibrationState;
using encos_driver::calibration::DirectionCalibration;
using encos_driver::calibration::DirectionCalibrationSample;
using encos_driver::calibration::MappingStatus;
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


CalibrationRecord make_mapped(
  const std::string & joint_name,
  const std::string & bus_name,
  int motor_id)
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

  record.calibration_state =
    CalibrationState::MAPPED;

  record.verification_state =
    VerificationState::NOT_VERIFIED;

  return record;
}


std::vector<DirectionCalibrationSample>
positive_samples()
{
  return {
    {+0.050, +0.049},
    {-0.040, -0.041},
    {+0.030, +0.031},
  };
}


std::vector<DirectionCalibrationSample>
negative_samples()
{
  return {
    {+0.050, -0.049},
    {-0.040, +0.041},
    {+0.030, -0.031},
  };
}

}  // namespace


int main()
{
  std::cout
    << "============================================================\n"
    << " LAYER 09-10.10 — DIRECTION CALIBRATION TEST\n"
    << "============================================================\n";


  VirtualDualCanBackend backend;

  DirectionCalibration calibration(
    backend);


  check(
    calibration.config().
      minimum_sample_count == 3U,
    "minimum sample count = 3");


  check(
    calibration.joint_is_command_joint(
      "left_hip_pitch_joint"),
    "command joint recognized");


  check(
    !calibration.joint_is_command_joint(
      "left_wrist_yaw_joint"),
    "state-only wrist rejected as command joint");


  DirectionCalibrationSample same_sign{
    +0.050,
    +0.040
  };


  const auto plus =
    calibration.infer_sample_sign(
      same_sign);


  check(
    plus.has_value() &&
    *plus == 1,
    "same-sign displacement infers +1");


  DirectionCalibrationSample opposite_sign{
    +0.050,
    -0.040
  };


  const auto minus =
    calibration.infer_sample_sign(
      opposite_sign);


  check(
    minus.has_value() &&
    *minus == -1,
    "opposite-sign displacement infers -1");


  DirectionCalibrationSample reverse_both{
    -0.050,
    -0.040
  };


  const auto reverse_plus =
    calibration.infer_sample_sign(
      reverse_both);


  check(
    reverse_plus.has_value() &&
    *reverse_plus == 1,
    "negative/negative displacement infers +1");


  DirectionCalibrationSample reverse_opposite{
    -0.050,
    +0.040
  };


  const auto reverse_minus =
    calibration.infer_sample_sign(
      reverse_opposite);


  check(
    reverse_minus.has_value() &&
    *reverse_minus == -1,
    "negative/positive displacement infers -1");


  DirectionCalibrationSample too_small_reference{
    0.001,
    0.020
  };


  check(
    !calibration.infer_sample_sign(
      too_small_reference).has_value(),
    "too-small reference displacement rejected");


  DirectionCalibrationSample too_small_motor{
    0.050,
    0.0001
  };


  check(
    !calibration.infer_sample_sign(
      too_small_motor).has_value(),
    "too-small motor displacement rejected");


  DirectionCalibrationSample invalid_nan{
    0.050,
    std::numeric_limits<double>::
      quiet_NaN()
  };


  check(
    !calibration.infer_sample_sign(
      invalid_nan).has_value(),
    "non-finite displacement rejected");


  CalibrationRecord plus_record =
    make_mapped(
      "left_hip_pitch_joint",
      "virtual_can0",
      4);


  const auto plus_result =
    calibration.calibrate(
      plus_record,
      positive_samples());


  check(
    plus_result.accepted,
    "+1 direction calibration accepted");


  check(
    plus_result.direction_sign.has_value() &&
    *plus_result.direction_sign == 1,
    "+1 result returned");


  check(
    plus_result.accepted_sample_count == 3U,
    "+1 calibration accepted all 3 samples");


  check(
    plus_record.direction_sign.has_value() &&
    *plus_record.direction_sign == 1,
    "+1 written to calibration record");


  check(
    plus_record.calibration_state ==
      CalibrationState::
        DIRECTION_CALIBRATED,
    "+1 record transitions to DIRECTION_CALIBRATED");


  check(
    plus_record.mapping_status ==
      MappingStatus::MAPPED,
    "mapping remains MAPPED after direction calibration");


  check(
    !plus_record.encoder_zero.has_value(),
    "direction calibration does not create encoder zero");


  check(
    !plus_record.ros_zero.has_value(),
    "direction calibration does not create ROS zero");


  check(
    !plus_record.zero_offset.has_value(),
    "direction calibration does not create zero offset");


  check(
    !plus_record.mechanical_min.has_value() &&
    !plus_record.mechanical_max.has_value(),
    "direction calibration does not create mechanical limits");


  check(
    !plus_record.operating_min.has_value() &&
    !plus_record.operating_max.has_value(),
    "direction calibration does not create operating limits");


  check(
    plus_record.verification_state ==
      VerificationState::NOT_VERIFIED,
    "direction calibration does not claim verification");


  CalibrationRecord minus_record =
    make_mapped(
      "right_hip_pitch_joint",
      "virtual_can1",
      4);


  const auto minus_result =
    calibration.calibrate(
      minus_record,
      negative_samples());


  check(
    minus_result.accepted,
    "-1 direction calibration accepted");


  check(
    minus_record.direction_sign.has_value() &&
    *minus_record.direction_sign == -1,
    "-1 written to calibration record");


  check(
    minus_record.calibration_state ==
      CalibrationState::
        DIRECTION_CALIBRATED,
    "-1 record transitions to DIRECTION_CALIBRATED");


  CalibrationRecord insufficient =
    make_mapped(
      "left_knee_joint",
      "virtual_can0",
      7);


  const auto insufficient_result =
    calibration.calibrate(
      insufficient,
      {
        {+0.05, +0.05},
        {+0.05, +0.05},
      });


  check(
    !insufficient_result.accepted,
    "fewer than 3 samples rejected");


  check(
    !insufficient.direction_sign.has_value(),
    "insufficient samples do not write direction");


  check(
    insufficient.calibration_state ==
      CalibrationState::MAPPED,
    "insufficient samples preserve MAPPED state");


  CalibrationRecord inconsistent =
    make_mapped(
      "left_shoulder_pitch_joint",
      "virtual_can0",
      8);


  const auto inconsistent_result =
    calibration.calibrate(
      inconsistent,
      {
        {+0.05, +0.05},
        {+0.05, -0.05},
        {-0.05, -0.05},
      });


  check(
    !inconsistent_result.accepted,
    "mixed direction observations rejected");


  check(
    !inconsistent.direction_sign.has_value(),
    "mixed observations do not mutate direction");


  check(
    inconsistent.calibration_state ==
      CalibrationState::MAPPED,
    "mixed observations preserve MAPPED state");


  CalibrationRecord bad_identity =
    make_mapped(
      "left_hip_pitch_joint",
      "virtual_can0",
      5);


  const auto bad_identity_result =
    calibration.calibrate(
      bad_identity,
      positive_samples());


  check(
    !bad_identity_result.accepted,
    "incorrect mapped motor identity rejected");


  check(
    !bad_identity.direction_sign.has_value(),
    "bad mapping does not write direction");


  CalibrationRecord wrist =
    make_mapped(
      "left_wrist_yaw_joint",
      "virtual_can0",
      1);


  const auto wrist_result =
    calibration.calibrate(
      wrist,
      positive_samples());


  check(
    !wrist_result.accepted,
    "state-only wrist direction calibration rejected");


  CalibrationRecord wrong_state =
    make_mapped(
      "neck_pitch_joint",
      "virtual_can0",
      11);

  wrong_state.calibration_state =
    CalibrationState::
      DIRECTION_CALIBRATED;

  wrong_state.direction_sign =
    1;


  const auto wrong_state_result =
    calibration.calibrate(
      wrong_state,
      positive_samples());


  check(
    !wrong_state_result.accepted,
    "already-calibrated record rejected");


  VirtualDualCanBackend full_backend;

  DirectionCalibration full_calibration(
    full_backend);


  std::size_t full_pass_count =
    0U;


  for (const auto & entry :
    encos_driver::virtual_backend::
      kVirtualMotorManifest)
  {
    CalibrationRecord record =
      make_mapped(
        entry.joint_name,
        entry.bus_name,
        static_cast<int>(
          entry.motor_id));


    const auto result =
      full_calibration.calibrate(
        record,
        positive_samples());


    if (
      result.accepted &&
      record.direction_sign.has_value() &&
      *record.direction_sign == 1 &&
      record.calibration_state ==
        CalibrationState::
          DIRECTION_CALIBRATED)
    {
      ++full_pass_count;
    }
    else
    {
      std::cout
        << "FAIL: full 23-joint direction calibration rejected for "
        << entry.joint_name
        << ": "
        << result.reason
        << '\n';

      ++failures;
    }
  }


  check(
    full_pass_count == 23U,
    "all 23 virtual command joints reach DIRECTION_CALIBRATED");


  std::cout
    << "============================================================\n";


  if (failures != 0)
  {
    std::cout
      << " LAYER 09-10.10 DIRECTION CALIBRATION: FAIL\n"
      << " FAILURE_COUNT="
      << failures
      << '\n'
      << "============================================================\n";

    return 1;
  }


  std::cout
    << " LAYER 09-10.10 DIRECTION CALIBRATION: PASS\n"
    << "============================================================\n";


  return 0;
}
