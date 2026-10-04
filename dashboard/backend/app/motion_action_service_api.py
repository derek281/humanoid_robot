#!/usr/bin/env python3

"""
Dashboard -> NanoPC saved-action execution API.

Architecture
------------

Dashboard / FastAPI
    -> ROS 2 StartAction / StopAction service
    -> /motion_action_executor
    -> authoritative motion_library.db
    -> /humanoid/control/follow_joint_trajectory
    -> position_trajectory_safety_gate_node
    -> JointTrajectoryController

This module intentionally creates NO FollowJointTrajectory action client.
WinDevPC remains a high-level request source only.
"""

from __future__ import annotations

import atexit
import sqlite3
import threading
import time
from pathlib import Path

from fastapi import HTTPException

import rclpy

from rclpy.executors import (
    SingleThreadedExecutor,
)

from rclpy.node import Node

from humanoid_motion_interfaces.srv import (
    StartAction,
    StopAction,
)


DATABASE_PATH = Path(
    "/home/member1/robot_project/"
    "humanoid_robot/data/motion_library.db"
)

START_SERVICE = (
    "/humanoid/motion/action/start"
)

STOP_SERVICE = (
    "/humanoid/motion/action/stop"
)

DASHBOARD_SOURCE = (
    "DASHBOARD_MOTIONS_UI"
)

SERVICE_WAIT_SEC = 2.0

SERVICE_RESPONSE_SEC = 5.0


class MotionActionServiceClient:

    def __init__(self):

        # Separate locks: a STOP must never wait behind a START that
        # is still waiting for the executor service or its response.
        self._start_lock = threading.RLock()
        self._stop_lock = threading.RLock()

        self._context = (
            rclpy.context.Context()
        )

        rclpy.init(
            context=self._context,
        )

        self._node = Node(
            "dashboard_motion_action_service_client",
            context=self._context,
        )

        self._start_client = (
            self._node.create_client(
                StartAction,
                START_SERVICE,
            )
        )

        self._stop_client = (
            self._node.create_client(
                StopAction,
                STOP_SERVICE,
            )
        )

        self._executor = (
            SingleThreadedExecutor(
                context=self._context,
            )
        )

        self._executor.add_node(
            self._node
        )

        self._shutdown = (
            threading.Event()
        )

        self._thread = threading.Thread(
            target=self._spin,
            name="dashboard_motion_action_ros",
            daemon=True,
        )

        self._thread.start()

    def _spin(self):

        while (
            not self._shutdown.is_set()
            and self._context.ok()
        ):

            self._executor.spin_once(
                timeout_sec=0.1
            )

    @staticmethod
    def _wait_future(
        future,
        timeout_sec,
    ):

        deadline = (
            time.monotonic()
            +
            float(timeout_sec)
        )

        while (
            not future.done()
            and
            time.monotonic()
            <
            deadline
        ):
            time.sleep(
                0.01
            )

        if not future.done():
            raise TimeoutError(
                "ROS service response timeout"
            )

        exception = (
            future.exception()
        )

        if exception is not None:
            raise RuntimeError(
                str(exception)
            )

        return future.result()

    def start_action(
        self,
        action_id: int,
        source: str,
    ):

        with self._start_lock:

            if not (
                self._start_client.wait_for_service(
                    timeout_sec=SERVICE_WAIT_SEC
                )
            ):
                raise RuntimeError(
                    f"{START_SERVICE} unavailable"
                )

            request = (
                StartAction.Request()
            )

            request.action_id = int(
                action_id
            )

            request.source = str(
                source
            )

            future = (
                self._start_client.call_async(
                    request
                )
            )

            return self._wait_future(
                future,
                SERVICE_RESPONSE_SEC,
            )

    def stop_action(
        self,
        source: str,
    ):

        with self._stop_lock:

            if not (
                self._stop_client.wait_for_service(
                    timeout_sec=SERVICE_WAIT_SEC
                )
            ):
                raise RuntimeError(
                    f"{STOP_SERVICE} unavailable"
                )

            request = (
                StopAction.Request()
            )

            request.source = str(
                source
            )

            future = (
                self._stop_client.call_async(
                    request
                )
            )

            return self._wait_future(
                future,
                SERVICE_RESPONSE_SEC,
            )

    def close(self):

        if self._shutdown.is_set():
            return

        self._shutdown.set()

        if self._thread.is_alive():
            self._thread.join(
                timeout=1.0
            )

        try:
            self._executor.remove_node(
                self._node
            )
        except Exception:
            pass

        try:
            self._node.destroy_node()
        except Exception:
            pass

        try:
            if self._context.ok():
                rclpy.shutdown(
                    context=self._context
                )
        except Exception:
            pass


_CLIENT = None
_CLIENT_LOCK = threading.Lock()


