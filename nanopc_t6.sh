#!/usr/bin/env bash

# ============================================================
# HUMANOID ROBOT — NanoPC T6 TOP-LEVEL BRINGUP
#
# Replacement for:
#   ros2 launch humanoid_bringup nanopc_t6.launch.py mode:=...
#
# Usage:
#   ./nanopc_t6.sh mujoco
#   ./nanopc_t6.sh actual
#
# Optional environment variables:
#   ENABLE_COMPUTE=true|false
#   ENABLE_DISTRIBUTED_HEALTH=true|false
#   ENABLE_ACTUATOR_BACKEND=true|false
#   ACTUATOR_LAUNCH_PACKAGE=<package>
#   ACTUATOR_LAUNCH_FILE=<file.launch.py>
#
#   ENABLE_PDU_DRIVER=true|false
#   PDU_LAUNCH_PACKAGE=<package>
#   PDU_LAUNCH_FILE=<file.launch.py>
#
#   ENABLE_ESTOP_INPUT_DRIVER=true|false
#   ESTOP_INPUT_LAUNCH_PACKAGE=<package>
#   ESTOP_INPUT_LAUNCH_FILE=<file.launch.py>
#
# This script intentionally does NOT use broad pkill commands.
# It tracks only processes started by this script and sends
# SIGINT to those process IDs during shutdown.
# ============================================================

WORKSPACE="${WORKSPACE:-$HOME/robot_project/humanoid_robot/ros2_ws}"

MODE="${1:-mujoco}"

export ROS_DOMAIN_ID="${ROS_DOMAIN_ID:-20}"
export ROS_LOCALHOST_ONLY="${ROS_LOCALHOST_ONLY:-0}"

ENABLE_COMPUTE="${ENABLE_COMPUTE:-true}"
ENABLE_DISTRIBUTED_HEALTH="${ENABLE_DISTRIBUTED_HEALTH:-true}"

# Keep physical ENCOS explicitly disabled by default,
# matching the existing NanoPC top-level launch policy.
ENABLE_ACTUATOR_BACKEND="${ENABLE_ACTUATOR_BACKEND:-false}"
ACTUATOR_LAUNCH_PACKAGE="${ACTUATOR_LAUNCH_PACKAGE:-}"
ACTUATOR_LAUNCH_FILE="${ACTUATOR_LAUNCH_FILE:-}"

ENABLE_PDU_DRIVER="${ENABLE_PDU_DRIVER:-false}"
PDU_LAUNCH_PACKAGE="${PDU_LAUNCH_PACKAGE:-}"
PDU_LAUNCH_FILE="${PDU_LAUNCH_FILE:-}"

ENABLE_ESTOP_INPUT_DRIVER="${ENABLE_ESTOP_INPUT_DRIVER:-false}"
ESTOP_INPUT_LAUNCH_PACKAGE="${ESTOP_INPUT_LAUNCH_PACKAGE:-}"
ESTOP_INPUT_LAUNCH_FILE="${ESTOP_INPUT_LAUNCH_FILE:-}"

# Common NanoPC-stack switches.
ENABLE_BMS="${ENABLE_BMS:-true}"
ENABLE_STATE_PIPELINE="${ENABLE_STATE_PIPELINE:-true}"
ENABLE_CONTACT="${ENABLE_CONTACT:-true}"
ENABLE_POWER_MONITOR="${ENABLE_POWER_MONITOR:-true}"
ENABLE_FALL_DETECTION="${ENABLE_FALL_DETECTION:-true}"
ENABLE_SAFETY="${ENABLE_SAFETY:-true}"

ENABLE_SHUTDOWN_MOTION_INHIBIT="${ENABLE_SHUTDOWN_MOTION_INHIBIT:-true}"
ENABLE_SHUTDOWN_COORDINATOR="${ENABLE_SHUTDOWN_COORDINATOR:-true}"

# Current policy:
# legacy effort-limit observer is not required for the
# 23-joint position-control command path.
ENABLE_EFFORT_LIMIT_SAFETY="${ENABLE_EFFORT_LIMIT_SAFETY:-false}"

PIDS=()
NAMES=()
SHUTTING_DOWN=0


# ============================================================
# BASIC VALIDATION
# ============================================================

if [ "$MODE" != "mujoco" ] && [ "$MODE" != "actual" ]; then
    echo
    echo "ERROR: mode must be:"
    echo "  mujoco"
    echo "  actual"
    echo
    exit 2
fi

if [ ! -f /opt/ros/humble/setup.bash ]; then
    echo "ERROR: /opt/ros/humble/setup.bash not found"
    exit 2
fi

if [ ! -f "$WORKSPACE/install/setup.bash" ]; then
    echo "ERROR: workspace install/setup.bash not found:"
    echo "  $WORKSPACE/install/setup.bash"
    echo
    echo "Build/source the workspace first."
    exit 2
fi


# ============================================================
# ROS ENVIRONMENT
# ============================================================

source /opt/ros/humble/setup.bash
source "$WORKSPACE/install/setup.bash"

