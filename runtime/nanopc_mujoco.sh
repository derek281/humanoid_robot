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
    echo " STOPPING NanoPC MUJOCO runtime"
    echo "============================================================"

    trap - SIGINT SIGTERM

    for PID in "${PIDS[@]}"
    do
        if kill -0 "$PID" 2>/dev/null
        then
            echo "Stopping PID $PID"
            kill "$PID" 2>/dev/null || true
        fi
    done

    for PID in "${PIDS[@]}"
    do
        wait "$PID" 2>/dev/null || true
    done

    echo
    echo "NanoPC MUJOCO runtime stopped"
    echo "Terminal remains available."
}


trap cleanup SIGINT SIGTERM


cd ~/robot_project/humanoid_robot/ros2_ws || exit 1

source /opt/ros/humble/setup.bash
source install/setup.bash

export ROS_DOMAIN_ID=20
export ROS_LOCALHOST_ONLY=0


# ============================================================
# 01. MUJOCO POSITION RUNTIME
# ============================================================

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

PIDS+=("$!")

sleep 8


# ============================================================
# 02. LAYER 02-11 PHYSICAL BMS
# ============================================================

echo
echo "===== 02. LAYER 02-11 — START PHYSICAL BMS ====="


echo
echo "[START] BMS I2C Driver"

ros2 run \
  humanoid_bms \
  bms_driver \
  --ros-args \
  --params-file \
  src/humanoid_bms/config/bms_i2c.yaml \
  > /tmp/humanoid_bms_driver.log \
  2>&1 &

BMS_DRIVER_PID=$!
PIDS+=("$BMS_DRIVER_PID")

echo "BMS_DRIVER_PID=$BMS_DRIVER_PID"


echo
echo "[START] BMS Supervisor"

ros2 run \
  humanoid_bms \
  bms_supervisor \
  --ros-args \
  --params-file \
  src/humanoid_bms/config/bms_supervisor.yaml \
  > /tmp/humanoid_bms_supervisor.log \
  2>&1 &

BMS_SUPERVISOR_PID=$!
PIDS+=("$BMS_SUPERVISOR_PID")

echo "BMS_SUPERVISOR_PID=$BMS_SUPERVISOR_PID"


echo
echo "[START] Power Monitor"

ros2 run \
  humanoid_power_monitor \
  power_monitor_node \
  --ros-args \
  --params-file \
  src/humanoid_power_monitor/config/power_monitor.yaml \
  > /tmp/humanoid_power_monitor.log \
  2>&1 &

POWER_MONITOR_PID=$!
PIDS+=("$POWER_MONITOR_PID")

echo "POWER_MONITOR_PID=$POWER_MONITOR_PID"


sleep 2


echo
echo "===== BMS STARTUP CHECK ====="

for NODE in \
  /bms_driver_node \
  /bms_supervisor \
  /power_monitor_node

do
    if ros2 node list 2>/dev/null \
      | grep -Fxq "$NODE"
    then
        echo "PASS: $NODE"
    else
        echo "WARNING: $NODE not visible"
    fi
done


echo
echo "BMS logs:"
echo "  /tmp/humanoid_bms_driver.log"
echo "  /tmp/humanoid_bms_supervisor.log"
echo "  /tmp/humanoid_power_monitor.log"


# ============================================================
# 03. LAYER 03 STATE ESTIMATION PIPELINE
# ============================================================

echo
echo "===== 03. LAYER 03 STATE ESTIMATION PIPELINE ====="

ros2 launch \
  humanoid_state_estimation \
  asimov_complete_layer03_pipeline.launch.py \
  input_profile:=mujoco \
  use_sim_time:=true &

PIDS+=("$!")

sleep 5


# ============================================================
# 04. LAYER 03-04 CONTACT ESTIMATION
# ============================================================

echo
echo "===== 04. LAYER 03-04 CONTACT ESTIMATION ====="

ros2 launch \
  humanoid_contact_estimation \
  contact_state_builder.launch.py \
  use_sim_time:=true &

PIDS+=("$!")

sleep 5


# ============================================================
# 05. LAYER 03-06 FALL DETECTION
# ============================================================

echo
echo "===== 05. LAYER 03-06 FALL DETECTION ====="

ros2 run \
  humanoid_fall_detection \
  fall_state_detector_node &

PIDS+=("$!")

sleep 3


# ============================================================
# 06. LAYER 04 JOINT LIMIT CHECKER
# ============================================================

echo
echo "===== 06. LAYER 04 JOINT LIMIT CHECKER ====="

ros2 run \
  humanoid_safety \
  joint_limit_checker_node &

PIDS+=("$!")

sleep 3


# ============================================================
# 07. LAYER 04 POSITION TRAJECTORY SAFETY GATE
# ============================================================

echo
echo "===== 07. LAYER 04 POSITION TRAJECTORY SAFETY GATE ====="

ros2 launch \
  humanoid_safety \
  position_trajectory_safety_gate.launch.py &

PIDS+=("$!")

sleep 3


# ============================================================
# 08. MOTION LIBRARY SERVER
# ============================================================

echo
echo "===== 08. START MOTION LIBRARY SERVER ====="

DB="$HOME/robot_project/humanoid_robot/data/motion_library.db"

ros2 run \
  humanoid_motion_library \
  motion_library_server \
  --ros-args \
  -p database_path:="$DB" \
  > /tmp/humanoid_motion_library_server.log \
  2>&1 &

PIDS+=("$!")

sleep 2


# ============================================================
# 09. MOTION ACTION EXECUTOR
# ============================================================

echo
echo "===== 09. START MOTION ACTION EXECUTOR ====="

ros2 run \
  humanoid_motion_library \
  motion_action_executor \
  --ros-args \
  -p database_path:="$DB" \
  > /tmp/humanoid_motion_action_executor.log \
  2>&1 &

PIDS+=("$!")

sleep 2


# ============================================================
# 10. NANOPC COMPUTE MONITOR
# ============================================================

echo
echo "===== 10. NANOPC COMPUTE MONITOR ====="

ros2 launch \
  humanoid_compute \
  nanopc_t6_compute.launch.py \
  > /tmp/humanoid_nanopc_compute_monitor.log \
  2>&1 &

NANOPC_COMPUTE_PID=$!
PIDS+=("$NANOPC_COMPUTE_PID")

echo "NanoPC compute monitor PID=$NANOPC_COMPUTE_PID"
echo "NanoPC compute topic=/humanoid/compute/nanopc"


echo
echo "============================================================"
echo " NanoPC MUJOCO RUNTIME STARTED"
echo "============================================================"

echo
echo "Running PIDs:"
printf '  %s\n' "${PIDS[@]}"

echo
echo "BMS:"
echo "  /bms_driver_node"
echo "  /bms_supervisor"
echo "  /power_monitor_node"

echo
echo "Press Ctrl+C to stop all nodes"
echo "============================================================"


wait