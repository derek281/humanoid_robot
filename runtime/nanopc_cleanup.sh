#!/usr/bin/env bash

# ============================================================
# TERMINAL-SAFE NANO-PC RUNTIME CLEANUP
#
# HARD SAFETY RULES:
#
#   1. Never kill a process group.
#   2. Never use pkill -f.
#   3. Never use pgrep -f.
#   4. Never kill the current shell.
#   5. Never kill the parent shell.
#   6. Never kill an ancestor shell.
#   7. Only individually identified runtime PIDs are stopped.
#   8. No exit command is used.
#   9. The calling terminal is never targeted.
#  10. VCAN interfaces are not modified.
#
# This script must be executed as:
#
#   ./runtime/nanopc_cleanup.sh
#
# Do NOT source it.
# ============================================================


echo
echo "============================================================"
echo " NanoPC T6 TERMINAL-SAFE CLEANUP"
echo " INDIVIDUAL PID ONLY"
echo " NO PROCESS-GROUP KILL"
echo "============================================================"


SELF_PID="$$"
PROTECTED_PIDS="$SELF_PID"


# ============================================================
# 01. BUILD PROTECTED PROCESS LIST
# ============================================================

CUR="$PPID"

while [ -n "$CUR" ] && [ "$CUR" != "1" ]
do

    PROTECTED_PIDS="$PROTECTED_PIDS $CUR"

    NEXT="$(
        ps -o ppid= \
          -p "$CUR" \
          2>/dev/null |
        tr -d ' '
    )"

    if [ -z "$NEXT" ]
    then
        break
    fi

    if [ "$NEXT" = "$CUR" ]
    then
        break
    fi

    CUR="$NEXT"

done


echo
echo "===== PROTECTED PIDS ====="
echo "$PROTECTED_PIDS"


# ============================================================
# 02. PROTECTED PID TEST
# ============================================================

is_protected()
{
    local PID="$1"

    for SAFE_PID in $PROTECTED_PIDS
    do

        if [ "$PID" = "$SAFE_PID" ]
        then
            return 0
        fi

    done

    return 1
}


# ============================================================
# 03. IDENTIFY ONLY KNOWN ROBOT RUNTIME PROCESSES
# ============================================================

matches_runtime()
{
    local CMD="$1"

    case "$CMD" in

        *"/encos_vcan_23_safe_pose_sim.py"*)
            return 0
            ;;

        *"encos_nanopc_full23_vcan.launch.py"*)
            return 0
            ;;

        *"ros2_control_node"*)
            return 0
            ;;

        *"encos_raw_calibration_command_bridge"*)
            return 0
            ;;

        *"joint_state_broadcaster"*)
            return 0
            ;;

        *"position_trajectory_controller"*)
            return 0
            ;;

        *"real_gx5_25.launch.py"*)
            return 0
            ;;

        *"/pelvis_imu_virtual_fixture.py"*)
            return 0
            ;;

        *"pelvis_imu_broadcaster"*)
            return 0
            ;;

        *"pelvis_imu_supervisor"*)
            return 0
            ;;

        *"microstrain_inertial_driver"*)
            return 0
            ;;

        *"bms_driver"*)
            return 0
            ;;

        *"bms_supervisor"*)
            return 0
            ;;

        *"power_monitor_node"*)
            return 0
            ;;

        *"asimov_complete_layer03_pipeline.launch.py"*)
            return 0
            ;;

        *"humanoid_state_input_router"*)
            return 0
            ;;

        *"humanoid_floating_base_estimator"*)
            return 0
            ;;

        *"humanoid_odometry_publisher"*)
            return 0
            ;;

        *"humanoid_odom_tf_publisher"*)
            return 0
            ;;

        *"humanoid_pelvis_tf_publisher"*)
            return 0
            ;;

        *"humanoid_pipeline_watchdog"*)
            return 0
            ;;

        *"humanoid_state_aggregator"*)
            return 0
            ;;

        *"humanoid_state_to_joint_state"*)
            return 0
            ;;

        *"asimov_robot_state_publisher"*)
            return 0
            ;;

        *"contact_state_builder"*)
            return 0
            ;;

        *"fall_state_detector_node"*)
            return 0
            ;;

        *"joint_limit_checker_node"*)
            return 0
            ;;

        *"position_trajectory_safety_gate"*)
            return 0
            ;;

        *"motion_library_server"*)
            return 0
            ;;

        *"motion_action_executor"*)
            return 0
            ;;

        *"nanopc_compute_monitor"*)
            return 0
            ;;

        *"futaba_driver_node"*)
            return 0
            ;;

        *"encos_calibration_diagnostics"*)
            return 0
            ;;

        *"encos_calibration_runtime_node"*)
            return 0
            ;;

        *"encos_calibration_supervisor"*)
            return 0
            ;;

        *"odom_com_fusion"*)
            return 0
            ;;

        *"kinematic_com_estimator"*)
            return 0
            ;;

        *"mujoco_ros2_bridge"*)
            return 0
            ;;

        *"support_polygon_estimator"*)
            return 0
            ;;

        *"mujoco_ros2_control_node"*)
            return 0
            ;;

        *"mujoco_control_description_publisher"*)
            return 0
            ;;

        *"ros2 launch humanoid_mujoco"*)
            return 0
            ;;

        *)
            return 1
            ;;

    esac
}


