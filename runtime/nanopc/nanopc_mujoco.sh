#!/usr/bin/env bash
# NanoPC T6 — MuJoCo runtime
# Replaces the NanoPC machine-level bringup entry point.
# Does NOT call humanoid_bringup/nanopc_t6.launch.py.

if [ "${BASH_SOURCE[0]}" != "$0" ]; then
    echo "[STOP] Do not source this file. Run it: ./nanopc_mujoco.sh"
    return 2
fi

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"

source "$SCRIPT_DIR/../common/ros_env.sh" || exit 1
source "$SCRIPT_DIR/../common/runtime_helpers.sh" || exit 1

runtime_install_trap

echo
echo "============================================================"
echo " HUMANOID ROBOT — NANOPC T6"
echo " MODE = MUJOCO"
echo "============================================================"
echo "CONTROL = 23-joint POSITION / JTC"
echo "CAN     = not used"
echo

runtime_require_command ros2 || exit 1
runtime_require_ros_package humanoid_mujoco || exit 1

if pgrep -af 'asimov_mujoco_position_runtime.launch.py' >/tmp/humanoid_mujoco_existing.txt 2>/dev/null; then
    echo "[FAIL] MuJoCo runtime already exists:"
    cat /tmp/humanoid_mujoco_existing.txt
    echo "Stop it with Ctrl+C in its owning terminal."
    exit 1
fi

runtime_start_launch_if_available \
  humanoid_mujoco \
  asimov_mujoco_position_runtime.launch.py \
  "MuJoCo position runtime" \
  /tmp/humanoid_nanopc_mujoco.log \
  || exit 1

runtime_start_launch_if_available \
  humanoid_compute \
  nanopc_t6_compute.launch.py \
  "NanoPC compute telemetry" \
  /tmp/humanoid_nanopc_compute.log

runtime_wait_forever
