#pragma once

#include <cmath>
#include <cstdint>
#include <optional>
#include <string>
#include <utility>

#include "encos_driver/calibration_record.hpp"
#include "encos_driver/generated_virtual_motor_manifest.hpp"
#include "encos_driver/virtual_dual_can_backend.hpp"

namespace encos_driver
{
namespace calibration
{

class CalibrationTransformEngine
{
public:
  explicit CalibrationTransformEngine(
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
    if (!joint_is_command_joint(
      record.joint_name))
    {
      return false;
    }

    if (record.mapping_status !=
      MappingStatus::MAPPED)
    {
      return false;
    }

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
  bool transform_ready(
    const CalibrationRecord & record) const
  {
    if (!mapping_identity_valid(record))
    {
      return false;
    }

    if (!direction_valid(record))
    {
      return false;
    }

    if (!record.zero_offset.has_value())
    {
      return false;
    }

    return
      std::isfinite(
        *record.zero_offset);
  }


  [[nodiscard]]
  bool operating_contract_valid(
    const CalibrationRecord & record) const
  {
    if (!transform_ready(record))
    {
      return false;
    }

    if (
      record.calibration_state !=
        CalibrationState::VALIDATED &&
      record.calibration_state !=
        CalibrationState::VERIFIED)
    {
      return false;
    }

    if (record.validation_state !=
      ValidationState::VALID)
    {
      return false;
    }

    if (!record.mechanical_min.has_value() ||
        !record.mechanical_max.has_value() ||
        !record.operating_min.has_value() ||
        !record.operating_max.has_value())
    {
      return false;
    }

    const double mechanical_min =
      *record.mechanical_min;

    const double mechanical_max =
      *record.mechanical_max;

    const double operating_min =
      *record.operating_min;

    const double operating_max =
      *record.operating_max;

    if (!std::isfinite(mechanical_min) ||
        !std::isfinite(mechanical_max) ||
        !std::isfinite(operating_min) ||
        !std::isfinite(operating_max))
    {
      return false;
    }

    return
      mechanical_min < mechanical_max &&
      mechanical_min < operating_min &&
      operating_min < operating_max &&
      operating_max < mechanical_max;
  }


  [[nodiscard]]
  std::optional<double>
  motor_to_ros_position(
    const CalibrationRecord & record,
    double motor_position_rad) const noexcept
  {
    if (!transform_ready(record))
    {
      return std::nullopt;
    }

    if (!std::isfinite(
      motor_position_rad))
    {
      return std::nullopt;
    }

    const double ros_position =
      static_cast<double>(
        *record.direction_sign) *
      motor_position_rad +
      *record.zero_offset;

    if (!std::isfinite(
      ros_position))
    {
      return std::nullopt;
    }

    return ros_position;
  }


  [[nodiscard]]
  std::optional<double>
  ros_to_motor_position(
    const CalibrationRecord & record,
    double ros_position_rad) const noexcept
  {
    if (!transform_ready(record))
    {
      return std::nullopt;
    }

    if (!std::isfinite(
      ros_position_rad))
    {
      return std::nullopt;
    }

    const double motor_position =
      static_cast<double>(
        *record.direction_sign) *
      (
        ros_position_rad -
        *record.zero_offset
      );

    if (!std::isfinite(
      motor_position))
    {
      return std::nullopt;
    }

    return motor_position;
  }


  [[nodiscard]]
  std::optional<double>
  motor_to_ros_velocity(
    const CalibrationRecord & record,
    double motor_velocity_rad_s) const noexcept
  {
    if (!transform_ready(record))
    {
      return std::nullopt;
    }

    if (!std::isfinite(
      motor_velocity_rad_s))
    {
      return std::nullopt;
    }

    return
      static_cast<double>(
        *record.direction_sign) *
      motor_velocity_rad_s;
  }


  [[nodiscard]]
  std::optional<double>
  ros_to_motor_velocity(
    const CalibrationRecord & record,
    double ros_velocity_rad_s) const noexcept
  {
    if (!transform_ready(record))
    {
      return std::nullopt;
    }

    if (!std::isfinite(
      ros_velocity_rad_s))
    {
      return std::nullopt;
    }

    return
      static_cast<double>(
        *record.direction_sign) *
      ros_velocity_rad_s;
  }


  [[nodiscard]]
  std::optional<double>
  motor_to_ros_acceleration(
    const CalibrationRecord & record,
    double motor_acceleration_rad_s2) const noexcept
  {
    if (!transform_ready(record))
    {
      return std::nullopt;
    }

    if (!std::isfinite(
      motor_acceleration_rad_s2))
    {
      return std::nullopt;
    }

    return
      static_cast<double>(
        *record.direction_sign) *
      motor_acceleration_rad_s2;
  }


  [[nodiscard]]
  std::optional<double>
  ros_to_motor_acceleration(
    const CalibrationRecord & record,
    double ros_acceleration_rad_s2) const noexcept
  {
    if (!transform_ready(record))
    {
      return std::nullopt;
    }

    if (!std::isfinite(
      ros_acceleration_rad_s2))
    {
      return std::nullopt;
    }

    return
      static_cast<double>(
        *record.direction_sign) *
      ros_acceleration_rad_s2;
  }


  [[nodiscard]]
  bool within_mechanical_limits(
    const CalibrationRecord & record,
    double ros_position_rad) const noexcept
  {
    if (!operating_contract_valid(record))
    {
      return false;
    }

    if (!std::isfinite(
      ros_position_rad))
    {
      return false;
    }

    return
      ros_position_rad >=
        *record.mechanical_min &&
      ros_position_rad <=
        *record.mechanical_max;
  }


  [[nodiscard]]
  bool within_operating_limits(
    const CalibrationRecord & record,
    double ros_position_rad) const noexcept
  {
    if (!operating_contract_valid(record))
    {
      return false;
    }

    if (!std::isfinite(
      ros_position_rad))
    {
      return false;
    }

    return
      ros_position_rad >=
        *record.operating_min &&
      ros_position_rad <=
        *record.operating_max;
  }


  [[nodiscard]]
  std::optional<double>
  ros_to_motor_position_if_operating_valid(
    const CalibrationRecord & record,
    double ros_position_rad) const noexcept
  {
    if (!within_operating_limits(
      record,
      ros_position_rad))
    {
      return std::nullopt;
    }

    return
      ros_to_motor_position(
        record,
        ros_position_rad);
  }


private:
  virtual_backend::VirtualDualCanBackend &
    backend_;
};

}  // namespace calibration
}  // namespace encos_driver
