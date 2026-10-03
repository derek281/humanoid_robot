#!/bin/bash

echo "============================================================"
echo " NanoPC T6 ACTUAL VCAN RUNTIME STARTUP"
echo " STARTUP ONLY"
echo "============================================================"

# ============================================================
# 00. ROS ENVIRONMENT
# ============================================================

echo
echo "===== 00. ROS ENVIRONMENT ====="

# Resolved before any cd: BASH_SOURCE may be a relative path.
RUNTIME_DIR="$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")"

cd /home/member1/robot_project/humanoid_robot/ros2_ws

source /opt/ros/humble/setup.bash
source /home/member1/robot_project/humanoid_robot/ros2_ws/install/setup.bash

export ROS_DOMAIN_ID=20
export ROS_LOCALHOST_ONLY=0
export RMW_IMPLEMENTATION=rmw_fastrtps_cpp

echo "ROS_DOMAIN_ID=$ROS_DOMAIN_ID"
echo "ROS_LOCALHOST_ONLY=$ROS_LOCALHOST_ONLY"
echo "RMW_IMPLEMENTATION=$RMW_IMPLEMENTATION"

if ! source "$RUNTIME_DIR/runtime_checks.sh"
then
    echo "ERROR: $RUNTIME_DIR/runtime_checks.sh could not be loaded."
    exit 1
fi

echo "READY_TIMEOUT_SEC=$READY_TIMEOUT_SEC"


# ============================================================
# 00A. EXISTING RUNTIME CHECK
# ============================================================

echo
echo "===== 00A. EXISTING RUNTIME CHECK ====="

runtime_require_clean_domain \
  /controller_manager \
  /position_trajectory_safety_gate_node \
  /motion_action_executor


# ============================================================
# 00-01. SET VCAN INTERFACES
# ============================================================

echo
echo "============================================================"
echo " 00-01. Set the VCAN interfaces"
echo "============================================================"
echo

sudo modprobe vcan

if ! ip link show vcan0 >/dev/null 2>&1; then
    sudo ip link add vcan0 type vcan
fi

if ! ip link show vcan1 >/dev/null 2>&1; then
    sudo ip link add vcan1 type vcan
fi

sudo ip link set vcan0 up
sudo ip link set vcan1 up

echo
echo "===== VCAN STATUS ====="

ip -details link show vcan0
ip -details link show vcan1


# ============================================================
# 00-02. START ENCOS VCAN SAFE-POSE SIMULATOR
# ============================================================

echo
echo "============================================================"
echo " 00-02. Start ENCOS VCAN safe-pose simulator"
echo "============================================================"
echo

python3 \
  /home/member1/robot_project/humanoid_robot/ros2_ws/src/encos_driver/tools/encos_vcan_23_safe_pose_sim.py \
  > /tmp/encos_nanopc_full23_can.log \
  2>&1 < /dev/null &

echo "ENCOS VCAN simulator launcher PID=$!"

sleep 5


# ============================================================
# 01. START ENCOS VCAN ROS2 CONTROL
# ============================================================

echo
echo "===== 01. START ENCOS VCAN ROS2 CONTROL ====="

ros2 launch \
  encos_driver \
  encos_nanopc_full23_vcan.launch.py \
  > /tmp/encos_nanopc_full23_vcan.log \
  2>&1 < /dev/null &

echo "ENCOS VCAN ros2_control launcher PID=$!"

sleep 5

echo
echo "Waiting for /controller_manager..."

if ! runtime_wait_for_nodes 60 /controller_manager
then
    echo
    echo "ABORT: ENCOS ros2_control did not start."
    echo
    tail -n 50 /tmp/encos_nanopc_full23_vcan.log 2>/dev/null || true
    runtime_finish "NanoPC T6 ACTUAL VCAN RUNTIME"
fi


# ============================================================
# 02. REAL GX5-25 / VIRTUAL IMU FALLBACK
# ============================================================

