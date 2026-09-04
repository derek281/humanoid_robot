"""Dashboard 02-55 WSL2 virtual walking API.

Browser
    -> FastAPI
    -> local ROS 2 virtual walking request topic

This module has no physical transport or actuator authority.
"""

from __future__ import annotations

import json
import shlex
import subprocess

from fastapi import (
    APIRouter,
    HTTPException,
)

from pydantic import (
    BaseModel,
    Field,
)


router=APIRouter(
    prefix="/api/walking/ros",
    tags=[
        "walking-ros",
    ],
)


TOPIC=(
    "/dashboard_bridge/virtual/walking/request"
)


ROS_SETUP=(
    "source /opt/ros/humble/setup.bash"
    " && "
    "source "
    "/home/member1/robot_project/humanoid_robot/"
    "ros2_ws/install/setup.bash"
)


class WalkingCommandRequest(
    BaseModel
):

    linear_x:float=Field(
        ge=-0.50,
        le=0.50,
    )

    linear_y:float=Field(
        ge=-0.30,
        le=0.30,
    )

    angular_z:float=Field(
        ge=-1.00,
        le=1.00,
    )


def _publish_ros_string(
    payload:dict,
):

    # The inner String payload.
    payload_json=json.dumps(
        payload,
        separators=(
            ",",
            ":",
        ),
    )


    # JSON is also valid YAML, so this is a robust message
    # argument for `ros2 topic pub`.
    ros_message=json.dumps(
        {
            "data":
                payload_json,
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
            TOPIC
        )
        +
        " std_msgs/msg/String "
        +
        shlex.quote(
            ros_message
        )
    )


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
            detail={
                "error":
                    "virtual_ros_publish_timeout",

                "simulation_only":
                    True,

                "physical_output":
                    False,
            },
        ) from exc


    if result.returncode != 0:

        raise HTTPException(
            status_code=503,
            detail={
                "error":
                    "virtual_ros_publish_failed",

                "returncode":
                    result.returncode,

                "stderr":
                    result.stderr[
                        -1000:
                    ],

                "simulation_only":
                    True,

                "physical_output":
                    False,
            },
        )


    return {
        "ok":
            True,

        "topic":
            TOPIC,

        "simulation_only":
            True,

        "physical_output":
            False,

        "physical_transport":
            False,

        "real_robot":
            False,
    }


@router.get(
    "/status"
)
def walking_ros_status():

    return {
        "ok":
            True,

        "mode":
            "development_wsl2",

        "topic":
            TOPIC,

        "command_limits":{
            "linear_x":[
                -0.50,
                0.50,
            ],

            "linear_y":[
                -0.30,
                0.30,
            ],

            "angular_z":[
                -1.00,
                1.00,
            ],
        },

        "simulation_only":
            True,

        "physical_output":
            False,

        "physical_transport":
            False,

        "real_robot":
            False,
    }


@router.post(
    "/command"
)
def walking_ros_command(
    request:WalkingCommandRequest,
):

    return _publish_ros_string(
        {
            "command":
                "WALK",

            "linear_x":
                request.linear_x,

            "linear_y":
                request.linear_y,

            "angular_z":
                request.angular_z,

            "source":
                "DASHBOARD_FRONTEND",

            "simulation_only":
                True,

            "physical_output":
                False,
        }
    )


@router.post(
    "/stop"
)
def walking_ros_stop():

    return _publish_ros_string(
        {
            "command":
                "STOP",

            "source":
                "DASHBOARD_FRONTEND",

            "simulation_only":
                True,

            "physical_output":
                False,
        }
    )
