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

struct MinimumJointLimitObservation
{
  double measured_motor_position_rad{0.0};
};


struct MinimumJointLimitResult
{
  bool accepted{false};

  std::optional<double> mechanical_min;

  std::string reason;
};


class MinimumJointLimitCalibration
{
public:
  explicit MinimumJointLimitCalibration(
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
  motor_to_ros(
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
  ros_to_motor(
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


  [[nodiscard]]
  static bool zero_contract_valid(
    const CalibrationRecord & record,
    double tolerance_rad = 1.0e-12) noexcept
  {
    if (!direction_valid(record))
    {
      return false;
    }

    if (!record.encoder_zero.has_value())
    {
      return false;
    }

    if (!record.ros_zero.has_value())
    {
      return false;
    }

    if (!record.zero_offset.has_value())
    {
      return false;
    }

    if (!std::isfinite(
      *record.encoder_zero))
    {
      return false;
    }

    if (!std::isfinite(
      *record.ros_zero))
    {
      return false;
    }

    if (!std::isfinite(
      *record.zero_offset))
    {
      return false;
    }

    const auto reconstructed =
      motor_to_ros(
        *record.direction_sign,
        *record.encoder_zero,
        *record.zero_offset);

    if (!reconstructed.has_value())
    {
      return false;
    }

    return
      std::abs(
        *reconstructed -
        *record.ros_zero) <=
      tolerance_rad;
  }


  MinimumJointLimitResult calibrate(
    CalibrationRecord & record,
    const MinimumJointLimitObservation & observation)
  {
    MinimumJointLimitResult result;


    if (!joint_is_command_joint(
      record.joint_name))
    {
      result.reason =
        "joint is not a calibration command joint";

      return result;
    }


    if (record.calibration_state !=
      CalibrationState::
        ZERO_CALIBRATED)
    {
      result.reason =
        "record state must be ZERO_CALIBRATED";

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


    if (!zero_contract_valid(record))
    {
      result.reason =
        "zero calibration prerequisite is invalid";

      return result;
    }


    if (record.mechanical_min.has_value())
    {
      result.reason =
        "mechanical_min is already calibrated";

      return result;
    }


    if (record.mechanical_max.has_value())
    {
      result.reason =
        "mechanical_max must still be unknown in Layer 09-10.12";

      return result;
    }


    if (!std::isfinite(
      observation.measured_motor_position_rad))
    {
      result.reason =
        "minimum-limit motor observation must be finite";

      return result;
    }


    const auto transformed =
      motor_to_ros(
        *record.direction_sign,
        observation.measured_motor_position_rad,
        *record.zero_offset);


    if (!transformed.has_value())
    {
      result.reason =
        "minimum-limit motor-to-ROS transform failed";

      return result;
    }


    const auto round_trip =
      ros_to_motor(
        *record.direction_sign,
        *transformed,
        *record.zero_offset);


    if (!round_trip.has_value())
    {
      result.reason =
        "minimum-limit inverse transform failed";

      return result;
    }


    constexpr double kTolerance =
      1.0e-12;


    if (std::abs(
      *round_trip -
      observation.measured_motor_position_rad) >
      kTolerance)
    {
      result.reason =
        "minimum-limit transform round trip failed";

      return result;
    }


    const auto previous_min =
      record.mechanical_min;

    const auto previous_state =
      record.calibration_state;


    record.mechanical_min =
      *transformed;


    CalibrationStateMachine machine(
      record);


    const auto transition =
      machine.transition(
        CalibrationState::
          MIN_LIMIT_CALIBRATED);


    if (!transition.accepted)
    {
      record.mechanical_min =
        previous_min;

      record.calibration_state =
        previous_state;

      result.reason =
        "state-machine transition rejected: " +
        transition.reason;

      return result;
    }


    result.accepted =
      true;

    result.mechanical_min =
      record.mechanical_min;

    result.reason =
      "minimum joint-limit calibration accepted";

    return result;
  }


private:
  virtual_backend::VirtualDualCanBackend &
    backend_;
};

}  // namespace calibration
}  // namespace encos_driver
