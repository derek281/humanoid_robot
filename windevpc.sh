#!/bin/bash

# ============================================================
# HUMANOID ROBOT — WINDEVPC DASHBOARD
#
# Uses the EXISTING humanoid_dashboard_bridge package.
#
# Runtime:
#
#   Gazebo / physical ROS topics
#           │
#           ├── dashboard_realsense_rgb_snapshot
#           ├── dashboard_realsense_depth_snapshot
#           └── dashboard_lidar_snapshot_bridge
#                       │
#                       ▼
#             /tmp/humanoid_dashboard
#                       │
#                       ▼
#                 FastAPI :8000
#                       │
#                       ▼
#                 React Dashboard
#
# No new sensor bridge implementation.
# No Vite runtime.
# Port 8000 only.
# ============================================================


ROOT="/home/member1/robot_project/humanoid_robot"
ROS_WS="$ROOT/ros2_ws"

DASHBOARD="$ROOT/dashboard"
BACKEND="$DASHBOARD/backend"

RUNTIME="$DASHBOARD/runtime"
LOG_DIR="$DASHBOARD/logs"

PORT=8000


# ============================================================
# PID FILES
# ============================================================

FASTAPI_PID_FILE="$RUNTIME/windevpc_dashboard.pid"

RGB_PID_FILE="$RUNTIME/dashboard_realsense_rgb_snapshot.pid"
DEPTH_PID_FILE="$RUNTIME/dashboard_realsense_depth_snapshot.pid"
LIDAR_PID_FILE="$RUNTIME/dashboard_lidar_snapshot_bridge.pid"


# ============================================================
# LOG FILES
# ============================================================

FASTAPI_LOG="$LOG_DIR/windevpc_dashboard.log"

RGB_LOG="$LOG_DIR/dashboard_realsense_rgb_snapshot.log"
DEPTH_LOG="$LOG_DIR/dashboard_realsense_depth_snapshot.log"
LIDAR_LOG="$LOG_DIR/dashboard_lidar_snapshot_bridge.log"


mkdir -p "$RUNTIME"
mkdir -p "$LOG_DIR"
mkdir -p /tmp/humanoid_dashboard


echo
echo "============================================================"
echo " HUMANOID ROBOT — WINDEVPC"
echo "============================================================"


# ============================================================
# 01. ROS ENVIRONMENT
# ============================================================

ROS_READY=1

if [ -f /opt/ros/humble/setup.bash ]; then

    source /opt/ros/humble/setup.bash

    echo "[OK] ROS 2 Humble sourced"

else

    echo "[FAIL] /opt/ros/humble/setup.bash missing"

    ROS_READY=0

fi


if [ -f "$ROS_WS/install/setup.bash" ]; then

    source "$ROS_WS/install/setup.bash"

    echo "[OK] workspace sourced"

else

    echo "[WARN] workspace setup not found:"
    echo "       $ROS_WS/install/setup.bash"

    ROS_READY=0

fi


export ROS_DOMAIN_ID=20
export ROS_LOCALHOST_ONLY=0

echo "[OK] ROS_DOMAIN_ID=$ROS_DOMAIN_ID"
echo "[OK] ROS_LOCALHOST_ONLY=$ROS_LOCALHOST_ONLY"


# ============================================================
# 02. HELPER — START EXISTING ROS EXECUTABLE
# ============================================================

start_ros_component()
{
    NAME="$1"
    EXECUTABLE="$2"
    PID_FILE="$3"
    LOG_FILE="$4"

    echo
    echo "[CHECK] $NAME"

    if [ -f "$PID_FILE" ]; then

        OLD_PID="$(cat "$PID_FILE" 2>/dev/null)"

        if [ -n "$OLD_PID" ] && \
           kill -0 "$OLD_PID" 2>/dev/null
        then

            echo "[OK] already running"
            echo "     PID=$OLD_PID"

            return
        fi

        rm -f "$PID_FILE"

    fi


    if [ "$ROS_READY" -ne 1 ]; then

        echo "[WARN] ROS environment unavailable"
        echo "       $NAME not started"

        return
    fi


    ros2 pkg executables humanoid_dashboard_bridge \
        | awk '{print $2}' \
        | grep -Fxq "$EXECUTABLE"

    if [ "$?" -ne 0 ]; then

        echo "[FAIL] executable not installed:"
        echo "       $EXECUTABLE"

        return
    fi


    echo "[START] $NAME"

    nohup ros2 run \
        humanoid_dashboard_bridge \
        "$EXECUTABLE" \
        >> "$LOG_FILE" 2>&1 &

    PID=$!

    echo "$PID" > "$PID_FILE"

    sleep 1


    if kill -0 "$PID" 2>/dev/null; then

        echo "[OK] $NAME"
        echo "     PID=$PID"

    else

        echo "[FAIL] $NAME did not remain running"
        echo "       log=$LOG_FILE"

        rm -f "$PID_FILE"

    fi
}


