#pragma once

#include <cstddef>
#include <cstdint>
#include <string>
#include <unordered_map>
#include <vector>
#include <utility>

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


    // LAYER_09_10_33_FAULT_PREFLIGHT
    const std::string effective_bus_name =
      request.operation == "MAP" ?
      request.bus_name :
      target->bus_name.value_or(request.bus_name);

    const auto fault_decision =
      motor_can_fault_injection_.evaluate(
        request.joint_name, effective_bus_name, request.operation);

    if (!fault_decision.allowed)
    {
      result.accepted = false;
      result.current_state = result.previous_state;
      result.message = fault_decision.message;
      result.record = *target;
      return result;
    }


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
    else if (request.operation == "SET_DIRECTION_AND_ZERO")
    {
      const auto syntax = CalibrationRequestValidation::validate_apply_step(request);
      const auto state = target->calibration_state;
      if (!syntax.accepted)
      {
        result.message = syntax.reason;
      }
      else if (state != CalibrationState::MAPPED &&
        state != CalibrationState::DIRECTION_CALIBRATED &&
        state != CalibrationState::ZERO_CALIBRATED)
      {
        result.message = "selected direction and zero require MAPPED, DIRECTION_CALIBRATED or ZERO_CALIBRATED";
      }
      else
      {
        // Operator selection is explicit; do not manufacture motion observations.
        // Work on a copy so failed zero validation cannot alter the existing direction.
        auto candidate = *target;
        candidate.direction_sign = static_cast<int>(request.ros_reference_deltas[0]);
        candidate.encoder_zero.reset();
        candidate.ros_zero.reset();
        candidate.zero_offset.reset();
        candidate.calibration_state = CalibrationState::DIRECTION_CALIBRATED;
        const auto operation = zero_.calibrate(candidate, MechanicalZeroObservation{
          request.measured_motor_position_rad, request.desired_ros_reference_rad});
        result.accepted = operation.accepted;
        result.message = operation.accepted ?
          "operator-selected direction and zero accepted" : operation.reason;
        if (operation.accepted) {*target = std::move(candidate);}
      }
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



  // LAYER_09_10_33_FAULT_TEST_HOOKS
  void inject_motor_can_fault_for_test(
    CalibrationMotorCanFault fault,
    const std::string & joint_name,
    const std::string & bus_name)
  {
    motor_can_fault_injection_.inject(fault, joint_name, bus_name);
  }

  void clear_motor_can_fault_for_test() noexcept
  {
    motor_can_fault_injection_.clear();
  }

  [[nodiscard]] CalibrationMotorCanFault active_motor_can_fault_for_test() const noexcept
  {
    return motor_can_fault_injection_.active_fault();
  }


  // ----------------------------------------------------------
  // LAYER 09-10.60E.23B
  //
  // Initialize fixed robot wiring identity.
  //
  // This is intentionally different from interactive MAP:
  // no CAN discovery is performed here because the mapping
  // comes from the robot's authoritative wiring contract.
  //
  // Only fixed identity is established:
  //   joint_name
  //   logical bus name
  //   motor ID
  //
  // Direction, zero, limits, validation and verification
  // remain unknown.
  // ----------------------------------------------------------

  bool initialize_fixed_mapping_identity(
    const std::string & joint_name,
    const std::string & bus_name,
    std::uint16_t motor_id)
  {
    // ----------------------------------------------------------
    // Fixed robot identity uses canonical logical bus names:
    //
    //   bus0
    //   bus1
    //
    // This class operates the in-memory virtual calibration
    // backend, whose established backend names are:
    //
    //   virtual_can0
    //   virtual_can1
    //
    // Keep the authoritative ENCOS motor map unchanged and
    // translate only at this virtual-workflow boundary.
    // ----------------------------------------------------------

    const std::string backend_bus_name =
      bus_name == "bus0" ?
        "virtual_can0" :
      bus_name == "bus1" ?
        "virtual_can1" :
        bus_name;

    if (
      joint_name.empty() ||
      backend_bus_name.empty() ||
      motor_id == 0U)
    {
      return false;
    }

    auto target_it =
      records_.find(
        joint_name);

    if (target_it == records_.end())
    {
      return false;
    }

    CalibrationRecord & target =
      target_it->second;

    if (
      target.calibration_state !=
        CalibrationState::NOT_MAPPED ||
      target.mapping_status !=
        MappingStatus::UNMAPPED)
    {
      return false;
    }

    for (const auto & item : records_)
    {
      const CalibrationRecord & record =
        item.second;

      if (&record == &target)
      {
        continue;
      }

      if (
        record.mapping_status ==
          MappingStatus::MAPPED &&
        record.bus_name.has_value() &&
        record.motor_id.has_value() &&
        *record.bus_name == backend_bus_name &&
        *record.motor_id == motor_id)
      {
        return false;
      }
    }

    const auto previous_bus =
      target.bus_name;

    const auto previous_motor =
      target.motor_id;

    const auto previous_mapping =
      target.mapping_status;

    const auto previous_state =
      target.calibration_state;

    target.bus_name =
      backend_bus_name;

    target.motor_id =
      motor_id;

    target.mapping_status =
      MappingStatus::MAPPED;

    CalibrationStateMachine machine(
      target);

    const auto transition =
      machine.transition(
        CalibrationState::MAPPED);

    if (!transition.accepted)
    {
      target.bus_name =
        previous_bus;

      target.motor_id =
        previous_motor;

      target.mapping_status =
        previous_mapping;

      target.calibration_state =
        previous_state;

      return false;
    }

    target.direction_sign.reset();

    target.encoder_zero.reset();
    target.ros_zero.reset();
    target.zero_offset.reset();

    target.mechanical_min.reset();
    target.mechanical_max.reset();

    target.operating_min.reset();
    target.operating_max.reset();

    return true;
  }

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
