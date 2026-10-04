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
#   12. ENCOS decoded-state observer (runs inside FastAPI)
#   13. Robot state snapshot bridge
#   14. Position trajectory client
#   15. NanoPC joint-state HTTP forwarder
#   16. NanoPC position-action-state HTTP forwarder
#   17. FastAPI + React dashboard
#
# Dashboard:
#
#   http://localhost:8000
#
# No Vite runtime.
# No port 4173.
# No duplicate Dashboard bridge implementation.
#
# The script refuses to start when a dashboard is already
# running, then verifies every node and /api/health. It exits
# non-zero when any startup check fails.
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

FASTAPI_PORT=8002

FASTAPI_PGID_FILE="$RUNTIME/fastapi_dashboard.pgid"
FASTAPI_LOG="$LOG_DIR/fastapi_dashboard.log"

# Resolved before any cd: BASH_SOURCE may be a relative path.
RUNTIME_DIR="$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")"
RUNTIME_CLEANUP_SCRIPT="$RUNTIME_DIR/windevpc_clean.sh"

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

if ! source "$RUNTIME_DIR/runtime_checks.sh"
then
    echo "ERROR: $RUNTIME_DIR/runtime_checks.sh could not be loaded."
    exit 1
fi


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
# EXISTING DASHBOARD CHECK
#
# A second position trajectory client would forward every
# Execute Pose request a second time.
# ============================================================

# Every bridge below runs as a ROS node of the same name.
DASHBOARD_NODES=(
    dashboard_realsense_rgb_snapshot
    dashboard_realsense_depth_snapshot
    dashboard_lidar_snapshot_bridge
    dashboard_perception_snapshot_bridge
    dashboard_perception_debug_snapshot_bridge
    dashboard_imu_snapshot_bridge
    dashboard_microphone_snapshot_bridge
    dashboard_speaker_snapshot_bridge
    dashboard_bms_snapshot_bridge
    dashboard_nanopc_compute_snapshot_bridge
    dashboard_jetson_compute_snapshot_bridge
    dashboard_robot_state_snapshot_bridge
    dashboard_position_trajectory_client
    dashboard_joint_state_http_forwarder
    dashboard_position_action_state_http_forwarder
)

echo
echo "===== EXISTING DASHBOARD CHECK ====="

runtime_require_free_port \
    "$FASTAPI_PORT" \
    "FastAPI dashboard"

runtime_require_clean_domain \
    "${DASHBOARD_NODES[@]/#//}"


# ============================================================
# HELPER
#
# Each component gets a separate process group and writes its
# PGID file for diagnostics. windevpc_clean.sh stops components
# by exact executable name and removes these files.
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
#
# Not a separate process. It runs inside the FastAPI backend
# (dashboard/backend/app/encos_decoded_ros_state_observer.py)
# and starts on first use by the calibration API, so it is not
# part of the startup check.
# ============================================================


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


# ============================================================
# 14. POSITION TRAJECTORY CLIENT
#
# Execute Pose uses this client to forward validated commands to
# the NanoPC public safety-gate action:
#   /humanoid/control/follow_joint_trajectory
# ============================================================

start_ros_group \
    "Position Trajectory Client" \
    "dashboard_position_trajectory_client" \
    "$RUNTIME/dashboard_position_trajectory_client.pgid" \
    "$LOG_DIR/dashboard_position_trajectory_client.log"


# ============================================================
# 15. NANOPC -> WINDEVPC JOINT STATE FORWARDER
# ============================================================

start_ros_group \
    "NanoPC Joint State Forwarder" \
    "dashboard_joint_state_http_forwarder" \
    "$RUNTIME/dashboard_joint_state_http_forwarder.pgid" \
    "$LOG_DIR/dashboard_joint_state_http_forwarder.log"


# ============================================================
# 16. NANOPC -> WINDEVPC POSITION ACTION STATE FORWARDER
# ============================================================

