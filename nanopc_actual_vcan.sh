#!/usr/bin/env bash

# ============================================================
# NanoPC T6 — ACTUAL CONTROL ARCHITECTURE + VCAN TRANSPORT
#
# Purpose:
#   Exercise the real NanoPC / ENCOS ros2_control architecture
#   while replacing physical can0/can1 with vcan0/vcan1.
#
# This is the validated project method:
#
#   ENCOS 23-joint VCAN simulator
#        ↓
#   vcan0 + vcan1
#        ↓
#   EncosSystemInterface
#        ↓
#   ros2_control / controller_manager
#        ↓
#   joint_state_broadcaster
#   position_trajectory_controller
#        ↓
#   position_trajectory_safety_gate_node
#        ↓
#   motion_action_executor
#
# No physical ENCOS motors are used.
# No retired calibration runtime is used.
#
# Disabled physical peripherals for this VCAN qualification:
#   IMU
#   BMS
#   PDU driver
#   physical E-stop input driver
#
# Press Ctrl+C once to stop all process groups started here.
#
# IMPORTANT:
#   This script does NOT use pkill/killall.
#   It only signals process groups created by this script.
# ============================================================


# ============================================================
# STOP HANDLER
# ============================================================

SHUTTING_DOWN=0

cleanup()
{
    if [ "$SHUTTING_DOWN" = "1" ]; then
        return
    fi

    SHUTTING_DOWN=1

    echo
    echo "============================================================"
    echo " STOPPING NANOPC ACTUAL + VCAN STACK"
    echo "============================================================"

    jobs -pr | sed "s/^/-/" | xargs -r kill -INT -- 2>/dev/null || true

    sleep 3

    jobs -pr | sed "s/^/-/" | xargs -r kill -TERM -- 2>/dev/null || true

    sleep 1

    jobs -pr | sed "s/^/-/" | xargs -r kill -KILL -- 2>/dev/null || true

    wait 2>/dev/null || true

    echo
    echo "All processes started by nanopc_actual_vcan.sh are stopped."
}

trap cleanup INT TERM EXIT


# ============================================================
# 00. ROS ENVIRONMENT
# ============================================================

cd /home/member1/robot_project/humanoid_robot/ros2_ws || exit 2

source /opt/ros/humble/setup.bash
source install/setup.bash

export ROS_DOMAIN_ID=20
export ROS_LOCALHOST_ONLY=0


echo
echo "============================================================"
echo " NANOPC T6 — ACTUAL ARCHITECTURE + VCAN"
echo "============================================================"
echo
echo "ROS_DOMAIN_ID      = $ROS_DOMAIN_ID"
echo "ROS_LOCALHOST_ONLY = $ROS_LOCALHOST_ONLY"
echo
echo "ENCOS transport    = vcan"
echo "ENCOS buses        = vcan0 + vcan1"
echo "Motor count        = 23"
echo "Physical motors    = NO"
echo "Calibration        = RETIRED / NOT STARTED"
echo "============================================================"


# ============================================================
# 01. DUPLICATE RUNTIME GUARD
#
# Do not start a second controller manager, ENCOS runtime,
# or motion executor on the same ROS domain.
# ============================================================

echo
echo "===== 01. DUPLICATE RUNTIME GUARD ====="

DUPLICATE=0

if ros2 node list 2>/dev/null | grep -qx '/controller_manager'; then
    echo "[FAIL] /controller_manager already exists"
    DUPLICATE=1
fi

if ros2 node list 2>/dev/null | grep -qx '/motion_action_executor'; then
    echo "[FAIL] /motion_action_executor already exists"
    DUPLICATE=1
fi

if pgrep -af 'encos_vcan_23_sim.launch.py' >/dev/null 2>&1; then
    echo "[FAIL] ENCOS 23-joint VCAN simulator already running"
    DUPLICATE=1
fi

if [ "$DUPLICATE" = "1" ]; then
    echo
    echo "Existing control runtime detected."
    echo "Stop it from its owning terminal before starting this script."
    exit 2
fi

echo "[PASS] no duplicate controller/executor/VCAN runtime"


# ============================================================
# 02. LOAD VCAN KERNEL MODULE
# ============================================================

echo
echo "===== 02. LOAD VCAN MODULE ====="

sudo modprobe vcan

if [ "$?" -ne 0 ]; then
    echo "[FAIL] unable to load vcan kernel module"
    exit 2
fi

echo "[PASS] vcan module available"


# ============================================================
# 03. CREATE VCAN0
# ============================================================

echo
echo "===== 03. CREATE VCAN0 ====="

