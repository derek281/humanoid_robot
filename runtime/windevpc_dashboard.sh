#!/usr/bin/env bash

# ============================================================
# WinDevPC Dashboard — SIMPLE DIRECT STARTUP
# No humanoid_bringup
# No ENCOS calibration runtime
# No fake/virtual hardware fixtures
# WinDevPC remains dashboard / telemetry / request interface only
# ============================================================

cd /home/member1/robot_project/humanoid_robot/ros2_ws

source /opt/ros/humble/setup.bash
source install/setup.bash

export ROS_DOMAIN_ID=20
export ROS_LOCALHOST_ONLY=0

mkdir -p /tmp/humanoid_dashboard

# ============================================================
# FASTAPI BACKEND
# ============================================================

cd /home/member1/robot_project/humanoid_robot/dashboard/backend

python3 -m uvicorn app.main:app \
  --host 0.0.0.0 \
  --port 8000 &

sleep 2

# ============================================================
# FRONTEND
# ============================================================

# cd /home/member1/robot_project/humanoid_robot/dashboard/frontend

# npm run dev -- \
#   --host 0.0.0.0 \
#   --port 4173 \
#   --strictPort &

# sleep 2

# ============================================================
# ROS 2 DASHBOARD BRIDGE
# ============================================================

cd /home/member1/robot_project/humanoid_robot/ros2_ws

ros2 run \
  humanoid_dashboard_bridge \
  dashboard_bridge \
  --ros-args \
  -r __node:=humanoid_dashboard_bridge &

# ============================================================
# JOINT STATE -> FASTAPI
# ============================================================

ros2 run \
  humanoid_dashboard_bridge \
  dashboard_joint_state_http_forwarder \
  --ros-args \
  -r __node:=dashboard_joint_state_http_forwarder &

# ============================================================
# POSITION ACTION STATE -> FASTAPI
# ============================================================

ros2 run \
  humanoid_dashboard_bridge \
  dashboard_position_action_state_http_forwarder \
  --ros-args \
  -r __node:=dashboard_position_action_state_http_forwarder &

# ============================================================
# REALSENSE SNAPSHOTS
# ============================================================

ros2 run \
  humanoid_dashboard_bridge \
  dashboard_realsense_rgb_snapshot \
  --ros-args \
  -r __node:=dashboard_realsense_rgb_snapshot &

ros2 run \
  humanoid_dashboard_bridge \
  dashboard_realsense_depth_snapshot \
  --ros-args \
  -r __node:=dashboard_realsense_depth_snapshot &

# ============================================================
# LIDAR
# ============================================================

ros2 run \
  humanoid_dashboard_bridge \
  dashboard_lidar_snapshot_bridge \
  --ros-args \
  -r __node:=dashboard_lidar_snapshot_bridge &

# ============================================================
# IMU
# ============================================================

ros2 run \
  humanoid_dashboard_bridge \
  dashboard_imu_snapshot_bridge \
  --ros-args \
  -r __node:=dashboard_imu_snapshot_bridge &

# ============================================================
# MICROPHONE
# ============================================================

ros2 run \
  humanoid_dashboard_bridge \
  dashboard_microphone_snapshot_bridge \
  --ros-args \
  -r __node:=dashboard_microphone_snapshot_bridge &

# ============================================================
# SPEAKER
# ============================================================

ros2 run \
  humanoid_dashboard_bridge \
  dashboard_speaker_snapshot_bridge \
  --ros-args \
  -r __node:=dashboard_speaker_snapshot_bridge &

# ============================================================
# BMS
# ============================================================

ros2 run \
  humanoid_dashboard_bridge \
  dashboard_bms_snapshot_bridge \
  --ros-args \
  -r __node:=dashboard_bms_snapshot_bridge &

# ============================================================
# NANOPC COMPUTE
# ============================================================

ros2 run \
  humanoid_dashboard_bridge \
  dashboard_nanopc_compute_snapshot_bridge \
  --ros-args \
  -r __node:=dashboard_nanopc_compute_snapshot_bridge &

# ============================================================
# JETSON COMPUTE
# ============================================================

ros2 run \
  humanoid_dashboard_bridge \
  dashboard_jetson_compute_snapshot_bridge \
  --ros-args \
  -r __node:=dashboard_jetson_compute_snapshot_bridge &

# ============================================================
# DISTRIBUTED HEALTH
# ============================================================

ros2 run \
  humanoid_dashboard_bridge \
  dashboard_distributed_health_snapshot_bridge \
  --ros-args \
  -r __node:=dashboard_distributed_health_snapshot_bridge &

# ============================================================
# THERMAL STATUS — DASHBOARD OBSERVATION ONLY
# ============================================================

ros2 run \
  humanoid_dashboard_bridge \
  dashboard_thermal_status_snapshot_bridge \
  --ros-args \
  -r __node:=dashboard_thermal_status_snapshot_bridge &

# ============================================================
# ROBOT STATE SNAPSHOT
# ============================================================

if ros2 pkg executables humanoid_dashboard_bridge | grep -q 'dashboard_robot_state_snapshot_bridge'; then
  ros2 run \
    humanoid_dashboard_bridge \
    dashboard_robot_state_snapshot_bridge \
    --ros-args \
    -r __node:=dashboard_robot_state_snapshot_bridge &
fi

# ============================================================
# DYNAMIC JOINT STATE FORWARDER
# ============================================================

if ros2 pkg executables humanoid_dashboard_bridge | grep -q 'dashboard_dynamic_joint_state_http_forwarder'; then
  ros2 run \
    humanoid_dashboard_bridge \
    dashboard_dynamic_joint_state_http_forwarder \
    --ros-args \
    -r __node:=dashboard_dynamic_joint_state_http_forwarder &
fi

# ============================================================
# IMPORTANT
# ============================================================
# WinDevPC does NOT start:
#   ENCOS motor drivers
#   ros2_control controller_manager
#   JointTrajectoryController
#   calibration runtime / supervisor / diagnostics
#   MuJoCo runtime
#   RealSense / LiDAR / microphone / speaker hardware drivers
#   fake hardware fixtures
#
# NanoPC and Jetson publish source ROS topics over DDS.
# WinDevPC only receives, forwards, displays, and sends high-level requests.
# ============================================================

wait
