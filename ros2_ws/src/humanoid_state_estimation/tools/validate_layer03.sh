#!/usr/bin/env bash

script_dir="$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")"
cd "${1:-$script_dir/../../..}" || exit 1

source /opt/ros/humble/setup.bash || exit 1
source install/setup.bash || exit 1
# Enable strict undefined-variable checking only after ROS has initialized
# environment variables used by its setup scripts.
set -u


failed=0

echo "=== Node gate ==="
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
  if nodes="$(timeout 10 ros2 node list)" && grep -Fxq "$node" <<< "$nodes"; then
    echo "PASS: $node"
  else
    echo "FAIL: $node"
    failed=1
  fi
done

echo
echo "=== Topic gate ==="
for topic in \
  /humanoid/state/synchronized/mujoco \
  /humanoid/state/synchronized \
  /humanoid/state/joint_states_validated \
  /humanoid/state/floating_base \
  /odom \
  /humanoid/state/contact \
  /tf
do
  if timeout 8 ros2 topic echo "$topic" --once >/dev/null 2>&1; then
    echo "PASS: $topic"
  else
    echo "FAIL: no sample from $topic"
    failed=1
  fi
done

echo
echo "=== TF ownership gate ==="
for pair in \
  "odom base_footprint" \
  "base_footprint pelvis_link"
do
  set -- $pair
  tf_output="$(timeout 8 ros2 run tf2_ros tf2_echo "$1" "$2" 2>&1 || true)"
  if grep -q 'At time' <<< "$tf_output"; then
    echo "PASS: $1 -> $2"
  else
    echo "FAIL: $1 -> $2"
    printf '%s\n' "$tf_output"
    failed=1
  fi
done

echo
echo "=== Controller safety gate ==="
controller_report="$(
  timeout 15 ros2 control list_controllers 2>/dev/null |
    sed 's/\x1b\[[0-9;]*m//g'
)"
printf '%s\n' "$controller_report"

if printf '%s\n' "$controller_report" \
  | grep -Eq '^safe_effort_controller[[:space:]].*[[:space:]]inactive$'
then
  echo "PASS: safe_effort_controller inactive"
else
  echo "FAIL: safe_effort_controller not confirmed inactive"
  failed=1
fi

if [ "$failed" -eq 0 ]; then
  echo
  echo "LAYER 03-01 THROUGH 03-04 REPAIR VALIDATION: PASS"
else
  echo
  echo "LAYER 03-01 THROUGH 03-04 REPAIR VALIDATION: FAIL"
  exit 1
fi
