"""Dashboard 02-61 virtual RealSense RGB PNG snapshot bridge.

Input:
  /camera/color/image_raw   (rgb8 or bgr8; bgr8 is converted to RGB)

Output files:
  /tmp/humanoid_dashboard/realsense_rgb.png
  /tmp/humanoid_dashboard/realsense_rgb.json

Simulation only.
No physical camera access.
"""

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


RGB_TOPIC=(
    "/camera/color/image_raw"
)


OUTPUT_DIR=Path(
    "/tmp/humanoid_dashboard"
)


PNG_PATH=(
    OUTPUT_DIR
    /
    "realsense_rgb.png"
)


META_PATH=(
    OUTPUT_DIR
    /
    "realsense_rgb.json"
)


def _png_chunk(
    chunk_type: bytes,
    data: bytes,
) -> bytes:

    payload=(
        chunk_type
        +
        data
    )

    return (
        struct.pack(
            ">I",
            len(
                data
            ),
        )
        +
        payload
        +
        struct.pack(
            ">I",
            zlib.crc32(
                payload
            )
            &
            0xFFFFFFFF,
        )
    )


def encode_rgb8_png(
    width: int,
    height: int,
    data: bytes,
) -> bytes:

    expected=(
        width
        *
        height
        *
        3
    )


    if len(
        data
    ) != expected:

        raise ValueError(
            f"rgb payload mismatch: "
            f"expected={expected}, actual={len(data)}"
        )


    stride=(
        width
        *
        3
    )


    raw=bytearray()


    for row_index in range(
        height
    ):

        start=(
            row_index
            *
            stride
        )

        end=(
            start
            +
            stride
        )


        # PNG filter type 0 = None.
        raw.append(
            0
        )

        raw.extend(
            data[
                start:end
            ]
        )


    signature=(
        b"\x89PNG\r\n\x1a\n"
    )


    ihdr=struct.pack(
        ">IIBBBBB",
        width,
        height,
        8,   # bit depth
        2,   # truecolor RGB
        0,   # compression
        0,   # filter
        0,   # interlace
    )


    compressed=zlib.compress(
        bytes(
            raw
        ),
        level=3,
    )


    return (
        signature
        +
        _png_chunk(
            b"IHDR",
            ihdr,
        )
        +
        _png_chunk(
            b"IDAT",
            compressed,
        )
        +
        _png_chunk(
            b"IEND",
            b"",
        )
    )


SUPPORTED_ENCODINGS=(
    "rgb8",
    "bgr8",
)


def to_packed_rgb8(
    width: int,
    height: int,
    step: int,
    encoding: str,
    data: bytes,
) -> bytes:
    """Return tightly packed RGB8 bytes from an rgb8/bgr8 Image payload.

    Honors row padding (step > width * 3) and swaps channels for bgr8,
    which is what most camera drivers and the fake camera publish.
    """

    if encoding not in SUPPORTED_ENCODINGS:

        raise ValueError(
            f"unsupported encoding {encoding!r}; "
            f"expected one of {SUPPORTED_ENCODINGS}"
        )


    row_bytes=(
        width
        *
        3
    )


    if step < row_bytes:

        raise ValueError(
            f"invalid step {step} for width {width}"
        )


    if len(
        data
    ) < step * height:

        raise ValueError(
            f"image payload too short: "
            f"expected={step * height}, actual={len(data)}"
        )


    if step == row_bytes:

        packed=bytes(
            data[
                :row_bytes * height
            ]
        )

    else:

        packed=b"".join(
            bytes(
                data[
                    row * step:row * step + row_bytes
                ]
            )
            for row in range(
                height
            )
        )


    if encoding == "rgb8":

        return packed


    rgb=bytearray(
        len(
            packed
        )
    )

    rgb[0::3]=packed[2::3]
    rgb[1::3]=packed[1::3]
    rgb[2::3]=packed[0::3]

    return bytes(
        rgb
    )


