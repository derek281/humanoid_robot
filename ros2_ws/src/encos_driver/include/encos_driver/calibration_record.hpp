#pragma once

#include <cmath>
#include <cstdint>
#include <optional>
#include <string>

namespace encos_driver
{
namespace calibration
{

inline constexpr std::uint32_t kCalibrationSchemaVersion = 1U;

enum class MappingStatus
{
  UNMAPPED,
  MAPPED
};

enum class CalibrationState
{
  UNINITIALIZED,
  NOT_MAPPED,
  MAPPED,
  DIRECTION_CALIBRATED,
  ZERO_CALIBRATED,
  MIN_LIMIT_CALIBRATED,
  MAX_LIMIT_CALIBRATED,
  VALIDATED,
  VERIFIED,
  ERROR
};

enum class ValidationState
{
  NOT_VALIDATED,
  VALID,
  INVALID
};

enum class VerificationState
{
  NOT_VERIFIED,
  VIRTUAL_VERIFIED,
  HARDWARE_VERIFIED,
  FAILED
};

struct CalibrationRecord
{
  // -----------------------------------------------------------
  // Identity
  // -----------------------------------------------------------

  std::string joint_name;

  // Unknown until joint <-> physical motor mapping is established.
  std::optional<std::string> bus_name;
  std::optional<std::uint16_t> motor_id;

  MappingStatus mapping_status{MappingStatus::UNMAPPED};

  // -----------------------------------------------------------
  // Direction
  // -----------------------------------------------------------

  // Valid values when known: -1 or +1.
  std::optional<int> direction_sign;

  // -----------------------------------------------------------
  // Zero relationship
  //
  // All position values in this structure are radians.
  //
  // encoder_zero:
  //   Motor-side decoded position at the captured zero reference.
  //
  // ros_zero:
  //   Desired ROS joint coordinate at that same physical pose.
  //
  // zero_offset:
  //   Additive term b in:
  //
  //       q_ros = direction_sign * q_motor + zero_offset
  // -----------------------------------------------------------

  std::optional<double> encoder_zero;
  std::optional<double> ros_zero;
  std::optional<double> zero_offset;

  // -----------------------------------------------------------
  // Physical mechanical envelope [rad]
  // -----------------------------------------------------------

  std::optional<double> mechanical_min;
  std::optional<double> mechanical_max;

  // -----------------------------------------------------------
  // Runtime software operating envelope [rad]
  // -----------------------------------------------------------

  std::optional<double> operating_min;
  std::optional<double> operating_max;

  // -----------------------------------------------------------
  // State tracking
  // -----------------------------------------------------------

  CalibrationState calibration_state{
    CalibrationState::UNINITIALIZED};

  ValidationState validation_state{
    ValidationState::NOT_VALIDATED};

  VerificationState verification_state{
    VerificationState::NOT_VERIFIED};

  // ISO-8601 timestamp when persisted/updated.
  std::optional<std::string> timestamp;

  std::uint32_t schema_version{
    kCalibrationSchemaVersion};

  // -----------------------------------------------------------
  // Helpers
  // -----------------------------------------------------------

  [[nodiscard]]
  bool mapping_complete() const noexcept
  {
    return
      mapping_status == MappingStatus::MAPPED &&
      bus_name.has_value() &&
      !bus_name->empty() &&
      motor_id.has_value();
  }

  [[nodiscard]]
  bool direction_known() const noexcept
  {
    return
      direction_sign.has_value() &&
      (*direction_sign == -1 || *direction_sign == 1);
  }

  [[nodiscard]]
  bool zero_known() const noexcept
  {
    return
      encoder_zero.has_value() &&
      ros_zero.has_value() &&
      zero_offset.has_value() &&
      std::isfinite(*encoder_zero) &&
      std::isfinite(*ros_zero) &&
      std::isfinite(*zero_offset);
  }

  [[nodiscard]]
  bool mechanical_limits_valid() const noexcept
  {
    return
      mechanical_min.has_value() &&
      mechanical_max.has_value() &&
      std::isfinite(*mechanical_min) &&
      std::isfinite(*mechanical_max) &&
      *mechanical_min < *mechanical_max;
  }

  [[nodiscard]]
  bool operating_limits_valid() const noexcept
  {
    if (
      !operating_min.has_value() ||
      !operating_max.has_value() ||
      !std::isfinite(*operating_min) ||
      !std::isfinite(*operating_max) ||
      *operating_min >= *operating_max)
    {
      return false;
    }

    if (
      mechanical_min.has_value() &&
      mechanical_max.has_value())
    {
      if (
        *operating_min < *mechanical_min ||
        *operating_max > *mechanical_max)
      {
        return false;
      }
    }

    return true;
  }

  [[nodiscard]]
  bool hardware_verified() const noexcept
  {
    return
      verification_state ==
      VerificationState::HARDWARE_VERIFIED;
  }

  [[nodiscard]]
  bool virtual_verified() const noexcept
  {
    return
      verification_state ==
      VerificationState::VIRTUAL_VERIFIED;
  }
};


// ------------------------------------------------------------------
// String helpers.
// These keep persistence/UI representations independent from
// numeric enum values.
// ------------------------------------------------------------------

inline const char * to_string(
  MappingStatus value) noexcept
{
  switch (value) {
    case MappingStatus::UNMAPPED:
      return "UNMAPPED";

    case MappingStatus::MAPPED:
      return "MAPPED";
  }

  return "UNMAPPED";
}


inline const char * to_string(
  CalibrationState value) noexcept
{
  switch (value) {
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

  return "ERROR";
}


inline const char * to_string(
  ValidationState value) noexcept
{
  switch (value) {
    case ValidationState::NOT_VALIDATED:
      return "NOT_VALIDATED";

    case ValidationState::VALID:
      return "VALID";

    case ValidationState::INVALID:
      return "INVALID";
  }

  return "INVALID";
}


inline const char * to_string(
  VerificationState value) noexcept
{
  switch (value) {
    case VerificationState::NOT_VERIFIED:
      return "NOT_VERIFIED";

    case VerificationState::VIRTUAL_VERIFIED:
      return "VIRTUAL_VERIFIED";

    case VerificationState::HARDWARE_VERIFIED:
      return "HARDWARE_VERIFIED";

    case VerificationState::FAILED:
      return "FAILED";
  }

  return "FAILED";
}

}  // namespace calibration
}  // namespace encos_driver
