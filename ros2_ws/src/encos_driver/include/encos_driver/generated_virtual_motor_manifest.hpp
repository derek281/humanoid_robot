#pragma once

#include <array>
#include <cstdint>

namespace encos_driver
{
namespace virtual_backend
{

struct VirtualMotorManifestEntry
{
  const char * joint_name;
  const char * bus_name;
  std::uint16_t motor_id;
};

inline constexpr std::array<VirtualMotorManifestEntry, 23> kVirtualMotorManifest{{
  {"left_ankle_pitch_joint", "virtual_can0", 1},
  {"left_ankle_roll_joint", "virtual_can0", 2},
  {"left_elbow_joint", "virtual_can0", 3},
  {"left_hip_pitch_joint", "virtual_can0", 4},
  {"left_hip_roll_joint", "virtual_can0", 5},
  {"left_hip_yaw_joint", "virtual_can0", 6},
  {"left_knee_joint", "virtual_can0", 7},
  {"left_shoulder_pitch_joint", "virtual_can0", 8},
  {"left_shoulder_roll_joint", "virtual_can0", 9},
  {"left_shoulder_yaw_joint", "virtual_can0", 10},
  {"neck_pitch_joint", "virtual_can0", 11},
  {"neck_yaw_joint", "virtual_can0", 12},
  {"right_ankle_pitch_joint", "virtual_can1", 1},
  {"right_ankle_roll_joint", "virtual_can1", 2},
  {"right_elbow_joint", "virtual_can1", 3},
  {"right_hip_pitch_joint", "virtual_can1", 4},
  {"right_hip_roll_joint", "virtual_can1", 5},
  {"right_hip_yaw_joint", "virtual_can1", 6},
  {"right_knee_joint", "virtual_can1", 7},
  {"right_shoulder_pitch_joint", "virtual_can1", 8},
  {"right_shoulder_roll_joint", "virtual_can1", 9},
  {"right_shoulder_yaw_joint", "virtual_can1", 10},
  {"waist_yaw_joint", "virtual_can1", 11},
}};

}  // namespace virtual_backend
}  // namespace encos_driver
