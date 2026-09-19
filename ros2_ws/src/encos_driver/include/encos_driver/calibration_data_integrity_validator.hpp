#pragma once

#include <cmath>
#include <cstddef>
#include <cstdint>
#include <optional>
#include <set>
#include <string>
#include <unordered_set>
#include <utility>
#include <vector>

#include "encos_driver/bumpless_calibration_command_initialization.hpp"
#include "encos_driver/calibration_record.hpp"

namespace encos_driver
{
namespace calibration
{

struct CalibrationDataIntegrityResult
{
  bool valid{false};
  std::string code;
  std::string message;
};


class CalibrationDataIntegrityValidator
{
public:
  [[nodiscard]]
  CalibrationDataIntegrityResult
  validate_record(
    const CalibrationRecord & record,
    bool allow_hardware_verified = false) const
  {
    if (!is_command_joint(
      record.joint_name))
    {
      return fail(
        "UNKNOWN_OR_STATE_ONLY_JOINT",
        "record joint_name is not one of the 23 command joints");
    }


    if (record.schema_version != 1U)
    {
      return fail(
        "INVALID_SCHEMA_VERSION",
        "record schema_version must equal 1");
    }


    if (
      record.mapping_status ==
        MappingStatus::MAPPED)
    {
      if (
        !record.bus_name.has_value() ||
        record.bus_name->empty())
      {
        return fail(
          "MAPPED_WITHOUT_BUS",
          "mapped record requires bus_name");
      }

      if (!record.motor_id.has_value())
      {
        return fail(
          "MAPPED_WITHOUT_MOTOR_ID",
          "mapped record requires motor_id");
      }

      if (
        record.calibration_state ==
          CalibrationState::NOT_MAPPED ||
        record.calibration_state ==
          CalibrationState::UNINITIALIZED)
      {
        return fail(
          "MAPPING_STATE_INCONSISTENCY",
          "mapped record cannot be in NOT_MAPPED/UNINITIALIZED");
      }
    }
    else
    {
      if (
        record.bus_name.has_value() ||
        record.motor_id.has_value())
      {
        return fail(
          "UNMAPPED_HAS_PHYSICAL_IDENTITY",
          "unmapped record cannot carry bus/motor identity");
      }

      if (
        record.calibration_state !=
          CalibrationState::NOT_MAPPED &&
        record.calibration_state !=
          CalibrationState::UNINITIALIZED)
      {
        return fail(
          "MAPPING_STATE_INCONSISTENCY",
          "unmapped record has advanced calibration state");
      }
    }


    if (
      record.direction_sign.has_value() &&
      *record.direction_sign != -1 &&
      *record.direction_sign != 1)
    {
      return fail(
        "INVALID_DIRECTION_SIGN",
        "direction_sign must be exactly -1 or +1");
    }


    const auto finite_optional =
      [](
        const std::optional<double> & value)
      {
        return
          !value.has_value() ||
          std::isfinite(
            *value);
      };


    if (!finite_optional(
      record.encoder_zero))
    {
      return fail(
        "NONFINITE_ENCODER_ZERO",
        "encoder_zero must be finite");
    }

    if (!finite_optional(
      record.ros_zero))
    {
      return fail(
        "NONFINITE_ROS_ZERO",
        "ros_zero must be finite");
    }

    if (!finite_optional(
      record.zero_offset))
    {
      return fail(
        "NONFINITE_ZERO_OFFSET",
        "zero_offset must be finite");
    }

    if (!finite_optional(
      record.mechanical_min) ||
        !finite_optional(
          record.mechanical_max))
    {
      return fail(
        "NONFINITE_MECHANICAL_LIMIT",
        "mechanical limits must be finite");
    }

    if (!finite_optional(
      record.operating_min) ||
        !finite_optional(
          record.operating_max))
    {
      return fail(
        "NONFINITE_OPERATING_LIMIT",
        "operating limits must be finite");
    }


    if (
      record.mechanical_min.has_value() &&
      record.mechanical_max.has_value() &&
      !(
        *record.mechanical_min <
        *record.mechanical_max))
    {
      return fail(
        "REVERSED_MECHANICAL_LIMITS",
        "mechanical_min must be less than mechanical_max");
    }


    if (
      record.operating_min.has_value() &&
      record.operating_max.has_value() &&
      !(
        *record.operating_min <
        *record.operating_max))
    {
      return fail(
        "REVERSED_OPERATING_LIMITS",
        "operating_min must be less than operating_max");
    }


    if (
      record.mechanical_min.has_value() &&
      record.operating_min.has_value() &&
      !(
        *record.mechanical_min <
        *record.operating_min))
    {
      return fail(
        "OPERATING_MIN_OUTSIDE_MECHANICAL",
        "operating_min must be strictly above mechanical_min");
    }


    if (
      record.mechanical_max.has_value() &&
      record.operating_max.has_value() &&
      !(
        *record.operating_max <
        *record.mechanical_max))
    {
      return fail(
        "OPERATING_MAX_OUTSIDE_MECHANICAL",
        "operating_max must be strictly below mechanical_max");
    }


    if (requires_direction(
      record.calibration_state))
    {
      if (!record.direction_sign.has_value())
      {
        return fail(
          "MISSING_DIRECTION",
          "advanced calibration state requires direction_sign");
      }
    }


    if (requires_zero(
      record.calibration_state))
    {
      if (
        !record.encoder_zero.has_value() ||
        !record.ros_zero.has_value() ||
        !record.zero_offset.has_value())
      {
        return fail(
          "MISSING_ZERO_FIELDS",
          "advanced calibration state requires zero fields");
      }
    }


    if (requires_minimum(
      record.calibration_state) &&
      !record.mechanical_min.has_value())
    {
      return fail(
        "MISSING_MECHANICAL_MIN",
        "advanced calibration state requires mechanical_min");
    }


    if (requires_maximum(
      record.calibration_state) &&
      !record.mechanical_max.has_value())
    {
      return fail(
        "MISSING_MECHANICAL_MAX",
        "advanced calibration state requires mechanical_max");
    }


    if (requires_validated(
      record.calibration_state))
    {
      if (
        !record.operating_min.has_value() ||
        !record.operating_max.has_value())
      {
        return fail(
          "MISSING_OPERATING_LIMITS",
          "VALIDATED/VERIFIED requires operating limits");
      }

      if (
        record.validation_state !=
          ValidationState::VALID)
      {
        return fail(
          "VALIDATED_WITHOUT_VALIDATION_VALID",
          "VALIDATED/VERIFIED requires validation_state=VALID");
      }
    }
    else
    {
      if (
        record.validation_state ==
          ValidationState::VALID)
      {
        return fail(
          "PREMATURE_VALIDATION_STATE",
          "non-VALIDATED state cannot claim validation_state=VALID");
      }
    }


    if (
      record.calibration_state ==
        CalibrationState::VERIFIED)
    {
      if (
        record.verification_state !=
          VerificationState::VIRTUAL_VERIFIED &&
        record.verification_state !=
          VerificationState::HARDWARE_VERIFIED)
      {
        return fail(
          "VERIFIED_WITHOUT_VERIFICATION_STATE",
          "VERIFIED requires virtual or hardware verification state");
      }
    }
    else
    {
      if (
        record.verification_state !=
          VerificationState::NOT_VERIFIED)
      {
        return fail(
          "VERIFICATION_STATE_WITHOUT_VERIFIED",
          "non-VERIFIED record cannot claim verification");
      }
    }


    if (
      !allow_hardware_verified &&
      record.verification_state ==
        VerificationState::HARDWARE_VERIFIED)
    {
      return fail(
        "HARDWARE_VERIFIED_IN_VIRTUAL_MODE",
        "virtual qualification cannot claim HARDWARE_VERIFIED");
    }


    return pass();
  }


