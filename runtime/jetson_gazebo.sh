#!/usr/bin/env bash

export HOME=/home/member1

ROOT="/home/member1/robot_project/humanoid_robot"
WS="$ROOT/ros2_ws"

RUNTIME="$ROOT/dashboard/runtime"
LOG_DIR="$ROOT/dashboard/logs"

# Resolved before any cd: BASH_SOURCE may be a relative path.
RUNTIME_DIR="$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")"
RUNTIME_CLEANUP_SCRIPT="$RUNTIME_DIR/jetson_clean.sh"

# Gazebo world loading and CPU model loading are slower than the
# NanoPC runtime.
READY_TIMEOUT_SEC="${READY_TIMEOUT_SEC:-120}"

# Under load, `ros2 launch` alone has taken ~55 s before gzserver
# started, and /gazebo registered ~80 s after the start.
GAZEBO_START_TIMEOUT_SEC="${GAZEBO_START_TIMEOUT_SEC:-180}"

mkdir -p "$RUNTIME"
mkdir -p "$LOG_DIR"

source /opt/ros/humble/setup.bash
source "$WS/install/setup.bash"

export ROS_DOMAIN_ID=20
export ROS_LOCALHOST_ONLY=0
export RMW_IMPLEMENTATION=rmw_fastrtps_cpp

export HUMANOID_SIMULATION=true
export HUMANOID_PLATFORM=jetson_virtual
export HUMANOID_USE_REAL_HARDWARE=false

if ! source "$RUNTIME_DIR/runtime_checks.sh"
then
    echo "ERROR: $RUNTIME_DIR/runtime_checks.sh could not be loaded."
    exit 1
fi

cd "$WS" || true

OBJECT_MODEL="$WS/src/humanoid_perception/offline_pkg/05_MODELS/yolo26m-objv1-150.pt"
SEGMENT_MODEL="$WS/src/humanoid_perception/offline_pkg/05_MODELS/yolov8n-seg.pt"


echo
echo "============================================================"
echo " VIRTUAL JETSON + GAZEBO STARTUP"
echo "============================================================"


# ============================================================
# 00. EXISTING RUNTIME CHECK
#
# A new start overwrites the PGID files, after which
# jetson_clean.sh can no longer stop the old groups.
# ============================================================

echo
echo "===== 00. EXISTING RUNTIME CHECK ====="

for PGID_FILE in \
    "$RUNTIME/jetson_gazebo.pgid" \
    "$RUNTIME/object_detection_node.pgid" \
    "$RUNTIME/yolo_segmentation_node.pgid" \
    "$RUNTIME/perception_fusion_node.pgid" \
    "$RUNTIME/microphone_system.pgid"
do
    PGID="$(cat "$PGID_FILE" 2>/dev/null || true)"

    if echo "$PGID" | grep -Eq '^[0-9]+$' \
        && ps -eo pgid= | grep -qx " *$PGID"
    then
        echo
        echo "ABORT: recorded process group $PGID is still running"
        echo "       ($PGID_FILE)"
        echo
        echo "Stop it first:"
        echo "  $RUNTIME_CLEANUP_SCRIPT"
        exit 1
    fi
done

runtime_require_clean_domain \
    /gazebo \
    /object_detection_node \
    /yolo_segmentation_node \
    /perception_fusion_node \
    /pc_microphone_node \
    /audio_source_selector


# ============================================================
# Helper
#
# A fresh session is created.
# The child itself records its ACTUAL process group ID.
# ============================================================

start_group()
{
    NAME="$1"
    PGID_FILE="$2"
    LOG_FILE="$3"
    COMMAND="$4"

    rm -f "$PGID_FILE"

    echo
    echo "[START] $NAME"

    setsid bash -c "
        echo \"\$(ps -o pgid= -p \$\$ | tr -d ' ')\" > '$PGID_FILE'
        exec $COMMAND
    " > "$LOG_FILE" 2>&1 &

    START_PID=$!

    echo "        starter PID=$START_PID"

    for N in $(seq 1 30)
    do
        if [ -s "$PGID_FILE" ]; then
            break
        fi

        sleep 0.1
    done

    if [ -s "$PGID_FILE" ]; then

        PGID="$(cat "$PGID_FILE")"

        echo "        actual PGID=$PGID"

    else

        echo "[WARN] PGID not recorded for $NAME"

    fi
}


# ============================================================
# 01. GAZEBO
# ============================================================

start_group \
    "Gazebo" \
    "$RUNTIME/jetson_gazebo.pgid" \
    "$LOG_DIR/jetson_gazebo.log" \
    "ros2 launch humanoid_gazebo humanoid_mobile_base_world.launch.py"