if ip link show vcan0 >/dev/null 2>&1; then

    echo "[OK] vcan0 already exists"

else

    sudo ip link add dev vcan0 type vcan

    if [ "$?" -ne 0 ]; then
        echo "[FAIL] unable to create vcan0"
        exit 2
    fi

fi

sudo ip link set up vcan0

if [ "$?" -ne 0 ]; then
    echo "[FAIL] unable to bring vcan0 UP"
    exit 2
fi

echo "[PASS] vcan0 UP"


# ============================================================
# 04. CREATE VCAN1
# ============================================================

echo
echo "===== 04. CREATE VCAN1 ====="

if ip link show vcan1 >/dev/null 2>&1; then

    echo "[OK] vcan1 already exists"

else

    sudo ip link add dev vcan1 type vcan

    if [ "$?" -ne 0 ]; then
        echo "[FAIL] unable to create vcan1"
        exit 2
    fi

fi

sudo ip link set up vcan1

if [ "$?" -ne 0 ]; then
    echo "[FAIL] unable to bring vcan1 UP"
    exit 2
fi

echo "[PASS] vcan1 UP"


# ============================================================
# 05. VERIFY VCAN INTERFACES
# ============================================================

echo
echo "===== 05. VERIFY VCAN INTERFACES ====="

ip -details link show vcan0
ip -details link show vcan1


# ============================================================
# 06. START 23-JOINT ENCOS VCAN SIMULATOR
#
# Validated project simulator:
#   encos_vcan_23_sim.launch.py
#
# The launch starts the 23-joint simulator at 100 Hz.
# ============================================================

echo
echo "===== 06. START ENCOS 23-JOINT VCAN SIMULATOR ====="

setsid ros2 launch \
  encos_driver \
  encos_vcan_23_sim.launch.py &

VCAN_SIM_PGID=$!

echo "ENCOS VCAN simulator PGID=$VCAN_SIM_PGID"


# ============================================================
# 07. WAIT FOR VCAN SIMULATOR
# ============================================================

echo
echo "===== 07. WAIT FOR VCAN SIMULATOR ====="

SIM_READY=0

for _ in $(seq 1 40); do

    if pgrep -af 'encos_vcan_23_sim.py' >/dev/null 2>&1; then
        SIM_READY=1
        break
    fi

    sleep 0.25

done

if [ "$SIM_READY" = "1" ]; then
    echo "[PASS] ENCOS 23-joint VCAN simulator detected"
else
    echo "[FAIL] ENCOS 23-joint VCAN simulator not detected"
    exit 2
fi

sleep 2


# ============================================================
# 08. START NANOPC ACTUAL ARCHITECTURE WITH VCAN
#
# This is the project's validated actual+VCAN method.
#
# mode:=actual
#   Selects the actual ENCOS/ros2_control architecture.
#
# encos_transport:=vcan
#   Replaces physical can0/can1 with vcan0/vcan1.
#
# hardware_mode:=virtual
#   Keeps physical peripheral providers disabled/virtualized
#   during this VCAN qualification.
#
# use_sim_time:=false
#   VCAN qualification has no MuJoCo /clock publisher, so
#   actual-control timers and freshness checks use wall time.
#
# Explicitly disabled:
#   physical IMU
#   physical BMS
#   physical PDU
#   physical E-stop input
#
# The NanoPC bringup owns:
#   /controller_manager
#   joint_state_broadcaster
#   position_trajectory_controller
#   Layer 03 state pipeline
#   joint-limit checker
#   thermal observer
#   position trajectory safety gate
#   motion_library_server
#   motion_action_executor
#   NanoPC compute monitor
#   shutdown/status nodes
# ============================================================

echo
echo "===== 08. START NANOPC ACTUAL + VCAN BRINGUP ====="

setsid ros2 launch \
  humanoid_bringup \
  nanopc_t6.launch.py \
  mode:=actual \
  encos_transport:=vcan \
  hardware_mode:=virtual \
  use_sim_time:=false \
  enable_imu:=false \
  enable_bms:=false \
  enable_pdu_driver:=false \
  enable_estop_input_driver:=false &

NANOPC_PGID=$!

echo "NanoPC actual+VCAN bringup PGID=$NANOPC_PGID"


# ============================================================
# 09. WAIT FOR CONTROLLER MANAGER
# ============================================================

echo
echo "===== 09. WAIT FOR CONTROLLER MANAGER ====="

CM_READY=0

for _ in $(seq 1 80); do

    if ros2 service list 2>/dev/null | \
       grep -qx '/controller_manager/list_controllers'
    then
        CM_READY=1
        break
    fi

    sleep 0.5

