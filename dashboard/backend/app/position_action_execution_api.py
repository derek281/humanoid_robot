"""Layer 05-03 Dashboard multi-pose position-action HTTP adapter."""

from __future__ import annotations

import json
import shlex
import subprocess
import uuid

from fastapi import HTTPException

from pydantic import BaseModel


ROS_TOPIC = (
    "/dashboard_bridge/"
    "position_action/command"
)

REQUEST_TOPIC = (
    "/dashboard_bridge/"
    "position_action/command"
)

CANCEL_TOPIC = (
    "/dashboard_bridge/"
    "position_action/cancel"
)

ROS_SETUP = (
    "source /opt/ros/humble/setup.bash"
    " && "
    "source "
    "/home/member1/robot_project/humanoid_robot/"
    "ros2_ws/install/setup.bash"
)


class PositionActionStepRequest(
    BaseModel
):

    sequence: int

    pose_id: int | None = None

    pose_name: str

    joint_names: list[str]

    positions: list[float]

    transition_duration_sec: float


class PositionActionExecuteRequest(
    BaseModel
):

    request_id: str | None = None

    action_id: int | None = None

    action_name: str

    loopable: bool = False

    steps: list[
        PositionActionStepRequest
    ]


def _publish(
    payload,
    topic=None,
):
    if topic is None:
        topic = REQUEST_TOPIC

    payload_json = json.dumps(
        payload,
        separators=(
            ",",
            ":",
        ),
    )


    ros_message = json.dumps(
        {
            "data":
                payload_json,
        },
        separators=(
            ",",
            ":",
        ),
    )


    command = (
        ROS_SETUP
        +
        " && "
        "ros2 topic pub --once "
        +
        shlex.quote(
            ROS_TOPIC
        )
        +
        " std_msgs/msg/String "
        +
        shlex.quote(
            ros_message
        )
    )


    try:

        result = subprocess.run(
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
                    "position_action_publish_timeout",
            },
        ) from exc


    if result.returncode != 0:

        raise HTTPException(
            status_code=503,
            detail={
                "error":
                    "position_action_publish_failed",

                "stderr":
                    result.stderr[
                        -1500:
                    ],
            },
        )


def position_action_execution_status():

    return {
        "ok":
            True,

        "chapter":
            "05-03",

        "control_mode":
            "POSITION",

        "execution":
            "SEQUENTIAL_MULTI_POSE",

        "joint_count_per_pose":
            23,

        "topic":
            ROS_TOPIC,

        "action_executor":
            "dashboard_position_action_client",

        "single_pose_safety_gate":
            "dashboard_position_trajectory_client",

        "controller":
            "position_trajectory_controller",

        "execution_policy":
            "ONE_CYCLE_SEQUENTIAL",

        "simulation_only":
            True,

        "physical_output":
            False,
    }

class PositionActionCancelRequest(
    BaseModel,
):
    request_id: str = ""


def cancel_position_action(
    request: PositionActionCancelRequest,
):
    request_id = (
        request.request_id
        or
        ""
    )

    payload = {
        "request_id": request_id,
        "command": "CANCEL",
        "reason": "USER_CANCEL",
        "source": "DASHBOARD_MOTIONS_POSITION",
        "simulation_only": True,
        "physical_output": False,
    }

    _publish(
        payload,
        topic=CANCEL_TOPIC,
    )

    return {
        "ok": True,
        "cancel_requested": True,
        "request_id": request_id,
        "topic": CANCEL_TOPIC,
    }


def execute_position_action(
    request: PositionActionExecuteRequest,
):

    if len(
        request.steps
    ) == 0:

        raise HTTPException(
            status_code=400,
            detail={
                "error":
                    "position_action_has_no_steps",
            },
        )


    request_id = (
        request.request_id
        or
        (
            "position-action-api-"
            +
            uuid.uuid4().hex
        )
    )


    payload = {
        "request_id":
            request_id,

        "action_id":
            request.action_id,

        "action_name":
            request.action_name,

        "loopable":
            request.loopable,

        "execution_policy":
            "ONE_CYCLE_SEQUENTIAL",

        "source":
            "DASHBOARD_MOTIONS_POSITION",

        "steps": [
            {
                "sequence":
                    index + 1,

                "pose_id":
                    step.pose_id,

                "pose_name":
                    step.pose_name,

                "joint_names":
                    step.joint_names,

                "positions":
                    step.positions,

                "transition_duration_sec":
                    step.transition_duration_sec,
            }

            for index, step
            in enumerate(
                request.steps
            )
        ],

        "simulation_only":
            True,

        "physical_output":
            False,
    }


    _publish(
        payload
    )


    return {
        "ok":
            True,

        "submitted":
            True,

        "request_id":
            request_id,

        "action_id":
            request.action_id,

        "action_name":
            request.action_name,

        "step_count":
            len(
                request.steps
            ),

        "joint_count_per_pose":
            23,

        "execution_policy":
            "ONE_CYCLE_SEQUENTIAL",

        "ros_topic":
            ROS_TOPIC,

        "action_executor":
            "dashboard_position_action_client",

        "single_pose_safety_gate":
            "dashboard_position_trajectory_client",

        "controller":
            "position_trajectory_controller",

        "simulation_only":
            True,

        "physical_output":
            False,
    }
