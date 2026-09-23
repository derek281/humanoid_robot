"""Dashboard 02-70 virtual distributed-network fixture.

Simulation only.

No socket is created.
No ping is executed.
No SSH connection is created.
No physical Ethernet or DDS transport is enabled.
"""

from __future__ import annotations

import json
import math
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


NETWORK_TOPIC = (
    "/dashboard_bridge/virtual/network/status"
)


PUBLISH_RATE_HZ = 2.0


class VirtualNetworkHealthFixture(Node):

    def __init__(self):

        super().__init__(
            "dashboard_virtual_network_health_fixture"
        )


        self._start = time.monotonic()

        self._sequence = 0


        self._publisher = self.create_publisher(
            String,
            NETWORK_TOPIC,
            10,
        )


        self._timer = self.create_timer(
            1.0 / PUBLISH_RATE_HZ,
            self._publish,
        )


        self.get_logger().info(
            "Dashboard 02-70 virtual network fixture started"
        )

        self.get_logger().info(
            "physical_network=false"
        )

        self.get_logger().info(
            "physical_transport=false"
        )


    def _publish(self):

        t = (
            time.monotonic()
            -
            self._start
        )


        self._sequence += 1


        rtt_ms = (
            2.2
            +
            0.65
            *
            math.sin(
                0.33 * t
            )
        )


        jitter_ms = (
            0.25
            +
            0.10
            *
            math.sin(
                0.47 * t
            )
        )


        packet_loss_pct = (
            0.08
            +
            0.05
            *
            (
                1.0
                +
                math.sin(
                    0.21 * t
                )
            )
        )


        payload = {

            "schema_version":
                "humanoid.dashboard.virtual-network-status.v1",

            "timestamp_unix":
                time.time(),

            "sequence":
                self._sequence,

            "online":
                True,

            "link_state":
                "UP",

            "interface":
                "virtual_ros2_link",

            "source":
                "NanoPC T6",

            "destination":
                "Jetson Orin NX",

            "rtt_ms":
                rtt_ms,

            "jitter_ms":
                jitter_ms,

            "packet_loss_pct":
                packet_loss_pct,

            "dds_peer_visible":
                True,

            "dds_graph_ok":
                True,

            "link_quality":
                "GOOD",

            "configured_rate_hz":
                PUBLISH_RATE_HZ,

            "simulation_only":
                True,

            "virtual_fixture":
                True,

            "physical_network":
                False,

            "physical_nanopc":
                False,

            "physical_jetson":
                False,

            "physical_output":
                False,

            "physical_transport":
                False,
        }


        message = String()

        message.data = json.dumps(
            payload,
            separators=(
                ",",
                ":",
            ),
        )


        self._publisher.publish(
            message
        )


def main(args=None):

    rclpy.init(
        args=args
    )


    node = VirtualNetworkHealthFixture()


    try:

        _safe_rclpy_spin(
            node
        )

    finally:

        node.destroy_node()

        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":

    main()
