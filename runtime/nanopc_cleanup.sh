#!/bin/bash

echo
echo "============================================================"
echo " NanoPC T6 IMMEDIATE CLEANUP"
echo "============================================================"
echo

source /opt/ros/humble/setup.bash
source /home/member1/robot_project/humanoid_robot/ros2_ws/install/setup.bash

export ROS_DOMAIN_ID=20
export ROS_LOCALHOST_ONLY=0
export RMW_IMPLEMENTATION=rmw_fastrtps_cpp


kill_exact()
{
    PATTERN="$1"
    NAME="$2"

    PIDS="$(pgrep -f -- "$PATTERN" 2>/dev/null || true)"

    if [ -z "$PIDS" ]; then
        echo "PASS: $NAME already stopped"
        return
    fi

    for PID in $PIDS
    do
        if [ "$PID" = "$$" ] || [ "$PID" = "$PPID" ]; then
            continue
        fi

        echo "STOP: $NAME PID=$PID"

        kill -INT "$PID" 2>/dev/null || true
        kill -TERM "$PID" 2>/dev/null || true

        if kill -0 "$PID" 2>/dev/null; then
            kill -KILL "$PID" 2>/dev/null || true
        fi
    done
}


echo "===== STOP NANOPC RUNTIME ====="

kill_exact \
  '/home/member1/robot_project/humanoid_robot/ros2_ws/src/encos_driver/tools/encos_vcan_23_safe_pose_sim.py' \
  'ENCOS VCAN simulator'

kill_exact \
  'encos_nanopc_full23_vcan.launch.py' \
  'ENCOS ros2_control launch'

kill_exact \
  '/opt/ros/humble/lib/controller_manager/ros2_control_node' \
  'ros2_control_node'

kill_exact \
  'encos_raw_calibration_command_bridge' \
  'ENCOS calibration bridge'

kill_exact \
  'joint_state_broadcaster' \
  'joint state broadcaster'

kill_exact \
  'position_trajectory_controller' \
  'position trajectory controller'


kill_exact \
  'real_gx5_25.launch.py' \
  'GX5-25 launch'

kill_exact \
  '/home/member1/robot_project/humanoid_robot/ros2_ws/src/humanoid_imu/tools/pelvis_imu_virtual_fixture.py' \
  'virtual pelvis IMU fixture'

kill_exact \
  '/humanoid_imu/lib/humanoid_imu/pelvis_imu_broadcaster' \
  'pelvis IMU broadcaster'

kill_exact \
  '/humanoid_imu/lib/humanoid_imu/pelvis_imu_supervisor' \
  'pelvis IMU supervisor'

kill_exact \
  'microstrain_inertial_driver' \
  'MicroStrain driver'


kill_exact \
  '/humanoid_bms/lib/humanoid_bms/bms_driver' \
  'BMS driver'

kill_exact \
  '/humanoid_bms/lib/humanoid_bms/bms_supervisor' \
  'BMS supervisor'

kill_exact \
  '/humanoid_power_monitor/lib/humanoid_power_monitor/power_monitor_node' \
  'power monitor'


kill_exact \
  'asimov_complete_layer03_pipeline.launch.py' \
  'Layer03 pipeline'

kill_exact \
  'humanoid_state_input_router' \
  'state input router'

kill_exact \
  'humanoid_floating_base_estimator' \
  'floating base estimator'

kill_exact \
  'humanoid_odometry_publisher' \
  'odometry publisher'

kill_exact \
  'humanoid_odom_tf_publisher' \
  'odom TF publisher'

kill_exact \
  'humanoid_pelvis_tf_publisher' \
  'pelvis TF publisher'

kill_exact \
  'humanoid_pipeline_watchdog' \
  'pipeline watchdog'

kill_exact \
  'humanoid_state_aggregator' \
  'state aggregator'

kill_exact \
  'humanoid_state_to_joint_state' \
  'state-to-joint-state'

kill_exact \
  'asimov_robot_state_publisher' \
  'robot state publisher'


kill_exact \
  'contact_state_builder' \
  'contact estimator'

kill_exact \
  'fall_state_detector_node' \
  'fall detector'

kill_exact \
  'joint_limit_checker_node' \
  'joint limit checker'

kill_exact \
  'position_trajectory_safety_gate' \
  'position trajectory safety gate'

kill_exact \
  'motion_library_server' \
  'motion library server'

kill_exact \
  'motion_action_executor' \
  'motion action executor'

kill_exact \
  'nanopc_compute_monitor' \
  'NanoPC compute monitor'

kill_exact \
  '/futaba_driver_node' \
  'Futaba driver'

kill_exact \
  '/encos_calibration_diagnostics' \
  'ENCOS calibration diagnostics'

kill_exact \
  '/encos_calibration_runtime_node' \
  'ENCOS calibration runtime node'

kill_exact \
  '/encos_calibration_supervisor' \
  'ENCOS calibration supervisor'



echo
echo "===== KEEP VCAN ====="

ip -o link show dev vcan0 2>/dev/null || true
ip -o link show dev vcan1 2>/dev/null || true


echo
echo "===== FINAL ROS NODE LIST ====="

ros2 node list 2>/dev/null || true


echo
echo "============================================================"
echo " NanoPC CLEANUP COMPLETE"
echo "============================================================"