#!/usr/bin/env bash
# Humanoid Robot common ROS 2 environment.
# Source this only from the machine runtime scripts.

PROJECT_ROOT="${HUMANOID_PROJECT_ROOT:-$HOME/robot_project/humanoid_robot}"
ROS_WS="${HUMANOID_ROS_WS:-$PROJECT_ROOT/ros2_ws}"

if [ ! -f /opt/ros/humble/setup.bash ]; then
    echo "[FAIL] ROS 2 Humble setup not found: /opt/ros/humble/setup.bash"
    return 1
fi

if [ ! -f "$ROS_WS/install/setup.bash" ]; then
    echo "[FAIL] workspace setup not found: $ROS_WS/install/setup.bash"
    return 1
fi

source /opt/ros/humble/setup.bash
source "$ROS_WS/install/setup.bash"

export ROS_DOMAIN_ID="${ROS_DOMAIN_ID:-20}"
export ROS_LOCALHOST_ONLY="${ROS_LOCALHOST_ONLY:-0}"

export HUMANOID_PROJECT_ROOT="$PROJECT_ROOT"
export HUMANOID_ROS_WS="$ROS_WS"

echo "[ENV] PROJECT_ROOT=$HUMANOID_PROJECT_ROOT"
echo "[ENV] ROS_WS=$HUMANOID_ROS_WS"
echo "[ENV] ROS_DOMAIN_ID=$ROS_DOMAIN_ID"
echo "[ENV] ROS_LOCALHOST_ONLY=$ROS_LOCALHOST_ONLY"
