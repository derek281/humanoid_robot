#!/usr/bin/env python3

from __future__ import annotations

import json
import os
from pathlib import Path
import struct
import time
import zlib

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
from sensor_msgs.msg import Image


DEBUG_IMAGE_TOPIC = (
    "/perception/debug_image"
)

OUTPUT_DIR = Path(
    "/tmp/humanoid_dashboard"
)

PNG_PATH = (
    OUTPUT_DIR
    /
    "perception_debug.png"
)

META_PATH = (
    OUTPUT_DIR
    /
    "perception_debug.json"
)


def _png_chunk(
    chunk_type: bytes,
    data: bytes,
) -> bytes:

    payload = (
        chunk_type
        +
        data
    )

    return (
        struct.pack(
            ">I",
            len(data),
        )
        +
        payload
        +
        struct.pack(
            ">I",
            zlib.crc32(payload)
            &
            0xFFFFFFFF,
        )
    )


def encode_rgb8_png(
    width: int,
    height: int,
    rgb: bytes,
) -> bytes:

    expected = (
        width
        *
        height
        *
        3
    )

    if len(rgb) != expected:

        raise ValueError(
            "RGB payload mismatch: "
            f"expected={expected}, "
            f"actual={len(rgb)}"
        )

    stride = (
        width
        *
        3
    )

    scanlines = bytearray()

    for row in range(height):

        start = (
            row
            *
            stride
        )

        end = (
            start
            +
            stride
        )

        scanlines.append(0)

        scanlines.extend(
            rgb[
                start:end
            ]
        )

    ihdr = struct.pack(
        ">IIBBBBB",
        width,
        height,
        8,
        2,
        0,
        0,
        0,
    )

    return (
        b"\x89PNG\r\n\x1a\n"
        +
        _png_chunk(
            b"IHDR",
            ihdr,
        )
        +
        _png_chunk(
            b"IDAT",
            zlib.compress(
                bytes(scanlines),
                6,
            ),
        )
        +
        _png_chunk(
            b"IEND",
            b"",
        )
    )


class PerceptionDebugSnapshotBridge(Node):

    def __init__(self):

        super().__init__(
            "dashboard_perception_debug_snapshot_bridge"
        )

        OUTPUT_DIR.mkdir(
            parents=True,
            exist_ok=True,
        )

        self.declare_parameter(
            "max_snapshot_rate_hz",
            10.0,
        )

        rate_hz = float(
            self.get_parameter(
                "max_snapshot_rate_hz"
            ).value
        )

        if rate_hz <= 0.0:

            rate_hz = 10.0

        self.minimum_interval_sec = (
            1.0
            /
            rate_hz
        )

        self.last_snapshot_monotonic = 0.0
        self.frame_count = 0

        self.subscription = (
            self.create_subscription(
                Image,
                DEBUG_IMAGE_TOPIC,
                self.image_callback,
                10,
            )
        )

        self.get_logger().info(
            "Dashboard YOLO debug-image bridge started"
        )

        self.get_logger().info(
            f"input={DEBUG_IMAGE_TOPIC}"
        )

        self.get_logger().info(
            f"output={PNG_PATH}"
        )


    def image_callback(
        self,
        message: Image,
    ):

        now_monotonic = (
            time.monotonic()
        )

        if (
            now_monotonic
            -
            self.last_snapshot_monotonic
            <
            self.minimum_interval_sec
        ):

            return

        try:

            width = int(
                message.width
            )

            height = int(
                message.height
            )

            encoding = str(
                message.encoding
            ).lower()

            if encoding not in (
                "bgr8",
                "rgb8",
            ):

                raise ValueError(
                    "unsupported debug-image encoding: "
                    f"{message.encoding}"
                )

            if (
                width <= 0
                or
                height <= 0
            ):

                raise ValueError(
                    "invalid debug-image dimensions"
                )

            row_bytes = (
                width
                *
                3
            )

            step = int(
                message.step
            )

            if step < row_bytes:

                raise ValueError(
                    "invalid debug-image step"
                )

            raw = bytes(
                message.data
            )

            required = (
                step
                *
                height
            )

            if len(raw) < required:

                raise ValueError(
                    "debug-image payload too short"
                )

            pixels = bytearray()

            for row in range(height):

                start = (
                    row
                    *
                    step
                )

                pixels.extend(
                    raw[
                        start:
                        start
                        +
                        row_bytes
                    ]
                )

            #
            # YOLO publishes /perception/debug_image
            # as bgr8. PNG encoder expects RGB.
            #

            if encoding == "bgr8":

                red = pixels[2::3]
                blue = pixels[0::3]

                pixels[0::3] = red
                pixels[2::3] = blue

            png_data = (
                encode_rgb8_png(
                    width,
                    height,
                    bytes(pixels),
                )
            )

            png_tmp = Path(
                str(PNG_PATH)
                +
                ".tmp"
            )

            meta_tmp = Path(
                str(META_PATH)
                +
                ".tmp"
            )

            png_tmp.write_bytes(
                png_data
            )

            self.frame_count += 1

            timestamp_unix = (
                time.time()
            )

            metadata = {
                "schema_version":
                    "humanoid.dashboard.perception-debug.v1",

                "timestamp_unix":
                    timestamp_unix,

                "frame_count":
                    self.frame_count,

                "width":
                    width,

                "height":
                    height,

                "encoding":
                    encoding,

                "frame_id":
                    message.header.frame_id,

                "source_topic":
                    DEBUG_IMAGE_TOPIC,

                "virtual_fixture":
                    False,
            }

            meta_tmp.write_text(
                json.dumps(
                    metadata,
                    separators=(
                        ",",
                        ":",
                    ),
                )
            )

            os.replace(
                png_tmp,
                PNG_PATH,
            )

            os.replace(
                meta_tmp,
                META_PATH,
            )

            self.last_snapshot_monotonic = (
                now_monotonic
            )

            if (
                self.frame_count == 1
                or
                self.frame_count % 30 == 0
            ):

                self.get_logger().info(
                    "YOLO debug snapshot active: "
                    f"frames={self.frame_count}, "
                    f"{width}x{height}, "
                    f"source={DEBUG_IMAGE_TOPIC}"
                )

        except Exception as error:

            self.get_logger().error(
                "YOLO debug snapshot rejected: "
                f"{error}"
            )


def main(args=None):

    rclpy.init(
        args=args
    )

    node = (
        PerceptionDebugSnapshotBridge()
    )

    try:

        _safe_rclpy_spin(
            node
        )

    except KeyboardInterrupt:

        pass

    finally:

        node.destroy_node()

        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":

    main()
