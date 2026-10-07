#!/usr/bin/env python3

from __future__ import annotations

from pathlib import Path
import time

import cv2
import rclpy

from cv_bridge import CvBridge
from rclpy.node import Node
from sensor_msgs.msg import Image


DEFAULT_IMAGE_DIRECTORY = (
    "/home/member1/robot_project/"
    "humanoid_robot/ros2_ws/src/"
    "humanoid_perception/offline_pkg/"
    "06_TEST_IMAGES"
)

DEFAULT_TOPIC = (
    "/camera/color/image_raw"
)

DEFAULT_FRAME_ID = (
    "camera_color_optical_frame"
)


class FakeCameraNode(Node):

    def __init__(self):

        super().__init__(
            "fake_camera_node"
        )

        self.declare_parameter(
            "image_directory",
            DEFAULT_IMAGE_DIRECTORY,
        )

        self.declare_parameter(
            "image_hold_sec",
            20.0,
        )

        self.declare_parameter(
            "publish_rate_hz",
            20.0,
        )

        self.declare_parameter(
            "output_topic",
            DEFAULT_TOPIC,
        )

        self.declare_parameter(
            "frame_id",
            DEFAULT_FRAME_ID,
        )


        self.image_directory = Path(
            str(
                self.get_parameter(
                    "image_directory"
                ).value
            )
        )

        self.image_hold_sec = float(
            self.get_parameter(
                "image_hold_sec"
            ).value
        )

        self.publish_rate_hz = float(
            self.get_parameter(
                "publish_rate_hz"
            ).value
        )

        self.output_topic = str(
            self.get_parameter(
                "output_topic"
            ).value
        )

        self.frame_id = str(
            self.get_parameter(
                "frame_id"
            ).value
        )


        if self.image_hold_sec <= 0.0:

            self.image_hold_sec = 20.0


        if self.publish_rate_hz <= 0.0:

            self.publish_rate_hz = 10.0


        self.bridge = CvBridge()


        self.image_paths = (
            self._discover_images()
        )


        if not self.image_paths:

            raise RuntimeError(
                "No JPG/JPEG/PNG test images found in "
                f"{self.image_directory}"
            )


        self.images = []

        for image_path in self.image_paths:

            image = cv2.imread(
                str(
                    image_path
                ),
                cv2.IMREAD_COLOR,
            )

            if image is None:

                self.get_logger().warning(
                    "Skipping unreadable image: "
                    f"{image_path}"
                )

                continue


            self.images.append(
                (
                    image_path,
                    image,
                )
            )


        if not self.images:

            raise RuntimeError(
                "Test image files were found, "
                "but none could be decoded"
            )


        self.current_index = 0

        self.last_switch_monotonic = (
            time.monotonic()
        )


        self.publisher = (
            self.create_publisher(
                Image,
                self.output_topic,
                10,
            )
        )


        self.timer = (
            self.create_timer(
                1.0
                /
                self.publish_rate_hz,
                self.publish_frame,
            )
        )


        self.get_logger().info(
            "Fake camera image-sequence mode started"
        )

        self.get_logger().info(
            f"topic={self.output_topic}"
        )

        self.get_logger().info(
            f"image_directory={self.image_directory}"
        )

        self.get_logger().info(
            f"image_count={len(self.images)}"
        )

        self.get_logger().info(
            f"image_hold_sec={self.image_hold_sec:.2f}"
        )

        self.get_logger().info(
            f"publish_rate_hz={self.publish_rate_hz:.2f}"
        )


        for index, (
            image_path,
            image,
        ) in enumerate(
            self.images
        ):

            height, width = (
                image.shape[:2]
            )

            self.get_logger().info(
                f"[{index + 1}] "
                f"{image_path.name} "
                f"{width}x{height}"
            )


        self._log_current_image()


    def _discover_images(self):

        if not self.image_directory.exists():

            raise RuntimeError(
                "Image directory does not exist: "
                f"{self.image_directory}"
            )


        supported_extensions = {
            ".jpg",
            ".jpeg",
            ".png",
        }


        paths = sorted(
            path
            for path
            in self.image_directory.iterdir()
            if (
                path.is_file()
                and
                path.suffix.lower()
                in supported_extensions
            )
        )


        return paths


    def _log_current_image(self):

        image_path, image = (
            self.images[
                self.current_index
            ]
        )

        height, width = (
            image.shape[:2]
        )

        self.get_logger().info(
            "Showing test image "
            f"{self.current_index + 1}/"
            f"{len(self.images)}: "
            f"{image_path.name} "
            f"({width}x{height}) "
            f"for {self.image_hold_sec:.1f} s"
        )


    def _switch_image_if_needed(self):

        now = (
            time.monotonic()
        )


        if (
            now
            -
            self.last_switch_monotonic
            <
            self.image_hold_sec
        ):

            return


        self.current_index = (
            self.current_index
            +
            1
        ) % len(
            self.images
        )


        self.last_switch_monotonic = (
            now
        )


        self._log_current_image()


    def publish_frame(self):

        self._switch_image_if_needed()


        _, image = (
            self.images[
                self.current_index
            ]
        )


        message = (
            self.bridge.cv2_to_imgmsg(
                image,
                encoding="bgr8",
            )
        )


        message.header.stamp = (
            self.get_clock()
            .now()
            .to_msg()
        )

        message.header.frame_id = (
            self.frame_id
        )


        self.publisher.publish(
            message
        )


def main(args=None):

    rclpy.init(
        args=args
    )

    node = FakeCameraNode()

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
