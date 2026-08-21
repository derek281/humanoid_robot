#!/usr/bin/env python3

import os
import time

import cv2
import rclpy
from rclpy.node import Node
from sensor_msgs.msg import Image
from cv_bridge import CvBridge


class FakeCameraNode(Node):
    """
    Phase 14 Step 06 - Step 2

    Purpose:
        Publish a saved image repeatedly as a ROS 2 camera image.

    Publish:
        /camera/color/image_raw

    This allows YOLO object_detection_node.py development
    before the real robot and real camera are ready.
    """

    def __init__(self):
        super().__init__("fake_camera_node")

        self.declare_parameter(
            "image_path",
            "/home/member1/robot_project/humanoid_robot/ros2_ws/src/humanoid_perception/offline_pkg/06_TEST_IMAGES/bus.jpg",
        )
        self.declare_parameter("output_topic", "/camera/color/image_raw")
        self.declare_parameter("frame_id", "camera_color_optical_frame")
        self.declare_parameter("publish_rate_hz", 10.0)

        self.image_path = (
            self.get_parameter("image_path")
            .get_parameter_value()
            .string_value
        )

        self.output_topic = (
            self.get_parameter("output_topic")
            .get_parameter_value()
            .string_value
        )

        self.frame_id = (
            self.get_parameter("frame_id")
            .get_parameter_value()
            .string_value
        )

        self.publish_rate_hz = (
            self.get_parameter("publish_rate_hz")
            .get_parameter_value()
            .double_value
        )

        if self.publish_rate_hz <= 0.0:
            self.publish_rate_hz = 10.0

        self.bridge = CvBridge()

        self.image_pub = self.create_publisher(
            Image,
            self.output_topic,
            10,
        )

        self.cv_image = self.load_image(self.image_path)

        timer_period = 1.0 / self.publish_rate_hz

        self.timer = self.create_timer(
            timer_period,
            self.timer_callback,
        )

        self.frame_count = 0
        self.start_time = time.time()

        self.get_logger().info("======================================")
        self.get_logger().info("Fake Camera Node started")
        self.get_logger().info(f"Image path:     {self.image_path}")
        self.get_logger().info(f"Publishing to:  {self.output_topic}")
        self.get_logger().info(f"Frame ID:       {self.frame_id}")
        self.get_logger().info(f"Rate:           {self.publish_rate_hz} Hz")
        self.get_logger().info("======================================")

    def load_image(self, image_path: str):
        if not os.path.exists(image_path):
            self.get_logger().warn(
                f"Image file not found: {image_path}. Creating fallback image."
            )
            return self.create_fallback_image()

        image = cv2.imread(image_path)

        if image is None:
            self.get_logger().warn(
                f"Failed to read image: {image_path}. Creating fallback image."
            )
            return self.create_fallback_image()

        return image

    def create_fallback_image(self):
        image = 255 * self.zeros_image(480, 640)

        cv2.putText(
            image,
            "Fallback Fake Camera",
            (80, 240),
            cv2.FONT_HERSHEY_SIMPLEX,
            1.0,
            (0, 0, 255),
            2,
        )

        return image

    def zeros_image(self, height: int, width: int):
        import numpy as np
        return np.zeros((height, width, 3), dtype=np.uint8)

    def timer_callback(self):
        msg = self.bridge.cv2_to_imgmsg(
            self.cv_image,
            encoding="bgr8",
        )

        msg.header.stamp = self.get_clock().now().to_msg()
        msg.header.frame_id = self.frame_id

        self.image_pub.publish(msg)

        self.frame_count += 1

        if self.frame_count % int(self.publish_rate_hz * 5) == 0:
            elapsed = time.time() - self.start_time
            fps = self.frame_count / elapsed if elapsed > 0 else 0.0

            self.get_logger().info(
                f"Published frames: {self.frame_count}, average FPS: {fps:.1f}"
            )


def main(args=None):
    rclpy.init(args=args)

    node = FakeCameraNode()

    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        node.get_logger().info("Keyboard interrupt. Shutting down.")

    node.destroy_node()
    rclpy.shutdown()


if __name__ == "__main__":
    main()
