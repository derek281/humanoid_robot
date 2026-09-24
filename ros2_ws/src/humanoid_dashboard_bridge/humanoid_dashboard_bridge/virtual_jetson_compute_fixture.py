"""Dashboard 02-69 virtual Jetson Orin NX compute fixture.

Software simulation only.

This node does not:
- read host operating-system metrics
- access /proc
- access tegrastats
- access nvidia-smi
- connect to a physical Jetson
- create physical network transport
- command actuators

Jetson role in the future physical architecture:
    PERCEPTION / AI COMPUTE

NanoPC T6 remains:
    CONTROL / SAFETY AUTHORITY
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
    "/dashboard_bridge/virtual/jetson/compute"
)


TARGET = (
    "Jetson Orin NX"
)

SOC = (
    "NVIDIA Jetson Orin"
)

GPU_ARCHITECTURE = (
    "NVIDIA Ampere"
)

ROLE = (
    "PERCEPTION_AI_COMPUTE"
)

HOSTNAME = (
    "jetson-orin-nx-virtual"
)

PUBLISH_RATE_HZ = 2.0


class VirtualJetsonComputeFixture(Node):

    def __init__(
        self,
    ):

        super().__init__(
            "dashboard_virtual_jetson_compute_fixture"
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
            "Dashboard 02-69 virtual Jetson Orin NX fixture started"
        )

        self.get_logger().info(
            "role="
            +
            ROLE
        )

        self.get_logger().info(
            "actuator_authority=false"
        )

        self.get_logger().info(
            "simulation_only=true"
        )

        self.get_logger().info(
            "physical_jetson=false"
        )

        self.get_logger().info(
            "host_metrics=false"
        )

        self.get_logger().info(
            "physical_output=false"
        )

        self.get_logger().info(
            "physical_transport=false"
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
            44.0
            +
            13.0
            *
            math.sin(
                0.19
                *
                t
            )
            +
            3.0
            *
            math.sin(
                0.61
                *
                t
            )
        )


        gpu_percent = (
            71.0
            +
            17.0
            *
            math.sin(
                0.15
                *
                t
            )
        )


        ram_percent = (
            49.0
            +
            7.0
            *
            math.sin(
                0.08
                *
                t
            )
        )


        cpu_temperature_c = (
            62.0
            +
            4.0
            *
            math.sin(
                0.10
                *
                t
            )
        )


        gpu_temperature_c = (
            64.0
            +
            5.0
            *
            math.sin(
                0.12
                *
                t
            )
        )


        disk_percent = (
            36.0
            +
            1.5
            *
            math.sin(
                0.025
                *
                t
            )
        )


        load_1m = (
            2.10
            +
            0.75
            *
            math.sin(
                0.16
                *
                t
            )
        )


        return {

            "cpu_percent":
                max(
                    0.0,
                    min(
                        100.0,
                        cpu_percent,
                    ),
                ),

            "gpu_percent":
                max(
                    0.0,
                    min(
                        100.0,
                        gpu_percent,
                    ),
                ),

            "ram_percent":
                max(
                    0.0,
                    min(
                        100.0,
                        ram_percent,
                    ),
                ),

            "cpu_temperature_c":
                cpu_temperature_c,

            "gpu_temperature_c":
                gpu_temperature_c,

            "disk_percent":
                max(
                    0.0,
                    min(
                        100.0,
                        disk_percent,
                    ),
                ),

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


        hottest_temperature = max(
            values[
                "cpu_temperature_c"
            ],
            values[
                "gpu_temperature_c"
            ],
        )


        thermal_state = (
            "NORMAL"
            if hottest_temperature
            <
            80.0
            else
            "HOT"
        )


        payload = {

            "schema_version":
                "humanoid.dashboard.virtual-jetson-compute.v1",

            "timestamp_unix":
                time.time(),

            "sequence":
                self._sequence,

            "online":
                True,

            "target":
                TARGET,

            "hostname":
                HOSTNAME,

            "role":
                ROLE,

            "soc":
                SOC,

            "architecture":
                "aarch64",

            "gpu_architecture":
                GPU_ARCHITECTURE,

            "cpu_cores":
                8,

            "cpu_percent":
                values[
                    "cpu_percent"
                ],

            "gpu_percent":
                values[
                    "gpu_percent"
                ],

            "ram_percent":
                values[
                    "ram_percent"
                ],

            "cpu_temperature_c":
                values[
                    "cpu_temperature_c"
                ],

            "gpu_temperature_c":
                values[
                    "gpu_temperature_c"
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

            "physical_jetson":
                False,

            "host_metrics":
                False,

            "actuator_authority":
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


def main(
    args=None,
):

    rclpy.init(
        args=args
    )


    node = VirtualJetsonComputeFixture()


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