echo
echo "============================================================"
echo " 02. REAL GX5-25 / VIRTUAL IMU FALLBACK"
echo "============================================================"
echo

echo "[IMU] Trying real GX5-25..."

ros2 launch \
  humanoid_imu \
  real_gx5_25.launch.py \
  > /tmp/real_gx5_25.log \
  2>&1 < /dev/null &

echo "Real GX5-25 launcher PID=$!"

echo
echo "[IMU] Checking /microstrain/imu/data..."

if timeout 4 ros2 topic echo \
  /microstrain/imu/data \
  sensor_msgs/msg/Imu \
  --once \
  >/tmp/real_gx5_25_probe.log \
  2>&1
then

    echo
    echo "PASS: REAL GX5-25 IMU DATA AVAILABLE"
    echo "IMU_SOURCE=REAL_GX5_25"

else

    echo
    echo "WARNING: Real GX5-25 IMU data unavailable."
    echo "Switching to virtual IMU fallback."

    #
    # Stop only real-IMU processes.
    #

    for PID in $(pgrep -f 'real_gx5_25.launch.py' 2>/dev/null || true)
    do
        kill -KILL "$PID" 2>/dev/null || true
    done

    for PID in $(pgrep -f 'microstrain_inertial_driver' 2>/dev/null || true)
    do
        kill -KILL "$PID" 2>/dev/null || true
    done

    for PID in $(pgrep -f '/humanoid_imu/lib/humanoid_imu/pelvis_imu_broadcaster' 2>/dev/null || true)
    do
        kill -KILL "$PID" 2>/dev/null || true
    done

    for PID in $(pgrep -f '/humanoid_imu/lib/humanoid_imu/pelvis_imu_supervisor' 2>/dev/null || true)
    do
        kill -KILL "$PID" 2>/dev/null || true
    done


    echo
    echo "[IMU] Starting virtual IMU fixture..."

    python3 \
      /home/member1/robot_project/humanoid_robot/ros2_ws/src/humanoid_imu/tools/pelvis_imu_virtual_fixture.py \
      > /tmp/pelvis_imu_virtual_fixture.log \
      2>&1 < /dev/null &

    echo "Virtual IMU fixture PID=$!"


    echo
    echo "[IMU] Starting pelvis IMU broadcaster..."

    ros2 run \
      humanoid_imu \
      pelvis_imu_broadcaster \
      > /tmp/pelvis_imu_broadcaster.log \
      2>&1 < /dev/null &

    echo "Pelvis IMU broadcaster launcher PID=$!"


    echo
    echo "[IMU] Starting pelvis IMU supervisor..."

    ros2 run \
      humanoid_imu \
      pelvis_imu_supervisor \
      > /tmp/pelvis_imu_supervisor.log \
      2>&1 < /dev/null &

    echo "Pelvis IMU supervisor launcher PID=$!"

    echo
    echo "IMU_SOURCE=VIRTUAL_FALLBACK"

fi


echo
echo "===== IMU STATUS ====="

ros2 node list \
  2>/dev/null \
  | grep -E \
  '/pelvis_imu_broadcaster|/pelvis_imu_supervisor|/pelvis_imu_virtual_fixture|/microstrain/microstrain_inertial_driver' \
  || true

echo
echo "===== IMU INPUT TOPIC ====="

ros2 topic info \
  /microstrain/imu/data \
  2>/dev/null \
  || true

echo

# ============================================================
# 03. LAYER 02-11 PHYSICAL BMS RUNTIME
# ============================================================

echo
echo "===== 03. LAYER 02-11 — START PHYSICAL BMS ====="

echo
echo "[START] BMS I2C Driver"

ros2 run \
  humanoid_bms \
  bms_driver \
  --ros-args \
  --params-file \
  /home/member1/robot_project/humanoid_robot/ros2_ws/src/humanoid_bms/config/bms_i2c.yaml \
  > /tmp/humanoid_bms_driver.log \
  2>&1 < /dev/null &

