"""Safety-gated virtual joint command path.

Dashboard 02-52, extended by Dashboard 02-57.

The gate consumes:
- virtual safety admission,
- virtual joint-command requests.

Dashboard 02-57 adds request_id/source correlation so higher-level
motion executors can identify their own admission result.

No physical output exists.
"""

from __future__ import annotations

import json
import math
import time

from std_msgs.msg import String

from .joint_contract import (
    CANONICAL_JOINTS,
    JOINT_COUNT,
)


class DashboardSafetyGatedJointCommand:

    REQUEST_TOPIC=(
        "/dashboard_bridge/virtual/joint_command_request"
    )

    SAFETY_TOPIC=(
        "/dashboard_bridge/virtual/safety/admission"
    )

    DECISION_TOPIC=(
        "/dashboard_bridge/virtual/safety/joint_command_decision"
    )


    SAFETY_TIMEOUT_SEC=1.0
    POSITION_LIMIT=3.2


    def __init__(
        self,
        node,
        command_interface,
    ):

        self._node=node

        self._command_interface=(
            command_interface
        )

        self._motion_allowed=False
        self._safety_monotonic=None

        self._accepted=0
        self._rejected=0


        self._decision_publisher=(
            node.create_publisher(
                String,
                self.DECISION_TOPIC,
                10,
            )
        )


        self._safety_subscription=(
            node.create_subscription(
                String,
                self.SAFETY_TOPIC,
                self._safety_callback,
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


        node.get_logger().info(
            "Safety-gated virtual joint command path enabled"
        )

        node.get_logger().info(
            "default command admission=BLOCKED"
        )


    def _safety_callback(
        self,
        message,
    ):

        try:

            data=json.loads(
                message.data
            )


            if (
                data.get(
                    "simulation_only"
                )
                is not True
                or
                data.get(
                    "physical_output"
                )
                is not False
            ):

                self._motion_allowed=False
                self._safety_monotonic=None

                return


            self._motion_allowed=bool(
                data.get(
                    "motion_allowed",
                    False,
                )
            )


            self._safety_monotonic=(
                time.monotonic()
            )


        except Exception:

            self._motion_allowed=False
            self._safety_monotonic=None


    def _publish_decision(
        self,
        *,
        accepted,
        reason,
        request_id="",
        source="UNKNOWN",
    ):

        if accepted:

            self._accepted += 1

        else:

            self._rejected += 1


        msg=String()


        msg.data=json.dumps(
            {
                "accepted":
                    accepted,

                "reason":
                    reason,

                "request_id":
                    str(
                        request_id
                    ),

                "source":
                    str(
                        source
                    ),

                "accepted_count":
                    self._accepted,

                "rejected_count":
                    self._rejected,

                "simulation_only":
                    True,

                "physical_output":
                    False,

                "physical_estop_affected":
                    False,
            },
            separators=(",", ":"),
        )


        self._decision_publisher.publish(
            msg
        )


    def _request_callback(
        self,
        message,
    ):

        request_id=""
        source="UNKNOWN"


        try:

            # Parse first so every decision can be correlated.
            data=json.loads(
                message.data
            )


            request_id=str(
                data.get(
                    "request_id",
                    "",
                )
            )


            source=str(
                data.get(
                    "source",
                    "UNKNOWN",
                )
            )


            # --------------------------------------------------
            # Safety admission
            # --------------------------------------------------

            if self._safety_monotonic is None:

                self._publish_decision(
                    accepted=False,
                    reason="NO_SAFETY_ADMISSION_DATA",
                    request_id=request_id,
                    source=source,
                )

                return


            age=(
                time.monotonic()
                -
                self._safety_monotonic
            )


            if age > self.SAFETY_TIMEOUT_SEC:

                self._publish_decision(
                    accepted=False,
                    reason="SAFETY_ADMISSION_STALE",
                    request_id=request_id,
                    source=source,
                )

                return


            if not self._motion_allowed:

                self._publish_decision(
                    accepted=False,
                    reason="MOTION_NOT_ALLOWED",
                    request_id=request_id,
                    source=source,
                )

                return


            # --------------------------------------------------
            # Command contract
            # --------------------------------------------------

            names=data.get(
                "joint_names",
                [],
            )


            positions=data.get(
                "positions",
                [],
            )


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


            if names != list(
                CANONICAL_JOINTS
            ):

                raise ValueError(
                    "canonical joint order required"
                )


            if len(
                positions
            ) != JOINT_COUNT:

                raise ValueError(
                    "20 positions required"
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
                    "position validation failed"
                )


            self._command_interface.publish_joint_positions(
                joint_names=names,
                positions=normalized,
                source=source,
                safety_gate_passed=True,
            )


            self._publish_decision(
                accepted=True,
                reason="FORWARDED_TO_VIRTUAL_ROS2_CONTROL",
                request_id=request_id,
                source=source,
            )


        except Exception as exc:

            self._publish_decision(
                accepted=False,
                reason=(
                    "REQUEST_REJECTED:"
                    +
                    type(
                        exc
                    ).__name__
                ),
                request_id=request_id,
                source=source,
            )
