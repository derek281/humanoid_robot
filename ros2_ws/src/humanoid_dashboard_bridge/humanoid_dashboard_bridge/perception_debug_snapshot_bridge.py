#!/usr/bin/env python3

"""
Existing Humanoid Dashboard perception image bridge.

Unified perception contract:

Input:
    /perception/fused/image/compressed
    sensor_msgs/msg/CompressedImage

Output:
    /tmp/humanoid_dashboard/perception_fused.jpg
    /tmp/humanoid_dashboard/perception_fused_image.json

The JPEG is already rendered by Jetson.
No object boxes, OCR, face labels, masks, etc. are drawn here.
"""

from __future__ import annotations

import json
import os
import time
from pathlib import Path

import rclpy

from rclpy.node import Node
from rclpy.qos import QoSProfile

from sensor_msgs.msg import (
    CompressedImage,
)


SOURCE_TOPIC = (
    "/perception/fused/image/compressed"
)

OUTPUT_DIR = Path(
    "/tmp/humanoid_dashboard"
)

JPEG_PATH = (
    OUTPUT_DIR
    /
    "perception_fused.jpg"
)

META_PATH = (
    OUTPUT_DIR
    /
    "perception_fused_image.json"
)


def atomic_write_bytes(
    path: Path,
    payload: bytes,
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


    temporary.write_bytes(
        payload
    )


    os.replace(
        temporary,
        path,
    )


def atomic_write_json(
    path: Path,
    payload: dict,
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
        json.dumps(
            payload,
            indent=2,
        )
    )


    os.replace(
        temporary,
        path,
    )


class PerceptionDebugSnapshotBridge(
    Node
):

    def __init__(self):

        super().__init__(
            "dashboard_perception_debug_snapshot_bridge"
        )


        OUTPUT_DIR.mkdir(
            parents=True,
            exist_ok=True,
        )


        self._frame_count = 0


        qos = QoSProfile(
            depth=3
        )


        self._subscription = (
            self.create_subscription(
                CompressedImage,
                SOURCE_TOPIC,
                self._on_image,
                qos,
            )
        )


        self.get_logger().info(
            "Dashboard unified fused-image "
            "snapshot bridge started"
        )

        self.get_logger().info(
            "source_topic="
            +
            SOURCE_TOPIC
        )

        self.get_logger().info(
            "jpeg_output="
            +
            str(
                JPEG_PATH
            )
        )


    def _on_image(
        self,
        message: CompressedImage,
    ):

        payload = bytes(
            message.data
        )


        if not payload:

            return


        image_format = (
            message.format
            or
            "jpeg"
        )


        #
        # Fusion node contract is one JPEG.
        #
        if (
            "jpeg"
            not in image_format.lower()
            and
            "jpg"
            not in image_format.lower()
        ):

            self.get_logger().warning(
                "Unexpected fused image format: "
                +
                image_format
            )


        self._frame_count += 1


        try:

            atomic_write_bytes(
                JPEG_PATH,
                payload,
            )


            atomic_write_json(
                META_PATH,
                {
                    "schema_version":
                        "humanoid.dashboard."
                        "perception-fused-image.v1",

                    "timestamp_unix":
                        time.time(),

                    "frame_count":
                        self._frame_count,

                    "source_topic":
                        SOURCE_TOPIC,

                    "format":
                        image_format,

                    "frame_id":
                        message.header.frame_id,

                    "jpeg_path":
                        str(
                            JPEG_PATH
                        ),

                    "jpeg_bytes":
                        len(
                            payload
                        ),

                    "single_visual_stream":
                        True,

                    "fused_overlay":
                        True,

                    "target_computer":
                        "WINDEVPC",

                    "source_computer":
                        "JETSON_ORIN_NX",
                },
            )


        except Exception as exc:

            self.get_logger().warning(
                "Fused image snapshot failed: "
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
                "fused perception image active: "
                f"frames={self._frame_count}, "
                f"bytes={len(payload)}"
            )


def main(
    args=None,
):

    rclpy.init(
        args=args
    )


    node = (
        PerceptionDebugSnapshotBridge()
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
