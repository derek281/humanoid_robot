#!/bin/bash

echo
echo "============================================================"
echo " NanoPC T6 MUJOCO RUNTIME STARTUP"
echo " STARTUP ONLY"
echo "============================================================"


# ============================================================
# 00. ROS ENVIRONMENT
# ============================================================

echo
echo "===== 00. ROS ENVIRONMENT ====="

cd /home/member1/robot_project/humanoid_robot/ros2_ws || exit 1

source /opt/ros/humble/setup.bash

if [ -f /home/member1/robot_project/humanoid_robot/ros2_ws/install/setup.bash ]
then
    source /home/member1/robot_project/humanoid_robot/ros2_ws/install/setup.bash
else
    echo "ERROR: /home/member1/robot_project/humanoid_robot/ros2_ws/install/setup.bash not found."
    exit 1
fi

export ROS_DOMAIN_ID=20
export ROS_LOCALHOST_ONLY=0
export RMW_IMPLEMENTATION=rmw_fastrtps_cpp

echo "ROS_DOMAIN_ID=$ROS_DOMAIN_ID"
echo "ROS_LOCALHOST_ONLY=$ROS_LOCALHOST_ONLY"
echo "RMW_IMPLEMENTATION=$RMW_IMPLEMENTATION"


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

setsid ros2 launch \
  humanoid_mujoco \
  asimov_mujoco_position_runtime.launch.py \
  > /tmp/mujoco_nanopc_full23_can.log \
  2>&1 &

MUJOCO_PGID=$!

echo "MUJOCO_PGID=$MUJOCO_PGID"
echo "LOG=/tmp/mujoco_nanopc_full23_can.log"

sleep 8


# ============================================================
# 02. LAYER 02-11 PHYSICAL BMS
# ============================================================

echo
echo "===== 02. LAYER 02-11 — START PHYSICAL BMS ====="


echo
echo "[START] BMS I2C Driver"

setsid ros2 run \
  humanoid_bms \
  bms_driver \
  --ros-args \
  --params-file \
  /home/member1/robot_project/humanoid_robot/ros2_ws/src/humanoid_bms/config/bms_i2c.yaml \
  > /tmp/humanoid_bms_driver.log \
  2>&1 &

BMS_DRIVER_PGID=$!

echo "BMS_DRIVER_PGID=$BMS_DRIVER_PGID"


echo
echo "[START] BMS Supervisor"

setsid ros2 run \
  humanoid_bms \
  bms_supervisor \
  --ros-args \
  --params-file \
  /home/member1/robot_project/humanoid_robot/ros2_ws/src/humanoid_bms/config/bms_supervisor.yaml \
  > /tmp/humanoid_bms_supervisor.log \
  2>&1 &

BMS_SUPERVISOR_PGID=$!

echo "BMS_SUPERVISOR_PGID=$BMS_SUPERVISOR_PGID"


echo
echo "[START] Power Monitor"

setsid ros2 run \
  humanoid_power_monitor \
  power_monitor_node \
  --ros-args \
  --params-file \
  /home/member1/robot_project/humanoid_robot/ros2_ws/src/humanoid_power_monitor/config/power_monitor.yaml \
  > /tmp/humanoid_power_monitor.log \
  2>&1 &

POWER_MONITOR_PGID=$!

echo "POWER_MONITOR_PGID=$POWER_MONITOR_PGID"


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

setsid ros2 launch \
  humanoid_state_estimation \
  asimov_complete_layer03_pipeline.launch.py \
  input_profile:=mujoco \
  use_sim_time:=true \
  > /tmp/layer03_mujoco.log \
  2>&1 &

LAYER03_PGID=$!

echo "LAYER03_PGID=$LAYER03_PGID"
echo "LOG=/tmp/layer03_mujoco.log"

sleep 1


# ============================================================
# 04. LAYER 03-04 CONTACT ESTIMATION
# ============================================================

echo
echo "===== 04. LAYER 03-04 CONTACT ESTIMATION ====="

setsid ros2 launch \
  humanoid_contact_estimation \
  contact_state_builder.launch.py \
  use_sim_time:=true \
  > /tmp/contact_estimation_mujoco.log \
  2>&1 &

CONTACT_PGID=$!

echo "CONTACT_PGID=$CONTACT_PGID"
echo "LOG=/tmp/contact_estimation_mujoco.log"

sleep 1


# ============================================================
# 04A. COM AND SUPPORT GEOMETRY ESTIMATION
# ============================================================

echo
echo "===== 04A. COM AND SUPPORT GEOMETRY ESTIMATION ====="

setsid ros2 run \
  humanoid_control \
  kinematic_com_estimator_node \
  --ros-args \
  --params-file \
  /home/member1/robot_project/humanoid_robot/ros2_ws/src/humanoid_control/config/asimov_v1_kinematic_com_estimator.yaml \
  -p use_sim_time:=true \
  > /tmp/kinematic_com_estimator_mujoco.log \
  2>&1 &

