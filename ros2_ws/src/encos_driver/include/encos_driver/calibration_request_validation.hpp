#pragma once

#include <algorithm>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <string>
#include <vector>

#include "encos_driver/generated_virtual_motor_manifest.hpp"

namespace encos_driver
{
namespace calibration
{

struct RequestValidationResult
{
  bool accepted{false};

  std::string reason;
};


struct StartCalibrationSessionRequestView
{
  std::string requested_mode;

  std::string requested_joint;
};


struct EndCalibrationSessionRequestView
{
  std::string session_id;

  bool save_before_close{false};
};


struct ApplyCalibrationStepRequestView
{
  std::string session_id;

  std::string operation;

  std::string joint_name;

  bool bus_name_known{false};

  std::string bus_name;

  bool motor_id_known{false};

  std::uint16_t motor_id{0U};

  std::vector<double>
    ros_reference_deltas;

  std::vector<double>
    motor_position_deltas;

  bool measured_motor_position_known{
    false};

  double measured_motor_position_rad{
    0.0};

  bool desired_ros_reference_known{
    false};

  double desired_ros_reference_rad{
    0.0};

  bool lower_margin_known{false};

  double lower_margin_rad{0.0};

  bool upper_margin_known{false};

  double upper_margin_rad{0.0};
};


struct SaveCalibrationDatabaseRequestView
{
  std::string session_id;
};


struct CreateCalibrationBackupRequestView
{
  std::string session_id;

  std::string label;
};


struct RestoreCalibrationBackupRequestView
{
  std::string session_id;

  std::string backup_path;

  bool create_rollback_point{false};
};


struct RollbackCalibrationDatabaseRequestView
{
  std::string session_id;
};


struct ResetCalibrationJointRequestView
{
  std::string session_id;

  std::string joint_name;

  bool confirm_reset{false};
};


class CalibrationRequestValidation
{
public:
  static constexpr std::size_t
    kExpectedCommandJointCount =
      23U;

  static constexpr std::size_t
    kMinimumDirectionSamples =
      3U;

  static constexpr std::size_t
    kMaxSessionIdLength =
      128U;

  static constexpr std::size_t
    kMaxBackupLabelLength =
      80U;

  static constexpr std::size_t
    kMaxPathLength =
      4096U;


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
  static bool session_id_valid(
    const std::string & session_id)
  {
    if (session_id.empty())
    {
      return false;
    }

    if (
      session_id.size() >
      kMaxSessionIdLength)
    {
      return false;
    }

    if (!is_alnum(
      session_id.front()))
    {
      return false;
    }

    for (const char c :
      session_id)
    {
      if (
        is_alnum(c) ||
        c == '.' ||
        c == '_' ||
        c == '-')
      {
        continue;
      }

      return false;
    }

    return true;
  }


  [[nodiscard]]
  static bool backup_label_valid(
    const std::string & label)
  {
    if (
      label.size() >
      kMaxBackupLabelLength)
    {
      return false;
    }

    for (const char c :
      label)
    {
      if (
        is_alnum(c) ||
        c == '.' ||
        c == '_' ||
        c == '-')
      {
        continue;
      }

      return false;
    }

    return true;
  }


  [[nodiscard]]
  static bool restore_path_valid(
    const std::string & path)
  {
    if (path.empty())
    {
      return false;
    }

    if (
      path.size() >
      kMaxPathLength)
    {
      return false;
    }

    if (path.front() != '/')
    {
      return false;
    }

    if (
      path.find('\0') !=
      std::string::npos)
    {
      return false;
    }

    if (
      path.find("/../") !=
        std::string::npos ||
      (
        path.size() >= 3U &&
        path.compare(
          path.size() - 3U,
          3U,
          "/..") == 0))
    {
      return false;
    }

    constexpr const char *
      kYamlSuffix =
        ".yaml";

    if (
      path.size() <
      std::char_traits<char>::
        length(kYamlSuffix))
    {
      return false;
    }

    return
      path.compare(
        path.size() -
          std::char_traits<char>::
            length(kYamlSuffix),
        std::char_traits<char>::
          length(kYamlSuffix),
        kYamlSuffix) == 0;
  }


