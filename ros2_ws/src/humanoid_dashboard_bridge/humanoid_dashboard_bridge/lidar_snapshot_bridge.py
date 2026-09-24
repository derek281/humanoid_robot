"""Dashboard 02-63 LaserScan -> browser JSON snapshot bridge."""

from __future__ import annotations

import json
import math
import os
from pathlib import Path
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

from sensor_msgs.msg import LaserScan


SCAN_TOPIC=(
    "/lidar/scan"
)


OUTPUT_DIR=Path(
    "/tmp/humanoid_dashboard"
)


SNAPSHOT_PATH=(
    OUTPUT_DIR
    /
    "lidar_scan.json"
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


class LidarSnapshotBridge(Node):

    def __init__(
        self,
    ):

        super().__init__(
            "dashboard_lidar_snapshot_bridge"
        )


        OUTPUT_DIR.mkdir(
            parents=True,
            exist_ok=True,
        )


        self._frame_count=0

        self._last_log_time=0.0


        self._subscription=(
            self.create_subscription(
                LaserScan,
                SCAN_TOPIC,
                self._callback,
                10,
            )
        )


        self.get_logger().info(
            "Dashboard 02-63 LiDAR snapshot bridge started"
        )

        self.get_logger().info(
            "scan_input_topic="
            +
            SCAN_TOPIC
        )

        self.get_logger().info(
            "snapshot_output="
            +
            str(
                SNAPSHOT_PATH
            )
        )

        self.get_logger().info(
            "physical_sensor=false"
        )

        self.get_logger().info(
            "physical_transport=false"
        )


    def _callback(
        self,
        message: LaserScan,
    ):

        try:

            if (
                message.range_max
                <=
                message.range_min
            ):

                raise ValueError(
                    "invalid LiDAR range contract"
                )


            ranges=[]


            valid_ranges=[]


            for value in message.ranges:

                numeric=float(
                    value
                )


                if (
                    math.isfinite(
                        numeric
                    )
                    and
                    numeric
                    >=
                    message.range_min
                    and
                    numeric
                    <=
                    message.range_max
                ):

                    ranges.append(
                        round(
                            numeric,
                            4,
                        )
                    )

                    valid_ranges.append(
                        numeric
                    )

                else:

                    ranges.append(
                        None
                    )


            self._frame_count += 1


            minimum=(
                min(
                    valid_ranges
                )
                if valid_ranges
                else
                None
            )


            maximum=(
                max(
                    valid_ranges
                )
                if valid_ranges
                else
                None
            )


            snapshot={
                "schema_version":
                    "humanoid.dashboard.lidar-scan.v1",

                "timestamp_unix":
                    time.time(),

                "frame_count":
                    self._frame_count,

                "model":
                    "SLAMTEC LPX-T1M4 / LPX-T1",

                "scan_mode":
                    "Sensitivity",

                "source_topic":
                    SCAN_TOPIC,

                "frame_id":
                    str(
                        message.header.frame_id
                    ),

                "angle_min":
                    float(
                        message.angle_min
                    ),

                "angle_max":
                    float(
                        message.angle_max
                    ),

                "angle_increment":
                    float(
                        message.angle_increment
                    ),

                "scan_time":
                    float(
                        message.scan_time
                    ),

                "range_min_m":
                    float(
                        message.range_min
                    ),

                "range_max_m":
                    float(
                        message.range_max
                    ),

                "sample_count":
                    len(
                        message.ranges
                    ),

                "valid_count":
                    len(
                        valid_ranges
                    ),

                "minimum_range_m":
                    (
                        round(
                            minimum,
                            4,
                        )
                        if minimum is not None
                        else None
                    ),

                "maximum_range_m":
                    (
                        round(
                            maximum,
                            4,
                        )
                        if maximum is not None
                        else None
                    ),

                "ranges":
                    ranges,

                "configured_rate_hz":
                    10.0,

                "simulation_only":
                    True,

                "virtual_fixture":
                    True,

                "physical_sensor":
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
                    "virtual LiDAR snapshot active: "
                    f"frames={self._frame_count}, "
                    f"samples={len(message.ranges)}, "
                    f"min={minimum:.2f} m"
                    if minimum is not None
                    else
                    "virtual LiDAR snapshot active"
                )


        except Exception as exc:

            self.get_logger().warning(
                "LiDAR snapshot rejected: "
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


    node=LidarSnapshotBridge()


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
