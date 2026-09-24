"""Dashboard 02-65 virtual XVF3800 microphone-array fixture.

Publishes virtual VAD, DOA, channel levels and status.

Dashboard 02 only.
No physical USB/audio device is opened.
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

from std_msgs.msg import (
    Bool,
    Float32,
    Float32MultiArray,
    String,
)


VAD_TOPIC = (
    "/dashboard_bridge/virtual/microphone/vad"
)

DOA_TOPIC = (
    "/dashboard_bridge/virtual/microphone/doa"
)

LEVELS_TOPIC = (
    "/dashboard_bridge/virtual/microphone/levels"
)

STATUS_TOPIC = (
    "/dashboard_bridge/virtual/microphone/status"
)


MODEL = (
    "XVF3800 USB 4-MIC ARRAY"
)

CHANNEL_COUNT = 4

TELEMETRY_RATE_HZ = 20.0


class VirtualMicrophoneFixture(Node):

    def __init__(
        self,
    ):

        super().__init__(
            "dashboard_virtual_microphone_fixture"
        )


        self._start = (
            time.monotonic()
        )

        self._sequence = 0


        self._vad_pub = (
            self.create_publisher(
                Bool,
                VAD_TOPIC,
                10,
            )
        )


        self._doa_pub = (
            self.create_publisher(
                Float32,
                DOA_TOPIC,
                10,
            )
        )


        self._levels_pub = (
            self.create_publisher(
                Float32MultiArray,
                LEVELS_TOPIC,
                10,
            )
        )


        self._status_pub = (
            self.create_publisher(
                String,
                STATUS_TOPIC,
                10,
            )
        )


        self._telemetry_timer = (
            self.create_timer(
                1.0
                /
                TELEMETRY_RATE_HZ,
                self._publish_telemetry,
            )
        )


        self._status_timer = (
            self.create_timer(
                0.5,
                self._publish_status,
            )
        )


        self.get_logger().info(
            "Dashboard 02-65 virtual XVF3800 fixture started"
        )

        self.get_logger().info(
            "model="
            +
            MODEL
        )

        self.get_logger().info(
            f"channel_count={CHANNEL_COUNT}"
        )

        self.get_logger().info(
            f"telemetry_rate_hz={TELEMETRY_RATE_HZ:.1f}"
        )

        self.get_logger().info(
            "simulation_only=true"
        )

        self.get_logger().info(
            "physical_microphone=false"
        )

        self.get_logger().info(
            "physical_output=false"
        )

        self.get_logger().info(
            "physical_transport=false"
        )


    def _virtual_state(
        self,
    ):

        t = (
            time.monotonic()
            -
            self._start
        )


        # Speech alternates on/off approximately every 4 seconds.
        phase = (
            int(
                t
                /
                4.0
            )
            %
            2
        )


        vad = (
            phase
            ==
            0
        )


        # Slowly moving virtual sound source.
        doa_deg = (
            (
                180.0
                +
                150.0
                *
                math.sin(
                    0.23
                    *
                    t
                )
            )
            %
            360.0
        )


        base = (
            0.62
            if vad
            else
            0.08
        )


        levels = []


        for channel in range(
            CHANNEL_COUNT
        ):

            modulation = (
                0.12
                *
                math.sin(
                    1.4
                    *
                    t
                    +
                    channel
                    *
                    1.1
                )
            )


            value = max(
                0.0,
                min(
                    1.0,
                    base
                    +
                    modulation,
                ),
            )


            levels.append(
                float(
                    value
                )
            )


        return (
            vad,
            doa_deg,
            levels,
        )


    def _publish_telemetry(
        self,
    ):

        (
            vad,
            doa_deg,
            levels,
        ) = self._virtual_state()


        vad_msg = Bool()

        vad_msg.data = bool(
            vad
        )


        doa_msg = Float32()

        doa_msg.data = float(
            doa_deg
        )


        levels_msg = Float32MultiArray()

        levels_msg.data = levels


        self._vad_pub.publish(
            vad_msg
        )

        self._doa_pub.publish(
            doa_msg
        )

        self._levels_pub.publish(
            levels_msg
        )


        self._sequence += 1


    def _publish_status(
        self,
    ):

        (
            vad,
            doa_deg,
            levels,
        ) = self._virtual_state()


        message = String()


        message.data = json.dumps(
            {
                "schema_version":
                    "humanoid.dashboard.virtual-microphone-status.v1",

                "timestamp_unix":
                    time.time(),

                "sequence":
                    self._sequence,

                "online":
                    True,

                "model":
                    MODEL,

                "channel_count":
                    CHANNEL_COUNT,

                "configured_rate_hz":
                    TELEMETRY_RATE_HZ,

                "vad":
                    vad,

                "doa_deg":
                    doa_deg,

                "levels":
                    levels,

                "simulation_only":
                    True,

                "virtual_fixture":
                    True,

                "physical_microphone":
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


        self._status_pub.publish(
            message
        )


def main(
    args=None,
):

    rclpy.init(
        args=args
    )


    node = VirtualMicrophoneFixture()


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
