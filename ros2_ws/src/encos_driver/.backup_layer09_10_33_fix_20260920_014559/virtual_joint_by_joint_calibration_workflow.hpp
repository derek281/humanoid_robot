#pragma once

#include <cstddef>
#include <cstdint>
#include <string>
#include <unordered_map>
#include <vector>

#include "encos_driver/bumpless_calibration_command_initialization.hpp"
#include "encos_driver/calibration_record.hpp"
#include "encos_driver/calibration_request_validation.hpp"
#include "encos_driver/calibration_motor_can_fault_injection.hpp"
#include "encos_driver/calibration_state_machine.hpp"
#include "encos_driver/direction_calibration.hpp"
#include "encos_driver/maximum_joint_limit_calibration.hpp"
#include "encos_driver/mechanical_zero_calibration.hpp"
#include "encos_driver/minimum_joint_limit_calibration.hpp"
#include "encos_driver/motor_mapping_calibration.hpp"
#include "encos_driver/operating_joint_limit_generation.hpp"
#include "encos_driver/virtual_dual_can_backend.hpp"

namespace encos_driver
{
namespace calibration
{

struct VirtualJointWorkflowResult
{
  bool accepted{false};
  std::string operation;
  std::string joint_name;
  std::string previous_state;
  std::string current_state;
  std::string message;
  CalibrationRecord record;
};


class VirtualJointByJointCalibrationWorkflow
{
public:
  VirtualJointByJointCalibrationWorkflow()
  : mapping_(backend_),
    direction_(backend_),
    zero_(backend_),
    minimum_(backend_),
    maximum_(backend_)
  {
    initialize_records();
  }


  [[nodiscard]]
  const CalibrationRecord *
  record(
    const std::string & joint_name) const
  {
    const auto it =
      records_.find(
        joint_name);

    return
      it == records_.end() ?
      nullptr :
      &it->second;
  }


  [[nodiscard]]
  CalibrationRecord *
  mutable_record(
    const std::string & joint_name)
  {
    const auto it =
      records_.find(
        joint_name);

    return
      it == records_.end() ?
      nullptr :
      &it->second;
  }


  [[nodiscard]]
  std::size_t
  record_count() const noexcept
  {
    return records_.size();
  }


  [[nodiscard]]
  static std::string
  calibration_state_name(
    CalibrationState value)
  {
    switch (value)
    {
      case CalibrationState::UNINITIALIZED:
        return "UNINITIALIZED";
      case CalibrationState::NOT_MAPPED:
        return "NOT_MAPPED";
      case CalibrationState::MAPPED:
        return "MAPPED";
      case CalibrationState::DIRECTION_CALIBRATED:
        return "DIRECTION_CALIBRATED";
      case CalibrationState::ZERO_CALIBRATED:
        return "ZERO_CALIBRATED";
      case CalibrationState::MIN_LIMIT_CALIBRATED:
        return "MIN_LIMIT_CALIBRATED";
      case CalibrationState::MAX_LIMIT_CALIBRATED:
        return "MAX_LIMIT_CALIBRATED";
      case CalibrationState::VALIDATED:
        return "VALIDATED";
      case CalibrationState::VERIFIED:
        return "VERIFIED";
      case CalibrationState::ERROR:
        return "ERROR";
    }

    return "UNKNOWN";
  }


  [[nodiscard]]
  static std::string
  mapping_status_name(
    MappingStatus value)
  {
    switch (value)
    {
      case MappingStatus::UNMAPPED:
        return "UNMAPPED";
      case MappingStatus::MAPPED:
        return "MAPPED";
    }

    return "UNKNOWN";
  }


  [[nodiscard]]
  static std::string
  validation_state_name(
    ValidationState value)
  {
    switch (value)
    {
      case ValidationState::NOT_VALIDATED:
        return "NOT_VALIDATED";
      case ValidationState::VALID:
        return "VALID";
      case ValidationState::INVALID:
        return "INVALID";
    }

    return "UNKNOWN";
  }


