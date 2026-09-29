#!/bin/bash


# ============================================================
# NANOPC COMPUTE MONITOR CLEANUP
# ============================================================

echo
echo "===== NANOPC COMPUTE MONITOR CLEANUP ====="

NANOPC_COMPUTE_PGID_FILE="/tmp/humanoid_nanopc_compute_monitor.pgid"

if [ -f "$NANOPC_COMPUTE_PGID_FILE" ]
then
    NANOPC_COMPUTE_PGID="$(
        cat \
          "$NANOPC_COMPUTE_PGID_FILE" \
          2>/dev/null
    )"

    case "$NANOPC_COMPUTE_PGID" in
        ''|*[!0-9]*)
            echo "NanoPC compute PGID file invalid"
            ;;

        *)
            if kill -0 \
              -- "-$NANOPC_COMPUTE_PGID" \
              2>/dev/null
            then
                echo \
                  "Stopping NanoPC compute process group PGID=$NANOPC_COMPUTE_PGID"

                kill -TERM \
                  -- "-$NANOPC_COMPUTE_PGID" \
                  2>/dev/null \
                  || true

                for ATTEMPT in 1 2 3 4 5
                do
                    if ! kill -0 \
                      -- "-$NANOPC_COMPUTE_PGID" \
                      2>/dev/null
                    then
                        break
                    fi

                    sleep 1
                done

                if kill -0 \
                  -- "-$NANOPC_COMPUTE_PGID" \
                  2>/dev/null
                then
                    echo \
                      "Force stopping NanoPC compute PGID=$NANOPC_COMPUTE_PGID"

                    kill -KILL \
                      -- "-$NANOPC_COMPUTE_PGID" \
                      2>/dev/null \
                      || true
                fi
            else
                echo \
                  "NanoPC compute process group already stopped"
            fi
            ;;
    esac

    rm -f \
      "$NANOPC_COMPUTE_PGID_FILE"
else
    echo "NanoPC compute PGID file not present"
fi

rm -f \
  /tmp/humanoid_nanopc_compute_monitor.log



# ============================================================
# NanoPC T6 runtime cleanup
#
# Safe rules:
# - no pkill
# - no killall
# - no broad process-name termination
# - discover only known NanoPC runtime processes
# - convert matched PIDs to exact process groups
# - never signal this cleanup shell or its parent shell
# ============================================================

SELF_PID=$$
PARENT_PID=$PPID
SELF_PGID="$(ps -o pgid= -p "$SELF_PID" 2>/dev/null | tr -d ' ')"
PARENT_PGID="$(ps -o pgid= -p "$PARENT_PID" 2>/dev/null | tr -d ' ')"

export ROS_DOMAIN_ID="${ROS_DOMAIN_ID:-20}"
export ROS_LOCALHOST_ONLY="${ROS_LOCALHOST_ONLY:-0}"

echo
echo "============================================================"
echo " NanoPC T6 RUNTIME CLEANUP"
echo " Stop remaining processes after NanoPC runtime"
echo "============================================================"
echo
echo "Cleanup script PID  : $SELF_PID"
echo "Cleanup script PGID : $SELF_PGID"
echo "Parent shell PID     : $PARENT_PID"
echo "Parent shell PGID    : $PARENT_PGID"

# ============================================================
# Find exact NanoPC runtime PIDs
# ============================================================

