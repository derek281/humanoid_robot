#!/usr/bin/env bash

# ============================================================
# HUMANOID ROBOT — WINDEVPC VALIDATION
#
# TEST ONLY
#
# Starts NO nodes.
# Stops NO nodes.
# Changes NO runtime configuration.
#
# Run:
#
#   ./windevpc.sh
#
# first, then:
#
#   ./windevpc_test.sh
# ============================================================


export HOME=/home/member1

ROOT="/home/member1/robot_project/humanoid_robot"
WS="$ROOT/ros2_ws"

RUNTIME="$ROOT/dashboard/runtime"

source /opt/ros/humble/setup.bash
source "$WS/install/setup.bash"

export ROS_DOMAIN_ID=20
export ROS_LOCALHOST_ONLY=0
export RMW_IMPLEMENTATION=rmw_fastrtps_cpp


echo
echo "============================================================"
echo " WINDEVPC VALIDATION"
echo "============================================================"


# ============================================================
# 01. REQUIRED PACKAGE
# ============================================================

echo
echo "===== 01. REQUIRED PACKAGE ====="


if ros2 pkg prefix \
    humanoid_dashboard_bridge \
    >/dev/null 2>&1
then

    echo "PASS: humanoid_dashboard_bridge"

else

    echo "FAIL: humanoid_dashboard_bridge"

fi


# ============================================================
# 02. REQUIRED EXECUTABLES
# ============================================================

echo
echo "===== 02. REQUIRED EXECUTABLES ====="


for EXEC in \
    dashboard_realsense_rgb_snapshot \
    dashboard_realsense_depth_snapshot \
    dashboard_lidar_snapshot_bridge \
    dashboard_perception_snapshot_bridge \
    dashboard_perception_debug_snapshot_bridge \
    dashboard_imu_snapshot_bridge \
    dashboard_microphone_snapshot_bridge \
    dashboard_speaker_snapshot_bridge \
    dashboard_bms_snapshot_bridge \
    dashboard_nanopc_compute_snapshot_bridge \
    dashboard_jetson_compute_snapshot_bridge \
    dashboard_encos_decoded_state_observer
do

    if \
        ros2 pkg executables \
            humanoid_dashboard_bridge \
        | awk '{print $2}' \
        | grep -qx "$EXEC"
    then

        echo "PASS: $EXEC"

    else

        echo "FAIL: $EXEC"

    fi

done


# ============================================================
# 03. EXPECTED WINDEVPC NODES
# ============================================================

echo
echo "===== 03. EXPECTED WINDEVPC NODES ====="


for NODE in \
    /dashboard_realsense_rgb_snapshot \
    /dashboard_realsense_depth_snapshot \
    /dashboard_lidar_snapshot_bridge \
    /dashboard_perception_snapshot_bridge \
    /dashboard_perception_debug_snapshot_bridge \
    /dashboard_imu_snapshot_bridge \
    /dashboard_microphone_snapshot_bridge \
    /dashboard_speaker_snapshot_bridge \
    /dashboard_bms_snapshot_bridge \
    /dashboard_nanopc_compute_snapshot_bridge \
    /dashboard_jetson_compute_snapshot_bridge \
    /dashboard_encos_decoded_state_observer
do

    COUNT="$(
        ros2 node list \
            2>/dev/null \
        | grep -xc "$NODE"
    )"


    if [ "$COUNT" -eq 1 ] 2>/dev/null; then

        echo "PASS: $NODE"

    elif [ "$COUNT" -gt 1 ] 2>/dev/null; then

        echo "FAIL: $NODE DUPLICATE count=$COUNT"

    else

        echo "FAIL: $NODE missing"

    fi

done


# ============================================================
# 04. DUPLICATE NODE NAME CHECK
# ============================================================

echo
echo "===== 04. DUPLICATE NODE NAMES ====="


DUPLICATES="$(
    ros2 node list \
        2>/dev/null \
    | sort \
    | uniq -d
)"


if [ -z "$DUPLICATES" ]; then

    echo "PASS: no duplicate ROS node names"

