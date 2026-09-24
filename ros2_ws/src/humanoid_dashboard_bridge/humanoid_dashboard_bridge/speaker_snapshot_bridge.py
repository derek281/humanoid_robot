"""Dashboard Layer 02-07 speaker telemetry snapshot bridge."""

from __future__ import annotations

import json
import os
import time
from pathlib import Path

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

from humanoid_audio_msgs.msg import SpeakerState


DEFAULT_STATE_TOPIC = "/speaker/state"
DEFAULT_OUTPUT_PATH = "/tmp/humanoid_dashboard/speaker_state.json"


def atomic_write(path: Path, payload: bytes) -> None:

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
        with open(temporary, "wb") as handle:
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())

        os.replace(
            temporary,
            path,
        )

    finally:
        try:
            temporary.unlink()
        except FileNotFoundError:
            pass


class SpeakerSnapshotBridge(Node):

    def __init__(self) -> None:

        super().__init__(
            "dashboard_speaker_snapshot_bridge"
        )

        self.declare_parameter(
            "state_topic",
            DEFAULT_STATE_TOPIC,
        )

        self.declare_parameter(
            "snapshot_output",
            DEFAULT_OUTPUT_PATH,
        )

        self.declare_parameter(
            "offline_timeout_sec",
            2.0,
        )

        self.state_topic = str(
            self.get_parameter(
                "state_topic"
            ).value
        )

        self.output_path = Path(
            str(
                self.get_parameter(
                    "snapshot_output"
                ).value
            )
        )

        self.offline_timeout_sec = float(
            self.get_parameter(
                "offline_timeout_sec"
            ).value
        )

        self.sequence = 0
        self.last_message_monotonic = None
        self.last_state = None

        self.subscription = self.create_subscription(
            SpeakerState,
            self.state_topic,
            self._state_callback,
            10,
        )

        self.timer = self.create_timer(
            0.5,
            self._write_snapshot,
        )

        self.get_logger().info(
            "Dashboard Layer 02-07 speaker snapshot bridge started"
        )

        self.get_logger().info(
            "state_topic=" + self.state_topic
        )

        self.get_logger().info(
            "snapshot_output=" + str(self.output_path)
        )

    def _state_callback(
        self,
        msg: SpeakerState,
    ) -> None:

        self.last_state = msg
        self.last_message_monotonic = time.monotonic()
        self.sequence += 1

        self._write_snapshot()

    def _is_online(self) -> bool:

        if self.last_message_monotonic is None:
            return False

        age = (
            time.monotonic()
            - self.last_message_monotonic
        )

        return age <= self.offline_timeout_sec

    def _snapshot(self) -> dict:

        msg = self.last_state

        if msg is None:
            return {
                "schema_version":
                    "humanoid.dashboard.speaker-state.v2",

                "timestamp_unix":
                    0.0,

                "sequence":
                    self.sequence,

                "online":
                    False,

                "model":
                    "Humanoid Speaker Output",

                "device_connected":
                    False,

                "playback_active":
                    False,

                "gain":
                    0.0,

                "muted":
                    False,

                "playback_state":
                    "OFFLINE",

                "queue_frames":
                    0,

                "frames_received":
                    0,

                "frames_played":
                    0,

                "dropped_frames":
                    0,

                "stale_frames":
                    0,

                "underrun_count":
                    0,

                "reconnect_count":
                    0,

                "sample_rate":
                    0,

                "channels":
                    0,

                "samples_per_channel":
                    0,

                "encoding":
                    "",

                "backend":
                    "",

                "device":
                    "",

                "status":
                    "NO_STATE",

                "state_topic":
                    self.state_topic,

                "simulation_only":
                    False,

                "virtual_fixture":
                    False,

                "physical_speaker":
                    False,

                "physical_output":
                    False,

                "physical_transport":
                    False,
            }

        timestamp_unix = (
            float(msg.header.stamp.sec)
            + float(msg.header.stamp.nanosec)
            / 1_000_000_000.0
        )

        backend = str(msg.backend)
        device_connected = bool(
            msg.device_connected
        )

        playback_active = bool(
            msg.playback_active
        )

        physical_backend = (
            backend.lower() == "alsa"
        )

        return {
            "schema_version":
                "humanoid.dashboard.speaker-state.v2",

            "timestamp_unix":
                timestamp_unix,

            "sequence":
                self.sequence,

            "online":
                self._is_online(),

            "model":
                "Humanoid Speaker Output",

            "device_connected":
                device_connected,

            "playback_active":
                playback_active,

            "gain":
                float(msg.gain),

            "muted":
                bool(msg.muted),

            "playback_state":
                (
                    "PLAYING"
                    if playback_active
                    else "IDLE"
                ),

            "queue_frames":
                int(msg.queue_frames),

            "frames_received":
                int(msg.frames_received),

            "frames_played":
                int(msg.frames_played),

            "dropped_frames":
                int(msg.dropped_frames),

            "stale_frames":
                int(msg.stale_frames),

            "underrun_count":
                int(msg.underrun_count),

            "reconnect_count":
                int(msg.reconnect_count),

            "sample_rate":
                int(msg.sample_rate),

            "channels":
                int(msg.channels),

            "samples_per_channel":
                int(msg.samples_per_channel),

            "encoding":
                str(msg.encoding),

            "backend":
                backend,

            "device":
                str(msg.device),

            "status":
                str(msg.status),

            "state_topic":
                self.state_topic,

            "simulation_only":
                False,

            "virtual_fixture":
                False,

            "physical_speaker":
                physical_backend,

            "physical_output":
                device_connected,

            "physical_transport":
                device_connected,
        }

    def _write_snapshot(self) -> None:

        payload = json.dumps(
            self._snapshot(),
            separators=(",", ":"),
        ).encode("utf-8")

        atomic_write(
            self.output_path,
            payload,
        )


def main(args=None) -> None:

    rclpy.init(args=args)

    node = SpeakerSnapshotBridge()

    try:
        _safe_rclpy_spin(node)

    except KeyboardInterrupt:
        pass

    finally:
        node.destroy_node()

        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