  [[nodiscard]]
  static std::string
  verification_state_name(
    VerificationState value)
  {
    switch (value)
    {
      case VerificationState::NOT_VERIFIED:
        return "NOT_VERIFIED";
      case VerificationState::VIRTUAL_VERIFIED:
        return "VIRTUAL_VERIFIED";
      case VerificationState::HARDWARE_VERIFIED:
        return "HARDWARE_VERIFIED";
      case VerificationState::FAILED:
        return "FAILED";
    }

    return "UNKNOWN";
  }


  [[nodiscard]]
  static bool
  hardware_verified(
    const CalibrationRecord & record) noexcept
  {
    return
      record.calibration_state ==
        CalibrationState::VERIFIED &&
      record.validation_state ==
        ValidationState::VALID &&
      record.verification_state ==
        VerificationState::HARDWARE_VERIFIED;
  }


  [[nodiscard]]
  VirtualJointWorkflowResult
  apply(
    const ApplyCalibrationStepRequestView & request)
  {
    VirtualJointWorkflowResult result;

    result.operation =
      request.operation;

    result.joint_name =
      request.joint_name;


    auto * target =
      mutable_record(
        request.joint_name);


    if (target == nullptr)
    {
      result.message =
        "joint is not one of the 23 command joints";
      return result;
    }


    result.previous_state =
      calibration_state_name(
        target->calibration_state);
\n\n    // LAYER_09_10_33_FAULT_PREFLIGHT\n    const std::string effective_bus_name =\n      request.operation == "MAP" ?\n      request.bus_name :\n      target->bus_name.value_or(request.bus_name);\n\n    const auto fault_decision =\n      motor_can_fault_injection_.evaluate(\n        request.joint_name, effective_bus_name, request.operation);\n\n    if (!fault_decision.allowed)\n    {\n      result.accepted = false;\n      result.current_state = result.previous_state;\n      result.message = fault_decision.message;\n      result.record = *target;\n      return result;\n    }\n

    if (request.operation == "MAP")
    {
      const auto operation =
        mapping_.map_joint(
          *target,
          request.bus_name,
          request.motor_id);

      result.accepted =
        operation.accepted;

      result.message =
        operation.reason;
    }
    else if (
      request.operation ==
        "CALIBRATE_DIRECTION")
    {
      std::vector<
        DirectionCalibrationSample>
          samples;

      samples.reserve(
        request.ros_reference_deltas.size());


      for (
        std::size_t index = 0U;
        index <
          request.ros_reference_deltas.size();
        ++index)
      {
        samples.push_back(
          DirectionCalibrationSample{
            request.ros_reference_deltas[index],
            request.motor_position_deltas[index]
          });
      }


      const auto operation =
        direction_.calibrate(
          *target,
          samples);

      result.accepted =
        operation.accepted;

      result.message =
        operation.reason;
    }
    else if (
      request.operation ==
        "CALIBRATE_ZERO")
    {
      const auto operation =
        zero_.calibrate(
          *target,
          MechanicalZeroObservation{
            request.measured_motor_position_rad,
            request.desired_ros_reference_rad
          });

      result.accepted =
        operation.accepted;

      result.message =
        operation.reason;
    }
    else if (
      request.operation ==
        "CAPTURE_MINIMUM_LIMIT")
    {
      const auto operation =
        minimum_.calibrate(
          *target,
          MinimumJointLimitObservation{
            request.measured_motor_position_rad
          });

      result.accepted =
        operation.accepted;

      result.message =
        operation.reason;
    }
    else if (
      request.operation ==
        "CAPTURE_MAXIMUM_LIMIT")
    {
      const auto operation =
        maximum_.calibrate(
          *target,
          MaximumJointLimitObservation{
            request.measured_motor_position_rad
          });

      result.accepted =
        operation.accepted;

      result.message =
        operation.reason;
    }
    else if (
      request.operation ==
        "GENERATE_OPERATING_LIMITS")
    {
      OperatingJointLimitConfig
        configuration;

      configuration.lower_margin_rad =
        request.lower_margin_rad;

      configuration.upper_margin_rad =
        request.upper_margin_rad;

      configuration.minimum_operating_range_rad =
        1.0e-6;


      OperatingJointLimitGeneration
        generator(
          backend_,
          configuration);


      const auto operation =
        generator.generate(
          *target);

      result.accepted =
        operation.accepted;

      result.message =
        operation.reason;
    }
    else if (
      request.operation ==
        "VALIDATE")
    {
      result =
        virtual_verify(
          *target,
          request.operation);
    }
    else
    {
      result.message =
        "unsupported virtual calibration operation";
    }


    result.operation =
      request.operation;

    result.joint_name =
      request.joint_name;

    result.current_state =
      calibration_state_name(
        target->calibration_state);

    result.record =
      *target;

    return result;
  }

\n\n  // LAYER_09_10_33_FAULT_TEST_HOOKS\n  void inject_motor_can_fault_for_test(\n    CalibrationMotorCanFault fault,\n    const std::string & joint_name,\n    const std::string & bus_name)\n  {\n    motor_can_fault_injection_.inject(fault, joint_name, bus_name);\n  }\n\n  void clear_motor_can_fault_for_test() noexcept\n  {\n    motor_can_fault_injection_.clear();\n  }\n\n  [[nodiscard]] CalibrationMotorCanFault active_motor_can_fault_for_test() const noexcept\n  {\n    return motor_can_fault_injection_.active_fault();\n  }\n
private:
  static CalibrationRecord
  make_unmapped_record(
    const std::string & joint_name)
  {
    CalibrationRecord record;

    record.joint_name =
      joint_name;

    record.mapping_status =
      MappingStatus::UNMAPPED;

    record.calibration_state =
      CalibrationState::NOT_MAPPED;

    record.validation_state =
      ValidationState::NOT_VALIDATED;

    record.verification_state =
      VerificationState::NOT_VERIFIED;

    record.timestamp =
      "";

    record.schema_version =
      1U;

    return record;
  }


