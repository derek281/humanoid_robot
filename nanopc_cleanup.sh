#!/bin/bash

# ============================================================
# NanoPC T6 runtime cleanup
#
# Safe rules:
# - no pkill
# - no killall
# - no broad regex process termination
# - exact discovered PIDs only
# - never signal this script or its parent shell
#
# Supports cleanup after:
#   nanopc_actual.sh
#   nanopc_actual_real.sh
# ============================================================

SELF_PID=$$
PARENT_PID=$PPID

export ROS_DOMAIN_ID="${ROS_DOMAIN_ID:-20}"
export ROS_LOCALHOST_ONLY="${ROS_LOCALHOST_ONLY:-0}"

PROJECT_ROOT="$HOME/robot_project/humanoid_robot"
WORKSPACE="$PROJECT_ROOT/ros2_ws"

echo
echo "============================================================"
echo " NanoPC T6 RUNTIME CLEANUP"
echo " Stop remaining processes after NanoPC runtime"
echo "============================================================"
echo
echo "Cleanup script PID : $SELF_PID"
echo "Parent shell PID    : $PARENT_PID"


# ============================================================
# Helper:
# print exact NanoPC-owned/runtime PIDs from /proc
# ============================================================

find_runtime_pids()
{
python3 - "$SELF_PID" "$PARENT_PID" <<'PY'
import os
import sys

self_pid = int(sys.argv[1])
parent_pid = int(sys.argv[2])

# Exact executable/node basenames used by the NanoPC runtime.
exact_basenames = {
    # IMU
    "pelvis_imu_broadcaster"
  "pelvis_imu_supervisor",
    "pelvis_imu_virtual_fixture",

    # Layer 03
    "humanoid_state_aggregator",
    "humanoid_state_input_router",
    "humanoid_floating_base_estimator",
    "humanoid_odometry_publisher",
    "humanoid_odom_tf_publisher",
    "humanoid_pelvis_tf_publisher",
    "humanoid_pipeline_watchdog",
    "humanoid_state_to_joint_state",
    "robot_state_publisher",

    # Contact / fall
    "contact_state_builder_node",
    "fall_state_detector_node",

    # Safety
    "joint_limit_checker_node",
    "position_trajectory_safety_gate_node",

    # Motion
    "motion_library_server",
    "motion_action_executor",

    # ENCOS
    "encos_driver_node",
    "encos_vcan_23_command_following_sim.py",
    "encos_vcan_23_safe_pose_sim.py",
    "encos_vcan_23_sim.py",
    "encos_vcan_sim.py",

    # ros2_control
    "ros2_control_node",
    "spawner",
}

# Specific launch/run markers belonging to this NanoPC stack.
#
# This catches ros2 launch parent processes whose executable
# basename is only python3/ros2.
exact_markers = {
    "asimov_complete_layer03_pipeline.launch.py",
    "contact_state_builder.launch.py",
    "position_trajectory_safety_gate.launch.py",
    "encos_nanopc_full23_vcan.launch.py",
    "encos_nanopc_full23_can.launch.py",
    "encos_nanopc_full23.launch.py",
    "encos_nanopc_virtual_23j.launch.py",
    "real_gx5_25.launch.py",
}

# Additional uniquely-owned command combinations.
required_pairs = [
    ("ros2", "humanoid_imu", "pelvis_imu_broadcaster"),
    ("ros2", "humanoid_fall_detection", "fall_state_detector_node"),
    ("ros2", "humanoid_safety", "joint_limit_checker_node"),
    ("ros2", "humanoid_motion_library", "motion_library_server"),
    ("ros2", "humanoid_motion_library", "motion_action_executor"),
]

matches = []

for entry in os.listdir("/proc"):
    if not entry.isdigit():
        continue

    pid = int(entry)

    if pid in {self_pid, parent_pid}:
        continue

    try:
        raw = open(
            f"/proc/{pid}/cmdline",
            "rb"
        ).read()
    except (FileNotFoundError, PermissionError, ProcessLookupError):
        continue

    if not raw:
        continue

    args = [
        item.decode(errors="replace")
        for item in raw.split(b"\0")
        if item
    ]

    if not args:
        continue

    basenames = {
        os.path.basename(arg)
        for arg in args
    }

    matched = bool(
        basenames & exact_basenames
    )

    if not matched:
        for marker in exact_markers:
            if marker in args or marker in basenames:
                matched = True
                break

    if not matched:
        for pair in required_pairs:
            if all(
                any(
                    token == arg or token == os.path.basename(arg)
                    for arg in args
                )
                for token in pair
            ):
                matched = True
                break

    if matched:
        matches.append(pid)

for pid in sorted(set(matches)):
    print(pid)
PY
}


# ============================================================
# Helper:
# show command for one exact PID
# ============================================================

show_pid()
{
    PID="$1"

    if [ -r "/proc/$PID/cmdline" ]
    then
        CMD="$(
            tr '\0' ' ' \
            < "/proc/$PID/cmdline"
        )"

        echo "PID=$PID"
        echo "  $CMD"
    fi
}


# ============================================================
# Helper:
# signal exact PIDs
# ============================================================

signal_runtime_pids()
{
    SIGNAL_NAME="$1"

    mapfile -t PIDS < <(
        find_runtime_pids
    )

    if [ "${#PIDS[@]}" -eq 0 ]
    then
        echo "No matching runtime PIDs."
        return
    fi

    for PID in "${PIDS[@]}"
    do
        if [ "$PID" = "$SELF_PID" ] || \
           [ "$PID" = "$PARENT_PID" ]
        then
            echo "REFUSING protected PID=$PID"
            continue
        fi

        if kill -0 "$PID" 2>/dev/null
        then
            echo "Sending SIG${SIGNAL_NAME} to exact PID=$PID"
            show_pid "$PID"

            kill "-$SIGNAL_NAME" "$PID" \
                2>/dev/null || true
        fi
    done
}


