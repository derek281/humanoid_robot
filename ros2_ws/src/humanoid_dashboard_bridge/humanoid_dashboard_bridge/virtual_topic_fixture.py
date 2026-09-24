"""Virtual NanoPC / Jetson ROS telemetry fixture.

Dashboard 02-44.

Runs only on the WSL2 development computer.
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


from rclpy.node import Node

from std_msgs.msg import String


class VirtualTopicFixture(Node):

    def __init__(
        self,
    ):

        super().__init__(
            "dashboard_virtual_topic_fixture"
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
                "Virtual topic fixture forbids "
                "physical_output=true"
            )


        self._sequence=0


        self._nanopc_pub=(
            self.create_publisher(
                String,
                "/dashboard_bridge/virtual/nanopc/status",
                10,
            )
        )


        self._jetson_pub=(
            self.create_publisher(
                String,
                "/dashboard_bridge/virtual/jetson/status",
                10,
            )
        )


        self._perception_pub=(
            self.create_publisher(
                String,
                "/dashboard_bridge/virtual/perception/status",
                10,
            )
        )


        self._timer=(
            self.create_timer(
                0.2,
                self._publish,
            )
        )


        self.get_logger().info(
            "WSL2 virtual dashboard topic fixture started"
        )

        self.get_logger().info(
            "physical_output=false"
        )


    def _message(
        self,
        kind,
        payload,
    ):

        msg=String()

        msg.data=json.dumps(
            {
                "schema_version":
                    "humanoid.dashboard.virtual-telemetry.v1",

                "source":
                    "WSL2_VIRTUAL_FIXTURE",

                "kind":
                    kind,

                "sequence":
                    self._sequence,

                "timestamp_unix":
                    time.time(),

                "physical":
                    False,

                "payload":
                    payload,
            },
            separators=(
                ",",
                ":",
            ),
        )

        return msg


    def _publish(
        self,
    ):

        self._sequence += 1


        self._nanopc_pub.publish(
            self._message(
                "nanopc_status",
                {
                    "role":
                        "FUTURE_CONTROL_TARGET",

                    "state":
                        "VIRTUAL",

                    "physical_board_present":
                        False,
                },
            )
        )


        self._jetson_pub.publish(
            self._message(
                "jetson_status",
                {
                    "role":
                        "FUTURE_PERCEPTION_TARGET",

                    "state":
                        "VIRTUAL",

                    "physical_board_present":
                        False,
                },
            )
        )


        self._perception_pub.publish(
            self._message(
                "perception_status",
                {
                    "state":
                        "SIMULATED",

                    "realsense":
                        "VIRTUAL",

                    "lidar":
                        "VIRTUAL",

                    "slam":
                        "VIRTUAL",
                },
            )
        )


def main(
    args=None,
):

    rclpy.init(
        args=args
    )

    node=None


    try:

        node=VirtualTopicFixture()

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
