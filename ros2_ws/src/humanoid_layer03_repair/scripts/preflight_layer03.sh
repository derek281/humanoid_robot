#!/usr/bin/env bash

# Layer 03-01 through 03-04 replacement-package preflight.
#
# Important:
# ROS setup files are sourced before enabling "set -u", because the ROS
# environment scripts may inspect variables that have not yet been created.

cd "${1:-$HOME/robot_project/humanoid_robot/ros2_ws}" || exit 1

source /opt/ros/humble/setup.bash

if [ -f install/setup.bash ]; then
  source install/setup.bash
fi

# Enable undefined-variable checking only after ROS has initialized.
set -u

failed=0

echo "=== Required source packages ==="

for package in \
  humanoid_control_msgs \
  humanoid_description
do
  if ros2 pkg prefix "$package" >/dev/null 2>&1; then
    echo "PASS: $package"
  else
    echo "FAIL: $package"
    failed=1
  fi
done

echo
echo "=== Required custom interfaces ==="

for interface in \
  humanoid_control_msgs/msg/HumanoidState \
  humanoid_control_msgs/msg/FloatingBaseState \
  humanoid_control_msgs/msg/ContactState
do
  if ros2 interface show "$interface" >/dev/null 2>&1; then
    echo "PASS: $interface"
  else
    echo "FAIL: $interface"
    failed=1
  fi
done

echo
echo "=== Default robot description ==="

description_prefix="$(
  ros2 pkg prefix humanoid_description 2>/dev/null || true
)"

default_xacro="${description_prefix}/share/humanoid_description/urdf/asimov/asimov.urdf.xacro"

if [ -n "$description_prefix" ] && [ -f "$default_xacro" ]; then
  echo "PASS: $default_xacro"
else
  echo "FAIL: Default ASIMOV Xacro is absent"
  echo "Expected: $default_xacro"
  echo
  echo "You may later launch with:"
  echo "robot_description_file:=/absolute/path/to/current_asimov.urdf.xacro"
  failed=1
fi

echo
echo "=== Duplicate runtime owners ==="

for node in \
  /humanoid_state_aggregator \
  /humanoid_state_input_router \
  /humanoid_state_to_joint_state \
  /asimov_robot_state_publisher \
  /humanoid_floating_base_estimator \
  /humanoid_odometry_publisher \
  /humanoid_odom_tf_publisher \
  /humanoid_pelvis_tf_publisher \
  /humanoid_pipeline_watchdog \
  /contact_state_builder_node
do
  if ros2 node list 2>/dev/null | grep -Fxq "$node"; then
    echo "STOP OLD INSTANCE: $node"
    failed=1
  else
    echo "PASS ABSENT: $node"
  fi
done

echo

if [ "$failed" -eq 0 ]; then
  echo "LAYER 03 REPAIR PREFLIGHT: PASS"
  exit 0
else
  echo "LAYER 03 REPAIR PREFLIGHT: FAIL"
  exit 1
fi