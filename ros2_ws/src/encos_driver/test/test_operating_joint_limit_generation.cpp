#include <cmath>
#include <cstddef>
#include <iostream>
#include <limits>
#include <string>

#include "encos_driver/calibration_record.hpp"
#include "encos_driver/generated_virtual_motor_manifest.hpp"
#include "encos_driver/operating_joint_limit_generation.hpp"
#include "encos_driver/virtual_dual_can_backend.hpp"

using encos_driver::calibration::CalibrationRecord;
using encos_driver::calibration::CalibrationState;
using encos_driver::calibration::MappingStatus;
using encos_driver::calibration::OperatingJointLimitConfig;
using encos_driver::calibration::OperatingJointLimitGeneration;
using encos_driver::calibration::ValidationState;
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


CalibrationRecord make_max_calibrated(
  const std::string & joint_name,
  const std::string & bus_name,
  int motor_id,
  int direction_sign,
  double encoder_zero,
  double ros_zero,
  double mechanical_min,
  double mechanical_max)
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

  record.mechanical_max =
    mechanical_max;

  record.calibration_state =
    CalibrationState::
      MAX_LIMIT_CALIBRATED;

  record.validation_state =
    ValidationState::NOT_VALIDATED;

  record.verification_state =
    VerificationState::NOT_VERIFIED;

  return record;
}

}  // namespace


