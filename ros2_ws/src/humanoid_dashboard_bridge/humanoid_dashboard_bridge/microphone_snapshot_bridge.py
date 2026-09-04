"""Dashboard 02-65 XVF3800 browser telemetry snapshot bridge."""

from __future__ import annotations

import json
import os
from pathlib import Path
import time

import rclpy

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


OUTPUT_DIR = Path(
    "/tmp/humanoid_dashboard"
)


SNAPSHOT_PATH = (
    OUTPUT_DIR
    /
    "microphone_telemetry.json"
)


def atomic_write(
    path: Path,
    payload: bytes,
):

    temporary = (
        path.with_suffix(
            path.suffix
            +
            ".tmp"
        )
    )


    with open(
        temporary,
        "wb",
    ) as handle:

        handle.write(
            payload
        )

        handle.flush()

        os.fsync(
            handle.fileno()
        )


    os.replace(
        temporary,
        path,
    )


class MicrophoneSnapshotBridge(Node):

    def __init__(
        self,
    ):

        super().__init__(
            "dashboard_microphone_snapshot_bridge"
        )


        OUTPUT_DIR.mkdir(
            parents=True,
            exist_ok=True,
        )


        self._vad = False

        self._doa_deg = 0.0

        self._levels = [
            0.0,
            0.0,
            0.0,
            0.0,
        ]

        self._status = {}

        self._frame_count = 0


        self._vad_sub = (
            self.create_subscription(
                Bool,
                VAD_TOPIC,
                self._vad_callback,
                10,
            )
        )


        self._doa_sub = (
            self.create_subscription(
                Float32,
                DOA_TOPIC,
                self._doa_callback,
                10,
            )
        )


        self._levels_sub = (
            self.create_subscription(
                Float32MultiArray,
                LEVELS_TOPIC,
                self._levels_callback,
                10,
            )
        )


        self._status_sub = (
            self.create_subscription(
                String,
                STATUS_TOPIC,
                self._status_callback,
                10,
            )
        )


        self._snapshot_timer = (
            self.create_timer(
                0.05,
                self._write_snapshot,
            )
        )


        self.get_logger().info(
            "Dashboard 02-65 microphone snapshot bridge started"
        )

        self.get_logger().info(
            "snapshot_output="
            +
            str(
                SNAPSHOT_PATH
            )
        )


    def _vad_callback(
        self,
        message: Bool,
    ):

        self._vad = bool(
            message.data
        )


    def _doa_callback(
        self,
        message: Float32,
    ):

        self._doa_deg = float(
            message.data
        )


    def _levels_callback(
        self,
        message: Float32MultiArray,
    ):

        values = [
            max(
                0.0,
                min(
                    1.0,
                    float(value),
                ),
            )
            for value in message.data[:4]
        ]


        while len(
            values
        ) < 4:

            values.append(
                0.0
            )


        self._levels = values


    def _status_callback(
        self,
        message: String,
    ):

        try:

            self._status = json.loads(
                message.data
            )

        except Exception:

            self._status = {}


    def _write_snapshot(
        self,
    ):

        self._frame_count += 1


        average_level = (
            sum(
                self._levels
            )
            /
            len(
                self._levels
            )
        )


        snapshot = {
            "schema_version":
                "humanoid.dashboard.microphone-telemetry.v1",

            "timestamp_unix":
                time.time(),

            "frame_count":
                self._frame_count,

            "model":
                "XVF3800 USB 4-MIC ARRAY",

            "channel_count":
                4,

            "configured_rate_hz":
                20.0,

            "vad":
                self._vad,

            "doa_deg":
                self._doa_deg,

            "levels":
                self._levels,

            "average_level":
                average_level,

            "vad_topic":
                VAD_TOPIC,

            "doa_topic":
                DOA_TOPIC,

            "levels_topic":
                LEVELS_TOPIC,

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
        }


        atomic_write(
            SNAPSHOT_PATH,
            json.dumps(
                snapshot,
                separators=(
                    ",",
                    ":",
                ),
            ).encode(
                "utf-8"
            ),
        )


def main(
    args=None,
):

    rclpy.init(
        args=args
    )


    node = MicrophoneSnapshotBridge()


    try:

        rclpy.spin(
            node
        )

    finally:

        node.destroy_node()

        rclpy.shutdown()


if __name__ == "__main__":

    main()
