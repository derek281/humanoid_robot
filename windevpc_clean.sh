#!/usr/bin/env bash

# ============================================================
# HUMANOID ROBOT — WINDEVPC CLEANUP
#
# Stops ONLY process groups created by windevpc.sh.
#
# NO pkill
# NO killall
# NO broad process matching
# Does not stop Jetson or NanoPC processes.
# ============================================================


export HOME=/home/member1

ROOT="/home/member1/robot_project/humanoid_robot"
WS="$ROOT/ros2_ws"
RUNTIME="$ROOT/dashboard/runtime"

source /opt/ros/humble/setup.bash

if [ -f "$WS/install/setup.bash" ]; then
    source "$WS/install/setup.bash"
fi

export ROS_DOMAIN_ID=20
export ROS_LOCALHOST_ONLY=0
export RMW_IMPLEMENTATION=rmw_fastrtps_cpp


echo
echo "============================================================"
echo " WINDEVPC CLEANUP"
echo "============================================================"


# ============================================================
# STOP ONE EXACT RECORDED PROCESS GROUP
# ============================================================

stop_group()
{
    NAME="$1"
    FILE="$2"

    echo
    echo "------------------------------------------------------------"
    echo "$NAME"
    echo "------------------------------------------------------------"


    if [ ! -f "$FILE" ]; then

        echo "[SKIP] no PGID file"
        return

    fi


    PGID="$(
        cat "$FILE" \
        2>/dev/null
    )"


    if ! echo "$PGID" \
        | grep -Eq '^[0-9]+$'
    then

        echo "[WARN] invalid PGID: $PGID"

        rm -f "$FILE"

        return

    fi


    MEMBERS="$(
        ps -eo pid=,pgid=,stat=,args= \
        | awk -v pg="$PGID" '
            $2 == pg {
                print
            }
        '
    )"


    if [ -z "$MEMBERS" ]; then

        echo "[INFO] already stopped"
        echo "       PGID=$PGID"

        rm -f "$FILE"

        return

    fi


    echo "PGID=$PGID"

    echo
    echo "Members:"
    echo "$MEMBERS"


    # --------------------------------------------------------
    # Graceful shutdown
    # --------------------------------------------------------

    echo
    echo "[STOP] SIGINT"

    kill -INT \
        "-$PGID" \
        2>/dev/null \
        || true


    for N in $(seq 1 8)
    do

        MEMBERS="$(
            ps -eo pid=,pgid= \
            | awk -v pg="$PGID" '
                $2 == pg {
                    print
                }
            '
        )"

        if [ -z "$MEMBERS" ]; then
            break
        fi

        sleep 1

    done


    # --------------------------------------------------------
    # SIGTERM if necessary
    # --------------------------------------------------------

    MEMBERS="$(
        ps -eo pid=,pgid= \
        | awk -v pg="$PGID" '
            $2 == pg {
                print
            }
        '
    )"


    if [ -n "$MEMBERS" ]; then

        echo "[WARN] still alive -> SIGTERM"

        kill -TERM \
            "-$PGID" \
            2>/dev/null \
            || true

        sleep 2

    fi


    # --------------------------------------------------------
    # SIGKILL only to the same exact group if required
    # --------------------------------------------------------

    MEMBERS="$(
        ps -eo pid=,pgid= \
        | awk -v pg="$PGID" '
            $2 == pg {
                print
            }
        '
    )"


    if [ -n "$MEMBERS" ]; then

        echo "[WARN] still alive -> SIGKILL"

        kill -KILL \
            "-$PGID" \
            2>/dev/null \
            || true

        sleep 1

    fi


    MEMBERS="$(
        ps -eo pid=,pgid= \
        | awk -v pg="$PGID" '
            $2 == pg {
                print
            }
        '
    )"


    if [ -z "$MEMBERS" ]; then

        echo "[PASS] stopped"

        rm -f "$FILE"

    else

        echo "[FAIL] process group remains:"
        echo "$MEMBERS"

    fi
}


