#!/usr/bin/env bash
# NanoPC T6 — production ENCOS architecture over physical CAN
# Replaces the NanoPC machine-level bringup entry point.
# Does NOT call humanoid_bringup/nanopc_t6.launch.py.

if [ "${BASH_SOURCE[0]}" != "$0" ]; then
    echo "[STOP] Do not source this file. Run it: ./nanopc_actual_can.sh"
    return 2
fi

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"

source "$SCRIPT_DIR/../common/ros_env.sh" || exit 1
source "$SCRIPT_DIR/../common/runtime_helpers.sh" || exit 1

runtime_install_trap

echo
echo "============================================================"
echo " HUMANOID ROBOT — NANOPC T6"
echo " MODE = ACTUAL ARCHITECTURE / PHYSICAL CAN"
echo "============================================================"
echo "CONTROL   = 23-joint POSITION / JTC"
echo "CAN BUS 0 = can0"
echo "CAN BUS 1 = can1"
echo

runtime_require_command ros2 || exit 1
runtime_require_command ip || exit 1
runtime_require_ros_package encos_driver || exit 1

if [ "${HUMANOID_ALLOW_PHYSICAL_CAN:-0}" != "1" ]; then
    echo "[STOP] explicit physical-CAN opt-in is required:"
    echo
    echo "  HUMANOID_ALLOW_PHYSICAL_CAN=1 ./nanopc_actual_can.sh"
    exit 1
fi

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

for IFACE in can0 can1; do
    if ! ip link show "$IFACE" >/dev/null 2>&1; then
        echo "[FAIL] $IFACE does not exist"
        exit 1
    fi

    if ! ip link show "$IFACE" | grep -q '<[^>]*UP'; then
        echo "[FAIL] $IFACE is not UP"
        exit 1
    fi

    echo "[PASS] $IFACE exists and is UP"
done

echo
echo "Robot must be mechanically supported for first hardware qualification."
echo "Physical E-stop must be accessible."
echo "Control mode is POSITION only."
echo

runtime_start \
  "ENCOS full-23 ros2_control / physical CAN" \
  /tmp/humanoid_nanopc_actual_can.log \
  ros2 launch \
    encos_driver \
    encos_nanopc_full23.launch.py \
    can0_interface:=can0 \
    can1_interface:=can1 \
  || exit 1

runtime_start_launch_if_available \
  humanoid_compute \
  nanopc_t6_compute.launch.py \
  "NanoPC compute telemetry" \
  /tmp/humanoid_nanopc_compute.log

runtime_wait_forever
