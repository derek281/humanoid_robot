"""Virtual action cancellation and software STOP API.

Dashboard 02-59.

USER CANCEL:
- cancels action sequencing,
- releases ACTION ownership,
- does not modify virtual safety permission.

SOFTWARE STOP:
- sets virtual motion_allowed=false,
- cancels action sequencing,
- leaves the system fail-closed.

This API does not control the physical E-stop.
"""

from __future__ import annotations

import json
import shlex
import subprocess

from fastapi import (
    APIRouter,
    HTTPException,
)


router=APIRouter(
    prefix="/api/motions",
    tags=[
        "action-ros-control",
    ],
)


CANCEL_TOPIC=(
    "/dashboard_bridge/virtual/action/cancel_request"
)


SAFETY_SERVICE=(
    "/dashboard_bridge/virtual/safety/set_motion_allowed"
)


ROS_SETUP=(
    "source /opt/ros/humble/setup.bash"
    " && "
    "source "
    "/home/member1/robot_project/humanoid_robot/"
    "ros2_ws/install/setup.bash"
)


def _run(
    command,
):

    try:

        result=subprocess.run(
            [
                "/bin/bash",
                "-lc",
                command,
            ],
            text=True,
            capture_output=True,
            timeout=8.0,
        )


    except subprocess.TimeoutExpired as exc:

        raise HTTPException(
            status_code=503,
            detail="virtual_ros_command_timeout",
        ) from exc


    if result.returncode != 0:

        raise HTTPException(
            status_code=503,
            detail={
                "error":
                    "virtual_ros_command_failed",

                "returncode":
                    result.returncode,

                "stderr":
                    result.stderr[
                        -1000:
                    ],
            },
        )


    return result


def _publish_cancel(
    reason,
):

    payload=json.dumps(
        {
            "command":
                "CANCEL",

            "reason":
                reason,

            "source":
                "DASHBOARD",

            "simulation_only":
                True,

            "physical_output":
                False,
        },
        separators=(
            ",",
            ":",
        ),
    )


    message=json.dumps(
        {
            "data":
                payload,
        },
        separators=(
            ",",
            ":",
        ),
    )


    command=(
        ROS_SETUP
        +
        " && "
        "ros2 topic pub --once "
        +
        shlex.quote(
            CANCEL_TOPIC
        )
        +
        " std_msgs/msg/String "
        +
        shlex.quote(
            message
        )
    )


    _run(
        command
    )


def _set_virtual_motion_allowed_false():

    command=(
        ROS_SETUP
        +
        " && "
        "ros2 service call "
        +
        shlex.quote(
            SAFETY_SERVICE
        )
        +
        " std_srvs/srv/SetBool "
        +
        shlex.quote(
            "{data: false}"
        )
    )


    _run(
        command
    )


@router.get(
    "/action-stop/status"
)
def action_stop_status():

    return {
        "ok":
            True,

        "cancel_topic":
            CANCEL_TOPIC,

        "software_stop_behavior":
            "BLOCK_AND_CANCEL",

        "controller_stop_behavior":
            "HOLD_LAST_VIRTUAL_TARGET",

        "simulation_only":
            True,

        "physical_output":
            False,

        "physical_transport":
            False,

        "physical_estop_affected":
            False,

        "real_robot":
            False,
    }


@router.post(
    "/actions/cancel-ros"
)
def cancel_current_action():

    _publish_cancel(
        "USER_CANCEL"
    )


    return {
        "ok":
            True,

        "cancel_requested":
            True,

        "reason":
            "USER_CANCEL",

        "safety_permission_changed":
            False,

        "simulation_only":
            True,

        "physical_output":
            False,

        "physical_estop_affected":
            False,
    }


@router.post(
    "/software-stop/ros"
)
def software_stop_ros():

    # Dashboard 02 WSL2 development adapter:
    #
    # Deliver cancellation first so the action sequencer is
    # stopped before another timed step can be submitted.
    #
    # This adapter invokes separate ros2 CLI processes, whose
    # discovery/startup latency is much greater than a native
    # ROS publisher/service client.
    #
    # Physical transport remains disabled.
    _publish_cancel(
        "SOFTWARE_STOP"
    )


    # Then latch the virtual software-safety gate fail-closed.
    _set_virtual_motion_allowed_false()


    return {
        "ok":
            True,

        "software_stop":
            True,

        "motion_allowed":
            False,

        "action_cancel_requested":
            True,

        "controller_stop_behavior":
            "HOLD_LAST_VIRTUAL_TARGET",

        "simulation_only":
            True,

        "physical_output":
            False,

        "physical_transport":
            False,

        "physical_estop_affected":
            False,

        "physical_estop_reset":
            False,

        "real_robot":
            False,
    }
