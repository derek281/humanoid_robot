"""Exclusive virtual motion-ownership arbitration.

Dashboard 02-53.

This is ROS-side WSL2 motion arbitration.

It does not enable physical motion and does not control
the physical E-stop.
"""

from __future__ import annotations

import json
import time

from std_msgs.msg import String


class DashboardMotionArbitrator:

    REQUEST_TOPIC=(
        "/dashboard_bridge/virtual/motion/ownership_request"
    )

    STATE_TOPIC=(
        "/dashboard_bridge/virtual/motion/ownership_state"
    )

    DECISION_TOPIC=(
        "/dashboard_bridge/virtual/motion/ownership_decision"
    )


    VALID_OWNERS={
        "WALKING",
        "JOYSTICK",
        "POSE",
        "ACTION",
        "CALIBRATION",
    }


    def __init__(
        self,
        node,
    ):

        self._node=node

        self._owner=None
        self._sequence=0


        self._state_publisher=(
            node.create_publisher(
                String,
                self.STATE_TOPIC,
                10,
            )
        )


        self._decision_publisher=(
            node.create_publisher(
                String,
                self.DECISION_TOPIC,
                10,
            )
        )


        self._subscription=(
            node.create_subscription(
                String,
                self.REQUEST_TOPIC,
                self._request_callback,
                10,
            )
        )


        self._timer=(
            node.create_timer(
                0.5,
                self._publish_state,
            )
        )


        node.get_logger().info(
            "Virtual motion ownership arbitration enabled"
        )

        node.get_logger().info(
            "initial_motion_owner=NONE"
        )


    @property
    def owner(self):

        return self._owner


    def acquire(
        self,
        owner,
    ):

        owner=str(
            owner
        ).upper()


        if owner not in self.VALID_OWNERS:

            return (
                False,
                "INVALID_OWNER",
            )


        if self._owner is None:

            self._owner=owner

            self._publish_state()

            return (
                True,
                "OWNERSHIP_ACQUIRED",
            )


        if self._owner == owner:

            return (
                True,
                "OWNER_ALREADY_ACTIVE",
            )


        return (
            False,
            "OWNERSHIP_BUSY:"
            + self._owner,
        )


    def release(
        self,
        owner,
    ):

        owner=str(
            owner
        ).upper()


        if self._owner is None:

            return (
                True,
                "ALREADY_FREE",
            )


        if self._owner != owner:

            return (
                False,
                "RELEASE_DENIED:"
                + self._owner,
            )


        self._owner=None

        self._publish_state()


        return (
            True,
            "OWNERSHIP_RELEASED",
        )


    def _publish_state(self):

        self._sequence += 1


        msg=String()


        msg.data=json.dumps(
            {
                "schema_version":
                    "humanoid.dashboard.motion-ownership.v1",

                "sequence":
                    self._sequence,

                "timestamp_unix":
                    time.time(),

                "owner":
                    self._owner
                    if self._owner is not None
                    else "NONE",

                "busy":
                    self._owner
                    is not None,

                "exclusive":
                    True,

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


    def _publish_decision(
        self,
        *,
        accepted,
        owner,
        action,
        reason,
    ):

        msg=String()


        msg.data=json.dumps(
            {
                "accepted":
                    accepted,

                "owner":
                    owner,

                "action":
                    action,

                "reason":
                    reason,

                "active_owner":
                    self._owner
                    if self._owner is not None
                    else "NONE",

                "simulation_only":
                    True,

                "physical_output":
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

        try:

            data=json.loads(
                message.data
            )


            owner=str(
                data.get(
                    "owner",
                    "",
                )
            ).upper()


            action=str(
                data.get(
                    "action",
                    "",
                )
            ).upper()


            if (
                data.get(
                    "simulation_only"
                )
                is not True
            ):

                raise ValueError(
                    "simulation_only required"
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


            if action == "ACQUIRE":

                accepted,reason=(
                    self.acquire(
                        owner
                    )
                )


            elif action == "RELEASE":

                accepted,reason=(
                    self.release(
                        owner
                    )
                )


            else:

                accepted=False
                reason="INVALID_ACTION"


            self._publish_decision(
                accepted=accepted,
                owner=owner,
                action=action,
                reason=reason,
            )


        except Exception as exc:

            self._publish_decision(
                accepted=False,
                owner="UNKNOWN",
                action="UNKNOWN",
                reason=(
                    "REQUEST_REJECTED:"
                    + type(
                        exc
                    ).__name__
                ),
            )