  void initialize_records()
  {
    const auto & order =
      BumplessCalibrationCommandInitialization::
        command_joint_order();

    for (const auto & joint_name : order)
    {
      records_.emplace(
        joint_name,
        make_unmapped_record(
          joint_name));
    }
  }


  [[nodiscard]]
  VirtualJointWorkflowResult
  virtual_verify(
    CalibrationRecord & target,
    const std::string & operation)
  {
    VirtualJointWorkflowResult result;

    result.operation =
      operation;

    result.joint_name =
      target.joint_name;

    result.previous_state =
      calibration_state_name(
        target.calibration_state);


    if (
      target.calibration_state !=
        CalibrationState::VALIDATED)
    {
      result.message =
        "virtual verification requires calibration_state=VALIDATED";

      result.current_state =
        result.previous_state;

      result.record =
        target;

      return result;
    }


    if (
      target.validation_state !=
        ValidationState::VALID)
    {
      result.message =
        "virtual verification requires validation_state=VALID";

      result.current_state =
        result.previous_state;

      result.record =
        target;

      return result;
    }


    if (
      target.verification_state !=
        VerificationState::NOT_VERIFIED)
    {
      result.message =
        "virtual verification requires verification_state=NOT_VERIFIED";

      result.current_state =
        result.previous_state;

      result.record =
        target;

      return result;
    }


    const auto previous_verification =
      target.verification_state;

    const auto previous_state =
      target.calibration_state;


    target.verification_state =
      VerificationState::VIRTUAL_VERIFIED;


    CalibrationStateMachine machine(
      target);


    const auto transition =
      machine.transition(
        CalibrationState::VERIFIED);


    if (!transition.accepted)
    {
      target.verification_state =
        previous_verification;

      target.calibration_state =
        previous_state;

      result.message =
        "state-machine transition rejected: " +
        transition.reason;

      result.current_state =
        calibration_state_name(
          target.calibration_state);

      result.record =
        target;

      return result;
    }


    result.accepted =
      true;

    result.current_state =
      calibration_state_name(
        target.calibration_state);

    result.message =
      "virtual verification accepted";

    result.record =
      target;

    return result;
  }


  CalibrationMotorCanFaultInjection
    motor_can_fault_injection_;


  virtual_backend::VirtualDualCanBackend
    backend_;

  MotorMappingCalibration
    mapping_;

  DirectionCalibration
    direction_;

  MechanicalZeroCalibration
    zero_;

  MinimumJointLimitCalibration
    minimum_;

  MaximumJointLimitCalibration
    maximum_;

  std::unordered_map<
    std::string,
    CalibrationRecord>
      records_;
};

}  // namespace calibration
}  // namespace encos_driver
