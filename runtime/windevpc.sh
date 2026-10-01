#!/usr/bin/env bash

# ============================================================
# HUMANOID ROBOT — WINDEVPC
#
# STARTUP ONLY
#
# Role:
#
#   Dashboard / visualization / ROS integration
#
# Starts existing developed components:
#
#   01. RealSense RGB snapshot bridge
#   02. RealSense depth snapshot bridge
#   03. LiDAR snapshot bridge
#   04. Perception result snapshot bridge
#   05. Fused perception image snapshot bridge
#   06. IMU snapshot bridge
#   07. Microphone snapshot bridge
#   08. Speaker snapshot bridge
#   09. BMS snapshot bridge
#   10. NanoPC compute snapshot bridge
#   11. Jetson compute snapshot bridge
#   12. ENCOS decoded-state observer
#   13. FastAPI + React dashboard
#
# Dashboard:
#
#   http://localhost:8000
#
# No Vite runtime.
# No port 4173.
# No duplicate Dashboard bridge implementation.
#
# Testing:
#   separate windevpc_test.sh
#
# Cleanup:
#   separate windevpc_clean.sh
# ============================================================


export HOME=/home/member1

ROOT="/home/member1/robot_project/humanoid_robot"
WS="$ROOT/ros2_ws"

DASHBOARD="$ROOT/dashboard"
BACKEND="$DASHBOARD/backend"

RUNTIME="$DASHBOARD/runtime"
LOG_DIR="$DASHBOARD/logs"

FASTAPI_PGID_FILE="$RUNTIME/fastapi_dashboard.pgid"
FASTAPI_LOG="$LOG_DIR/fastapi_dashboard.log"

mkdir -p "$RUNTIME"
mkdir -p "$LOG_DIR"


# ============================================================
# ROS ENVIRONMENT
# ============================================================

source /opt/ros/humble/setup.bash
source "$WS/install/setup.bash"

export ROS_DOMAIN_ID=20
export ROS_LOCALHOST_ONLY=0
export RMW_IMPLEMENTATION=rmw_fastrtps_cpp


echo
echo "============================================================"
echo " HUMANOID ROBOT — WINDEVPC STARTUP"
echo "============================================================"

echo
echo "===== ROS PACKAGE PREFLIGHT ====="

if ros2 pkg prefix humanoid_dashboard_bridge >/dev/null 2>&1
then
    echo "PASS: humanoid_dashboard_bridge available"
    echo "prefix=$(ros2 pkg prefix humanoid_dashboard_bridge)"
else
    echo "FAIL: humanoid_dashboard_bridge package unavailable"
    echo
    echo "Expected workspace:"
    echo "  $WS"
    echo
    echo "Run:"
    echo "  source /opt/ros/humble/setup.bash"
    echo "  source $WS/install/setup.bash"
    exit 1
fi


# ============================================================
# HELPER
#
# Each component gets a separate process group.
#
# This keeps windevpc.sh simple and allows a future
# windevpc_clean.sh to stop exact owned groups.
# ============================================================

start_ros_group()
{
    NAME="$1"
    EXECUTABLE="$2"
    PGID_FILE="$3"
    LOG_FILE="$4"

    rm -f "$PGID_FILE"

    echo
    echo "[START] $NAME"

    setsid bash -c "
        source /opt/ros/humble/setup.bash
        source '$WS/install/setup.bash'

        export ROS_DOMAIN_ID=20
        export ROS_LOCALHOST_ONLY=0
        export RMW_IMPLEMENTATION=rmw_fastrtps_cpp

        echo \"\$(ps -o pgid= -p \$\$ | tr -d ' ')\" > '$PGID_FILE'

        exec ros2 run \
            humanoid_dashboard_bridge \
            '$EXECUTABLE'
    " \
        > "$LOG_FILE" \
        2>&1 &

    START_PID=$!

    echo "        starter PID=$START_PID"
}


# ============================================================
# 01. REALSENSE RGB
# ============================================================

start_ros_group \
    "RealSense RGB Snapshot" \
    "dashboard_realsense_rgb_snapshot" \
    "$RUNTIME/dashboard_realsense_rgb_snapshot.pgid" \
    "$LOG_DIR/dashboard_realsense_rgb_snapshot.log"


# ============================================================
# 02. REALSENSE DEPTH
# ============================================================

start_ros_group \
    "RealSense Depth Snapshot" \
    "dashboard_realsense_depth_snapshot" \
    "$RUNTIME/dashboard_realsense_depth_snapshot.pgid" \
    "$LOG_DIR/dashboard_realsense_depth_snapshot.log"


# ============================================================
# 03. LIDAR
# ============================================================

