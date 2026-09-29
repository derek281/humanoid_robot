#!/bin/bash

echo
echo "============================================================"
echo " NanoPC T6 ACTUAL VCAN RUNTIME STARTUP"
echo " STARTUP ONLY"
echo "============================================================"

echo
echo "===== 00. ROS ENVIRONMENT ====="
cd /home/member1/robot_project/humanoid_robot/ros2_ws || true
source /opt/ros/humble/setup.bash
if [ -f /home/member1/robot_project/humanoid_robot/ros2_ws/install/setup.bash ]; then
    source /home/member1/robot_project/humanoid_robot/ros2_ws/install/setup.bash
else
    echo "WARNING: install/setup.bash not found."
fi
export ROS_DOMAIN_ID=20
export ROS_LOCALHOST_ONLY=0
echo "ROS_DOMAIN_ID=$ROS_DOMAIN_ID"
echo "ROS_LOCALHOST_ONLY=$ROS_LOCALHOST_ONLY"

echo
echo "===== 01. CREATE / VERIFY VCAN ====="
if ! ip link show vcan0 >/dev/null 2>&1 || ! ip link show vcan1 >/dev/null 2>&1; then
    if sudo -n true >/dev/null 2>&1; then
        sudo -n modprobe vcan 2>/dev/null || true
    else
        echo "WARNING: sudo -n unavailable."
    fi
fi
if ! ip link show vcan0 >/dev/null 2>&1; then
    if sudo -n true >/dev/null 2>&1; then
        sudo -n ip link add vcan0 type vcan 2>/dev/null || true
    fi
fi
if ! ip link show vcan1 >/dev/null 2>&1; then
    if sudo -n true >/dev/null 2>&1; then
        sudo -n ip link add vcan1 type vcan 2>/dev/null || true
    fi
fi
if ip link show vcan0 >/dev/null 2>&1 && ! ip -o link show dev vcan0 2>/dev/null | grep -q '<[^>]*UP[^>]*>'; then
    if sudo -n true >/dev/null 2>&1; then
        sudo -n ip link set vcan0 up 2>/dev/null || true
    fi
fi
if ip link show vcan1 >/dev/null 2>&1 && ! ip -o link show dev vcan1 2>/dev/null | grep -q '<[^>]*UP[^>]*>'; then
    if sudo -n true >/dev/null 2>&1; then
        sudo -n ip link set vcan1 up 2>/dev/null || true
    fi
fi

echo
echo "===== 01A. VCAN QUALIFICATION ====="
VCAN_READY=true
if ip -o link show dev vcan0 2>/dev/null | grep -q '<[^>]*UP[^>]*>'; then echo "vcan0_ready=true"; else echo "vcan0_ready=false"; VCAN_READY=false; fi
if ip -o link show dev vcan1 2>/dev/null | grep -q '<[^>]*UP[^>]*>'; then echo "vcan1_ready=true"; else echo "vcan1_ready=false"; VCAN_READY=false; fi
echo "VCAN_READY=$VCAN_READY"

echo
echo "===== 02. START ENCOS VCAN COMMAND-FOLLOWING SIMULATOR ====="
ENCOS_SIM_OK=false
if [ "$VCAN_READY" = "true" ]; then
    if [ -f /home/member1/robot_project/humanoid_robot/ros2_ws/src/encos_driver/tools/encos_vcan_23_command_following_sim.py ]; then
        setsid python3 \
          /home/member1/robot_project/humanoid_robot/ros2_ws/src/encos_driver/tools/encos_vcan_23_command_following_sim.py \
          --rate 100 \
          --max-velocity 0.50 \
          --position-gain 5.0 \
          --print-every 500 \
          > /tmp/encos_vcan_23_command_following_sim.log \
          2>&1 &
        SIM_PID=$!
        echo "ENCOS_SIM_PID=$SIM_PID"
        sleep 2
        if kill -0 "$SIM_PID" 2>/dev/null; then
            ENCOS_SIM_OK=true
            echo "ENCOS VCAN command-following simulator=STARTED"
        else
            echo "ERROR: ENCOS command-following simulator stopped during startup."
            echo "Check /tmp/encos_vcan_23_command_following_sim.log"
        fi
    elif [ -f /home/member1/robot_project/humanoid_robot/ros2_ws/install/encos_driver/lib/encos_driver/encos_vcan_23_command_following_sim.py ]; then
        setsid python3 \
          /home/member1/robot_project/humanoid_robot/ros2_ws/install/encos_driver/lib/encos_driver/encos_vcan_23_command_following_sim.py \
          --rate 100 \
          --max-velocity 0.50 \
          --position-gain 5.0 \
          --print-every 500 \
          > /tmp/encos_vcan_23_command_following_sim.log \
          2>&1 &
        SIM_PID=$!
        echo "ENCOS_SIM_PID=$SIM_PID"
        sleep 2
        if kill -0 "$SIM_PID" 2>/dev/null; then
            ENCOS_SIM_OK=true
            echo "ENCOS VCAN command-following simulator=STARTED"
        else
            echo "ERROR: ENCOS command-following simulator stopped during startup."
            echo "Check /tmp/encos_vcan_23_command_following_sim.log"
        fi
    else
        echo "ERROR: ENCOS command-following simulator is missing."
        echo "Expected source: /home/member1/robot_project/humanoid_robot/ros2_ws/src/encos_driver/tools/encos_vcan_23_command_following_sim.py"
        echo "Expected install: /home/member1/robot_project/humanoid_robot/ros2_ws/install/encos_driver/lib/encos_driver/encos_vcan_23_command_following_sim.py"
    fi