else

    echo "FAIL: duplicate ROS node names detected"

    echo "$DUPLICATES"

fi


# ============================================================
# 05. RGB INPUT
# ============================================================

echo
echo "===== 05. RGB CONNECTION ====="


ros2 topic info \
    /camera/color/image_raw \
    --verbose \
    2>/dev/null \
    | grep -E \
        'Publisher count|Subscription count|Node name|Endpoint type' \
    || true


# ============================================================
# 06. DEPTH INPUT
# ============================================================

echo
echo "===== 06. DEPTH CONNECTION ====="


ros2 topic info \
    /camera/depth/image_raw \
    --verbose \
    2>/dev/null \
    | grep -E \
        'Publisher count|Subscription count|Node name|Endpoint type' \
    || true


# ============================================================
# 07. LIDAR INPUT
# ============================================================

echo
echo "===== 07. LIDAR CONNECTION ====="


ros2 topic info \
    /lidar/scan \
    --verbose \
    2>/dev/null \
    | grep -E \
        'Publisher count|Subscription count|Node name|Endpoint type' \
    || true


# ============================================================
# 08. FUSED PERCEPTION RESULT
# ============================================================

echo
echo "===== 08. FUSED PERCEPTION RESULT ====="


ros2 topic info \
    /perception/fused/result \
    --verbose \
    2>/dev/null \
    | grep -E \
        'Publisher count|Subscription count|Node name|Endpoint type' \
    || true


# ============================================================
# 09. FUSED PERCEPTION IMAGE
# ============================================================

echo
echo "===== 09. FUSED PERCEPTION IMAGE ====="


ros2 topic info \
    /perception/fused/image/compressed \
    --verbose \
    2>/dev/null \
    | grep -E \
        'Publisher count|Subscription count|Node name|Endpoint type' \
    || true


# ============================================================
# 10. FUSED RESULT SAMPLE
# ============================================================

echo
echo "===== 10. FUSED RESULT SAMPLE ====="


timeout 5 ros2 topic echo \
    /perception/fused/result \
    std_msgs/msg/String \
    --once \
    --field data \
    || true


# ============================================================
# 11. FUSED IMAGE RATE
# ============================================================

echo
echo "===== 11. FUSED IMAGE RATE ====="


timeout 16 ros2 topic hz \
    /perception/fused/image/compressed \
    || true


# ============================================================
# 12. FASTAPI PORT
# ============================================================

echo
echo "===== 12. FASTAPI PORT 8000 ====="


PORT_LINES="$(
    ss -ltnp \
        2>/dev/null \
    | grep ':8000 ' \
    || true
)"


if [ -n "$PORT_LINES" ]; then

    echo "PASS: port 8000 listening"

    echo "$PORT_LINES"

else

    echo "FAIL: port 8000 not listening"

fi


# ============================================================
# 13. DASHBOARD ROOT
# ============================================================

echo
echo "===== 13. DASHBOARD ROOT ====="


HTTP_ROOT="$(
    curl \
        -s \
        -o /tmp/windevpc_root.html \
        -w '%{http_code}' \
        http://127.0.0.1:8000/ \
        2>/dev/null
)"


echo "HTTP=$HTTP_ROOT"


if [ "$HTTP_ROOT" = "200" ]; then

    echo "PASS: Dashboard root"

else

    echo "FAIL: Dashboard root"

fi


# ============================================================
# 14. TELEMETRY API
# ============================================================

echo
echo "===== 14. TELEMETRY API ====="


HTTP_TELEMETRY="$(
    curl \
        -s \
        -o /tmp/windevpc_telemetry.json \
        -w '%{http_code}' \
        http://127.0.0.1:8000/api/telemetry \
        2>/dev/null
)"


echo "HTTP=$HTTP_TELEMETRY"


if [ "$HTTP_TELEMETRY" = "200" ]; then

    echo "PASS: /api/telemetry"

    python3 -m json.tool \
        /tmp/windevpc_telemetry.json \
        2>/dev/null \
        | head -n 60 \
        || true