echo
echo "Waiting for /gazebo (up to ${GAZEBO_START_TIMEOUT_SEC}s)..."

if ! runtime_wait_for_nodes "$GAZEBO_START_TIMEOUT_SEC" /gazebo
then
    echo
    echo "ABORT: Gazebo did not start."
    echo
    tail -n 50 "$LOG_DIR/jetson_gazebo.log" 2>/dev/null || true
    runtime_finish "VIRTUAL JETSON + GAZEBO"
fi


# ============================================================
# 02. OBJECT DETECTION
# ============================================================

start_group \
    "Object Detection" \
    "$RUNTIME/object_detection_node.pgid" \
    "$LOG_DIR/object_detection_node.log" \
    "ros2 run humanoid_perception object_detection_node --ros-args -p model_path:=$OBJECT_MODEL"


# ============================================================
# 03. SEGMENTATION
# ============================================================

start_group \
    "YOLO Segmentation" \
    "$RUNTIME/yolo_segmentation_node.pgid" \
    "$LOG_DIR/yolo_segmentation_node.log" \
    "ros2 run humanoid_perception yolo_segmentation_node --ros-args -p model_path:=$SEGMENT_MODEL -p device:=cpu -p max_fps:=2.0 -p process_every_n_frames:=5"


# ============================================================
# 04. PERCEPTION FUSION
# ============================================================

start_group \
    "Perception Fusion" \
    "$RUNTIME/perception_fusion_node.pgid" \
    "$LOG_DIR/perception_fusion_node.log" \
    "ros2 run humanoid_perception perception_fusion_node --ros-args -p fused_image_period_sec:=5.0 -p active_functions:=\"['object_detection','segmentation']\""


# ============================================================
# 04B. MICROPHONE SYSTEM
#
# PC microphone (WSLg RDPSource) -> audio_source_selector
# -> /stt/audio/input. No XVF3800 in the virtual Jetson.
# ============================================================

start_group \
    "Microphone System (PC)" \
    "$RUNTIME/microphone_system.pgid" \
    "$LOG_DIR/microphone_system.log" \
    "ros2 launch humanoid_microphone microphone_system.launch.py enable_xvf3800:=false enable_pc_microphone:=true enable_selector:=true selected_source:=pc"


# ============================================================
# 05. RTAB-MAP — DISABLED
# ============================================================

# start_group \
#     "RTAB-Map RGB-D" \
#     "$RUNTIME/rtabmap_rgbd.pgid" \
#     "$LOG_DIR/rtabmap_rgbd.log" \
#     "ros2 launch humanoid_slam gazebo_rgbd_slam.launch.py"


# ============================================================
# 06. VIRTUAL JETSON TELEMETRY
# ============================================================

# start_group \
#     "Virtual Jetson Telemetry" \
#     "$RUNTIME/virtual_jetson_compute.pgid" \
#     "$LOG_DIR/virtual_jetson_compute.log" \
#     "ros2 launch humanoid_dashboard_bridge layer02_69_virtual_jetson_compute.launch.py"


# ============================================================
# 07. STARTUP CHECK
#
# The sensor topics only get publishers once the robot has been
# spawned and its Gazebo plugins are loaded.
# ============================================================

echo
echo "===== 07. STARTUP CHECK ====="

runtime_wait_for_nodes "$READY_TIMEOUT_SEC" \
    /gazebo \
    /robot_state_publisher \
    /object_detection_node \
    /yolo_segmentation_node \
    /perception_fusion_node \
    /pc_microphone_node \
    /audio_source_selector \
    || true

for TOPIC in \
    /camera/color/image_raw \
    /camera/depth/image_raw \
    /lidar/scan \
    /pc_microphone/audio/asr \
    /stt/audio/input
do
    runtime_wait_for_publisher "$READY_TIMEOUT_SEC" "$TOPIC" \
        || true
done


echo
echo "===== STARTUP SUMMARY ====="

echo
echo "Object Detection : ENABLED"
echo "Segmentation     : ENABLED"
echo "Perception Fusion: ENABLED"
echo "Fused JPEG period: 5 seconds"
echo "RTAB-Map         : DISABLED"
echo "Jetson telemetry : DISABLED"
echo "PC microphone    : ENABLED"
echo "XVF3800          : DISABLED"
echo "Audio selector   : ENABLED (selected_source=pc -> /stt/audio/input)"
echo
echo "Logs:"
echo "  $LOG_DIR"
echo
echo "Test:"
echo "  $RUNTIME_DIR/jetson_gazebo_test.sh"
echo
echo "Stop:"
echo "  $RUNTIME_CLEANUP_SCRIPT"

runtime_finish "VIRTUAL JETSON + GAZEBO"
