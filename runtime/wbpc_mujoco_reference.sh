#!/usr/bin/env bash

runtime_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)" || exit 1
source /opt/ros/humble/setup.bash || exit 1
source "$runtime_dir/../ros2_ws/install/setup.bash" || exit 1
wbpc_share="$(ros2 pkg prefix --share humanoid_wbpc_controller)" || exit 1
exec ros2 run humanoid_wbpc_controller wbpc_ros2_node --ros-args \
    --params-file "$wbpc_share/config/wbpc_final_runtime.yaml" \
    -p use_sim_time:=true -p direct_jtc_enable:=false
