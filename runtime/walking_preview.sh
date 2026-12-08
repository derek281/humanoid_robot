#!/usr/bin/env bash

runtime_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)" || exit 1
source /opt/ros/humble/setup.bash || exit 1
source "$runtime_dir/../ros2_ws/install/setup.bash" || exit 1
exec ros2 run humanoid_control walking_controller_node --ros-args -p use_sim_time:=true
