#!/usr/bin/env bash

# ============================================================
# HUMANOID ROBOT — VIRTUAL JETSON + GAZEBO
#
# Launches:
#   01. Gazebo humanoid world
#   02. Object detection
#   03. RTAB-Map RGB-D SLAM — NO LiDAR
#   04. Virtual Jetson compute telemetry
#
# Gazebo itself publishes simulated sensor data, including LiDAR.
# RTAB-Map uses RGB-D only.
#
# Ctrl+C:
#   Clean shutdown of ONLY processes started by this script.
#
# NO pkill
# NO killall
# NO set -e
# NO broad process kill
# ============================================================


export HOME=/home/member1

WS="/home/member1/robot_project/humanoid_robot/ros2_ws"

export ROS_DOMAIN_ID=20
export ROS_LOCALHOST_ONLY=0
export RMW_IMPLEMENTATION=rmw_fastrtps_cpp

export HUMANOID_SIMULATION=true
export HUMANOID_PLATFORM=jetson_virtual
export HUMANOID_USE_REAL_HARDWARE=false


# ============================================================
# ROS ENVIRONMENT
# ============================================================

source /opt/ros/humble/setup.bash
source "${WS}/install/setup.bash"

cd "${WS}" || true


echo
echo "============================================================"
echo " VIRTUAL JETSON + GAZEBO STARTUP"
echo "============================================================"


# ============================================================
# PID VARIABLES
# ============================================================

GAZEBO_PID=""
PERCEPTION_PID=""
SLAM_PID=""
JETSON_PID=""


# ============================================================
# CLEAN SHUTDOWN
# ============================================================

cleanup()
{
    echo
    echo "============================================================"
    echo " CLEAN SHUTDOWN"
    echo "============================================================"


    # --------------------------------------------------------
    # 01. Stop object detection
    # --------------------------------------------------------

    if [ -n "${PERCEPTION_PID}" ] && \
       kill -0 "${PERCEPTION_PID}" 2>/dev/null; then

        echo "[STOP] Object detection PID=${PERCEPTION_PID}"
        kill -INT "${PERCEPTION_PID}" 2>/dev/null
    fi


    # --------------------------------------------------------
    # 02. Stop RTAB-Map RGB-D SLAM
    # --------------------------------------------------------

    if [ -n "${SLAM_PID}" ] && \
       kill -0 "${SLAM_PID}" 2>/dev/null; then

        echo "[STOP] RTAB-Map RGB-D SLAM PID=${SLAM_PID}"
        kill -INT "${SLAM_PID}" 2>/dev/null
    fi


    # --------------------------------------------------------
    # 03. Stop Jetson telemetry
    # --------------------------------------------------------

    if [ -n "${JETSON_PID}" ] && \
       kill -0 "${JETSON_PID}" 2>/dev/null; then

        echo "[STOP] Jetson telemetry PID=${JETSON_PID}"
        kill -INT "${JETSON_PID}" 2>/dev/null
    fi


    # --------------------------------------------------------
    # 04. Stop Gazebo LAST
    # --------------------------------------------------------

    if [ -n "${GAZEBO_PID}" ] && \
       kill -0 "${GAZEBO_PID}" 2>/dev/null; then

        echo "[STOP] Gazebo PID=${GAZEBO_PID}"
        kill -INT "${GAZEBO_PID}" 2>/dev/null
    fi


    # --------------------------------------------------------
    # Wait only for processes started by this script
    # --------------------------------------------------------

    [ -n "${PERCEPTION_PID}" ] && \
        wait "${PERCEPTION_PID}" 2>/dev/null

    [ -n "${SLAM_PID}" ] && \
        wait "${SLAM_PID}" 2>/dev/null

    [ -n "${JETSON_PID}" ] && \
        wait "${JETSON_PID}" 2>/dev/null

    [ -n "${GAZEBO_PID}" ] && \
        wait "${GAZEBO_PID}" 2>/dev/null


    echo
    echo "============================================================"
    echo " CLEAN SHUTDOWN COMPLETE"
    echo "============================================================"
    echo
    echo "[PASS] Object detection stopped."
    echo "[PASS] RTAB-Map RGB-D SLAM stopped."
    echo "[PASS] Jetson telemetry stopped."
    echo "[PASS] Gazebo stopped."
    echo "[PASS] Terminal remains open."
    echo
}


trap cleanup INT TERM


# ============================================================
# 01. START GAZEBO
# ============================================================

echo
echo "============================================================"
echo " 01. STARTING GAZEBO"
echo "============================================================"

ros2 launch \
    humanoid_gazebo \
    humanoid_mobile_base_world.launch.py &

GAZEBO_PID=$!

echo "[START] Gazebo PID=${GAZEBO_PID}"


# ------------------------------------------------------------
# Wait for Gazebo world, /clock, RGB and depth cameras
# ------------------------------------------------------------

echo
echo "[WAIT] Waiting 8 seconds for Gazebo sensors..."
sleep 8


# ============================================================
# 02. START OBJECT DETECTION
# ============================================================

echo
echo "============================================================"
echo " 02. STARTING OBJECT DETECTION"
echo "============================================================"

ros2 launch \
    humanoid_perception \
    object_detection.launch.py &

PERCEPTION_PID=$!

echo "[START] Object detection PID=${PERCEPTION_PID}"


# ============================================================
# 03. START RTAB-MAP RGB-D SLAM — NO LIDAR
# ============================================================

# echo
# echo "============================================================"
# echo " 03. STARTING RTAB-MAP RGB-D SLAM — NO LIDAR"
# echo "============================================================"

# ros2 launch \
#     humanoid_slam \
#     gazebo_rgbd_slam.launch.py &

# SLAM_PID=$!

# echo "[START] RTAB-Map RGB-D SLAM PID=${SLAM_PID}"


# ============================================================
# 04. START VIRTUAL JETSON TELEMETRY
# ============================================================

echo
echo "============================================================"
echo " 04. STARTING VIRTUAL JETSON TELEMETRY"
echo "============================================================"

ros2 launch \
    humanoid_dashboard_bridge \
    layer02_69_virtual_jetson_compute.launch.py &

JETSON_PID=$!

echo "[START] Jetson telemetry PID=${JETSON_PID}"


# ============================================================
# RUNNING STATUS
# ============================================================

echo
echo "============================================================"
echo " VIRTUAL JETSON + GAZEBO RUNNING"
echo "============================================================"
echo
echo " Gazebo             PID=${GAZEBO_PID}"
echo " Object detection   PID=${PERCEPTION_PID}"
echo " RTAB-Map RGB-D     PID=${SLAM_PID}"
echo " Jetson telemetry   PID=${JETSON_PID}"
echo
echo " Gazebo world:"
echo "   humanoid_slam_test.world"
echo
echo " Sensor ownership:"
echo "   RGB camera       = Gazebo"
echo "   Depth camera     = Gazebo"
echo "   LiDAR            = Gazebo"
echo
echo " RTAB-Map mode:"
echo "   RGB-D SLAM"
echo "   LiDAR input      = DISABLED / NOT USED"
echo
echo " Gazebo content:"
echo "   Humanoid robot"
echo "   Wall-mounted AprilTags"
echo "   Real-person billboards"
echo
echo " Press Ctrl+C for clean shutdown."
echo "============================================================"
echo


# ============================================================
# KEEP SCRIPT RUNNING
# ============================================================

wait