#!/bin/bash

echo
echo "============================================================"
echo " NanoPC T6 ACTUAL CAN RUNTIME STARTUP"
echo " STARTUP ONLY"
echo "============================================================"


# ============================================================
# 00. ROS ENVIRONMENT
# ============================================================

echo
echo "===== 00. ROS ENVIRONMENT ====="

cd ~/robot_project/humanoid_robot/ros2_ws || true

source /opt/ros/humble/setup.bash

if [ -f ~/robot_project/humanoid_robot/ros2_ws/install/setup.bash ]
then
    source ~/robot_project/humanoid_robot/ros2_ws/install/setup.bash
else
    echo "WARNING: install/setup.bash not found."
fi

export ROS_DOMAIN_ID=20
export ROS_LOCALHOST_ONLY=0

echo "ROS_DOMAIN_ID=$ROS_DOMAIN_ID"
echo "ROS_LOCALHOST_ONLY=$ROS_LOCALHOST_ONLY"


# ============================================================
# 01. START ENCOS REAL CAN ROS2 CONTROL
# ============================================================

echo
echo "===== 01. START ENCOS REAL CAN ROS2 CONTROL ====="

setsid ros2 launch \
  encos_driver \
  encos_nanopc_full23_can.launch.py \
  > /tmp/encos_nanopc_full23_can.log \
  2>&1 &

echo "ENCOS_CAN_PID=$!"

sleep 5


# ============================================================
# 02. START REAL GX5-25 IMU
# ============================================================

echo
echo "===== 02. START REAL GX5-25 IMU ====="

setsid ros2 launch \
  humanoid_imu \
  real_gx5_25.launch.py \
  > /tmp/real_gx5_25.log \
  2>&1 &

echo "GX5_PID=$!"

sleep 5


# ============================================================
# 04. LAYER 03 STATE ESTIMATION PIPELINE
# ============================================================

echo
echo "===== 04. LAYER 03 STATE ESTIMATION PIPELINE ====="

setsid ros2 launch \
  humanoid_state_estimation \
  asimov_complete_layer03_pipeline.launch.py \
  input_profile:=real \
  use_sim_time:=false \
  > /tmp/layer03_real.log \
  2>&1 &

echo "LAYER03_PID=$!"

sleep 5


# ============================================================
# 05. LAYER 03-04 CONTACT ESTIMATION
# ============================================================

echo
echo "===== 05. LAYER 03-04 CONTACT ESTIMATION ====="

setsid ros2 launch \
  humanoid_contact_estimation \
  contact_state_builder.launch.py \
  use_sim_time:=false \
  > /tmp/contact_estimation_real.log \
  2>&1 &

echo "CONTACT_PID=$!"

sleep 3


# ============================================================
# 06. LAYER 03-06 FALL DETECTION
# ============================================================

echo
echo "===== 06. LAYER 03-06 FALL DETECTION ====="

setsid ros2 run \
  humanoid_fall_detection \
  fall_state_detector_node \
  > /tmp/fall_detector_real.log \
  2>&1 &

echo "FALL_PID=$!"

sleep 3


# ============================================================
# 07. LAYER 04 JOINT LIMIT CHECKER
# ============================================================

echo
echo "===== 07. LAYER 04 JOINT LIMIT CHECKER ====="

setsid ros2 run \
  humanoid_safety \
  joint_limit_checker_node \
  > /tmp/joint_limit_checker_real.log \
  2>&1 &

echo "JOINT_LIMIT_PID=$!"

sleep 3


# ============================================================
# 08. LAYER 04 POSITION TRAJECTORY SAFETY GATE
# ============================================================

echo
echo "===== 08. LAYER 04 POSITION TRAJECTORY SAFETY GATE ====="

setsid ros2 launch \
  humanoid_safety \
  position_trajectory_safety_gate.launch.py \
  > /tmp/position_trajectory_safety_gate_real.log \
  2>&1 &

echo "SAFETY_GATE_PID=$!"

sleep 3


# ============================================================
# 09. MOTION LIBRARY SERVER
# ============================================================

echo
echo "===== 09. MOTION LIBRARY SERVER ====="

setsid ros2 run \
  humanoid_motion_library \
  motion_library_server \
  --ros-args \
  -p database_path:="$HOME/robot_project/humanoid_robot/data/motion_library.db" \
  > /tmp/humanoid_motion_library_server_real.log \
  2>&1 &

echo "MOTION_LIBRARY_PID=$!"

sleep 2


# ============================================================
# 10. MOTION ACTION EXECUTOR
# ============================================================

echo
echo "===== 10. MOTION ACTION EXECUTOR ====="

setsid ros2 run \
  humanoid_motion_library \
  motion_action_executor \
  --ros-args \
  -p database_path:="$HOME/robot_project/humanoid_robot/data/motion_library.db" \
  > /tmp/humanoid_motion_action_executor_real.log \
  2>&1 &

echo "MOTION_EXECUTOR_PID=$!"

sleep 2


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


# ============================================================
# STARTUP COMPLETE
# ============================================================

echo
echo "============================================================"
echo " NanoPC T6 ACTUAL CAN RUNTIME STARTED"
echo "============================================================"

echo

# ============================================================
# LAYER 02-11 PHYSICAL BMS RUNTIME
#
# Ownership:
#   NanoPC:
#       /bms_driver_node
#       /bms_supervisor
#       /power_monitor_node
#
#   WinDevPC:
#       /dashboard_bms_snapshot_bridge
#
# Physical I2C only.
# No virtual BMS fixture is started here.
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



echo " ENCOS:"
echo "   launch : encos_nanopc_full23_can.launch.py"
echo "   bus0   : can0"
echo "   bus1   : can1"

echo
echo " IMU:"
echo "   GX5-25 : real_gx5_25.launch.py"

echo
echo " Layer 03:"
echo "   input_profile := real"

echo
echo " Safety:"
echo "   fall detector"
echo "   joint limit checker"
echo "   position trajectory safety gate"

echo
echo " Motion:"
echo "   motion library server"
echo "   motion action executor"

echo
echo " Startup only."
echo " Use separate test script for qualification."
echo " Use separate clean script for shutdown."
echo "============================================================"