cd "$WORKSPACE" || exit 2


# ============================================================
# HELPERS
# ============================================================

start_process()
{
    local name="$1"
    shift

    echo
    echo "------------------------------------------------------------"
    echo "START: $name"
    echo "CMD  : $*"
    echo "------------------------------------------------------------"

    "$@" &

    local pid=$!

    PIDS+=("$pid")
    NAMES+=("$name")

    echo "PID  : $pid"
}


stop_started_processes()
{
    if [ "$SHUTTING_DOWN" = "1" ]; then
        return
    fi

    SHUTTING_DOWN=1

    echo
    echo "============================================================"
    echo " NanoPC T6 SHUTDOWN"
    echo "============================================================"

    local index
    local pid
    local name

    # First pass: graceful ROS/launch shutdown.
    for index in "${!PIDS[@]}"; do
        pid="${PIDS[$index]}"
        name="${NAMES[$index]}"

        if kill -0 "$pid" 2>/dev/null; then
            echo "SIGINT -> $name  PID=$pid"
            kill -INT "$pid" 2>/dev/null || true
        fi
    done

    # Give ROS launch processes time to shut down their children.
    sleep 2

    # Second pass: only the exact PIDs started by this script.
    for index in "${!PIDS[@]}"; do
        pid="${PIDS[$index]}"
        name="${NAMES[$index]}"

        if kill -0 "$pid" 2>/dev/null; then
            echo "SIGTERM -> $name  PID=$pid"
            kill -TERM "$pid" 2>/dev/null || true
        fi
    done

    wait 2>/dev/null || true

    echo
    echo "NanoPC T6 bringup stopped."
}


trap stop_started_processes INT TERM EXIT


# ============================================================
# MODE MAPPING
# ============================================================

if [ "$MODE" = "mujoco" ]; then

    HARDWARE_MODE="virtual"
    USE_SIM_TIME="true"
    COMPUTE_MODE="virtual"

    # MuJoCo owns the canonical pelvis IMU broadcaster.
    # Do not start the older virtual IMU fixture as well.
    ENABLE_IMU="false"

    ENABLE_VIRTUAL_SHUTDOWN_AGENTS="true"
    ENABLE_NANOPC_SHUTDOWN_AGENT="false"

else

    HARDWARE_MODE="physical"
    USE_SIM_TIME="false"
    COMPUTE_MODE="real"

    # Actual NanoPC uses the GX5-25 path in the common stack.
    ENABLE_IMU="true"

    ENABLE_VIRTUAL_SHUTDOWN_AGENTS="false"
    ENABLE_NANOPC_SHUTDOWN_AGENT="true"

fi


# ============================================================
# HEADER
# ============================================================

echo
echo "============================================================"
echo " HUMANOID ROBOT — NanoPC T6"
echo " SHELL-BASED TOP-LEVEL BRINGUP"
echo "============================================================"
echo
echo "WORKSPACE                  = $WORKSPACE"
echo "MODE                       = $MODE"
echo "HARDWARE_MODE              = $HARDWARE_MODE"
echo "USE_SIM_TIME               = $USE_SIM_TIME"
echo "COMPUTE_MODE               = $COMPUTE_MODE"
echo "ROS_DOMAIN_ID              = $ROS_DOMAIN_ID"
echo "ROS_LOCALHOST_ONLY         = $ROS_LOCALHOST_ONLY"
echo
echo "ENABLE_COMPUTE             = $ENABLE_COMPUTE"
echo "ENABLE_DISTRIBUTED_HEALTH  = $ENABLE_DISTRIBUTED_HEALTH"
echo "ENABLE_ACTUATOR_BACKEND    = $ENABLE_ACTUATOR_BACKEND"
echo
echo "NOTE:"
echo "  Jetson-owned RealSense/LiDAR/XVF3800/speaker/perception/SLAM"
echo "  are intentionally NOT started by this NanoPC script."
echo


# ============================================================
# 01. MUJOCO PROVIDER
#
# Equivalent to nanopc_t6.launch.py:
#   humanoid_mujoco/asimov_mujoco_position_runtime.launch.py
#
# MuJoCo owns:
#   - /joint_states
#   - ros2_control/controller_manager
#   - joint_state_broadcaster
#   - position_trajectory_controller
#   - simulated pelvis IMU
# ============================================================

if [ "$MODE" = "mujoco" ]; then

    start_process \
        "ASIMOV MuJoCo position runtime" \
        ros2 launch \
        humanoid_mujoco \
        asimov_mujoco_position_runtime.launch.py

    echo
    echo "Waiting briefly for MuJoCo/controller_manager..."

    FOUND_CONTROLLER_MANAGER=0

    for _ in $(seq 1 40); do

        if ros2 service list 2>/dev/null | \
            grep -q '^/controller_manager/list_controllers$'
        then
            FOUND_CONTROLLER_MANAGER=1
            break
        fi

        sleep 0.5

    done

    if [ "$FOUND_CONTROLLER_MANAGER" = "1" ]; then
        echo "controller_manager detected."
    else
        echo "WARNING: controller_manager was not detected during startup wait."
        echo "The common stack will still be started."
    fi

