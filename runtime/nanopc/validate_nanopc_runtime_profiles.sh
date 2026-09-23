#!/usr/bin/env bash
# Static validation only. No ROS node is started.

SCRIPT_DIR="$(
    cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
    pwd
)"

RC=0

echo
echo "============================================================"
echo " NANOPC RUNTIME PROFILE STATIC VALIDATION"
echo " NO ROS NODE / NO CAN COMMAND"
echo "============================================================"

for FILE in \
    "$SCRIPT_DIR/../common/ros_env.sh" \
    "$SCRIPT_DIR/../common/runtime_helpers.sh" \
    "$SCRIPT_DIR/nanopc_mujoco.sh" \
    "$SCRIPT_DIR/nanopc_actual_vcan.sh" \
    "$SCRIPT_DIR/nanopc_actual_can.sh"
do
    if [ ! -f "$FILE" ]; then
        echo "[FAIL] missing: $FILE"
        RC=1
        continue
    fi

    if bash -n "$FILE"; then
        echo "[PASS] syntax: $FILE"
    else
        echo "[FAIL] syntax: $FILE"
        RC=1
    fi
done

echo
echo "===== NO BROAD PROCESS-KILL COMMANDS ====="

if grep -RnsE \
    'pkill[[:space:]]+-f|killall[[:space:]]' \
    "$SCRIPT_DIR" \
    "$SCRIPT_DIR/../common"
then
    echo "[FAIL] broad process-kill command found"
    RC=1
else
    echo "[PASS] no broad process-kill commands"
fi

echo
echo "===== NO NANOPC TOP-LEVEL BRINGUP ====="

if grep -Rns \
    'humanoid_bringup.*nanopc_t6.launch.py' \
    "$SCRIPT_DIR" \
    "$SCRIPT_DIR/../common"
then
    echo "[FAIL] old NanoPC top-level bringup reference found"
    RC=1
else
    echo "[PASS] no humanoid_bringup/nanopc_t6.launch.py dependency"
fi

echo
echo "===== EXPECTED PROFILE CONTRACT ====="

grep -n \
    'asimov_mujoco_position_runtime.launch.py' \
    "$SCRIPT_DIR/nanopc_mujoco.sh" \
    >/dev/null \
    && echo "[PASS] MuJoCo profile" \
    || { echo "[FAIL] MuJoCo profile"; RC=1; }

grep -n \
    'can0_interface:=vcan0' \
    "$SCRIPT_DIR/nanopc_actual_vcan.sh" \
    >/dev/null \
    && echo "[PASS] actual/VCAN profile" \
    || { echo "[FAIL] actual/VCAN profile"; RC=1; }

grep -n \
    'can0_interface:=can0' \
    "$SCRIPT_DIR/nanopc_actual_can.sh" \
    >/dev/null \
    && echo "[PASS] actual/CAN profile" \
    || { echo "[FAIL] actual/CAN profile"; RC=1; }

echo
echo "============================================================"
echo "VALIDATION_RC=$RC"
echo "TERMINAL_ALIVE=YES"
echo "============================================================"

[ "$RC" -eq 0 ]