# ============================================================
# 01. FASTAPI FIRST
# ============================================================

stop_group \
    "FastAPI + React Dashboard" \
    "$RUNTIME/windevpc_dashboard.pgid"


# ============================================================
# 02. PERCEPTION BRIDGES
# ============================================================

stop_group \
    "Perception Fused Image Snapshot" \
    "$RUNTIME/dashboard_perception_debug_snapshot_bridge.pgid"

stop_group \
    "Perception Result Snapshot" \
    "$RUNTIME/dashboard_perception_snapshot_bridge.pgid"


# ============================================================
# 03. CAMERA / LIDAR BRIDGES
# ============================================================

stop_group \
    "RealSense RGB Snapshot" \
    "$RUNTIME/dashboard_realsense_rgb_snapshot.pgid"

stop_group \
    "RealSense Depth Snapshot" \
    "$RUNTIME/dashboard_realsense_depth_snapshot.pgid"

stop_group \
    "LiDAR Snapshot" \
    "$RUNTIME/dashboard_lidar_snapshot_bridge.pgid"


# ============================================================
# 04. SENSOR BRIDGES
# ============================================================

stop_group \
    "IMU Snapshot" \
    "$RUNTIME/dashboard_imu_snapshot_bridge.pgid"

stop_group \
    "Microphone Snapshot" \
    "$RUNTIME/dashboard_microphone_snapshot_bridge.pgid"

stop_group \
    "Speaker Snapshot" \
    "$RUNTIME/dashboard_speaker_snapshot_bridge.pgid"

stop_group \
    "BMS Snapshot" \
    "$RUNTIME/dashboard_bms_snapshot_bridge.pgid"


# ============================================================
# 05. COMPUTE BRIDGES
# ============================================================

stop_group \
    "NanoPC Compute Snapshot" \
    "$RUNTIME/dashboard_nanopc_compute_snapshot_bridge.pgid"

stop_group \
    "Jetson Compute Snapshot" \
    "$RUNTIME/dashboard_jetson_compute_snapshot_bridge.pgid"


# ============================================================
# 06. ENCOS OBSERVER
# ============================================================

stop_group \
    "ENCOS Decoded State Observer" \
    "$RUNTIME/dashboard_encos_decoded_state_observer.pgid"


# ============================================================
# REMOVE OLD LEGACY PID FILES
# ============================================================

rm -f \
    "$RUNTIME/windevpc_dashboard.pid" \
    "$RUNTIME/dashboard_realsense_rgb_snapshot.pid" \
    "$RUNTIME/dashboard_realsense_depth_snapshot.pid" \
    "$RUNTIME/dashboard_lidar_snapshot_bridge.pid" \
    "$RUNTIME/dashboard_perception_snapshot_bridge.pid" \
    "$RUNTIME/dashboard_perception_debug_snapshot_bridge.pid" \
    "$RUNTIME/dashboard_imu_snapshot_bridge.pid" \
    "$RUNTIME/dashboard_microphone_snapshot_bridge.pid" \
    "$RUNTIME/dashboard_speaker_snapshot_bridge.pid" \
    "$RUNTIME/dashboard_bms_snapshot_bridge.pid" \
    "$RUNTIME/dashboard_nanopc_compute_snapshot_bridge.pid" \
    "$RUNTIME/dashboard_jetson_compute_snapshot_bridge.pid" \
    "$RUNTIME/dashboard_encos_decoded_state_observer.pid"


echo
echo "============================================================"
echo " WINDEVPC CLEANUP COMPLETE"
echo "============================================================"
echo
echo "Only windevpc.sh-owned local process groups were targeted."
echo
echo "Jetson processes were NOT targeted."
echo "NanoPC processes were NOT targeted."
echo
echo "No pkill."
echo "No killall."
echo "============================================================"

