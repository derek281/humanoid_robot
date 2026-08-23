#!/usr/bin/env bash

set -u

PASS_COUNT=0
FAIL_COUNT=0

check_topic()
{
    local topic="$1"
    local expected_type="$2"

    echo
    echo "============================================================"
    echo "Checking: ${topic}"
    echo "============================================================"

    if ! ros2 topic list | grep -Fxq "${topic}"; then
        echo "[FAIL] Topic does not exist: ${topic}"
        FAIL_COUNT=$((FAIL_COUNT + 1))
        return
    fi

    local actual_type
    actual_type="$(ros2 topic type "${topic}" 2>/dev/null || true)"

    if [[ "${actual_type}" != "${expected_type}" ]]; then
        echo "[FAIL] Wrong type"
        echo "       Expected: ${expected_type}"
        echo "       Actual:   ${actual_type}"
        FAIL_COUNT=$((FAIL_COUNT + 1))
        return
    fi

    local publisher_count
    publisher_count="$(
        ros2 topic info "${topic}" 2>/dev/null |
        awk '/Publisher count:/ {print $3}'
    )"

    if [[ -z "${publisher_count}" || "${publisher_count}" -lt 1 ]]; then
        echo "[FAIL] No publisher for ${topic}"
        FAIL_COUNT=$((FAIL_COUNT + 1))
        return
    fi

    echo "[PASS] ${topic}"
    echo "       Type: ${actual_type}"
    echo "       Publishers: ${publisher_count}"

    PASS_COUNT=$((PASS_COUNT + 1))
}

echo "Gazebo Sensor Interface Check"
echo "Date: $(date)"
echo

check_topic "/clock" "rosgraph_msgs/msg/Clock"
check_topic "/odom" "nav_msgs/msg/Odometry"
check_topic "/scan" "sensor_msgs/msg/LaserScan"
check_topic "/imu/data" "sensor_msgs/msg/Imu"
check_topic "/camera/color/image_raw" "sensor_msgs/msg/Image"
check_topic "/camera/color/camera_info" "sensor_msgs/msg/CameraInfo"
check_topic "/camera/depth/image_raw" "sensor_msgs/msg/Image"
check_topic "/camera/depth/camera_info" "sensor_msgs/msg/CameraInfo"
check_topic "/camera/depth/points" "sensor_msgs/msg/PointCloud2"
check_topic "/tf" "tf2_msgs/msg/TFMessage"
check_topic "/tf_static" "tf2_msgs/msg/TFMessage"

echo
echo "============================================================"
echo "Final result"
echo "============================================================"
echo "Passed: ${PASS_COUNT}"
echo "Failed: ${FAIL_COUNT}"

if [[ "${FAIL_COUNT}" -eq 0 ]]; then
    echo "[SUCCESS] All Gazebo sensor interfaces are available."
    exit 0
else
    echo "[FAILED] One or more Gazebo interfaces are missing."
    exit 1
fi
