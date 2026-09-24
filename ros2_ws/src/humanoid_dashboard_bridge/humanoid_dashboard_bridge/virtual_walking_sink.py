"""WSL2 virtual walking Twist sink.

Dashboard 02-54.

Consumes only the virtual namespaced walking command.

No motor or physical output exists.
"""

from __future__ import annotations

import json
import time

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


from geometry_msgs.msg import Twist

from rclpy.node import Node

from std_msgs.msg import String


class VirtualWalkingSink(Node):

    COMMAND_TOPIC=(
        "/dashboard_bridge/virtual/walking/cmd_vel"
    )

    ACK_TOPIC=(
        "/dashboard_bridge/virtual/walking/ack"
    )


    def __init__(
        self,
    ):

        super().__init__(
            "dashboard_virtual_walking_sink"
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
                "Virtual walking sink forbids "
                "physical_output=true"
            )


        self._count=0


        self._ack_publisher=(
            self.create_publisher(
                String,
                self.ACK_TOPIC,
                10,
            )
        )


        self._subscription=(
            self.create_subscription(
                Twist,
                self.COMMAND_TOPIC,
                self._callback,
                10,
            )
        )


        self.get_logger().info(
            "WSL2 virtual walking sink started"
        )

        self.get_logger().info(
            "walking_sink_topic="
            + self.COMMAND_TOPIC
        )

        self.get_logger().info(
            "physical_output=false"
        )


    def _callback(
        self,
        msg,
    ):

        self._count += 1


        ack=String()


        ack.data=json.dumps(
            {
                "schema_version":
                    "humanoid.dashboard.virtual-walking-ack.v1",

                "timestamp_unix":
                    time.time(),

                "accepted":
                    True,

                "count":
                    self._count,

                "linear_x":
                    msg.linear.x,

                "linear_y":
                    msg.linear.y,

                "angular_z":
                    msg.angular.z,

                "simulation_only":
                    True,

                "physical_output":
                    False,

                "physical_transport":
                    False,

                "motor_command":
                    False,
            },
            separators=(
                ",",
                ":",
            ),
        )


        self._ack_publisher.publish(
            ack
        )


def main(
    args=None,
):

    rclpy.init(
        args=args
    )

    node=None


    try:

        node=(
            VirtualWalkingSink()
        )

        _safe_rclpy_spin(
            node
        )


    except KeyboardInterrupt:

        pass


    finally:

        if node is not None:

            node.destroy_node()


        if rclpy.ok():

            rclpy.shutdown()


if __name__=="__main__":

    main()