# ============================================================
# 04. DISCOVER INDIVIDUAL PIDS
# ============================================================

RUNTIME_PIDS=""


while read -r PID CMD
do

    if [ -z "$PID" ]
    then
        continue
    fi

    if is_protected "$PID"
    then
        continue
    fi

    if matches_runtime "$CMD"
    then
        RUNTIME_PIDS="$RUNTIME_PIDS $PID"
    fi

done < <(
    ps -eo pid=,args=
)


# Remove duplicates.

RUNTIME_PIDS="$(
    printf '%s\n' "$RUNTIME_PIDS" |
    tr ' ' '\n' |
    awk '
        NF && !seen[$0]++
    '
)"


# ============================================================
# 05. SHOW TARGETS
# ============================================================

echo
echo "===== DISCOVERED INDIVIDUAL RUNTIME PIDS ====="


if [ -z "$RUNTIME_PIDS" ]
then

    echo "PASS: no matching runtime processes found"

else

    for PID in $RUNTIME_PIDS
    do

        echo
        echo "TARGET PID=$PID"

        ps \
          -o pid=,ppid=,args= \
          -p "$PID" \
          2>/dev/null ||
          true

    done

fi


# ============================================================
# 06. SEND SIGTERM TO INDIVIDUAL PIDS ONLY
# ============================================================

if [ -n "$RUNTIME_PIDS" ]
then

    echo
    echo "===== SEND SIGTERM TO INDIVIDUAL PIDS ====="

    for PID in $RUNTIME_PIDS
    do

        if is_protected "$PID"
        then
            echo "SKIP protected PID=$PID"
            continue
        fi

        if kill -0 "$PID" 2>/dev/null
        then

            echo "TERM PID=$PID"

            kill -TERM "$PID" \
              2>/dev/null ||
              true

        fi

    done

fi


# ============================================================
# 07. WAIT
# ============================================================

sleep 3


# ============================================================
# 08. FORCE STOP ONLY REMAINING INDIVIDUAL PIDS
# ============================================================

if [ -n "$RUNTIME_PIDS" ]
then

    echo
    echo "===== FORCE STOP REMAINING INDIVIDUAL PIDS ====="

    for PID in $RUNTIME_PIDS
    do

        if is_protected "$PID"
        then
            echo "SKIP protected PID=$PID"
            continue
        fi

        if kill -0 "$PID" 2>/dev/null
        then

            echo "KILL PID=$PID"

            kill -KILL "$PID" \
              2>/dev/null ||
              true

        fi

    done

fi


# ============================================================
# 09. FINAL VERIFICATION
# ============================================================

echo
echo "===== FINAL VERIFICATION ====="

REMAINING=0


for PID in $RUNTIME_PIDS
do

    if kill -0 "$PID" 2>/dev/null
    then

        echo
        echo "WARNING: PID=$PID still exists"

        ps \
          -o pid=,ppid=,args= \
          -p "$PID" \
          2>/dev/null ||
          true

        REMAINING=1

    fi

done


if [ "$REMAINING" -eq 0 ]
then

    echo
    echo "PASS: all individually targeted runtime PIDs stopped"

else

    echo
    echo "WARNING: one or more targeted PIDs remain"

fi


# ============================================================
# 10. TERMINAL SAFETY VERIFICATION
# ============================================================

echo
echo "===== TERMINAL SAFETY ====="


if kill -0 "$SELF_PID" 2>/dev/null
then
    echo "PASS: cleanup process is alive"
fi


if kill -0 "$PPID" 2>/dev/null
then
    echo "PASS: parent shell is alive"
else
    echo "WARNING: parent shell is no longer visible"
fi


echo
echo "============================================================"
echo " NanoPC CLEANUP COMPLETE"
echo " CURRENT TERMINAL WAS NOT TARGETED"
echo " NO PROCESS-GROUP SIGNALS WERE USED"
echo "============================================================"
