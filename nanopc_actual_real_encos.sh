#!/usr/bin/env bash

# ============================================================
# TERMINAL SAFETY
#
# This runtime MUST be executed, never sourced.
#
# Correct:
#   ./nanopc_actual_real_encos.sh
#
# Incorrect:
#   source nanopc_actual_real_encos.sh
#   . nanopc_actual_real_encos.sh
# ============================================================

if [ "${BASH_SOURCE[0]}" != "$0" ]; then
    echo
    echo "[STOP] Do not source nanopc_actual_real_encos.sh"
    echo
    echo "Run it as:"
    echo
    echo "  ./nanopc_actual_real_encos.sh"
    echo
    echo "The current terminal will remain open."
    return 2
fi


# ============================================================
# NanoPC T6 — ACTUAL RUNTIME + REAL ENCOS
#
# LAYER 09-11.04
#
# Derived from:
#   /home/member1/robot_project/humanoid_robot/nanopc_actual.sh
#
# ENCOS transport:
#
#   REAL ENCOS motors
#           |
#           +---- can0
#           |
#           +---- can1
#                    |
#                    v
#            EncosSystemInterface
#                    |
#                    v
#              ros2_control
#                    |
#          +---------+---------+
#          |                   |
#          v                   v
# joint_state_broadcaster     JTC
#                              |
#                              v
#                   trajectory safety gate
#                              |
#                              v
#                   motion_action_executor
#
# IMPORTANT:
#
#   - No VCAN interfaces are created.
#   - No ENCOS VCAN simulator is started.
#   - No humanoid_bringup aggregate launch is introduced here.
#   - Retired calibration runtime is NOT started.
#   - JTC remains the 23-joint position controller.
#   - Joint-limit status remains the software command gate.
#   - ENCOS bumpless q_ref=q_actual behavior remains enabled.
#   - Existing command/feedback watchdogs remain unchanged.
#
# This script can produce REAL ENCOS position commands.
#
# Start with:
#
#   ./nanopc_actual_real_encos.sh --real-encos
#
# ============================================================


# ============================================================
# 00. PROCESS OWNERSHIP / CLEANUP
#
# Only process groups/jobs created by THIS script are signaled.
# No pkill -f and no killall are used.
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
    echo " STOPPING NANOPC ACTUAL + REAL ENCOS NODES"
    echo "============================================================"

    CHILD_PIDS="$(jobs -pr)"

    if [ -n "$CHILD_PIDS" ]; then
        echo
        echo "Sending SIGINT only to script-owned child PIDs:"

        for PID in $CHILD_PIDS
        do
            if kill -0 "$PID" 2>/dev/null; then
                echo "  SIGINT -> PID=$PID"
                kill -INT "$PID" 2>/dev/null || true
            fi
        done
    fi

    sleep 3

    CHILD_PIDS="$(jobs -pr)"

    if [ -n "$CHILD_PIDS" ]; then
        echo
        echo "Sending SIGTERM only to remaining child PIDs:"

        for PID in $CHILD_PIDS
        do
            if kill -0 "$PID" 2>/dev/null; then
                echo "  SIGTERM -> PID=$PID"
                kill -TERM "$PID" 2>/dev/null || true
            fi
        done
    fi

    sleep 1

    CHILD_PIDS="$(jobs -pr)"

    if [ -n "$CHILD_PIDS" ]; then
        echo
        echo "Sending SIGKILL only to remaining child PIDs:"

        for PID in $CHILD_PIDS
        do
            if kill -0 "$PID" 2>/dev/null; then
                echo "  SIGKILL -> PID=$PID"
                kill -KILL "$PID" 2>/dev/null || true
            fi
        done
    fi

    wait 2>/dev/null || true

    echo
    echo "All processes started by nanopc_actual_real_encos.sh are stopped."
    echo "The interactive terminal remains open."
}

trap cleanup INT TERM EXIT


# ============================================================
# 01. ROS ENVIRONMENT
# ============================================================

cd /home/member1/robot_project/humanoid_robot/ros2_ws || exit 2