fi

echo
echo "===== 03. START ENCOS VCAN ROS2 CONTROL ====="
if [ "$VCAN_READY" = "true" ] && [ "$ENCOS_SIM_OK" = "true" ]; then
    setsid ros2 launch \
      encos_driver \
      encos_nanopc_full23_vcan.launch.py \
      > /tmp/encos_nanopc_full23_vcan.log \
      2>&1 &
    echo "ENCOS_VCAN_PID=$!"
    sleep 5
else
    echo "ENCOS VCAN ros2_control=SKIPPED"
    echo "VCAN_READY=$VCAN_READY"
    echo "ENCOS_SIM_OK=$ENCOS_SIM_OK"
fi

echo
echo "===== 04. VIRTUAL IMU FIXTURE ====="
setsid ros2 run \
  humanoid_imu \
  pelvis_imu_virtual_fixture \
  > /tmp/pelvis_imu_virtual_fixture.log \
  2>&1 &
echo "VIRTUAL_IMU_PID=$!"
sleep 2

echo
echo "===== 05. IMU BROADCASTER ====="
setsid ros2 run \
  humanoid_imu \
  pelvis_imu_broadcaster \
  > /tmp/pelvis_imu_broadcaster_vcan.log \
  2>&1 &
echo "IMU_BROADCASTER_PID=$!"
sleep 3

echo
echo "===== 06. LAYER 03 STATE ESTIMATION PIPELINE ====="
setsid ros2 launch \
  humanoid_state_estimation \
  asimov_complete_layer03_pipeline.launch.py \
  input_profile:=mujoco \
  use_sim_time:=false \
  > /tmp/layer03_vcan.log \
  2>&1 &
echo "LAYER03_PID=$!"
sleep 5

echo
echo "===== 07. LAYER 03-04 CONTACT ESTIMATION ====="
setsid ros2 launch \
  humanoid_contact_estimation \
  contact_state_builder.launch.py \
  use_sim_time:=false \
  > /tmp/contact_estimation_vcan.log \
  2>&1 &
echo "CONTACT_PID=$!"
sleep 3

echo
echo "===== 08. LAYER 03-06 FALL DETECTION ====="
setsid ros2 run \
  humanoid_fall_detection \
  fall_state_detector_node \
  > /tmp/fall_detector_vcan.log \
  2>&1 &
echo "FALL_PID=$!"
sleep 3

echo
echo "===== 09. LAYER 04 JOINT LIMIT CHECKER ====="
setsid ros2 run \
  humanoid_safety \
  joint_limit_checker_node \
  > /tmp/joint_limit_checker_vcan.log \
  2>&1 &
echo "JOINT_LIMIT_PID=$!"
sleep 3

echo
echo "===== 10. LAYER 04 POSITION TRAJECTORY SAFETY GATE ====="
setsid ros2 launch \
  humanoid_safety \
  position_trajectory_safety_gate.launch.py \
  > /tmp/position_trajectory_safety_gate_vcan.log \
  2>&1 &
echo "SAFETY_GATE_PID=$!"
sleep 3