  [[nodiscard]]
  CalibrationDataIntegrityResult
  validate_database(
    const std::vector<CalibrationRecord> & records,
    bool allow_hardware_verified = false) const
  {
    const auto & command_order =
      BumplessCalibrationCommandInitialization::
        command_joint_order();


    if (
      records.size() !=
        command_order.size())
    {
      return fail(
        "WRONG_RECORD_COUNT",
        "database must contain exactly 23 records");
    }


    std::unordered_set<std::string>
      expected_joints(
        command_order.begin(),
        command_order.end());


    std::unordered_set<std::string>
      seen_joints;


    std::set<
      std::pair<
        std::string,
        std::uint16_t>>
          seen_addresses;


    for (const auto & record : records)
    {
      const auto record_result =
        validate_record(
          record,
          allow_hardware_verified);


      if (!record_result.valid)
      {
        return record_result;
      }


      if (
        expected_joints.count(
          record.joint_name) == 0U)
      {
        return fail(
          "UNKNOWN_JOINT",
          "database contains unknown/state-only joint");
      }


      if (
        !seen_joints.insert(
          record.joint_name).second)
      {
        return fail(
          "DUPLICATE_JOINT_NAME",
          "database contains duplicate joint_name");
      }


      if (
        record.mapping_status ==
          MappingStatus::MAPPED &&
        record.bus_name.has_value() &&
        record.motor_id.has_value())
      {
        const auto address =
          std::make_pair(
            *record.bus_name,
            *record.motor_id);


        if (
          !seen_addresses.insert(
            address).second)
        {
          return fail(
            "DUPLICATE_MOTOR_ADDRESS",
            "database contains duplicate bus/motor address");
        }
      }
    }


    if (
      seen_joints !=
        expected_joints)
    {
      return fail(
        "COMMAND_JOINT_SET_MISMATCH",
        "database joint set does not exactly match 23 command joints");
    }


    return pass();
  }


private:
  [[nodiscard]]
  static bool
  is_command_joint(
    const std::string & joint_name)
  {
    const auto & order =
      BumplessCalibrationCommandInitialization::
        command_joint_order();

    for (const auto & candidate : order)
    {
      if (candidate == joint_name)
      {
        return true;
      }
    }

    return false;
  }