source /opt/ros/humble/setup.bash
source install/setup.bash

export ROS_DOMAIN_ID=20
export ROS_LOCALHOST_ONLY=0

echo
echo "============================================================"
echo " NANOPC T6 — ACTUAL RUNTIME + REAL ENCOS"
echo "============================================================"
echo
echo "ROS_DOMAIN_ID      = $ROS_DOMAIN_ID"
echo "ROS_LOCALHOST_ONLY = $ROS_LOCALHOST_ONLY"
echo
echo "ENCOS transport    = physical SocketCAN"
echo "ENCOS buses        = can0 + can1"
echo "ENCOS motors       = 23 physical motors"
echo "Controller         = JointTrajectoryController"
echo "Command mode       = synchronized position"
echo "Calibration        = static YAML consumed by ENCOS driver"
echo "Calibration runtime= RETIRED / NOT STARTED"
echo "humanoid_bringup    = NOT USED"
echo "============================================================"


# ============================================================
# 02. EXPLICIT REAL-HARDWARE START GUARD
# ============================================================

echo
echo "===== 02. REAL HARDWARE START GUARD ====="

if [ "$1" != "--real-encos" ]; then
    echo "[STOP] physical ENCOS mode was not explicitly requested"
    echo
    echo "Use:"
    echo
    echo "  ./nanopc_actual_real_encos.sh --real-encos"
    echo
    exit 2
fi

echo "[PASS] --real-encos explicitly supplied"


# ============================================================
# 03. DUPLICATE CONTROL-RUNTIME GUARD
# ============================================================

echo
echo "===== 03. DUPLICATE RUNTIME GUARD ====="

DUPLICATE=0

if timeout 3 ros2 node list 2>/dev/null | \
   grep -qx '/controller_manager'
then
    echo "[FAIL] /controller_manager already exists"
    DUPLICATE=1
fi

if timeout 3 ros2 node list 2>/dev/null | \
   grep -qx '/motion_action_executor'
then
    echo "[FAIL] /motion_action_executor already exists"
    DUPLICATE=1
fi

if pgrep -af '[e]ncos_vcan_23_sim' >/dev/null 2>&1
then
    echo "[FAIL] ENCOS VCAN simulator is running"
    echo "Stop the VCAN qualification stack first."
    DUPLICATE=1
fi

if [ "$DUPLICATE" = "1" ]; then
    echo
    echo "Existing robot-control ownership detected."
    echo "Stop it from its owning terminal."
    exit 2
fi

echo "[PASS] no duplicate robot-control runtime"


# ============================================================
# 04. REQUIRE PHYSICAL SOCKETCAN DEVICES
# ============================================================

echo
echo "===== 04. PHYSICAL CAN DEVICE DISCOVERY ====="

for IFACE in can0 can1
do
    if ip link show "$IFACE" >/dev/null 2>&1
    then
        echo "[PASS] $IFACE exists"
    else
        echo "[FAIL] $IFACE does not exist"
        echo
        echo "Expected two physical SocketCAN adapters:"
        echo
        echo "  can0"
        echo "  can1"
        echo
        echo "No VCAN fallback will be created."
        exit 2
    fi
done


# ============================================================
# 05. CONFIGURE PHYSICAL CAN0 / CAN1
#
# ENCOS CAN contract:
#   Classical CAN
#   1 Mbit/s
#
# No CAN-FD configuration is introduced.
# ============================================================

echo
echo "===== 05. CONFIGURE CAN0 / CAN1 ====="

for IFACE in can0 can1
do
    echo
    echo "--- configuring $IFACE ---"

    sudo ip link set dev "$IFACE" down

    if [ "$?" -ne 0 ]; then
        echo "[FAIL] could not set $IFACE DOWN"
        exit 2
    fi

    sudo ip link set dev "$IFACE" \
      type can \
      bitrate 1000000 \
      restart-ms 100

    if [ "$?" -ne 0 ]; then
        echo "[FAIL] could not configure $IFACE for 1 Mbit/s classical CAN"
        exit 2
    fi

    sudo ip link set dev "$IFACE" up

    if [ "$?" -ne 0 ]; then
        echo "[FAIL] could not set $IFACE UP"
        exit 2
    fi
