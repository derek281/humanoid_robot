#pragma once

#include <cmath>
#include <cstdint>
#include <optional>
#include <string>

#include "encos_driver/calibration_record.hpp"
#include "encos_driver/calibration_state_machine.hpp"
#include "encos_driver/generated_virtual_motor_manifest.hpp"
#include "encos_driver/virtual_dual_can_backend.hpp"

namespace encos_driver
{
namespace calibration
{

struct MechanicalZeroObservation
{
  double measured_motor_position_rad{0.0};

  double desired_ros_reference_rad{0.0};
};


struct MechanicalZeroResult
{
  bool accepted{false};

  std::optional<double> encoder_zero;

  std::optional<double> ros_zero;

  std::optional<double> zero_offset;

  std::string reason;
};


class MechanicalZeroCalibration
{
public:
  explicit MechanicalZeroCalibration(
    virtual_backend::VirtualDualCanBackend & backend)
  : backend_(backend)
  {
  }


  [[nodiscard]]
  bool joint_is_command_joint(
    const std::string & joint_name) const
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
  bool mapping_identity_valid(
    const CalibrationRecord & record) const
  {
    if (!record.bus_name.has_value())
    {
      return false;
    }

    if (!record.motor_id.has_value())
    {
      return false;
    }

    const auto motor_id =
      static_cast<std::uint16_t>(
        *record.motor_id);

    if (!backend_.has_motor(
      *record.bus_name,
      motor_id))
    {
      return false;
    }

    return
      backend_.joint_for_address(
        *record.bus_name,
        motor_id) ==
      record.joint_name;
  }


  [[nodiscard]]
  static bool direction_valid(
    const CalibrationRecord & record) noexcept
  {
    if (!record.direction_sign.has_value())
    {
      return false;
    }

    return
      *record.direction_sign == -1 ||
      *record.direction_sign == 1;
  }


  [[nodiscard]]
  static std::optional<double>
  calculate_zero_offset(
    int direction_sign,
    double encoder_zero,
    double ros_zero) noexcept
  {
    if (
      direction_sign != -1 &&
      direction_sign != 1)
    {
      return std::nullopt;
    }

    if (!std::isfinite(encoder_zero))
    {
      return std::nullopt;
    }

    if (!std::isfinite(ros_zero))
    {
      return std::nullopt;
    }

    const double zero_offset =
      ros_zero -
      static_cast<double>(
        direction_sign) *
      encoder_zero;

    if (!std::isfinite(zero_offset))
    {
      return std::nullopt;
    }

    return zero_offset;
  }


  [[nodiscard]]
  static std::optional<double>
  transform_motor_to_ros(
    int direction_sign,
    double motor_position_rad,
    double zero_offset) noexcept
  {
    if (
      direction_sign != -1 &&
      direction_sign != 1)
    {
      return std::nullopt;
    }

    if (!std::isfinite(motor_position_rad))
    {
      return std::nullopt;
    }

    if (!std::isfinite(zero_offset))
    {
      return std::nullopt;
    }

    const double ros_position =
      static_cast<double>(
        direction_sign) *
      motor_position_rad +
      zero_offset;

    if (!std::isfinite(ros_position))
    {
      return std::nullopt;
    }

    return ros_position;
  }


  [[nodiscard]]
  static std::optional<double>
  transform_ros_to_motor(
    int direction_sign,
    double ros_position_rad,
    double zero_offset) noexcept
  {
    if (
      direction_sign != -1 &&
      direction_sign != 1)
    {
      return std::nullopt;
    }

    if (!std::isfinite(ros_position_rad))
    {
      return std::nullopt;
    }

    if (!std::isfinite(zero_offset))
    {
      return std::nullopt;
    }

    const double motor_position =
      static_cast<double>(
        direction_sign) *
      (
        ros_position_rad -
        zero_offset
      );

    if (!std::isfinite(motor_position))
    {
      return std::nullopt;
    }

    return motor_position;
  }