else

    echo "FAIL: /api/telemetry"

fi


# ============================================================
# 15. PERCEPTION IMAGE STATUS API
# ============================================================

echo
echo "===== 15. PERCEPTION IMAGE STATUS ====="


HTTP_STATUS="$(
    curl \
        -s \
        -o /tmp/windevpc_perception_status.json \
        -w '%{http_code}' \
        http://127.0.0.1:8000/api/perception/debug/status \
        2>/dev/null
)"


echo "HTTP=$HTTP_STATUS"


if [ "$HTTP_STATUS" = "200" ]; then

    echo "PASS: perception image status"

    python3 -m json.tool \
        /tmp/windevpc_perception_status.json \
        2>/dev/null \
        || cat \
            /tmp/windevpc_perception_status.json

else

    echo "FAIL: perception image status"

fi


# ============================================================
# 16. PERCEPTION JPEG API
# ============================================================

echo
echo "===== 16. PERCEPTION FUSED JPEG ====="


HTTP_IMAGE="$(
    curl \
        -s \
        -o /tmp/windevpc_fused_perception.jpg \
        -w '%{http_code}' \
        http://127.0.0.1:8000/api/perception/debug/frame \
        2>/dev/null
)"


echo "HTTP=$HTTP_IMAGE"


if [ "$HTTP_IMAGE" = "200" ]; then

    echo "PASS: perception fused image"

    file \
        /tmp/windevpc_fused_perception.jpg \
        2>/dev/null \
        || true

else

    echo "FAIL: perception fused image"

fi


# ============================================================
# 17. PROCESS GROUP FILES
# ============================================================

echo
echo "===== 17. WINDEVPC PROCESS GROUP FILES ====="


for FILE in \
    "$RUNTIME/dashboard_realsense_rgb_snapshot.pgid" \
    "$RUNTIME/dashboard_realsense_depth_snapshot.pgid" \
    "$RUNTIME/dashboard_lidar_snapshot_bridge.pgid" \
    "$RUNTIME/dashboard_perception_snapshot_bridge.pgid" \
    "$RUNTIME/dashboard_perception_debug_snapshot_bridge.pgid" \
    "$RUNTIME/dashboard_imu_snapshot_bridge.pgid" \
    "$RUNTIME/dashboard_microphone_snapshot_bridge.pgid" \
    "$RUNTIME/dashboard_speaker_snapshot_bridge.pgid" \
    "$RUNTIME/dashboard_bms_snapshot_bridge.pgid" \
    "$RUNTIME/dashboard_nanopc_compute_snapshot_bridge.pgid" \
    "$RUNTIME/dashboard_jetson_compute_snapshot_bridge.pgid" \
    "$RUNTIME/dashboard_encos_decoded_state_observer.pgid" \
    "$RUNTIME/windevpc_dashboard.pgid"
do

    if [ ! -f "$FILE" ]; then

        echo "FAIL: missing $FILE"

        continue

    fi


    PGID="$(
        cat "$FILE" \
        2>/dev/null
    )"


    MEMBERS="$(
        ps -eo pid=,pgid= \
        | awk -v pg="$PGID" '
            $2 == pg {
                count++
            }

            END {
                print count + 0
            }
        '
    )"


    if [ "$MEMBERS" -gt 0 ] 2>/dev/null; then

        echo "PASS: $(basename "$FILE") PGID=$PGID members=$MEMBERS"

    else

        echo "FAIL: stale $(basename "$FILE") PGID=$PGID"

    fi

done


# ============================================================
# 18. ALL CURRENT DASHBOARD NODES
# ============================================================

echo
echo "===== 18. CURRENT DASHBOARD NODES ====="


ros2 node list \
    2>/dev/null \
    | grep -E \
        '^/dashboard_|^/humanoid_dashboard_bridge$' \
    | sort \
    || true


