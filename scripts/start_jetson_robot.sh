#!/usr/bin/env bash

ROOT="/home/member1/robot_project/humanoid_robot"
WS="$ROOT/ros2_ws"

RUNTIME="$ROOT/dashboard/runtime"
LOG_DIR="$ROOT/dashboard/logs"

mkdir -p "$RUNTIME"
mkdir -p "$LOG_DIR"

source /opt/ros/humble/setup.bash

if [ -f "$WS/install/setup.bash" ]; then
    source "$WS/install/setup.bash"
else
    echo "[FAIL] ROS 2 workspace setup.bash missing"
fi

export ROS_DOMAIN_ID=20
export ROS_LOCALHOST_ONLY=0


echo
echo "============================================================"
echo " HUMANOID ROBOT — JETSON ORIN NX PHYSICAL STARTUP"
echo "============================================================"
echo


# ============================================================
# PACKAGE VALIDATION
# ============================================================

echo "[CHECK] required ROS packages"

for PKG in \
  humanoid_bringup \
  humanoid_perception
do

    if ros2 pkg prefix "$PKG" >/dev/null 2>&1; then
        echo "[OK] $PKG"
    else
        echo "[FAIL] package missing: $PKG"
    fi

done


# ============================================================
# PERCEPTION EXECUTABLE VALIDATION
# ============================================================

echo
echo "[CHECK] perception executables"

for EXEC in \
  object_detection_node \
  yolo_segmentation_node \
  perception_fusion_node
do

    if \
      ros2 pkg executables humanoid_perception \
      | awk '{print $2}' \
      | grep -qx "$EXEC"
    then

        echo "[OK] humanoid_perception/$EXEC"

    else

        echo "[FAIL] missing executable: $EXEC"

    fi

done


# ============================================================
# MODEL VALIDATION
# ============================================================

OBJECT_MODEL="$WS/src/humanoid_perception/offline_pkg/05_MODELS/yolov8n.pt"

SEG_MODEL="$WS/src/humanoid_perception/offline_pkg/05_MODELS/yolov8n-seg.pt"


echo
echo "[CHECK] perception models"

if [ -f "$OBJECT_MODEL" ]; then
    echo "[OK] yolov8n.pt"
else
    echo "[FAIL] $OBJECT_MODEL"
fi


if [ -f "$SEG_MODEL" ]; then
    echo "[OK] yolov8n-seg.pt"
else
    echo "[FAIL] $SEG_MODEL"
fi


# ============================================================
# RESOLVE FUSION EXECUTABLE
# ============================================================

FUSION_EXEC="$(
  ros2 pkg prefix humanoid_perception 2>/dev/null
)/lib/humanoid_perception/perception_fusion_node"


if [ -x "$FUSION_EXEC" ]; then
    echo "[OK] fusion executable"
else
    echo "[FAIL] fusion executable unavailable:"
    echo "       $FUSION_EXEC"
fi


# ============================================================
# PID OWNERSHIP
# ============================================================

JETSON_LAUNCH_PID=""
FUSION_PID=""

JETSON_PID_FILE="$RUNTIME/jetson_orin_nx_bringup.pid"
FUSION_PID_FILE="$RUNTIME/perception_fusion_node.pid"

FUSION_LOG="$LOG_DIR/perception_fusion_node.log"


# ============================================================
# CLEANUP
#
# Exact owned PIDs only.
# No pkill.
# ============================================================

cleanup()
{
    echo
    echo "============================================================"
    echo " JETSON SHUTDOWN"
    echo "============================================================"

    if \
      [ -n "$FUSION_PID" ] && \
      kill -0 "$FUSION_PID" 2>/dev/null
    then

        echo "[STOP] perception_fusion_node PID=$FUSION_PID"

        kill "$FUSION_PID" \
          2>/dev/null \
          || true

    fi


    if \
      [ -n "$JETSON_LAUNCH_PID" ] && \
      kill -0 "$JETSON_LAUNCH_PID" 2>/dev/null
    then

        echo "[STOP] Jetson bringup PID=$JETSON_LAUNCH_PID"

        kill "$JETSON_LAUNCH_PID" \
          2>/dev/null \
          || true

    fi


    rm -f \
      "$JETSON_PID_FILE" \
      "$FUSION_PID_FILE"

    echo "[OK] Jetson startup processes requested to stop"
}


trap cleanup INT TERM EXIT


# ============================================================
# START EXISTING JETSON BRINGUP
#
# This launch already owns:
#
#   RealSense
#   LiDAR
#   microphone
#   speaker
#   object detection
#   YOLO segmentation
#   RTAB-Map
#
# Do NOT start duplicate OD/segmentation nodes here.
# ============================================================

echo
echo "============================================================"
echo " START EXISTING JETSON BRINGUP"
echo "============================================================"

cd "$WS"

ros2 launch \
  humanoid_bringup \
  jetson_orin_nx.launch.py \
  hardware_mode:=physical \
  enable_realsense:=true \
  enable_lidar:=true \
  enable_microphone:=true \
  enable_speaker:=true \
  enable_object_detection:=true \
  enable_yolo_segmentation:=true \
  enable_rtabmap_slam:=true &

JETSON_LAUNCH_PID="$!"

echo "$JETSON_LAUNCH_PID" \
  > "$JETSON_PID_FILE"

echo "[INFO] Jetson bringup PID=$JETSON_LAUNCH_PID"


# ============================================================
# ALLOW INPUT PRODUCERS TO INITIALIZE
# ============================================================

sleep 5


# ============================================================
# START UNIFIED PERCEPTION FUSION
#
# Heavy fused JPEG:
#   every 5 seconds
#
# Initial functions:
#   object_detection
#   segmentation
# ============================================================

echo
echo "============================================================"
echo " START PERCEPTION FUSION"
echo "============================================================"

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

    echo "[OK] perception_fusion_node"
    echo "     PID=$FUSION_PID"

else

    echo "[FAIL] perception_fusion_node stopped"
    echo
    tail -n 80 "$FUSION_LOG" 2>/dev/null

fi


# ============================================================
# STARTUP SUMMARY
# ============================================================

echo
echo "============================================================"
echo " JETSON STARTUP COMPLETE"
echo "============================================================"
echo
echo "ROS:"
echo "  ROS_DOMAIN_ID=20"
echo "  ROS_LOCALHOST_ONLY=0"
echo
echo "Perception:"
echo "  Object Detection  : ENABLED"
echo "  Segmentation      : ENABLED"
echo "  Fusion            : ENABLED"
echo
echo "Fusion image:"
echo "  /perception/fused/image/compressed"
echo "  period = 5.0 sec"
echo
echo "Fusion result:"
echo "  /perception/fused/result"
echo
echo "Active functions:"
echo "  object_detection"
echo "  segmentation"
echo
echo "PIDs:"
echo "  Jetson bringup : $JETSON_LAUNCH_PID"
echo "  Fusion         : $FUSION_PID"
echo
echo "Use Ctrl+C to stop this startup."
echo "============================================================"


# ============================================================
# KEEP STARTUP SCRIPT ALIVE WITH MAIN BRINGUP
# ============================================================

wait "$JETSON_LAUNCH_PID"

