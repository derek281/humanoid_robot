#!/bin/bash


echo
echo "============================================================"
echo " NanoPC T6 ACTUAL RUNTIME STARTUP"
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
echo "===== 01. CREATE VCAN ====="

sudo modprobe vcan

sudo ip link add vcan0 type vcan 2>/dev/null || true
sudo ip link add vcan1 type vcan 2>/dev/null || true

sudo ip link set vcan0 up
sudo ip link set vcan1 up



echo
echo "===== 02. START ENCOS VCAN FEEDBACK SIMULATOR ====="

cd ~/robot_project/humanoid_robot/ros2_ws

python3 \
src/encos_driver/tools/encos_vcan_23_safe_pose_sim.py &

PIDS+=($!)

sleep 2



echo
echo "===== 03. START ENCOS ROS2 CONTROL ====="

ros2 launch \
encos_driver \
encos_nanopc_full23_vcan.launch.py &

PIDS+=($!)

sleep 5


echo "===== 04. VIRTUAL IMU FIXTURE ====="

ros2 run \
humanoid_imu \
pelvis_imu_virtual_fixture &

PIDS+=($!)

sleep 2



echo
echo "===== 05. IMU BROADCASTER ====="

ros2 run \
humanoid_imu \
pelvis_imu_broadcaster &

PIDS+=($!)

sleep 3



echo
echo "===== 06. LAYER 03 STATE ESTIMATION PIPELINE ====="

ros2 launch \
humanoid_state_estimation \
asimov_complete_layer03_pipeline.launch.py \
input_profile:=mujoco \
use_sim_time:=false &

PIDS+=($!)

sleep 5



echo
echo "===== 07. LAYER 03-04 CONTACT ESTIMATION ====="

ros2 launch \
humanoid_contact_estimation \
contact_state_builder.launch.py \
use_sim_time:=false &

PIDS+=($!)

sleep 5


echo
echo "===== 08. LAYER 03-06 FALL DETECTION ====="

ros2 run \
humanoid_fall_detection \
fall_state_detector_node &

PIDS+=($!)

sleep 3


echo
echo "===== 09. LAYER 04 JOINT LIMIT CHECKER ====="

ros2 run \
humanoid_safety \
joint_limit_checker_node &

PIDS+=($!)

sleep 3

echo
echo "===== 10. LAYER 04 POSITION TRAJECTORY SAFETY GATE ====="

ros2 launch \
humanoid_safety \
position_trajectory_safety_gate.launch.py &

PIDS+=($!)

sleep 3



echo
echo "============================================================"
echo " NanoPC ACTUAL RUNTIME STARTED"
echo
echo " Running PIDs:"
echo "${PIDS[@]}"
echo
echo " Press Ctrl+C to stop all nodes"
echo "============================================================"



wait