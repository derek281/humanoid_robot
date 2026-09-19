#pragma once

#include <cmath>
#include <cstddef>
#include <cstdint>
#include <optional>
#include <string>
#include <unordered_set>
#include <utility>
#include <vector>

#include "encos_driver/calibration_record.hpp"
#include "encos_driver/driver_core.hpp"
#include "encos_driver/generated_virtual_motor_manifest.hpp"

namespace encos_driver
{
namespace calibration
{

struct HardwareCalibrationIntegrationPolicy
{
  bool require_hardware_verified{false};
};


struct HardwareCalibrationApplyResult
{
  bool accepted{false};

  std::size_t applied_joint_count{0U};

  std::string reason;
};


class HardwareInterfaceCalibrationIntegration
{
public:
  explicit HardwareInterfaceCalibrationIntegration(
    HardwareCalibrationIntegrationPolicy policy = {})
  : policy_(policy)
  {
  }


  [[nodiscard]]
  const HardwareCalibrationIntegrationPolicy &
  policy() const noexcept
  {
    return policy_;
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
  static bool finite_calibration_values(
    const CalibrationRecord & record) noexcept
  {
    if (!record.zero_offset.has_value() ||
        !record.mechanical_min.has_value() ||
        !record.mechanical_max.has_value() ||
        !record.operating_min.has_value() ||
        !record.operating_max.has_value())
    {
      return false;
    }

    return
      std::isfinite(*record.zero_offset) &&
      std::isfinite(*record.mechanical_min) &&
      std::isfinite(*record.mechanical_max) &&
      std::isfinite(*record.operating_min) &&
      std::isfinite(*record.operating_max);
  }


  [[nodiscard]]
  bool record_valid(
    const CalibrationRecord & record) const noexcept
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

    if (!record.direction_sign.has_value())
    {
      return false;
    }

    if (
      *record.direction_sign != -1 &&
      *record.direction_sign != 1)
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

    if (!finite_calibration_values(record))
    {
      return false;
    }

    if (!(
      *record.mechanical_min <
      *record.operating_min &&
      *record.operating_min <
      *record.operating_max &&
      *record.operating_max <
      *record.mechanical_max))
    {
      return false;
    }

    if (policy_.require_hardware_verified)
    {
      if (
        record.calibration_state !=
          CalibrationState::VERIFIED ||
        record.verification_state !=
          VerificationState::HARDWARE_VERIFIED)
      {
        return false;
      }
    }

    return true;
  }


  [[nodiscard]]
  static std::optional<std::size_t>
  find_driver_joint(
    const DriverConfig & config,
    const std::string & joint_name)
  {
    for (
      std::size_t i = 0U;
      i < config.joints.size();
      ++i)
    {
      if (
        config.joints[i].name ==
        joint_name)
      {
        return i;
      }
    }

    return std::nullopt;
  }


  [[nodiscard]]
  static std::optional<std::size_t>
  find_bus(
    const DriverConfig & config,
    const std::string & bus_name)
  {
    for (
      std::size_t i = 0U;
      i < config.buses.size();
      ++i)
    {
      if (
        config.buses[i].interface_name ==
        bus_name)
      {
        return i;
      }
    }

    return std::nullopt;
  }


  [[nodiscard]]
  bool identity_matches(
    const DriverConfig & config,
    const CalibrationRecord & record) const
  {
    if (!record_valid(record))
    {
      return false;
    }

    const auto joint_index =
      find_driver_joint(
        config,
        record.joint_name);

    if (!joint_index.has_value())
    {
      return false;
    }

    const auto bus_index =
      find_bus(
        config,
        *record.bus_name);

    if (!bus_index.has_value())
    {
      return false;
    }

    const auto & joint =
      config.joints[
        *joint_index];

    if (
      joint.bus_index !=
      *bus_index)
    {
      return false;
    }

    if (
      joint.actuator_id !=
      static_cast<std::uint16_t>(
        *record.motor_id))
    {
      return false;
    }

    return true;
  }


  HardwareCalibrationApplyResult
  apply_record(
    DriverConfig & config,
    const CalibrationRecord & record) const
  {
    HardwareCalibrationApplyResult result;

    if (!record_valid(record))
    {
      result.reason =
        "calibration record is not runtime-valid";

      return result;
    }

    if (!identity_matches(
      config,
      record))
    {
      result.reason =
        "calibration record identity does not match DriverConfig";

      return result;
    }

    const auto joint_index =
      find_driver_joint(
        config,
        record.joint_name);

    if (!joint_index.has_value())
    {
      result.reason =
        "DriverConfig joint was not found";

      return result;
    }

    auto & joint =
      config.joints[
        *joint_index];

    joint.direction =
      *record.direction_sign;

    joint.position_offset_rad =
      *record.zero_offset;

    joint.position_min_rad =
      *record.operating_min;

    joint.position_max_rad =
      *record.operating_max;

    result.accepted =
      true;

    result.applied_joint_count =
      1U;

    result.reason =
      "calibration record applied to DriverConfig";

    return result;
  }


  HardwareCalibrationApplyResult
  apply_all(
    DriverConfig & config,
    const std::vector<CalibrationRecord> & records) const
  {
    HardwareCalibrationApplyResult result;

    constexpr std::size_t
      kExpectedJointCount =
        23U;

    if (
      config.joints.size() !=
      kExpectedJointCount)
    {
      result.reason =
        "DriverConfig must contain exactly 23 command joints";

      return result;
    }

    if (
      records.size() !=
      kExpectedJointCount)
    {
      result.reason =
        "calibration record set must contain exactly 23 command joints";

      return result;
    }

    std::unordered_set<std::string>
      record_names;

    record_names.reserve(
      records.size());

    for (const auto & record : records)
    {
      if (!record_names.insert(
        record.joint_name).second)
      {
        result.reason =
          "duplicate calibration joint record";

        return result;
      }

      if (!record_valid(record))
      {
        result.reason =
          "one or more calibration records are not runtime-valid";

        return result;
      }

      if (!identity_matches(
        config,
        record))
      {
        result.reason =
          "one or more calibration identities do not match DriverConfig";

        return result;
      }
    }

    std::unordered_set<std::string>
      driver_names;

    driver_names.reserve(
      config.joints.size());

    for (const auto & joint :
      config.joints)
    {
      if (!joint_is_command_joint(
        joint.name))
      {
        result.reason =
          "DriverConfig contains a non-command or state-only joint";

        return result;
      }

      if (!driver_names.insert(
        joint.name).second)
      {
        result.reason =
          "DriverConfig contains duplicate joint names";

        return result;
      }
    }

    if (driver_names != record_names)
    {
      result.reason =
        "calibration record joint set does not exactly match DriverConfig";

      return result;
    }

    DriverConfig candidate =
      config;

    std::size_t applied =
      0U;

    for (const auto & record :
      records)
    {
      const auto one =
        apply_record(
          candidate,
          record);

      if (!one.accepted)
      {
        result.reason =
          "atomic candidate apply failed: " +
          one.reason;

        return result;
      }

      applied +=
        one.applied_joint_count;
    }

    if (
      applied !=
      kExpectedJointCount)
    {
      result.reason =
        "atomic apply count mismatch";

      return result;
    }

    config =
      std::move(candidate);

    result.accepted =
      true;

    result.applied_joint_count =
      applied;

    result.reason =
      "all calibration records atomically applied to DriverConfig";

    return result;
  }


private:
  HardwareCalibrationIntegrationPolicy
    policy_;
};

}  // namespace calibration
}  // namespace encos_driver
