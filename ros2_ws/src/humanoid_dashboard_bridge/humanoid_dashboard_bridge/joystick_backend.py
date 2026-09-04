"""Virtual joystick ROS 2 backend.

Dashboard 02-56.

Consumes a namespaced sensor_msgs/Joy topic and converts it
to a strictly virtual Twist command.

Safety properties:
- explicit deadman button,
- bounded axes,
- deadzone,
- stale-input watchdog,
- exclusive JOYSTICK motion ownership,
- no /cmd_vel,
- no physical output.
"""

from __future__ import annotations

import json
import math
import time

from geometry_msgs.msg import Twist

from sensor_msgs.msg import Joy

from std_msgs.msg import String


class DashboardJoystickBackend:

    COMMAND_TOPIC=(
        "/dashboard_bridge/virtual/joystick/cmd_vel"
    )

    STATE_TOPIC=(
        "/dashboard_bridge/virtual/joystick/state"
    )


    AXIS_TURN=0
    AXIS_FORWARD=1

    DEADMAN_BUTTON=4


    MAX_LINEAR_X=0.30
    MAX_ANGULAR_Z=0.70

    DEADZONE=0.10

    WATCHDOG_SEC=0.50


    def __init__(
        self,
        node,
        arbitrator,
    ):

        self._node=node
        self._arbitrator=arbitrator


        self._joy_topic=str(
            node.get_parameter(
                "joystick_topic"
            ).value
        )


        self._active=False
        self._last_joy_monotonic=None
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


        self._subscription=(
            node.create_subscription(
                Joy,
                self._joy_topic,
                self._joy_callback,
                10,
            )
        )


        self._watchdog_timer=(
            node.create_timer(
                0.10,
                self._watchdog_callback,
            )
        )


        node.get_logger().info(
            "Virtual joystick ROS backend enabled"
        )

        node.get_logger().info(
            "joystick_topic="
            + self._joy_topic
        )

        node.get_logger().info(
            "joystick_command_topic="
            + self.COMMAND_TOPIC
        )

        node.get_logger().info(
            "joystick_deadman_button=4"
        )

        node.get_logger().info(
            "joystick_watchdog_sec=0.50"
        )

        node.get_logger().info(
            "real /cmd_vel is NOT used"
        )

        node.get_logger().info(
            "physical_output=false"
        )


    @staticmethod
    def _deadzone(
        value,
    ):

        value=float(
            value
        )


        if abs(
            value
        ) < DashboardJoystickBackend.DEADZONE:

            return 0.0


        return value


    def _publish_twist(
        self,
        linear_x,
        angular_z,
    ):

        msg=Twist()


        msg.linear.x=float(
            linear_x
        )

        msg.linear.y=0.0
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
        deadman,
        linear_x=0.0,
        angular_z=0.0,
    ):

        self._sequence += 1


        msg=String()


        msg.data=json.dumps(
            {
                "schema_version":
                    "humanoid.dashboard.virtual-joystick-state.v1",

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

                "deadman":
                    bool(
                        deadman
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


    def _stop_and_release(
        self,
        reason,
    ):

        self._publish_twist(
            0.0,
            0.0,
        )


        self._active=False


        if (
            self._arbitrator.owner
            ==
            "JOYSTICK"
        ):

            self._arbitrator.release(
                "JOYSTICK"
            )


        self._publish_state(
            accepted=True,
            reason=reason,
            deadman=False,
            linear_x=0.0,
            angular_z=0.0,
        )


    def _joy_callback(
        self,
        message,
    ):

        self._last_joy_monotonic=(
            time.monotonic()
        )


        try:

            if (
                len(
                    message.axes
                )
                <=
                max(
                    self.AXIS_TURN,
                    self.AXIS_FORWARD,
                )
            ):

                raise ValueError(
                    "insufficient joystick axes"
                )


            if (
                len(
                    message.buttons
                )
                <=
                self.DEADMAN_BUTTON
            ):

                raise ValueError(
                    "deadman button missing"
                )


            deadman=(
                int(
                    message.buttons[
                        self.DEADMAN_BUTTON
                    ]
                )
                !=
                0
            )


            if not deadman:

                if self._active:

                    self._stop_and_release(
                        "DEADMAN_RELEASED"
                    )

                else:

                    self._publish_state(
                        accepted=False,
                        reason="DEADMAN_RELEASED",
                        deadman=False,
                    )


                return


            forward=(
                self._deadzone(
                    message.axes[
                        self.AXIS_FORWARD
                    ]
                )
            )


            turn=(
                self._deadzone(
                    message.axes[
                        self.AXIS_TURN
                    ]
                )
            )


            if not (
                math.isfinite(
                    forward
                )
                and
                math.isfinite(
                    turn
                )
            ):

                raise ValueError(
                    "non-finite joystick axis"
                )


            if (
                abs(
                    forward
                )
                >
                1.0
                or
                abs(
                    turn
                )
                >
                1.0
            ):

                raise ValueError(
                    "joystick axis outside [-1,1]"
                )


            acquired,reason=(
                self._arbitrator.acquire(
                    "JOYSTICK"
                )
            )


            if not acquired:

                self._publish_state(
                    accepted=False,
                    reason=reason,
                    deadman=True,
                )

                return


            linear_x=(
                forward
                *
                self.MAX_LINEAR_X
            )


            angular_z=(
                turn
                *
                self.MAX_ANGULAR_Z
            )


            self._active=True


            self._publish_twist(
                linear_x,
                angular_z,
            )


            self._publish_state(
                accepted=True,
                reason="JOYSTICK_COMMAND_ACCEPTED",
                deadman=True,
                linear_x=linear_x,
                angular_z=angular_z,
            )


        except Exception as exc:

            if self._active:

                self._stop_and_release(
                    "JOYSTICK_ERROR_STOP:"
                    +
                    type(
                        exc
                    ).__name__
                )

            else:

                self._publish_state(
                    accepted=False,
                    reason=(
                        "JOYSTICK_REJECTED:"
                        +
                        type(
                            exc
                        ).__name__
                    ),
                    deadman=False,
                )


    def _watchdog_callback(
        self,
    ):

        if not self._active:

            return


        if self._last_joy_monotonic is None:

            self._stop_and_release(
                "JOYSTICK_WATCHDOG_STOP"
            )

            return


        age=(
            time.monotonic()
            -
            self._last_joy_monotonic
        )


        if (
            age
            >
            self.WATCHDOG_SEC
        ):

            self._stop_and_release(
                "JOYSTICK_WATCHDOG_STOP"
            )
