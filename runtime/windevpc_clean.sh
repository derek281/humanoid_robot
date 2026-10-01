#!/bin/bash

source /opt/ros/humble/setup.bash

if [ -f /home/member1/robot_project/humanoid_robot/ros2_ws/install/setup.bash ]
then
    source /home/member1/robot_project/humanoid_robot/ros2_ws/install/setup.bash
fi

export ROS_DOMAIN_ID=20
export ROS_LOCALHOST_ONLY=0
export RMW_IMPLEMENTATION=rmw_fastrtps_cpp

echo
echo "============================================================"
echo " WINDEVPC IMMEDIATE CLEANUP"
echo " EXACT PID CLEANUP"
echo " NO SLEEP"
echo "============================================================"
echo


# ============================================================
# 00. PROTECT CURRENT TERMINAL
# ============================================================

CLEANUP_PID=$$
PARENT_PID=$PPID

echo "===== 00. PROTECTED PROCESSES ====="
echo "cleanup_pid=$CLEANUP_PID"
echo "parent_pid=$PARENT_PID"


# ============================================================
# FUNCTION
# ============================================================

stop_exact()
{
    PATTERN="$1"
    NAME="$2"

    PIDS="$(
        pgrep -f -- "$PATTERN" \
        2>/dev/null \
        || true
    )"

    if [ -z "$PIDS" ]
    then
        echo "PASS: $NAME already stopped"
        return
    fi

    for PID in $PIDS
    do

        if [ "$PID" = "$CLEANUP_PID" ]
        then
            echo "PROTECTED: cleanup PID=$PID"
            continue
        fi

        if [ "$PID" = "$PARENT_PID" ]
        then
            echo "PROTECTED: terminal PID=$PID"
            continue
        fi

        if ! kill -0 "$PID" 2>/dev/null
        then
            continue
        fi

        echo
        echo "STOP: $NAME"
        echo "PID=$PID"

        ps -o pid,ppid,pgid,sid,cmd \
            -p "$PID" \
            2>/dev/null \
            || true

        #
        # First request normal shutdown.
        #
        kill -INT "$PID" \
            2>/dev/null \
            || true

        #
        # No sleep.
        # If still present, terminate immediately.
        #
        if kill -0 "$PID" 2>/dev/null
        then
            kill -TERM "$PID" \
                2>/dev/null \
                || true
        fi

        #
        # Final immediate cleanup.
        #
        if kill -0 "$PID" 2>/dev/null
        then
            echo "FORCE: SIGKILL PID=$PID"

            kill -KILL "$PID" \
                2>/dev/null \
                || true
        fi

    done
}


echo
echo "============================================================"
echo " 01. FASTAPI BACKEND"
echo "============================================================"

stop_exact \
    'uvicorn app.main:app' \
    'WinDevPC FastAPI backend'


echo
echo "============================================================"
echo " 02. REALSENSE DASHBOARD BRIDGES"
echo "============================================================"

stop_exact \
    'dashboard_realsense_rgb_snapshot' \
    'RealSense RGB snapshot bridge'

stop_exact \
    'dashboard_realsense_depth_snapshot' \
    'RealSense depth snapshot bridge'


echo
echo "============================================================"
echo " 03. LIDAR DASHBOARD BRIDGE"
echo "============================================================"

stop_exact \
    'dashboard_lidar_snapshot_bridge' \
    'LiDAR snapshot bridge'


echo
echo "============================================================"
echo " 04. IMU DASHBOARD BRIDGE"
echo "============================================================"

stop_exact \
    'dashboard_imu_snapshot_bridge' \
    'IMU snapshot bridge'


echo
echo "============================================================"
echo " 05. MICROPHONE DASHBOARD BRIDGE"
echo "============================================================"

stop_exact \
    'dashboard_microphone_snapshot_bridge' \
    'Microphone snapshot bridge'


echo
echo "============================================================"
echo " 06. SPEAKER DASHBOARD BRIDGE"
echo "============================================================"

stop_exact \
    'dashboard_speaker_snapshot_bridge' \
    'Speaker snapshot bridge'


echo
echo "============================================================"
echo " 07. BMS DASHBOARD BRIDGE"
echo "============================================================"

stop_exact \
    'dashboard_bms_snapshot_bridge' \
    'BMS snapshot bridge'


echo
echo "============================================================"
echo " 08. PERCEPTION DASHBOARD BRIDGES"
echo "============================================================"

stop_exact \
    'dashboard_perception_snapshot_bridge' \
    'Perception snapshot bridge'

stop_exact \
    'dashboard_perception_debug_snapshot_bridge' \
    'Perception debug snapshot bridge'


echo
echo "============================================================"
echo " 09. COMPUTE DASHBOARD BRIDGES"
echo "============================================================"

stop_exact \
    'dashboard_nanopc_compute_snapshot_bridge' \
    'NanoPC compute snapshot bridge'

stop_exact \
    'dashboard_jetson_compute_snapshot_bridge' \
    'Jetson compute snapshot bridge'


echo
echo "============================================================"
echo " 10. ENCOS DASHBOARD OBSERVER"
echo "============================================================"

stop_exact \
    'dashboard_encos_decoded_state_observer' \
    'ENCOS decoded-state observer'


