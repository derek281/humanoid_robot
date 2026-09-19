#include <iostream>
#include <string>

#include "encos_driver/calibration_record.hpp"
#include "encos_driver/calibration_state_machine.hpp"

using encos_driver::calibration::CalibrationRecord;
using encos_driver::calibration::CalibrationState;
using encos_driver::calibration::CalibrationStateMachine;
using encos_driver::calibration::MappingStatus;
using encos_driver::calibration::ValidationState;
using encos_driver::calibration::VerificationState;
using encos_driver::calibration::to_string;

namespace
{

int failures = 0;


void check(
  bool condition,
  const std::string & message)
{
  if (condition) {

    std::cout
      << "PASS: "
      << message
      << '\n';

  } else {

    std::cout
      << "FAIL: "
      << message
      << '\n';

    ++failures;
  }
}


void expect_transition(
  CalibrationStateMachine & machine,
  CalibrationState target)
{
  const auto before =
    machine.state();

  const auto result =
    machine.transition(
      target);

  check(
    result.accepted,
    std::string(
      to_string(before)) +
    " -> " +
    to_string(target));

  check(
    machine.state() ==
      target,
    std::string(
      "state is ") +
    to_string(target));
}


void expect_rejected(
  CalibrationStateMachine & machine,
  CalibrationState target,
  const std::string & name)
{
  const auto before =
    machine.state();

  const auto result =
    machine.transition(
      target);

  check(
    !result.accepted,
    name + " rejected");

  check(
    machine.state() ==
      before,
    name +
    " preserved previous state");
}

}  // namespace


int main()
{
  std::cout
    << "============================================================\n"
    << " LAYER 09-10.05 — STATE MACHINE SELF TEST\n"
    << "============================================================\n";


  CalibrationRecord record;

  record.joint_name =
    "left_hip_pitch_joint";


  CalibrationStateMachine machine(
    record);


  check(
    machine.state() ==
      CalibrationState::UNINITIALIZED,
    "initial state is UNINITIALIZED");


  expect_rejected(
    machine,
    CalibrationState::MAPPED,
    "UNINITIALIZED -> MAPPED jump");


  expect_transition(
    machine,
    CalibrationState::NOT_MAPPED);


  check(
    CalibrationStateMachine::
      is_legal_transition(
        CalibrationState::NOT_MAPPED,
        CalibrationState::MAPPED),
    "NOT_MAPPED -> MAPPED is structurally legal");


  expect_rejected(
    machine,
    CalibrationState::MAPPED,
    "MAPPED transition without mapping data");


  record.bus_name =
    "virtual_can0";

  record.motor_id =
    4;

  record.mapping_status =
    MappingStatus::MAPPED;


  expect_transition(
    machine,
    CalibrationState::MAPPED);


  expect_rejected(
    machine,
    CalibrationState::DIRECTION_CALIBRATED,
    "direction transition without direction data");


  record.direction_sign =
    -1;


  expect_transition(
    machine,
    CalibrationState::DIRECTION_CALIBRATED);


  expect_rejected(
    machine,
    CalibrationState::ZERO_CALIBRATED,
    "zero transition without zero data");


  record.encoder_zero =
    0.25;

  record.ros_zero =
    0.0;

  record.zero_offset =
    0.25;


  expect_transition(
    machine,
    CalibrationState::ZERO_CALIBRATED);


  expect_rejected(
    machine,
    CalibrationState::MAX_LIMIT_CALIBRATED,
    "ZERO -> MAX jump");


  record.mechanical_min =
    -1.50;


  expect_transition(
    machine,
    CalibrationState::MIN_LIMIT_CALIBRATED);


  record.mechanical_max =
    1.20;


  expect_transition(
    machine,
    CalibrationState::MAX_LIMIT_CALIBRATED);


  expect_rejected(
    machine,
    CalibrationState::VALIDATED,
    "validation without operating limits");


  record.operating_min =
    -1.40;

  record.operating_max =
    1.10;


  expect_transition(
    machine,
    CalibrationState::VALIDATED);


  check(
    record.validation_state ==
      ValidationState::VALID,
    "VALIDATED sets validation_state=VALID");


  expect_rejected(
    machine,
    CalibrationState::VERIFIED,
    "VERIFIED without verification result");


  record.verification_state =
    VerificationState::VIRTUAL_VERIFIED;


  expect_transition(
    machine,
    CalibrationState::VERIFIED);


  check(
    record.verification_state ==
      VerificationState::VIRTUAL_VERIFIED,
    "virtual verification is preserved");


  check(
    !record.hardware_verified(),
    "virtual verification does not claim hardware verification");


  expect_rejected(
    machine,
    CalibrationState::MAPPED,
    "VERIFIED -> MAPPED backward transition");


  CalibrationRecord error_record;

  error_record.joint_name =
    "right_knee_joint";

  error_record.calibration_state =
    CalibrationState::MAPPED;

  error_record.mapping_status =
    MappingStatus::MAPPED;

  error_record.bus_name =
    "virtual_can1";

  error_record.motor_id =
    7;


  CalibrationStateMachine error_machine(
    error_record);


  const auto error_result =
    error_machine.enter_error(
      "simulated calibration fault");


  check(
    error_result.accepted,
    "MAPPED -> ERROR accepted");


  check(
    error_machine.state() ==
      CalibrationState::ERROR,
    "ERROR state entered");


  check(
    error_record.validation_state ==
      ValidationState::INVALID,
    "ERROR sets validation INVALID");


  check(
    error_record.verification_state ==
      VerificationState::FAILED,
    "ERROR sets verification FAILED");


  expect_rejected(
    error_machine,
    CalibrationState::MAPPED,
    "ERROR -> MAPPED normal transition");


  error_machine.reset_to_not_mapped();


  check(
    error_machine.state() ==
      CalibrationState::NOT_MAPPED,
    "explicit reset target is NOT_MAPPED");


  check(
    error_record.mapping_status ==
      MappingStatus::UNMAPPED,
    "reset clears mapping status");


  check(
    !error_record.bus_name.has_value(),
    "reset clears bus_name");


  check(
    !error_record.motor_id.has_value(),
    "reset clears motor_id");


  check(
    !error_record.direction_sign.has_value(),
    "reset clears direction");


  check(
    !error_record.encoder_zero.has_value(),
    "reset clears encoder zero");


  check(
    !error_record.zero_offset.has_value(),
    "reset clears zero offset");


  check(
    !error_record.mechanical_min.has_value(),
    "reset clears minimum limit");


  check(
    !error_record.mechanical_max.has_value(),
    "reset clears maximum limit");


  check(
    error_record.validation_state ==
      ValidationState::NOT_VALIDATED,
    "reset clears validation state");


  check(
    error_record.verification_state ==
      VerificationState::NOT_VERIFIED,
    "reset clears verification state");


  std::cout
    << "============================================================\n";


  if (failures != 0) {

    std::cout
      << " LAYER 09-10.05 STATE MACHINE: FAIL\n"
      << " FAILURE_COUNT="
      << failures
      << '\n'
      << "============================================================\n";

    return 1;
  }


  std::cout
    << " LAYER 09-10.05 STATE MACHINE: PASS\n"
    << "============================================================\n";


  return 0;
}