  MechanicalZeroResult calibrate(
    CalibrationRecord & record,
    const MechanicalZeroObservation & observation)
  {
    MechanicalZeroResult result;


    if (!joint_is_command_joint(
      record.joint_name))
    {
      result.reason =
        "joint is not a calibration command joint";

      return result;
    }


    if (record.calibration_state !=
      CalibrationState::
        DIRECTION_CALIBRATED
      &&
      record.calibration_state !=
      CalibrationState::
        ZERO_CALIBRATED)
    {
      result.reason =
        "record state must be DIRECTION_CALIBRATED or ZERO_CALIBRATED";

      return result;
    }


    if (record.mapping_status !=
      MappingStatus::MAPPED)
    {
      result.reason =
        "mapping_status must be MAPPED";

      return result;
    }


    if (!mapping_identity_valid(record))
    {
      result.reason =
        "mapped motor identity is invalid";

      return result;
    }


    if (!direction_valid(record))
    {
      result.reason =
        "direction_sign must be -1 or +1";

      return result;
    }


    if (record.calibration_state != CalibrationState::ZERO_CALIBRATED &&
      record.encoder_zero.has_value())
    {
      result.reason =
        "encoder_zero is already calibrated";

      return result;
    }


    if (record.calibration_state != CalibrationState::ZERO_CALIBRATED &&
      record.ros_zero.has_value())
    {
      result.reason =
        "ros_zero is already calibrated";

      return result;
    }


    if (record.calibration_state != CalibrationState::ZERO_CALIBRATED &&
      record.zero_offset.has_value())
    {
      result.reason =
        "zero_offset is already calibrated";

      return result;
    }


    if (!std::isfinite(
      observation.measured_motor_position_rad))
    {
      result.reason =
        "measured motor position must be finite";

      return result;
    }


    if (!std::isfinite(
      observation.desired_ros_reference_rad))
    {
      result.reason =
        "desired ROS reference must be finite";

      return result;
    }


    const auto offset =
      calculate_zero_offset(
        *record.direction_sign,
        observation.measured_motor_position_rad,
        observation.desired_ros_reference_rad);


    if (!offset.has_value())
    {
      result.reason =
        "zero offset calculation failed";

      return result;
    }


    const auto zero_check =
      transform_motor_to_ros(
        *record.direction_sign,
        observation.measured_motor_position_rad,
        *offset);


    if (!zero_check.has_value())
    {
      result.reason =
        "zero transform validation failed";

      return result;
    }


    constexpr double kTolerance =
      1.0e-12;


    if (std::abs(
      *zero_check -
      observation.desired_ros_reference_rad) >
      kTolerance)
    {
      result.reason =
        "zero transform does not reproduce requested ROS reference";

      return result;
    }


    const auto previous_encoder_zero =
      record.encoder_zero;

    const auto previous_ros_zero =
      record.ros_zero;

    const auto previous_zero_offset =
      record.zero_offset;

    const auto previous_state =
      record.calibration_state;


    record.encoder_zero =
      observation.measured_motor_position_rad;

    record.ros_zero =
      observation.desired_ros_reference_rad;

    record.zero_offset =
      *offset;


    CalibrationStateMachine machine(
      record);


    // Re-zero updates an already established zero without advancing the state machine.
    const auto transition = previous_state == CalibrationState::ZERO_CALIBRATED ?
      TransitionResult{true, previous_state, previous_state, "zero reference updated"} :
      machine.transition(CalibrationState::ZERO_CALIBRATED);


    if (!transition.accepted)
    {
      record.encoder_zero =
        previous_encoder_zero;

      record.ros_zero =
        previous_ros_zero;

      record.zero_offset =
        previous_zero_offset;

      record.calibration_state =
        previous_state;

      result.reason =
        "state-machine transition rejected: " +
        transition.reason;

      return result;
    }


    result.accepted =
      true;

    result.encoder_zero =
      record.encoder_zero;

    result.ros_zero =
      record.ros_zero;

    result.zero_offset =
      record.zero_offset;

    result.reason =
      "mechanical zero calibration accepted";

    return result;
  }


private:
  virtual_backend::VirtualDualCanBackend &
    backend_;
};

}  // namespace calibration
}  // namespace encos_driver
