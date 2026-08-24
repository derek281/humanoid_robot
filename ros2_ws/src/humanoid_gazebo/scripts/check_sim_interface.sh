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

    topic_list="$(ros2 topic list 2>/dev/null || true)"

    if printf '%s\n' "${topic_list}" | grep -Fxq "${topic}"; then
        pass "Topic exists: ${topic}"
    else
        fail "Topic missing: ${topic}"
    fi
}

topic_absent()
{
    local topic="$1"

    if ros2 topic list | grep -Fxq "${topic}"; then
        fail "Obsolete topic exists: ${topic}"
    else
        pass "Obsolete topic absent: ${topic}"
    fi
}

topic_type()
{
    local topic="$1"
    local expected="$2"
    local actual

    actual="$(ros2 topic type "${topic}" 2>/dev/null || true)"

    if [ "${actual}" = "${expected}" ]; then
        pass "${topic} type = ${expected}"
    else
        fail "${topic} type expected ${expected}, received ${actual:-none}"
    fi
}

publisher_at_least()
{
    local topic="$1"
    local minimum="$2"
    local count

    count="$(
        ros2 topic info "${topic}" 2>/dev/null |
        awk -F': ' '/Publisher count:/ {print $2}'
    )"

    count="${count:-0}"

    if [ "${count}" -ge "${minimum}" ]; then
        pass "${topic} publisher count = ${count}"
    else
        fail "${topic} publisher count = ${count}, expected >= ${minimum}"
    fi
}

subscriber_at_least()
{
    local topic="$1"
    local minimum="$2"
    local count

    count="$(
        ros2 topic info "${topic}" 2>/dev/null |
        awk -F': ' '/Subscription count:/ {print $2}'
    )"

    count="${count:-0}"

    if [ "${count}" -ge "${minimum}" ]; then
        pass "${topic} subscription count = ${count}"
    else
        fail "${topic} subscription count = ${count}, expected >= ${minimum}"
    fi
}

message_once()
{
    local topic="$1"
    local timeout_seconds="${2:-8}"

    if timeout "${timeout_seconds}" \
        ros2 topic echo "${topic}" --once \
        >/dev/null 2>&1
    then
        pass "Message received: ${topic}"
    else
        fail "No message received: ${topic}"
    fi
}

tf_exists()
{
    local parent="$1"
    local child="$2"
    local output

    output="$(
        timeout 8 \
        ros2 run tf2_ros tf2_echo "${parent}" "${child}" \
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
echo "Humanoid Gazebo Simulation Interface Check"
echo "============================================================"
echo

REQUIRED_TOPICS=(
    "/clock"
    "/cmd_vel"
    "/odom"
    "/lidar/scan"
    "/imu/data"
    "/camera/color/image_raw"
    "/camera/color/camera_info"
    "/camera/depth/image_raw"
    "/camera/depth/camera_info"
    "/camera/depth/points"
    "/tf"
    "/tf_static"
)

for topic in "${REQUIRED_TOPICS[@]}"; do
    topic_exists "${topic}"
done

echo

topic_type "/clock" "rosgraph_msgs/msg/Clock"
topic_type "/cmd_vel" "geometry_msgs/msg/Twist"
topic_type "/odom" "nav_msgs/msg/Odometry"
topic_type "/lidar/scan" "sensor_msgs/msg/LaserScan"
topic_type "/imu/data" "sensor_msgs/msg/Imu"
topic_type "/camera/color/image_raw" "sensor_msgs/msg/Image"
topic_type "/camera/color/camera_info" "sensor_msgs/msg/CameraInfo"
topic_type "/camera/depth/image_raw" "sensor_msgs/msg/Image"
topic_type "/camera/depth/camera_info" "sensor_msgs/msg/CameraInfo"
topic_type "/camera/depth/points" "sensor_msgs/msg/PointCloud2"
topic_type "/tf" "tf2_msgs/msg/TFMessage"
topic_type "/tf_static" "tf2_msgs/msg/TFMessage"

echo

publisher_at_least "/clock" 1
publisher_at_least "/odom" 1
publisher_at_least "/lidar/scan" 1
publisher_at_least "/imu/data" 1
publisher_at_least "/camera/color/image_raw" 1
publisher_at_least "/camera/color/camera_info" 1
publisher_at_least "/camera/depth/image_raw" 1
publisher_at_least "/camera/depth/camera_info" 1
publisher_at_least "/camera/depth/points" 1
publisher_at_least "/tf" 1
publisher_at_least "/tf_static" 1

subscriber_at_least "/cmd_vel" 1

echo

message_once "/clock" 5
message_once "/odom" 5
message_once "/lidar/scan" 8
message_once "/imu/data" 5
message_once "/camera/color/image_raw" 8
message_once "/camera/color/camera_info" 8
message_once "/camera/depth/image_raw" 8
message_once "/camera/depth/camera_info" 8
message_once "/camera/depth/points" 12

echo

tf_exists "odom" "base_footprint"
tf_exists "base_footprint" "base_link"
tf_exists "base_link" "lidar_link"
tf_exists "base_link" "imu_link"
tf_exists "base_link" "camera_link"
tf_exists "camera_link" "camera_color_optical_frame"
tf_exists "odom" "lidar_link"
tf_exists "odom" "camera_color_optical_frame"

echo

topic_absent "/scan"
topic_absent "/map"
topic_absent "/map_metadata"
topic_absent "/camera/color/camera_color/image_raw"
topic_absent "/camera/color/depth/image_raw"

echo

SIM_TIME="$(
    ros2 param get \
    /robot_state_publisher \
    use_sim_time \
    2>/dev/null || true
)"

if grep -q "True" <<< "${SIM_TIME}"; then
    pass "robot_state_publisher uses simulation time"
else
    fail "robot_state_publisher use_sim_time is not True"
fi

echo
echo "============================================================"
echo "PASS: ${PASS_COUNT}"
echo "FAIL: ${FAIL_COUNT}"
echo "============================================================"

if [ "${FAIL_COUNT}" -eq 0 ]; then
    echo "[SUCCESS] Gazebo-to-humanoid interface accepted."
    exit 0
fi

echo "[FAILED] Correct the failed interface checks."
exit 1