start_ros_group \
    "LiDAR Snapshot" \
    "dashboard_lidar_snapshot_bridge" \
    "$RUNTIME/dashboard_lidar_snapshot_bridge.pgid" \
    "$LOG_DIR/dashboard_lidar_snapshot_bridge.log"


# ============================================================
# 04. PERCEPTION STRUCTURED RESULT
#
# Input:
#   /perception/fused/result
# ============================================================

start_ros_group \
    "Perception Result Snapshot" \
    "dashboard_perception_snapshot_bridge" \
    "$RUNTIME/dashboard_perception_snapshot_bridge.pgid" \
    "$LOG_DIR/dashboard_perception_snapshot_bridge.log"


# ============================================================
# 05. PERCEPTION FUSED IMAGE
#
# Input:
#   /perception/fused/image/compressed
#
# Dashboard route remains the existing perception image API.
# ============================================================

start_ros_group \
    "Perception Fused Image Snapshot" \
    "dashboard_perception_debug_snapshot_bridge" \
    "$RUNTIME/dashboard_perception_debug_snapshot_bridge.pgid" \
    "$LOG_DIR/dashboard_perception_debug_snapshot_bridge.log"


# ============================================================
# 06. IMU
# ============================================================

start_ros_group \
    "IMU Snapshot" \
    "dashboard_imu_snapshot_bridge" \
    "$RUNTIME/dashboard_imu_snapshot_bridge.pgid" \
    "$LOG_DIR/dashboard_imu_snapshot_bridge.log"


# ============================================================
# 07. MICROPHONE
# ============================================================

start_ros_group \
    "Microphone Snapshot" \
    "dashboard_microphone_snapshot_bridge" \
    "$RUNTIME/dashboard_microphone_snapshot_bridge.pgid" \
    "$LOG_DIR/dashboard_microphone_snapshot_bridge.log"


# ============================================================
# 08. SPEAKER
# ============================================================

start_ros_group \
    "Speaker Snapshot" \
    "dashboard_speaker_snapshot_bridge" \
    "$RUNTIME/dashboard_speaker_snapshot_bridge.pgid" \
    "$LOG_DIR/dashboard_speaker_snapshot_bridge.log"


# ============================================================
# 09. BMS
# ============================================================

start_ros_group \
    "BMS Snapshot" \
    "dashboard_bms_snapshot_bridge" \
    "$RUNTIME/dashboard_bms_snapshot_bridge.pgid" \
    "$LOG_DIR/dashboard_bms_snapshot_bridge.log"


# ============================================================
# 10. NANOPC COMPUTE
# ============================================================

start_ros_group \
    "NanoPC Compute Snapshot" \
    "dashboard_nanopc_compute_snapshot_bridge" \
    "$RUNTIME/dashboard_nanopc_compute_snapshot_bridge.pgid" \
    "$LOG_DIR/dashboard_nanopc_compute_snapshot_bridge.log"


# ============================================================
# 11. JETSON COMPUTE
# ============================================================

start_ros_group \
    "Jetson Compute Snapshot" \
    "dashboard_jetson_compute_snapshot_bridge" \
    "$RUNTIME/dashboard_jetson_compute_snapshot_bridge.pgid" \
    "$LOG_DIR/dashboard_jetson_compute_snapshot_bridge.log"


# ============================================================
# 12. ENCOS DECODED STATE OBSERVER
# ============================================================

start_ros_group \
    "ENCOS Decoded State Observer" \
    "dashboard_encos_decoded_state_observer" \
    "$RUNTIME/dashboard_encos_decoded_state_observer.pgid" \
    "$LOG_DIR/dashboard_encos_decoded_state_observer.log"


# ============================================================
# 13. ROBOT STATE SNAPSHOT
#
# Inputs:
#   /humanoid/state/contact
#   /humanoid/state/fall
#   /humanoid/state/floating_base
#
# Output:
#   /tmp/humanoid_dashboard/robot_state.json
#
# Dashboard API:
#   /api/robot/state
# ============================================================

start_ros_group \
    "Robot State Snapshot" \
    "dashboard_robot_state_snapshot_bridge" \
    "$RUNTIME/dashboard_robot_state_snapshot_bridge.pgid" \
    "$LOG_DIR/dashboard_robot_state_snapshot_bridge.log"


# Execute Pose uses this client to forward validated commands to the
# NanoPC public safety-gate action, /humanoid/control/follow_joint_trajectory.
start_ros_group \
    "Position Trajectory Client" \
    "dashboard_position_trajectory_client" \
    "$RUNTIME/dashboard_position_trajectory_client.pgid" \
    "$LOG_DIR/dashboard_position_trajectory_client.log"


# ============================================================
# Give ROS bridges a moment to initialize
# ============================================================