echo "BMS driver launcher PID=$!"


echo
echo "[START] BMS Supervisor"

ros2 run \
  humanoid_bms \
  bms_supervisor \
  --ros-args \
  --params-file \
  /home/member1/robot_project/humanoid_robot/ros2_ws/src/humanoid_bms/config/bms_supervisor.yaml \
  > /tmp/humanoid_bms_supervisor.log \
  2>&1 < /dev/null &

echo "BMS supervisor launcher PID=$!"


echo
echo "[START] Power Monitor"

ros2 run \
  humanoid_power_monitor \
  power_monitor_node \
  --ros-args \
  --params-file \
  /home/member1/robot_project/humanoid_robot/ros2_ws/src/humanoid_power_monitor/config/power_monitor.yaml \
  > /tmp/humanoid_power_monitor.log \
  2>&1 < /dev/null &

echo "Power monitor launcher PID=$!"

sleep 2


echo
echo "===== BMS STARTUP CHECK ====="

if ros2 node list 2>/dev/null | grep -Fxq '/bms_driver_node'
then
    echo "PASS: /bms_driver_node"
else
    echo "WARNING: /bms_driver_node not visible yet"
fi

if ros2 node list 2>/dev/null | grep -Fxq '/bms_supervisor'
then
    echo "PASS: /bms_supervisor"
else
    echo "WARNING: /bms_supervisor not visible yet"
fi

if ros2 node list 2>/dev/null | grep -Fxq '/power_monitor_node'
then
    echo "PASS: /power_monitor_node"
else
    echo "WARNING: /power_monitor_node not visible yet"
fi


# ============================================================
# 04. LAYER 03 STATE ESTIMATION PIPELINE
# ============================================================

echo
echo "===== 04. LAYER 03 STATE ESTIMATION PIPELINE ====="

ros2 launch \
  humanoid_state_estimation \
  asimov_complete_layer03_pipeline.launch.py \
  input_profile:=real \
  use_sim_time:=false \
  > /tmp/layer03_real.log \
  2>&1 < /dev/null &

echo "Layer03 launcher PID=$!"
echo "LOG=/tmp/layer03_real.log"

sleep 5


# ============================================================
# 05. LAYER 03-04 CONTACT ESTIMATION
# ============================================================

echo
echo "===== 05. LAYER 03-04 CONTACT ESTIMATION ====="

ros2 launch \
  humanoid_contact_estimation \
  contact_state_builder.launch.py \
  use_sim_time:=false \
  > /tmp/contact_estimation_real.log \
  2>&1 < /dev/null &

echo "Contact estimator launcher PID=$!"
echo "LOG=/tmp/contact_estimation_real.log"

sleep 3


# ============================================================
# 06. LAYER 03-06 FALL DETECTION
# ============================================================

echo
echo "===== 06. LAYER 03-06 FALL DETECTION ====="

ros2 run \
  humanoid_fall_detection \
  fall_state_detector_node \
  > /tmp/fall_detector_real.log \
  2>&1 < /dev/null &

echo "Fall detector launcher PID=$!"
echo "LOG=/tmp/fall_detector_real.log"

sleep 3


# ============================================================
# 07. LAYER 04 JOINT LIMIT CHECKER
# ============================================================

echo
echo "===== 07. LAYER 04 JOINT LIMIT CHECKER ====="

ros2 run \
  humanoid_safety \
  joint_limit_checker_node \
  > /tmp/joint_limit_checker_real.log \
  2>&1 < /dev/null &

echo "Joint-limit checker launcher PID=$!"
echo "LOG=/tmp/joint_limit_checker_real.log"

sleep 3


# ============================================================
# 08. LAYER 04 POSITION TRAJECTORY SAFETY GATE
# ============================================================

echo
echo "===== 08. LAYER 04 POSITION TRAJECTORY SAFETY GATE ====="

ros2 launch \
  humanoid_safety \
  position_trajectory_safety_gate.launch.py \
  > /tmp/position_trajectory_safety_gate_real.log \
  2>&1 < /dev/null &

