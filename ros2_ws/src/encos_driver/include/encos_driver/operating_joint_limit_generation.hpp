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

struct OperatingJointLimitConfig
{
  double lower_margin_rad{0.0};

  double upper_margin_rad{0.0};

  double minimum_operating_range_rad{1.0e-6};
};


struct OperatingJointLimitResult
{
  bool accepted{false};

  std::optional<double> operating_min;

  std::optional<double> operating_max;

  std::optional<double> operating_range;

  std::string reason;
};


class OperatingJointLimitGeneration
{
public:
  OperatingJointLimitGeneration(
    virtual_backend::VirtualDualCanBackend & backend,
    OperatingJointLimitConfig config)
  : backend_(backend),
    config_(config)
  {
  }


  [[nodiscard]]
  const OperatingJointLimitConfig &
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
  bool config_valid() const noexcept
  {
    if (!std::isfinite(
      config_.lower_margin_rad))
    {
      return false;
    }

    if (!std::isfinite(
      config_.upper_margin_rad))
    {
      return false;
    }

    if (!std::isfinite(
      config_.minimum_operating_range_rad))
    {
      return false;
    }

    if (config_.lower_margin_rad <= 0.0)
    {
      return false;
    }

    if (config_.upper_margin_rad <= 0.0)
    {
      return false;
    }

    if (
      config_.minimum_operating_range_rad <=
      0.0)
    {
      return false;
    }

    return true;
  }


  [[nodiscard]]
  bool mechanical_limits_valid(
    const CalibrationRecord & record) const noexcept
  {
    if (!record.mechanical_min.has_value())
    {
      return false;
    }

    if (!record.mechanical_max.has_value())
    {
      return false;
    }

    if (!std::isfinite(
      *record.mechanical_min))
    {
      return false;
    }

    if (!std::isfinite(
      *record.mechanical_max))
    {
      return false;
    }

    return
      *record.mechanical_max >
      *record.mechanical_min;
  }


  [[nodiscard]]
  std::optional<std::pair<double, double>>
  generate_limits(
    double mechanical_min,
    double mechanical_max) const noexcept
  {
    if (!config_valid())
    {
      return std::nullopt;
    }

    if (!std::isfinite(mechanical_min))
    {
      return std::nullopt;
    }

    if (!std::isfinite(mechanical_max))
    {
      return std::nullopt;
    }

    if (mechanical_max <= mechanical_min)
    {
      return std::nullopt;
    }

    const double operating_min =
      mechanical_min +
      config_.lower_margin_rad;

    const double operating_max =
      mechanical_max -
      config_.upper_margin_rad;

    if (!std::isfinite(operating_min))
    {
      return std::nullopt;
    }

    if (!std::isfinite(operating_max))
    {
      return std::nullopt;
    }

    if (!(mechanical_min < operating_min))
    {
      return std::nullopt;
    }

    if (!(operating_min < operating_max))
    {
      return std::nullopt;
    }

    if (!(operating_max < mechanical_max))
    {
      return std::nullopt;
    }

    if (
      (operating_max - operating_min) <
      config_.minimum_operating_range_rad)
    {
      return std::nullopt;
    }

    return std::make_pair(
      operating_min,
      operating_max);
  }


  OperatingJointLimitResult generate(
    CalibrationRecord & record)
  {
    OperatingJointLimitResult result;


    if (!joint_is_command_joint(
      record.joint_name))
    {
      result.reason =
        "joint is not a calibration command joint";

      return result;
    }


    if (record.calibration_state !=
      CalibrationState::
        MAX_LIMIT_CALIBRATED)
    {
      result.reason =
        "record state must be MAX_LIMIT_CALIBRATED";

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


    if (!mechanical_limits_valid(record))
    {
      result.reason =
        "mechanical limits are invalid";

      return result;
    }


    if (!config_valid())
    {
      result.reason =
        "operating-limit margin configuration is invalid";

      return result;
    }


    if (record.operating_min.has_value())
    {
      result.reason =
        "operating_min is already generated";

      return result;
    }


    if (record.operating_max.has_value())
    {
      result.reason =
        "operating_max is already generated";

      return result;
    }


    const auto generated =
      generate_limits(
        *record.mechanical_min,
        *record.mechanical_max);


    if (!generated.has_value())
    {
      result.reason =
        "configured margins do not produce valid operating limits";

      return result;
    }


    const auto previous_operating_min =
      record.operating_min;

    const auto previous_operating_max =
      record.operating_max;

    const auto previous_state =
      record.calibration_state;

    const auto previous_validation =
      record.validation_state;


    record.operating_min =
      generated->first;

    record.operating_max =
      generated->second;


    CalibrationStateMachine machine(
      record);


    const auto transition =
      machine.transition(
        CalibrationState::VALIDATED);


    if (!transition.accepted)
    {
      record.operating_min =
        previous_operating_min;

      record.operating_max =
        previous_operating_max;

      record.calibration_state =
        previous_state;

      record.validation_state =
        previous_validation;

      result.reason =
        "state-machine transition rejected: " +
        transition.reason;

      return result;
    }


    result.accepted =
      true;

    result.operating_min =
      record.operating_min;

    result.operating_max =
      record.operating_max;

    result.operating_range =
      *record.operating_max -
      *record.operating_min;

    result.reason =
      "operating joint-limit generation accepted";

    return result;
  }


private:
  virtual_backend::VirtualDualCanBackend &
    backend_;

  OperatingJointLimitConfig config_;
};

}  // namespace calibration
}  // namespace encos_driver
