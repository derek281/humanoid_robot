"""Dashboard 02-62 virtual RealSense depth PNG snapshot bridge.

Input:
  /camera/depth/image_raw

Source format:
  sensor_msgs/Image
  848x480
  16UC1
  depth units = millimeters

Output:
  /tmp/humanoid_dashboard/realsense_depth.png
  /tmp/humanoid_dashboard/realsense_depth.json

Dashboard 02 only.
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


DEPTH_TOPIC=(
    "/camera/depth/image_raw"
)


OUTPUT_DIR=Path(
    "/tmp/humanoid_dashboard"
)


PNG_PATH=(
    OUTPUT_DIR
    /
    "realsense_depth.png"
)


META_PATH=(
    OUTPUT_DIR
    /
    "realsense_depth.json"
)


# Browser visualization range.
#
# 0 mm is treated as invalid.
# 500 mm -> near / bright
# 5000 mm -> far / dark

MIN_VISUAL_MM=500
MAX_VISUAL_MM=5000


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


def encode_gray8_png(
    width: int,
    height: int,
    gray: bytes,
) -> bytes:

    expected=(
        width
        *
        height
    )


    if len(
        gray
    ) != expected:

        raise ValueError(
            "grayscale payload mismatch: "
            f"expected={expected}, "
            f"actual={len(gray)}"
        )


    raw=bytearray()


    for row in range(
        height
    ):

        start=(
            row
            *
            width
        )

        end=(
            start
            +
            width
        )


        # PNG filter 0 = no filtering.
        raw.append(
            0
        )

        raw.extend(
            gray[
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
        8,   # 8-bit grayscale
        0,   # grayscale
        0,
        0,
        0,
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


def convert_16uc1_to_gray8(
    payload: bytes,
) -> tuple[bytes, int, int, int]:

    if (
        len(
            payload
        )
        %
        2
        !=
        0
    ):

        raise ValueError(
            "16UC1 payload length must be even"
        )


    output=bytearray(
        len(
            payload
        )
        //
        2
    )


    valid_count=0

    minimum_mm=None
    maximum_mm=None


    output_index=0


    for index in range(
        0,
        len(
            payload
        ),
        2,
    ):

        depth_mm=(
            payload[index]
            |
            (
                payload[
                    index
                    +
                    1
                ]
                <<
                8
            )
        )


        if depth_mm == 0:

            # Invalid / no return.
            output[
                output_index
            ]=0


        else:

            valid_count += 1


            if (
                minimum_mm is None
                or
                depth_mm
                <
                minimum_mm
            ):

                minimum_mm=depth_mm


            if (
                maximum_mm is None
                or
                depth_mm
                >
                maximum_mm
            ):

                maximum_mm=depth_mm


            clamped=max(
                MIN_VISUAL_MM,
                min(
                    MAX_VISUAL_MM,
                    depth_mm,
                ),
            )


            normalized=(
                clamped
                -
                MIN_VISUAL_MM
            ) / (
                MAX_VISUAL_MM
                -
                MIN_VISUAL_MM
            )


            # Near objects are bright.
            intensity=int(
                round(
                    255.0
                    *
                    (
                        1.0
                        -
                        normalized
                    )
                )
            )


            output[
                output_index
            ]=max(
                0,
                min(
                    255,
                    intensity,
                ),
            )


        output_index += 1


    return (
        bytes(
            output
        ),
        int(
            minimum_mm
            if minimum_mm is not None
            else 0
        ),
        int(
            maximum_mm
            if maximum_mm is not None
            else 0
        ),
        valid_count,
    )



def convert_32fc1_m_to_16uc1_mm(
    payload: bytes,
    *,
    is_bigendian: bool = False,
) -> bytes:
    """
    Convert ROS sensor_msgs/Image 32FC1 depth data
    from metres to a normalized 16UC1 millimetre payload.

    This lets Gazebo depth reuse the existing RealSense
    16UC1 dashboard visualization path.

    Invalid values:
      NaN
      +/-Inf
      <= 0.0 m

    are converted to 0 mm.
    """

    if len(payload) % 4 != 0:
        raise ValueError(
            "32FC1 payload length must be divisible by 4"
        )

    import math

    byte_order = (
        ">"
        if is_bigendian
        else "<"
    )

    count = (
        len(payload)
        // 4
    )

    values = struct.unpack(
        byte_order
        +
        ("f" * count),
        payload,
    )

    output = bytearray(
        count * 2
    )

    offset = 0

    for metres in values:

        if (
            not math.isfinite(metres)
            or
            metres <= 0.0
        ):
            millimetres = 0

        else:

            value_mm = (
                float(metres)
                * 1000.0
            )

            if value_mm >= 65535.0:
                millimetres = 65535
            else:
                millimetres = int(
                    round(value_mm)
                )

        struct.pack_into(
            "<H",
            output,
            offset,
            millimetres,
        )

        offset += 2

    return bytes(
        output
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

        os.fsync(
            handle.fileno()
        )


    os.replace(
        temporary,
        path,
    )


class RealSenseDepthSnapshot(Node):

    def __init__(
        self,
    ):

        super().__init__(
            "dashboard_realsense_depth_snapshot"
        )


        OUTPUT_DIR.mkdir(
            parents=True,
            exist_ok=True,
        )


        self._frame_count=0

        self._last_log_time=0.0


        self._subscription=(
            self.create_subscription(
                Image,
                DEPTH_TOPIC,
                self._callback,
                2,
            )
        )


        self.get_logger().info(
            "Dashboard 02-62 depth snapshot bridge started"
        )

        self.get_logger().info(
            "depth_input_topic="
            +
            DEPTH_TOPIC
        )

        self.get_logger().info(
            "png_output="
            +
            str(
                PNG_PATH
            )
        )

        self.get_logger().info(
            "supported_source_encodings=16UC1,32FC1"
        )

        self.get_logger().info(
            "simulation_only=true"
        )

        self.get_logger().info(
            "physical_camera=false"
        )

        self.get_logger().info(
            "physical_output=false"
        )

        self.get_logger().info(
            "physical_transport=false"
        )


    def _callback(
        self,
        message: Image,
    ):

        try:

            source_encoding=str(
                message.encoding
            )


            if source_encoding not in (
                "16UC1",
                "32FC1",
            ):

                raise ValueError(
                    "depth snapshot requires "
                    "16UC1 or 32FC1; "
                    f"received={source_encoding}"
                )


            width=int(
                message.width
            )

            height=int(
                message.height
            )


            if (
                width
                <=
                0
                or
                height
                <=
                0
            ):

                raise ValueError(
                    "invalid depth dimensions"
                )


            source_bytes_per_pixel=(
                2
                if source_encoding
                ==
                "16UC1"
                else
                4
            )


            expected=(
                width
                *
                height
                *
                source_bytes_per_pixel
            )


            payload=bytes(
                message.data
            )


            if len(
                payload
            ) != expected:

                raise ValueError(
                    "depth payload mismatch: "
                    f"encoding={source_encoding}, "
                    f"expected={expected}, "
                    f"actual={len(payload)}"
                )


            if source_encoding == "32FC1":

                normalized_payload=(
                    convert_32fc1_m_to_16uc1_mm(
                        payload,
                        is_bigendian=bool(
                            message.is_bigendian
                        ),
                    )
                )

            else:

                normalized_payload=payload


            (
                gray,
                minimum_mm,
                maximum_mm,
                valid_pixels,
            )=convert_16uc1_to_gray8(
                normalized_payload
            )


            png=encode_gray8_png(
                width,
                height,
                gray,
            )


            atomic_write(
                PNG_PATH,
                png,
            )


            self._frame_count += 1


            total_pixels=(
                width
                *
                height
            )


            valid_ratio=(
                valid_pixels
                /
                total_pixels
                if total_pixels
                >
                0
                else
                0.0
            )


            metadata={
                "schema_version":
                    "humanoid.dashboard.realsense-depth-snapshot.v1",

                "timestamp_unix":
                    time.time(),

                "frame_count":
                    self._frame_count,

                "source_topic":
                    DEPTH_TOPIC,

                "width":
                    width,

                "height":
                    height,

                "source_encoding":
                    source_encoding,

                "browser_encoding":
                    "gray8_png",

                "supported_source_encodings":
                    [
                        "16UC1",
                        "32FC1",
                    ],

                "depth_unit":
                    (
                        "meter"
                        if source_encoding
                        ==
                        "32FC1"
                        else
                        "millimeter"
                    ),

                "normalized_depth_unit":
                    "millimeter",

                "minimum_depth_mm":
                    minimum_mm,

                "maximum_depth_mm":
                    maximum_mm,

                "valid_pixels":
                    valid_pixels,

                "total_pixels":
                    total_pixels,

                "valid_ratio":
                    valid_ratio,

                "visualization_min_mm":
                    MIN_VISUAL_MM,

                "visualization_max_mm":
                    MAX_VISUAL_MM,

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
                    "virtual depth snapshot active: "
                    f"frames={self._frame_count}, "
                    f"{width}x{height}, "
                    f"min={minimum_mm} mm, "
                    f"max={maximum_mm} mm"
                )


        except Exception as exc:

            self.get_logger().warning(
                "Depth snapshot rejected: "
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


    node=RealSenseDepthSnapshot()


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