# ============================================================
# 03. START EXISTING SENSOR BRIDGE COMPONENTS
# ============================================================

echo
echo "============================================================"
echo " EXISTING HUMANOID DASHBOARD SENSOR BRIDGES"
echo "============================================================"


start_ros_component \
    "RealSense RGB snapshot bridge" \
    "dashboard_realsense_rgb_snapshot" \
    "$RGB_PID_FILE" \
    "$RGB_LOG"


start_ros_component \
    "RealSense depth snapshot bridge" \
    "dashboard_realsense_depth_snapshot" \
    "$DEPTH_PID_FILE" \
    "$DEPTH_LOG"


start_ros_component \
    "LiDAR snapshot bridge" \
    "dashboard_lidar_snapshot_bridge" \
    "$LIDAR_PID_FILE" \
    "$LIDAR_LOG"


# ============================================================
# 04. CHECK BACKEND
# ============================================================

BACKEND_READY=1

if [ ! -d "$BACKEND" ]; then

    echo
    echo "[FAIL] backend directory missing:"
    echo "       $BACKEND"

    BACKEND_READY=0

fi


if [ ! -f "$BACKEND/app/main.py" ]; then

    echo
    echo "[FAIL] FastAPI entry point missing:"
    echo "       $BACKEND/app/main.py"

    BACKEND_READY=0

fi


# ============================================================
# 05. CHECK EXISTING FASTAPI
# ============================================================

FASTAPI_ALREADY_RUNNING=0

if [ -f "$FASTAPI_PID_FILE" ]; then

    OLD_PID="$(
        cat "$FASTAPI_PID_FILE" 2>/dev/null
    )"

    if [ -n "$OLD_PID" ] && \
       kill -0 "$OLD_PID" 2>/dev/null
    then

        FASTAPI_ALREADY_RUNNING=1

        echo
        echo "[OK] FastAPI already running"
        echo "     PID=$OLD_PID"

    else

        rm -f "$FASTAPI_PID_FILE"

    fi

fi


# ============================================================
# 06. START FASTAPI WHEN NEEDED
# ============================================================

if [ "$FASTAPI_ALREADY_RUNNING" -eq 0 ] && \
   [ "$BACKEND_READY" -eq 1 ]
then

    PORT_BUSY=0

    if ss -lnt 2>/dev/null | grep -q ":${PORT} "; then

        PORT_BUSY=1

        echo
        echo "[WARN] port $PORT already occupied"
        echo "       FastAPI was not started"

        ss -lntp \
            | grep ":${PORT}" \
            || true

    fi


    if [ "$PORT_BUSY" -eq 0 ]; then

        echo
        echo "[START] FastAPI dashboard"

        cd "$BACKEND"

        nohup python3 -m uvicorn \
            app.main:app \
            --host 0.0.0.0 \
            --port "$PORT" \
            >> "$FASTAPI_LOG" 2>&1 &

        FASTAPI_PID=$!

        echo "$FASTAPI_PID" > "$FASTAPI_PID_FILE"

        echo "[INFO] FastAPI PID=$FASTAPI_PID"

    fi

fi


# ============================================================
# 07. WAIT FOR FASTAPI
# ============================================================

READY=0

for i in 1 2 3 4 5 6 7 8 9 10
do

    if curl -fsS \
        --max-time 1 \
        "http://127.0.0.1:${PORT}/" \
        >/dev/null 2>&1
    then

        READY=1
        break

    fi

    sleep 1

done


if [ "$READY" -eq 1 ]; then

    echo
    echo "[OK] FastAPI online"

else

    echo
    echo "[WARN] FastAPI is not responding"

fi


# ============================================================
# 08. DASHBOARD STATUS
# ============================================================

echo
echo "============================================================"
echo " WINDEVPC STATUS"
echo "============================================================"

echo
echo "Dashboard:"
echo "  http://localhost:$PORT"

echo
echo "ROS:"
echo "  ROS_DOMAIN_ID=$ROS_DOMAIN_ID"
echo "  ROS_LOCALHOST_ONLY=$ROS_LOCALHOST_ONLY"

echo
echo "Existing bridge components:"
echo "  dashboard_realsense_rgb_snapshot"
echo "  dashboard_realsense_depth_snapshot"
echo "  dashboard_lidar_snapshot_bridge"

echo
echo "Snapshot directory:"
echo "  /tmp/humanoid_dashboard"

echo
echo "Architecture:"
echo "  Existing humanoid_dashboard_bridge package"
echo "  FastAPI + React"
echo "  Port 8000 only"
echo "  No port 4173"
echo "  No duplicate sensor bridge implementation"

echo
echo "============================================================"
