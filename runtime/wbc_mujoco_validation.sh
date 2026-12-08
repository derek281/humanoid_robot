#!/usr/bin/env bash

runtime_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)" || exit 1
source /opt/ros/humble/setup.bash || exit 1
source "$runtime_dir/../ros2_ws/install/setup.bash" || exit 1
exec ros2 launch humanoid_control humanoid_wbc_mujoco_standing_validation.launch.py "$@"
