#!/usr/bin/env bash

# ============================================================
# HUMANOID ROBOT — VIRTUAL JETSON + GAZEBO TEST
#
# TEST / VALIDATION ONLY
#
# Run jetson_gazebo.sh FIRST.
#
# This script starts NO robot/runtime nodes.
# It only inspects the existing running system.
# ============================================================


export HOME=/home/member1

ROOT="/home/member1/robot_project/humanoid_robot"
WS="$ROOT/ros2_ws"

export ROS_DOMAIN_ID=20
export ROS_LOCALHOST_ONLY=0
export RMW_IMPLEMENTATION=rmw_fastrtps_cpp


source /opt/ros/humble/setup.bash
source "$WS/install/setup.bash"

cd "$WS" || true


echo
echo "============================================================"
echo " VIRTUAL JETSON + GAZEBO VALIDATION"
echo "============================================================"


# ============================================================
# 01. REQUIRED PACKAGES
# ============================================================

echo
echo "===== 01. REQUIRED PACKAGES ====="

for PKG in \
    humanoid_gazebo \
    humanoid_perception \
    humanoid_dashboard_bridge
do

    if ros2 pkg prefix "$PKG" >/dev/null 2>&1; then

        echo "PASS: $PKG"

    else

        echo "FAIL: $PKG"

    fi

done


# ============================================================
# 02. REQUIRED PERCEPTION EXECUTABLES
# ============================================================

echo
echo "===== 02. PERCEPTION EXECUTABLES ====="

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

        echo "PASS: $EXEC"

    else

        echo "FAIL: $EXEC"

    fi

done


# ============================================================
# 03. MODEL FILES
# ============================================================

echo
echo "===== 03. MODEL FILES ====="

for MODEL in \
    "$WS/src/humanoid_perception/offline_pkg/05_MODELS/yolov8n.pt" \
    "$WS/src/humanoid_perception/offline_pkg/05_MODELS/yolov8n-seg.pt"
do

    if [ -f "$MODEL" ]; then

        echo "PASS: $MODEL"

    else

        echo "FAIL: $MODEL"

    fi

done


# ============================================================
# 04. REQUIRED NODES
# ============================================================

echo
echo "===== 04. REQUIRED NODES ====="

for NODE in \
    /object_detection_node \
    /yolo_segmentation_node \
    /perception_fusion_node
do

    if ros2 node list 2>/dev/null \
        | grep -qx "$NODE"
    then

        echo "PASS: $NODE"

    else

        echo "FAIL: $NODE"

    fi

done


# ============================================================
# 05. SENSOR INPUTS
# ============================================================

echo
echo "===== 05. GAZEBO SENSOR INPUTS ====="

for TOPIC in \
    /camera/color/image_raw \
    /camera/depth/image_raw \
    /lidar/scan
do

    if ros2 topic list 2>/dev/null \
        | grep -qx "$TOPIC"
    then

        echo "PASS: $TOPIC"

    else

        echo "FAIL: $TOPIC"

    fi

done


# ============================================================
# 06. OBJECT DETECTION CONNECTION
# ============================================================

echo
echo "===== 06. OBJECT DETECTION ====="

ros2 topic info \
    /perception/objects \
    --verbose \
    2>/dev/null \
    | grep -E \
        'Publisher count|Subscription count|Node name|Endpoint type' \
    || true


# ============================================================
# 07. SEGMENTATION RESULT CONNECTION
# ============================================================

echo
echo "===== 07. SEGMENTATION RESULT ====="

ros2 topic info \
    /perception/segmentation/result_json \
    --verbose \
    2>/dev/null \
    | grep -E \
        'Publisher count|Subscription count|Node name|Endpoint type' \
    || true


# ============================================================
# 08. SEGMENTATION MASK CONNECTION
# ============================================================

echo
echo "===== 08. SEGMENTATION MASK ====="

ros2 topic info \
    /perception/segmentation/mask_image \
    --verbose \
    2>/dev/null \
    | grep -E \
        'Publisher count|Subscription count|Node name|Endpoint type' \
    || true


# ============================================================
# 09. SEGMENTATION DEBUG OUTPUT
# ============================================================

echo
echo "===== 09. SEGMENTATION DEBUG IMAGE ====="