COM_ESTIMATOR_PGID=$!

echo "COM_ESTIMATOR_PGID=$COM_ESTIMATOR_PGID"
echo "LOG=/tmp/kinematic_com_estimator_mujoco.log"

setsid ros2 run \
  humanoid_control \
  odom_com_fusion_node \
  --ros-args \
  --params-file \
  /home/member1/robot_project/humanoid_robot/ros2_ws/src/humanoid_control/config/asimov_v1_odom_com_fusion.yaml \
  -p use_sim_time:=true \
  > /tmp/odom_com_fusion_mujoco.log \
  2>&1 &

ODOM_COM_FUSION_PGID=$!

echo "ODOM_COM_FUSION_PGID=$ODOM_COM_FUSION_PGID"
echo "LOG=/tmp/odom_com_fusion_mujoco.log"

setsid ros2 launch \
  humanoid_control \
  support_polygon_estimator.launch.py \
  use_sim_time:=true \
  > /tmp/support_polygon_estimator_mujoco.log \
  2>&1 &

SUPPORT_POLYGON_PGID=$!

echo "SUPPORT_POLYGON_PGID=$SUPPORT_POLYGON_PGID"
echo "LOG=/tmp/support_polygon_estimator_mujoco.log"

sleep 1


# ============================================================
# 05. LAYER 03-06 FALL DETECTION
# ============================================================

echo
echo "===== 05. LAYER 03-06 FALL DETECTION ====="

setsid ros2 run \
  humanoid_fall_detection \
  fall_state_detector_node \
  > /tmp/fall_detector_mujoco.log \
  2>&1 &

FALL_PGID=$!

echo "FALL_PGID=$FALL_PGID"
echo "LOG=/tmp/fall_detector_mujoco.log"

sleep 1


# ============================================================
# 06. LAYER 04 JOINT LIMIT CHECKER
# ============================================================

echo
echo "===== 06. LAYER 04 JOINT LIMIT CHECKER ====="

setsid ros2 run \
  humanoid_safety \
  joint_limit_checker_node \
  > /tmp/joint_limit_checker_mujoco.log \
  2>&1 &

JOINT_LIMIT_PGID=$!

echo "JOINT_LIMIT_PGID=$JOINT_LIMIT_PGID"
echo "LOG=/tmp/joint_limit_checker_mujoco.log"

sleep 1


# ============================================================
# 07. LAYER 04 POSITION TRAJECTORY SAFETY GATE
# ============================================================

echo
echo "===== 07. LAYER 04 POSITION TRAJECTORY SAFETY GATE ====="

setsid ros2 launch \
  humanoid_safety \
  position_trajectory_safety_gate.launch.py \
  > /tmp/position_trajectory_safety_gate_mujoco.log \
  2>&1 &

SAFETY_GATE_PGID=$!

echo "SAFETY_GATE_PGID=$SAFETY_GATE_PGID"
echo "LOG=/tmp/position_trajectory_safety_gate_mujoco.log"

sleep 1


# ============================================================
# 07A. SAFETY GATE STARTUP CHECK
# ============================================================

echo
echo "===== 07A. SAFETY GATE STARTUP CHECK ====="

if ros2 node list 2>/dev/null \
  | grep -Fxq '/position_trajectory_safety_gate_node'
then
    echo "PASS: /position_trajectory_safety_gate_node"
else
    echo "WARNING: /position_trajectory_safety_gate_node not visible"

    echo
    echo "===== SAFETY GATE LOG ====="

    tail -n 100 \
      /tmp/position_trajectory_safety_gate_mujoco.log \
      2>/dev/null \
      || true
fi


# ============================================================
# 08. MOTION LIBRARY SERVER
# ============================================================

echo
echo "===== 08. START MOTION LIBRARY SERVER ====="

setsid ros2 run \
  humanoid_motion_library \
  motion_library_server \
  --ros-args \
  -p database_path:=/home/member1/robot_project/humanoid_robot/data/motion_library.db \
  > /tmp/humanoid_motion_library_server.log \
  2>&1 &

MOTION_LIBRARY_PGID=$!

echo "MOTION_LIBRARY_PGID=$MOTION_LIBRARY_PGID"
echo "LOG=/tmp/humanoid_motion_library_server.log"

sleep 1


# ============================================================
# 09. MOTION ACTION EXECUTOR
# ============================================================

echo
echo "===== 09. START MOTION ACTION EXECUTOR ====="

setsid ros2 run \
  humanoid_motion_library \
  motion_action_executor \
  --ros-args \
  -p database_path:=/home/member1/robot_project/humanoid_robot/data/motion_library.db \
  > /tmp/humanoid_motion_action_executor.log \
  2>&1 &

MOTION_ACTION_EXECUTOR_PGID=$!

echo "MOTION_ACTION_EXECUTOR_PGID=$MOTION_ACTION_EXECUTOR_PGID"
echo "LOG=/tmp/humanoid_motion_action_executor.log"

sleep 1


# ============================================================
# 10. NANOPC COMPUTE MONITOR
# ============================================================