echo "Safety gate launcher PID=$!"
echo "LOG=/tmp/position_trajectory_safety_gate_real.log"

sleep 3


# ============================================================
# 08-01. ENCOS CALIBRATION RUNTIME STACK
# ============================================================

echo
echo "============================================================"
echo " 08-01. ENCOS CALIBRATION RUNTIME STACK"
echo "============================================================"

#
# Startup order:
#
#   1. calibration runtime
#   2. calibration supervisor
#   3. calibration diagnostics
#
# Requirements already started above:
#
#   /joint_states
#   joint-limit checker
#   position trajectory safety gate
#   /humanoid/control/follow_joint_trajectory
#

echo
echo "[CALIBRATION] Starting runtime node..."

if ros2 node list 2>/dev/null | \
   grep -Fxq '/encos_calibration_runtime_node'
then
    echo "INFO: /encos_calibration_runtime_node already running"
else
    ros2 run \
      encos_calibration_runtime \
      encos_calibration_runtime_node \
      > /tmp/encos_calibration_runtime.log \
      2>&1 < /dev/null &

    ENCOS_CALIBRATION_RUNTIME_PID=$!

    echo "ENCOS calibration runtime PID=$ENCOS_CALIBRATION_RUNTIME_PID"
    echo "LOG=/tmp/encos_calibration_runtime.log"
fi

sleep 2


echo
echo "[CALIBRATION] Starting supervisor node..."

if ros2 node list 2>/dev/null | \
   grep -Fxq '/encos_calibration_supervisor'
then
    echo "INFO: /encos_calibration_supervisor already running"
else
    ros2 run \
      encos_calibration_supervisor \
      encos_calibration_supervisor_node \
      > /tmp/encos_calibration_supervisor.log \
      2>&1 < /dev/null &

    ENCOS_CALIBRATION_SUPERVISOR_PID=$!

    echo "ENCOS calibration supervisor PID=$ENCOS_CALIBRATION_SUPERVISOR_PID"
    echo "LOG=/tmp/encos_calibration_supervisor.log"
fi

sleep 2


echo
echo "[CALIBRATION] Starting diagnostics node..."

if ros2 node list 2>/dev/null | \
   grep -Fxq '/encos_calibration_diagnostics'
then
    echo "INFO: /encos_calibration_diagnostics already running"
else
    ros2 run \
      encos_calibration_diagnostics \
      encos_calibration_diagnostics_node \
      > /tmp/encos_calibration_diagnostics.log \
      2>&1 < /dev/null &

    ENCOS_CALIBRATION_DIAGNOSTICS_PID=$!

    echo "ENCOS calibration diagnostics PID=$ENCOS_CALIBRATION_DIAGNOSTICS_PID"
    echo "LOG=/tmp/encos_calibration_diagnostics.log"
fi

sleep 3


echo
echo "===== ENCOS CALIBRATION NODE CHECK ====="

for NODE in \
  /encos_calibration_runtime_node \
  /encos_calibration_supervisor \
  /encos_calibration_diagnostics
do
    if ros2 node list 2>/dev/null | grep -Fxq "$NODE"
    then
        echo "PASS: $NODE"
    else
        echo "WARNING: $NODE not visible"
    fi
done


echo
echo "===== ENCOS CALIBRATION SERVICE CHECK ====="

for SRV in \
  /humanoid/calibration/get_status \
  /humanoid/calibration/get_database \
  /humanoid/calibration/session/start \
  /humanoid/calibration/session/end \
  /humanoid/calibration/apply_step \
  /humanoid/calibration/save \
  /humanoid/calibration/backup \
  /humanoid/calibration/restore \
  /humanoid/calibration/rollback \
  /humanoid/calibration/reset_joint
do
    if ros2 service list 2>/dev/null | grep -Fxq "$SRV"
    then
        echo "PASS: $SRV"
    else
        echo "WARNING: $SRV not visible"
    fi