def _client():

    global _CLIENT

    with _CLIENT_LOCK:

        if _CLIENT is None:
            _CLIENT = (
                MotionActionServiceClient()
            )

        return _CLIENT


def _close_client():

    global _CLIENT

    if _CLIENT is not None:
        _CLIENT.close()
        _CLIENT = None


atexit.register(
    _close_client
)


def _load_action_summary(
    action_id: int,
):

    if not DATABASE_PATH.is_file():
        raise HTTPException(
            status_code=500,
            detail={
                "error":
                    "motion_database_missing",
                "database_path":
                    str(DATABASE_PATH),
            },
        )

    connection = sqlite3.connect(
        DATABASE_PATH,
        timeout=5.0,
    )

    connection.row_factory = (
        sqlite3.Row
    )

    try:

        action = connection.execute(
            """
            SELECT
                id,
                name,
                is_default,
                is_protected
            FROM actions
            WHERE id=?
            """,
            (
                int(action_id),
            ),
        ).fetchone()

        if action is None:
            raise HTTPException(
                status_code=404,
                detail={
                    "error":
                        "action_not_found",
                    "action_id":
                        int(action_id),
                },
            )

        step_count = (
            connection.execute(
                """
                SELECT COUNT(*)
                FROM action_steps
                WHERE action_id=?
                """,
                (
                    int(action_id),
                ),
            ).fetchone()[0]
        )

        return {
            "action_id":
                int(action["id"]),

            "action_name":
                str(action["name"]),

            "step_count":
                int(step_count),

            "is_default":
                bool(
                    action["is_default"]
                ),

            "is_protected":
                bool(
                    action["is_protected"]
                ),
        }

    finally:
        connection.close()


def start_saved_motion_action(
    action_id: int,
):

    summary = _load_action_summary(
        action_id
    )

    if summary["step_count"] <= 0:
        raise HTTPException(
            status_code=400,
            detail={
                "error":
                    "action_has_no_steps",

                **summary,
            },
        )

    try:

        response = (
            _client().start_action(
                action_id=int(action_id),
                source=DASHBOARD_SOURCE,
            )
        )

    except Exception as exc:

        raise HTTPException(
            status_code=503,
            detail={
                "error":
                    "motion_start_service_failed",

                "service":
                    START_SERVICE,

                "reason":
                    str(exc),
            },
        ) from exc

    result = {
        "ok":
            bool(response.accepted),

        "accepted":
            bool(response.accepted),

        "request_id":
            str(response.request_id),

        "reason":
            str(response.reason),

        "source":
            DASHBOARD_SOURCE,

        "service":
            START_SERVICE,

        "execution_owner":
            "motion_action_executor",

        "database_path":
            str(DATABASE_PATH),

        "public_action":
            (
                "/humanoid/control/"
                "follow_joint_trajectory"
            ),

        "authorization_policy":
            "JOINT_LIMIT_ONLY",

        **summary,
    }

    if not response.accepted:

        raise HTTPException(
            status_code=409,
            detail=result,
        )

    return result


def stop_saved_motion_action():

    try:

        response = (
            _client().stop_action(
                source=DASHBOARD_SOURCE
            )
        )

    except Exception as exc:

        raise HTTPException(
            status_code=503,
            detail={
                "error":
                    "motion_stop_service_failed",

                "service":
                    STOP_SERVICE,

                "reason":
                    str(exc),
            },
        ) from exc

    result = {
        "ok":
            bool(response.accepted),

        "accepted":
            bool(response.accepted),

        "reason":
            str(response.reason),

        "source":
            DASHBOARD_SOURCE,

        "service":
            STOP_SERVICE,

        "execution_owner":
            "motion_action_executor",
    }

    if not response.accepted:

        raise HTTPException(
            status_code=409,
            detail=result,
        )

    return result


def motion_action_service_status():

    client = _client()

    #
    # The Dashboard ROS client is lazy-created by the first HTTP
    # request. Give DDS discovery a bounded interval before
    # reporting service availability.
    #
    # No service request is sent here.
    #
    start_available = (
        client
        ._start_client
        .wait_for_service(
            timeout_sec=SERVICE_WAIT_SEC
        )
    )

    stop_available = (
        client
        ._stop_client
        .wait_for_service(
            timeout_sec=SERVICE_WAIT_SEC
        )
    )

    services_available = (
        bool(start_available)
        and
        bool(stop_available)
    )

    return {
        "ok":
            services_available,

        "start_service":
            START_SERVICE,

        "stop_service":
            STOP_SERVICE,

        "start_available":
            bool(start_available),

        "stop_available":
            bool(stop_available),

        "database_path":
            str(DATABASE_PATH),

        "source":
            DASHBOARD_SOURCE,

        "execution_owner":
            "motion_action_executor",

        "direct_action_client":
            False,

        "physical_output_owned_by_windevpc":
            False,

        "service_discovery_wait_sec":
            SERVICE_WAIT_SEC,
    }

