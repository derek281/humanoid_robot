#!/bin/bash

source /opt/ros/humble/setup.bash

if [ -f /home/member1/robot_project/humanoid_robot/ros2_ws/install/setup.bash ]
then
    source /home/member1/robot_project/humanoid_robot/ros2_ws/install/setup.bash
fi

export ROS_DOMAIN_ID=20
export ROS_LOCALHOST_ONLY=0

echo
echo "============================================================"
echo " WINDEVPC CLEANUP"
echo " EXACT LOCAL DASHBOARD PROCESS-GROUP CLEANUP"
echo "============================================================"


# ============================================================
# 00. PROTECT CURRENT TERMINAL
# ============================================================

CLEANUP_PID=$$

CLEANUP_PGID="$(
    ps -o pgid= -p "$CLEANUP_PID" \
    | tr -d ' '
)"

PARENT_PID=$PPID

PARENT_PGID="$(
    ps -o pgid= -p "$PARENT_PID" \
    | tr -d ' '
)"

echo
echo "===== 00. PROTECTED PROCESSES ====="
echo "cleanup_pid=$CLEANUP_PID"
echo "cleanup_pgid=$CLEANUP_PGID"
echo "parent_pid=$PARENT_PID"
echo "parent_pgid=$PARENT_PGID"


# ============================================================
# 01. CAPTURE CURRENT PROCESS TABLE
# ============================================================

echo
echo "===== 01. CAPTURE PROCESS TABLE ====="

PS_FILE="/tmp/windevpc_ps_${CLEANUP_PID}.txt"
MATCH_FILE="/tmp/windevpc_match_${CLEANUP_PID}.txt"
PGID_FILE="/tmp/windevpc_pgids_${CLEANUP_PID}.txt"
SAFE_PGID_FILE="/tmp/windevpc_safe_pgids_${CLEANUP_PID}.txt"

ps -eo pid=,ppid=,pgid=,args= \
    > "$PS_FILE"

: > "$MATCH_FILE"
: > "$PGID_FILE"
: > "$SAFE_PGID_FILE"


# ============================================================
# 02. DISCOVER KNOWN WINDEVPC PROCESSES
# ============================================================

echo
echo "===== 02. DISCOVER WINDEVPC PROCESSES ====="

python3 - \
    "$PS_FILE" \
    "$MATCH_FILE" \
    "$CLEANUP_PID" \
<<'PY'
import sys

ps_path = sys.argv[1]
match_path = sys.argv[2]
cleanup_pid = int(sys.argv[3])

patterns = (
    # FastAPI
    "uvicorn app.main:app",

    # Snapshot bridges
    "dashboard_realsense_rgb_snapshot",
    "dashboard_realsense_depth_snapshot",
    "dashboard_lidar_snapshot_bridge",
    "dashboard_imu_snapshot_bridge",
    "dashboard_microphone_snapshot_bridge",
    "dashboard_speaker_snapshot_bridge",
    "dashboard_bms_snapshot_bridge",

    # Perception dashboard bridges
    "dashboard_perception_snapshot_bridge",
    "dashboard_perception_debug_snapshot_bridge",

    # Compute dashboard bridges
    "dashboard_nanopc_compute_snapshot_bridge",
    "dashboard_jetson_compute_snapshot_bridge",

    # ENCOS dashboard observation
    "dashboard_encos_decoded_state_observer",

    # HTTP forwarders
    "dashboard_joint_state_http_forwarder",
    "dashboard_position_action_state_http_forwarder",
)

matches = []

with open(
    ps_path,
    "r",
    encoding="utf-8",
) as f:
    for raw in f:

        line = raw.rstrip()

        parts = line.split(
            None,
            3,
        )

        if len(parts) != 4:
            continue

        try:
            pid = int(parts[0])
            ppid = int(parts[1])
            pgid = int(parts[2])
        except ValueError:
            continue

        command = parts[3]

        if pid == cleanup_pid:
            continue

        if "windevpc_clean.sh" in command:
            continue

        if not any(
            pattern in command
            for pattern in patterns
        ):
            continue

        matches.append(
            (
                pid,
                ppid,
                pgid,
                command,
            )
        )

with open(
    match_path,
    "w",
    encoding="utf-8",
) as f:
    for pid, ppid, pgid, command in matches:
        f.write(
            f"{pid}|{ppid}|{pgid}|{command}\n"
        )

print(
    "LOCAL_WINDEVPC_PROCESS_COUNT="
    + str(len(matches))
)