done


echo
echo "===== ENCOS CALIBRATION TOPICS ====="

ros2 topic list -t 2>/dev/null | \
grep '^/humanoid/calibration/' \
|| true


echo
echo "===== ENCOS CALIBRATION LOG TAILS ====="

echo
echo "--- runtime ---"
tail -20 /tmp/encos_calibration_runtime.log \
  2>/dev/null || true

echo
echo "--- supervisor ---"
tail -20 /tmp/encos_calibration_supervisor.log \
  2>/dev/null || true

echo
echo "--- diagnostics ---"
tail -20 /tmp/encos_calibration_diagnostics.log \
  2>/dev/null || true


# ============================================================
# 09. MOTION LIBRARY SERVER
# ============================================================

echo
echo "===== 09. MOTION LIBRARY SERVER ====="

ros2 run \
  humanoid_motion_library \
  motion_library_server \
  --ros-args \
  -p database_path:=/home/member1/robot_project/humanoid_robot/data/motion_library.db \
  > /tmp/humanoid_motion_library_server_real.log \
  2>&1 < /dev/null &

echo "Motion library launcher PID=$!"
echo "LOG=/tmp/humanoid_motion_library_server_real.log"

sleep 2


# ============================================================
# 10. MOTION ACTION EXECUTOR
# ============================================================

echo
echo "===== 10. MOTION ACTION EXECUTOR ====="

ros2 run \
  humanoid_motion_library \
  motion_action_executor \
  --ros-args \
  -p database_path:=/home/member1/robot_project/humanoid_robot/data/motion_library.db \
  > /tmp/humanoid_motion_action_executor_real.log \
  2>&1 < /dev/null &

echo "Motion executor launcher PID=$!"
echo "LOG=/tmp/humanoid_motion_action_executor_real.log"

sleep 2


# ============================================================
# 11. NANOPC COMPUTE MONITOR
# ============================================================

echo
echo "===== 11. NANOPC COMPUTE MONITOR ====="

ros2 launch \
  humanoid_compute \
  nanopc_t6_compute.launch.py \
  > /tmp/humanoid_nanopc_compute_monitor.log \
  2>&1 < /dev/null &

echo "NanoPC compute launcher PID=$!"

echo "NanoPC compute topic=/humanoid/compute/nanopc"
echo "LOG=/tmp/humanoid_nanopc_compute_monitor.log"


# ============================================================
# 12. CRITICAL STARTUP CHECK
# ============================================================

echo
echo "===== 12. CRITICAL STARTUP CHECK ====="

runtime_wait_for_nodes "$READY_TIMEOUT_SEC" \
  /controller_manager \
  /pelvis_imu_broadcaster \
  /humanoid_state_input_router \
  /humanoid_floating_base_estimator \
  /humanoid_pipeline_watchdog \
  /humanoid_state_aggregator \
  /contact_state_builder_node \
  /fall_state_detector_node \
  /joint_limit_checker_node \
  /position_trajectory_safety_gate_node \
  /encos_calibration_runtime_node \
  /encos_calibration_supervisor \
  /encos_calibration_diagnostics \
  /motion_library_server \
  /motion_action_executor \
  /bms_driver_node \
  /bms_supervisor \
  /power_monitor_node \
  || true


echo
echo "===== 12A. CONTROLLERS ====="

runtime_wait_for_controllers "$READY_TIMEOUT_SEC" \
  joint_state_broadcaster \
  position_trajectory_controller \
  || true


echo
echo "===== 12B. COMMAND ACTIONS ====="

runtime_wait_for_action "$READY_TIMEOUT_SEC" \
  /humanoid/control/follow_joint_trajectory \
  || true

runtime_wait_for_action "$READY_TIMEOUT_SEC" \
  /position_trajectory_controller/follow_joint_trajectory \
  || true


runtime_finish "NanoPC T6 ACTUAL VCAN RUNTIME"