done

if [ "$CM_READY" = "1" ]; then
    echo "[PASS] controller_manager detected"
else
    echo "[FAIL] controller_manager not detected during startup window"
    exit 2
fi


# ============================================================
# 10. WAIT FOR MOTION EXECUTOR
# ============================================================

echo
echo "===== 10. WAIT FOR MOTION EXECUTOR ====="

EXECUTOR_READY=0

for _ in $(seq 1 60); do

    if ros2 node list 2>/dev/null | \
       grep -qx '/motion_action_executor'
    then
        EXECUTOR_READY=1
        break
    fi

    sleep 0.5

done

if [ "$EXECUTOR_READY" = "1" ]; then
    echo "[PASS] motion_action_executor detected"
else
    echo "[FAIL] motion_action_executor not detected during startup window"
    exit 2
fi


# ============================================================
# 11. STARTUP SETTLE
# ============================================================

sleep 3


# ============================================================
# 12. CONTROLLER STATUS
# ============================================================

echo
echo "===== 12. CONTROLLERS ====="

ros2 control list_controllers || true


# ============================================================
# 13. HARDWARE INTERFACE SUMMARY
# ============================================================

echo
echo "===== 13. COMMAND INTERFACES ====="

ros2 control list_hardware_interfaces 2>/dev/null | \
grep -E \
  'command interfaces|/position \[available\] \[claimed\]' \
|| true


# ============================================================
# 14. MOTION EXECUTOR OWNERSHIP
# ============================================================

echo
echo "===== 14. MOTION EXECUTOR ====="

ros2 node info \
  /motion_action_executor \
  2>/dev/null \
|| true


# ============================================================
# 15. PUBLIC SAFETY-GATED ACTION
# ============================================================

echo
echo "===== 15. PUBLIC ACTION ====="

ros2 action info \
  /humanoid/control/follow_joint_trajectory \
  2>/dev/null \
|| true


# ============================================================
# 16. INTERNAL JTC ACTION
# ============================================================

echo
echo "===== 16. INTERNAL JTC ACTION ====="

ros2 action info \
  /position_trajectory_controller/follow_joint_trajectory \
  2>/dev/null \
|| true


# ============================================================
# 17. RETIRED CALIBRATION NODE GUARD
# ============================================================

echo
echo "===== 17. RETIRED CALIBRATION NODE GUARD ====="

CALIBRATION_NODES="$(
ros2 node list 2>/dev/null | \
grep -E \
  '/encos_calibration_(control|runtime|supervisor|diagnostics)' \
|| true
)"

if [ -z "$CALIBRATION_NODES" ]; then
    echo "[PASS] no retired calibration runtime nodes"
else
    echo "[FAIL] retired calibration runtime detected:"
    echo "$CALIBRATION_NODES"
    exit 2
fi


# ============================================================
# 18. VCAN OWNERSHIP
# ============================================================

echo
echo "===== 18. VCAN PROCESSES ====="

pgrep -af \
  'encos_vcan_23_sim|nanopc_t6.launch.py.*mode:=actual' \
|| true


# ============================================================
# 19. RUNNING SUMMARY
# ============================================================

echo
echo "============================================================"
echo " NANOPC ACTUAL + VCAN STACK STARTED"
echo "============================================================"
echo
echo "Architecture:"
echo
echo "  encos_vcan_23_sim"
echo "          |"
echo "          v"
echo "     vcan0 + vcan1"
echo "          |"
echo "          v"
echo "  EncosSystemInterface"
echo "          |"
echo "          v"
echo "  ros2_control / controller_manager"
echo "          |"
echo "          +--> joint_state_broadcaster"
echo "          |"
echo "          +--> position_trajectory_controller"
echo "                         ^"
echo "                         |"
echo "              position trajectory safety gate"
echo "                         ^"
echo "                         |"
echo "                motion_action_executor"
echo
echo "Expected ownership:"
echo
echo "  /humanoid/control/follow_joint_trajectory"
echo "      client = /motion_action_executor"
echo "      server = /position_trajectory_safety_gate_node"
echo
echo "  /position_trajectory_controller/follow_joint_trajectory"
echo "      client = /position_trajectory_safety_gate_node"
echo "      server = /position_trajectory_controller"
echo
echo "Physical ENCOS motors: NOT USED"
echo "ROS clock:             WALL TIME (use_sim_time=false)"
echo "Calibration runtime:   NOT USED"
echo
echo "Press Ctrl+C once in THIS terminal to stop this stack."
echo "============================================================"
echo


# ============================================================
# 20. KEEP SCRIPT ALIVE
# ============================================================

wait