  [[nodiscard]]
  static bool all_finite(
    const std::vector<double> & values)
  {
    return
      std::all_of(
        values.begin(),
        values.end(),
        [](double value)
        {
          return std::isfinite(
            value);
        });
  }


  [[nodiscard]]
  static RequestValidationResult
  validate_start_session(
    const StartCalibrationSessionRequestView &
      request)
  {
    if (
      request.requested_mode !=
        "VIRTUAL" &&
      request.requested_mode !=
        "HARDWARE")
    {
      return reject(
        "requested_mode must be VIRTUAL or HARDWARE");
    }

    if (
      !request.requested_joint.empty() &&
      !joint_is_command_joint(
        request.requested_joint))
    {
      return reject(
        "requested_joint must be empty or one of the 23 command joints");
    }

    return accept(
      "start-session request valid");
  }


  [[nodiscard]]
  static RequestValidationResult
  validate_end_session(
    const EndCalibrationSessionRequestView &
      request)
  {
    if (!session_id_valid(
      request.session_id))
    {
      return reject(
        "invalid session_id");
    }

    return accept(
      "end-session request valid");
  }


  [[nodiscard]]
  static RequestValidationResult
  validate_apply_step(
    const ApplyCalibrationStepRequestView &
      request)
  {
    if (!session_id_valid(
      request.session_id))
    {
      return reject(
        "invalid session_id");
    }

    if (!joint_is_command_joint(
      request.joint_name))
    {
      return reject(
        "joint_name must be one of the 23 command joints");
    }

    if (!known_flag_consistency(
      request))
    {
      return reject(
        "known-flag and payload defaults are inconsistent");
    }

    if (
      request.operation ==
      "MAP")
    {
      return validate_map(
        request);
    }

    if (
      request.operation ==
      "CALIBRATE_DIRECTION")
    {
      return validate_direction(
        request);
    }

    // Explicit operator-selected direction plus zero, committed as one operation.
    // With the existing service layout, ros_reference_deltas carries one sign;
    // it is NOT a measured displacement sample for this operation.
    if (request.operation == "SET_DIRECTION_AND_ZERO")
    {
      if (request.ros_reference_deltas.size() != 1U ||
        (request.ros_reference_deltas[0] != -1.0 && request.ros_reference_deltas[0] != 1.0) ||
        !request.motor_position_deltas.empty())
      {
        return reject("SET_DIRECTION_AND_ZERO requires one selected direction (-1 or +1)");
      }
      auto zero_request = request;
      zero_request.ros_reference_deltas.clear();
      return validate_zero(zero_request);
    }

    if (
      request.operation ==
      "CALIBRATE_ZERO")
    {
      return validate_zero(
        request);
    }

    if (
      request.operation ==
      "CAPTURE_MINIMUM_LIMIT")
    {
      return validate_endpoint(
        request,
        "minimum-limit request valid");
    }

    if (
      request.operation ==
      "CAPTURE_MAXIMUM_LIMIT")
    {
      return validate_endpoint(
        request,
        "maximum-limit request valid");
    }

    if (
      request.operation ==
      "GENERATE_OPERATING_LIMITS")
    {
      return validate_operating_limits(
        request);
    }

    if (
      request.operation ==
      "VALIDATE")
    {
      if (!payload_empty(
        request))
      {
        return reject(
          "VALIDATE must not contain operation payload");
      }

      return accept(
        "validate request valid");
    }

    return reject(
      "unsupported calibration operation");
  }


  [[nodiscard]]
  static RequestValidationResult
  validate_save(
    const SaveCalibrationDatabaseRequestView &
      request)
  {
    if (!session_id_valid(
      request.session_id))
    {
      return reject(
        "invalid session_id");
    }

    return accept(
      "save request valid");
  }


  [[nodiscard]]
  static RequestValidationResult
  validate_backup(
    const CreateCalibrationBackupRequestView &
      request)
  {
    if (!session_id_valid(
      request.session_id))
    {
      return reject(
        "invalid session_id");
    }

    if (!backup_label_valid(
      request.label))
    {
      return reject(
        "invalid backup label");
    }

    return accept(
      "backup request valid");
  }


