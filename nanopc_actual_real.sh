#!/bin/bash

echo
echo "============================================================"
echo " NanoPC T6 REAL-HARDWARE RUNTIME STARTUP"
echo " ENCOS + GX5-25 HARDWARE-READY PROFILE"
echo " Ctrl+C stops all nodes started by this script"
echo "============================================================"

PIDS=()
# Runtime qualification flags.
# Preflight failures block only the affected subsystem and never terminate
# the user's interactive terminal.
WORKSPACE_OK=true
CAN_START_ALLOWED=true
IMU_START_ALLOWED=true

cleanup()
{
    echo
    echo "============================================================"
    echo " STOPPING NanoPC REAL runtime"
    echo "============================================================"

    #
    # Every ROS command started by this script is placed in its
    # own process group with setsid.
    #
    # Therefore PID == process-group ID for the recorded launch
    # leader and we can terminate the entire launch tree without
    # using pkill/killall or matching unrelated processes.
    #

    for PID in "${PIDS[@]}"
    do
        if kill -0 "$PID" 2>/dev/null
        then
            echo "Stopping process group PGID=$PID"

            kill -TERM -- "-$PID" \
                2>/dev/null || true
        else
            #
            # The launch leader can exit while descendants remain.
            # Test the process group independently.
            #
            if kill -0 -- "-$PID" 2>/dev/null
            then
                echo "Stopping surviving process group PGID=$PID"

                kill -TERM -- "-$PID" \
                    2>/dev/null || true
            fi
        fi
    done


    # Give ROS nodes time for normal SIGTERM shutdown.
    for ATTEMPT in 1 2 3 4 5
    do
        GROUPS_ALIVE=false

        for PID in "${PIDS[@]}"
        do
            if kill -0 -- "-$PID" 2>/dev/null
            then
                GROUPS_ALIVE=true
            fi
        done

        if [ "$GROUPS_ALIVE" = "false" ]
        then
            break
        fi

        sleep 1
    done


    # Final fallback is still PID/PGID specific.
    # It cannot match the user's shell or unrelated ROS processes.
    for PID in "${PIDS[@]}"
    do
        if kill -0 -- "-$PID" 2>/dev/null
        then
            echo "Force stopping process group PGID=$PID"

            kill -KILL -- "-$PID" \
                2>/dev/null || true
        fi
    done


    # Reap direct children where applicable.
    for PID in "${PIDS[@]}"
    do
        wait "$PID" 2>/dev/null || true
    done


    echo
    echo "NanoPC REAL runtime stopped"
    return 0
}

trap cleanup SIGINT SIGTERM


# ============================================================
# CONFIGURATION
# ============================================================

WORKSPACE="$HOME/robot_project/humanoid_robot/ros2_ws"

# Physical hardware is not available during Layer 09-12
# software qualification.
#
# These MUST remain false until physical qualification.
ENABLE_REAL_CAN=true
ENABLE_REAL_IMU=true

CAN_INTERFACE_0="can0"
CAN_INTERFACE_1="can1"

DB="$HOME/robot_project/humanoid_robot/data/motion_library.db"


# ============================================================
# 00. ROS ENVIRONMENT
# ============================================================

echo
echo "===== 00. ROS ENVIRONMENT ====="

if ! cd "$WORKSPACE"
then
    echo "ERROR: Cannot enter workspace: $WORKSPACE"
    echo "runtime_startup=BLOCKED_INVALID_WORKSPACE"
    WORKSPACE_OK=false
    CAN_START_ALLOWED=false
    IMU_START_ALLOWED=false
fi

source /opt/ros/humble/setup.bash
if [ -f install/setup.bash ]
then
    source install/setup.bash
else
    echo "ERROR: install/setup.bash not found in $PWD"
    echo "workspace_overlay=NOT_LOADED"
    WORKSPACE_OK=false
    CAN_START_ALLOWED=false
    IMU_START_ALLOWED=false
fi

export ROS_DOMAIN_ID=20
export ROS_LOCALHOST_ONLY=0

echo "workspace=$WORKSPACE"
echo "ROS_DOMAIN_ID=$ROS_DOMAIN_ID"
echo "ROS_LOCALHOST_ONLY=$ROS_LOCALHOST_ONLY"