done


# ============================================================
# 06. VERIFY PHYSICAL CAN STATE
# ============================================================

echo
echo "===== 06. PHYSICAL CAN STATE ====="

CAN_FAIL=0

for IFACE in can0 can1
do
    echo
    echo "------------------------------------------------------------"
    echo " $IFACE"
    echo "------------------------------------------------------------"

    ip -details -statistics link show "$IFACE"

    if ! ip link show "$IFACE" | \
         grep -q '<[^>]*UP'
    then
        echo "[FAIL] $IFACE does not have the UP flag"
        CAN_FAIL=1
    else
        echo "[PASS] $IFACE UP"
    fi

    if ip -details link show "$IFACE" | \
       grep -qi 'BUS-OFF'
    then
        echo "[FAIL] $IFACE is BUS-OFF"
        CAN_FAIL=1
    else
        echo "[PASS] $IFACE not BUS-OFF"
    fi
done

if [ "$CAN_FAIL" = "1" ]; then
    echo
    echo "[FAIL] physical CAN preflight failed"
    exit 2
fi


# ============================================================
# 07. VERIFY THERE IS NO VCAN SIMULATOR OWNERSHIP
# ============================================================

echo
echo "===== 07. VCAN EXCLUSION ====="

if pgrep -af '[e]ncos_vcan_23_sim' >/dev/null 2>&1
then
    echo "[FAIL] virtual ENCOS simulator detected"
    exit 2
fi

echo "[PASS] no virtual ENCOS simulator"
echo "[PASS] physical ENCOS transport only"


# ============================================================
# 08. REAL ENCOS SAFETY NOTICE
# ============================================================

echo
echo "============================================================"
echo " REAL ENCOS HARDWARE MODE"
echo "============================================================"
echo
echo "The next launch opens:"
echo
echo "  can0"
echo "  can1"
echo
echo "and starts the validated 23-joint EncosSystemInterface."
echo
echo "The driver uses bumpless position initialization before"
echo "position output is armed."
echo
echo "No motion/action is automatically executed by this script."
echo
echo "============================================================"
echo

echo "Starting ENCOS ros2_control runtime..."

setsid ros2 launch \
  encos_driver \
  encos_nanopc_full23.launch.py \
  can0_interface:=can0 \
  can1_interface:=can1 &


echo
echo "Waiting for ENCOS controller_manager..."

CONTROLLER_MANAGER_READY=0

for _ in $(seq 1 60); do

  if ros2 service list 2>/dev/null | \
    grep -qx '/controller_manager/list_controllers'
  then

    CONTROLLER_MANAGER_READY=1
    break

  fi

  sleep 0.5

done

if [ "$CONTROLLER_MANAGER_READY" = "1" ]; then

  echo
  echo "ENCOS controller_manager detected."

else

  echo
  echo "WARNING: ENCOS controller_manager was not detected during startup wait."

fi

sleep 5


# ============================================================
# 02. VIRTUAL BMS
#
# Keep the same qualification provider used by nanopc_mujoco.sh.
#
# Replace this later with the physical BMS launch when moving
# from actual+REAL ENCOS qualification to full physical NanoPC.
# ============================================================

setsid ros2 launch \
  humanoid_bms \
  layer02_11_bms_virtual.launch.py &


# ============================================================
# 03. LAYER 03 STATE PIPELINE
#
# ACTUAL profile:
#   input_profile:=real
#   use_sim_time:=false
#
# NOTE:
# A valid pelvis IMU provider is required for synchronized=true.
# If no actual/virtual IMU is running, imu_valid will remain false
# and the JOINT_LIMIT_ONLY gate will correctly remain inhibited.
# ============================================================

setsid ros2 launch \
  humanoid_state_estimation \
  asimov_complete_layer03_pipeline.launch.py \
  input_profile:=real \
  use_sim_time:=false &


