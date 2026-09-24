"""Dashboard 02-63 virtual SLAMTEC LPX-T1 LiDAR fixture.

Publishes a synthetic 360-degree LaserScan.

Dashboard 02 only:
- no physical LiDAR
- no UDP socket
- no physical transport
"""

from __future__ import annotations

import json
import math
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
from std_msgs.msg import String


SCAN_TOPIC=(
    "/dashboard_bridge/virtual/lidar/scan"
)

STATUS_TOPIC=(
    "/dashboard_bridge/virtual/lidar/status"
)


FRAME_ID="lidar_link"

RATE_HZ=10.0

SAMPLE_COUNT=720

RANGE_MIN_M=0.15

RANGE_MAX_M=40.0

ANGLE_MIN=-math.pi

ANGLE_MAX=math.pi

ANGLE_INCREMENT=(
    (
        ANGLE_MAX
        -
        ANGLE_MIN
    )
    /
    SAMPLE_COUNT
)


class VirtualLidarFixture(Node):

    def __init__(
        self,
    ):

        super().__init__(
            "dashboard_virtual_lidar_fixture"
        )


        self._sequence=0

        self._started_monotonic=(
            time.monotonic()
        )


        self._scan_pub=(
            self.create_publisher(
                LaserScan,
                SCAN_TOPIC,
                10,
            )
        )


        self._status_pub=(
            self.create_publisher(
                String,
                STATUS_TOPIC,
                10,
            )
        )


        self._scan_timer=(
            self.create_timer(
                1.0
                /
                RATE_HZ,
                self._publish_scan,
            )
        )


        self._status_timer=(
            self.create_timer(
                0.5,
                self._publish_status,
            )
        )


        self.get_logger().info(
            "Dashboard 02-63 virtual LPX-T1 LiDAR fixture started"
        )

        self.get_logger().info(
            "model=SLAMTEC LPX-T1M4 / LPX-T1"
        )

        self.get_logger().info(
            "scan_topic="
            +
            SCAN_TOPIC
        )

        self.get_logger().info(
            "frame_id="
            +
            FRAME_ID
        )

        self.get_logger().info(
            f"scan_rate_hz={RATE_HZ:.1f}"
        )

        self.get_logger().info(
            f"range_max_m={RANGE_MAX_M:.1f}"
        )

        self.get_logger().info(
            "scan_mode=Sensitivity"
        )

        self.get_logger().info(
            "physical_sensor=false"
        )

        self.get_logger().info(
            "physical_transport=false"
        )


    def _make_ranges(
        self,
    ) -> list[float]:

        phase=(
            time.monotonic()
            -
            self._started_monotonic
        )


        ranges=[]


        for index in range(
            SAMPLE_COUNT
        ):

            angle=(
                ANGLE_MIN
                +
                index
                *
                ANGLE_INCREMENT
            )


            # General virtual room boundary.
            distance=(
                8.0
                +
                0.55
                *
                math.sin(
                    3.0
                    *
                    angle
                )
                +
                0.30
                *
                math.cos(
                    5.0
                    *
                    angle
                    +
                    phase
                    *
                    0.15
                )
            )


            # Front obstacle.
            if abs(
                angle
            ) < 0.20:

                distance=(
                    2.2
                    +
                    0.12
                    *
                    math.sin(
                        phase
                        *
                        0.6
                    )
                )


            # Left obstacle.
            if abs(
                angle
                -
                1.15
            ) < 0.18:

                distance=3.25


            # Right-side obstacle.
            if abs(
                angle
                +
                1.45
            ) < 0.14:

                distance=4.10


            distance=max(
                RANGE_MIN_M,
                min(
                    RANGE_MAX_M,
                    distance,
                ),
            )


            ranges.append(
                float(
                    distance
                )
            )


        return ranges


    def _publish_scan(
        self,
    ):

        message=LaserScan()


        message.header.stamp=(
            self.get_clock()
            .now()
            .to_msg()
        )


        message.header.frame_id=(
            FRAME_ID
        )


        message.angle_min=float(
            ANGLE_MIN
        )

        message.angle_max=float(
            ANGLE_MAX
        )

        message.angle_increment=float(
            ANGLE_INCREMENT
        )


        message.scan_time=(
            1.0
            /
            RATE_HZ
        )


        message.time_increment=(
            message.scan_time
            /
            SAMPLE_COUNT
        )


        message.range_min=float(
            RANGE_MIN_M
        )

        message.range_max=float(
            RANGE_MAX_M
        )


        message.ranges=(
            self._make_ranges()
        )


        message.intensities=[
            120.0
            for _ in range(
                SAMPLE_COUNT
            )
        ]


        self._scan_pub.publish(
            message
        )


        self._sequence += 1


    def _publish_status(
        self,
    ):

        message=String()


        message.data=json.dumps(
            {
                "schema_version":
                    "humanoid.dashboard.virtual-lidar-status.v1",

                "timestamp_unix":
                    time.time(),

                "sequence":
                    self._sequence,

                "online":
                    True,

                "model":
                    "SLAMTEC LPX-T1M4 / LPX-T1",

                "scan_mode":
                    "Sensitivity",

                "frame_id":
                    FRAME_ID,

                "configured_rate_hz":
                    RATE_HZ,

                "sample_count":
                    SAMPLE_COUNT,

                "range_min_m":
                    RANGE_MIN_M,

                "range_max_m":
                    RANGE_MAX_M,

                "source_topic":
                    SCAN_TOPIC,

                "planned_physical_channel":
                    "udp",

                "planned_physical_udp_port":
                    8089,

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
            },
            separators=(
                ",",
                ":",
            ),
        )


        self._status_pub.publish(
            message
        )


def main(
    args=None,
):

    rclpy.init(
        args=args
    )


    node=VirtualLidarFixture()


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
