"""Dashboard 02-66 speaker state -> browser snapshot bridge."""

from __future__ import annotations

import json
import os
from pathlib import Path

import rclpy

from rclpy.node import Node

from std_msgs.msg import String


STATE_TOPIC = (
    "/dashboard_bridge/virtual/speaker/state"
)


OUTPUT_DIR = Path(
    "/tmp/humanoid_dashboard"
)


SNAPSHOT_PATH = (
    OUTPUT_DIR
    /
    "speaker_state.json"
)


def atomic_write(
    path: Path,
    payload: bytes,
):

    temporary = path.with_suffix(
        path.suffix
        +
        ".tmp"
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


class SpeakerSnapshotBridge(Node):

    def __init__(
        self,
    ):

        super().__init__(
            "dashboard_speaker_snapshot_bridge"
        )


        OUTPUT_DIR.mkdir(
            parents=True,
            exist_ok=True,
        )


        self._subscription = (
            self.create_subscription(
                String,
                STATE_TOPIC,
                self._callback,
                10,
            )
        )


        self.get_logger().info(
            "Dashboard 02-66 speaker snapshot bridge started"
        )

        self.get_logger().info(
            "state_input_topic="
            +
            STATE_TOPIC
        )

        self.get_logger().info(
            "snapshot_output="
            +
            str(
                SNAPSHOT_PATH
            )
        )


    def _callback(
        self,
        message: String,
    ):

        try:

            data = json.loads(
                message.data
            )


        except Exception:

            self.get_logger().warning(
                "Invalid virtual speaker state JSON"
            )

            return


        if (
            data.get(
                "simulation_only"
            )
            is not True
            or
            data.get(
                "physical_speaker"
            )
            is not False
            or
            data.get(
                "physical_output"
            )
            is not False
            or
            data.get(
                "physical_transport"
            )
            is not False
        ):

            self.get_logger().warning(
                "Unsafe speaker state rejected"
            )

            return


        atomic_write(
            SNAPSHOT_PATH,
            json.dumps(
                data,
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


    node = SpeakerSnapshotBridge()


    try:

        rclpy.spin(
            node
        )

    finally:

        node.destroy_node()

        rclpy.shutdown()


if __name__ == "__main__":

    main()
