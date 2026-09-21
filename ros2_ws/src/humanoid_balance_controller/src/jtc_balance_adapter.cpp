#include "humanoid_balance_controller/jtc_balance_adapter.hpp"

#include <trajectory_msgs/msg/joint_trajectory_point.hpp>

#include <vector>
#include <string>

namespace humanoid_balance_controller
{

JTCBalanceAdapter::JTCBalanceAdapter()
{
}

trajectory_msgs::msg::JointTrajectory
JTCBalanceAdapter::create_command(
    const StandingBalanceReference & reference
) const
{
    trajectory_msgs::msg::JointTrajectory msg;

    msg.joint_names =
    {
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

    if(
        !reference.valid ||
        reference.joint_position.size() != 23 ||
        reference.joint_velocity.size() != 23
    )
    {
        return msg;
    }

    trajectory_msgs::msg::JointTrajectoryPoint point;

    point.positions =
        reference.joint_position;

    point.velocities =
        reference.joint_velocity;

    point.time_from_start.sec = 0;
    point.time_from_start.nanosec = 250000000;

    msg.points.push_back(point);

    return msg;
}

}  // namespace humanoid_balance_controller
