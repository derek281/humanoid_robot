#!/usr/bin/env bash

ROOT="/home/member1/robot_project/humanoid_robot"
WS="$ROOT/ros2_ws"

RUNTIME="$ROOT/dashboard/runtime"
LOG_DIR="$ROOT/dashboard/logs"

BAG="/home/member1/robot_project/realsense_data/d435i/stairs.bag"

mkdir -p "$RUNTIME"
mkdir -p "$LOG_DIR"

source /opt/ros/humble/setup.bash

if [ -f "$WS/install/setup.bash" ]; then
    source "$WS/install/setup.bash"
else
    echo "[FAIL] workspace setup.bash missing"
fi

export ROS_DOMAIN_ID=20
export ROS_LOCALHOST_ONLY=0


echo
echo "============================================================"
echo " HUMANOID ROBOT — JETSON VIRTUAL STARTUP"
echo "============================================================"


FUSION_EXEC="$(
  ros2 pkg prefix humanoid_perception 2>/dev/null
)/lib/humanoid_perception/perception_fusion_node"

JETSON_LAUNCH_PID=""
FUSION_PID=""

JETSON_PID_FILE="$RUNTIME/jetson_virtual_bringup.pid"
FUSION_PID_FILE="$RUNTIME/perception_fusion_node.pid"

FUSION_LOG="$LOG_DIR/perception_fusion_node.log"


cleanup()
{
    echo
    echo "[STOP] virtual Jetson startup"

    if \
      [ -n "$FUSION_PID" ] && \
      kill -0 "$FUSION_PID" 2>/dev/null
    then

        kill "$FUSION_PID" \
          2>/dev/null \
          || true

    fi


    if \
      [ -n "$JETSON_LAUNCH_PID" ] && \
      kill -0 "$JETSON_LAUNCH_PID" 2>/dev/null
    then

        kill "$JETSON_LAUNCH_PID" \
          2>/dev/null \
          || true

    fi


    rm -f \
      "$JETSON_PID_FILE" \
      "$FUSION_PID_FILE"
}


trap cleanup INT TERM EXIT


echo
echo "[CHECK] RealSense playback bag"

if [ -f "$BAG" ]; then
    echo "[OK] $BAG"
else
    echo "[WARN] bag not found:"
    echo "       $BAG"
fi


cd "$WS"


echo
echo "[START] virtual Jetson bringup"

ros2 launch \
  humanoid_bringup \
  jetson_orin_nx.launch.py \
  hardware_mode:=virtual \
  enable_realsense:=true \
  enable_lidar:=true \
  enable_microphone:=true \
  enable_speaker:=true \
  enable_object_detection:=true \
  enable_yolo_segmentation:=true \
  enable_rtabmap_slam:=true \
  rosbag_filename:="$BAG" \
  rosbag_loop:=true &

JETSON_LAUNCH_PID="$!"

echo "$JETSON_LAUNCH_PID" \
  > "$JETSON_PID_FILE"


sleep 5


echo
echo "[START] unified perception fusion"

: > "$FUSION_LOG"


nohup "$FUSION_EXEC" \
  --ros-args \
  -p fused_image_period_sec:=5.0 \
  -p active_functions:="['object_detection','segmentation']" \
  >> "$FUSION_LOG" 2>&1 &

FUSION_PID="$!"

echo "$FUSION_PID" \
  > "$FUSION_PID_FILE"


sleep 3


if kill -0 "$FUSION_PID" 2>/dev/null; then

    echo "[OK] perception fusion PID=$FUSION_PID"

else

    echo "[FAIL] perception fusion stopped"

    tail -n 80 \
      "$FUSION_LOG" \
      2>/dev/null

fi


echo
echo "============================================================"
echo " VIRTUAL JETSON STARTED"
echo "============================================================"
echo
echo "Object Detection : ENABLED"
echo "Segmentation     : ENABLED"
echo "Fusion           : ENABLED"
echo "Fused JPEG       : every 5 seconds"
echo
echo "Ctrl+C stops owned processes."
echo "============================================================"


wait "$JETSON_LAUNCH_PID"