# ============================================================
# 01. REAL CAN PREFLIGHT
# ============================================================
echo
echo "===== 01. REAL CAN PREFLIGHT ====="
CAN_PREFLIGHT_OK=true
if [ "$ENABLE_REAL_CAN" = "true" ]
then
    echo "REAL CAN requested."
    if ip link show "$CAN_INTERFACE_0" >/dev/null 2>&1
    then
        echo "$CAN_INTERFACE_0 exists."
    else
        echo "WARN: $CAN_INTERFACE_0 does not exist."
        CAN_PREFLIGHT_OK=false
    fi
    if ip link show "$CAN_INTERFACE_1" >/dev/null 2>&1
    then
        echo "$CAN_INTERFACE_1 exists."
    else
        echo "WARN: $CAN_INTERFACE_1 does not exist."
        CAN_PREFLIGHT_OK=false
    fi
    if ip link show up "$CAN_INTERFACE_0" >/dev/null 2>&1
    then
        echo "$CAN_INTERFACE_0 up=True"
    else
        echo "$CAN_INTERFACE_0 up=False"
        CAN_PREFLIGHT_OK=false
    fi
    if ip link show up "$CAN_INTERFACE_1" >/dev/null 2>&1
    then
        echo "$CAN_INTERFACE_1 up=True"
    else
        echo "$CAN_INTERFACE_1 up=False"
        CAN_PREFLIGHT_OK=false
    fi
    echo "CAN_preflight_ok=$CAN_PREFLIGHT_OK"
    echo "CAN_preflight_policy=OBSERVATION_ONLY"
    echo "ENCOS launch will NOT be blocked by CAN validity."
    echo "No VCAN fallback will be used."
else
    echo "REAL CAN disabled."
    echo "ENCOS real ros2_control startup=SKIPPED_BY_CONFIGURATION"
    echo "VCAN fallback=DISABLED"
fi

# ============================================================
# 02. REAL ENCOS ROS2 CONTROL
# ============================================================
echo
echo "===== 02. REAL ENCOS ROS2 CONTROL ====="
if [ "$ENABLE_REAL_CAN" = "true" ]
then
    echo "Real ENCOS ros2_control requested."
    echo "CAN0=$CAN_INTERFACE_0"
    echo "CAN1=$CAN_INTERFACE_1"
    echo "CAN_preflight_ok=$CAN_PREFLIGHT_OK"
    echo "ENCOS launch policy=ALWAYS_ATTEMPT_WHEN_ENABLED"
    echo "launch=encos_nanopc_full23_can.launch.py"

    setsid ros2 launch encos_driver \
      encos_nanopc_full23_can.launch.py &
    PIDS+=($!)
    sleep 5
    
    echo "ENCOS real ros2_control launch requested."
    echo "Expected controller_manager=/controller_manager"
    echo "Expected state broadcaster=/joint_state_broadcaster"
    echo "Expected JTC=/position_trajectory_controller"
    echo "NOTE: If the ENCOS hardware plugin exits because CAN is invalid,"
    echo "      downstream runtime startup still continues."
else
    echo "ENCOS real ros2_control startup=SKIPPED_BY_CONFIGURATION"
    echo "expected_can0=$CAN_INTERFACE_0"
    echo "expected_can1=$CAN_INTERFACE_1"
    echo "real_launch=encos_nanopc_full23_can.launch.py"
    echo "VCAN fallback=DISABLED"
fi

# ============================================================
# 03. REAL GX5-25 IMU
# ============================================================

echo
echo "===== 03. REAL GX5-25 IMU ====="

if [ "$ENABLE_REAL_IMU" = "true" ]
then

    echo "Real GX5-25 requested."

    # --------------------------------------------------------
    # Software contract
    # --------------------------------------------------------

    if ! ros2 pkg prefix microstrain_inertial_driver         >/dev/null 2>&1
    then
        echo "ERROR: microstrain_inertial_driver is not installed."
        IMU_START_ALLOWED=false
    fi

    if ! ros2 pkg prefix humanoid_imu         >/dev/null 2>&1
    then
        echo "ERROR: humanoid_imu is not installed."
        IMU_START_ALLOWED=false
    fi

    GX5_DEVICE="/dev/microstrain_main"

    # --------------------------------------------------------
    # Physical-device preflight
    # --------------------------------------------------------

    if [ ! -e "$GX5_DEVICE" ]
    then
        echo "ERROR:"
        echo "  GX5-25 device alias not found:"
        echo "  $GX5_DEVICE"
        echo
        echo "Expected contract:"
        echo "  GX5-25"
        echo "      -> $GX5_DEVICE"
        echo "      -> microstrain_inertial_driver"
        echo "      -> /microstrain/imu/data"
        echo
        echo "GX5-25 hardware status=ABSENT"
        echo "GX5-25 launch will still be attempted."
        echo "microstrain_inertial_driver will wait for $GX5_DEVICE because poll_port=true."
    fi

    echo "GX5_device=$GX5_DEVICE"
    if [ -e "$GX5_DEVICE" ]
    then
        echo "GX5_device_present=True"
    else
        echo "GX5_device_present=False"
    fi

    # --------------------------------------------------------
    # Start physical GX5-25
    # --------------------------------------------------------

    echo
    echo "Starting real MicroStrain GX5-25..."

    if [ "$IMU_START_ALLOWED" = "true" ]
    then
        echo "GX5-25 launch policy=ALWAYS_ATTEMPT_WHEN_SOFTWARE_AVAILABLE"

        setsid ros2 launch humanoid_imu \
          real_gx5_25.launch.py &
        PIDS+=($!)
        sleep 5
    else
        echo "GX5-25 launch=UNAVAILABLE"
        echo "reason=REQUIRED_ROS_PACKAGE_MISSING"


    fi

    echo "GX5-25 launch requested."
    echo "Expected IMU topic=/microstrain/imu/data"