fi


# ============================================================
# 02. COMMON NANOPC STATE / SAFETY STACK
#
# This intentionally reuses the validated lower-level launch.
# It preserves the project's current YAML files, remappings,
# calibration integration, node names, and safety settings.
# ============================================================

COMMON_CMD=(
    ros2 launch
    humanoid_bringup
    nanopc_t6_common.launch.py

    "hardware_mode:=$HARDWARE_MODE"
    "use_sim_time:=$USE_SIM_TIME"

    "enable_imu:=$ENABLE_IMU"
    "enable_bms:=$ENABLE_BMS"
    "enable_state_pipeline:=$ENABLE_STATE_PIPELINE"
    "enable_contact:=$ENABLE_CONTACT"
    "enable_power_monitor:=$ENABLE_POWER_MONITOR"
    "enable_fall_detection:=$ENABLE_FALL_DETECTION"
    "enable_safety:=$ENABLE_SAFETY"

    "enable_shutdown_motion_inhibit:=$ENABLE_SHUTDOWN_MOTION_INHIBIT"
    "enable_shutdown_coordinator:=$ENABLE_SHUTDOWN_COORDINATOR"
    "enable_virtual_shutdown_agents:=$ENABLE_VIRTUAL_SHUTDOWN_AGENTS"
    "enable_nanopc_shutdown_agent:=$ENABLE_NANOPC_SHUTDOWN_AGENT"

    "enable_effort_limit_safety:=$ENABLE_EFFORT_LIMIT_SAFETY"

    "enable_actuator_backend:=$ENABLE_ACTUATOR_BACKEND"
    "actuator_launch_package:=$ACTUATOR_LAUNCH_PACKAGE"
    "actuator_launch_file:=$ACTUATOR_LAUNCH_FILE"

    "enable_pdu_driver:=$ENABLE_PDU_DRIVER"
    "pdu_launch_package:=$PDU_LAUNCH_PACKAGE"
    "pdu_launch_file:=$PDU_LAUNCH_FILE"

    "enable_estop_input_driver:=$ENABLE_ESTOP_INPUT_DRIVER"
    "estop_input_launch_package:=$ESTOP_INPUT_LAUNCH_PACKAGE"
    "estop_input_launch_file:=$ESTOP_INPUT_LAUNCH_FILE"
)

start_process \
    "NanoPC common state/safety stack" \
    "${COMMON_CMD[@]}"


# ============================================================
# 03. NANOPC COMPUTE MONITOR
#
# Publishes:
#   /humanoid/compute/nanopc
# ============================================================

if [ "$ENABLE_COMPUTE" = "true" ]; then

    start_process \
        "NanoPC compute monitor" \
        ros2 launch \
        humanoid_compute \
        nanopc_t6_compute.launch.py \
        "mode:=$COMPUTE_MODE"

fi


# ============================================================
# 04. DISTRIBUTED HEALTH AGGREGATOR
#
# Consumes:
#   /humanoid/compute/nanopc
#   /humanoid/compute/jetson
#
# Publishes:
#   /humanoid/distributed/health
# ============================================================

if [ "$ENABLE_DISTRIBUTED_HEALTH" = "true" ]; then

    start_process \
        "Distributed health aggregator" \
        ros2 run \
        humanoid_dashboard_bridge \
        dashboard_distributed_health_aggregator \
        --ros-args \
        -r __node:=distributed_health_aggregator

fi


# ============================================================
# 05. STARTUP SUMMARY
# ============================================================

sleep 2

echo
echo "============================================================"
echo " NANOPC T6 BRINGUP STARTED"
echo "============================================================"

for index in "${!PIDS[@]}"; do
    printf "  %-38s PID=%s\n" \
        "${NAMES[$index]}" \
        "${PIDS[$index]}"
done

echo
echo "Important runtime checks:"
echo
echo "  ros2 node list | sort"
echo
echo "  ros2 control list_controllers"
echo
echo "  ros2 topic info /joint_states --verbose"
echo
echo "  ros2 topic echo /humanoid/compute/nanopc --once"
echo
echo "  ros2 topic echo /humanoid/distributed/health --once"
echo
echo "Press Ctrl+C in THIS terminal to stop only this bringup."
echo "============================================================"


# ============================================================
# 06. SUPERVISE TOP-LEVEL CHILD PROCESSES
# ============================================================

while true; do

    for index in "${!PIDS[@]}"; do

        pid="${PIDS[$index]}"
        name="${NAMES[$index]}"

        if ! kill -0 "$pid" 2>/dev/null; then

            wait "$pid" 2>/dev/null
            rc=$?

            echo
            echo "============================================================"
            echo " PROCESS EXIT DETECTED"
            echo "============================================================"
            echo "NAME = $name"
            echo "PID  = $pid"
            echo "RC   = $rc"
            echo
            echo "Stopping the remaining NanoPC bringup processes."
            echo "============================================================"

            exit "$rc"

        fi

    done

    sleep 1

done
