"""Virtual ros2_control command sink.

Dashboard 02-51.

Represents a future controller input endpoint without any
hardware output.
"""

from __future__ import annotations

import json
import math

import rclpy
from rclpy.executors import ExternalShutdownException


def _safe_rclpy_spin(*args, **kwargs):
    """
    Spin until normal ROS shutdown.

    Ctrl+C may invalidate the rclpy context before spin()
    returns.  That is a normal shutdown condition and must
    not be printed as a traceback.
    """
    try:
        return rclpy.spin(
            *args,
            **kwargs,
        )

    except (
        KeyboardInterrupt,
        ExternalShutdownException,
    ):
        return None


from rclpy.node import Node

from std_msgs.msg import String

from .joint_contract import (
    CANONICAL_JOINTS,
    JOINT_COUNT,
)


class VirtualRos2ControlCommandSink(Node):

    COMMAND_TOPIC=(
        "/dashboard_bridge/virtual/ros2_control/joint_command"
    )

    ACK_TOPIC=(
        "/dashboard_bridge/virtual/ros2_control/joint_command_ack"
    )


    def __init__(self):

        super().__init__(
            "dashboard_virtual_ros2_control_command_sink"
        )


        self.declare_parameter(
            "physical_output",
            False,
        )


        if bool(
            self.get_parameter(
                "physical_output"
            ).value
        ):

            raise RuntimeError(
                "Virtual command sink forbids "
                "physical_output=true"
            )


        self._accepted=0
        self._rejected=0


        self._ack=(
            self.create_publisher(
                String,
                self.ACK_TOPIC,
                10,
            )
        )


        self._subscription=(
            self.create_subscription(
                String,
                self.COMMAND_TOPIC,
                self._callback,
                10,
            )
        )


        self.get_logger().info(
            "WSL2 virtual ros2_control command sink started"
        )

        self.get_logger().info(
            "physical_output=false"
        )


    def _callback(
        self,
        message,
    ):

        accepted=False
        reason="INVALID"


        try:

            data=json.loads(
                message.data
            )


            names=data.get(
                "joint_names",
                [],
            )

            positions=data.get(
                "positions",
                [],
            )


            accepted=(

                names
                ==
                list(
                    CANONICAL_JOINTS
                )

                and
                len(
                    positions
                )
                ==
                JOINT_COUNT

                and
                all(
                    math.isfinite(
                        float(
                            value
                        )
                    )

                    for value
                    in positions
                )

                and
                data.get(
                    "safety_gate_passed"
                )
                is True

                and
                data.get(
                    "physical_output"
                )
                is False

                and
                data.get(
                    "direct_hardware_command"
                )
                is False
            )


            reason=(
                "ACCEPTED_VIRTUAL_COMMAND"
                if accepted
                else "COMMAND_CONTRACT_REJECTED"
            )


        except Exception as exc:

            reason=(
                "PARSE_OR_VALIDATION_ERROR:"
                + type(
                    exc
                ).__name__
            )


        if accepted:

            self._accepted += 1

        else:

            self._rejected += 1


        ack=String()


        ack.data=json.dumps(
            {
                "accepted":
                    accepted,

                "reason":
                    reason,

                "accepted_count":
                    self._accepted,

                "rejected_count":
                    self._rejected,

                "simulation_only":
                    True,

                "physical_output":
                    False,
            },
            separators=(",", ":"),
        )


        self._ack.publish(
            ack
        )


def main(args=None):

    rclpy.init(args=args)

    node=None

    try:

        node=(
            VirtualRos2ControlCommandSink()
        )

        _safe_rclpy_spin(node)

    except KeyboardInterrupt:

        pass

    finally:

        if node is not None:
            node.destroy_node()

        if rclpy.ok():
            rclpy.shutdown()


if __name__=="__main__":
    main()
