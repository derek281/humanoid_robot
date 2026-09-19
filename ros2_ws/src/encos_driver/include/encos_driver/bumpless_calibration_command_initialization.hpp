#pragma once

#include <array>
#include <cmath>
#include <cstddef>
#include <string>
#include <unordered_map>
#include <unordered_set>
#include <vector>

namespace encos_driver
{
namespace calibration
{

struct JointStateSnapshotView
{
  std::vector<std::string> names;

  std::vector<double> positions;
};


struct BumplessCommandReference
{
  bool accepted{false};

  std::array<std::string, 23>
    joint_names{};

  std::array<double, 23>
    q_ref{};

  std::array<double, 23>
    qdot_ref{};

  std::array<double, 23>
    qddot_ref{};

  std::string reason;
};


class BumplessCalibrationCommandInitialization
{
public:
  static constexpr std::size_t
    kStateJointCount =
      25U;

  static constexpr std::size_t
    kCommandJointCount =
      23U;


  [[nodiscard]]
  static const std::array<std::string, 25> &
  state_joint_order()
  {
    static const std::array<std::string, 25>
      kStateOrder = {
        "left_hip_pitch_joint",
        "left_hip_roll_joint",
        "left_hip_yaw_joint",
        "left_knee_joint",
        "left_ankle_pitch_joint",
        "left_ankle_roll_joint",

        "right_hip_pitch_joint",
        "right_hip_roll_joint",
        "right_hip_yaw_joint",
        "right_knee_joint",
        "right_ankle_pitch_joint",
        "right_ankle_roll_joint",

        "left_shoulder_pitch_joint",
        "left_shoulder_roll_joint",
        "left_shoulder_yaw_joint",
        "left_elbow_joint",
        "left_wrist_yaw_joint",

        "right_shoulder_pitch_joint",
        "right_shoulder_roll_joint",
        "right_shoulder_yaw_joint",
        "right_elbow_joint",
        "right_wrist_yaw_joint",

        "waist_yaw_joint",
        "neck_yaw_joint",
        "neck_pitch_joint"
      };

    return kStateOrder;
  }


  [[nodiscard]]
  static const std::array<std::string, 23> &
  command_joint_order()
  {
    static const std::array<std::string, 23>
      kCommandOrder = {
        "left_hip_pitch_joint",
        "left_hip_roll_joint",
        "left_hip_yaw_joint",
        "left_knee_joint",
        "left_ankle_pitch_joint",
        "left_ankle_roll_joint",

        "right_hip_pitch_joint",
        "right_hip_roll_joint",
        "right_hip_yaw_joint",
        "right_knee_joint",
        "right_ankle_pitch_joint",
        "right_ankle_roll_joint",

        "waist_yaw_joint",
        "neck_yaw_joint",
        "neck_pitch_joint",

        "right_shoulder_pitch_joint",
        "right_shoulder_roll_joint",
        "right_shoulder_yaw_joint",
        "right_elbow_joint",

        "left_shoulder_pitch_joint",
        "left_shoulder_roll_joint",
        "left_shoulder_yaw_joint",
        "left_elbow_joint"
      };

    return kCommandOrder;
  }


  [[nodiscard]]
  static bool is_state_only_joint(
    const std::string & joint_name)
  {
    return
      joint_name ==
        "left_wrist_yaw_joint" ||
      joint_name ==
        "right_wrist_yaw_joint";
  }


  [[nodiscard]]
  static bool is_known_state_joint(
    const std::string & joint_name)
  {
    for (const auto & name :
      state_joint_order())
    {
      if (name == joint_name)
      {
        return true;
      }
    }

    return false;
  }


  [[nodiscard]]
  static bool is_command_joint(
    const std::string & joint_name)
  {
    for (const auto & name :
      command_joint_order())
    {
      if (name == joint_name)
      {
        return true;
      }
    }

    return false;
  }


  [[nodiscard]]
  static BumplessCommandReference
  initialize(
    const JointStateSnapshotView & snapshot)
  {
    BumplessCommandReference result;

    if (
      snapshot.names.size() !=
      snapshot.positions.size())
    {
      result.reason =
        "joint-state names/positions length mismatch";

      return result;
    }

    if (
      snapshot.names.size() !=
      kStateJointCount)
    {
      result.reason =
        "exactly 25 state joints are required";

      return result;
    }

    std::unordered_map<std::string, double>
      state_by_name;

    state_by_name.reserve(
      kStateJointCount);

    for (
      std::size_t i = 0U;
      i < snapshot.names.size();
      ++i)
    {
      const auto & name =
        snapshot.names[i];

      const double position =
        snapshot.positions[i];

      if (!is_known_state_joint(
        name))
      {
        result.reason =
          "unknown state joint: " +
          name;

        return result;
      }

      if (
        state_by_name.find(name) !=
        state_by_name.end())
      {
        result.reason =
          "duplicate state joint: " +
          name;

        return result;
      }

      if (!std::isfinite(
        position))
      {
        result.reason =
          "non-finite state position: " +
          name;

        return result;
      }

      state_by_name.emplace(
        name,
        position);
    }

    if (
      state_by_name.size() !=
      kStateJointCount)
    {
      result.reason =
        "state-joint set is incomplete";

      return result;
    }

    for (const auto & name :
      state_joint_order())
    {
      if (
        state_by_name.find(name) ==
        state_by_name.end())
      {
        result.reason =
          "missing state joint: " +
          name;

        return result;
      }
    }

    const auto & command_order =
      command_joint_order();

    for (
      std::size_t i = 0U;
      i < command_order.size();
      ++i)
    {
      const auto & name =
        command_order[i];

      const auto found =
        state_by_name.find(
          name);

      if (
        found ==
        state_by_name.end())
      {
        result.reason =
          "missing command joint: " +
          name;

        return result;
      }

      result.joint_names[i] =
        name;

      // Core bumpless invariant:
      //
      // q_ref[j] = q_actual[j]
      //
      result.q_ref[i] =
        found->second;

      result.qdot_ref[i] =
        0.0;

      result.qddot_ref[i] =
        0.0;
    }

    result.accepted =
      true;

    result.reason =
      "bumpless 23-joint reference initialized from measured state";

    return result;
  }


  [[nodiscard]]
  static bool invariant_holds(
    const JointStateSnapshotView & snapshot,
    const BumplessCommandReference &
      reference,
    double tolerance = 0.0)
  {
    if (!reference.accepted)
    {
      return false;
    }

    if (
      !std::isfinite(tolerance) ||
      tolerance < 0.0)
    {
      return false;
    }

    std::unordered_map<std::string, double>
      state_by_name;

    for (
      std::size_t i = 0U;
      i < snapshot.names.size();
      ++i)
    {
      if (
        i >= snapshot.positions.size())
      {
        return false;
      }

      state_by_name[
        snapshot.names[i]
      ] =
        snapshot.positions[i];
    }

    for (
      std::size_t i = 0U;
      i < kCommandJointCount;
      ++i)
    {
      const auto found =
        state_by_name.find(
          reference.joint_names[i]);

      if (
        found ==
        state_by_name.end())
      {
        return false;
      }

      if (
        std::abs(
          reference.q_ref[i] -
          found->second) >
        tolerance)
      {
        return false;
      }

      if (
        reference.qdot_ref[i] !=
          0.0 ||
        reference.qddot_ref[i] !=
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
