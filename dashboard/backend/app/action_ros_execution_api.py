"""Saved action -> virtual ROS execution adapter.

Dashboard 02-58.

The loader tolerates several historical action_steps column names,
but always emits one canonical 20-joint pose target per step.
"""

from __future__ import annotations

import json
import math
from pathlib import Path
import shlex
import sqlite3
import subprocess
import uuid

from fastapi import (
    APIRouter,
    HTTPException,
    Query,
)


router=APIRouter(
    prefix="/api/motions",
    tags=[
        "action-ros-execution",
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
    "/dashboard_bridge/virtual/action/execute_request"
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


def _columns(
    connection,
    table,
):

    return {

        row[
            1
        ]

        for row
        in connection.execute(
            f"PRAGMA table_info({table})"
        ).fetchall()
    }


def _choose_column(
    available,
    candidates,
):

    for candidate in candidates:

        if candidate in available:

            return candidate


    return None


def _load_pose(
    connection,
    pose_id,
):

    pose=connection.execute(
        """
        SELECT id, name
        FROM poses
        WHERE id = ?
        """,
        (
            pose_id,
        ),
    ).fetchone()


    if pose is None:

        raise HTTPException(
            status_code=409,
            detail={
                "error":
                    "action_references_missing_pose",

                "pose_id":
                    pose_id,
            },
        )


    rows=connection.execute(
        """
        SELECT
            joint_name,
            position
        FROM pose_joints
        WHERE pose_id = ?
        """,
        (
            pose_id,
        ),
    ).fetchall()


    positions_by_name={

        str(
            row[
                "joint_name"
            ]
        ):
            float(
                row[
                    "position"
                ]
            )

        for row
        in rows
    }


    if set(
        positions_by_name
    ) != set(
        CANONICAL_JOINTS
    ):

        raise HTTPException(
            status_code=409,
            detail={
                "error":
                    "action_pose_joint_contract_invalid",

                "pose_id":
                    pose_id,

                "actual_joint_count":
                    len(
                        positions_by_name
                    ),
            },
        )


    return {
        "pose_id":
            int(
                pose[
                    "id"
                ]
            ),

        "pose_name":
            str(
                pose[
                    "name"
                ]
            ),

        "joint_names":
            list(
                CANONICAL_JOINTS
            ),

        "positions":[

            positions_by_name[
                name
            ]

            for name
            in CANONICAL_JOINTS
        ],
    }


def _load_action(
    action_id,
    duration_scale,
):

    connection=sqlite3.connect(
        DATABASE
    )

    connection.row_factory=(
        sqlite3.Row
    )


    try:

        action=connection.execute(
            """
            SELECT *
            FROM actions
            WHERE id = ?
            """,
            (
                action_id,
            ),
        ).fetchone()


        if action is None:

            raise HTTPException(
                status_code=404,
                detail="action_not_found",
            )


        columns=_columns(
            connection,
            "action_steps",
        )


        pose_column=_choose_column(
            columns,
            [
                "pose_id",
                "pose",
            ],
        )


        order_column=_choose_column(
            columns,
            [
                "step_index",
                "sequence_index",
                "sequence",
                "order_index",
                "step_order",
                "position",
                "idx",
                "id",
            ],
        )


        duration_column=_choose_column(
            columns,
            [
                "duration",
                "duration_sec",
                "duration_seconds",
                "step_duration",
            ],
        )


        action_fk_column=_choose_column(
            columns,
            [
                "action_id",
                "parent_action_id",
            ],
        )


        if (
            pose_column is None
            or
            order_column is None
            or
            action_fk_column is None
        ):

            raise HTTPException(
                status_code=409,
                detail={
                    "error":
                        "unsupported_action_steps_schema",

                    "columns":
                        sorted(
                            columns
                        ),
                },
            )


        select_columns=[
            pose_column,
            order_column,
        ]


        if duration_column is not None:

            select_columns.append(
                duration_column
            )


        sql=(
            "SELECT "
            +
            ", ".join(
                select_columns
            )
            +
            " FROM action_steps "
            +
            f"WHERE {action_fk_column} = ? "
            +
            f"ORDER BY {order_column} ASC"
        )


        step_rows=connection.execute(
            sql,
            (
                action_id,
            ),
        ).fetchall()


        if not step_rows:

            raise HTTPException(
                status_code=409,
                detail="action_has_no_steps",
            )


        steps=[]


        for step_row in step_rows:

            pose_id=int(
                step_row[
                    pose_column
                ]
            )


            pose_data=_load_pose(
                connection,
                pose_id,
            )


            if duration_column is not None:

                raw_duration=step_row[
                    duration_column
                ]

            else:

                raw_duration=None


            if raw_duration is None:

                duration=0.50

            else:

                duration=float(
                    raw_duration
                )


            duration*=float(
                duration_scale
            )


            if (
                not math.isfinite(
                    duration
                )
                or
                duration < 0.0
            ):

                raise HTTPException(
                    status_code=409,
                    detail="invalid_action_step_duration",
                )


            pose_data[
                "duration"
            ]=duration


            steps.append(
                pose_data
            )


        name=(
            action[
                "name"
            ]
            if
            "name"
            in action.keys()
            else
            f"action_{action_id}"
        )


        return {
            "action_id":
                int(
                    action_id
                ),

            "action_name":
                str(
                    name
                ),

            "steps":
                steps,
        }


    finally:

        connection.close()


def _publish(
    payload,
):

    payload_json=json.dumps(
        payload,
        separators=(
            ",",
            ":",
        ),
    )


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
            detail="action_ros_publish_timeout",
        ) from exc


    if result.returncode != 0:

        raise HTTPException(
            status_code=503,
            detail={
                "error":
                    "action_ros_publish_failed",

                "stderr":
                    result.stderr[
                        -1000:
                    ],
            },
        )


@router.get(
    "/action-execution/status"
)
def action_execution_status():

    return {
        "ok":
            True,

        "mode":
            "development_wsl2",

        "topic":
            ROS_TOPIC,

        "motion_owner":
            "ACTION",

        "safety_gate_required":
            True,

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
    "/actions/{action_id}/execute-ros"
)
def execute_saved_action(
    action_id:int,

    duration_scale:float=Query(
        default=1.0,
        ge=0.01,
        le=10.0,
    ),
):

    action=_load_action(
        action_id,
        duration_scale,
    )


    request_id=(
        "action-api-"
        +
        uuid.uuid4().hex
    )


    payload={
        "request_id":
            request_id,

        "action_id":
            action[
                "action_id"
            ],

        "action_name":
            action[
                "action_name"
            ],

        "steps":
            action[
                "steps"
            ],

        "source":
            "DASHBOARD_ACTION_LIBRARY",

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
            action[
                "action_id"
            ],

        "action_name":
            action[
                "action_name"
            ],

        "step_count":
            len(
                action[
                    "steps"
                ]
            ),

        "duration_scale":
            duration_scale,

        "simulation_only":
            True,

        "physical_output":
            False,

        "physical_transport":
            False,

        "real_robot":
            False,
    }
