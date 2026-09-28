#!/bin/bash


echo
echo "============================================================"
echo " NanoPC T6 MUJOCO RUNTIME STARTUP"
echo " STARTUP ONLY"
echo " Ctrl+C stops all started nodes"
echo "============================================================"



PIDS=()



cleanup()
{
    echo
    echo "============================================================"
    echo " STOPPING NanoPC runtime"
    echo "============================================================"


    for PID in "${PIDS[@]}"
    do
        if kill -0 "$PID" 2>/dev/null
        then
            echo "Stopping PID $PID"
            kill "$PID" 2>/dev/null || true
        fi
    done


    echo
    echo "NanoPC runtime stopped"

    exit 0
}



trap cleanup SIGINT SIGTERM

cd ~/robot_project/humanoid_robot/ros2_ws

source /opt/ros/humble/setup.bash
source install/setup.bash

export ROS_DOMAIN_ID=20
export ROS_LOCALHOST_ONLY=0



echo
echo "===== 01. START MUJOCO POSITION RUNTIME ====="

echo
echo "MuJoCo is the sole ros2_control hardware owner."
echo "ENCOS VCAN simulator=DISABLED"
echo "ENCOS ros2_control=DISABLED"
echo "Standalone virtual IMU fixture=DISABLED"
echo "Standalone humanoid_imu broadcaster=DISABLED"
echo
echo "MuJoCo runtime provides:"
echo "  /controller_manager"
echo "  /joint_state_broadcaster"
echo "  /position_trajectory_controller"
echo "  /pelvis_imu_broadcaster"
echo "  /joint_states"
echo "  /pelvis_imu_broadcaster/imu"

ros2 launch \
  humanoid_mujoco \
  asimov_mujoco_position_runtime.launch.py &

PIDS+=($!)

sleep 8


echo
echo "===== 02. LAYER 03 STATE ESTIMATION PIPELINE ====="

ros2 launch \
humanoid_state_estimation \
asimov_complete_layer03_pipeline.launch.py \
input_profile:=mujoco \
use_sim_time:=true &

PIDS+=($!)

sleep 5



echo
echo "===== 03. LAYER 03-04 CONTACT ESTIMATION ====="

ros2 launch \
humanoid_contact_estimation \
contact_state_builder.launch.py \
use_sim_time:=true &

PIDS+=($!)

sleep 5


echo
echo "===== 04. LAYER 03-06 FALL DETECTION ====="

ros2 run \
humanoid_fall_detection \
fall_state_detector_node &

PIDS+=($!)

sleep 3


echo
echo "===== 05. LAYER 04 JOINT LIMIT CHECKER ====="

ros2 run \
humanoid_safety \
joint_limit_checker_node &

PIDS+=($!)

sleep 3

echo
echo "===== 06. LAYER 04 POSITION TRAJECTORY SAFETY GATE ====="

ros2 launch \
humanoid_safety \
position_trajectory_safety_gate.launch.py &

PIDS+=($!)

sleep 3


echo
echo "===== 07. START MOTION LIBRARY SERVER ====="

DB="$HOME/robot_project/humanoid_robot/data/motion_library.db"

ros2 run \
humanoid_motion_library \
motion_library_server \
--ros-args \
-p database_path:="$DB" \
> /tmp/humanoid_motion_library_server.log \
2>&1 &

PIDS+=($!)

sleep 2


echo
echo "===== 08. START MOTION ACTION EXECUTOR ====="

ros2 run \
humanoid_motion_library \
motion_action_executor \
--ros-args \
-p database_path:="$DB" \
> /tmp/humanoid_motion_action_executor.log \
2>&1 &

PIDS+=($!)

sleep 2



echo
echo "============================================================"
echo " NanoPC ACTUAL RUNTIME STARTED"
echo
echo " Running PIDs:"
echo "${PIDS[@]}"
echo
echo " Press Ctrl+C to stop all nodes"
echo "============================================================"




# ============================================================
# NANOPC COMPUTE MONITOR
# ============================================================

echo
echo "===== NANOPC COMPUTE MONITOR ====="

rm -f \
  /tmp/humanoid_nanopc_compute_monitor.pgid

setsid ros2 launch \
  humanoid_compute \
  nanopc_t6_compute.launch.py \
  > /tmp/humanoid_nanopc_compute_monitor.log \
  2>&1 &

NANOPC_COMPUTE_PGID=$!

printf '%s\n' \
  "$NANOPC_COMPUTE_PGID" \
  > /tmp/humanoid_nanopc_compute_monitor.pgid

echo "NanoPC compute monitor PGID=$NANOPC_COMPUTE_PGID"
echo "NanoPC compute topic=/humanoid/compute/nanopc"

wait