  [[nodiscard]]
  static RequestValidationResult
  validate_restore(
    const RestoreCalibrationBackupRequestView &
      request)
  {
    if (!session_id_valid(
      request.session_id))
    {
      return reject(
        "invalid session_id");
    }

    if (!restore_path_valid(
      request.backup_path))
    {
      return reject(
        "invalid backup_path");
    }

    if (!request.create_rollback_point)
    {
      return reject(
        "restore requires create_rollback_point=true");
    }

    return accept(
      "restore request valid");
  }


  [[nodiscard]]
  static RequestValidationResult
  validate_rollback(
    const RollbackCalibrationDatabaseRequestView &
      request)
  {
    if (!session_id_valid(
      request.session_id))
    {
      return reject(
        "invalid session_id");
    }

    return accept(
      "rollback request valid");
  }


  [[nodiscard]]
  static RequestValidationResult
  validate_reset_joint(
    const ResetCalibrationJointRequestView &
      request)
  {
    if (!session_id_valid(
      request.session_id))
    {
      return reject(
        "invalid session_id");
    }

    if (!joint_is_command_joint(
      request.joint_name))
    {
      return reject(
        "reset target must be one of the 23 command joints");
    }

    if (!request.confirm_reset)
    {
      return reject(
        "reset requires confirm_reset=true");
    }

    return accept(
      "reset-joint request valid");
  }


private:
  [[nodiscard]]
  static bool is_alnum(
    char c)
  {
    return
      (c >= 'a' && c <= 'z') ||
      (c >= 'A' && c <= 'Z') ||
      (c >= '0' && c <= '9');
  }


  [[nodiscard]]
  static RequestValidationResult
  accept(
    const std::string & reason)
  {
    return {
      true,
      reason
    };
  }


  [[nodiscard]]
  static RequestValidationResult
  reject(
    const std::string & reason)
  {
    return {
      false,
      reason
    };
  }


  [[nodiscard]]
  static bool known_flag_consistency(
    const ApplyCalibrationStepRequestView &
      request)
  {
    if (
      !request.bus_name_known &&
      !request.bus_name.empty())
    {
      return false;
    }

    if (
      !request.motor_id_known &&
      request.motor_id != 0U)
    {
      return false;
    }

    if (
      !request.measured_motor_position_known &&
      request.measured_motor_position_rad !=
        0.0)
    {
      return false;
    }

    if (
      !request.desired_ros_reference_known &&
      request.desired_ros_reference_rad !=
        0.0)
    {
      return false;
    }

    if (
      !request.lower_margin_known &&
      request.lower_margin_rad !=
        0.0)
    {
      return false;
    }

    if (
      !request.upper_margin_known &&
      request.upper_margin_rad !=
        0.0)
    {
      return false;
    }

    return true;
  }


  [[nodiscard]]
  static bool mapping_payload_used(
    const ApplyCalibrationStepRequestView &
      request)
  {
    return
      request.bus_name_known ||
      !request.bus_name.empty() ||
      request.motor_id_known ||
      request.motor_id != 0U;
  }


  [[nodiscard]]
  static bool direction_payload_used(
    const ApplyCalibrationStepRequestView &
      request)
  {
    return
      !request.ros_reference_deltas.empty() ||
      !request.motor_position_deltas.empty();
  }


  [[nodiscard]]
  static bool measured_payload_used(
    const ApplyCalibrationStepRequestView &
      request)
  {
    return
      request.measured_motor_position_known ||
      request.measured_motor_position_rad !=
        0.0;
  }


  [[nodiscard]]
  static bool desired_payload_used(
    const ApplyCalibrationStepRequestView &
      request)
  {
    return
      request.desired_ros_reference_known ||
      request.desired_ros_reference_rad !=
        0.0;
  }


  [[nodiscard]]
  static bool margin_payload_used(
    const ApplyCalibrationStepRequestView &
      request)
  {
    return
      request.lower_margin_known ||
      request.lower_margin_rad !=
        0.0 ||
      request.upper_margin_known ||
      request.upper_margin_rad !=
        0.0;
  }


  [[nodiscard]]
  static bool payload_empty(
    const ApplyCalibrationStepRequestView &
      request)
  {
    return
      !mapping_payload_used(request) &&
      !direction_payload_used(request) &&
      !measured_payload_used(request) &&
      !desired_payload_used(request) &&
      !margin_payload_used(request);
  }


