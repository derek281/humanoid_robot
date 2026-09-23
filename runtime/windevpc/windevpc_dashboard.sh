#!/usr/bin/env bash
# WinDevPC dashboard runtime.
# Replaces windevpc_dashboard_bringup.launch.py.
# No humanoid_bringup launch file is called.

if [ "${BASH_SOURCE[0]}" != "$0" ]; then
    echo "[STOP] Do not source this file. Run it: ./windevpc_dashboard.sh"
    return 2
fi

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"

source "$SCRIPT_DIR/../common/ros_env.sh" || exit 1
source "$SCRIPT_DIR/../common/runtime_helpers.sh" || exit 1

runtime_install_trap

BACKEND_DIR="$HUMANOID_PROJECT_ROOT/dashboard/backend"
FRONTEND_DIR="$HUMANOID_PROJECT_ROOT/dashboard/frontend"

WINDEV_START_FRONTEND="${WINDEV_START_FRONTEND:-1}"
WINDEV_BACKEND_PORT="${WINDEV_BACKEND_PORT:-8000}"
WINDEV_FRONTEND_PORT="${WINDEV_FRONTEND_PORT:-4173}"

echo
echo "============================================================"
echo " HUMANOID ROBOT — WINDEVPC"
echo " DASHBOARD / ROS BRIDGE RUNTIME"
echo "============================================================"
echo "No actuator authority on WinDevPC."
echo "Transport to NanoPC/Jetson = ROS 2 DDS."
echo

runtime_require_command ros2 || exit 1
runtime_require_command python3 || exit 1
runtime_require_ros_package humanoid_dashboard_bridge || exit 1

if [ ! -d "$BACKEND_DIR" ]; then
    echo "[FAIL] dashboard backend missing: $BACKEND_DIR"
    exit 1
fi

BRIDGE_PREFIX="$(ros2 pkg prefix humanoid_dashboard_bridge)"
BRIDGE_CONFIG="$BRIDGE_PREFIX/share/humanoid_dashboard_bridge/config/dashboard_bridge.yaml"

if [ ! -f "$BRIDGE_CONFIG" ]; then
    echo "[FAIL] dashboard bridge config missing: $BRIDGE_CONFIG"
    exit 1
fi

mkdir -p /tmp/humanoid_dashboard

echo
echo "===== BACKEND ====="

(
    cd "$BACKEND_DIR" || exit 1
    python3 -m uvicorn \
      app.main:app \
      --host 0.0.0.0 \
      --no-access-log \
      --port "$WINDEV_BACKEND_PORT"
) > >(tee /tmp/humanoid_windev_backend.log) 2>&1 &

BACKEND_PID=$!
runtime_add_pid "$BACKEND_PID" "FastAPI dashboard backend"

sleep 1

echo
echo "===== CORE ROS DASHBOARD BRIDGE ====="

runtime_start_ros_run_if_available \
  humanoid_dashboard_bridge \
  dashboard_bridge \
  "Dashboard ROS bridge" \
  /tmp/humanoid_windev_dashboard_bridge.log \
  --ros-args \
  --params-file "$BRIDGE_CONFIG"

echo
echo "===== HTTP FORWARDERS ====="

runtime_start_ros_run_if_available \
  humanoid_dashboard_bridge \
  dashboard_joint_state_http_forwarder \
  "Joint-state HTTP forwarder" \
  /tmp/humanoid_windev_joint_state_forwarder.log

runtime_start_ros_run_if_available \
  humanoid_dashboard_bridge \
  dashboard_dynamic_joint_state_http_forwarder \
  "Dynamic-joint-state HTTP forwarder" \
  /tmp/humanoid_windev_dynamic_joint_state_forwarder.log

runtime_start_ros_run_if_available \
  humanoid_dashboard_bridge \
  dashboard_position_action_state_http_forwarder \
  "Position-action-state HTTP forwarder" \
  /tmp/humanoid_windev_position_action_forwarder.log

echo
echo "===== SENSOR / SYSTEM SNAPSHOT BRIDGES ====="

for SPEC in \
  "dashboard_realsense_rgb_snapshot|RealSense RGB snapshot" \
  "dashboard_realsense_depth_snapshot|RealSense depth snapshot" \
  "dashboard_lidar_snapshot_bridge|LiDAR snapshot" \
  "dashboard_imu_snapshot_bridge|IMU snapshot" \
  "dashboard_microphone_snapshot_bridge|Microphone snapshot" \
  "dashboard_speaker_snapshot_bridge|Speaker snapshot" \
  "dashboard_bms_snapshot_bridge|BMS snapshot" \
  "dashboard_robot_state_snapshot_bridge|Robot-state snapshot" \
  "dashboard_nanopc_compute_snapshot_bridge|NanoPC compute snapshot" \
  "dashboard_jetson_compute_snapshot_bridge|Jetson compute snapshot" \
  "dashboard_distributed_health_snapshot_bridge|Distributed-health snapshot" \
  "dashboard_thermal_status_snapshot_bridge|Thermal snapshot"
do
    EXE="${SPEC%%|*}"
    NAME="${SPEC#*|}"

    runtime_start_ros_run_if_available \
      humanoid_dashboard_bridge \
      "$EXE" \
      "$NAME" \
      "/tmp/humanoid_windev_${EXE}.log"
done

echo
echo "===== CALIBRATION DASHBOARD BRIDGE ====="

runtime_start_ros_run_if_available \
  humanoid_dashboard_bridge \
  dashboard_calibration_bridge \
  "Dashboard calibration bridge" \
  /tmp/humanoid_windev_calibration_bridge.log

echo
echo "===== FRONTEND ====="

if [ "$WINDEV_START_FRONTEND" = "1" ]; then
    if [ -x "$FRONTEND_DIR/node_modules/.bin/vite" ]; then
        (
            cd "$FRONTEND_DIR" || exit 1
            ./node_modules/.bin/vite \
              preview \
              --host 0.0.0.0 \
              --port "$WINDEV_FRONTEND_PORT"
        ) > >(tee /tmp/humanoid_windev_frontend.log) 2>&1 &

        FRONTEND_PID=$!
        runtime_add_pid "$FRONTEND_PID" "Vite dashboard frontend"
    else
        echo "[WARN] Vite binary not installed:"
        echo "       $FRONTEND_DIR/node_modules/.bin/vite"
        echo "[WARN] backend + ROS bridges will continue."
    fi
else
    echo "[INFO] frontend disabled by WINDEV_START_FRONTEND=0"
fi

echo
echo "Backend:  http://127.0.0.1:$WINDEV_BACKEND_PORT"
if [ "$WINDEV_START_FRONTEND" = "1" ]; then
    echo "Frontend: http://127.0.0.1:$WINDEV_FRONTEND_PORT"
fi

runtime_wait_forever
