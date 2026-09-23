"""Dashboard 02-60 virtual Intel RealSense D435i fixture.

Simulation only.

Provides:
- virtual RealSense health/status
- synthetic RGB frame
- synthetic depth frame

No physical camera access exists here.
"""

from __future__ import annotations

import json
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

from sensor_msgs.msg import Image
from std_msgs.msg import String


STATUS_TOPIC=(
    "/dashboard_bridge/virtual/realsense/status"
)

COLOR_TOPIC=(
    "/dashboard_bridge/virtual/realsense/color/image_raw"
)

DEPTH_TOPIC=(
    "/dashboard_bridge/virtual/realsense/depth/image_raw"
)


COLOR_WIDTH=1280
COLOR_HEIGHT=720

DEPTH_WIDTH=848
DEPTH_HEIGHT=480


CONFIGURED_COLOR_FPS=30
CONFIGURED_DEPTH_FPS=30

FIXTURE_IMAGE_RATE_HZ=2.0
STATUS_RATE_HZ=5.0


class VirtualRealSenseFixture(Node):

    def __init__(
        self,
    ):

        super().__init__(
            "dashboard_virtual_realsense_fixture"
        )


        self._sequence=0


        self._status_pub=(
            self.create_publisher(
                String,
                STATUS_TOPIC,
                10,
            )
        )


        self._color_pub=(
            self.create_publisher(
                Image,
                COLOR_TOPIC,
                2,
            )
        )


        self._depth_pub=(
            self.create_publisher(
                Image,
                DEPTH_TOPIC,
                2,
            )
        )


        self._color_frame=(
            self._create_color_frame()
        )


        self._depth_frame=(
            self._create_depth_frame()
        )


        self._status_timer=(
            self.create_timer(
                1.0
                /
                STATUS_RATE_HZ,
                self._publish_status,
            )
        )


        self._image_timer=(
            self.create_timer(
                1.0
                /
                FIXTURE_IMAGE_RATE_HZ,
                self._publish_images,
            )
        )


        self.get_logger().info(
            "Dashboard 02-60 virtual RealSense fixture started"
        )

        self.get_logger().info(
            "model=Intel RealSense D435i virtual fixture"
        )

        self.get_logger().info(
            "color_topic="
            +
            COLOR_TOPIC
        )

        self.get_logger().info(
            "depth_topic="
            +
            DEPTH_TOPIC
        )

        self.get_logger().info(
            "physical_camera=false"
        )

        self.get_logger().info(
            "physical_output=false"
        )


    def _create_color_frame(
        self,
    ) -> bytes:

        # Precompute a simple RGB pattern once.
        #
        # This is intentionally synthetic and is not intended
        # to represent a real camera exposure.

        row_a=(
            bytes(
                [
                    30,
                    80,
                    180,
                ]
            )
            *
            COLOR_WIDTH
        )


        row_b=(
            bytes(
                [
                    180,
                    80,
                    30,
                ]
            )
            *
            COLOR_WIDTH
        )


        rows=[]


        for y in range(
            COLOR_HEIGHT
        ):

            if (
                (
                    y
                    //
                    60
                )
                %
                2
                ==
                0
            ):

                rows.append(
                    row_a
                )

            else:

                rows.append(
                    row_b
                )


        return b"".join(
            rows
        )


    def _create_depth_frame(
        self,
    ) -> bytes:

        # 1000 mm virtual depth.
        #
        # 1000 decimal = 0x03E8.
        # 16UC1 uses two bytes per pixel.

        pixel=bytes(
            [
                0xE8,
                0x03,
            ]
        )


        return (
            pixel
            *
            DEPTH_WIDTH
            *
            DEPTH_HEIGHT
        )


    def _publish_status(
        self,
    ):

        self._sequence += 1


        message=String()


        message.data=json.dumps(
            {
                "schema_version":
                    "humanoid.dashboard.realsense-status.v1",

                "sequence":
                    self._sequence,

                "timestamp_unix":
                    time.time(),

                "online":
                    True,

                "model":
                    "Intel RealSense D435i",

                "serial":
                    "VIRTUAL-D435I-02-60",

                "backend":
                    "virtual_fixture",

                "virtual_fixture":
                    True,

                "color":{
                    "enabled":
                        True,

                    "width":
                        COLOR_WIDTH,

                    "height":
                        COLOR_HEIGHT,

                    "configured_fps":
                        CONFIGURED_COLOR_FPS,

                    "fixture_publish_hz":
                        FIXTURE_IMAGE_RATE_HZ,

                    "encoding":
                        "rgb8",

                    "topic":
                        COLOR_TOPIC,
                },

                "depth":{
                    "enabled":
                        True,

                    "width":
                        DEPTH_WIDTH,

                    "height":
                        DEPTH_HEIGHT,

                    "configured_fps":
                        CONFIGURED_DEPTH_FPS,

                    "fixture_publish_hz":
                        FIXTURE_IMAGE_RATE_HZ,

                    "encoding":
                        "16UC1",

                    "depth_unit":
                        "millimeter",

                    "topic":
                        DEPTH_TOPIC,
                },

                "imu_capable":
                    True,

                "imu_stream_enabled":
                    False,

                "simulation_only":
                    True,

                "physical_camera":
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


    def _publish_images(
        self,
    ):

        stamp=(
            self.get_clock()
            .now()
            .to_msg()
        )


        # ====================================================
        # RGB
        # ====================================================

        color=Image()

        color.header.stamp=stamp
        color.header.frame_id=(
            "virtual_d435i_color_optical_frame"
        )

        color.height=(
            COLOR_HEIGHT
        )

        color.width=(
            COLOR_WIDTH
        )

        color.encoding="rgb8"

        color.is_bigendian=0

        color.step=(
            COLOR_WIDTH
            *
            3
        )

        color.data=(
            self._color_frame
        )


        self._color_pub.publish(
            color
        )


        # ====================================================
        # DEPTH
        # ====================================================

        depth=Image()

        depth.header.stamp=stamp

        depth.header.frame_id=(
            "virtual_d435i_depth_optical_frame"
        )

        depth.height=(
            DEPTH_HEIGHT
        )

        depth.width=(
            DEPTH_WIDTH
        )

        depth.encoding="16UC1"

        depth.is_bigendian=0

        depth.step=(
            DEPTH_WIDTH
            *
            2
        )

        depth.data=(
            self._depth_frame
        )


        self._depth_pub.publish(
            depth
        )


def main(
    args=None,
):

    rclpy.init(
        args=args
    )


    node=(
        VirtualRealSenseFixture()
    )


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
