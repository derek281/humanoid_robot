#!/usr/bin/env bash
# Terminal-safe process helpers.
# No pkill -f / killall is used.

RUNTIME_PIDS=()
RUNTIME_NAMES=()
RUNTIME_CLEANED=0

runtime_refuse_sourcing()
{
    if [ "${BASH_SOURCE[1]}" != "$0" ]; then
        return 0
    fi
}

runtime_add_pid()
{
    local pid="$1"
    local name="$2"

    RUNTIME_PIDS+=("$pid")
    RUNTIME_NAMES+=("$name")

    echo "[STARTED] $name pid=$pid"
}

runtime_cleanup()
{
    if [ "$RUNTIME_CLEANED" -eq 1 ]; then
        return
    fi

    RUNTIME_CLEANED=1

    echo
    echo "============================================================"
    echo " STOPPING PROCESSES STARTED BY THIS RUNTIME SCRIPT"
    echo "============================================================"

    local i pid name

    for ((i=${#RUNTIME_PIDS[@]}-1; i>=0; i--)); do
        pid="${RUNTIME_PIDS[$i]}"
        name="${RUNTIME_NAMES[$i]}"

        if kill -0 "$pid" 2>/dev/null; then
            echo "[SIGINT] $name pid=$pid"
            kill -INT "$pid" 2>/dev/null || true
        fi
    done

    for _ in $(seq 1 20); do
        local alive=0

        for pid in "${RUNTIME_PIDS[@]}"; do
            if kill -0 "$pid" 2>/dev/null; then
                alive=1
                break
            fi
        done

        [ "$alive" -eq 0 ] && break
        sleep 0.25
    done

    for ((i=${#RUNTIME_PIDS[@]}-1; i>=0; i--)); do
        pid="${RUNTIME_PIDS[$i]}"
        name="${RUNTIME_NAMES[$i]}"

        if kill -0 "$pid" 2>/dev/null; then
            echo "[SIGTERM] $name pid=$pid"
            kill -TERM "$pid" 2>/dev/null || true
        fi
    done

    wait 2>/dev/null || true

    echo "[PASS] runtime cleanup complete"
    echo "TERMINAL_ALIVE=YES"
}

runtime_install_trap()
{
    trap runtime_cleanup INT TERM EXIT
}

runtime_require_command()
{
    local name="$1"

    if command -v "$name" >/dev/null 2>&1; then
        echo "[PASS] command: $name"
        return 0
    fi

    echo "[FAIL] command missing: $name"
    return 1
}

runtime_require_ros_package()
{
    local package="$1"

    if ros2 pkg prefix "$package" >/dev/null 2>&1; then
        echo "[PASS] ROS package: $package"
        return 0
    fi

    echo "[FAIL] ROS package missing: $package"
    return 1
}

runtime_has_executable()
{
    local package="$1"
    local executable="$2"

    ros2 pkg executables "$package" 2>/dev/null \
      | awk '{print $2}' \
      | grep -Fxq "$executable"
}

runtime_start()
{
    local name="$1"
    local logfile="$2"
    shift 2

    echo
    echo "[START] $name"
    echo "[LOG]   $logfile"
    printf '[CMD]  '
    printf '%q ' "$@"
    echo

    "$@" > >(tee "$logfile") 2>&1 &

    local pid=$!
    runtime_add_pid "$pid" "$name"

    sleep 0.25

    if ! kill -0 "$pid" 2>/dev/null; then
        echo "[FAIL] $name exited immediately"
        return 1
    fi

    return 0
}

runtime_start_ros_run_if_available()
{
    local package="$1"
    local executable="$2"
    local name="$3"
    local logfile="$4"
    shift 4

    if ! runtime_has_executable "$package" "$executable"; then
        echo "[SKIP] executable not installed: $package $executable"
        return 0
    fi

    runtime_start \
      "$name" \
      "$logfile" \
      ros2 run "$package" "$executable" "$@"
}

runtime_launch_file_exists()
{
    local package="$1"
    local launch_file="$2"
    local prefix

    prefix="$(ros2 pkg prefix "$package" 2>/dev/null)" || return 1

    [ -e "$prefix/share/$package/launch/$launch_file" ]
}

runtime_start_launch_if_available()
{
    local package="$1"
    local launch_file="$2"
    local name="$3"
    local logfile="$4"
    shift 4

    if ! runtime_launch_file_exists "$package" "$launch_file"; then
        echo "[SKIP] launch file not installed: $package/$launch_file"
        return 0
    fi

    runtime_start \
      "$name" \
      "$logfile" \
      ros2 launch "$package" "$launch_file" "$@"
}

runtime_wait_forever()
{
    echo
    echo "Runtime is active."
    echo "Press Ctrl+C to stop only processes started by this script."
    echo

    while true; do
        sleep 1

        local pid
        for pid in "${RUNTIME_PIDS[@]}"; do
            if ! kill -0 "$pid" 2>/dev/null; then
                echo "[WARN] a managed child process exited: pid=$pid"
            fi
        done
    done
}

runtime_guard_no_humanoid_bringup()
{
    # This is a documentation/runtime contract marker. The machine-level
    # scripts in this bundle must not call humanoid_bringup launch files.
    return 0
}