# ============================================================
# 01. Inventory
# ============================================================

echo
echo "===== 01. REMAINING NANOPC RUNTIME PROCESSES ====="

mapfile -t INITIAL_PIDS < <(
    find_runtime_pids
)

if [ "${#INITIAL_PIDS[@]}" -eq 0 ]
then
    echo "No remaining NanoPC runtime processes found."
else
    echo "Found ${#INITIAL_PIDS[@]} process(es):"

    for PID in "${INITIAL_PIDS[@]}"
    do
        show_pid "$PID"
    done
fi


# ============================================================
# 02. SIGINT
# ============================================================

echo
echo "===== 02. SEND SIGINT ====="

signal_runtime_pids INT

sleep 3


# ============================================================
# 03. SIGTERM
# ============================================================

echo
echo "===== 03. SEND SIGTERM TO REMAINING PROCESSES ====="

signal_runtime_pids TERM

sleep 3


# ============================================================
# 04. SIGKILL fallback
# ============================================================

echo
echo "===== 04. FORCE STOP EXACT REMAINING PIDS IF REQUIRED ====="

mapfile -t KILL_PIDS < <(
    find_runtime_pids
)

if [ "${#KILL_PIDS[@]}" -eq 0 ]
then
    echo "No force-stop required."
else
    for PID in "${KILL_PIDS[@]}"
    do
        if [ "$PID" = "$SELF_PID" ] || \
           [ "$PID" = "$PARENT_PID" ]
        then
            echo "REFUSING protected PID=$PID"
            continue
        fi

        if kill -0 "$PID" 2>/dev/null
        then
            echo "SIGKILL exact PID=$PID"
            show_pid "$PID"

            kill -KILL "$PID" \
                2>/dev/null || true
        fi
    done
fi

sleep 2


# ============================================================
# 05. Final Linux-process check
# ============================================================

echo
echo "===== 05. FINAL PROCESS CHECK ====="

mapfile -t FINAL_PIDS < <(
    find_runtime_pids
)

PROCESS_PASS=false

if [ "${#FINAL_PIDS[@]}" -eq 0 ]
then
    PROCESS_PASS=true

    echo
    echo "PASS:"
    echo "No NanoPC runtime Linux processes remain."
else
    echo
    echo "FAIL:"
    echo "NanoPC runtime processes still remain."

    for PID in "${FINAL_PIDS[@]}"
    do
        show_pid "$PID"
    done
fi


# ============================================================
# 06. Refresh ROS graph
# ============================================================

echo
echo "===== 06. REFRESH ROS GRAPH ====="

if command -v ros2 >/dev/null 2>&1
then
    ros2 daemon stop \
        >/dev/null 2>&1 || true

    sleep 1

    ros2 daemon start \
        >/dev/null 2>&1 || true

    sleep 2
else
    echo "ros2 command not available."
fi


# ============================================================
# 07. Remaining ROS nodes
# ============================================================

echo
echo "===== 07. REMAINING ROS NODES ====="

if command -v ros2 >/dev/null 2>&1
then
    ros2 node list 2>/dev/null | sort
else
    echo "ros2 unavailable"
fi


# ============================================================
# 08. NanoPC node filter
# ============================================================

echo
echo "===== 08. NANOPC NODE FILTER ====="

NODE_PATTERN='pelvis_imu|humanoid_state_|humanoid_floating|humanoid_odometry|humanoid_odom_tf|humanoid_pelvis_tf|humanoid_pipeline|contact_state|fall_state|joint_limit|position_trajectory_safety|motion_library|motion_action|controller_manager|position_trajectory_controller|encos|asimov_robot_state_publisher'

REMAINING_NODES="$(
    ros2 node list 2>/dev/null | \
    grep -E "$NODE_PATTERN" || true
)"

if [ -z "$REMAINING_NODES" ]
then
    echo "nanopc_runtime_ros_nodes=NONE"
else
    echo "$REMAINING_NODES"
fi


# ============================================================
# 09. Controller manager
# ============================================================

echo
echo "===== 09. CONTROLLER MANAGER CHECK ====="

if ros2 node list 2>/dev/null | \
   grep -qx '/controller_manager'
then
    echo "controller_manager=PRESENT"
else
    echo "controller_manager=ABSENT"
fi


# ============================================================
# 10. ENCOS calibration bridge
# ============================================================

echo
echo "===== 10. ENCOS CALIBRATION BRIDGE CHECK ====="

ros2 node list 2>/dev/null | \
grep -Ei \
'encos.*calib|calib.*encos' || \
echo "encos_calibration_bridge=NONE"


# ============================================================
# 11. VCAN
# ============================================================

echo
echo "===== 11. VCAN INTERFACES ====="

ip -brief link show type vcan \
    2>/dev/null || \
echo "vcan_interfaces=NONE"


# ============================================================
# 12. Final result
# ============================================================

echo
echo "============================================================"

if [ "$PROCESS_PASS" = "true" ] && \
   [ -z "$REMAINING_NODES" ]
then
    echo " NanoPC runtime cleanup: PASS"
else
    echo " NanoPC runtime cleanup: CHECK REQUIRED"
fi

echo
echo " vcan0/vcan1 may remain."
echo " They are network interfaces, not ROS processes."
echo
echo " Parent shell PID $PARENT_PID was never targeted."
echo " Cleanup script PID $SELF_PID was never targeted."
echo "============================================================"