  [[nodiscard]]
  static RequestValidationResult
  validate_map(
    const ApplyCalibrationStepRequestView &
      request)
  {
    if (
      !request.bus_name_known ||
      request.bus_name.empty())
    {
      return reject(
        "MAP requires known non-empty bus_name");
    }

    if (!request.motor_id_known)
    {
      return reject(
        "MAP requires known motor_id");
    }

    if (
      direction_payload_used(request) ||
      measured_payload_used(request) ||
      desired_payload_used(request) ||
      margin_payload_used(request))
    {
      return reject(
        "MAP contains forbidden extra payload");
    }

    return accept(
      "mapping request valid");
  }


  [[nodiscard]]
  static RequestValidationResult
  validate_direction(
    const ApplyCalibrationStepRequestView &
      request)
  {
    if (
      mapping_payload_used(request) ||
      measured_payload_used(request) ||
      desired_payload_used(request) ||
      margin_payload_used(request))
    {
      return reject(
        "CALIBRATE_DIRECTION contains forbidden extra payload");
    }

    if (
      request.ros_reference_deltas.size() <
      kMinimumDirectionSamples)
    {
      return reject(
        "CALIBRATE_DIRECTION requires at least 3 samples");
    }

    if (
      request.ros_reference_deltas.size() !=
      request.motor_position_deltas.size())
    {
      return reject(
        "direction sample arrays must have equal length");
    }

    if (
      !all_finite(
        request.ros_reference_deltas) ||
      !all_finite(
        request.motor_position_deltas))
    {
      return reject(
        "direction samples must be finite");
    }

    return accept(
      "direction-calibration request valid");
  }


  [[nodiscard]]
  static RequestValidationResult
  validate_zero(
    const ApplyCalibrationStepRequestView &
      request)
  {
    if (
      mapping_payload_used(request) ||
      direction_payload_used(request) ||
      margin_payload_used(request))
    {
      return reject(
        "CALIBRATE_ZERO contains forbidden extra payload");
    }

    if (
      !request.measured_motor_position_known ||
      !request.desired_ros_reference_known)
    {
      return reject(
        "CALIBRATE_ZERO requires measured motor and desired ROS reference");
    }

    if (
      !std::isfinite(
        request.measured_motor_position_rad) ||
      !std::isfinite(
        request.desired_ros_reference_rad))
    {
      return reject(
        "zero-calibration values must be finite");
    }

    return accept(
      "zero-calibration request valid");
  }


  [[nodiscard]]
  static RequestValidationResult
  validate_endpoint(
    const ApplyCalibrationStepRequestView &
      request,
    const std::string & success_reason)
  {
    if (
      mapping_payload_used(request) ||
      direction_payload_used(request) ||
      desired_payload_used(request) ||
      margin_payload_used(request))
    {
      return reject(
        "limit capture contains forbidden extra payload");
    }

    if (!request.measured_motor_position_known)
    {
      return reject(
        "limit capture requires measured_motor_position");
    }

    if (!std::isfinite(
      request.measured_motor_position_rad))
    {
      return reject(
        "limit capture measurement must be finite");
    }

    return accept(
      success_reason);
  }


  [[nodiscard]]
  static RequestValidationResult
  validate_operating_limits(
    const ApplyCalibrationStepRequestView &
      request)
  {
    if (
      mapping_payload_used(request) ||
      direction_payload_used(request) ||
      measured_payload_used(request) ||
      desired_payload_used(request))
    {
      return reject(
        "GENERATE_OPERATING_LIMITS contains forbidden extra payload");
    }

    if (
      !request.lower_margin_known ||
      !request.upper_margin_known)
    {
      return reject(
        "operating-limit generation requires both margins");
    }

    if (
      !std::isfinite(
        request.lower_margin_rad) ||
      !std::isfinite(
        request.upper_margin_rad))
    {
      return reject(
        "operating-limit margins must be finite");
    }

    if (
      request.lower_margin_rad <= 0.0 ||
      request.upper_margin_rad <= 0.0)
    {
      return reject(
        "operating-limit margins must be positive");
    }

    return accept(
      "operating-limit generation request valid");
  }
};

}  // namespace calibration
}  // namespace encos_driver