for pid, ppid, pgid, command in matches:
    print()
    print(f"PID ={pid}")
    print(f"PPID={ppid}")
    print(f"PGID={pgid}")
    print(f"CMD ={command}")
PY


# ============================================================
# 03. UNIQUE PROCESS GROUPS
# ============================================================

echo
echo "===== 03. BUILD EXACT PGID LIST ====="

if [ -s "$MATCH_FILE" ]
then
    cut -d'|' -f3 "$MATCH_FILE" \
    | sort -n \
    | uniq \
    > "$PGID_FILE"
fi


while read -r PGID
do

    if [ -z "$PGID" ]
    then
        continue
    fi

    if [ "$PGID" = "$CLEANUP_PGID" ]
    then
        echo "[PROTECTED] cleanup PGID=$PGID"
        continue
    fi

    if [ "$PGID" = "$PARENT_PGID" ]
    then
        echo "[PROTECTED] terminal PGID=$PGID"
        continue
    fi

    echo "$PGID" >> "$SAFE_PGID_FILE"

    echo
    echo "[TARGET] PGID=$PGID"

    ps -eo pid,ppid,pgid,stat,args \
    | awk \
        -v pgid="$PGID" \
        '$3 == pgid'

done < "$PGID_FILE"


# ============================================================
# 04. SIGINT
# ============================================================

echo
echo "===== 04. SEND SIGINT ====="

if [ ! -s "$SAFE_PGID_FILE" ]
then
    echo "No WinDevPC process groups found."
else

    while read -r PGID
    do

        if kill -0 -- "-$PGID" 2>/dev/null
        then
            echo "SIGINT exact PGID=$PGID"

            kill -INT -- "-$PGID" \
                2>/dev/null \
                || true
        fi

    done < "$SAFE_PGID_FILE"

fi

sleep 3


# ============================================================
# 05. SIGTERM SURVIVORS
# ============================================================

echo
echo "===== 05. SEND SIGTERM TO SURVIVORS ====="

SURVIVOR_COUNT=0

while read -r PGID
do

    if [ -z "$PGID" ]
    then
        continue
    fi

    if kill -0 -- "-$PGID" 2>/dev/null
    then

        SURVIVOR_COUNT=$((SURVIVOR_COUNT + 1))

        echo "SIGTERM exact PGID=$PGID"

        kill -TERM -- "-$PGID" \
            2>/dev/null \
            || true
    fi

done < "$SAFE_PGID_FILE"

if [ "$SURVIVOR_COUNT" -eq 0 ]
then
    echo "No surviving process groups."
fi

sleep 3


# ============================================================
# 06. SIGKILL FINAL SURVIVORS
# ============================================================

echo
echo "===== 06. SIGKILL FINAL SURVIVORS ====="

FORCE_COUNT=0

while read -r PGID
do

    if [ -z "$PGID" ]
    then
        continue
    fi

    if kill -0 -- "-$PGID" 2>/dev/null
    then

        FORCE_COUNT=$((FORCE_COUNT + 1))

        echo "SIGKILL exact PGID=$PGID"

        kill -KILL -- "-$PGID" \
            2>/dev/null \
            || true
    fi

done < "$SAFE_PGID_FILE"

if [ "$FORCE_COUNT" -eq 0 ]
then
    echo "No force-stop required."
fi

sleep 2


# ============================================================
# 07. REMOVE STALE WINDEVPC PID / PGID FILES
# ============================================================

echo
echo "===== 07. REMOVE STALE RUNTIME OWNERSHIP FILES ====="

for DIRECTORY in \
    /home/member1/robot_project/humanoid_robot/dashboard/runtime \
    /tmp/humanoid_dashboard
do

    if [ ! -d "$DIRECTORY" ]
    then
        continue
    fi

    find "$DIRECTORY" \
        -maxdepth 1 \
        -type f \
        \( \
            -name '*.pid' \
            -o \
            -name '*.pgid' \
        \) \
        -print \
        -delete \
        2>/dev/null

done


# ============================================================
# 08. REFRESH ROS GRAPH
# ============================================================

echo
echo "===== 08. REFRESH ROS GRAPH ====="

ros2 daemon stop \
    >/dev/null 2>&1 \
    || true

sleep 1

ros2 daemon start \
    >/dev/null 2>&1 \
    || true

sleep 3


# ============================================================
# 09. VERIFY WITH FRESH PROCESS TABLE
# ============================================================

echo
echo "===== 09. VERIFY LOCAL WINDEVPC PROCESSES ====="

VERIFY_PS="/tmp/windevpc_verify_ps_${CLEANUP_PID}.txt"
VERIFY_MATCH="/tmp/windevpc_verify_match_${CLEANUP_PID}.txt"

