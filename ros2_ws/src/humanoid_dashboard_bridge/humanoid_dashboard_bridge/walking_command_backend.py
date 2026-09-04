"""Virtual walking command ROS 2 backend.

Dashboard 02-54.

This backend:
- receives WSL2 virtual walking requests,
- acquires WALKING motion ownership,
- validates velocity commands,
- publishes only to a namespaced virtual Twist topic.

It never publishes to /cmd_vel.
It has no physical motor authority.
"""

from __future__ import annotations

import json
import math
import time

from geometry_msgs.msg import Twist

from std_msgs.msg import String


class DashboardWalkingCommandBackend:

    REQUEST_TOPIC=(
        "/dashboard_bridge/virtual/walking/request"
    )

    COMMAND_TOPIC=(
        "/dashboard_bridge/virtual/walking/cmd_vel"
    )

    STATE_TOPIC=(
        "/dashboard_bridge/virtual/walking/state"
    )


    MAX_LINEAR_X=0.50
    MAX_LINEAR_Y=0.30
    MAX_ANGULAR_Z=1.00


    def __init__(
        self,
        node,
        arbitrator,
    ):

        self._node=node

        self._arbitrator=(
            arbitrator
        )

        self._active=False
        self._sequence=0


        self._command_publisher=(
            node.create_publisher(
                Twist,
                self.COMMAND_TOPIC,
                10,
            )
        )


        self._state_publisher=(
            node.create_publisher(
                String,
                self.STATE_TOPIC,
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
            "Virtual walking ROS backend enabled"
        )

        node.get_logger().info(
            "walking_request_topic="
            + self.REQUEST_TOPIC
        )

        node.get_logger().info(
            "walking_command_topic="
            + self.COMMAND_TOPIC
        )

        node.get_logger().info(
            "real /cmd_vel is NOT used"
        )

        node.get_logger().info(
            "physical_output=false"
        )


    def _publish_twist(
        self,
        linear_x,
        linear_y,
        angular_z,
    ):

        msg=Twist()


        msg.linear.x=float(
            linear_x
        )

        msg.linear.y=float(
            linear_y
        )

        msg.linear.z=0.0


        msg.angular.x=0.0
        msg.angular.y=0.0

        msg.angular.z=float(
            angular_z
        )


        self._command_publisher.publish(
            msg
        )


    def _publish_state(
        self,
        *,
        accepted,
        reason,
        linear_x=0.0,
        linear_y=0.0,
        angular_z=0.0,
    ):

        self._sequence += 1


        msg=String()


        msg.data=json.dumps(
            {
                "schema_version":
                    "humanoid.dashboard.walking-state.v1",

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

                "active":
                    self._active,

                "motion_owner":
                    (
                        self._arbitrator.owner
                        or
                        "NONE"
                    ),

                "linear_x":
                    float(
                        linear_x
                    ),

                "linear_y":
                    float(
                        linear_y
                    ),

                "angular_z":
                    float(
                        angular_z
                    ),

                "simulation_only":
                    True,

                "physical_output":
                    False,

                "physical_transport":
                    False,

                "real_cmd_vel":
                    False,

                "motor_command":
                    False,
            },
            separators=(
                ",",
                ":",
            ),
        )


        self._state_publisher.publish(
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


            command=str(
                data.get(
                    "command",
                    "",
                )
            ).upper()


            # ==================================================
            # STOP
            # ==================================================

            if command == "STOP":

                # Always publish an explicit zero virtual command.
                self._publish_twist(
                    0.0,
                    0.0,
                    0.0,
                )


                self._active=False


                released,release_reason=(
                    self._arbitrator.release(
                        "WALKING"
                    )
                )


                self._publish_state(
                    accepted=bool(
                        released
                    ),
                    reason=(
                        "WALKING_STOPPED:"
                        + release_reason
                    ),
                )


                return


            # ==================================================
            # WALK
            # ==================================================

            if command != "WALK":

                raise ValueError(
                    "unsupported walking command"
                )


            linear_x=float(
                data.get(
                    "linear_x",
                    0.0,
                )
            )


            linear_y=float(
                data.get(
                    "linear_y",
                    0.0,
                )
            )


            angular_z=float(
                data.get(
                    "angular_z",
                    0.0,
                )
            )


            values=[
                linear_x,
                linear_y,
                angular_z,
            ]


            if not all(
                math.isfinite(
                    value
                )
                for value
                in values
            ):

                raise ValueError(
                    "non-finite walking command"
                )


            if (
                abs(
                    linear_x
                )
                >
                self.MAX_LINEAR_X
            ):

                raise ValueError(
                    "linear_x exceeds limit"
                )


            if (
                abs(
                    linear_y
                )
                >
                self.MAX_LINEAR_Y
            ):

                raise ValueError(
                    "linear_y exceeds limit"
                )


            if (
                abs(
                    angular_z
                )
                >
                self.MAX_ANGULAR_Z
            ):

                raise ValueError(
                    "angular_z exceeds limit"
                )


            acquired,reason=(
                self._arbitrator.acquire(
                    "WALKING"
                )
            )


            if not acquired:

                self._publish_state(
                    accepted=False,
                    reason=reason,
                    linear_x=linear_x,
                    linear_y=linear_y,
                    angular_z=angular_z,
                )

                return


            self._active=True


            self._publish_twist(
                linear_x,
                linear_y,
                angular_z,
            )


            self._publish_state(
                accepted=True,
                reason="WALKING_COMMAND_ACCEPTED",
                linear_x=linear_x,
                linear_y=linear_y,
                angular_z=angular_z,
            )


        except Exception as exc:

            self._publish_state(
                accepted=False,
                reason=(
                    "WALKING_REQUEST_REJECTED:"
                    + type(
                        exc
                    ).__name__
                ),
            )
