#!/usr/bin/env bash

runtime_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)" || exit 1
source /opt/ros/humble/setup.bash || exit 1
source "$runtime_dir/../ros2_ws/install/setup.bash" || exit 1
exec ros2 run humanoid_balance_controller balance_controller_node --ros-args \
    -p use_sim_time:=true -p visual_test_enable:=false -p direct_jtc_enable:=false \
    -p com_odom_topic:=/humanoid/state/com_odom