def atomic_write(
    path: Path,
    payload: bytes,
):

    temporary=path.with_suffix(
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

    # No fsync: os.replace() already guarantees readers see either the old
    # or the new complete file, and a live preview in /tmp needs no crash
    # durability. On WSL2 fsync costs ~0.6 s per file, which capped the
    # dashboard stream at ~1 frame/s.


    os.replace(
        temporary,
        path,
    )


class RealSenseRgbSnapshot(Node):

    def __init__(
        self,
    ):

        super().__init__(
            "dashboard_realsense_rgb_snapshot"
        )


        OUTPUT_DIR.mkdir(
            parents=True,
            exist_ok=True,
        )


        self._frame_count=0

        self._last_log_time=0.0

        self._last_write_time=0.0

        self._last_reject_log_time=0.0

        self._rejected_count=0


        # The dashboard polls the frame at ~5 Hz; encoding every camera
        # frame (often 15-30 Hz) to PNG only burns CPU.
        self._max_write_rate_hz=float(
            self.declare_parameter(
                "max_write_rate_hz",
                5.0,
            ).value
        )


        self._subscription=(
            self.create_subscription(
                Image,
                RGB_TOPIC,
                self._callback,
                2,
            )
        )


        self.get_logger().info(
            "Dashboard 02-61 RGB snapshot bridge started"
        )

        self.get_logger().info(
            "rgb_input_topic="
            +
            RGB_TOPIC
        )

        self.get_logger().info(
            "png_output="
            +
            str(
                PNG_PATH
            )
        )

        self.get_logger().info(
            "simulation_only=true"
        )

        self.get_logger().info(
            "physical_camera=false"
        )


    def _callback(
        self,
        message: Image,
    ):

        try:

            now=time.monotonic()

            if (
                self._max_write_rate_hz > 0.0
                and
                now
                -
                self._last_write_time
                <
                1.0
                /
                self._max_write_rate_hz
            ):

                return



            if (
                message.width
                <=
                0
                or
                message.height
                <=
                0
            ):

                raise ValueError(
                    "invalid image dimensions"
                )


            payload=to_packed_rgb8(
                int(
                    message.width
                ),
                int(
                    message.height
                ),
                int(
                    message.step
                ),
                str(
                    message.encoding
                ),
                bytes(
                    message.data
                ),
            )


            png=encode_rgb8_png(
                int(
                    message.width
                ),
                int(
                    message.height
                ),
                payload,
            )


            atomic_write(
                PNG_PATH,
                png,
            )


            self._frame_count += 1

            self._last_write_time=now


            metadata={
                "schema_version":
                    "humanoid.dashboard.realsense-rgb-snapshot.v1",

                "timestamp_unix":
                    time.time(),

                "frame_count":
                    self._frame_count,

                "source_topic":
                    RGB_TOPIC,

                "width":
                    int(
                        message.width
                    ),

                "height":
                    int(
                        message.height
                    ),

                "encoding":
                    "rgb8",

                "source_encoding":
                    str(
                        message.encoding
                    ),

                "frame_id":
                    str(
                        message.header.frame_id
                    ),

                "png_path":
                    str(
                        PNG_PATH
                    ),

                "png_bytes":
                    len(
                        png
                    ),

                "simulation_only":
                    True,

                "virtual_fixture":
                    True,

                "physical_camera":
                    False,

                "physical_output":
                    False,

                "physical_transport":
                    False,
            }


            atomic_write(
                META_PATH,
                json.dumps(
                    metadata,
                    separators=(
                        ",",
                        ":",
                    ),
                ).encode(
                    "utf-8"
                ),
            )


            now=time.monotonic()


            if (
                now
                -
                self._last_log_time
                >=
                5.0
            ):

                self._last_log_time=now

                self.get_logger().info(
                    "virtual RGB snapshot active: "
                    f"frames={self._frame_count}, "
                    f"{message.width}x{message.height}"
                )


        except Exception as exc:

            self._rejected_count += 1

            now=time.monotonic()

            if now - self._last_reject_log_time >= 5.0:

                self._last_reject_log_time=now

                self.get_logger().warning(
                    "RGB snapshot rejected "
                    f"(total={self._rejected_count}): "
                    +
                    str(
                        exc
                    )
                )


def main(
    args=None,
):

    rclpy.init(
        args=args
    )


    node=RealSenseRgbSnapshot()


    try:

        _safe_rclpy_spin(
            node
        )

    finally:

        node.destroy_node()

        if rclpy.ok():
            rclpy.shutdown()


if __name__=="__main__":

    main()
