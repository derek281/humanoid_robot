#pragma once

#include <string>

#include "encos_driver/generated_virtual_motor_manifest.hpp"

namespace encos_driver
{
namespace calibration
{

struct CalibrationAuthorizationDecision
{
  bool joint_limit_ok{true};

  bool command_authorized{true};

  bool effective_authorization{true};

  std::string last_decision{
    "AUTHORIZED_JOINT_LIMIT_OK"};
};


struct CalibrationWorkflowPreconditions
{
  bool request_valid{false};

  bool active_matching_session{false};

  bool joint_target_valid{false};
};


struct CalibrationExecutionDecision
{
  bool workflow_ready{false};

  bool command_authorized{true};

  bool effective_authorization{true};

  bool execution_eligible{false};

  std::string reason;
};


class CalibrationSafetyInterlocks
{
public:
  CalibrationSafetyInterlocks() = default;


  [[nodiscard]]
  const CalibrationAuthorizationDecision &
  authorization() const noexcept
  {
    return authorization_;
  }


  [[nodiscard]]
  CalibrationAuthorizationDecision
  update_joint_limit_status(
    bool joint_limit_ok)
  {
    authorization_.joint_limit_ok =
      joint_limit_ok;

    authorization_.command_authorized =
      joint_limit_ok;

    authorization_.effective_authorization =
      joint_limit_ok;

    authorization_.last_decision =
      joint_limit_ok ?
      "AUTHORIZED_JOINT_LIMIT_OK" :
      "JOINT_LIMIT_NOT_OK";

    return authorization_;
  }


  [[nodiscard]]
  static bool joint_is_command_joint(
    const std::string & joint_name)
  {
    for (const auto & entry :
      virtual_backend::kVirtualMotorManifest)
    {
      if (joint_name == entry.joint_name)
      {
        return true;
      }
    }

    return false;
  }


  [[nodiscard]]
  static bool workflow_ready(
    const CalibrationWorkflowPreconditions &
      preconditions) noexcept
  {
    return
      preconditions.request_valid &&
      preconditions.active_matching_session &&
      preconditions.joint_target_valid;
  }


  [[nodiscard]]
  CalibrationExecutionDecision
  evaluate_execution(
    const CalibrationWorkflowPreconditions &
      preconditions) const
  {
    CalibrationExecutionDecision result;

    result.workflow_ready =
      workflow_ready(
        preconditions);

    result.command_authorized =
      authorization_.command_authorized;

    result.effective_authorization =
      authorization_.effective_authorization;

    result.execution_eligible =
      result.workflow_ready &&
      result.effective_authorization;

    if (!preconditions.request_valid)
    {
      result.reason =
        "REQUEST_NOT_VALID";
    }
    else if (
      !preconditions.active_matching_session)
    {
      result.reason =
        "ACTIVE_MATCHING_SESSION_REQUIRED";
    }
    else if (
      !preconditions.joint_target_valid)
    {
      result.reason =
        "JOINT_TARGET_NOT_VALID";
    }
    else if (
      !authorization_.
        effective_authorization)
    {
      result.reason =
        "JOINT_LIMIT_NOT_OK";
    }
    else
    {
      result.reason =
        "ELIGIBLE_JOINT_LIMIT_OK";
    }

    return result;
  }


private:
  CalibrationAuthorizationDecision
    authorization_;
};

}  // namespace calibration
}  // namespace encos_driver
