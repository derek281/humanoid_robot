#pragma once

#include <array>
#include <cmath>
#include <cstddef>
#include <optional>
#include <string>

#include "encos_driver/bumpless_calibration_command_initialization.hpp"

namespace encos_driver
{
namespace calibration
{

struct CalibrationTrajectoryPoint
{
  std::array<double, 23>
    positions{};

  std::array<double, 23>
    velocities{};

  std::array<double, 23>
    accelerations{};

  double time_from_start_sec{0.0};
};


struct SelectedJointTrajectory
{
  bool accepted{false};

  std::array<std::string, 23>
    joint_names{};

  CalibrationTrajectoryPoint
    start_point;

  CalibrationTrajectoryPoint
    target_point;

  std::string selected_joint;

  std::size_t selected_index{0U};

  double selected_start_position_rad{0.0};

  double selected_target_position_rad{0.0};

  double selected_delta_rad{0.0};

  std::string reason;
};


class SelectedJointTrajectoryBuilder
{
public:
  static constexpr std::size_t
    kCommandJointCount =
      23U;


  [[nodiscard]]
  static std::optional<std::size_t>
  find_joint_index(
    const std::string & joint_name)
  {
    const auto & order =
      BumplessCalibrationCommandInitialization::
        command_joint_order();

    for (
      std::size_t i = 0U;
      i < order.size();
      ++i)
    {
      if (order[i] == joint_name)
      {
        return i;
      }
    }

    return std::nullopt;
  }


  [[nodiscard]]
  static bool reference_valid(
    const BumplessCommandReference &
      reference)
  {
    if (!reference.accepted)
    {
      return false;
    }

    const auto & canonical =
      BumplessCalibrationCommandInitialization::
        command_joint_order();

    for (
      std::size_t i = 0U;
      i < canonical.size();
      ++i)
    {
      if (
        reference.joint_names[i] !=
        canonical[i])
      {
        return false;
      }

      if (
        !std::isfinite(
          reference.q_ref[i]) ||
        !std::isfinite(
          reference.qdot_ref[i]) ||
        !std::isfinite(
          reference.qddot_ref[i]))
      {
        return false;
      }
    }

    return true;
  }


  [[nodiscard]]
  static SelectedJointTrajectory
  build(
    const BumplessCommandReference &
      reference,
    const std::string & selected_joint,
    double selected_target_position_rad,
    double transition_duration_sec)
  {
    SelectedJointTrajectory result;

    if (!reference_valid(
      reference))
    {
      result.reason =
        "bumpless command reference is invalid";

      return result;
    }

    const auto selected_index =
      find_joint_index(
        selected_joint);

    if (!selected_index.has_value())
    {
      result.reason =
        "selected joint is not one of the 23 command joints";

      return result;
    }

    if (!std::isfinite(
      selected_target_position_rad))
    {
      result.reason =
        "selected target position must be finite";

      return result;
    }

    if (
      !std::isfinite(
        transition_duration_sec) ||
      transition_duration_sec <= 0.0)
    {
      result.reason =
        "transition duration must be finite and strictly positive";

      return result;
    }

    result.joint_names =
      reference.joint_names;

    result.start_point.positions =
      reference.q_ref;

    result.start_point.velocities =
      reference.qdot_ref;

    result.start_point.accelerations =
      reference.qddot_ref;

    result.start_point.time_from_start_sec =
      0.0;

    result.target_point =
      result.start_point;

    result.target_point.time_from_start_sec =
      transition_duration_sec;

    result.selected_joint =
      selected_joint;

    result.selected_index =
      *selected_index;

    result.selected_start_position_rad =
      reference.q_ref[
        *selected_index];

    result.selected_target_position_rad =
      selected_target_position_rad;

    result.selected_delta_rad =
      selected_target_position_rad -
      result.selected_start_position_rad;

    // Exactly one selected command-joint target may differ.
    result.target_point.positions[
      *selected_index] =
        selected_target_position_rad;

    // Endpoint velocity and acceleration references are zero.
    result.target_point.velocities.fill(
      0.0);

    result.target_point.accelerations.fill(
      0.0);

    result.accepted =
      true;

    result.reason =
      "selected-joint 23-joint trajectory specification built";

    return result;
  }


  [[nodiscard]]
  static std::size_t changed_position_count(
    const SelectedJointTrajectory &
      trajectory,
    double tolerance = 0.0)
  {
    if (
      !trajectory.accepted ||
      !std::isfinite(tolerance) ||
      tolerance < 0.0)
    {
      return 0U;
    }

    std::size_t changed =
      0U;

    for (
      std::size_t i = 0U;
      i < kCommandJointCount;
      ++i)
    {
      if (
        std::abs(
          trajectory.target_point.positions[i] -
          trajectory.start_point.positions[i])
        > tolerance)
      {
        ++changed;
      }
    }

    return changed;
  }


  [[nodiscard]]
  static bool non_selected_positions_preserved(
    const SelectedJointTrajectory &
      trajectory,
    double tolerance = 0.0)
  {
    if (
      !trajectory.accepted ||
      trajectory.selected_index >=
        kCommandJointCount ||
      !std::isfinite(tolerance) ||
      tolerance < 0.0)
    {
      return false;
    }

    for (
      std::size_t i = 0U;
      i < kCommandJointCount;
      ++i)
    {
      if (i == trajectory.selected_index)
      {
        continue;
      }

      if (
        std::abs(
          trajectory.target_point.positions[i] -
          trajectory.start_point.positions[i])
        > tolerance)
      {
        return false;
      }
    }

    return true;
  }


  [[nodiscard]]
  static bool endpoint_derivatives_zero(
    const SelectedJointTrajectory &
      trajectory)
  {
    if (!trajectory.accepted)
    {
      return false;
    }

    for (
      std::size_t i = 0U;
      i < kCommandJointCount;
      ++i)
    {
      if (
        trajectory.target_point.velocities[i] !=
          0.0 ||
        trajectory.target_point.accelerations[i] !=
          0.0)
      {
        return false;
      }
    }

    return true;
  }
};

}  // namespace calibration
}  // namespace encos_driver