ros2 topic info \
    /perception/segmentation/debug_image \
    --verbose \
    2>/dev/null \
    | grep -E \
        'Publisher count|Subscription count|Node name|Endpoint type' \
    || true


# ============================================================
# 10. FUSED RESULT CONNECTION
# ============================================================

echo
echo "===== 10. FUSED RESULT ====="

ros2 topic info \
    /perception/fused/result \
    --verbose \
    2>/dev/null \
    | grep -E \
        'Publisher count|Subscription count|Node name|Endpoint type' \
    || true


# ============================================================
# 11. FUSED IMAGE CONNECTION
# ============================================================

echo
echo "===== 11. FUSED IMAGE ====="

ros2 topic info \
    /perception/fused/image/compressed \
    --verbose \
    2>/dev/null \
    | grep -E \
        'Publisher count|Subscription count|Node name|Endpoint type' \
    || true


# ============================================================
# 12. FUSION PARAMETERS
# ============================================================

echo
echo "===== 12. FUSION PARAMETERS ====="

echo
echo "active_functions:"

ros2 param get \
    /perception_fusion_node \
    active_functions \
    || true


echo
echo "fused_image_period_sec:"

ros2 param get \
    /perception_fusion_node \
    fused_image_period_sec \
    || true


# ============================================================
# 13. OBJECT DETECTION SAMPLE
# ============================================================

echo
echo "===== 13. OBJECT DETECTION SAMPLE ====="

timeout 5 ros2 topic echo \
    /perception/objects \
    std_msgs/msg/String \
    --once \
    --field data \
    || true


# ============================================================
# 14. SEGMENTATION SAMPLE
# ============================================================

echo
echo "===== 14. SEGMENTATION SAMPLE ====="

timeout 8 ros2 topic echo \
    /perception/segmentation/result_json \
    std_msgs/msg/String \
    --once \
    --field data \
    || true


# ============================================================
# 15. FUSED RESULT SAMPLE
# ============================================================

echo
echo "===== 15. FUSED RESULT SAMPLE ====="

timeout 5 ros2 topic echo \
    /perception/fused/result \
    std_msgs/msg/String \
    --once \
    --field data \
    || true


# ============================================================
# 16. FUSED IMAGE RATE
# ============================================================

echo
echo "===== 16. FUSED IMAGE RATE ====="

timeout 16 ros2 topic hz \
    /perception/fused/image/compressed \
    || true


# ============================================================
# 17. FUSED RESULT RATE
# ============================================================

echo
echo "===== 17. FUSED RESULT RATE ====="

timeout 5 ros2 topic hz \
    /perception/fused/result \
    || true


# ============================================================
# 18. PID FILES
# ============================================================

echo
echo "===== 18. RUNTIME PID FILES ====="

for FILE in \
    "$ROOT/dashboard/runtime/jetson_gazebo.pid" \
    "$ROOT/dashboard/runtime/object_detection_node.pid" \
    "$ROOT/dashboard/runtime/yolo_segmentation_node.pid" \
    "$ROOT/dashboard/runtime/perception_fusion_node.pid" \
    "$ROOT/dashboard/runtime/virtual_jetson_compute.pid"
do

    if [ -f "$FILE" ]; then

        PID="$(cat "$FILE" 2>/dev/null)"

        if \
            [ -n "$PID" ] && \
            kill -0 "$PID" 2>/dev/null
        then

            echo "PASS: $FILE PID=$PID"

        else

            echo "FAIL: $FILE stale PID=$PID"

        fi

    else

        echo "WARN: PID file missing: $FILE"

    fi

done


echo
echo "============================================================"
echo " TEST EXPECTED RESULT"
echo "============================================================"
echo
echo "Required nodes:"
echo "  /object_detection_node"
echo "  /yolo_segmentation_node"
echo "  /perception_fusion_node"
echo
echo "Active fusion functions:"
echo "  object_detection"
echo "  segmentation"
echo
echo "Expected fused image rate:"
echo "  approximately 0.2 Hz"
echo "  approximately one frame every 5 seconds"
echo
echo "Runtime file starts nodes."
echo "Test file starts NO nodes."
echo "============================================================"

