#!/usr/bin/env python3

"""
Existing Humanoid Dashboard perception snapshot bridge.

Unified perception contract:

Input:
    /perception/fused/result
    std_msgs/msg/String

Output file:
    /tmp/humanoid_dashboard/perception_fused_result.json

This component does not perform perception.
It only snapshots the already-fused Jetson result for FastAPI.
"""

from __future__ import annotations

import json
import os
import time
from pathlib import Path

import rclpy

from rclpy.node import Node
from rclpy.qos import QoSProfile

from std_msgs.msg import String


SOURCE_TOPIC = (
    "/perception/fused/result"
)

OUTPUT_DIR = Path(
    "/tmp/humanoid_dashboard"
)

SNAPSHOT_PATH = (
    OUTPUT_DIR
    /
    "perception_fused_result.json"
)


def atomic_write_text(
    path: Path,
    text: str,
):

    temporary = path.with_suffix(
        path.suffix
        +
        ".tmp."
        +
        str(
            os.getpid()
        )
    )


    temporary.write_text(
        text
    )


    os.replace(
        temporary,
        path,
    )


class PerceptionSnapshotBridge(
    Node
):

    def __init__(self):

        super().__init__(
            "dashboard_perception_snapshot_bridge"
        )


        OUTPUT_DIR.mkdir(
            parents=True,
            exist_ok=True,
        )


        self._frame_count = 0


        qos = QoSProfile(
            depth=5
        )


        self._subscription = (
            self.create_subscription(
                String,
                SOURCE_TOPIC,
                self._on_result,
                qos,
            )
        )


        self.get_logger().info(
            "Dashboard unified perception "
            "result snapshot bridge started"
        )

        self.get_logger().info(
            "source_topic="
            +
            SOURCE_TOPIC
        )

        self.get_logger().info(
            "snapshot="
            +
            str(
                SNAPSHOT_PATH
            )
        )


    def _on_result(
        self,
        message: String,
    ):

        try:

            payload = json.loads(
                message.data
            )

        except Exception as exc:

            self.get_logger().warning(
                "Rejected fused perception JSON: "
                +
                str(exc)
            )

            return


        if not isinstance(
            payload,
            dict,
        ):

            self.get_logger().warning(
                "Rejected fused perception result: "
                "root must be JSON object"
            )

            return


        self._frame_count += 1


        #
        # Preserve the Jetson-produced payload.
        # Add dashboard transport metadata only.
        #
        snapshot = dict(
            payload
        )


        snapshot[
            "dashboard_received_timestamp_unix"
        ] = time.time()


        snapshot[
            "dashboard_frame_count"
        ] = self._frame_count


        snapshot[
            "dashboard_source_topic"
        ] = SOURCE_TOPIC


        snapshot[
            "single_visual_stream"
        ] = True


        try:

            atomic_write_text(
                SNAPSHOT_PATH,
                json.dumps(
                    snapshot,
                    indent=2,
                    ensure_ascii=False,
                ),
            )

        except Exception as exc:

            self.get_logger().warning(
                "Fused perception snapshot "
                "write failed: "
                +
                str(exc)
            )

            return


        if (
            self._frame_count == 1
            or
            self._frame_count % 25 == 0
        ):

            self.get_logger().info(
                "fused perception result active: "
                f"frames={self._frame_count}, "
                "active_functions="
                +
                str(
                    snapshot.get(
                        "active_functions",
                        [],
                    )
                )
            )


def main(
    args=None,
):

    rclpy.init(
        args=args
    )


    node = (
        PerceptionSnapshotBridge()
    )


    try:

        rclpy.spin(
            node
        )

    except KeyboardInterrupt:
        pass

    finally:

        node.destroy_node()

        rclpy.shutdown()


if __name__ == "__main__":
    main()
