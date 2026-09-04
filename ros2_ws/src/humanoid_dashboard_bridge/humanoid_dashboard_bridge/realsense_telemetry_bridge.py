"""Dashboard 02-60 RealSense telemetry bridge."""

from __future__ import annotations

import json
import time

from std_msgs.msg import String


class DashboardRealSenseTelemetryBridge:

    INPUT_TOPIC=(
        "/dashboard_bridge/virtual/realsense/status"
    )

    OUTPUT_TOPIC=(
        "/dashboard_bridge/realsense/status"
    )


    def __init__(
        self,
        node,
    ):

        self._node=node

        self._sequence=0

        self._received=False


        self._publisher=(
            node.create_publisher(
                String,
                self.OUTPUT_TOPIC,
                10,
            )
        )


        self._subscription=(
            node.create_subscription(
                String,
                self.INPUT_TOPIC,
                self._callback,
                10,
            )
        )


        node.get_logger().info(
            "Virtual RealSense telemetry bridge enabled"
        )

        node.get_logger().info(
            "realsense_status_input="
            +
            self.INPUT_TOPIC
        )

        node.get_logger().info(
            "realsense_status_output="
            +
            self.OUTPUT_TOPIC
        )

        node.get_logger().info(
            "physical_camera=false"
        )


    def _callback(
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


            if (
                data.get(
                    "physical_transport"
                )
                is not False
            ):

                raise ValueError(
                    "physical_transport must be false"
                )


            if (
                data.get(
                    "physical_camera"
                )
                is not False
            ):

                raise ValueError(
                    "physical_camera must be false"
                )


            source_timestamp=float(
                data.get(
                    "timestamp_unix",
                    time.time(),
                )
            )


            self._sequence += 1


            output=String()


            output.data=json.dumps(
                {
                    "schema_version":
                        "humanoid.dashboard.realsense-bridge-status.v1",

                    "sequence":
                        self._sequence,

                    "timestamp_unix":
                        time.time(),

                    "source_timestamp_unix":
                        source_timestamp,

                    "source_age_sec":
                        max(
                            0.0,
                            time.time()
                            -
                            source_timestamp,
                        ),

                    "online":
                        data.get(
                            "online"
                        )
                        is True,

                    "model":
                        str(
                            data.get(
                                "model",
                                "",
                            )
                        ),

                    "serial":
                        str(
                            data.get(
                                "serial",
                                "",
                            )
                        ),

                    "backend":
                        str(
                            data.get(
                                "backend",
                                "",
                            )
                        ),

                    "virtual_fixture":
                        data.get(
                            "virtual_fixture"
                        )
                        is True,

                    "color":
                        data.get(
                            "color",
                            {},
                        ),

                    "depth":
                        data.get(
                            "depth",
                            {},
                        ),

                    "imu_capable":
                        data.get(
                            "imu_capable"
                        )
                        is True,

                    "imu_stream_enabled":
                        data.get(
                            "imu_stream_enabled"
                        )
                        is True,

                    "simulation_only":
                        True,

                    "physical_camera":
                        False,

                    "physical_output":
                        False,

                    "physical_transport":
                        False,
                },
                separators=(
                    ",",
                    ":",
                ),
            )


            self._publisher.publish(
                output
            )


            if not self._received:

                self._received=True

                self._node.get_logger().info(
                    "first virtual RealSense telemetry received"
                )


        except Exception as exc:

            self._node.get_logger().warning(
                "Rejected virtual RealSense telemetry: "
                +
                str(
                    exc
                )
            )