find_runtime_pids()
{
python3 - "$SELF_PID" "$PARENT_PID" <<'PY'
import os
import sys

self_pid = int(sys.argv[1])
parent_pid = int(sys.argv[2])

exact_basenames = {
    # Dashboard observer
    "dashboard_encos_decoded_state_observer",

    # IMU
    "microstrain_inertial_driver_node",
    "pelvis_imu_broadcaster",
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

    # Physical BMS / power monitor
    "bms_driver",
    "bms_supervisor",
    "power_monitor_node",

    # NanoPC compute monitor
    "nanopc_compute_monitor",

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

exact_markers = {
    "asimov_complete_layer03_pipeline.launch.py",
    "contact_state_builder.launch.py",
    "position_trajectory_safety_gate.launch.py",
    "encos_nanopc_full23_vcan.launch.py",
    "encos_nanopc_full23_can.launch.py",
    "encos_nanopc_full23.launch.py",
    "encos_nanopc_virtual_23j.launch.py",
    "real_gx5_25.launch.py",

    # NanoPC compute monitor
    "nanopc_t6_compute.launch.py",

    # Dashboard ENCOS observer ROS node remap
    "__node:=dashboard_encos_decoded_state_observer",
}

required_pairs = [
    ("ros2", "humanoid_imu", "pelvis_imu_broadcaster"),
    ("ros2", "humanoid_fall_detection", "fall_state_detector_node"),
    ("ros2", "humanoid_safety", "joint_limit_checker_node"),

    # Physical BMS / power monitor
    ("ros2", "humanoid_bms", "bms_driver"),
    ("ros2", "humanoid_bms", "bms_supervisor"),
    ("ros2", "humanoid_power_monitor", "power_monitor_node"),

    # NanoPC compute monitor
    ("ros2", "humanoid_compute", "nanopc_t6_compute.launch.py"),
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
        raw = open(f"/proc/{pid}/cmdline", "rb").read()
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

    basenames = {os.path.basename(arg) for arg in args}

    matched = bool(basenames & exact_basenames)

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
# Convert exact matched PIDs to exact PGIDs
# ============================================================

find_runtime_pgids()
{
    mapfile -t MATCHED_PIDS < <(
        find_runtime_pids
    )

    for PID in "${MATCHED_PIDS[@]}"
    do
        PGID="$(ps -o pgid= -p "$PID" 2>/dev/null | tr -d ' ')"

        if [ -n "$PGID" ]
        then
            echo "$PGID"
        fi
    done | sort -u
}

show_pid()
{
    PID="$1"

    if [ -r "/proc/$PID/cmdline" ]
    then
        CMD="$(tr '\0' ' ' < "/proc/$PID/cmdline")"
        echo "PID=$PID"
        echo "  $CMD"
    fi
}

show_pgid()
{
    PGID="$1"

    ps -eo pid=,ppid=,pgid=,args= | \
    awk -v pg="$PGID" '$3 == pg {print}'
}

signal_runtime_pgids()
{
    SIGNAL_NAME="$1"

    mapfile -t PGIDS < <(
        find_runtime_pgids
    )

    if [ "${#PGIDS[@]}" -eq 0 ]
    then
        echo "No matching runtime process groups."
        return
    fi

    for PGID in "${PGIDS[@]}"
    do
        if [ -z "$PGID" ]
        then
            continue
        fi

        if [ "$PGID" = "$SELF_PGID" ] || \
           [ "$PGID" = "$PARENT_PGID" ]
        then
            echo "REFUSING protected PGID=$PGID"
            continue
        fi

        if kill -0 -- "-$PGID" 2>/dev/null
        then
            echo "Sending SIG${SIGNAL_NAME} to exact runtime PGID=$PGID"
            show_pgid "$PGID"

            kill "-$SIGNAL_NAME" -- "-$PGID" \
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
# 02. SIGINT to exact runtime PGIDs
# ============================================================

echo
echo "===== 02. SEND SIGINT TO RUNTIME PROCESS GROUPS ====="

signal_runtime_pgids INT
sleep 3

# ============================================================
# 03. SIGTERM to remaining runtime PGIDs
# ============================================================

echo
echo "===== 03. SEND SIGTERM TO REMAINING PROCESS GROUPS ====="

signal_runtime_pgids TERM
sleep 5

# ============================================================
# 04. SIGKILL fallback for exact surviving runtime PGIDs
# ============================================================

echo
echo "===== 04. FORCE STOP EXACT REMAINING PROCESS GROUPS IF REQUIRED ====="

mapfile -t KILL_PGIDS < <(
    find_runtime_pgids
)

if [ "${#KILL_PGIDS[@]}" -eq 0 ]
then
    echo "No force-stop required."
else
    for PGID in "${KILL_PGIDS[@]}"
    do
        if [ -z "$PGID" ]
        then
            continue
        fi

        if [ "$PGID" = "$SELF_PGID" ] || \
           [ "$PGID" = "$PARENT_PGID" ]
        then
            echo "REFUSING protected PGID=$PGID"
            continue
        fi

        if kill -0 -- "-$PGID" 2>/dev/null
        then
            echo "SIGKILL exact runtime PGID=$PGID"
            show_pgid "$PGID"

            kill -KILL -- "-$PGID" \
                2>/dev/null || true
        fi
    done
fi

sleep 2

# ============================================================
# 05. Final Linux process check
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
    ros2 daemon stop >/dev/null 2>&1 || true
    sleep 2
    ros2 daemon start >/dev/null 2>&1 || true
    sleep 3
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

NODE_PATTERN='dashboard_encos_decoded_state_observer|pelvis_imu|humanoid_state_|humanoid_floating|humanoid_odometry|humanoid_odom_tf|humanoid_pelvis_tf|humanoid_pipeline|contact_state|fall_state|joint_limit|position_trajectory_safety|motion_library|motion_action|controller_manager|position_trajectory_controller|encos|asimov_robot_state_publisher|bms_driver|bms_supervisor|power_monitor|nanopc_compute_monitor'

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

if ros2 node list 2>/dev/null | grep -qx '/controller_manager'
then
    echo "controller_manager=PRESENT"
else
    echo "controller_manager=ABSENT"
fi

# ============================================================
# 10. Dashboard observer
# ============================================================

echo
echo "===== 10. DASHBOARD ENCOS OBSERVER CHECK ====="

if ros2 node list 2>/dev/null | grep -qx '/dashboard_encos_decoded_state_observer'
then
    echo "dashboard_encos_decoded_state_observer=PRESENT"
else
    echo "dashboard_encos_decoded_state_observer=ABSENT"
fi

# ============================================================
# 11. ENCOS calibration bridge
# ============================================================

echo
echo "===== 11. ENCOS CALIBRATION BRIDGE CHECK ====="

ros2 node list 2>/dev/null | \
grep -Ei 'encos.*calib|calib.*encos' || \
echo "encos_calibration_bridge=NONE"

# ============================================================
# 12. VCAN
# ============================================================

echo
echo "===== 12. VCAN INTERFACES ====="

ip -brief link show type vcan \
    2>/dev/null || \
echo "vcan_interfaces=NONE"

# ============================================================
# 13. Final result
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
