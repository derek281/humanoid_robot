#include <cmath>
#include <cstddef>
#include <iostream>
#include <limits>
#include <string>

#include "encos_driver/calibration_record.hpp"
#include "encos_driver/calibration_transform_engine.hpp"
#include "encos_driver/generated_virtual_motor_manifest.hpp"
#include "encos_driver/virtual_dual_can_backend.hpp"

using encos_driver::calibration::CalibrationRecord;
using encos_driver::calibration::CalibrationState;
using encos_driver::calibration::CalibrationTransformEngine;
using encos_driver::calibration::MappingStatus;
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


CalibrationRecord make_validated(
  const std::string & joint_name,
  const std::string & bus_name,
  int motor_id,
  int direction_sign,
  double zero_offset,
  double mechanical_min,
  double mechanical_max,
  double operating_min,
  double operating_max)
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
    0.0;

  record.ros_zero =
    zero_offset;

  record.zero_offset =
    zero_offset;

  record.mechanical_min =
    mechanical_min;

  record.mechanical_max =
    mechanical_max;

  record.operating_min =
    operating_min;

  record.operating_max =
    operating_max;

  record.calibration_state =
    CalibrationState::VALIDATED;

  record.validation_state =
    ValidationState::VALID;

  record.verification_state =
    VerificationState::NOT_VERIFIED;

  return record;
}

}  // namespace