echo
echo "============================================================"
echo " 11. ROBOT STATE SNAPSHOT BRIDGE"
echo "============================================================"

stop_exact \
    'dashboard_robot_state_snapshot_bridge' \
    'Robot State snapshot bridge'


echo
echo "============================================================"
echo " 12. HTTP FORWARDERS"
echo "============================================================"

stop_exact \
    'dashboard_joint_state_http_forwarder' \
    'Joint-state HTTP forwarder'

stop_exact \
    'dashboard_position_trajectory_client' \
    'Position trajectory client'

stop_exact \
    'dashboard_position_action_state_http_forwarder' \
    'Position-action-state HTTP forwarder'


# ============================================================
# 12. REMOVE STALE WINDEVPC PID / PGID FILES
# ============================================================

echo
echo "============================================================"
echo " 13. REMOVE STALE OWNERSHIP FILES"
echo "============================================================"

if [ -d /home/member1/robot_project/humanoid_robot/dashboard/runtime ]
then

    find \
        /home/member1/robot_project/humanoid_robot/dashboard/runtime \
        -maxdepth 1 \
        -type f \
        \( \
            -name '*.pid' \
            -o \
            -name '*.pgid' \
        \) \
        -print \
        -delete \
        2>/dev/null

fi


if [ -d /tmp/humanoid_dashboard ]
then

    find \
        /tmp/humanoid_dashboard \
        -maxdepth 1 \
        -type f \
        \( \
            -name '*.pid' \
            -o \
            -name '*.pgid' \
        \) \
        -print \
        -delete \
        2>/dev/null

fi


# ============================================================
# 13. FINAL LOCAL PROCESS CHECK
# ============================================================

echo
echo "============================================================"
echo " 14. FINAL WINDEVPC PROCESS CHECK"
echo "============================================================"


check_process()
{
    PATTERN="$1"
    NAME="$2"

    RESULT="$(
        pgrep -af -- "$PATTERN" \
        2>/dev/null \
        || true
    )"

    if [ -z "$RESULT" ]
    then
        echo "PASS: $NAME stopped"
    else
        echo "WARNING: $NAME still exists"
        echo "$RESULT"
    fi
}


check_process \
    'uvicorn app.main:app' \
    'FastAPI backend'

check_process \
    'dashboard_realsense_rgb_snapshot' \
    'RealSense RGB bridge'

check_process \
    'dashboard_realsense_depth_snapshot' \
    'RealSense depth bridge'

check_process \
    'dashboard_lidar_snapshot_bridge' \
    'LiDAR bridge'

check_process \
    'dashboard_imu_snapshot_bridge' \
    'IMU bridge'

check_process \
    'dashboard_microphone_snapshot_bridge' \
    'Microphone bridge'

check_process \
    'dashboard_speaker_snapshot_bridge' \
    'Speaker bridge'

check_process \
    'dashboard_bms_snapshot_bridge' \
    'BMS bridge'

check_process \
    'dashboard_perception_snapshot_bridge' \
    'Perception bridge'

check_process \
    'dashboard_perception_debug_snapshot_bridge' \
    'Perception debug bridge'

check_process \
    'dashboard_nanopc_compute_snapshot_bridge' \
    'NanoPC compute bridge'

check_process \
    'dashboard_jetson_compute_snapshot_bridge' \
    'Jetson compute bridge'

check_process \
    'dashboard_encos_decoded_state_observer' \
    'ENCOS observer'

check_process \
    'dashboard_joint_state_http_forwarder' \
    'Joint-state HTTP forwarder'

check_process \
    'dashboard_position_trajectory_client' \
    'Position trajectory client'

check_process \
    'dashboard_position_action_state_http_forwarder' \
    'Position-action-state HTTP forwarder'

check_process \
    'dashboard_robot_state_snapshot_bridge' \
    'Robot State snapshot bridge'


# ============================================================
# 14. DASHBOARD ROS NODE CHECK
# ============================================================

echo
echo "============================================================"
echo " 15. DASHBOARD ROS NODE CHECK"
echo "============================================================"
echo

ros2 node list \
    2>/dev/null \
    | grep -E '^/dashboard_' \
    || true


# ============================================================
# 15. IMPORTANT NANOPC OWNERSHIP CHECK
# ============================================================

echo
echo "============================================================"
echo " 16. NANOPC ENCOS OWNERSHIP"
echo "============================================================"

RAW_BRIDGE_COUNT="$(
    ros2 node list \
        2>/dev/null \
        | grep -Fxc \
            '/encos_raw_calibration_command_bridge' \
        || true
)"

echo "/encos_raw_calibration_command_bridge count=$RAW_BRIDGE_COUNT"

echo
echo "This node belongs to NanoPC."
echo "WinDevPC cleanup does NOT target it."


# ============================================================
# 16. FINAL RESULT
# ============================================================

echo
echo "============================================================"
echo " WINDEVPC IMMEDIATE CLEANUP COMPLETE"
echo "============================================================"
echo
echo " No sleep."
echo " No pkill."
echo " No killall."
echo " No process-group kill."
echo " Exact discovered PID only."
echo
echo " Current terminal protected."
echo " NanoPC runtime not targeted."
echo " Jetson runtime not targeted."
echo
echo " vcan0/vcan1 not touched."
echo " ROS 2 daemon not restarted."
echo "============================================================"

exit 0