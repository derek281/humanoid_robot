#!/bin/bash

# ============================================================
# HUMANOID ROBOT — WINDEVPC DASHBOARD
#
# Architecture:
#
#   Browser
#      ↓
#   FastAPI :8000
#      ├── React dashboard
#      ├── REST API
#      ├── WebSocket
#      ├── ENCOS calibration API
#      ├── Motion edit/save API
#      └── Motion action run API
#
# No port 4173
# No snapshot nodes
# No separate telemetry receiver shell processes
# ============================================================


ROOT="/home/member1/robot_project/humanoid_robot"
ROS_WS="$ROOT/ros2_ws"

DASHBOARD="$ROOT/dashboard"
BACKEND="$DASHBOARD/backend"

RUNTIME="$DASHBOARD/runtime"
LOG_DIR="$DASHBOARD/logs"

PID_FILE="$RUNTIME/windevpc_dashboard.pid"
LOG_FILE="$LOG_DIR/windevpc_dashboard.log"

PORT=8000


# ============================================================
# 01. CREATE RUNTIME DIRECTORIES
# ============================================================

mkdir -p "$RUNTIME"
mkdir -p "$LOG_DIR"


echo
echo "============================================================"
echo " HUMANOID ROBOT — WINDEVPC"
echo "============================================================"
echo


# ============================================================
# 02. ROS 2 ENVIRONMENT
# ============================================================

if [ ! -f /opt/ros/humble/setup.bash ]; then
    echo "[ERROR] ROS 2 Humble not found:"
    echo "        /opt/ros/humble/setup.bash"
    exit 1
fi

source /opt/ros/humble/setup.bash


if [ -f "$ROS_WS/install/setup.bash" ]; then
    source "$ROS_WS/install/setup.bash"
    echo "[OK] ROS 2 workspace sourced"
else
    echo "[WARN] Workspace install/setup.bash not found"
    echo "       $ROS_WS/install/setup.bash"
fi


export ROS_DOMAIN_ID=20
export ROS_LOCALHOST_ONLY=0


echo "[OK] ROS_DOMAIN_ID=$ROS_DOMAIN_ID"
echo "[OK] ROS_LOCALHOST_ONLY=$ROS_LOCALHOST_ONLY"


# ============================================================
# 03. CHECK BACKEND
# ============================================================

if [ ! -d "$BACKEND" ]; then
    echo
    echo "[ERROR] Dashboard backend directory not found:"
    echo "        $BACKEND"
    exit 1
fi


if [ ! -f "$BACKEND/app/main.py" ]; then
    echo
    echo "[ERROR] FastAPI entry point not found:"
    echo "        $BACKEND/app/main.py"
    exit 1
fi


# ============================================================
# 04. CHECK EXISTING DASHBOARD PID
# ============================================================

if [ -f "$PID_FILE" ]; then

    OLD_PID="$(cat "$PID_FILE" 2>/dev/null)"

    if [ -n "$OLD_PID" ] && kill -0 "$OLD_PID" 2>/dev/null; then
        echo
        echo "============================================================"
        echo " WINDEVPC DASHBOARD ALREADY RUNNING"
        echo "============================================================"
        echo
        echo "PID:"
        echo "  $OLD_PID"
        echo
        echo "Dashboard:"
        echo "  http://localhost:$PORT"
        echo
        exit 0
    fi

    echo "[INFO] Removing stale PID file"
    rm -f "$PID_FILE"
fi


# ============================================================
# 05. CHECK PORT 8000
# ============================================================

if ss -lnt 2>/dev/null | grep -q ":${PORT} "; then
    echo
    echo "============================================================"
    echo " PORT $PORT IS ALREADY IN USE"
    echo "============================================================"
    echo
    echo "Check:"
    echo
    echo "  ss -lntp | grep ':${PORT}'"
    echo
    echo "No process was killed automatically."
    echo
    exit 1
fi


# ============================================================
# 06. START FASTAPI
# ============================================================

echo
echo "[START] FastAPI dashboard"

cd "$BACKEND" || exit 1


nohup python3 -m uvicorn \
    app.main:app \
    --host 0.0.0.0 \
    --port "$PORT" \
    >> "$LOG_FILE" 2>&1 &


DASHBOARD_PID=$!

echo "$DASHBOARD_PID" > "$PID_FILE"


echo "[INFO] Dashboard PID: $DASHBOARD_PID"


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

    if ! kill -0 "$DASHBOARD_PID" 2>/dev/null; then
        break
    fi

    sleep 1
done


# ============================================================
# 08. START RESULT
# ============================================================

if [ "$READY" -ne 1 ]; then

    echo
    echo "============================================================"
    echo " WINDEVPC DASHBOARD START FAILED"
    echo "============================================================"
    echo
    echo "Log:"
    echo
    echo "  $LOG_FILE"
    echo
    echo "Check with:"
    echo
    echo "  tail -n 100 $LOG_FILE"
    echo

    if kill -0 "$DASHBOARD_PID" 2>/dev/null; then
        kill "$DASHBOARD_PID" 2>/dev/null
    fi

    rm -f "$PID_FILE"

    exit 1
fi


# ============================================================
# 09. BASIC API VALIDATION
# ============================================================

ROOT_HTTP="$(curl -s \
    -o /dev/null \
    -w '%{http_code}' \
    "http://127.0.0.1:${PORT}/")"

TELEMETRY_HTTP="$(curl -s \
    -o /dev/null \
    -w '%{http_code}' \
    "http://127.0.0.1:${PORT}/api/telemetry")"


# ============================================================
# 10. DISPLAY STATUS
# ============================================================

echo
echo "============================================================"
echo " WINDEVPC DASHBOARD STARTED"
echo "============================================================"
echo
echo "PID:"
echo "  $DASHBOARD_PID"
echo
echo "ROS:"
echo "  ROS_DOMAIN_ID=$ROS_DOMAIN_ID"
echo "  ROS_LOCALHOST_ONLY=$ROS_LOCALHOST_ONLY"
echo
echo "Dashboard:"
echo "  http://localhost:${PORT}"
echo
echo "HTTP status:"
echo "  /              : $ROOT_HTTP"
echo "  /api/telemetry : $TELEMETRY_HTTP"
echo
echo "Runtime:"
echo "  PID file : $PID_FILE"
echo "  Log file : $LOG_FILE"
echo
echo "Architecture:"
echo "  FastAPI + React + REST + WebSocket"
echo "  Port 8000 only"
echo "  No port 4173"
echo "  No snapshot nodes"
echo
echo "Browser functions:"
echo "  - Live robot telemetry"
echo "  - ENCOS calibration"
echo "  - Motion action edit"
echo "  - Motion action save"
echo "  - Motion action run"
echo
echo "============================================================"
echo


# ============================================================
# 11. OPTIONAL FOREGROUND STATUS
#
# windevpc.sh exits here.
# FastAPI keeps running in background.
# ============================================================

exit 0
