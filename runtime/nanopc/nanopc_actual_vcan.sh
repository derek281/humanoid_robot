#!/usr/bin/env bash
# NanoPC T6 — production ENCOS architecture over VCAN
# Replaces the NanoPC machine-level bringup entry point.
# Does NOT call humanoid_bringup/nanopc_t6.launch.py.

if [ "${BASH_SOURCE[0]}" != "$0" ]; then
    echo "[STOP] Do not source this file. Run it: ./nanopc_actual_vcan.sh"
    return 2
fi

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"

source "$SCRIPT_DIR/../common/ros_env.sh" || exit 1
source "$SCRIPT_DIR/../common/runtime_helpers.sh" || exit 1

runtime_install_trap

START_VCAN_SIM="${START_VCAN_SIM:-1}"

echo
echo "============================================================"
echo " HUMANOID ROBOT — NANOPC T6"
echo " MODE = ACTUAL ARCHITECTURE / VCAN TRANSPORT"
echo "============================================================"
echo "CONTROL   = 23-joint POSITION / JTC"
echo "CAN BUS 0 = vcan0"
echo "CAN BUS 1 = vcan1"
echo

runtime_require_command ros2 || exit 1
runtime_require_command ip || exit 1
runtime_require_ros_package encos_driver || exit 1

EXISTING="$(
    pgrep -af \
      'encos_nanopc_full23.launch.py|nanopc_t6.launch.py.*mode:=actual' \
      || true
)"

if [ -n "$EXISTING" ]; then
    echo "[FAIL] an ENCOS command runtime already exists:"
    echo "$EXISTING"
    echo "Stop it with Ctrl+C in its owning terminal."
    exit 1
fi

if ! ip link show vcan0 >/dev/null 2>&1; then
    sudo modprobe vcan || exit 1
    sudo ip link add dev vcan0 type vcan || exit 1
fi

if ! ip link show vcan1 >/dev/null 2>&1; then
    sudo modprobe vcan || exit 1
    sudo ip link add dev vcan1 type vcan || exit 1
fi

sudo ip link set vcan0 up || exit 1
sudo ip link set vcan1 up || exit 1

echo "[PASS] vcan0 UP"
echo "[PASS] vcan1 UP"

if [ "$START_VCAN_SIM" = "1" ]; then
    SIM="$(
        pgrep -af \
          'encos_vcan_23_sim.py|encos_vcan_23_sim.launch.py' \
          || true
    )"

    if [ -n "$SIM" ]; then
        echo "[PASS] existing VCAN simulator reused"
        echo "$SIM"
    else
        runtime_start_launch_if_available \
          encos_driver \
          encos_vcan_23_sim.launch.py \
          "ENCOS 23-motor VCAN simulator" \
          /tmp/humanoid_encos_vcan_sim.log \
          || exit 1

        sleep 2
    fi
fi

runtime_start \
  "ENCOS full-23 ros2_control / VCAN" \
  /tmp/humanoid_nanopc_actual_vcan.log \
  ros2 launch \
    encos_driver \
    encos_nanopc_full23.launch.py \
    can0_interface:=vcan0 \
    can1_interface:=vcan1 \
  || exit 1

runtime_start_launch_if_available \
  humanoid_compute \
  nanopc_t6_compute.launch.py \
  "NanoPC compute telemetry" \
  /tmp/humanoid_nanopc_compute.log

runtime_wait_forever
