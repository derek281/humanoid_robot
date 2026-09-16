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
import threading
import time
import math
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


# ============================================================
# Persistent ROS publisher
#
# Previous implementation started:
#
#     bash -> source ROS -> ros2 topic pub --once
#
# for EVERY Dashboard pose click.
#
# That introduced ROS CLI process startup and DDS discovery
# latency for every pose command.
#
# The publisher below is created once and then reused.
# ============================================================

_ROS_LOCK = threading.Lock()

_ROS_NODE = None
_ROS_PUBLISHER = None
_ROS_RCLPY = None
_ROS_STRING_TYPE = None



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


def _get_ros_publisher():
    """Create the ROS publisher once and reuse it.

    No ros2 CLI subprocess is started per request.
    """

    global _ROS_NODE
    global _ROS_PUBLISHER
    global _ROS_RCLPY
    global _ROS_STRING_TYPE


    with _ROS_LOCK:

        if (
            _ROS_NODE is not None
            and
            _ROS_PUBLISHER is not None
        ):
            return (
                _ROS_NODE,
                _ROS_PUBLISHER,
                _ROS_STRING_TYPE,
            )


        try:

            import rclpy

            from std_msgs.msg import String

        except Exception as exc:

            raise HTTPException(
                status_code=503,
                detail={
                    "error":
                        "ros_python_import_failed",

                    "message":
                        str(
                            exc
                        ),
                },
            ) from exc


        try:

            if not rclpy.ok():

                rclpy.init(
                    args=None,
                )


            node = rclpy.create_node(
                "dashboard_position_pose_api_publisher"
            )


            publisher = node.create_publisher(
                String,
                ROS_TOPIC,
                10,
            )


            _ROS_RCLPY = rclpy
            _ROS_STRING_TYPE = String
            _ROS_NODE = node
            _ROS_PUBLISHER = publisher


            # On the very first command only, give DDS a very
            # short opportunity to discover the persistent
            # position-trajectory subscriber.
            #
            # This is bounded to 0.5 s, instead of launching
            # ros2 topic pub and potentially waiting seconds.
            deadline = (
                time.monotonic()
                +
                0.5
            )


            while (
                publisher.get_subscription_count()
                == 0
                and
                time.monotonic()
                <
                deadline
            ):

                time.sleep(
                    0.01
                )


            return (
                node,
                publisher,
                String,
            )


        except HTTPException:
            raise

        except Exception as exc:

            raise HTTPException(
                status_code=503,
                detail={
                    "error":
                        "persistent_ros_publisher_init_failed",

                    "message":
                        str(
                            exc
                        ),
                },
            ) from exc



def _publish_ros_command(
    payload: dict,
):
    """Immediately publish one pose command.

    The publisher is persistent, so this path avoids:

        shell startup
        ROS environment sourcing
        ros2 CLI startup
        repeated DDS discovery
    """

    (
        _node,
        publisher,
        String,
    ) = _get_ros_publisher()


    try:

        ros_message = String()

        ros_message.data = json.dumps(
            payload,
            separators=(
                ",",
                ":",
            ),
        )


        publisher.publish(
            ros_message
        )


    except Exception as exc:

        raise HTTPException(
            status_code=503,
            detail={
                "error":
                    "position_trajectory_publish_failed",

                "message":
                    str(
                        exc
                    ),
            },
        ) from exc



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
