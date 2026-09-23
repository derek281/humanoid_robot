#!/usr/bin/env bash

# ============================================================
# NanoPC T6 — SIMPLE ACTUAL CONTROL + VCAN — NO BRINGUP
#
# No MuJoCo.
# No humanoid_bringup package.
# No nanopc_t6.launch.py.
# No retired ENCOS calibration runtime nodes.
#
# ENCOS control architecture:
#
#   encos_vcan_23_sim
#          ↓
#     vcan0 + vcan1
#          ↓
#   EncosSystemInterface
#          ↓
#   ros2_control / controller_manager
#          ↓
#   joint_state_broadcaster
#   position_trajectory_controller
#
# NanoPC owns:
#   - ENCOS ros2_control / JTC
#   - joint-limit safety
#   - trajectory safety gate
#   - motion_action_executor
#   - motion database execution authority
#
# WinDevPC remains dashboard/client only.
#
# This is ACTUAL ENCOS architecture with VCAN transport.
# Physical ENCOS motors are NOT connected in this qualification.
#
# Press Ctrl+C once to stop all processes started below.
# ============================================================


trap '
echo
echo "============================================================"
echo " STOPPING NANOPC ACTUAL + VCAN NODES"
echo "============================================================"

jobs -pr | sed "s/^/-/" | xargs -r kill -INT -- 2>/dev/null || true

sleep 3

jobs -pr | sed "s/^/-/" | xargs -r kill -TERM -- 2>/dev/null || true

sleep 1

jobs -pr | sed "s/^/-/" | xargs -r kill -KILL -- 2>/dev/null || true

wait 2>/dev/null || true

echo
echo "All processes started by nanopc_actual.sh are stopped."

exit 0
' INT TERM


# ============================================================
# COMMON ROS ENVIRONMENT
# ============================================================

cd /home/member1/robot_project/humanoid_robot/ros2_ws

source /opt/ros/humble/setup.bash
source install/setup.bash

export ROS_DOMAIN_ID=20
export ROS_LOCALHOST_ONLY=0


# ============================================================
# 01. ENCOS ACTUAL ROS2_CONTROL RUNTIME OVER VCAN
#
# Replaces:
#
#   humanoid_mujoco
#   asimov_mujoco_position_runtime.launch.py
#
# With:
#
#   ENCOS VCAN simulator
#   EncosSystemInterface
#   controller_manager
#   joint_state_broadcaster
#   position_trajectory_controller
#
# No humanoid_bringup.
# ============================================================

echo
echo "============================================================"
echo " 01. ENCOS ACTUAL CONTROL RUNTIME + VCAN"
echo "============================================================"


# ------------------------------------------------------------
# 01A. CREATE VCAN0 / VCAN1
# ------------------------------------------------------------

sudo modprobe vcan

if ! ip link show vcan0 >/dev/null 2>&1; then
  sudo ip link add dev vcan0 type vcan
fi

if ! ip link show vcan1 >/dev/null 2>&1; then
  sudo ip link add dev vcan1 type vcan
fi

sudo ip link set vcan0 up
sudo ip link set vcan1 up

echo
echo "VCAN interfaces:"
ip -details link show vcan0
ip -details link show vcan1


# ------------------------------------------------------------
# 01B. START 23-JOINT ENCOS VCAN MOTOR SIMULATOR
#
# IMPORTANT:
# The simulator should use the safe neutral profile developed
# for actual+VCAN qualification before motion testing.
# ------------------------------------------------------------

echo
echo "Starting ENCOS 23-joint VCAN simulator..."

setsid ros2 launch \
  encos_driver \
  encos_vcan_23_sim.launch.py &

sleep 3


# ------------------------------------------------------------
# 01C. START ENCOS ROS2_CONTROL
#
# Direct ENCOS launch.
#
# This launch owns:
#   /controller_manager
#   /joint_state_broadcaster
#   /position_trajectory_controller
#
# Transport:
#   CAN0_INTERFACE -> vcan0
#   CAN1_INTERFACE -> vcan1
#
# The direct launch uses wall clock for the actual ENCOS
# hardware architecture.
# ------------------------------------------------------------

echo
echo "Starting ENCOS ros2_control runtime..."

setsid ros2 launch \
  encos_driver \
  encos_nanopc_full23.launch.py \
  can0_interface:=vcan0 \
  can1_interface:=vcan1 &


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
# from actual+VCAN qualification to full physical NanoPC.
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
echo " NANOPC ACTUAL + VCAN STACK STARTED"
echo "============================================================"

echo
echo "Core control:"
echo "  ENCOS VCAN simulator"
echo "  vcan0 + vcan1"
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
echo "  vcan0 + vcan1"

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
