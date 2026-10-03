#!/bin/bash

# ============================================================
# SHARED RUNTIME STARTUP CHECKS
#
# Sourced by the NanoPC startup scripts:
#
#   source "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")/runtime_checks.sh"
#
# Do NOT execute it directly.
#
# Node checks use a fresh graph snapshot (--no-daemon) so nodes from
# a previous run that already exited are never reported as alive.
#
# Every failed check is recorded. The startup script calls
# runtime_finish at the end, which exits non-zero when any check
# failed.
# ============================================================


: "${READY_TIMEOUT_SEC:=90}"
: "${GRAPH_SPIN_TIME_SEC:=2}"

RUNTIME_FAILURES=""
RUNTIME_FAILURE_COUNT=0


runtime_fail()
{
    echo "FAIL: $1"

    RUNTIME_FAILURES="${RUNTIME_FAILURES}  $1"$'\n'
    RUNTIME_FAILURE_COUNT=$((RUNTIME_FAILURE_COUNT + 1))
}


runtime_node_snapshot()
{
    ros2 node list \
      --no-daemon \
      --spin-time "$GRAPH_SPIN_TIME_SEC" \
      2>/dev/null \
      || true
}


# ------------------------------------------------------------
# Abort before starting anything when a runtime already owns the
# ROS domain. A second safety gate would serve the same public
# action as the first one.
# ------------------------------------------------------------

runtime_require_clean_domain()
{
    local SNAPSHOT
    local NODE
    local FOUND=""

    SNAPSHOT="$(runtime_node_snapshot)"

    for NODE in "$@"
    do
        if printf '%s\n' "$SNAPSHOT" | grep -Fxq "$NODE"
        then
            FOUND="$FOUND $NODE"
        fi
    done

    if [ -n "$FOUND" ]
    then
        echo
        echo "ABORT: a runtime is already running on ROS_DOMAIN_ID=$ROS_DOMAIN_ID"
        echo "Already visible:$FOUND"
        echo
        echo "Stop it first:"
        echo "  $RUNTIME_DIR/nanopc_cleanup.sh"
        exit 1
    fi

    echo "PASS: no existing runtime on ROS_DOMAIN_ID=$ROS_DOMAIN_ID"
}


# ------------------------------------------------------------
# Wait until every node is visible exactly once.
#
#   runtime_wait_for_nodes TIMEOUT_SEC /node_a /node_b ...
# ------------------------------------------------------------

runtime_wait_for_nodes()
{
    local TIMEOUT_SEC="$1"
    shift

    local DEADLINE=$((SECONDS + TIMEOUT_SEC))
    local SNAPSHOT
    local NODE
    local COUNT
    local PENDING

    while true
    do
        SNAPSHOT="$(runtime_node_snapshot)"
        PENDING=0

        for NODE in "$@"
        do
            COUNT="$(printf '%s\n' "$SNAPSHOT" | grep -Fxc "$NODE" || true)"

            if [ "$COUNT" -gt 1 ]
            then
                runtime_fail "$NODE count=$COUNT (duplicate runtime)"
                return 1
            fi

            if [ "$COUNT" -eq 0 ]
            then
                PENDING=1
            fi
        done

        if [ "$PENDING" -eq 0 ] || [ "$SECONDS" -ge "$DEADLINE" ]
        then
            break
        fi

        sleep 1
    done

    local RESULT=0

    for NODE in "$@"
    do
        COUNT="$(printf '%s\n' "$SNAPSHOT" | grep -Fxc "$NODE" || true)"

        if [ "$COUNT" = "1" ]
        then
            echo "PASS: $NODE count=1"
        else
            runtime_fail "$NODE not visible after ${TIMEOUT_SEC}s"
            RESULT=1
        fi
    done

    return "$RESULT"
}


# ------------------------------------------------------------
# Wait until every controller reports state=active.
#
#   runtime_wait_for_controllers TIMEOUT_SEC controller_a ...
# ------------------------------------------------------------

runtime_controller_table()
{
    # list_controllers colours its output even when piped.
    timeout 15 ros2 control list_controllers \
      2>/dev/null \
      | sed 's/\x1b\[[0-9;]*m//g' \
      || true
}


runtime_wait_for_controllers()
{
    local TIMEOUT_SEC="$1"
    shift

    local DEADLINE=$((SECONDS + TIMEOUT_SEC))
    local TABLE
    local CONTROLLER
    local STATE
    local PENDING

    while true
    do
        TABLE="$(runtime_controller_table)"
        PENDING=0

        for CONTROLLER in "$@"
        do
            STATE="$(
              printf '%s\n' "$TABLE" \
              | awk -v name="$CONTROLLER" '$1 == name { print $NF }'
            )"

            if [ "$STATE" != "active" ]
            then
                PENDING=1
            fi
        done

        if [ "$PENDING" -eq 0 ] || [ "$SECONDS" -ge "$DEADLINE" ]
        then
            break
        fi

        sleep 2
    done

    printf '%s\n' "$TABLE"
    echo

    local RESULT=0

    for CONTROLLER in "$@"
    do
        STATE="$(
          printf '%s\n' "$TABLE" \
          | awk -v name="$CONTROLLER" '$1 == name { print $NF }'
        )"

        if [ "$STATE" = "active" ]
        then
            echo "PASS: $CONTROLLER active"
        else
            runtime_fail "$CONTROLLER state=${STATE:-missing} after ${TIMEOUT_SEC}s"
            RESULT=1
        fi
    done

    return "$RESULT"
}


# ------------------------------------------------------------
# Wait until an action has at least one server.
#
#   runtime_wait_for_action TIMEOUT_SEC /action/name
# ------------------------------------------------------------

runtime_wait_for_action()
{
    local TIMEOUT_SEC="$1"
    local ACTION="$2"

    local DEADLINE=$((SECONDS + TIMEOUT_SEC))
    local SERVERS

    while true
    do
        SERVERS="$(
          timeout 10 ros2 action info "$ACTION" 2>/dev/null \
          | awk -F': ' '/^Action servers:/ { print $2 }'
        )"

        if [ "${SERVERS:-0}" -ge 1 ] || [ "$SECONDS" -ge "$DEADLINE" ]
        then
            break
        fi

        sleep 2
    done

    if [ "${SERVERS:-0}" -ge 1 ]
    then
        echo "PASS: $ACTION servers=$SERVERS"
        return 0
    fi

    runtime_fail "$ACTION has no action server after ${TIMEOUT_SEC}s"
    return 1
}


# ------------------------------------------------------------
# Print the overall result and exit.
#
#   runtime_finish "NanoPC T6 MUJOCO RUNTIME"
# ------------------------------------------------------------

runtime_finish()
{
    local NAME="$1"

    echo
    echo "============================================================"

    if [ "$RUNTIME_FAILURE_COUNT" -eq 0 ]
    then
        echo " $NAME STARTUP COMPLETE"
        echo "============================================================"
        exit 0
    fi

    echo " $NAME STARTUP FAILED ($RUNTIME_FAILURE_COUNT check(s))"
    echo "============================================================"
    echo
    printf '%s' "$RUNTIME_FAILURES"
    echo
    echo "Check the logs listed above, then stop the partial runtime:"
    echo "  $RUNTIME_DIR/nanopc_cleanup.sh"
    exit 1
}