echo
echo "============================================================"
echo " WINDEVPC TEST COMPLETE"
echo "============================================================"
echo
echo "Expected:"
echo "  one instance of each WinDevPC bridge"
echo "  FastAPI port 8000"
echo "  /api/telemetry HTTP 200"
echo "  fused perception result connected"
echo "  fused perception JPEG connected"
echo "  fused JPEG approximately 0.2 Hz"
echo
echo "This test script started NO runtime nodes."
echo "This test script stopped NO runtime nodes."
echo "============================================================"


# BEGIN WINDEVPC DDS CONNECTIVITY TEST
# ============================================================
# ROS 2 DDS CONNECTIVITY TEST
# ============================================================

echo
echo "============================================================"
echo " ROS 2 DDS CONNECTIVITY TEST"
echo "============================================================"

source /opt/ros/humble/setup.bash
source /home/member1/robot_project/humanoid_robot/ros2_ws/install/setup.bash

export ROS_DOMAIN_ID=20
export ROS_LOCALHOST_ONLY=0

echo
echo "===== DDS ENVIRONMENT ====="

echo "ROS_DOMAIN_ID=$ROS_DOMAIN_ID"
echo "ROS_LOCALHOST_ONLY=$ROS_LOCALHOST_ONLY"
echo "RMW_IMPLEMENTATION=${RMW_IMPLEMENTATION:-DEFAULT}"


echo
echo "===== NANOPC DDS VISIBILITY ====="

NANOPC_PUBLISHERS="$(
    ros2 topic info \
      /humanoid/compute/nanopc \
      2>/dev/null \
      | awk '/Publisher count:/ {print $3}'
)"

if [ "${NANOPC_PUBLISHERS:-0}" -gt 0 ] 2>/dev/null
then
    echo "[PASS] NanoPC DDS publisher visible"
    echo "publisher_count=$NANOPC_PUBLISHERS"

    timeout 3 ros2 topic echo \
      /humanoid/compute/nanopc \
      --once \
      || true
else
    echo "[INFO] NanoPC DDS publisher not visible"
    echo "publisher_count=${NANOPC_PUBLISHERS:-0}"
fi


echo
echo "===== JETSON DDS VISIBILITY ====="

JETSON_PUBLISHERS="$(
    ros2 topic info \
      /humanoid/compute/jetson \
      2>/dev/null \
      | awk '/Publisher count:/ {print $3}'
)"

if [ "${JETSON_PUBLISHERS:-0}" -gt 0 ] 2>/dev/null
then
    echo "[PASS] Jetson DDS publisher visible"
    echo "publisher_count=$JETSON_PUBLISHERS"

    timeout 3 ros2 topic echo \
      /humanoid/compute/jetson \
      --once \
      || true
else
    echo "[INFO] Jetson DDS publisher not visible"
    echo "publisher_count=${JETSON_PUBLISHERS:-0}"
fi


echo
echo "===== ROS GRAPH ====="

echo
echo "--- compute nodes ---"

ros2 node list \
  | grep -E \
  '/nanopc_compute_monitor|/jetson_compute_monitor' \
  || true

echo
echo "--- compute topics ---"

ros2 topic list -t \
  | grep -E \
  '/humanoid/compute/nanopc|/humanoid/compute/jetson' \
  || true


echo
echo "===== DDS RESULT ====="

if [ "${NANOPC_PUBLISHERS:-0}" -gt 0 ] 2>/dev/null && \
   [ "${JETSON_PUBLISHERS:-0}" -gt 0 ] 2>/dev/null
then
    echo "DDS_STATUS=BOTH_DEVICES_VISIBLE"

elif [ "${NANOPC_PUBLISHERS:-0}" -gt 0 ] 2>/dev/null
then
    echo "DDS_STATUS=NANOPC_ONLY"

elif [ "${JETSON_PUBLISHERS:-0}" -gt 0 ] 2>/dev/null
then
    echo "DDS_STATUS=JETSON_ONLY"

else
    echo "DDS_STATUS=NO_REMOTE_COMPUTE_VISIBLE"
fi


echo
echo "============================================================"
echo " DDS CONNECTIVITY TEST COMPLETE"
echo "============================================================"
# END WINDEVPC DDS CONNECTIVITY TEST
