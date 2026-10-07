#!/usr/bin/env bash

# ============================================================
# HUMANOID ROBOT — JETSON LOCAL COMPLETE CLEANUP
#
# Stops local ROS / Gazebo processes belonging to the
# Humanoid Robot Jetson/Gazebo runtime.
#
# Strategy:
#
#   1. Stop recorded process groups if available.
#   2. Discover remaining LOCAL Jetson/Gazebo processes.
#   3. Send SIGINT to exact PIDs.
#   4. Send SIGTERM only to survivors.
#   5. Send SIGKILL only to final survivors.
#   6. Refresh ROS discovery.
#
# NO pkill
# NO killall
# NO broad process kill
# Does NOT target this terminal or its parent shell.
# ============================================================


export HOME=/home/member1

ROOT="/home/member1/robot_project/humanoid_robot"
WS="$ROOT/ros2_ws"
RUNTIME="$ROOT/dashboard/runtime"

mkdir -p "$RUNTIME"


# ============================================================
# ROS ENVIRONMENT
# ============================================================

source /opt/ros/humble/setup.bash

if [ -f "$WS/install/setup.bash" ]; then
    source "$WS/install/setup.bash"
fi

export ROS_DOMAIN_ID=20
export ROS_LOCALHOST_ONLY=0
export RMW_IMPLEMENTATION=rmw_fastrtps_cpp


SELF_PID="$$"
PARENT_PID="$PPID"

PID_FILE="/tmp/humanoid_jetson_clean_${SELF_PID}.txt"


echo
echo "============================================================"
echo " JETSON LOCAL ROS CLEANUP"
echo "============================================================"

echo
echo "Self PID   : $SELF_PID"
echo "Parent PID : $PARENT_PID"


# ============================================================
# 01. ROS GRAPH BEFORE CLEANUP
# ============================================================

echo
echo "===== 01. ROS NODES BEFORE CLEANUP ====="

ros2 node list \
    2>/dev/null \
    | sort \
    || true


# ============================================================
# 02. STOP RECORDED PROCESS GROUP
# ============================================================

echo
echo "===== 02. RECORDED PROCESS GROUPS ====="


stop_group()
{
    NAME="$1"
    FILE="$2"
    EXPECT="$3"

    if [ ! -f "$FILE" ]; then
        return
    fi

    PGID="$(
        cat "$FILE" \
        2>/dev/null
    )"

    if ! echo "$PGID" \
        | grep -Eq '^[0-9]+$'
    then

        echo "[WARN] $NAME invalid PGID file"

        rm -f "$FILE"

        return
    fi


    MEMBERS="$(
        ps -eo pid=,pgid= \
        | awk -v pg="$PGID" '
            $2 == pg {
                print $1
            }
        '
    )"


    if [ -z "$MEMBERS" ]; then

        echo "[INFO] $NAME already stopped"

        rm -f "$FILE"

        return
    fi


    # A stale file can name a PGID that has since been reused by an
    # unrelated process group. Signal the group only when one of its
    # members is still the recorded Jetson component.
    if ! ps -o args= -p "$(echo $MEMBERS | tr ' ' ',')" 2>/dev/null \
        | grep -Fq -- "$EXPECT"
    then
        echo "[WARN] $NAME PGID=$PGID no longer belongs to this runtime; not stopped"

        rm -f "$FILE"

        return
    fi


    echo "[STOP GROUP] $NAME"
    echo "             PGID=$PGID"


    kill -INT \
        "-$PGID" \
        2>/dev/null \
        || true


    sleep 2


    MEMBERS="$(
        ps -eo pid=,pgid= \
        | awk -v pg="$PGID" '
            $2 == pg {
                print $1
            }
        '
    )"


    if [ -n "$MEMBERS" ]; then

        echo "[TERM GROUP] $NAME"

        kill -TERM \
            "-$PGID" \
            2>/dev/null \
            || true

        sleep 2

    fi


    MEMBERS="$(
        ps -eo pid=,pgid= \
        | awk -v pg="$PGID" '
            $2 == pg {
                print $1
            }
        '
    )"


    if [ -n "$MEMBERS" ]; then

        echo "[KILL GROUP] $NAME"

        kill -KILL \
            "-$PGID" \
            2>/dev/null \
            || true

        sleep 1

    fi


    rm -f "$FILE"
}


stop_group \
    "Microphone System" \
    "$RUNTIME/microphone_system.pgid" \
    "microphone_system.launch.py"

stop_group \
    "Perception Runtime Manager" \
    "$RUNTIME/perception_runtime_manager.pgid" \
    "perception_runtime_manager_node"


stop_group \
    "Perception Fusion" \
    "$RUNTIME/perception_fusion_node.pgid" \
    "perception_fusion_node"

stop_group \
    "YOLO Segmentation" \
    "$RUNTIME/yolo_segmentation_node.pgid" \
    "yolo_segmentation_node"

