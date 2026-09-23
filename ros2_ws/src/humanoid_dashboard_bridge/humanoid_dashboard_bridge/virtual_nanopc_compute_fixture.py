"""Dashboard 02-68 virtual NanoPC T6 compute fixture.

Dashboard 02 software simulation only.

This node deliberately DOES NOT:
- read /proc
- use psutil
- execute system monitoring utilities
- connect to a physical NanoPC T6
- use SSH
- create physical network transport

It publishes a deterministic virtual compute profile for
Dashboard development.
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


COMPUTE_TOPIC = (
    "/dashboard_bridge/virtual/nanopc/compute"
)


MODEL = (
    "NanoPC T6"
)

SOC = (
    "Rockchip RK3588"
)

ROLE = (
    "CONTROL_SAFETY_AUTHORITY"
)

HOSTNAME = (
    "nanopc-t6-virtual"
)

PUBLISH_RATE_HZ = 2.0


class VirtualNanoPcComputeFixture(Node):

    def __init__(
        self,
    ):

        super().__init__(
            "dashboard_virtual_nanopc_compute_fixture"
        )


        self._start_monotonic = (
            time.monotonic()
        )

        self._sequence = 0


        self._publisher = (
            self.create_publisher(
                String,
                COMPUTE_TOPIC,
                10,
            )
        )


        self._timer = (
            self.create_timer(
                1.0
                /
                PUBLISH_RATE_HZ,
                self._publish,
            )
        )


        self.get_logger().info(
            "Dashboard 02-68 virtual NanoPC T6 compute fixture started"
        )

        self.get_logger().info(
            "target="
            +
            MODEL
        )

        self.get_logger().info(
            "role="
            +
            ROLE
        )

        self.get_logger().info(
            "simulation_only=true"
        )

        self.get_logger().info(
            "physical_nanopc=false"
        )

        self.get_logger().info(
            "physical_output=false"
        )

        self.get_logger().info(
            "physical_transport=false"
        )

        self.get_logger().info(
            "host_metrics=false"
        )


    def _values(
        self,
    ):

        t = (
            time.monotonic()
            -
            self._start_monotonic
        )


        cpu_percent = (
            38.0
            +
            11.0
            *
            math.sin(
                0.22
                *
                t
            )
            +
            4.0
            *
            math.sin(
                0.71
                *
                t
            )
        )


        ram_percent = (
            42.0
            +
            4.0
            *
            math.sin(
                0.08
                *
                t
            )
        )


        temperature_c = (
            57.0
            +
            4.0
            *
            math.sin(
                0.10
                *
                t
            )
            +
            1.2
            *
            math.sin(
                0.41
                *
                t
            )
        )


        disk_percent = (
            31.0
            +
            1.2
            *
            math.sin(
                0.025
                *
                t
            )
        )


        load_1m = (
            1.20
            +
            0.45
            *
            math.sin(
                0.17
                *
                t
            )
        )


        cpu_percent = max(
            0.0,
            min(
                100.0,
                cpu_percent,
            ),
        )


        ram_percent = max(
            0.0,
            min(
                100.0,
                ram_percent,
            ),
        )


        disk_percent = max(
            0.0,
            min(
                100.0,
                disk_percent,
            ),
        )


        return {
            "cpu_percent":
                cpu_percent,

            "ram_percent":
                ram_percent,

            "temperature_c":
                temperature_c,

            "disk_percent":
                disk_percent,

            "load_1m":
                load_1m,

            "uptime_sec":
                t,
        }


    def _publish(
        self,
    ):

        values = self._values()


        self._sequence += 1


        thermal_state = (
            "NORMAL"
            if values[
                "temperature_c"
            ]
            <
            75.0
            else
            "HOT"
        )


        payload = {
            "schema_version":
                "humanoid.dashboard.virtual-nanopc-compute.v1",

            "timestamp_unix":
                time.time(),

            "sequence":
                self._sequence,

            "online":
                True,

            "target":
                MODEL,

            "hostname":
                HOSTNAME,

            "role":
                ROLE,

            "soc":
                SOC,

            "architecture":
                "aarch64",

            "cpu_cores":
                8,

            "cpu_percent":
                values[
                    "cpu_percent"
                ],

            "ram_percent":
                values[
                    "ram_percent"
                ],

            "temperature_c":
                values[
                    "temperature_c"
                ],

            "disk_percent":
                values[
                    "disk_percent"
                ],

            "load_1m":
                values[
                    "load_1m"
                ],

            "uptime_sec":
                values[
                    "uptime_sec"
                ],

            "thermal_state":
                thermal_state,

            "throttled":
                False,

            "configured_rate_hz":
                PUBLISH_RATE_HZ,

            "simulation_only":
                True,

            "virtual_fixture":
                True,

            "physical_nanopc":
                False,

            "physical_output":
                False,

            "physical_transport":
                False,

            "host_metrics":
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


def main(
    args=None,
):

    rclpy.init(
        args=args
    )


    node = VirtualNanoPcComputeFixture()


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
