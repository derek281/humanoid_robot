#!/usr/bin/env bash
set -euo pipefail

source /opt/ros/humble/setup.bash
WS="${1:-$HOME/robot_project/humanoid_robot/ros2_ws}"
if [[ -f "$WS/install/setup.bash" ]]; then
  source "$WS/install/setup.bash"
fi

echo '=== Expected message type ==='
ros2 interface show humanoid_control_msgs/msg/JointImpedanceCommand

echo
echo '=== Live safe-command topic, if running ==='
ros2 topic type /humanoid/control/joint_impedance_safe 2>/dev/null || true
ros2 topic info /humanoid/control/joint_impedance_safe --verbose 2>/dev/null || true

echo
echo 'The ENCOS node consumes the semantic arrays: joint names, desired position, desired velocity, Kp, Kd, feedforward torque, enabled.'
echo 'The C++ adapter supports common field aliases (joint_names/name, desired_position/position, desired_velocity/velocity, kp/stiffness, kd/damping, feedforward_torque/feedforward_torque_nm/tau_ff/effort).'
