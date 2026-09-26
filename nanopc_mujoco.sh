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

# Background-safe and idempotent vCAN preparation.
#
# Normal development shutdown intentionally leaves vcan0/vcan1
# available, so the common restart path requires no sudo at all.
#
# If an interface is missing, use sudo -n.  This deliberately fails
# instead of attempting to read a password from a background terminal
# and suspending nanopc_actual.sh.

VCAN_NEEDS_PRIVILEGE=false

if ! ip link show vcan0 >/dev/null 2>&1
then
    VCAN_NEEDS_PRIVILEGE=true
fi

if ! ip link show vcan1 >/dev/null 2>&1
then
    VCAN_NEEDS_PRIVILEGE=true
fi


if [ "$VCAN_NEEDS_PRIVILEGE" = "true" ]
then

    echo "vCAN interface creation required."

    if ! sudo -n true 2>/dev/null
    then

        echo "ERROR:"
        echo "  vcan0/vcan1 are not fully available"
        echo "  and passwordless/cached noninteractive sudo"
        echo "  is unavailable."
        echo
        echo "Run vCAN preparation interactively first."
        echo "Runtime startup aborted before any ROS node starts."

        exit 1

    fi


    sudo -n modprobe vcan

    if ! ip link show vcan0 >/dev/null 2>&1
    then
        sudo -n ip link add vcan0 type vcan
    fi

    if ! ip link show vcan1 >/dev/null 2>&1
    then
        sudo -n ip link add vcan1 type vcan
    fi

fi


if ! ip link show up vcan0 >/dev/null 2>&1
then

    if ! sudo -n true 2>/dev/null
    then
        echo "ERROR: vcan0 exists but is DOWN and sudo -n is unavailable."
        exit 1
    fi

    sudo -n ip link set vcan0 up

fi


if ! ip link show up vcan1 >/dev/null 2>&1
then

    if ! sudo -n true 2>/dev/null
    then
        echo "ERROR: vcan1 exists but is DOWN and sudo -n is unavailable."
        exit 1
    fi

    sudo -n ip link set vcan1 up

fi


echo "vcan0_ready=True"
echo "vcan1_ready=True"



echo
echo "===== 02. START ENCOS VCAN COMMAND-FOLLOWING SIMULATOR ====="

cd ~/robot_project/humanoid_robot/ros2_ws

python3 \
src/encos_driver/tools/encos_vcan_23_command_following_sim.py \
--rate 100 \
--max-velocity 0.50 \
--position-gain 5.0 \
--print-every 500 \
> /tmp/encos_vcan_23_command_following_sim.log \
2>&1 &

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
echo "===== 11. START MOTION LIBRARY SERVER ====="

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
echo "===== 12. START MOTION ACTION EXECUTOR ====="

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



wait