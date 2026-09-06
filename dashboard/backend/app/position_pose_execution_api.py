"""Layer 05-03 Dashboard position-pose execution API.

This module is intentionally separate from the historical Dashboard 02
20-joint virtual pose execution adapter.

Path:

Dashboard
    -> HTTP
    -> /dashboard_bridge/position_trajectory/command
    -> Layer 05-03 ROS safety gate
    -> FollowJointTrajectory
    -> position_trajectory_controller

This adapter does NOT bypass the ROS-side Layer 05-03 safety contract.
"""

from __future__ import annotations

import json
import math
import shlex
import subprocess
import uuid

from fastapi import (
    APIRouter,
    HTTPException,
)

from pydantic import BaseModel


router = APIRouter(
    prefix="/api/motions",
    tags=[
        "position-pose-execution",
    ],
)


ROS_TOPIC = (
    "/dashboard_bridge/"
    "position_trajectory/command"
)


ROS_SETUP = (
    "source /opt/ros/humble/setup.bash"
    " && "
    "source "
    "/home/member1/robot_project/humanoid_robot/"
    "ros2_ws/install/setup.bash"
)


POSITION_COMMAND_JOINTS = (

    "left_hip_pitch_joint",
    "left_hip_roll_joint",
    "left_hip_yaw_joint",
    "left_knee_joint",
    "left_ankle_pitch_joint",
    "left_ankle_roll_joint",

    "right_hip_pitch_joint",
    "right_hip_roll_joint",
    "right_hip_yaw_joint",
    "right_knee_joint",
    "right_ankle_pitch_joint",
    "right_ankle_roll_joint",

    "waist_yaw_joint",

    "neck_yaw_joint",
    "neck_pitch_joint",

    "right_shoulder_pitch_joint",
    "right_shoulder_roll_joint",
    "right_shoulder_yaw_joint",
    "right_elbow_joint",

    "left_shoulder_pitch_joint",
    "left_shoulder_roll_joint",
    "left_shoulder_yaw_joint",
    "left_elbow_joint",
)


POSITION_COMMAND_JOINT_COUNT = len(
    POSITION_COMMAND_JOINTS
)


class PositionPoseExecuteRequest(
    BaseModel
):

    request_id: str | None = None

    pose_id: int | None = None

    pose_name: str | None = None

    joint_names: list[str]

    positions: list[float]

    transition_duration_sec: float


def _preflight(
    request: PositionPoseExecuteRequest,
):

    names = list(
        request.joint_names
    )

    positions = list(
        request.positions
    )


    if len(names) != POSITION_COMMAND_JOINT_COUNT:

        raise HTTPException(
            status_code=400,
            detail={
                "error":
                    "position_joint_count_invalid",

                "expected":
                    POSITION_COMMAND_JOINT_COUNT,

                "actual":
                    len(
                        names
                    ),
            },
        )


    if len(positions) != POSITION_COMMAND_JOINT_COUNT:

        raise HTTPException(
            status_code=400,
            detail={
                "error":
                    "position_count_invalid",

                "expected":
                    POSITION_COMMAND_JOINT_COUNT,

                "actual":
                    len(
                        positions
                    ),
            },
        )


    if tuple(names) != POSITION_COMMAND_JOINTS:

        raise HTTPException(
            status_code=400,
            detail={
                "error":
                    "position_joint_order_invalid",

                "expected":
                    list(
                        POSITION_COMMAND_JOINTS
                    ),

                "actual":
                    names,
            },
        )


    if len(set(names)) != len(names):

        raise HTTPException(
            status_code=400,
            detail={
                "error":
                    "duplicate_joint_names",
            },
        )


    duration = float(
        request.transition_duration_sec
    )


    if (
        not math.isfinite(
            duration
        )
        or
        duration <= 0.0
    ):

        raise HTTPException(
            status_code=400,
            detail={
                "error":
                    "transition_duration_invalid",
            },
        )


    normalized_positions = []


    for index, value in enumerate(
        positions
    ):

        position = float(
            value
        )


        if not math.isfinite(
            position
        ):

            raise HTTPException(
                status_code=400,
                detail={
                    "error":
                        "non_finite_position",

                    "joint":
                        POSITION_COMMAND_JOINTS[
                            index
                        ],
                },
            )


        normalized_positions.append(
            position
        )


    return {
        "joint_names":
            list(
                POSITION_COMMAND_JOINTS
            ),

        "positions":
            normalized_positions,

        "transition_duration_sec":
            duration,
    }


def _publish_ros_command(
    payload,
):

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
                    "position_trajectory_publish_timeout",
            },
        ) from exc


    if result.returncode != 0:

        raise HTTPException(
            status_code=503,
            detail={
                "error":
                    "position_trajectory_publish_failed",

                "stderr":
                    result.stderr[
                        -1500:
                    ],
            },
        )


@router.get(
    "/position-execution/status"
)
def position_execution_status():

    return {
        "ok":
            True,

        "chapter":
            "05-03",

        "control_mode":
            "POSITION",

        "joint_count":
            POSITION_COMMAND_JOINT_COUNT,

        "topic":
            ROS_TOPIC,

        "safety_gate":
            "dashboard_position_trajectory_client",

        "controller":
            "position_trajectory_controller",

        "simulation_only":
            True,

        "physical_output":
            False,

        "physical_hardware":
            "PENDING",
    }


@router.post(
    "/position/execute-pose"
)
def execute_position_pose(
    request: PositionPoseExecuteRequest,
):

    normalized = _preflight(
        request
    )


    request_id = (
        request.request_id
        or
        (
            "position-pose-api-"
            +
            uuid.uuid4().hex
        )
    )


    payload = {
        "request_id":
            request_id,

        "pose_id":
            request.pose_id,

        "pose_name":
            request.pose_name,

        "source":
            "DASHBOARD_MOTIONS_POSITION",

        "joint_names":
            normalized[
                "joint_names"
            ],

        "positions":
            normalized[
                "positions"
            ],

        "transition_duration_sec":
            normalized[
                "transition_duration_sec"
            ],

        "simulation_only":
            True,

        "physical_output":
            False,
    }


    _publish_ros_command(
        payload
    )


    return {
        "ok":
            True,

        "submitted":
            True,

        "request_id":
            request_id,

        "pose_id":
            request.pose_id,

        "pose_name":
            request.pose_name,

        "joint_count":
            POSITION_COMMAND_JOINT_COUNT,

        "transition_duration_sec":
            normalized[
                "transition_duration_sec"
            ],

        "ros_topic":
            ROS_TOPIC,

        "safety_gate":
            "dashboard_position_trajectory_client",

        "controller":
            "position_trajectory_controller",

        "simulation_only":
            True,

        "physical_output":
            False,
    }
