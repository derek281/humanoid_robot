#include <cstddef>
#include <iostream>
#include <string>

#include "encos_driver/calibration_safety_interlocks.hpp"

using encos_driver::calibration::
  CalibrationExecutionDecision;
using encos_driver::calibration::
  CalibrationSafetyInterlocks;
using encos_driver::calibration::
  CalibrationWorkflowPreconditions;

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

}  // namespace


int main()
{
  std::cout
    << "============================================================\n"
    << " LAYER 09-10.23 — CALIBRATION SAFETY / INTERLOCK TEST\n"
    << "============================================================\n";


  CalibrationSafetyInterlocks gate;


  check(
    gate.authorization().
      joint_limit_ok,
    "default joint_limit_ok = true");


  check(
    gate.authorization().
      command_authorized,
    "default command_authorized = true");


  check(
    gate.authorization().
      effective_authorization,
    "default effective_authorization = true");


  check(
    gate.authorization().
      last_decision ==
      "AUTHORIZED_JOINT_LIMIT_OK",
    "default decision is AUTHORIZED_JOINT_LIMIT_OK");


  const auto fault =
    gate.update_joint_limit_status(
      false);


  check(
    !fault.joint_limit_ok,
    "joint-limit fault stored");


  check(
    !fault.command_authorized,
    "joint-limit fault deauthorizes commands");


  check(
    !fault.effective_authorization,
    "joint-limit fault clears effective authorization");


  check(
    fault.last_decision ==
      "JOINT_LIMIT_NOT_OK",
    "joint-limit fault decision string correct");


  const auto recovered =
    gate.update_joint_limit_status(
      true);


  check(
    recovered.joint_limit_ok,
    "joint-limit recovery stored");


  check(
    recovered.command_authorized,
    "authorization automatically recovers");


  check(
    recovered.effective_authorization,
    "effective authorization automatically recovers");


  check(
    recovered.last_decision ==
      "AUTHORIZED_JOINT_LIMIT_OK",
    "recovery decision string correct");


  // Verify temporary faults are not latched.
  bool non_latching_ok =
    true;


  for (int i = 0; i < 20; ++i)
  {
    const auto off =
      gate.update_joint_limit_status(
        false);

    const auto on =
      gate.update_joint_limit_status(
        true);

    if (
      off.command_authorized ||
      off.effective_authorization ||
      !on.command_authorized ||
      !on.effective_authorization)
    {
      non_latching_ok =
        false;

      break;
    }
  }


  check(
    non_latching_ok,
    "temporary joint-limit faults do not latch authorization off");


  CalibrationWorkflowPreconditions
    all_ready;

  all_ready.request_valid =
    true;

  all_ready.active_matching_session =
    true;

  all_ready.joint_target_valid =
    true;


  const auto eligible =
    gate.evaluate_execution(
      all_ready);


  check(
    eligible.workflow_ready,
    "valid request/session/joint makes workflow ready");


  check(
    eligible.command_authorized,
    "workflow readiness does not alter command authorization");


  check(
    eligible.execution_eligible,
    "workflow-ready + joint-limit-ok is execution eligible");


  CalibrationWorkflowPreconditions
    bad_request =
      all_ready;

  bad_request.request_valid =
    false;


  const auto bad_request_result =
    gate.evaluate_execution(
      bad_request);


  check(
    !bad_request_result.workflow_ready,
    "invalid request blocks workflow readiness");


  check(
    bad_request_result.
      command_authorized,
    "invalid request does not change JOINT_LIMIT_ONLY authorization");


  check(
    !bad_request_result.
      execution_eligible,
    "invalid request is not execution eligible");


  CalibrationWorkflowPreconditions
    bad_session =
      all_ready;

  bad_session.active_matching_session =
    false;


  const auto bad_session_result =
    gate.evaluate_execution(
      bad_session);


  check(
    !bad_session_result.workflow_ready,
    "missing active matching session blocks workflow readiness");


  check(
    bad_session_result.
      command_authorized,
    "session ownership does not redefine command authorization");


  CalibrationWorkflowPreconditions
    bad_target =
      all_ready;

  bad_target.joint_target_valid =
    false;


  const auto bad_target_result =
    gate.evaluate_execution(
      bad_target);


  check(
    !bad_target_result.workflow_ready,
    "invalid target blocks workflow readiness");


  check(
    bad_target_result.
      command_authorized,
    "joint-target validation does not redefine command authorization");


  gate.update_joint_limit_status(
    false);


  const auto limit_block =
    gate.evaluate_execution(
      all_ready);


  check(
    limit_block.workflow_ready,
    "workflow can remain ready while joint limit is not OK");


  check(
    !limit_block.command_authorized,
    "joint_limit_ok=false is the authorization blocker");


  check(
    !limit_block.effective_authorization,
    "effective authorization follows joint_limit_ok=false");


  check(
    !limit_block.execution_eligible,
    "joint-limit fault blocks execution eligibility");


  check(
    limit_block.reason ==
      "JOINT_LIMIT_NOT_OK",
    "joint-limit rejection reason correct");


  gate.update_joint_limit_status(
    true);


  const auto limit_recovered =
    gate.evaluate_execution(
      all_ready);


  check(
    limit_recovered.execution_eligible,
    "execution eligibility recovers when joint_limit_ok returns true");


  check(
    CalibrationSafetyInterlocks::
      joint_is_command_joint(
        "left_hip_pitch_joint"),
    "command joint recognized");


  check(
    !CalibrationSafetyInterlocks::
      joint_is_command_joint(
        "left_wrist_yaw_joint"),
    "left state-only wrist rejected");


  check(
    !CalibrationSafetyInterlocks::
      joint_is_command_joint(
        "right_wrist_yaw_joint"),
    "right state-only wrist rejected");


  std::size_t joint_count =
    0U;


  for (const auto & entry :
    encos_driver::virtual_backend::
      kVirtualMotorManifest)
  {
    if (
      CalibrationSafetyInterlocks::
        joint_is_command_joint(
          entry.joint_name))
    {
      ++joint_count;
    }
  }


  check(
    joint_count == 23U,
    "exactly 23 virtual command joints accepted");


  // A long alternating sequence proves no sticky/latching behavior.
  bool alternating_sequence_ok =
    true;


  for (int i = 0; i < 1000; ++i)
  {
    const bool expected =
      (i % 2) == 0;

    const auto decision =
      gate.update_joint_limit_status(
        expected);

    if (
      decision.command_authorized !=
        expected ||
      decision.effective_authorization !=
        expected)
    {
      alternating_sequence_ok =
        false;

      break;
    }
  }


  check(
    alternating_sequence_ok,
    "1000-cycle authorization follows only current joint_limit_ok");


  // End in the project-default authorized state.
  gate.update_joint_limit_status(
    true);


  check(
    gate.authorization().
      command_authorized &&
    gate.authorization().
      effective_authorization,
    "final default authorization restored true");


  std::cout
    << "============================================================\n";


  if (failures != 0)
  {
    std::cout
      << " LAYER 09-10.23 CALIBRATION SAFETY AND SOFTWARE INTERLOCKS: FAIL\n"
      << " FAILURE_COUNT="
      << failures
      << '\n'
      << "============================================================\n";

    return 1;
  }


  std::cout
    << " LAYER 09-10.23 CALIBRATION SAFETY AND SOFTWARE INTERLOCKS: PASS\n"
    << "============================================================\n";


  return 0;
}