int main()
{
  std::cout
    << "============================================================\n"
    << " LAYER 09-10.15 — CALIBRATION TRANSFORM ENGINE TEST\n"
    << "============================================================\n";


  VirtualDualCanBackend backend;

  CalibrationTransformEngine engine(
    backend);


  CalibrationRecord plus =
    make_validated(
      "left_hip_pitch_joint",
      "virtual_can0",
      4,
      1,
      -0.25,
      -1.0,
      1.0,
      -0.9,
      0.9);


  check(
    engine.transform_ready(plus),
    "+1 transform-ready record accepted");


  check(
    engine.operating_contract_valid(
      plus),
    "+1 operating contract accepted");


  const auto plus_ros =
    engine.motor_to_ros_position(
      plus,
      0.75);


  check(
    plus_ros.has_value() &&
    near(*plus_ros, 0.50),
    "+1 motor-to-ROS position correct");


  const auto plus_motor =
    engine.ros_to_motor_position(
      plus,
      0.50);


  check(
    plus_motor.has_value() &&
    near(*plus_motor, 0.75),
    "+1 ROS-to-motor position correct");


  const auto plus_velocity =
    engine.motor_to_ros_velocity(
      plus,
      1.20);


  check(
    plus_velocity.has_value() &&
    near(*plus_velocity, 1.20),
    "+1 velocity transform correct");


  const auto plus_acceleration =
    engine.motor_to_ros_acceleration(
      plus,
      -2.50);


  check(
    plus_acceleration.has_value() &&
    near(*plus_acceleration, -2.50),
    "+1 acceleration transform correct");


  CalibrationRecord minus =
    make_validated(
      "right_hip_pitch_joint",
      "virtual_can1",
      4,
      -1,
      0.40,
      -0.8,
      1.0,
      -0.7,
      0.9);


  const auto minus_ros =
    engine.motor_to_ros_position(
      minus,
      -0.60);


  check(
    minus_ros.has_value() &&
    near(*minus_ros, 1.00),
    "-1 motor-to-ROS position correct");


  const auto minus_motor =
    engine.ros_to_motor_position(
      minus,
      1.00);


  check(
    minus_motor.has_value() &&
    near(*minus_motor, -0.60),
    "-1 ROS-to-motor position correct");


  const auto minus_velocity =
    engine.motor_to_ros_velocity(
      minus,
      1.20);


  check(
    minus_velocity.has_value() &&
    near(*minus_velocity, -1.20),
    "-1 velocity transform correct");


  const auto minus_velocity_inverse =
    engine.ros_to_motor_velocity(
      minus,
      -1.20);


  check(
    minus_velocity_inverse.has_value() &&
    near(*minus_velocity_inverse, 1.20),
    "-1 inverse velocity transform correct");


  const auto minus_acceleration =
    engine.motor_to_ros_acceleration(
      minus,
      -2.50);


  check(
    minus_acceleration.has_value() &&
    near(*minus_acceleration, 2.50),
    "-1 acceleration transform correct");


  const auto minus_acceleration_inverse =
    engine.ros_to_motor_acceleration(
      minus,
      2.50);


  check(
    minus_acceleration_inverse.has_value() &&
    near(*minus_acceleration_inverse, -2.50),
    "-1 inverse acceleration transform correct");


  check(
    engine.within_mechanical_limits(
      plus,
      -1.0),
    "mechanical lower boundary inclusive");


  check(
    engine.within_mechanical_limits(
      plus,
      1.0),
    "mechanical upper boundary inclusive");


  check(
    !engine.within_mechanical_limits(
      plus,
      1.01),
    "outside mechanical range rejected");


  check(
    engine.within_operating_limits(
      plus,
      -0.9),
    "operating lower boundary inclusive");


  check(
    engine.within_operating_limits(
      plus,
      0.9),
    "operating upper boundary inclusive");


  check(
    !engine.within_operating_limits(
      plus,
      0.95),
    "mechanically valid but operating-invalid position rejected");


  const auto safe_conversion =
    engine.ros_to_motor_position_if_operating_valid(
      plus,
      0.50);


  check(
    safe_conversion.has_value() &&
    near(*safe_conversion, 0.75),
    "operating-valid ROS position converts to motor position");


  check(
    !engine.ros_to_motor_position_if_operating_valid(
      plus,
      0.95).has_value(),
    "operating-invalid ROS position does not convert");


  check(
    !engine.motor_to_ros_position(
      plus,
      std::numeric_limits<double>::
        quiet_NaN()).has_value(),
    "non-finite motor position rejected");


  CalibrationRecord missing_direction =
    plus;

  missing_direction.direction_sign.reset();


  check(
    !engine.transform_ready(
      missing_direction),
    "missing direction rejected");


  check(
    !engine.motor_to_ros_position(
      missing_direction,
      0.0).has_value(),
    "missing direction prevents transform");


  CalibrationRecord invalid_direction =
    plus;

  invalid_direction.direction_sign =
    2;


  check(
    !engine.transform_ready(
      invalid_direction),
    "invalid direction sign rejected");


  CalibrationRecord missing_zero =
    plus;

  missing_zero.zero_offset.reset();


  check(
    !engine.transform_ready(
      missing_zero),
    "missing zero offset rejected");


  CalibrationRecord bad_identity =
    plus;

  bad_identity.motor_id =
    5;


  check(
    !engine.transform_ready(
      bad_identity),
    "incorrect motor identity rejected");


  CalibrationRecord wrist =
    plus;

  wrist.joint_name =
    "left_wrist_yaw_joint";


  check(
    !engine.transform_ready(
      wrist),
    "state-only wrist transform rejected");


  CalibrationRecord bad_operating =
    plus;

  bad_operating.operating_min =
    -1.1;


  check(
    !engine.operating_contract_valid(
      bad_operating),
    "operating limit outside mechanical range rejected");


  CalibrationRecord not_validated =
    plus;

  not_validated.calibration_state =
    CalibrationState::
      MAX_LIMIT_CALIBRATED;

  not_validated.validation_state =
    ValidationState::NOT_VALIDATED;


  check(
    !engine.operating_contract_valid(
      not_validated),
    "non-validated operating contract rejected");


  CalibrationRecord verified =
    plus;

  verified.calibration_state =
    CalibrationState::VERIFIED;


  check(
    engine.operating_contract_valid(
      verified),
    "VERIFIED record accepted by transform engine");


  const auto before_state =
    plus.calibration_state;

  const auto before_validation =
    plus.validation_state;

  const auto before_verification =
    plus.verification_state;

  const auto before_operating_min =
    plus.operating_min;

  const auto before_operating_max =
    plus.operating_max;


  for (int i = 0; i < 100; ++i)
  {
    const double motor_position =
      -0.60 +
      0.01 *
      static_cast<double>(i);

    const auto ros =
      engine.motor_to_ros_position(
        plus,
        motor_position);

    if (!ros.has_value())
    {
      std::cout
        << "FAIL: repeated transform unexpectedly rejected\n";

      ++failures;
      break;
    }

    const auto motor =
      engine.ros_to_motor_position(
        plus,
        *ros);

    if (
      !motor.has_value() ||
      !near(
        *motor,
        motor_position))
    {
      std::cout
        << "FAIL: repeated position round trip mismatch\n";

      ++failures;
      break;
    }
  }


  check(
    plus.calibration_state ==
      before_state &&
    plus.validation_state ==
      before_validation &&
    plus.verification_state ==
      before_verification &&
    plus.operating_min ==
      before_operating_min &&
    plus.operating_max ==
      before_operating_max,
    "transform engine does not mutate calibration record");


  VirtualDualCanBackend full_backend;

  CalibrationTransformEngine full_engine(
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


    const double zero_offset =
      0.01 *
      static_cast<double>(
        index);


    CalibrationRecord record =
      make_validated(
        entry.joint_name,
        entry.bus_name,
        static_cast<int>(
          entry.motor_id),
        direction,
        zero_offset,
        -1.0,
        1.0,
        -0.9,
        0.9);


    const double q_motor =
      0.20;


    const auto q_ros =
      full_engine.motor_to_ros_position(
        record,
        q_motor);


    const auto q_motor_round_trip =
      q_ros.has_value() ?
      full_engine.ros_to_motor_position(
        record,
        *q_ros) :
      std::optional<double>{};


    if (
      full_engine.transform_ready(
        record) &&
      full_engine.operating_contract_valid(
        record) &&
      q_ros.has_value() &&
      q_motor_round_trip.has_value() &&
      near(
        *q_motor_round_trip,
        q_motor) &&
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
        << "FAIL: full 23-joint transform qualification rejected for "
        << entry.joint_name
        << '\n';

      ++failures;
    }


    ++index;
  }


  check(
    full_pass_count == 23U,
    "all 23 virtual command joints pass canonical transform engine");


  std::cout
    << "============================================================\n";


  if (failures != 0)
  {
    std::cout
      << " LAYER 09-10.15 CALIBRATION TRANSFORM ENGINE: FAIL\n"
      << " FAILURE_COUNT="
      << failures
      << '\n'
      << "============================================================\n";

    return 1;
  }


  std::cout
    << " LAYER 09-10.15 CALIBRATION TRANSFORM ENGINE: PASS\n"
    << "============================================================\n";


  return 0;
}
