#!/usr/bin/env bash

export HOME=/home/member1

ROOT="/home/member1/robot_project/humanoid_robot"
WS="$ROOT/ros2_ws"

RUNTIME="$ROOT/dashboard/runtime"
LOG_DIR="$ROOT/dashboard/logs"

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

cd "$WS" || true

OBJECT_MODEL="$WS/src/humanoid_perception/offline_pkg/05_MODELS/yolo26m-objv1-150.pt"
SEGMENT_MODEL="$WS/src/humanoid_perception/offline_pkg/05_MODELS/yolov8n-seg.pt"


echo
echo "============================================================"
echo " VIRTUAL JETSON + GAZEBO STARTUP"
echo "============================================================"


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


sleep 8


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


echo
echo "============================================================"
echo " VIRTUAL JETSON + GAZEBO STARTED"
echo "============================================================"

echo
echo "Object Detection : ENABLED"
echo "Segmentation     : ENABLED"
echo "Perception Fusion: ENABLED"
echo "Fused JPEG period: 5 seconds"
echo
echo "Startup returns now."
echo
echo "Test:"
echo "  ./jetson_gazebo_test.sh"
echo
echo "Stop:"
echo "  ./jetson_gazebo_cleanup.sh"
echo "============================================================"