sleep 2


# ============================================================
# 14. FASTAPI + REACT
#
# React production dist is served through FastAPI.
#
# ONE dashboard port:
#
#   8000
#
# ============================================================

echo


# ============================================================
# NANOPC -> WINDEVPC JOINT STATE FORWARDER
# ============================================================

echo
echo "[START] NanoPC Joint State Forwarder"

setsid bash -c "
    source /opt/ros/humble/setup.bash
    source '$WS/install/setup.bash'

    export ROS_DOMAIN_ID=20
    export ROS_LOCALHOST_ONLY=0
    export RMW_IMPLEMENTATION=rmw_fastrtps_cpp

    exec ros2 run \
        humanoid_dashboard_bridge \
        dashboard_joint_state_http_forwarder
" \
    > /tmp/dashboard_joint_state_http_forwarder.log \
    2>&1 &

JOINT_FORWARDER_PID=$!

echo "        starter PID=$JOINT_FORWARDER_PID"


# ============================================================
# NANOPC -> WINDEVPC POSITION ACTION STATE FORWARDER
# ============================================================

echo
echo "[START] NanoPC Position Action State Forwarder"

setsid bash -c "
    source /opt/ros/humble/setup.bash
    source '$WS/install/setup.bash'

    export ROS_DOMAIN_ID=20
    export ROS_LOCALHOST_ONLY=0
    export RMW_IMPLEMENTATION=rmw_fastrtps_cpp

    exec ros2 run \
        humanoid_dashboard_bridge \
        dashboard_position_action_state_http_forwarder
" \
    > /tmp/dashboard_position_action_state_http_forwarder.log \
    2>&1 &

POSITION_FORWARDER_PID=$!

echo "        starter PID=$POSITION_FORWARDER_PID"


echo
# ============================================================
# SELECT BACKEND PYTHON
#
# Use the venv only when it actually contains both FastAPI
# and Uvicorn. Otherwise use the system Python environment.
# ============================================================

PYTHON=""

if [ -x "$BACKEND/.venv/bin/python" ]; then
    if "$BACKEND/.venv/bin/python" -c 'import fastapi, uvicorn' >/dev/null 2>&1
    then
        PYTHON="$BACKEND/.venv/bin/python"
    fi
fi

if [ -z "$PYTHON" ]; then
    if python3 -c 'import fastapi, uvicorn' /dev/null 2>&1
    then
        PYTHON="$(command -v python3)"
    fi

fi


if [ -z "$PYTHON" ]; then

    echo
    echo "[FAIL] No Python runtime contains FastAPI + Uvicorn."
    echo
    echo "Checked:"
    echo "  $BACKEND/.venv/bin/python"
    echo "  $(command -v python3)"
    echo
    echo "FastAPI dashboard was NOT started."

else

    echo
    echo "[INFO] Dashboard Python:"
    echo "       $PYTHON"

fi


if [ -n "$PYTHON" ]; then

    setsid bash -c "
        echo \"\$(ps -o pgid= -p \$\$ | tr -d ' ')\" > '$FASTAPI_PGID_FILE'

        cd '$BACKEND'

        exec '$PYTHON' \
            -m uvicorn \
            app.main:app \
            --host 0.0.0.0 \
            --port 8000
    " \
        > "$FASTAPI_LOG" \
        2>&1 &


    FASTAPI_PID=$!


    echo "        starter PID=$FASTAPI_PID"

else

    FASTAPI_PID=""

fi


# ============================================================
# STATUS
# ============================================================

echo
echo "============================================================"
echo " WINDEVPC STARTED"
echo "============================================================"

echo
echo "Dashboard:"
echo "  http://localhost:8000"

echo
echo "ROS:"
echo "  ROS_DOMAIN_ID=20"
echo "  ROS_LOCALHOST_ONLY=0"

echo
echo "Sensor bridges:"
echo "  RGB"
echo "  Depth"
echo "  LiDAR"
echo "  IMU"
echo "  Microphone"
echo "  Speaker"
echo "  BMS"

echo
echo "Perception:"
echo "  Structured fused result bridge"
echo "  Single fused image bridge"

echo
echo "Compute:"
echo "  NanoPC"
echo "  Jetson"

echo
echo "ENCOS:"
echo "  decoded-state observer"

echo
echo "Robot State:"
echo "  contact snapshot"
echo "  fall snapshot"
echo "  floating-base snapshot"
echo "  /api/robot/state"

echo
echo "Frontend:"
echo "  React production dist"
echo "  served by FastAPI"

echo
echo "Ports:"
echo "  8000"
echo "  no 4173"

echo
echo "This startup script performs NO tests."
echo "This startup script performs NO cleanup."
echo
echo "============================================================"