int main()
{
  std::cout
    << "============================================================\n"
    << " LAYER 09-10.14 — OPERATING JOINT-LIMIT GENERATION TEST\n"
    << "============================================================\n";


  VirtualDualCanBackend backend;

  OperatingJointLimitConfig config;

  config.lower_margin_rad =
    0.05;

  config.upper_margin_rad =
    0.05;

  config.minimum_operating_range_rad =
    1.0e-6;


  OperatingJointLimitGeneration generator(
    backend,
    config);


  check(
    generator.config_valid(),
    "explicit virtual margin configuration accepted");


  check(
    generator.joint_is_command_joint(
      "left_hip_pitch_joint"),
    "command joint recognized");


  check(
    !generator.joint_is_command_joint(
      "left_wrist_yaw_joint"),
    "state-only wrist rejected as command joint");


  const auto basic =
    generator.generate_limits(
      -1.0,
      1.0);


  check(
    basic.has_value(),
    "valid mechanical limits generate operating limits");


  if (basic.has_value())
  {
    check(
      near(basic->first, -0.95),
      "operating_min = mechanical_min + lower margin");

    check(
      near(basic->second, 0.95),
      "operating_max = mechanical_max - upper margin");

    check(
      -1.0 < basic->first &&
      basic->first < basic->second &&
      basic->second < 1.0,
      "generated limits strictly contained");
  }


  OperatingJointLimitConfig zero_margin_config;

  zero_margin_config.lower_margin_rad =
    0.0;

  zero_margin_config.upper_margin_rad =
    0.05;

  zero_margin_config.minimum_operating_range_rad =
    1.0e-6;


  OperatingJointLimitGeneration zero_margin_generator(
    backend,
    zero_margin_config);


  check(
    !zero_margin_generator.config_valid(),
    "zero lower margin rejected");


  OperatingJointLimitConfig excessive_config;

  excessive_config.lower_margin_rad =
    0.60;

  excessive_config.upper_margin_rad =
    0.60;

  excessive_config.minimum_operating_range_rad =
    1.0e-6;


  OperatingJointLimitGeneration excessive_generator(
    backend,
    excessive_config);


  check(
    !excessive_generator.generate_limits(
      -0.5,
      0.5).has_value(),
    "excessive margins rejected");


  check(
    !generator.generate_limits(
      1.0,
      1.0).has_value(),
    "equal mechanical limits rejected");


  check(
    !generator.generate_limits(
      1.0,
      -1.0).has_value(),
    "reversed mechanical limits rejected");


  CalibrationRecord plus_record =
    make_max_calibrated(
      "left_hip_pitch_joint",
      "virtual_can0",
      4,
      1,
      0.25,
      0.0,
      -1.0,
      1.0);


  const auto plus_result =
    generator.generate(
      plus_record);


  check(
    plus_result.accepted,
    "operating limit generation accepted");


  check(
    plus_record.operating_min.has_value() &&
    near(
      *plus_record.operating_min,
      -0.95),
    "operating_min stored");


  check(
    plus_record.operating_max.has_value() &&
    near(
      *plus_record.operating_max,
      0.95),
    "operating_max stored");


  check(
    plus_result.operating_range.has_value() &&
    near(
      *plus_result.operating_range,
      1.90),
    "operating range returned");


  check(
    plus_record.calibration_state ==
      CalibrationState::VALIDATED,
    "record transitions to VALIDATED");


  check(
    plus_record.validation_state ==
      ValidationState::VALID,
    "state machine sets validation_state=VALID");


  check(
    plus_record.mechanical_min.has_value() &&
    near(*plus_record.mechanical_min, -1.0),
    "mechanical_min remains unchanged");


  check(
    plus_record.mechanical_max.has_value() &&
    near(*plus_record.mechanical_max, 1.0),
    "mechanical_max remains unchanged");


  check(
    plus_record.verification_state ==
      VerificationState::NOT_VERIFIED,
    "operating-limit generation does not claim verification");


  CalibrationRecord bad_identity =
    make_max_calibrated(
      "left_hip_pitch_joint",
      "virtual_can0",
      5,
      1,
      0.0,
      0.0,
      -1.0,
      1.0);


  const auto bad_identity_result =
    generator.generate(
      bad_identity);


  check(
    !bad_identity_result.accepted,
    "incorrect mapped motor identity rejected");


  check(
    !bad_identity.operating_min.has_value() &&
    !bad_identity.operating_max.has_value(),
    "bad identity does not write operating limits");


  CalibrationRecord corrupted_zero =
    make_max_calibrated(
      "neck_pitch_joint",
      "virtual_can0",
      11,
      1,
      0.20,
      0.0,
      -1.0,
      1.0);

  corrupted_zero.zero_offset =
    0.50;


  const auto corrupted_result =
    generator.generate(
      corrupted_zero);


  check(
    !corrupted_result.accepted,
    "corrupted zero prerequisite rejected");


  CalibrationRecord bad_mechanical =
    make_max_calibrated(
      "left_knee_joint",
      "virtual_can0",
      7,
      1,
      0.0,
      0.0,
      -1.0,
      1.0);

  bad_mechanical.mechanical_max =
    -1.0;


  const auto bad_mechanical_result =
    generator.generate(
      bad_mechanical);


  check(
    !bad_mechanical_result.accepted,
    "invalid mechanical min/max ordering rejected");


  CalibrationRecord nonfinite =
    make_max_calibrated(
      "right_knee_joint",
      "virtual_can1",
      7,
      1,
      0.0,
      0.0,
      -1.0,
      1.0);

  nonfinite.mechanical_max =
    std::numeric_limits<double>::
      quiet_NaN();


  const auto nonfinite_result =
    generator.generate(
      nonfinite);


  check(
    !nonfinite_result.accepted,
    "non-finite mechanical limit rejected");


  CalibrationRecord wrist =
    make_max_calibrated(
      "left_wrist_yaw_joint",
      "virtual_can0",
      1,
      1,
      0.0,
      0.0,
      -1.0,
      1.0);


  const auto wrist_result =
    generator.generate(
      wrist);


  check(
    !wrist_result.accepted,
    "state-only wrist operating-limit generation rejected");


  CalibrationRecord wrong_state =
    make_max_calibrated(
      "left_elbow_joint",
      "virtual_can0",
      3,
      1,
      0.0,
      0.0,
      -1.0,
      1.0);

  wrong_state.calibration_state =
    CalibrationState::VALIDATED;

  wrong_state.validation_state =
    ValidationState::VALID;

  wrong_state.operating_min =
    -0.95;

  wrong_state.operating_max =
    0.95;


  const auto wrong_state_result =
    generator.generate(
      wrong_state);


  check(
    !wrong_state_result.accepted,
    "already-validated record rejected");


  VirtualDualCanBackend full_backend;

  OperatingJointLimitGeneration full_generator(
    full_backend,
    config);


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


    const double mechanical_min =
      -1.00 -
      0.01 *
      static_cast<double>(
        index);


    const double mechanical_max =
      1.00 +
      0.01 *
      static_cast<double>(
        index);


    CalibrationRecord record =
      make_max_calibrated(
        entry.joint_name,
        entry.bus_name,
        static_cast<int>(
          entry.motor_id),
        direction,
        encoder_zero,
        0.0,
        mechanical_min,
        mechanical_max);


    const auto result =
      full_generator.generate(
        record);


    const double expected_min =
      mechanical_min +
      config.lower_margin_rad;

    const double expected_max =
      mechanical_max -
      config.upper_margin_rad;


    if (
      result.accepted &&
      record.operating_min.has_value() &&
      record.operating_max.has_value() &&
      near(
        *record.operating_min,
        expected_min) &&
      near(
        *record.operating_max,
        expected_max) &&
      mechanical_min <
        *record.operating_min &&
      *record.operating_min <
        *record.operating_max &&
      *record.operating_max <
        mechanical_max &&
      record.calibration_state ==
        CalibrationState::VALIDATED &&
      record.validation_state ==
        ValidationState::VALID &&
      record.verification_state ==
        VerificationState::NOT_VERIFIED)
    {
      ++full_pass_count;
    }
    else
    {
      std::cout
        << "FAIL: full 23-joint operating-limit generation rejected for "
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
    "all 23 virtual command joints reach VALIDATED");


  std::cout
    << "============================================================\n";


  if (failures != 0)
  {
    std::cout
      << " LAYER 09-10.14 OPERATING JOINT-LIMIT GENERATION: FAIL\n"
      << " FAILURE_COUNT="
      << failures
      << '\n'
      << "============================================================\n";

    return 1;
  }


  std::cout
    << " LAYER 09-10.14 OPERATING JOINT-LIMIT GENERATION: PASS\n"
    << "============================================================\n";


  return 0;
}
