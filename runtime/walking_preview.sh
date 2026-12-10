#!/usr/bin/env bash

runtime_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)" || exit 1
source /opt/ros/humble/setup.bash || exit 1
source "$runtime_dir/../ros2_ws/install/setup.bash" || exit 1
if [[ "${1:-}" == "--ros-simulation" ]]; then
    export OPENBLAS_NUM_THREADS=1
    exec python3 "$runtime_dir/../ros2_ws/src/humanoid_mujoco/tools/validate_ros_position_walking.py"
fi
if [[ "${1:-}" == "--simulation" ]]; then
    exec ros2 run humanoid_control walking_controller_node --ros-args \
        -p "simulation_runner:=$runtime_dir/../ros2_ws/src/humanoid_mujoco/tools/validate_position_walking.py"
fi
exec ros2 run humanoid_control walking_controller_node --ros-args -p use_sim_time:=true