# ============================================================
# 04. CONTACT STATE
# ============================================================

setsid ros2 launch \
  humanoid_contact_estimation \
  contact_state_builder.launch.py \
  use_sim_time:=false &


# ============================================================
# 05. POWER MONITOR
# ============================================================

setsid ros2 launch \
  humanoid_power_monitor \
  power_monitor.launch.py \
  use_sim_time:=false &


# ============================================================
# 06. FALL DETECTOR
#
# Observation only.
# Does NOT authorize/block trajectory commands.
# ============================================================

setsid ros2 launch \
  humanoid_fall_detection \
  fall_state_detector.launch.py \
  use_sim_time:=false &


# ============================================================
# 07. JOINT-LIMIT CHECKER
#
# This is the ONLY dynamic software authorization input
# for position-trajectory commands.
# ============================================================

setsid ros2 launch \
  humanoid_safety \
  joint_limit_checker_passive.launch.py \
  use_sim_time:=false &


# ============================================================
# 08. THERMAL OBSERVER
#
# Dashboard observation only.
# Does NOT authorize/block trajectory commands.
# ============================================================

setsid ros2 launch \
  humanoid_safety \
  thermal_safety_passive.launch.py \
  safety_profile:=production &


# ============================================================
# 09. POSITION TRAJECTORY SAFETY GATE
#
# Public action:
#   /humanoid/control/follow_joint_trajectory
#
# Downstream action:
#   /position_trajectory_controller/follow_joint_trajectory
#
# Authorization:
#   JOINT_LIMIT_ONLY
# ============================================================

setsid ros2 launch \
  humanoid_safety \
  position_trajectory_safety_gate.launch.py \
  safety_profile:=production &


# ============================================================
# WAIT FOR SAFETY GATE
# ============================================================

echo
echo "Waiting for position trajectory safety gate..."

SAFETY_GATE_READY=0

for _ in $(seq 1 40); do

  if ros2 action list 2>/dev/null | \
    grep -qx \
      '/humanoid/control/follow_joint_trajectory'
  then

    SAFETY_GATE_READY=1
    break

  fi

  sleep 0.5

done

if [ "$SAFETY_GATE_READY" = "1" ]; then

  echo
  echo "Position trajectory safety gate detected."

else

  echo
  echo "WARNING: position trajectory safety gate was not detected during startup wait."

fi


# ============================================================
# 10. MOTION ACTION EXECUTOR
#
# NanoPC motion execution authority.
#
# Services:
#   /humanoid/motion/action/start
#   /humanoid/motion/action/stop
#
# State:
#   /humanoid/motion/action/state
#
# Database:
#   /home/member1/robot_project/humanoid_robot/
#       data/motion_library.db
#
# Sends trajectories ONLY to:
#   /humanoid/control/follow_joint_trajectory
#
# It does NOT connect directly to JTC.
#
# ACTUAL:
#   use_sim_time=false
# ============================================================

setsid ros2 run \
  humanoid_motion_library \
  motion_action_executor \
  --ros-args \
  -r __node:=motion_action_executor \
  -p database_path:=/home/member1/robot_project/humanoid_robot/data/motion_library.db \
  -p public_action:=/humanoid/control/follow_joint_trajectory \
  -p use_sim_time:=false &


# ============================================================
# 11. NANOPC COMPUTE MONITOR
#
# Actual NanoPC uses real compute telemetry.
# ============================================================

setsid ros2 launch \
  humanoid_compute \
  nanopc_t6_compute.launch.py \
  mode:=actual &


# ============================================================
# 12. DISTRIBUTED HEALTH
# ============================================================

setsid ros2 run \
  humanoid_dashboard_bridge \
  dashboard_distributed_health_aggregator \
  --ros-args \
  -r __node:=distributed_health_aggregator &


# ============================================================
# STARTUP SETTLE
# ============================================================

sleep 5


# ============================================================
# STARTUP STATUS
# ============================================================