start_ros_group \
    "NanoPC Position Action State Forwarder" \
    "dashboard_position_action_state_http_forwarder" \
    "$RUNTIME/dashboard_position_action_state_http_forwarder.pgid" \
    "$LOG_DIR/dashboard_position_action_state_http_forwarder.log"


# ============================================================
# 17. FASTAPI + REACT
#
# React production dist is served through FastAPI.
#
# ONE dashboard port:
#
#   8000
#
# ============================================================

echo
echo "===== 17. FASTAPI + REACT ====="

# ------------------------------------------------------------
# SELECT BACKEND PYTHON
#
# Use the venv only when it actually contains both FastAPI
# and Uvicorn. Otherwise use the system Python environment.
# ------------------------------------------------------------

PYTHON=""

if [ -x "$BACKEND/.venv/bin/python" ]; then
    if "$BACKEND/.venv/bin/python" -c 'import fastapi, uvicorn' >/dev/null 2>&1
    then
        PYTHON="$BACKEND/.venv/bin/python"
    fi
fi

if [ -z "$PYTHON" ]; then
    if python3 -c 'import fastapi, uvicorn' >/dev/null 2>&1
    then
        PYTHON="$(command -v python3)"
    fi
fi


if [ -z "$PYTHON" ]; then

    echo
    echo "Checked:"
    echo "  $BACKEND/.venv/bin/python"
    echo "  $(command -v python3)"
    echo
    runtime_fail "No Python runtime contains FastAPI + Uvicorn; dashboard NOT started"

    FASTAPI_PID=""

else

    echo
    echo "[INFO] Dashboard Python:"
    echo "       $PYTHON"

    echo
    echo "[START] FastAPI Dashboard"

    setsid bash -c "
        echo \"\$(ps -o pgid= -p \$\$ | tr -d ' ')\" > '$FASTAPI_PGID_FILE'

        cd '$BACKEND'

        exec '$PYTHON' \
            -m uvicorn \
            app.main:app \
            --host 0.0.0.0 \
            --port $FASTAPI_PORT
    " \
        > "$FASTAPI_LOG" \
        2>&1 &

    FASTAPI_PID=$!

    echo "        starter PID=$FASTAPI_PID"
    echo "        LOG=$FASTAPI_LOG"

fi


# ============================================================
# 18. STARTUP CHECK
# ============================================================

echo
echo "===== 18. STARTUP CHECK ====="

runtime_wait_for_nodes "$READY_TIMEOUT_SEC" \
    "${DASHBOARD_NODES[@]/#//}" \
    || true

if [ -n "$PYTHON" ]
then
    runtime_wait_for_http "$READY_TIMEOUT_SEC" \
        "http://127.0.0.1:$FASTAPI_PORT/api/health" \
        || true
fi


# ============================================================
# STATUS
# ============================================================

echo
echo "===== STARTUP SUMMARY ====="

echo
echo "Dashboard:"
echo "  http://localhost:$FASTAPI_PORT"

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
echo "  decoded-state observer (inside FastAPI, starts on first use)"

echo
echo "Robot State:"
echo "  contact snapshot"
echo "  fall snapshot"
echo "  floating-base snapshot"
echo "  /api/robot/state"

echo
echo "Command path:"
echo "  position trajectory client"
echo "      -> /humanoid/control/follow_joint_trajectory"

echo
echo "NanoPC forwarders:"
echo "  joint state"
echo "  position action state"

echo
echo "Frontend:"
echo "  React production dist"
echo "  served by FastAPI"

echo
echo "Ports:"
echo "  $FASTAPI_PORT"
echo "  no 4173"

echo
echo "Logs:"
echo "  $LOG_DIR"

echo
echo "Startup checks only."
echo "Use windevpc_test.sh for testing."
echo "Use windevpc_clean.sh for cleanup."

runtime_finish "WINDEVPC"
