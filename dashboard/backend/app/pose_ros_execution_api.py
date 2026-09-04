"""Saved-pose -> WSL2 ROS execution adapter.

Dashboard 02-57.

Reads an existing saved pose from SQLite and submits its 20
position targets to the virtual ROS pose-execution backend.

No physical transport exists.
"""

from __future__ import annotations

import json
from pathlib import Path
import shlex
import sqlite3
import subprocess
import uuid

from fastapi import (
    APIRouter,
    HTTPException,
)


router=APIRouter(
    prefix="/api/motions",
    tags=[
        "pose-ros-execution",
    ],
)


DATABASE=(
    Path(__file__)
    .resolve()
    .parents[1]
    /
    "data"
    /
    "dashboard.db"
)


ROS_TOPIC=(
    "/dashboard_bridge/virtual/pose/execute_request"
)


ROS_SETUP=(
    "source /opt/ros/humble/setup.bash"
    " && "
    "source "
    "/home/member1/robot_project/humanoid_robot/"
    "ros2_ws/install/setup.bash"
)


CANONICAL_JOINTS=(

    "left_hip_yaw",
    "left_hip_roll",
    "left_hip_pitch",
    "left_knee",
    "left_ankle_pitch",
    "left_ankle_roll",

    "right_hip_yaw",
    "right_hip_roll",
    "right_hip_pitch",
    "right_knee",
    "right_ankle_pitch",
    "right_ankle_roll",

    "left_shoulder_pitch",
    "left_shoulder_roll",
    "left_elbow",

    "right_shoulder_pitch",
    "right_shoulder_roll",
    "right_elbow",

    "neck_yaw",
    "neck_pitch",
)


def _load_pose(
    pose_id:int,
):

    connection=sqlite3.connect(
        DATABASE
    )


    connection.row_factory=(
        sqlite3.Row
    )


    try:

        pose=connection.execute(
            """
            SELECT
                id,
                name,
                description,
                category,
                default_duration,
                version
            FROM poses
            WHERE id = ?
            """,
            (
                pose_id,
            ),
        ).fetchone()


        if pose is None:

            raise HTTPException(
                status_code=404,
                detail="pose_not_found",
            )


        rows=connection.execute(
            """
            SELECT
                joint_name,
                position,
                velocity,
                kp,
                kd,
                tau_ff
            FROM pose_joints
            WHERE pose_id = ?
            """,
            (
                pose_id,
            ),
        ).fetchall()


    finally:

        connection.close()


    joints={

        row[
            "joint_name"
        ]:
            row

        for row
        in rows
    }


    if set(
        joints
    ) != set(
        CANONICAL_JOINTS
    ):

        raise HTTPException(
            status_code=409,
            detail={
                "error":
                    "pose_joint_contract_invalid",

                "expected_joint_count":
                    20,

                "actual_joint_count":
                    len(
                        joints
                    ),
            },
        )


    positions=[

        float(
            joints[
                name
            ][
                "position"
            ]
        )

        for name
        in CANONICAL_JOINTS
    ]


    return (
        dict(
            pose
        ),
        positions,
    )


def _publish(
    payload,
):

    payload_json=json.dumps(
        payload,
        separators=(",", ":"),
    )


    ros_message=json.dumps(
        {
            "data":
                payload_json,
        },
        separators=(",", ":"),
    )


    command=(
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
            detail="pose_ros_publish_timeout",
        ) from exc


    if result.returncode != 0:

        raise HTTPException(
            status_code=503,
            detail={
                "error":
                    "pose_ros_publish_failed",

                "stderr":
                    result.stderr[
                        -1000:
                    ],
            },
        )


@router.get(
    "/pose-execution/status"
)
def pose_execution_status():

    return {
        "ok":
            True,

        "mode":
            "development_wsl2",

        "topic":
            ROS_TOPIC,

        "joint_count":
            20,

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
    "/poses/{pose_id}/execute-ros"
)
def execute_saved_pose(
    pose_id:int,
):

    pose,positions=(
        _load_pose(
            pose_id
        )
    )


    request_id=(
        "pose-api-"
        +
        uuid.uuid4().hex
    )


    _publish(
        {
            "request_id":
                request_id,

            "pose_id":
                pose[
                    "id"
                ],

            "pose_name":
                pose[
                    "name"
                ],

            "default_duration":
                pose[
                    "default_duration"
                ],

            "joint_names":
                list(
                    CANONICAL_JOINTS
                ),

            "positions":
                positions,

            "source":
                "DASHBOARD_POSE_LIBRARY",

            "simulation_only":
                True,

            "physical_output":
                False,
        }
    )


    return {
        "ok":
            True,

        "submitted":
            True,

        "request_id":
            request_id,

        "pose_id":
            pose[
                "id"
            ],

        "pose_name":
            pose[
                "name"
            ],

        "joint_count":
            20,

        "simulation_only":
            True,

        "physical_output":
            False,

        "physical_transport":
            False,

        "real_robot":
            False,
    }
