"""Dashboard ReSpeaker XVF3800 telemetry snapshot bridge."""

from __future__ import annotations

from array import array
import json
import math
import os
from pathlib import Path
import sys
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
from rclpy.qos import qos_profile_sensor_data

from std_msgs.msg import Bool

from humanoid_audio_msgs.msg import (
    AudioFrame,
    DirectionOfArrival,
)


RAW_TOPIC = "/microphone_array/audio/raw"
DOA_TOPIC = "/microphone_array/doa"
VAD_TOPIC = "/microphone_array/vad"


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

    path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    temporary = path.with_name(
        "."
        + path.name
        + "."
        + str(os.getpid())
        + "."
        + str(time.time_ns())
        + ".tmp"
    )

    try:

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

    finally:

        try:
            temporary.unlink()

        except FileNotFoundError:
            pass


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


        self._source_mode = str(
            self.declare_parameter(
                "source_mode",
                "virtual",
            ).value
        ).strip().lower()


        if self._source_mode not in (
            "virtual",
            "physical",
        ):

            raise ValueError(
                "source_mode must be "
                "'virtual' or 'physical'"
            )


        self._snapshot_rate_hz = float(
            self.declare_parameter(
                "snapshot_rate_hz",
                20.0,
            ).value
        )


        if self._snapshot_rate_hz <= 0.0:

            raise ValueError(
                "snapshot_rate_hz must be > 0"
            )


        self._vad = False

        self._doa_deg = 0.0

        self._doa_valid = False

        self._levels = [
            0.0,
            0.0,
            0.0,
            0.0,
        ]


        self._audio_sample_rate_hz = 0

        self._raw_channel_count = 0

        self._samples_per_channel = 0

        self._encoding = ""

        self._audio_frame_count = 0

        self._last_audio_unix = 0.0


        self._raw_sub = self.create_subscription(
            AudioFrame,
            RAW_TOPIC,
            self._raw_callback,
            qos_profile_sensor_data,
        )


        self._doa_sub = self.create_subscription(
            DirectionOfArrival,
            DOA_TOPIC,
            self._doa_callback,
            qos_profile_sensor_data,
        )


        self._vad_sub = self.create_subscription(
            Bool,
            VAD_TOPIC,
            self._vad_callback,
            qos_profile_sensor_data,
        )


        self._snapshot_timer = self.create_timer(
            1.0 / self._snapshot_rate_hz,
            self._write_snapshot,
        )


        self.get_logger().info(
            "Dashboard ReSpeaker microphone snapshot bridge started"
        )

        self.get_logger().info(
            f"source_mode={self._source_mode}"
        )

        self.get_logger().info(
            f"raw_topic={RAW_TOPIC}"
        )

        self.get_logger().info(
            f"doa_topic={DOA_TOPIC}"
        )

        self.get_logger().info(
            f"vad_topic={VAD_TOPIC}"
        )

        self.get_logger().info(
            "snapshot_output="
            + str(SNAPSHOT_PATH)
        )


    @staticmethod
    def _calculate_levels(
        message: AudioFrame,
    ):

        zero_levels = [
            0.0,
            0.0,
            0.0,
            0.0,
        ]


        if message.encoding != "S16_LE":

            return zero_levels


        channels = int(
            message.channels
        )


        if channels <= 0:

            return zero_levels


        payload = bytes(
            message.data
        )


        if (
            len(payload) == 0
            or
            len(payload) % 2 != 0
        ):

            return zero_levels


        samples = array(
            "h"
        )

        samples.frombytes(
            payload
        )


        if sys.byteorder != "little":

            samples.byteswap()


        if len(samples) < channels:

            return zero_levels


        levels = []


        for channel in range(
            min(
                channels,
                4,
            )
        ):

            values = samples[
                channel::channels
            ]


            if not values:

                levels.append(
                    0.0
                )

                continue


            mean_square = (
                sum(
                    float(value)
                    *
                    float(value)
                    for value in values
                )
                /
                len(values)
            )


            rms = math.sqrt(
                mean_square
            )


            normalized = (
                rms
                /
                32768.0
            )


            levels.append(
                max(
                    0.0,
                    min(
                        1.0,
                        normalized,
                    ),
                )
            )


        while len(levels) < 4:

            levels.append(
                0.0
            )


        return levels


    def _raw_callback(
        self,
        message: AudioFrame,
    ):

        self._audio_sample_rate_hz = int(
            message.sample_rate
        )

        self._raw_channel_count = int(
            message.channels
        )

        self._samples_per_channel = int(
            message.samples_per_channel
        )

        self._encoding = str(
            message.encoding
        )

        self._levels = (
            self._calculate_levels(
                message
            )
        )

        self._audio_frame_count += 1

        # Use actual audio reception time for
        # Dashboard ONLINE/OFFLINE detection.
        self._last_audio_unix = (
            time.time()
        )


    def _doa_callback(
        self,
        message: DirectionOfArrival,
    ):

        self._doa_valid = bool(
            message.valid
        )


        if (
            self._doa_valid
            and
            math.isfinite(
                float(
                    message.azimuth_deg
                )
            )
        ):

            self._doa_deg = (
                float(
                    message.azimuth_deg
                )
                %
                360.0
            )


    def _vad_callback(
        self,
        message: Bool,
    ):

        self._vad = bool(
            message.data
        )


    def _write_snapshot(
        self,
    ):

        average_level = (
            sum(
                self._levels
            )
            /
            len(
                self._levels
            )
        )


        physical = (
            self._source_mode
            ==
            "physical"
        )


        virtual = (
            self._source_mode
            ==
            "virtual"
        )


        snapshot = {
            "schema_version":
                "humanoid.dashboard.microphone-telemetry.v2",

            # IMPORTANT:
            # this is last RAW AUDIO reception,
            # not snapshot-generation time.
            "timestamp_unix":
                self._last_audio_unix,

            "frame_count":
                self._audio_frame_count,

            "model":
                "ReSpeaker XVF3800",

            # Four level bars correspond to
            # the four RAW microphone channels.
            "channel_count":
                4,

            # Browser snapshot frequency.
            "configured_rate_hz":
                self._snapshot_rate_hz,

            "audio_sample_rate_hz":
                self._audio_sample_rate_hz,

            "raw_channel_count":
                self._raw_channel_count,

            "samples_per_channel":
                self._samples_per_channel,

            "encoding":
                self._encoding,

            "vad":
                self._vad,

            "doa_deg":
                self._doa_deg,

            "doa_valid":
                self._doa_valid,

            "levels":
                self._levels,

            "average_level":
                average_level,

            "raw_topic":
                RAW_TOPIC,

            "vad_topic":
                VAD_TOPIC,

            "doa_topic":
                DOA_TOPIC,

            # Levels are calculated from
            # the canonical RAW AudioFrame.
            "levels_topic":
                RAW_TOPIC,

            "simulation_only":
                virtual,

            "virtual_fixture":
                virtual,

            "physical_microphone":
                physical,

            # This node represents input,
            # not speaker output.
            "physical_output":
                False,

            "physical_transport":
                physical,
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

    node = (
        MicrophoneSnapshotBridge()
    )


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