ps -eo pid=,ppid=,pgid=,args= \
    > "$VERIFY_PS"

python3 - \
    "$VERIFY_PS" \
    "$VERIFY_MATCH" \
    "$CLEANUP_PID" \
<<'PY'
import sys

ps_path = sys.argv[1]
match_path = sys.argv[2]
cleanup_pid = int(sys.argv[3])

patterns = (
    "uvicorn app.main:app",
    "dashboard_realsense_rgb_snapshot",
    "dashboard_realsense_depth_snapshot",
    "dashboard_lidar_snapshot_bridge",
    "dashboard_imu_snapshot_bridge",
    "dashboard_microphone_snapshot_bridge",
    "dashboard_speaker_snapshot_bridge",
    "dashboard_bms_snapshot_bridge",
    "dashboard_perception_snapshot_bridge",
    "dashboard_perception_debug_snapshot_bridge",
    "dashboard_nanopc_compute_snapshot_bridge",
    "dashboard_jetson_compute_snapshot_bridge",
    "dashboard_encos_decoded_state_observer",
    "dashboard_joint_state_http_forwarder",
    "dashboard_position_action_state_http_forwarder",
)

matches = []

with open(
    ps_path,
    "r",
    encoding="utf-8",
) as f:
    for raw in f:

        line = raw.rstrip()

        parts = line.split(
            None,
            3,
        )

        if len(parts) != 4:
            continue

        try:
            pid = int(parts[0])
        except ValueError:
            continue

        command = parts[3]

        if pid == cleanup_pid:
            continue

        if "windevpc_clean.sh" in command:
            continue

        if any(
            pattern in command
            for pattern in patterns
        ):
            matches.append(
                line
            )

with open(
    match_path,
    "w",
    encoding="utf-8",
) as f:
    for line in matches:
        f.write(
            line + "\n"
        )

if matches:
    print(
        "REMAINING_LOCAL_WINDEVPC_PROCESS_COUNT="
        + str(len(matches))
    )

    for line in matches:
        print(
            line
        )
else:
    print(
        "PASS: no local WinDevPC dashboard processes remain"
    )
PY


# ============================================================
# 10. ROS NODE CHECK
# ============================================================

echo
echo "===== 10. DASHBOARD ROS NODE CHECK ====="

ros2 node list \
2>/dev/null \
| grep -E '^/dashboard_' \
|| true


# ============================================================
# 11. REQUIRED ZERO COUNTS
# ============================================================

echo
echo "===== 11. REQUIRED ZERO COUNTS ====="

for NODE in \
    /dashboard_encos_decoded_state_observer \
    /dashboard_encos_raw_calibration_commander \
    /dashboard_joint_state_http_forwarder \
    /dashboard_position_action_state_http_forwarder
do

    COUNT="$(
        ros2 node list \
        2>/dev/null \
        | grep -Fxc "$NODE" \
        || true
    )"

    echo "$NODE count=$COUNT"

done


# ============================================================
# 12. KEEP NANOPC BRIDGE OUT OF WINDEVPC CLEANUP
# ============================================================

echo
echo "===== 12. ENCOS RAW BRIDGE OWNERSHIP ====="

RAW_BRIDGE_COUNT="$(
    ros2 node list \
    2>/dev/null \
    | grep -Fxc \
        '/encos_raw_calibration_command_bridge' \
    || true
)"

echo \
"/encos_raw_calibration_command_bridge count=$RAW_BRIDGE_COUNT"

echo "This is NanoPC ENCOS ownership."
echo "windevpc_clean.sh does NOT terminate it."


# ============================================================
# 13. FINAL RESULT
# ============================================================

echo
echo "============================================================"

if [ -s "$VERIFY_MATCH" ]
then
    echo " WINDEVPC CLEANUP: CHECK REQUIRED"
else
    echo " WINDEVPC CLEANUP: PASS"
fi

echo
echo " Parent terminal PGID=$PARENT_PGID protected."
echo " Cleanup PGID=$CLEANUP_PGID protected."
echo
echo " NanoPC runtime NOT targeted."
echo " Jetson runtime NOT targeted."
echo
echo " No pkill."
echo " No killall."
echo " Exact discovered PGIDs only."
echo "============================================================"


rm -f \
    "$PS_FILE" \
    "$MATCH_FILE" \
    "$PGID_FILE" \
    "$SAFE_PGID_FILE" \
    "$VERIFY_PS" \
    "$VERIFY_MATCH"
