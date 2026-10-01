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



_STATE_LOCK = threading.Lock()
_POSE_STATES = {}
_SAFETY_STATE = {}
_ROS_EXECUTOR = None


def _receive_execution_state(message, kind):
    try:
        payload = json.loads(message.data)
        if not isinstance(payload, dict):
            return
    except (ValueError, TypeError):
        return
    with _STATE_LOCK:
        if kind == "pose":
            request_id = payload.get("request_id")
            if not request_id:
                return
            _POSE_STATES[request_id] = payload
            while len(_POSE_STATES) > 128:
                del _POSE_STATES[next(iter(_POSE_STATES))]
        else:
            _SAFETY_STATE[kind] = (payload, time.monotonic())


def position_execution_state(request_id: str | None = None):
    _get_ros_publisher()
    with _STATE_LOCK:
        result = {"state": _POSE_STATES.get(request_id)}
        for kind in ("gate", "joint_limits"):
            payload, received = _SAFETY_STATE.get(kind, (None, 0))
            result[kind] = payload if time.monotonic() - received < 2.0 else None
    return result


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
    """Return the persistent ROS publisher with a fast cache path."""

    global _ROS_NODE
    global _ROS_PUBLISHER
    global _ROS_RCLPY
    global _ROS_STRING_TYPE
    global _ROS_EXECUTOR


    # ========================================================
    # FAST PATH
    #
    # Normal Execute Pose requests should come through here.
    # No lock, no DDS discovery polling, no sleeps.
    # ========================================================

    if (
        _ROS_NODE is not None
        and
        _ROS_PUBLISHER is not None
        and
        _ROS_STRING_TYPE is not None
    ):
        return (
            _ROS_NODE,
            _ROS_PUBLISHER,
            _ROS_STRING_TYPE,
        )


    # ========================================================
    # INITIALIZATION PATH
    #
    # Used only once, when the FastAPI process first publishes.
    # ========================================================

    with _ROS_LOCK:

        # Another request may have initialized it while this
        # request was waiting for the lock.
        if (
            _ROS_NODE is not None
            and
            _ROS_PUBLISHER is not None
            and
            _ROS_STRING_TYPE is not None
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
                        str(exc),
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


            from rclpy.executors import SingleThreadedExecutor
            for topic, kind in (
                ("/dashboard_bridge/position_trajectory/state", "pose"),
                ("/humanoid/safety/position_trajectory_gate_status", "gate"),
                ("/humanoid/safety/joint_limit_status", "joint_limits"),
            ):
                node.create_subscription(
                    String, topic,
                    lambda message, kind=kind: _receive_execution_state(message, kind),
                    10,
                )
            _ROS_EXECUTOR = SingleThreadedExecutor()
            _ROS_EXECUTOR.add_node(node)
            threading.Thread(target=_ROS_EXECUTOR.spin, daemon=True).start()

            _ROS_RCLPY = rclpy
            _ROS_STRING_TYPE = String
            _ROS_NODE = node
            _ROS_PUBLISHER = publisher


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
                        str(exc),
                },
            ) from exc


def _publish_ros_command(
    payload: dict,
):
    """Immediately publish one pose command."""

    total_start = time.perf_counter()


    get_start = time.perf_counter()

    (
        _node,
        publisher,
        String,
    ) = _get_ros_publisher()

    # Volatile DDS messages are lost when no client has been discovered.
    # Allow discovery on the first click, but never report an undelivered
    # command as submitted. Ready publishers retain their fast path.
    discovery_deadline = time.monotonic() + 2.0
    while publisher.get_subscription_count() == 0:
        if time.monotonic() >= discovery_deadline:
            raise HTTPException(
                status_code=503,
                detail={
                    "error": "position_trajectory_client_unavailable",
                    "message": (
                        "No ROS client is receiving pose commands. Start "
                        "dashboard_position_trajectory_client in the same "
                        "ROS_DOMAIN_ID as the dashboard."
                    ),
                },
            )
        time.sleep(0.05)

    get_end = time.perf_counter()


    message_start = time.perf_counter()

    try:

        ros_message = String()

        ros_message.data = json.dumps(
            payload,
            separators=(
                ",",
                ":",
            ),
        )

    except Exception as exc:

        raise HTTPException(
            status_code=503,
            detail={
                "error":
                    "position_trajectory_message_build_failed",

                "message":
                    str(exc),
            },
        ) from exc

    message_end = time.perf_counter()


    publish_start = time.perf_counter()

    try:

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
                    str(exc),
            },
        ) from exc

    publish_end = time.perf_counter()


    timing = {
        "get_publisher":
            round(
                (
                    get_end
                    -
                    get_start
                )
                *
                1000.0,
                3,
            ),

        "build_message":
            round(
                (
                    message_end
                    -
                    message_start
                )
                *
                1000.0,
                3,
            ),

        "dds_publish":
            round(
                (
                    publish_end
                    -
                    publish_start
                )
                *
                1000.0,
                3,
            ),

        "total":
            round(
                (
                    publish_end
                    -
                    total_start
                )
                *
                1000.0,
                3,
            ),
    }


    print(
        "[publish timing] "
        +
        json.dumps(
            timing,
            separators=(
                ",",
                ":",
            ),
        ),
        flush=True,
    )


    return timing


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

    total_start = time.perf_counter()


    preflight_start = time.perf_counter()

    normalized = _preflight(
        request
    )

    preflight_end = time.perf_counter()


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


    publish_start = time.perf_counter()

    publish_detail = _publish_ros_command(
        payload
    )

    publish_end = time.perf_counter()

    total_end = time.perf_counter()


    timing_ms = {
        "preflight":
            round(
                (
                    preflight_end
                    -
                    preflight_start
                )
                *
                1000.0,
                3,
            ),

        "publish":
            round(
                (
                    publish_end
                    -
                    publish_start
                )
                *
                1000.0,
                3,
            ),

        "total_handler":
            round(
                (
                    total_end
                    -
                    total_start
                )
                *
                1000.0,
                3,
            ),
    }


    print(
        "[execute-pose timing] "
        +
        json.dumps(
            timing_ms,
            separators=(
                ",",
                ":",
            ),
        ),
        flush=True,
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

        "timing_ms":
            timing_ms,

        "publish_detail_ms":
            publish_detail,
    }