echo
echo "===== 11. MOTION LIBRARY SERVER ====="
setsid ros2 run \
  humanoid_motion_library \
  motion_library_server \
  --ros-args \
  -p database_path:="/home/member1/robot_project/humanoid_robot/data/motion_library.db" \
  > /tmp/humanoid_motion_library_server_vcan.log \
  2>&1 &
echo "MOTION_LIBRARY_PID=$!"
sleep 2

echo
echo "===== 12. MOTION ACTION EXECUTOR ====="
setsid ros2 run \
  humanoid_motion_library \
  motion_action_executor \
  --ros-args \
  -p database_path:="/home/member1/robot_project/humanoid_robot/data/motion_library.db" \
  > /tmp/humanoid_motion_action_executor_vcan.log \
  2>&1 &
echo "MOTION_EXECUTOR_PID=$!"
sleep 2

echo
echo "============================================================"
echo " NanoPC T6 ACTUAL VCAN RUNTIME STARTUP FINISHED"
echo "============================================================"


# ============================================================
# LAYER 02-11 PHYSICAL BMS RUNTIME
#
# NanoPC owns:
#   /bms_driver_node
#   /bms_supervisor
#   /power_monitor_node
#
# WinDevPC owns:
#   /dashboard_bms_snapshot_bridge
#
# Physical I2C BMS is intentionally available in this
# NanoPC runtime mode.
# ============================================================

echo
echo "===== LAYER 02-11 — START PHYSICAL BMS ====="

BMS_DRIVER_CONFIG="$PWD/src/humanoid_bms/config/bms_i2c.yaml"
BMS_SUPERVISOR_CONFIG="$PWD/src/humanoid_bms/config/bms_supervisor.yaml"
POWER_MONITOR_CONFIG="$PWD/src/humanoid_power_monitor/config/power_monitor.yaml"


echo
echo "[START] BMS I2C Driver"

setsid ros2 run \
  humanoid_bms \
  bms_driver \
  --ros-args \
  --params-file \
  "$BMS_DRIVER_CONFIG" \
  > /tmp/humanoid_bms_driver.log \
  2>&1 &

BMS_DRIVER_PID=$!

PIDS+=(
  "$BMS_DRIVER_PID"
)

echo "BMS_DRIVER_PID=$BMS_DRIVER_PID"


echo
echo "[START] BMS Supervisor"

setsid ros2 run \
  humanoid_bms \
  bms_supervisor \
  --ros-args \
  --params-file \
  "$BMS_SUPERVISOR_CONFIG" \
  > /tmp/humanoid_bms_supervisor.log \
  2>&1 &

BMS_SUPERVISOR_PID=$!

PIDS+=(
  "$BMS_SUPERVISOR_PID"
)

echo "BMS_SUPERVISOR_PID=$BMS_SUPERVISOR_PID"


echo
echo "[START] Power Monitor"

setsid ros2 run \
  humanoid_power_monitor \
  power_monitor_node \
  --ros-args \
  --params-file \
  "$POWER_MONITOR_CONFIG" \
  > /tmp/humanoid_power_monitor.log \
  2>&1 &

POWER_MONITOR_PID=$!

PIDS+=(
  "$POWER_MONITOR_PID"
)

echo "POWER_MONITOR_PID=$POWER_MONITOR_PID"


sleep 1


echo
echo "===== BMS STARTUP CHECK ====="

if ros2 node list 2>/dev/null \
  | grep -Fxq '/bms_driver_node'
then
    echo "PASS: /bms_driver_node"
else
    echo "WARNING: /bms_driver_node not visible yet"
fi


if ros2 node list 2>/dev/null \
  | grep -Fxq '/bms_supervisor'
then
    echo "PASS: /bms_supervisor"
else
    echo "WARNING: /bms_supervisor not visible yet"
fi


if ros2 node list 2>/dev/null \
  | grep -Fxq '/power_monitor_node'
then
    echo "PASS: /power_monitor_node"
else
    echo "WARNING: /power_monitor_node not visible yet"
fi


echo
echo "BMS logs:"
echo "  /tmp/humanoid_bms_driver.log"
echo "  /tmp/humanoid_bms_supervisor.log"
echo "  /tmp/humanoid_power_monitor.log"


echo " ENCOS launch : encos_nanopc_full23_vcan.launch.py"
echo " bus0         : vcan0"
echo " bus1         : vcan1"
echo " simulator    : $ENCOS_SIM_OK"
echo " Layer 03     : input_profile:=mujoco"
echo " Startup only."
echo " Use nanopc_cleanup.sh for shutdown."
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

