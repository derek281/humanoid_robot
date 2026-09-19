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

struct MaximumJointLimitObservation
{
  double measured_motor_position_rad{0.0};
};


struct MaximumJointLimitConfig
{
  double minimum_range_rad{1.0e-6};
};


struct MaximumJointLimitResult
{
  bool accepted{false};

  std::optional<double> mechanical_max;

  std::optional<double> mechanical_range;

  std::string reason;
};


class MaximumJointLimitCalibration
{
public:
  explicit MaximumJointLimitCalibration(
    virtual_backend::VirtualDualCanBackend & backend,
    MaximumJointLimitConfig config = {})
  : backend_(backend),
    config_(config)
  {
  }


  [[nodiscard]]
  const MaximumJointLimitConfig &
  config() const noexcept
  {
    return config_;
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


  [[nodiscard]]
  bool range_valid(
    double mechanical_min,
    double mechanical_max) const noexcept
  {
    if (!std::isfinite(mechanical_min))
    {
      return false;
    }

    if (!std::isfinite(mechanical_max))
    {
      return false;
    }

    if (!std::isfinite(
      config_.minimum_range_rad))
    {
      return false;
    }

    if (config_.minimum_range_rad <= 0.0)
    {
      return false;
    }

    return
      (mechanical_max - mechanical_min) >=
      config_.minimum_range_rad;
  }


  MaximumJointLimitResult calibrate(
    CalibrationRecord & record,
    const MaximumJointLimitObservation & observation)
  {
    MaximumJointLimitResult result;


    if (!joint_is_command_joint(
      record.joint_name))
    {
      result.reason =
        "joint is not a calibration command joint";

      return result;
    }


    if (record.calibration_state !=
      CalibrationState::
        MIN_LIMIT_CALIBRATED)
    {
      result.reason =
        "record state must be MIN_LIMIT_CALIBRATED";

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


    if (!record.mechanical_min.has_value())
    {
      result.reason =
        "mechanical_min must already be calibrated";

      return result;
    }


    if (!std::isfinite(
      *record.mechanical_min))
    {
      result.reason =
        "mechanical_min must be finite";

      return result;
    }


    if (record.mechanical_max.has_value())
    {
      result.reason =
        "mechanical_max is already calibrated";

      return result;
    }


    if (!std::isfinite(
      observation.measured_motor_position_rad))
    {
      result.reason =
        "maximum-limit motor observation must be finite";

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
        "maximum-limit motor-to-ROS transform failed";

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
        "maximum-limit inverse transform failed";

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
        "maximum-limit transform round trip failed";

      return result;
    }


    if (!range_valid(
      *record.mechanical_min,
      *transformed))
    {
      result.reason =
        "mechanical_max must be greater than mechanical_min by the minimum allowed range";

      return result;
    }


    const auto previous_max =
      record.mechanical_max;

    const auto previous_state =
      record.calibration_state;


    record.mechanical_max =
      *transformed;


    CalibrationStateMachine machine(
      record);


    const auto transition =
      machine.transition(
        CalibrationState::
          MAX_LIMIT_CALIBRATED);


    if (!transition.accepted)
    {
      record.mechanical_max =
        previous_max;

      record.calibration_state =
        previous_state;

      result.reason =
        "state-machine transition rejected: " +
        transition.reason;

      return result;
    }


    result.accepted =
      true;

    result.mechanical_max =
      record.mechanical_max;

    result.mechanical_range =
      *record.mechanical_max -
      *record.mechanical_min;

    result.reason =
      "maximum joint-limit calibration accepted";

    return result;
  }


private:
  virtual_backend::VirtualDualCanBackend &
    backend_;

  MaximumJointLimitConfig config_;
};

}  // namespace calibration
}  // namespace encos_driver