echo
echo "===== 10. NANOPC COMPUTE MONITOR ====="

rm -f /tmp/humanoid_nanopc_compute_monitor.pgid

setsid ros2 launch \
  humanoid_compute \
  nanopc_t6_compute.launch.py \
  > /tmp/humanoid_nanopc_compute_monitor.log \
  2>&1 &

NANOPC_COMPUTE_PGID=$!

printf '%s\n' \
  "$NANOPC_COMPUTE_PGID" \
  > /tmp/humanoid_nanopc_compute_monitor.pgid

echo "NANOPC_COMPUTE_PGID=$NANOPC_COMPUTE_PGID"
echo "NanoPC compute topic=/humanoid/compute/nanopc"
echo "LOG=/tmp/humanoid_nanopc_compute_monitor.log"

sleep 1


# ============================================================
# 11. CRITICAL STARTUP CHECK
# ============================================================

echo
echo "===== 11. CRITICAL STARTUP CHECK ====="

for NODE in \
  /controller_manager \
  /kinematic_com_estimator \
  /odom_com_fusion \
  /support_polygon_estimator \
  /joint_limit_checker_node \
  /position_trajectory_safety_gate_node \
  /motion_library_server \
  /motion_action_executor \
  /bms_driver_node \
  /bms_supervisor \
  /power_monitor_node
do
    COUNT="$(
      ros2 node list 2>/dev/null \
      | grep -Fxc "$NODE" \
      || true
    )"

    if [ "$COUNT" = "1" ]
    then
        echo "PASS: $NODE count=1"
    else
        echo "WARNING: $NODE count=$COUNT"
    fi
done


# ============================================================
# 12. CONTROLLERS
# ============================================================

echo
echo "===== 12. CONTROLLERS ====="

ros2 control list_controllers \
  || true


# ============================================================
# 13. PUBLIC ACTION
# ============================================================

echo
echo "===== 13. PUBLIC ACTION ====="

ros2 action info \
  /humanoid/control/follow_joint_trajectory \
  2>/dev/null \
  || true


# ============================================================
# 14. INTERNAL JTC ACTION
# ============================================================

echo
echo "===== 14. INTERNAL JTC ACTION ====="

ros2 action info \
  /position_trajectory_controller/follow_joint_trajectory \
  2>/dev/null \
  || true


# ============================================================
# 15. POSITION TRAJECTORY GATE STATUS
# ============================================================

echo
echo "===== 15. POSITION TRAJECTORY GATE STATUS ====="

timeout 3 ros2 topic echo \
  /humanoid/safety/position_trajectory_gate_status \
  std_msgs/msg/String \
  --once \
  --field data \
  2>/dev/null \
  || true


# ============================================================
# STARTUP COMPLETE
# ============================================================

echo
echo "============================================================"
echo " NanoPC T6 MUJOCO RUNTIME STARTUP COMPLETE"
echo "============================================================"

echo
echo "MuJoCo PGID:"
echo "  $MUJOCO_PGID"

echo
echo "Layer03 PGID:"
echo "  $LAYER03_PGID"

echo
echo "Contact PGID:"
echo "  $CONTACT_PGID"

echo
echo "CoM estimator PGID:"
echo "  $COM_ESTIMATOR_PGID"
echo "Odometry CoM fusion PGID:"
echo "  $ODOM_COM_FUSION_PGID"
echo "Support polygon PGID:"
echo "  $SUPPORT_POLYGON_PGID"
echo "Estimator topics:"
echo "  /humanoid/state/com"
echo "  /humanoid/state/com_odom"
echo "  /humanoid/state/support_polygon"

echo
echo "Fall detector PGID:"
echo "  $FALL_PGID"

echo
echo "Joint-limit checker PGID:"
echo "  $JOINT_LIMIT_PGID"

echo
echo "Safety gate PGID:"
echo "  $SAFETY_GATE_PGID"

echo
echo "Motion library PGID:"
echo "  $MOTION_LIBRARY_PGID"

echo
echo "Motion action executor PGID:"
echo "  $MOTION_ACTION_EXECUTOR_PGID"

echo
echo "NanoPC compute PGID:"
echo "  $NANOPC_COMPUTE_PGID"

echo
echo "BMS:"
echo "  /bms_driver_node"
echo "  /bms_supervisor"
echo "  /power_monitor_node"

echo
echo "Command path:"
echo "  motion_action_executor"
echo "      -> /humanoid/control/follow_joint_trajectory"
echo "      -> position_trajectory_safety_gate_node"
echo "      -> /position_trajectory_controller/follow_joint_trajectory"
echo "      -> position_trajectory_controller"

echo
echo "Startup only."
echo "Use separate test script for qualification."

echo
echo "Shutdown:"
echo "  /home/member1/robot_project/humanoid_robot/runtime/nanopc_cleanup.sh"

echo
echo "============================================================"
echo " STARTUP SCRIPT FINISHED"
echo "============================================================"

exit 0