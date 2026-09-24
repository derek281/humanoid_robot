#pragma once

#include <array>
#include <cstddef>
#include <cstdint>

namespace encos_driver
{

struct EncosMotorMapEntry
{
  const char * joint_name;
  const char * group_name;
  std::uint16_t motor_id;
  std::size_t bus_index;
};

//
// Canonical ASIMOV ENCOS actuator identity contract.
//
// IMPORTANT:
//
// This table defines ONLY fixed robot wiring identity:
//
//   ROS joint name
//   logical CAN bus index
//   ENCOS motor ID
//
// It does NOT define:
//
//   direction sign
//   encoder zero
//   ROS zero
//   zero offset
//   mechanical limits
//   operating limits
//   calibration verification
//
// Those remain calibration results.
//
inline constexpr std::array<
  EncosMotorMapEntry,
  23
> kEncosMotorMap{{

  // ----------------------------------------------------------
  // LOGICAL BUS 0
  // Physical: can0
  // Virtual:  vcan0
  // ----------------------------------------------------------

  {"left_ankle_pitch_joint",    "left_leg",  1, 0},
  {"left_ankle_roll_joint",     "left_leg",  2, 0},
  {"left_elbow_joint",          "left_arm",  3, 0},
  {"left_hip_pitch_joint",      "left_leg",  4, 0},
  {"left_hip_roll_joint",       "left_leg",  5, 0},
  {"left_hip_yaw_joint",        "left_leg",  6, 0},
  {"left_knee_joint",           "left_leg",  7, 0},
  {"left_shoulder_pitch_joint", "left_arm",  8, 0},
  {"left_shoulder_roll_joint",  "left_arm",  9, 0},
  {"left_shoulder_yaw_joint",   "left_arm", 10, 0},
  {"neck_pitch_joint",          "head",     11, 0},
  {"neck_yaw_joint",            "head",     12, 0},

  // ----------------------------------------------------------
  // LOGICAL BUS 1
  // Physical: can1
  // Virtual:  vcan1
  // ----------------------------------------------------------

  {"right_ankle_pitch_joint",    "right_leg",  1, 1},
  {"right_ankle_roll_joint",     "right_leg",  2, 1},
  {"right_elbow_joint",          "right_arm",  3, 1},
  {"right_hip_pitch_joint",      "right_leg",  4, 1},
  {"right_hip_roll_joint",       "right_leg",  5, 1},
  {"right_hip_yaw_joint",        "right_leg",  6, 1},
  {"right_knee_joint",           "right_leg",  7, 1},
  {"right_shoulder_pitch_joint", "right_arm",  8, 1},
  {"right_shoulder_roll_joint",  "right_arm",  9, 1},
  {"right_shoulder_yaw_joint",   "right_arm", 10, 1},
  {"waist_yaw_joint",            "waist",     11, 1},
}};

inline constexpr std::size_t
kEncosActuatedJointCount =
  kEncosMotorMap.size();

inline const char *
logical_bus_name(
  const std::size_t bus_index) noexcept
{
  switch (bus_index)
  {
    case 0U:
      return "bus0";

    case 1U:
      return "bus1";

    default:
      return "";
  }
}

inline const EncosMotorMapEntry *
find_encos_motor_by_joint(
  const char * joint_name) noexcept
{
  if (joint_name == nullptr)
  {
    return nullptr;
  }

  for (const auto & entry : kEncosMotorMap)
  {
    const char * a = entry.joint_name;
    const char * b = joint_name;

    while (*a != '\0' && *b != '\0' && *a == *b)
    {
      ++a;
      ++b;
    }

    if (*a == '\0' && *b == '\0')
    {
      return &entry;
    }
  }

  return nullptr;
}

}  // namespace encos_driver