  [[nodiscard]]
  static bool
  requires_direction(
    CalibrationState state) noexcept
  {
    return
      state ==
        CalibrationState::DIRECTION_CALIBRATED ||
      state ==
        CalibrationState::ZERO_CALIBRATED ||
      state ==
        CalibrationState::MIN_LIMIT_CALIBRATED ||
      state ==
        CalibrationState::MAX_LIMIT_CALIBRATED ||
      state ==
        CalibrationState::VALIDATED ||
      state ==
        CalibrationState::VERIFIED;
  }


  [[nodiscard]]
  static bool
  requires_zero(
    CalibrationState state) noexcept
  {
    return
      state ==
        CalibrationState::ZERO_CALIBRATED ||
      state ==
        CalibrationState::MIN_LIMIT_CALIBRATED ||
      state ==
        CalibrationState::MAX_LIMIT_CALIBRATED ||
      state ==
        CalibrationState::VALIDATED ||
      state ==
        CalibrationState::VERIFIED;
  }


  [[nodiscard]]
  static bool
  requires_minimum(
    CalibrationState state) noexcept
  {
    return
      state ==
        CalibrationState::MIN_LIMIT_CALIBRATED ||
      state ==
        CalibrationState::MAX_LIMIT_CALIBRATED ||
      state ==
        CalibrationState::VALIDATED ||
      state ==
        CalibrationState::VERIFIED;
  }


  [[nodiscard]]
  static bool
  requires_maximum(
    CalibrationState state) noexcept
  {
    return
      state ==
        CalibrationState::MAX_LIMIT_CALIBRATED ||
      state ==
        CalibrationState::VALIDATED ||
      state ==
        CalibrationState::VERIFIED;
  }


  [[nodiscard]]
  static bool
  requires_validated(
    CalibrationState state) noexcept
  {
    return
      state ==
        CalibrationState::VALIDATED ||
      state ==
        CalibrationState::VERIFIED;
  }


  [[nodiscard]]
  static CalibrationDataIntegrityResult
  pass()
  {
    return {
      true,
      "OK",
      "calibration data integrity valid"
    };
  }


  [[nodiscard]]
  static CalibrationDataIntegrityResult
  fail(
    const std::string & code,
    const std::string & message)
  {
    return {
      false,
      code,
      message
    };
  }
};

}  // namespace calibration
}  // namespace encos_driver
