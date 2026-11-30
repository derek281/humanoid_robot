#include "humanoid_wbpc_controller/wbpc_jtc_interface.hpp"

namespace humanoid_wbpc_controller
{

WbpcJtcInterface::WbpcJtcInterface()
{
  /*
   * EXACT 23 COMMAND JOINTS.
   *
   * Passive wrist-yaw joints are intentionally absent.
   */
  joint_names_ =
  {
    "left_hip_yaw_joint",
    "left_hip_roll_joint",
    "left_hip_pitch_joint",
    "left_knee_joint",
    "left_ankle_pitch_joint",
    "left_ankle_roll_joint",

    "right_hip_yaw_joint",
    "right_hip_roll_joint",
    "right_hip_pitch_joint",
    "right_knee_joint",
    "right_ankle_pitch_joint",
    "right_ankle_roll_joint",

    "waist_yaw_joint",

    "left_shoulder_pitch_joint",
    "left_shoulder_roll_joint",
    "left_shoulder_yaw_joint",
    "left_elbow_joint",

    "right_shoulder_pitch_joint",
    "right_shoulder_roll_joint",
    "right_shoulder_yaw_joint",
    "right_elbow_joint",

    "neck_yaw_joint",
    "neck_pitch_joint"
  };
}

bool WbpcJtcInterface::create_command(
  const std::vector<double> & position,
  const std::vector<double> & velocity,
  trajectory_msgs::msg::JointTrajectory & msg)
{
  if(
    position.size() != 23 ||
    velocity.size() != 23)
  {
    return false;
  }

  msg.joint_names =
    joint_names_;

  trajectory_msgs::msg::JointTrajectoryPoint point;

  point.positions =
    position;

  point.velocities =
    velocity;

  /*
   * A nonzero execution horizon prevents an instantaneous
   * discontinuity when this trajectory is later enabled.
   */
  point.time_from_start.sec =
    0;

  point.time_from_start.nanosec =
    100000000;

  msg.points.clear();

  msg.points.push_back(
    point);

  return true;
}

}
