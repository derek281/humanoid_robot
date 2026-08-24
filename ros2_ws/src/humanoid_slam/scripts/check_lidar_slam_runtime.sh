#!/usr/bin/env bash

set -u

PASS_COUNT=0
FAIL_COUNT=0

pass()
{
    echo "[PASS] $1"
    PASS_COUNT=$((PASS_COUNT + 1))
}

fail()
{
    echo "[FAIL] $1"
    FAIL_COUNT=$((FAIL_COUNT + 1))
}

topic_exists()
{
    local topic="$1"
    local topic_list

    topic_list="$(ros2 topic list 2>/dev/null || true)"

    if printf '%s\n' "${topic_list}" | grep -Fxq "${topic}"; then
        pass "Topic exists: ${topic}"
    else
        fail "Topic missing: ${topic}"
    fi
}

topic_type()
{
    local topic="$1"
    local expected="$2"
    local actual

    actual="$(
        ros2 topic type "${topic}" 2>/dev/null || true
    )"

    if [ "${actual}" = "${expected}" ]; then
        pass "${topic} type = ${expected}"
    else
        fail \
          "${topic} type expected ${expected}, received ${actual:-none}"
    fi
}

message_once()
{
    local topic="$1"
    local seconds="${2:-12}"

    if timeout "${seconds}" \
        ros2 topic echo "${topic}" --once \
        >/dev/null 2>&1
    then
        pass "Message received: ${topic}"
    else
        fail "No message received: ${topic}"
    fi
}

parameter_contains()
{
    local node="$1"
    local parameter="$2"
    local expected="$3"
    local output

    output="$(
        ros2 param get \
          "${node}" \
          "${parameter}" \
          2>/dev/null || true
    )"

    if grep -Fq "${expected}" <<< "${output}"; then
        pass "${node}.${parameter} = ${expected}"
    else
        fail \
          "${node}.${parameter} expected ${expected}; output: ${output}"
    fi
}

tf_exists()
{
    local parent="$1"
    local child="$2"
    local output

    output="$(
        timeout 10 \
          ros2 run tf2_ros tf2_echo \
          "${parent}" \
          "${child}" \
          2>&1 || true
    )"

    if grep -q "Translation:" <<< "${output}"; then
        pass "TF exists: ${parent} -> ${child}"
    else
        fail "TF missing: ${parent} -> ${child}"
    fi
}

echo
echo "============================================================"
echo "Humanoid 2D LiDAR SLAM Runtime Acceptance Test"
echo "============================================================"
echo

# Give the delayed SLAM launch and lifecycle transition time.
echo "Waiting for Gazebo and SLAM Toolbox..."
sleep 20

# ------------------------------------------------------------
# Nodes and lifecycle
# ------------------------------------------------------------

node_list="$(ros2 node list 2>/dev/null || true)"

if printf '%s\n' "${node_list}" | grep -Fxq "/slam_toolbox"; then
    pass "SLAM Toolbox node exists"
else
    fail "SLAM Toolbox node is missing"
fi

echo

# ------------------------------------------------------------
# Required topics
# ------------------------------------------------------------

for topic in \
    /clock \
    /odom \
    /lidar/scan \
    /map \
    /map_metadata \
    /tf \
    /tf_static
do
    topic_exists "${topic}"
done

echo

# ------------------------------------------------------------
# Required message types
# ------------------------------------------------------------

topic_type "/clock" "rosgraph_msgs/msg/Clock"
topic_type "/odom" "nav_msgs/msg/Odometry"
topic_type "/lidar/scan" "sensor_msgs/msg/LaserScan"
topic_type "/map" "nav_msgs/msg/OccupancyGrid"
topic_type "/map_metadata" "nav_msgs/msg/MapMetaData"
topic_type "/tf" "tf2_msgs/msg/TFMessage"
topic_type "/tf_static" "tf2_msgs/msg/TFMessage"

echo

# ------------------------------------------------------------
# Project SLAM parameters
# ------------------------------------------------------------

parameter_contains \
    "/slam_toolbox" \
    "scan_topic" \
    "/lidar/scan"

parameter_contains \
    "/slam_toolbox" \
    "odom_frame" \
    "odom"

parameter_contains \
    "/slam_toolbox" \
    "base_frame" \
    "base_footprint"

parameter_contains \
    "/slam_toolbox" \
    "map_frame" \
    "map"

parameter_contains \
    "/slam_toolbox" \
    "use_sim_time" \
    "True"

echo

# ------------------------------------------------------------
# Verify that messages are flowing
# ------------------------------------------------------------

message_once "/clock" 5
message_once "/odom" 8
message_once "/lidar/scan" 8

# These echo commands create map subscribers. SLAM Toolbox then
# publishes the current occupancy grid at its update interval.
message_once "/map" 15
message_once "/map_metadata" 15

echo

# ------------------------------------------------------------
# Verify LaserScan reaches SLAM Toolbox
# ------------------------------------------------------------

SCAN_SUBSCRIBERS="$(
    ros2 topic info /lidar/scan 2>/dev/null |
    awk -F': ' '/Subscription count:/ {print $2}'
)"

SCAN_SUBSCRIBERS="${SCAN_SUBSCRIBERS:-0}"

if [ "${SCAN_SUBSCRIBERS}" -ge 1 ]; then
    pass "/lidar/scan has ${SCAN_SUBSCRIBERS} subscriber(s)"
else
    fail "/lidar/scan has no subscriber"
fi

echo

# ------------------------------------------------------------
# Verify map frame and map dimensions
# ------------------------------------------------------------

MAP_HEADER="$(
    timeout 15 \
      ros2 topic echo \
      /map \
      --field header \
      --once \
      2>/dev/null || true
)"

if grep -q "frame_id: map" <<< "${MAP_HEADER}"; then
    pass "/map header.frame_id = map"
else
    fail "/map header.frame_id is not map"
fi

MAP_METADATA="$(
    timeout 15 \
      ros2 topic echo \
      /map_metadata \
      --once \
      2>/dev/null || true
)"

MAP_WIDTH="$(
    awk '/^width:/ {print $2; exit}' <<< "${MAP_METADATA}"
)"

MAP_HEIGHT="$(
    awk '/^height:/ {print $2; exit}' <<< "${MAP_METADATA}"
)"

MAP_WIDTH="${MAP_WIDTH:-0}"
MAP_HEIGHT="${MAP_HEIGHT:-0}"

if [ "${MAP_WIDTH}" -gt 0 ] && [ "${MAP_HEIGHT}" -gt 0 ]; then
    pass \
      "/map_metadata dimensions = ${MAP_WIDTH} x ${MAP_HEIGHT}"
else
    fail \
      "/map_metadata dimensions are invalid: ${MAP_WIDTH} x ${MAP_HEIGHT}"
fi

echo

# ------------------------------------------------------------
# Verify the complete SLAM TF tree
# ------------------------------------------------------------

tf_exists "map" "odom"
tf_exists "odom" "base_footprint"
tf_exists "base_footprint" "base_link"
tf_exists "base_link" "lidar_link"
tf_exists "map" "lidar_link"

echo
echo "============================================================"
echo "PASS: ${PASS_COUNT}"
echo "FAIL: ${FAIL_COUNT}"
echo "============================================================"

if [ "${FAIL_COUNT}" -eq 0 ]; then
    echo "[SUCCESS] Sections 06-08.93-97 passed."
    exit 0
fi

echo "[FAILED] Review the failed checks above."
exit 1
