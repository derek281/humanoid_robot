#!/bin/bash


echo
echo "============================================================"
echo " NanoPC T6 RUNTIME CLEANUP"
echo " Stop remaining processes after nanopc_actual.sh"
echo "============================================================"


# ============================================================
# ENVIRONMENT
# ============================================================

cd ~/robot_project/humanoid_robot/ros2_ws || {
    echo "WARNING: ROS 2 workspace directory not found"
}

source /opt/ros/humble/setup.bash

if [ -f install/setup.bash ]
then
    source install/setup.bash
fi

export ROS_DOMAIN_ID=20
export ROS_LOCALHOST_ONLY=0


# ============================================================
# DO NOT TOUCH CURRENT CLEANUP SHELL
# ============================================================

SELF_PID=$$
PARENT_PID=$PPID

echo
echo "Cleanup script PID : $SELF_PID"
echo "Parent shell PID    : $PARENT_PID"


# ============================================================
# FIND ONLY NANOPC RUNTIME PROCESSES
# ============================================================

find_runtime_pids()
{
    ps -eo pid=,args= | \
    awk \
    -v self="$SELF_PID" \
    -v parent="$PARENT_PID" \
    '
    {
        pid=$1

        if (pid == self || pid == parent)
            next

        line=$0

        if (
            line ~ /encos_vcan_23_safe_pose_sim.py/ ||
            line ~ /encos_nanopc_full23_vcan.launch.py/ ||
            line ~ /ros2_control_node/ ||
            line ~ /controller_manager\/spawner/ ||

            line ~ /pelvis_imu_virtual_fixture/ ||
            line ~ /pelvis_imu_broadcaster/ ||

            line ~ /asimov_complete_layer03_pipeline.launch.py/ ||
            line ~ /humanoid_state_aggregator/ ||
            line ~ /humanoid_state_input_router/ ||
            line ~ /humanoid_state_to_joint_state/ ||
            line ~ /humanoid_floating_base_estimator/ ||
            line ~ /humanoid_odometry_publisher/ ||
            line ~ /humanoid_odom_tf_publisher/ ||
            line ~ /humanoid_pelvis_tf_publisher/ ||
            line ~ /humanoid_pipeline_watchdog/ ||
            line ~ /asimov_robot_state_publisher/ ||

            line ~ /contact_state_builder/ ||
            line ~ /fall_state_detector/ ||
            line ~ /joint_limit_checker/ ||

            line ~ /position_trajectory_safety_gate/ ||
            line ~ /position_trajectory_controller/
        )
        {
            print pid
        }
    }
    ' | \
    sort -n | \
    uniq
}


# ============================================================
# SHOW CURRENT REMAINING PROCESSES
# ============================================================

echo
echo "===== 01. REMAINING NANOPC RUNTIME PROCESSES ====="

PIDS="$(find_runtime_pids)"

if [ -z "$PIDS" ]
then
    echo "No remaining NanoPC runtime processes found."
else
    for PID in $PIDS
    do
        ps -fp "$PID" 2>/dev/null || true
    done
fi


# ============================================================
# PHASE 1 — SIGINT
# ============================================================

echo
echo "===== 02. SEND SIGINT ====="

PIDS="$(find_runtime_pids)"

for PID in $PIDS
do
    if kill -0 "$PID" 2>/dev/null
    then
        echo "SIGINT -> PID $PID"

        kill -INT "$PID" 2>/dev/null || true
    fi
done


sleep 4


# ============================================================
# PHASE 2 — SIGTERM
# ============================================================

echo
echo "===== 03. SEND SIGTERM TO REMAINING PROCESSES ====="

PIDS="$(find_runtime_pids)"

for PID in $PIDS
do
    if kill -0 "$PID" 2>/dev/null
    then
        echo "SIGTERM -> PID $PID"

        kill -TERM "$PID" 2>/dev/null || true
    fi
done


sleep 3


# ============================================================
# PHASE 3 — EXACT-PID SIGKILL ONLY IF REQUIRED
#
# This is not a broad kill.
# Only exact PIDs still matching the NanoPC runtime are used.
# ============================================================

echo
echo "===== 04. FORCE STOP EXACT REMAINING PIDS IF REQUIRED ====="

PIDS="$(find_runtime_pids)"

for PID in $PIDS
do
    if kill -0 "$PID" 2>/dev/null
    then
        echo "SIGKILL -> PID $PID"

        kill -KILL "$PID" 2>/dev/null || true
    fi
done


sleep 2


# ============================================================
# FINAL LINUX PROCESS CHECK
# ============================================================

echo
echo "===== 05. FINAL PROCESS CHECK ====="

PIDS="$(find_runtime_pids)"

if [ -z "$PIDS" ]
then
    echo
    echo "PASS:"
    echo "No NanoPC runtime Linux processes remain."
else
    echo
    echo "WARNING:"
    echo "Some matching processes still remain:"

    for PID in $PIDS
    do
        ps -fp "$PID" 2>/dev/null || true
    done
fi


# ============================================================
# ROS GRAPH CHECK
# ============================================================

echo
echo "===== 06. REMAINING ROS NODES ====="

sleep 2

ros2 node list | sort || true


# ============================================================
# SPECIFIC NODE CHECK
# ============================================================

echo
echo "===== 07. NANOPC NODE FILTER ====="

ros2 node list 2>/dev/null | \
grep -E \
'encos|controller_manager|joint_state_broadcaster|position_trajectory_controller|pelvis_imu|humanoid_state|floating_base|odometry|odom_tf|pelvis_tf|pipeline_watchdog|contact_state|fall_state|joint_limit|position_trajectory_safety' || true


# ============================================================
# CONTROLLER MANAGER CHECK
# ============================================================

echo
echo "===== 08. CONTROLLER MANAGER CHECK ====="

timeout 3 \
ros2 control list_controllers \
2>/dev/null || true


# ============================================================
# CALIBRATION BRIDGE CHECK
# ============================================================

echo
echo "===== 09. ENCOS CALIBRATION BRIDGE CHECK ====="

ros2 node list 2>/dev/null | \
grep \
encos_raw_calibration_command_bridge || true


# ============================================================
# VCAN INFORMATION
#
# vcan0/vcan1 are kernel network interfaces.
# They are intentionally NOT deleted by this cleanup script.
# ============================================================

echo
echo "===== 10. VCAN INTERFACES ====="

ip -brief link show vcan0 2>/dev/null || true
ip -brief link show vcan1 2>/dev/null || true


echo
echo "============================================================"
echo " NanoPC runtime cleanup complete"
echo
echo " vcan0/vcan1 may remain."
echo " That is normal; they are network interfaces, not ROS nodes."
echo "============================================================"