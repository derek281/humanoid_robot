#!/usr/bin/env bash

# ============================================================
# NanoPC T6 — SIMPLE MUJOCO ONLY — NO CALIBRATION
#
# No actual-hardware mode.
# No humanoid_bringup package.
# No configuration variables.
# No ENCOS calibration packages, nodes, launch files,
# or calibration runtime.
#
# MuJoCo uses simulated joint/IMU state directly.
#
# NanoPC owns:
#   - ros2_control / JTC
#   - joint-limit safety
#   - trajectory safety gate
#   - motion_action_executor
#   - motion database execution authority
#
# WinDevPC remains dashboard/client only.
#
# Press Ctrl+C once to stop all processes started below.
# ============================================================


trap '
echo
echo "============================================================"
echo " STOPPING NANOPC MUJOCO NODES"
echo "============================================================"

jobs -pr | sed "s/^/-/" | xargs -r kill -INT -- 2>/dev/null || true

sleep 3

jobs -pr | sed "s/^/-/" | xargs -r kill -TERM -- 2>/dev/null || true

sleep 1

jobs -pr | sed "s/^/-/" | xargs -r kill -KILL -- 2>/dev/null || true

wait 2>/dev/null || true

echo
echo "All processes started by nanopc_mujoco.sh are stopped."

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
# 01. MUJOCO POSITION RUNTIME
#
# Owns:
#   /controller_manager
#   /joint_states
#   /position_trajectory_controller
#   /pelvis_imu_broadcaster
#
# No calibration.
# ============================================================

setsid ros2 launch \
  humanoid_mujoco \
  asimov_mujoco_position_runtime.launch.py &


echo
echo "Waiting for MuJoCo runtime..."

sleep 10


# ============================================================
# 02. VIRTUAL BMS
# ============================================================

setsid ros2 launch \
  humanoid_bms \
  layer02_11_bms_virtual.launch.py &


# ============================================================
# 03. LAYER 03 STATE PIPELINE
# ============================================================

setsid ros2 launch \
  humanoid_state_estimation \
  asimov_complete_layer03_pipeline.launch.py \
  input_profile:=mujoco \
  use_sim_time:=true &


# ============================================================
# 04. CONTACT STATE
# ============================================================

setsid ros2 launch \
  humanoid_contact_estimation \
  contact_state_builder.launch.py \
  use_sim_time:=true &


# ============================================================
# 05. POWER MONITOR
# ============================================================

setsid ros2 launch \
  humanoid_power_monitor \
  power_monitor.launch.py \
  use_sim_time:=true &


# ============================================================
# 06. FALL DETECTOR
#
# Observation only.
# Does NOT authorize/block trajectory commands.
# ============================================================

setsid ros2 launch \
  humanoid_fall_detection \
  fall_state_detector.launch.py \
  use_sim_time:=true &


# ============================================================
# 07. JOINT-LIMIT CHECKER
#
# This is the ONLY dynamic software authorization input
# for position-trajectory commands.
# ============================================================

setsid ros2 launch \
  humanoid_safety \
  joint_limit_checker_passive.launch.py \
  use_sim_time:=true &


# ============================================================
# 08. THERMAL OBSERVER
#
# Dashboard observation only.
# Does NOT authorize/block trajectory commands.
# ============================================================

setsid ros2 launch \
  humanoid_safety \
  thermal_safety_passive.launch.py \
  safety_profile:=simulation &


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
  safety_profile:=simulation &


# ============================================================
# WAIT FOR SAFETY GATE
#
# The executor can start before the action server is available,
# but waiting here gives a cleaner deterministic startup.
# ============================================================

echo
echo "Waiting for position trajectory safety gate..."

for _ in $(seq 1 40); do

  if ros2 action list 2>/dev/null | \
    grep -qx \
      '/humanoid/control/follow_joint_trajectory'
  then

    echo
    echo "Position trajectory safety gate detected."

    break
  fi

  sleep 0.5

done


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
# Reads:
#   /home/member1/robot_project/humanoid_robot/
#       data/motion_library.db
#
# Sends trajectories ONLY to:
#   /humanoid/control/follow_joint_trajectory
#
# It does NOT connect directly to JTC.
#
# MuJoCo:
#   use_sim_time=true
#
# Current Layer 09-11 executor behavior:
#   canonical Initial Pose is loaded implicitly
#   before saved action_steps.
# ============================================================

setsid ros2 run \
  humanoid_motion_library \
  motion_action_executor \
  --ros-args \
  -r __node:=motion_action_executor \
  -p database_path:=/home/member1/robot_project/humanoid_robot/data/motion_library.db \
  -p public_action:=/humanoid/control/follow_joint_trajectory \
  -p use_sim_time:=true &


# ============================================================
# 11. NANOPC COMPUTE MONITOR
# ============================================================

setsid ros2 launch \
  humanoid_compute \
  nanopc_t6_compute.launch.py \
  mode:=virtual &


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

sleep 3


# ============================================================
# RUNNING
# ============================================================

echo
echo "============================================================"
echo " NANOPC MUJOCO STACK STARTED"
echo "============================================================"

echo
echo "Core control:"
echo "  MuJoCo position runtime"
echo "  JointTrajectoryController"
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
echo "Calibration:"
echo "  DISABLED / NOT USED BY MUJOCO"

echo
echo "Useful checks:"
echo
echo "  ros2 node list | sort"
echo
echo "  ros2 control list_controllers"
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
echo "  ros2 topic echo /humanoid/safety/position_trajectory_gate_status --once --field data"

echo
echo "Press Ctrl+C once to stop everything started by this file."
echo "============================================================"
echo


# ============================================================
# KEEP TOP-LEVEL SCRIPT ALIVE
# ============================================================

wait