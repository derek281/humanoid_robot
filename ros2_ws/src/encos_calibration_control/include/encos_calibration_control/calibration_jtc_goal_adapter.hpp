#pragma once

#include <array>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <limits>
#include <optional>
#include <string>
#include <vector>

#include "builtin_interfaces/msg/duration.hpp"
#include "control_msgs/action/follow_joint_trajectory.hpp"
#include "trajectory_msgs/msg/joint_trajectory_point.hpp"

#include "encos_driver/bumpless_calibration_command_initialization.hpp"
#include "encos_driver/selected_joint_trajectory_builder.hpp"

namespace encos_calibration_control
{

class CalibrationJtcGoalAdapter
{
public:
  using Action =
    control_msgs::action::
      FollowJointTrajectory;

  using Goal =
    Action::Goal;


  [[nodiscard]]
  static bool
  canonical_joint_order(
    const std::array<std::string, 23> &
      names)
  {
    const auto & expected =
      encos_driver::calibration::
        BumplessCalibrationCommandInitialization::
          command_joint_order();

    for (
      std::size_t i = 0U;
      i < expected.size();
      ++i)
    {
      if (names[i] != expected[i])
      {
        return false;
      }
    }

    return true;
  }


  template<typename ArrayT>
  [[nodiscard]]
  static bool all_finite(
    const ArrayT & values)
  {
    for (const auto value : values)
    {
      if (!std::isfinite(
        static_cast<double>(value)))
      {
        return false;
      }
    }

    return true;
  }


  [[nodiscard]]
  static bool trajectory_valid(
    const encos_driver::calibration::
      SelectedJointTrajectory &
        trajectory)
  {
    if (!trajectory.accepted)
    {
      return false;
    }

    if (!canonical_joint_order(
      trajectory.joint_names))
    {
      return false;
    }

    for (const auto & name :
      trajectory.joint_names)
    {
      if (
        name ==
          "left_wrist_yaw_joint" ||
        name ==
          "right_wrist_yaw_joint")
      {
        return false;
      }
    }

    if (
      !all_finite(
        trajectory.start_point.positions) ||
      !all_finite(
        trajectory.start_point.velocities) ||
      !all_finite(
        trajectory.start_point.accelerations) ||
      !all_finite(
        trajectory.target_point.positions) ||
      !all_finite(
        trajectory.target_point.velocities) ||
      !all_finite(
        trajectory.target_point.accelerations))
    {
      return false;
    }

    if (
      trajectory.start_point.
        time_from_start_sec != 0.0)
    {
      return false;
    }

    if (
      !std::isfinite(
        trajectory.target_point.
          time_from_start_sec) ||
      trajectory.target_point.
        time_from_start_sec <= 0.0)
    {
      return false;
    }

    return true;
  }


  [[nodiscard]]
  static builtin_interfaces::msg::Duration
  duration_from_seconds(
    double seconds)
  {
    builtin_interfaces::msg::Duration result;

    if (
      !std::isfinite(seconds) ||
      seconds < 0.0)
    {
      return result;
    }

    const double sec_floor =
      std::floor(seconds);

    if (
      sec_floor >
      static_cast<double>(
        std::numeric_limits<
          std::int32_t>::max()))
    {
      return result;
    }

    std::int64_t sec =
      static_cast<std::int64_t>(
        sec_floor);

    std::int64_t nanosec =
      static_cast<std::int64_t>(
        std::llround(
          (seconds - sec_floor) *
          1000000000.0));

    if (nanosec >= 1000000000LL)
    {
      ++sec;

      nanosec -=
        1000000000LL;
    }

    if (
      sec >
      static_cast<std::int64_t>(
        std::numeric_limits<
          std::int32_t>::max()))
    {
      return result;
    }

    result.sec =
      static_cast<std::int32_t>(
        sec);

    result.nanosec =
      static_cast<std::uint32_t>(
        nanosec);

    return result;
  }


  [[nodiscard]]
  static std::optional<Goal>
  to_goal(
    const encos_driver::calibration::
      SelectedJointTrajectory &
        trajectory)
  {
    if (!trajectory_valid(
      trajectory))
    {
      return std::nullopt;
    }

    Goal goal;

    goal.trajectory.joint_names.assign(
      trajectory.joint_names.begin(),
      trajectory.joint_names.end());

    trajectory_msgs::msg::
      JointTrajectoryPoint point_0;

    point_0.positions.assign(
      trajectory.start_point.
        positions.begin(),
      trajectory.start_point.
        positions.end());

    point_0.velocities.assign(
      trajectory.start_point.
        velocities.begin(),
      trajectory.start_point.
        velocities.end());

    point_0.accelerations.assign(
      trajectory.start_point.
        accelerations.begin(),
      trajectory.start_point.
        accelerations.end());

    point_0.time_from_start =
      duration_from_seconds(
        trajectory.start_point.
          time_from_start_sec);

    trajectory_msgs::msg::
      JointTrajectoryPoint point_1;

    point_1.positions.assign(
      trajectory.target_point.
        positions.begin(),
      trajectory.target_point.
        positions.end());

    point_1.velocities.assign(
      trajectory.target_point.
        velocities.begin(),
      trajectory.target_point.
        velocities.end());

    point_1.accelerations.assign(
      trajectory.target_point.
        accelerations.begin(),
      trajectory.target_point.
        accelerations.end());

    point_1.time_from_start =
      duration_from_seconds(
        trajectory.target_point.
          time_from_start_sec);

    goal.trajectory.points.push_back(
      point_0);

    goal.trajectory.points.push_back(
      point_1);

    return goal;
  }
};

}  // namespace encos_calibration_control