stop_group \
    "Object Detection" \
    "$RUNTIME/object_detection_node.pgid" \
    "object_detection_node"

stop_group \
    "RTAB-Map" \
    "$RUNTIME/rtabmap_rgbd.pgid" \
    "gazebo_rgbd_slam.launch.py"

stop_group \
    "Virtual Jetson Compute" \
    "$RUNTIME/virtual_jetson_compute.pgid" \
    "layer02_69_virtual_jetson_compute.launch.py"

stop_group \
    "Gazebo" \
    "$RUNTIME/jetson_gazebo.pgid" \
    "humanoid_mobile_base_world.launch.py"


# ============================================================
# 03. DISCOVER REMAINING LOCAL PROCESSES
#
# Python is used here only to enumerate exact local PIDs.
# ============================================================

echo
echo "===== 03. DISCOVER REMAINING LOCAL JETSON/GAZEBO PROCESSES ====="


python3 - \
    "$ROOT" \
    "$SELF_PID" \
    "$PARENT_PID" \
    "$PID_FILE" \
<<'PY'

import os
import sys

root = sys.argv[1]
self_pid = int(sys.argv[2])
parent_pid = int(sys.argv[3])
output_file = sys.argv[4]


#
# Processes explicitly associated with the Jetson/Gazebo
# runtime.
#
# Patterns must not match the NanoPC runtime or the WinDevPC
# dashboard, which can run on the same machine. In particular,
# never match on the project root path or on generic names such
# as "gazebo" or "robot_state_publisher".
#
patterns = [

    #
    # Perception.
    #
    "object_detection_node",
    "yolo_segmentation_node",
    "perception_fusion_node",

    #
    # Gazebo.
    #
    "humanoid_mobile_base_world.launch.py",
    "gzserver",
    "gzclient",
    "gazebo_ros_2d_lidar",
    "gazebo_ros_diff_drive",
    "gazebo_ros_imu_sensor",
    "rgbd_camera_controller",

    #
    # Gazebo robot support. Gazebo's robot_state_publisher is
    # matched by its exact node name in exact_args below.
    #
    "spawn_humanoid_mobile_base",
    "spawn_entity.py",

    #
    # Virtual Jetson telemetry.
    #
    "layer02_69_virtual_jetson_compute.launch.py",
    "dashboard_virtual_jetson_compute_fixture",

    #
    # Microphone system. Matched by launch file and full executable
    # path, so the WinDevPC dashboard_microphone_snapshot_bridge is
    # never matched. parec is not matched: pc_microphone_node stops
    # and reaps its own parec child.
    #
    "microphone_system.launch.py",
    "lib/humanoid_microphone/pc_microphone_node",
    "lib/humanoid_microphone/audio_source_selector",
]


#
# Whole command-line arguments that must match exactly.
#
# The NanoPC and MuJoCo runtimes run their own
# robot_state_publisher under other node names.
#
exact_args = {
    "__node:=robot_state_publisher",
}


#
# Never target the current cleanup shell or its parent.
#
protected = {
    self_pid,
    parent_pid,
}


#
# Also protect every ancestor of this cleanup process.
#
pid = self_pid

while pid > 1:

    protected.add(pid)

    try:

        with open(
            f"/proc/{pid}/stat",
            "r",
            encoding="utf-8",
        ) as f:

            stat = f.read().split()

        pid = int(stat[3])

    except Exception:

        break


matches = []


for item in os.listdir("/proc"):

    if not item.isdigit():
        continue

    pid = int(item)

    if pid in protected:
        continue


    try:

        raw = open(
            f"/proc/{pid}/cmdline",
            "rb",
        ).read()

        args = (
            raw
            .decode(
                "utf-8",
                errors="replace",
            )
            .split("\0")
        )

        cmd = (
            raw
            .replace(b"\0", b" ")
            .decode(
                "utf-8",
                errors="replace",
            )
            .strip()
        )

        if not cmd:
            continue


        with open(
            f"/proc/{pid}/stat",
            "r",
            encoding="utf-8",
        ) as f:

            stat = f.read().split()

        ppid = int(stat[3])
        pgid = os.getpgid(pid)


    except Exception:

        continue


    if any(
        pattern in cmd
        for pattern in patterns
    ) or exact_args.intersection(args):

        matches.append(
            (
                pid,
                ppid,
                pgid,
                cmd,
            )
        )


#
# Kill children before parents.
#
matches.sort(
    key=lambda row: row[0],
    reverse=True,
)


with open(
    output_file,
    "w",
    encoding="utf-8",
) as f:

    for pid, ppid, pgid, cmd in matches:

        f.write(
            f"{pid}|{ppid}|{pgid}|{cmd}\n"
        )


print(
    f"LOCAL_MATCH_COUNT={len(matches)}"
)

for pid, ppid, pgid, cmd in matches:

    print()
    print(f"PID ={pid}")
    print(f"PPID={ppid}")
    print(f"PGID={pgid}")
    print(f"CMD ={cmd}")

