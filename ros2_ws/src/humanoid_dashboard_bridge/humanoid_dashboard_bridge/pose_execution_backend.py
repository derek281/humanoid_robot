"""Virtual pose execution backend.

Dashboard 02-57.

A saved pose request:
1. validates the canonical 20-joint target,
2. acquires POSE motion ownership,
3. submits the target to the existing 02-52 safety gate,
4. waits for the correlated safety decision,
5. releases POSE ownership.

It does not bypass the safety gate.
"""

from __future__ import annotations

import json
import math
import time
import uuid

from std_msgs.msg import String

from .joint_contract import (
    CANONICAL_JOINTS,
    JOINT_COUNT,
)


class DashboardPoseExecutionBackend:

    REQUEST_TOPIC=(
        "/dashboard_bridge/virtual/pose/execute_request"
    )

    STATE_TOPIC=(
        "/dashboard_bridge/virtual/pose/execution_state"
    )

    JOINT_REQUEST_TOPIC=(
        "/dashboard_bridge/virtual/joint_command_request"
    )

    SAFETY_DECISION_TOPIC=(
        "/dashboard_bridge/virtual/safety/joint_command_decision"
    )


    DECISION_TIMEOUT_SEC=1.5
    POSITION_LIMIT=3.2


    def __init__(
        self,
        node,
        arbitrator,
    ):

        self._node=node
        self._arbitrator=arbitrator


        self._sequence=0

        self._pending_request_id=None
        self._pending_pose_id=None
        self._pending_pose_name=None
        self._pending_started=None


        self._state_publisher=(
            node.create_publisher(
                String,
                self.STATE_TOPIC,
                10,
            )
        )


        self._joint_request_publisher=(
            node.create_publisher(
                String,
                self.JOINT_REQUEST_TOPIC,
                10,
            )
        )


        self._request_subscription=(
            node.create_subscription(
                String,
                self.REQUEST_TOPIC,
                self._request_callback,
                10,
            )
        )


        self._decision_subscription=(
            node.create_subscription(
                String,
                self.SAFETY_DECISION_TOPIC,
                self._decision_callback,
                10,
            )
        )


        self._timeout_timer=(
            node.create_timer(
                0.10,
                self._timeout_callback,
            )
        )


        node.get_logger().info(
            "Virtual pose execution backend enabled"
        )

        node.get_logger().info(
            "pose_request_topic="
            + self.REQUEST_TOPIC
        )

        node.get_logger().info(
            "pose execution uses 02-52 safety gate"
        )

        node.get_logger().info(
            "physical_output=false"
        )


    def _publish_state(
        self,
        *,
        accepted,
        reason,
        request_id,
        pose_id,
        pose_name,
        active,
    ):

        self._sequence += 1


        msg=String()


        msg.data=json.dumps(
            {
                "schema_version":
                    "humanoid.dashboard.pose-execution-state.v1",

                "sequence":
                    self._sequence,

                "timestamp_unix":
                    time.time(),

                "accepted":
                    bool(
                        accepted
                    ),

                "reason":
                    str(
                        reason
                    ),

                "request_id":
                    str(
                        request_id
                    ),

                "pose_id":
                    pose_id,

                "pose_name":
                    str(
                        pose_name
                    ),

                "active":
                    bool(
                        active
                    ),

                "motion_owner":
                    (
                        self._arbitrator.owner
                        or
                        "NONE"
                    ),

                "simulation_only":
                    True,

                "physical_output":
                    False,

                "physical_transport":
                    False,

                "physical_estop_authority":
                    False,
            },
            separators=(",", ":"),
        )


        self._state_publisher.publish(
            msg
        )


    def _release_pose_owner(
        self,
    ):

        if (
            self._arbitrator.owner
            ==
            "POSE"
        ):

            self._arbitrator.release(
                "POSE"
            )


    def _clear_pending(
        self,
    ):

        self._pending_request_id=None
        self._pending_pose_id=None
        self._pending_pose_name=None
        self._pending_started=None


    def _request_callback(
        self,
        message,
    ):

        request_id=""
        pose_id=None
        pose_name=""


        try:

            data=json.loads(
                message.data
            )


            if self._pending_request_id is not None:

                self._publish_state(
                    accepted=False,
                    reason="POSE_EXECUTION_BUSY",
                    request_id=data.get(
                        "request_id",
                        "",
                    ),
                    pose_id=data.get(
                        "pose_id"
                    ),
                    pose_name=data.get(
                        "pose_name",
                        "",
                    ),
                    active=True,
                )

                return


            if (
                data.get(
                    "simulation_only"
                )
                is not True
            ):

                raise ValueError(
                    "simulation_only must be true"
                )


            if (
                data.get(
                    "physical_output"
                )
                is not False
            ):

                raise ValueError(
                    "physical_output must be false"
                )


            pose_id=data.get(
                "pose_id"
            )


            pose_name=str(
                data.get(
                    "pose_name",
                    "",
                )
            )


            request_id=str(
                data.get(
                    "request_id",
                    "",
                )
            )


            if not request_id:

                request_id=(
                    "pose-"
                    +
                    uuid.uuid4().hex
                )


            names=data.get(
                "joint_names",
                [],
            )


            positions=data.get(
                "positions",
                [],
            )


            if names != list(
                CANONICAL_JOINTS
            ):

                raise ValueError(
                    "canonical 20-joint order required"
                )


            if len(
                positions
            ) != JOINT_COUNT:

                raise ValueError(
                    "exactly 20 pose positions required"
                )


            normalized=[
                float(
                    value
                )

                for value
                in positions
            ]


            if not all(
                math.isfinite(
                    value
                )
                and
                abs(
                    value
                )
                <=
                self.POSITION_LIMIT

                for value
                in normalized
            ):

                raise ValueError(
                    "pose position validation failed"
                )


            acquired,reason=(
                self._arbitrator.acquire(
                    "POSE"
                )
            )


            if not acquired:

                self._publish_state(
                    accepted=False,
                    reason=reason,
                    request_id=request_id,
                    pose_id=pose_id,
                    pose_name=pose_name,
                    active=False,
                )

                return


            self._pending_request_id=(
                request_id
            )

            self._pending_pose_id=(
                pose_id
            )

            self._pending_pose_name=(
                pose_name
            )

            self._pending_started=(
                time.monotonic()
            )


            joint_request=String()


            joint_request.data=json.dumps(
                {
                    "request_id":
                        request_id,

                    "source":
                        "POSE_EXECUTION",

                    "joint_names":
                        list(
                            CANONICAL_JOINTS
                        ),

                    "positions":
                        normalized,

                    "simulation_only":
                        True,

                    "physical_output":
                        False,
                },
                separators=(",", ":"),
            )


            self._joint_request_publisher.publish(
                joint_request
            )


            self._publish_state(
                accepted=True,
                reason="POSE_SUBMITTED_TO_SAFETY_GATE",
                request_id=request_id,
                pose_id=pose_id,
                pose_name=pose_name,
                active=True,
            )


        except Exception as exc:

            self._release_pose_owner()

            self._publish_state(
                accepted=False,
                reason=(
                    "POSE_REQUEST_REJECTED:"
                    +
                    type(
                        exc
                    ).__name__
                ),
                request_id=request_id,
                pose_id=pose_id,
                pose_name=pose_name,
                active=False,
            )

            self._clear_pending()


    def _decision_callback(
        self,
        message,
    ):

        if self._pending_request_id is None:

            return


        try:

            data=json.loads(
                message.data
            )


            if (
                data.get(
                    "request_id"
                )
                !=
                self._pending_request_id
            ):

                return


            if (
                data.get(
                    "source"
                )
                !=
                "POSE_EXECUTION"
            ):

                return


            accepted=(
                data.get(
                    "accepted"
                )
                is True
            )


            gate_reason=str(
                data.get(
                    "reason",
                    "UNKNOWN",
                )
            )


            request_id=(
                self._pending_request_id
            )

            pose_id=(
                self._pending_pose_id
            )

            pose_name=(
                self._pending_pose_name
            )


            self._release_pose_owner()


            if accepted:

                reason=(
                    "POSE_FORWARDED_TO_VIRTUAL_ROS2_CONTROL"
                )

            else:

                reason=(
                    "POSE_BLOCKED_BY_SAFETY_GATE:"
                    +
                    gate_reason
                )


            self._clear_pending()


            self._publish_state(
                accepted=accepted,
                reason=reason,
                request_id=request_id,
                pose_id=pose_id,
                pose_name=pose_name,
                active=False,
            )


        except Exception:

            pass


    def _timeout_callback(
        self,
    ):

        if (
            self._pending_request_id
            is None
            or
            self._pending_started
            is None
        ):

            return


        if (
            time.monotonic()
            -
            self._pending_started
            <=
            self.DECISION_TIMEOUT_SEC
        ):

            return


        request_id=(
            self._pending_request_id
        )

        pose_id=(
            self._pending_pose_id
        )

        pose_name=(
            self._pending_pose_name
        )


        self._release_pose_owner()

        self._clear_pending()


        self._publish_state(
            accepted=False,
            reason="POSE_SAFETY_DECISION_TIMEOUT",
            request_id=request_id,
            pose_id=pose_id,
            pose_name=pose_name,
            active=False,
        )
