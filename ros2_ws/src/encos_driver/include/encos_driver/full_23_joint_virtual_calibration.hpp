#pragma once

#include <array>
#include <cstddef>
#include <cstdint>
#include <string>
#include <vector>

#include "encos_driver/calibration_request_validation.hpp"
#include "encos_driver/virtual_joint_by_joint_calibration_workflow.hpp"

namespace encos_driver
{
namespace calibration
{

struct VirtualJointAddress
{
  const char * joint_name;
  const char * bus_name;
  std::uint16_t motor_id;
};


struct Full23JointVirtualCalibrationSummary
{
  bool accepted{false};

  std::size_t operation_count{0U};

  std::size_t mapped_joint_count{0U};

  std::size_t direction_calibrated_joint_count{0U};

  std::size_t zero_calibrated_joint_count{0U};

  std::size_t min_limit_calibrated_joint_count{0U};

  std::size_t max_limit_calibrated_joint_count{0U};

  std::size_t validated_joint_count{0U};

  std::size_t verified_joint_count{0U};

  std::size_t virtual_verified_joint_count{0U};

  std::size_t hardware_verified_joint_count{0U};

  std::size_t error_joint_count{0U};

  std::string failed_joint;

  std::string failed_operation;

  std::string reason;
};


class Full23JointVirtualCalibration
{
public:
  [[nodiscard]]
  static const std::array<
    VirtualJointAddress,
    23U> &
  topology()
  {
    static const std::array<
      VirtualJointAddress,
      23U>
        value{{
          {
            "left_ankle_pitch_joint",
            "virtual_can0",
            1U
          },
          {
            "left_ankle_roll_joint",
            "virtual_can0",
            2U
          },
          {
            "left_elbow_joint",
            "virtual_can0",
            3U
          },
          {
            "left_hip_pitch_joint",
            "virtual_can0",
            4U
          },
          {
            "left_hip_roll_joint",
            "virtual_can0",
            5U
          },
          {
            "left_hip_yaw_joint",
            "virtual_can0",
            6U
          },
          {
            "left_knee_joint",
            "virtual_can0",
            7U
          },
          {
            "left_shoulder_pitch_joint",
            "virtual_can0",
            8U
          },
          {
            "left_shoulder_roll_joint",
            "virtual_can0",
            9U
          },
          {
            "left_shoulder_yaw_joint",
            "virtual_can0",
            10U
          },
          {
            "neck_pitch_joint",
            "virtual_can0",
            11U
          },
          {
            "neck_yaw_joint",
            "virtual_can0",
            12U
          },
          {
            "right_ankle_pitch_joint",
            "virtual_can1",
            1U
          },
          {
            "right_ankle_roll_joint",
            "virtual_can1",
            2U
          },
          {
            "right_elbow_joint",
            "virtual_can1",
            3U
          },
          {
            "right_hip_pitch_joint",
            "virtual_can1",
            4U
          },
          {
            "right_hip_roll_joint",
            "virtual_can1",
            5U
          },
          {
            "right_hip_yaw_joint",
            "virtual_can1",
            6U
          },
          {
            "right_knee_joint",
            "virtual_can1",
            7U
          },
          {
            "right_shoulder_pitch_joint",
            "virtual_can1",
            8U
          },
          {
            "right_shoulder_roll_joint",
            "virtual_can1",
            9U
          },
          {
            "right_shoulder_yaw_joint",
            "virtual_can1",
            10U
          },
          {
            "waist_yaw_joint",
            "virtual_can1",
            11U
          }
        }};

    return value;
  }


  [[nodiscard]]
  static bool
  is_state_only_wrist(
    const std::string & joint_name)
  {
    return
      joint_name ==
        "left_wrist_yaw_joint" ||
      joint_name ==
        "right_wrist_yaw_joint";
  }


  [[nodiscard]]
  Full23JointVirtualCalibrationSummary
  run()
  {
    Full23JointVirtualCalibrationSummary
      summary;


    for (const auto & address : topology())
    {
      const std::string joint_name{
        address.joint_name};


      if (!run_one_joint(
        joint_name,
        address.bus_name,
        address.motor_id,
        summary))
      {
        summary.accepted =
          false;

        return summary;
      }
    }


    summarize_records(
      summary);


    summary.accepted =
      summary.operation_count ==
        161U &&
      summary.mapped_joint_count ==
        23U &&
      summary.direction_calibrated_joint_count ==
        23U &&
      summary.zero_calibrated_joint_count ==
        23U &&
      summary.min_limit_calibrated_joint_count ==
        23U &&
      summary.max_limit_calibrated_joint_count ==
        23U &&
      summary.validated_joint_count ==
        23U &&
      summary.verified_joint_count ==
        23U &&
      summary.virtual_verified_joint_count ==
        23U &&
      summary.hardware_verified_joint_count ==
        0U &&
      summary.error_joint_count ==
        0U;


    summary.reason =
      summary.accepted ?
      "all 23 virtual command joints calibrated" :
      "final 23-joint acceptance counts failed";


    return summary;
  }


  [[nodiscard]]
  const VirtualJointByJointCalibrationWorkflow &
  workflow() const noexcept
  {
    return workflow_;
  }


private:
  [[nodiscard]]
  bool
  apply_step(
    ApplyCalibrationStepRequestView request,
    const std::string & expected_state,
    Full23JointVirtualCalibrationSummary & summary)
  {
    const auto result =
      workflow_.apply(
        request);


    ++summary.operation_count;


    if (
      !result.accepted ||
      result.current_state !=
        expected_state)
    {
      summary.failed_joint =
        request.joint_name;

      summary.failed_operation =
        request.operation;

      summary.reason =
        result.message;

      return false;
    }


    return true;
  }


