#!/usr/bin/env bash

runtime_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)" || exit 1
walking_validator="$runtime_dir/../ros2_ws/src/humanoid_mujoco/tools/validate_position_walking.py"
if [[ $# -eq 0 ]]; then
    export OPENBLAS_NUM_THREADS=1
    exec python3 "$walking_validator" --distance-m 20 --viewer
fi
if [[ "${1:-}" == "--headless" ]]; then
    shift
    if [[ $# -eq 0 ]]; then
        set -- --distance-m 20
    fi
    export OPENBLAS_NUM_THREADS=1
    exec python3 "$walking_validator" "$@"
fi
source /opt/ros/humble/setup.bash || exit 1
source "$runtime_dir/../ros2_ws/install/setup.bash" || exit 1
if [[ "${1:-}" == "--ros-simulation" ]]; then
    shift
    export OPENBLAS_NUM_THREADS=1
    exec python3 "$runtime_dir/../ros2_ws/src/humanoid_mujoco/tools/validate_ros_position_walking.py" "$@"
fi
if [[ "${1:-}" == "--simulation" ]]; then
    exec ros2 run humanoid_control walking_controller_node --ros-args \
        -p "simulation_runner:=$runtime_dir/../ros2_ws/src/humanoid_mujoco/tools/validate_position_walking.py"
fi
if [[ "$1" == "--preview" ]]; then
    exec ros2 run humanoid_control walking_controller_node --ros-args -p use_sim_time:=true
fi
printf 'Usage: %s [--preview | --simulation | --headless [--distance-m METERS] | --ros-simulation [--bringup [--viewer]]]\n' "${0##*/}" >&2
exit 2
