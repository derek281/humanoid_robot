#!/usr/bin/env bash

# ============================================================
# HUMANOID ROBOT — JETSON ORIN NX STARTUP
# ============================================================
#
# Device:
#   NVIDIA Jetson Orin NX
#
# Responsibility:
#   RealSense D435i
#   SLAMTEC LPX-T1M4 LiDAR
#   XVF3800 microphone array
#   Speaker
#   Perception / AI
#   Jetson compute telemetry
#
# NOT responsible for:
#   ENCOS motor control
#   JointTrajectoryController
#   Standing balance
#   Motor trajectory authorization
#   Physical E-stop
#
# ============================================================


echo
echo "============================================================"
echo " HUMANOID ROBOT — JETSON ORIN NX STARTUP"
echo "============================================================"
echo


# ------------------------------------------------------------
# 01. BASIC ENVIRONMENT
# ------------------------------------------------------------

export HOME=/home/member1

export ROS_DOMAIN_ID=20
export ROS_LOCALHOST_ONLY=0

# Change only if your system uses another RMW implementation
export RMW_IMPLEMENTATION=rmw_fastrtps_cpp


# ------------------------------------------------------------
# 02. SOURCE ROS 2
# ------------------------------------------------------------

if [ -f /opt/ros/humble/setup.bash ]; then
    source /opt/ros/humble/setup.bash
else
    echo "[ERROR] ROS 2 Humble setup.bash not found."
    exit 1
fi


# ------------------------------------------------------------
# 03. SOURCE HUMANOID WORKSPACE
# ------------------------------------------------------------

WS_ROOT="/home/member1/robot_project/humanoid_robot/ros2_ws"

if [ -f "${WS_ROOT}/install/setup.bash" ]; then
    source "${WS_ROOT}/install/setup.bash"
else
    echo "[ERROR] Humanoid workspace install/setup.bash not found."
    exit 1
fi


cd "${WS_ROOT}" || exit 1


# ------------------------------------------------------------
# 04. DISPLAY ENVIRONMENT
# ------------------------------------------------------------

# Keep these only if GUI / RViz / camera GUI applications are used.
if [ -n "${DISPLAY:-}" ]; then
    echo "[INFO] DISPLAY=${DISPLAY}"
fi


# ------------------------------------------------------------
# 05. CUDA ENVIRONMENT
# ------------------------------------------------------------

if [ -d /usr/local/cuda ]; then
    export CUDA_HOME=/usr/local/cuda
    export PATH=/usr/local/cuda/bin:${PATH}

    if [ -d /usr/local/cuda/lib64 ]; then
        export LD_LIBRARY_PATH=/usr/local/cuda/lib64:${LD_LIBRARY_PATH:-}
    fi

    echo "[PASS] CUDA environment detected."
else
    echo "[WARN] /usr/local/cuda not found."
fi


# ------------------------------------------------------------
# 06. ROS NETWORK INFORMATION
# ------------------------------------------------------------

echo
echo "===== ROS ENVIRONMENT ====="
echo "ROS_DOMAIN_ID=${ROS_DOMAIN_ID}"
echo "ROS_LOCALHOST_ONLY=${ROS_LOCALHOST_ONLY}"
echo "RMW_IMPLEMENTATION=${RMW_IMPLEMENTATION}"
echo


# ------------------------------------------------------------
# 07. DEVICE CHECKS
# ------------------------------------------------------------

echo "===== DEVICE CHECKS ====="

if command -v lsusb >/dev/null 2>&1; then
    echo
    echo "--- USB devices ---"
    lsusb
fi

echo
echo "--- Video devices ---"
ls -l /dev/video* 2>/dev/null || echo "[WARN] No /dev/video* devices found."

echo
echo "--- Audio devices ---"
if command -v arecord >/dev/null 2>&1; then
    arecord -l || true
fi

if command -v aplay >/dev/null 2>&1; then
    aplay -l || true
fi

echo


# ------------------------------------------------------------
# 08. LOG DIRECTORY
# ------------------------------------------------------------

LOG_ROOT="/home/member1/robot_project/humanoid_robot/log/jetson"

mkdir -p "${LOG_ROOT}"

RUN_STAMP="$(date '+%Y%m%d_%H%M%S')"
RUN_LOG="${LOG_ROOT}/jetson_${RUN_STAMP}.log"

echo "[INFO] Log file:"
echo "${RUN_LOG}"


# ------------------------------------------------------------
# 09. START JETSON ROS 2 BRINGUP
# ------------------------------------------------------------

echo
echo "============================================================"
echo " STARTING JETSON PERCEPTION STACK"
echo "============================================================"
echo

# ------------------------------------------------------------
# Recommended:
#
# Put all Jetson nodes into ONE ROS 2 launch file:
#
#   humanoid_bringup/launch/jetson_bringup.launch.py
#
# The launch file should contain:
#
#   RealSense
#   LiDAR
#   microphone
#   speaker
#   perception
#   Jetson telemetry
#
# ------------------------------------------------------------

ros2 launch humanoid_bringup jetson_bringup.launch.py \
    2>&1 | tee -a "${RUN_LOG}"

EXIT_CODE=${PIPESTATUS[0]}


# ------------------------------------------------------------
# 10. EXIT STATUS
# ------------------------------------------------------------

echo
echo "============================================================"

if [ "${EXIT_CODE}" -eq 0 ]; then
    echo " JETSON BRINGUP EXITED NORMALLY"
else
    echo " JETSON BRINGUP FAILED"
    echo " EXIT CODE: ${EXIT_CODE}"
fi

echo "============================================================"
echo

exit "${EXIT_CODE}"