  [[nodiscard]]
  bool
  run_one_joint(
    const std::string & joint_name,
    const std::string & bus_name,
    std::uint16_t motor_id,
    Full23JointVirtualCalibrationSummary & summary)
  {
    {
      ApplyCalibrationStepRequestView
        request;

      request.session_id =
        "full_23_joint_virtual_session";

      request.operation =
        "MAP";

      request.joint_name =
        joint_name;

      request.bus_name_known =
        true;

      request.bus_name =
        bus_name;

      request.motor_id_known =
        true;

      request.motor_id =
        motor_id;

      if (!apply_step(
        request,
        "MAPPED",
        summary))
      {
        return false;
      }
    }


    {
      ApplyCalibrationStepRequestView
        request;

      request.session_id =
        "full_23_joint_virtual_session";

      request.operation =
        "CALIBRATE_DIRECTION";

      request.joint_name =
        joint_name;

      request.ros_reference_deltas =
        {0.05, 0.04, -0.05};

      request.motor_position_deltas =
        {0.04, 0.03, -0.04};

      if (!apply_step(
        request,
        "DIRECTION_CALIBRATED",
        summary))
      {
        return false;
      }
    }


    {
      ApplyCalibrationStepRequestView
        request;

      request.session_id =
        "full_23_joint_virtual_session";

      request.operation =
        "CALIBRATE_ZERO";

      request.joint_name =
        joint_name;

      request.measured_motor_position_known =
        true;

      request.measured_motor_position_rad =
        0.25;

      request.desired_ros_reference_known =
        true;

      request.desired_ros_reference_rad =
        0.0;

      if (!apply_step(
        request,
        "ZERO_CALIBRATED",
        summary))
      {
        return false;
      }
    }


    {
      ApplyCalibrationStepRequestView
        request;

      request.session_id =
        "full_23_joint_virtual_session";

      request.operation =
        "CAPTURE_MINIMUM_LIMIT";

      request.joint_name =
        joint_name;

      request.measured_motor_position_known =
        true;

      request.measured_motor_position_rad =
        -0.75;

      if (!apply_step(
        request,
        "MIN_LIMIT_CALIBRATED",
        summary))
      {
        return false;
      }
    }


    {
      ApplyCalibrationStepRequestView
        request;

      request.session_id =
        "full_23_joint_virtual_session";

      request.operation =
        "CAPTURE_MAXIMUM_LIMIT";

      request.joint_name =
        joint_name;

      request.measured_motor_position_known =
        true;

      request.measured_motor_position_rad =
        1.25;

      if (!apply_step(
        request,
        "MAX_LIMIT_CALIBRATED",
        summary))
      {
        return false;
      }
    }


    {
      ApplyCalibrationStepRequestView
        request;

      request.session_id =
        "full_23_joint_virtual_session";

      request.operation =
        "GENERATE_OPERATING_LIMITS";

      request.joint_name =
        joint_name;

      request.lower_margin_known =
        true;

      request.lower_margin_rad =
        0.05;

      request.upper_margin_known =
        true;

      request.upper_margin_rad =
        0.05;

      if (!apply_step(
        request,
        "VALIDATED",
        summary))
      {
        return false;
      }
    }


    {
      ApplyCalibrationStepRequestView
        request;

      request.session_id =
        "full_23_joint_virtual_session";

      request.operation =
        "VALIDATE";

      request.joint_name =
        joint_name;

      if (!apply_step(
        request,
        "VERIFIED",
        summary))
      {
        return false;
      }
    }


    return true;
  }


  void
  summarize_records(
    Full23JointVirtualCalibrationSummary & summary) const
  {
    for (const auto & address : topology())
    {
      const auto * record =
        workflow_.record(
          address.joint_name);


      if (record == nullptr)
      {
        ++summary.error_joint_count;
        continue;
      }


      if (
        record->mapping_status ==
          MappingStatus::MAPPED)
      {
        ++summary.mapped_joint_count;
      }


      if (
        record->direction_sign.
          has_value())
      {
        ++summary.
          direction_calibrated_joint_count;
      }


      if (
        record->encoder_zero.
          has_value() &&
        record->ros_zero.
          has_value() &&
        record->zero_offset.
          has_value())
      {
        ++summary.
          zero_calibrated_joint_count;
      }


      if (
        record->mechanical_min.
          has_value())
      {
        ++summary.
          min_limit_calibrated_joint_count;
      }


      if (
        record->mechanical_max.
          has_value())
      {
        ++summary.
          max_limit_calibrated_joint_count;
      }


      if (
        record->validation_state ==
          ValidationState::VALID)
      {
        ++summary.
          validated_joint_count;
      }


      if (
        record->calibration_state ==
          CalibrationState::VERIFIED)
      {
        ++summary.
          verified_joint_count;
      }


      if (
        record->verification_state ==
          VerificationState::VIRTUAL_VERIFIED)
      {
        ++summary.
          virtual_verified_joint_count;
      }


      if (
        VirtualJointByJointCalibrationWorkflow::
          hardware_verified(
            *record))
      {
        ++summary.
          hardware_verified_joint_count;
      }


      if (
        record->calibration_state ==
          CalibrationState::ERROR)
      {
        ++summary.
          error_joint_count;
      }
    }
  }


  VirtualJointByJointCalibrationWorkflow
    workflow_;
};

}  // namespace calibration
}  // namespace encos_driver