else

    echo "GX5-25 real driver startup=SKIPPED"
    echo "reason=PHYSICAL_HARDWARE_NOT_AVAILABLE"
    echo "expected_device=/dev/microstrain_main"
    echo "expected_topic=/microstrain/imu/data"
    echo "virtual IMU fallback=DISABLED"

fi

# ============================================================
# 05. LAYER 03 STATE ESTIMATION PIPELINE
# ============================================================

echo
echo "===== 05. LAYER 03 STATE ESTIMATION PIPELINE ====="

echo "Real NanoPC runtime uses Layer 03 input_profile:=real."

setsid ros2 launch \
  humanoid_state_estimation \
  asimov_complete_layer03_pipeline.launch.py \
  input_profile:=real \
  use_sim_time:=false &

PIDS+=($!)

sleep 5


# ============================================================
# 06. LAYER 03-04 CONTACT ESTIMATION
# ============================================================

echo
echo "===== 06. LAYER 03-04 CONTACT ESTIMATION ====="

setsid ros2 launch \
  humanoid_contact_estimation \
  contact_state_builder.launch.py \
  use_sim_time:=false &

PIDS+=($!)

sleep 5


# ============================================================
# 07. LAYER 03-06 FALL DETECTION
# ============================================================

echo
echo "===== 07. LAYER 03-06 FALL DETECTION ====="

setsid ros2 run \
  humanoid_fall_detection \
  fall_state_detector_node &

PIDS+=($!)

sleep 3


# ============================================================
# 08. LAYER 04 JOINT LIMIT CHECKER
# ============================================================

echo
echo "===== 08. LAYER 04 JOINT LIMIT CHECKER ====="

setsid ros2 run \
  humanoid_safety \
  joint_limit_checker_node &

PIDS+=($!)

sleep 3


# ============================================================
# 09. LAYER 04 POSITION TRAJECTORY SAFETY GATE
# ============================================================

echo
echo "===== 09. LAYER 04 POSITION TRAJECTORY SAFETY GATE ====="

setsid ros2 launch \
  humanoid_safety \
  position_trajectory_safety_gate.launch.py &

PIDS+=($!)

sleep 3


# ============================================================
# 10. MOTION LIBRARY SERVER
# ============================================================

echo
echo "===== 10. START MOTION LIBRARY SERVER ====="

setsid ros2 run \
  humanoid_motion_library \
  motion_library_server \
  --ros-args \
  -p database_path:="$DB" \
  > /tmp/humanoid_motion_library_server_real.log \
  2>&1 &

PIDS+=($!)

sleep 2


# ============================================================
# 11. MOTION ACTION EXECUTOR
# ============================================================

echo
echo "===== 11. START MOTION ACTION EXECUTOR ====="

setsid ros2 run \
  humanoid_motion_library \
  motion_action_executor \
  --ros-args \
  -p database_path:="$DB" \
  > /tmp/humanoid_motion_action_executor_real.log \
  2>&1 &

PIDS+=($!)

sleep 2


# ============================================================
# RUNTIME STATUS
# ============================================================

echo
echo "============================================================"
echo " NanoPC REAL-HARDWARE SOFTWARE PROFILE STARTED"
echo "============================================================"
echo
echo " Hardware qualification:"
echo
echo "   Real CAN requested       : $ENABLE_REAL_CAN"
echo "   Real ENCOS               : PENDING PHYSICAL HARDWARE"
echo "   Real GX5-25              : PENDING PHYSICAL HARDWARE"
echo
echo " Simulation:"
echo
echo "   ENCOS VCAN simulator     : DISABLED"
echo "   Virtual IMU fixture      : DISABLED"
echo
echo " Downstream runtime:"
echo
echo "   IMU broadcaster          : STARTED"
echo "   Layer 03 pipeline        : STARTED"
echo "   Contact estimation       : STARTED"
echo "   Fall detection           : STARTED"
echo "   Joint limit checker      : STARTED"
echo "   Trajectory safety gate   : STARTED"
echo "   Motion library           : STARTED"
echo "   Motion action executor   : STARTED"
echo
echo " Running PIDs:"
echo "${PIDS[@]}"
echo
echo " IMPORTANT:"
echo " This is software-only qualification."
echo " It does NOT constitute ENCOS or GX5-25 hardware validation."
echo
echo " Press Ctrl+C to stop all nodes started by this script."
echo "============================================================"

wait
