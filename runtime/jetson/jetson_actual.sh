#!/usr/bin/env bash
# Jetson Orin NX — physical sensor runtime.
# Replaces the Jetson machine-level humanoid_bringup launch.
# No humanoid_bringup launch file is called.

if [ "${BASH_SOURCE[0]}" != "$0" ]; then
    echo "[STOP] Do not source this file. Run it: ./jetson_actual.sh"
    return 2
fi

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"

source "$SCRIPT_DIR/../common/ros_env.sh" || exit 1
source "$SCRIPT_DIR/../common/runtime_helpers.sh" || exit 1

runtime_install_trap

SPEAKER_ALSA_DEVICE="${SPEAKER_ALSA_DEVICE:-default}"
ENABLE_OBJECT_DETECTION="${ENABLE_OBJECT_DETECTION:-0}"

echo
echo "============================================================"
echo " HUMANOID ROBOT — JETSON ORIN NX"
echo " MODE = ACTUAL / PHYSICAL SENSORS"
echo "============================================================"

runtime_require_command ros2 || exit 1

runtime_start_launch_if_available \
  humanoid_realsense \
  layer02_03_realsense.launch.py \
  "RealSense D435i" \
  /tmp/humanoid_jetson_realsense_actual.log

runtime_start_launch_if_available \
  humanoid_lidar \
  layer02_04_lpx_t1.launch.py \
  "LPX-T1M4 LiDAR" \
  /tmp/humanoid_jetson_lidar_actual.log

runtime_start_launch_if_available \
  humanoid_microphone \
  microphone_production.launch.py \
  "XVF3800 microphone" \
  /tmp/humanoid_jetson_microphone_actual.log

runtime_start_ros_run_if_available \
  humanoid_speaker \
  speaker_output \
  "ALSA speaker output" \
  /tmp/humanoid_jetson_speaker_actual.log \
  --ros-args \
  -p backend:=alsa \
  -p alsa_device:="$SPEAKER_ALSA_DEVICE"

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