PY


# ============================================================
# Helper to extract PID field
# ============================================================

get_pid()
{
    LINE="$1"

    printf '%s\n' "$LINE" \
        | cut -d'|' -f1
}


# ============================================================
# 04. SIGINT EXACT PIDS
# ============================================================

echo
echo "===== 04. SIGINT LOCAL PROCESSES ====="


if [ -s "$PID_FILE" ]; then

    while IFS= read -r LINE
    do

        PID="$(get_pid "$LINE")"

        if ! echo "$PID" \
            | grep -Eq '^[0-9]+$'
        then
            continue
        fi


        if [ "$PID" = "$SELF_PID" ]; then
            continue
        fi


        if [ "$PID" = "$PARENT_PID" ]; then
            continue
        fi


        if kill -0 "$PID" 2>/dev/null; then

            echo "[SIGINT] PID=$PID"

            kill -INT \
                "$PID" \
                2>/dev/null \
                || true

        fi

    done < "$PID_FILE"

else

    echo "INFO: no remaining local matching processes"

fi


sleep 4


# ============================================================
# 05. SIGTERM SURVIVORS
# ============================================================

echo
echo "===== 05. SIGTERM SURVIVORS ====="


if [ -s "$PID_FILE" ]; then

    while IFS= read -r LINE
    do

        PID="$(get_pid "$LINE")"

        if ! echo "$PID" \
            | grep -Eq '^[0-9]+$'
        then
            continue
        fi


        if [ "$PID" = "$SELF_PID" ] || \
           [ "$PID" = "$PARENT_PID" ]
        then
            continue
        fi


        if kill -0 "$PID" 2>/dev/null; then

            echo "[SIGTERM] PID=$PID"

            kill -TERM \
                "$PID" \
                2>/dev/null \
                || true

        fi

    done < "$PID_FILE"

fi


sleep 3


# ============================================================
# 06. SIGKILL FINAL SURVIVORS
# ============================================================

echo
echo "===== 06. SIGKILL FINAL SURVIVORS ====="


if [ -s "$PID_FILE" ]; then

    while IFS= read -r LINE
    do

        PID="$(get_pid "$LINE")"

        if ! echo "$PID" \
            | grep -Eq '^[0-9]+$'
        then
            continue
        fi


        if [ "$PID" = "$SELF_PID" ] || \
           [ "$PID" = "$PARENT_PID" ]
        then
            continue
        fi


        if kill -0 "$PID" 2>/dev/null; then

            echo "[SIGKILL] PID=$PID"

            kill -KILL \
                "$PID" \
                2>/dev/null \
                || true

        fi

    done < "$PID_FILE"

fi


rm -f "$PID_FILE"


sleep 3


# ============================================================
# 07. REMOVE OLD RUNTIME FILES
# ============================================================

echo
echo "===== 07. REMOVE RUNTIME OWNERSHIP FILES ====="


rm -f \
    "$RUNTIME/jetson_gazebo.pgid" \
    "$RUNTIME/object_detection_node.pgid" \
    "$RUNTIME/yolo_segmentation_node.pgid" \
    "$RUNTIME/perception_fusion_node.pgid" \
    "$RUNTIME/rtabmap_rgbd.pgid" \
    "$RUNTIME/virtual_jetson_compute.pgid" \
    "$RUNTIME/microphone_system.pgid" \
    "$RUNTIME/jetson_gazebo.pid" \
    "$RUNTIME/object_detection_node.pid" \
    "$RUNTIME/yolo_segmentation_node.pid" \
    "$RUNTIME/perception_fusion_node.pid" \
    "$RUNTIME/virtual_jetson_compute.pid"


echo "PASS: runtime files removed"


# ============================================================
# 08. REFRESH ROS DISCOVERY
# ============================================================

echo
echo "===== 08. REFRESH ROS DISCOVERY ====="


ros2 daemon stop \
    >/dev/null 2>&1 \
    || true


sleep 2


ros2 daemon start \
    >/dev/null 2>&1 \
    || true


sleep 4


# ============================================================
# 09. ROS GRAPH AFTER CLEANUP
# ============================================================

echo
echo "===== 09. ROS NODES AFTER CLEANUP ====="


NODES="$(
    ros2 node list \
        2>/dev/null \
        | sort
)"


if [ -z "$NODES" ]; then

    echo
    echo "PASS: ros2 node list is empty"

else

    echo "$NODES"

    echo
    echo "WARN:"
    echo "  Nodes remain visible."
    echo "  They may be remote ROS_DOMAIN_ID=20 nodes or"
    echo "  local processes not matching the Jetson/Gazebo"
    echo "  runtime patterns."

fi


echo
echo "============================================================"
echo " JETSON CLEAN COMPLETE"
echo "============================================================"
echo
echo "No pkill."
echo "No killall."
echo "Current terminal protected."
echo "Parent terminal protected."
echo "============================================================"