echo
echo "============================================================"
echo " NANOPC ACTUAL + REAL ENCOS STACK STARTED"
echo "============================================================"

echo
echo "Core control:"
echo "  physical ENCOS motors"
echo "  can0 + can1"
echo "  EncosSystemInterface"
echo "  controller_manager"
echo "  joint_state_broadcaster"
echo "  position_trajectory_controller"
echo "  Joint-limit checker"
echo "  Position trajectory safety gate"

echo
echo "Motion execution:"
echo "  /motion_action_executor"
echo "  /humanoid/motion/action/start"
echo "  /humanoid/motion/action/stop"
echo "  /humanoid/motion/action/state"

echo
echo "Motion database:"
echo "  /home/member1/robot_project/humanoid_robot/data/motion_library.db"

echo
echo "Authorization policy:"
echo "  JOINT_LIMIT_ONLY"

echo
echo "ROS time:"
echo "  WALL CLOCK / use_sim_time=false"

echo
echo "ENCOS transport:"
echo "  can0 + can1"

echo
echo "humanoid_bringup:"
echo "  NOT USED"

echo
echo "Retired calibration runtime:"
echo "  NOT USED"


# ============================================================
# CONTROLLER CHECK
# ============================================================

echo
echo "===== CONTROLLERS ====="

ros2 control list_controllers || true


# ============================================================
# HARDWARE CHECK
# ============================================================

echo
echo "===== HARDWARE COMPONENT ====="

ros2 control list_hardware_components || true


# ============================================================
# ACTION OWNERSHIP CHECK
# ============================================================

echo
echo "===== PUBLIC ACTION ====="

ros2 action info \
  /humanoid/control/follow_joint_trajectory \
  2>/dev/null || true

echo
echo "===== INTERNAL JTC ACTION ====="

ros2 action info \
  /position_trajectory_controller/follow_joint_trajectory \
  2>/dev/null || true


# ============================================================
# RETIRED CALIBRATION NODE CHECK
# ============================================================

echo
echo "===== RETIRED CALIBRATION NODE CHECK ====="

CALIBRATION_NODES="$(
ros2 node list 2>/dev/null | \
grep -E \
  '/encos_calibration_(control|runtime|supervisor|diagnostics)' \
|| true
)"

if [ -z "$CALIBRATION_NODES" ]; then

  echo "[PASS] no retired calibration runtime nodes"

else

  echo "[FAIL] retired calibration nodes detected:"
  echo "$CALIBRATION_NODES"

fi


# ============================================================
# USEFUL CHECKS
# ============================================================

echo
echo "Useful checks:"
echo
echo "  ros2 node list | sort"
echo
echo "  ros2 control list_controllers"
echo
echo "  ros2 control list_hardware_components"
echo
echo "  ros2 control list_hardware_interfaces"
echo
echo "  ros2 topic echo /joint_states --once"
echo
echo "  ros2 node info /motion_action_executor"
echo
echo "  ros2 service type /humanoid/motion/action/start"
echo
echo "  ros2 service type /humanoid/motion/action/stop"
echo
echo "  ros2 action info /humanoid/control/follow_joint_trajectory"
echo
echo "  ros2 action info /position_trajectory_controller/follow_joint_trajectory"
echo
echo "  ros2 topic info /humanoid/motion/action/state --verbose"
echo
echo "  ros2 topic echo /humanoid/safety/joint_limit_status --once --field data"
echo
echo "  ros2 topic echo /humanoid/safety/position_trajectory_gate_status --once --field data"

echo
echo "IMPORTANT:"
echo "  Do not execute a motion until:"
echo "    joint_state_broadcaster = active"
echo "    position_trajectory_controller = active"
echo "    /joint_states contains finite values"
echo "    joint_limit_ok = true"
echo "    effective_authorization = true"

echo
echo "Press Ctrl+C once to stop everything started by this file."
echo "============================================================"
echo


# ============================================================
# KEEP TOP-LEVEL SCRIPT ALIVE
# ============================================================

wait
