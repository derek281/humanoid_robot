#!/usr/bin/env python3

from pathlib import Path

import cv2
import rclpy
from rclpy.node import Node

from sensor_msgs.msg import Image
from cv_bridge import CvBridge


class DebugImageSaverNode(Node):
    """
    Save ROS image topic frames to image files.

    Default target:
        topic:      /perception/debug_image
        output dir: /offline_pkg/04_TEST_LOGS/yolo_debug_images

    This is mainly for checking YOLO annotated output images.
    """

    def __init__(self):
        super().__init__("debug_image_saver_node")

        self.declare_parameter("image_topic", "/perception/debug_image")
        self.declare_parameter("output_dir", "/home/member1/robot_project/humanoid_robot/ros2_ws/src/humanoid_perception/offline_pkg/04_TEST_LOGS/yolo_debug_images")
        self.declare_parameter("filename_prefix", "yolo_debug")
        self.declare_parameter("save_every_n_frames", 1)
        self.declare_parameter("max_images", 5)

        self.image_topic = self.get_parameter("image_topic").value
        self.output_dir = Path(self.get_parameter("output_dir").value)
        self.filename_prefix = self.get_parameter("filename_prefix").value
        self.save_every_n_frames = int(self.get_parameter("save_every_n_frames").value)
        self.max_images = int(self.get_parameter("max_images").value)

        if self.save_every_n_frames < 1:
            self.save_every_n_frames = 1

        if self.max_images < 1:
            self.max_images = 1

        self.output_dir.mkdir(parents=True, exist_ok=True)

        self.bridge = CvBridge()
        self.frame_count = 0
        self.saved_count = 0

        self.subscription = self.create_subscription(
            Image,
            self.image_topic,
            self.image_callback,
            10
        )

        self.get_logger().info("Debug image saver node started.")
        self.get_logger().info(f"Subscribe topic: {self.image_topic}")
        self.get_logger().info(f"Output dir: {self.output_dir}")
        self.get_logger().info(f"Filename prefix: {self.filename_prefix}")
        self.get_logger().info(f"Save every N frames: {self.save_every_n_frames}")
        self.get_logger().info(f"Max images: {self.max_images}")

    def image_callback(self, msg):
        self.frame_count += 1

        if self.frame_count % self.save_every_n_frames != 0:
            return

        try:
            cv_image = self.bridge.imgmsg_to_cv2(
                msg,
                desired_encoding="bgr8"
            )

            stamp_sec = msg.header.stamp.sec
            stamp_nanosec = msg.header.stamp.nanosec

            filename = (
                f"{self.filename_prefix}_"
                f"{self.saved_count:04d}_"
                f"{stamp_sec}_{stamp_nanosec}.jpg"
            )

            output_path = self.output_dir / filename

            ok = cv2.imwrite(str(output_path), cv_image)

            if not ok:
                raise RuntimeError(f"cv2.imwrite failed: {output_path}")

            self.saved_count += 1

            self.get_logger().info(f"Saved image: {output_path}")

            if self.saved_count >= self.max_images:
                self.get_logger().info("Max image count reached. Shutting down.")
                rclpy.shutdown()

        except Exception as error:
            self.get_logger().error(f"Failed to save debug image: {error}")


def main(args=None):
    rclpy.init(args=args)

    node = DebugImageSaverNode()

    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        if rclpy.ok():
            node.destroy_node()
            rclpy.shutdown()


if __name__ == "__main__":
    main()
