#!/usr/bin/env bash
# Jetson Orin NX — virtual/replay sensor runtime.
# Replaces the Jetson machine-level humanoid_bringup launch.
# No humanoid_bringup launch file is called.

if [ "${BASH_SOURCE[0]}" != "$0" ]; then
    echo "[STOP] Do not source this file. Run it: ./jetson_virtual.sh"
    return 2
fi

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"

source "$SCRIPT_DIR/../common/ros_env.sh" || exit 1
source "$SCRIPT_DIR/../common/runtime_helpers.sh" || exit 1

runtime_install_trap

REALSENSE_BAG="${REALSENSE_BAG:-$HOME/robot_project/realsense_data/d435i/stairs.bag}"
ENABLE_OBJECT_DETECTION="${ENABLE_OBJECT_DETECTION:-0}"

echo
echo "============================================================"
echo " HUMANOID ROBOT — JETSON ORIN NX"
echo " MODE = VIRTUAL / REPLAY"
echo "============================================================"

runtime_require_command ros2 || exit 1

runtime_start_launch_if_available \
  humanoid_realsense \
  layer02_03_realsense_playback.launch.py \
  "RealSense D435i playback" \
  /tmp/humanoid_jetson_realsense_virtual.log \
  rosbag_filename:="$REALSENSE_BAG" \
  rosbag_loop:=true

runtime_start_launch_if_available \
  humanoid_lidar \
  layer02_04_lidar_virtual.launch.py \
  "LPX-T1M4 virtual LiDAR" \
  /tmp/humanoid_jetson_lidar_virtual.log

runtime_start_launch_if_available \
  humanoid_microphone \
  microphone_virtual_hardware_validation.launch.py \
  "XVF3800 virtual microphone" \
  /tmp/humanoid_jetson_microphone_virtual.log \
  fault_mode:=nominal

runtime_start_ros_run_if_available \
  humanoid_speaker \
  speaker_output \
  "Virtual speaker output" \
  /tmp/humanoid_jetson_speaker_virtual.log \
  --ros-args \
  -p backend:=virtual

runtime_start_ros_run_if_available \
  humanoid_compute \
  jetson_compute_monitor \
  "Jetson compute telemetry" \
  /tmp/humanoid_jetson_compute.log

if [ "$ENABLE_OBJECT_DETECTION" = "1" ]; then
    runtime_start_launch_if_available \
      humanoid_perception \
      object_detection.launch.py \
      "Object detection" \
      /tmp/humanoid_jetson_object_detection.log
fi

runtime_wait_forever
