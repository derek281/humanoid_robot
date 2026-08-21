#!/usr/bin/env python3

import time

import cv2
import rclpy
from rclpy.node import Node
from sensor_msgs.msg import Image
from cv_bridge import CvBridge, CvBridgeError


class ImageDebugNode(Node):
    """
    Phase 14 Step 06 - Step 1

    Purpose:
        Test ROS 2 image input and output before YOLO.

    Subscribe:
        /camera/color/image_raw

    Publish:
        /perception/debug_image

    This node does not detect objects yet.
    It only checks that the image pipeline works.
    """

    def __init__(self):
        super().__init__("image_debug_node")

        # -----------------------------
        # ROS parameters
        # -----------------------------
        self.declare_parameter("input_topic", "/camera/color/image_raw")
        self.declare_parameter("debug_image_topic", "/perception/debug_image")

        self.input_topic = (
            self.get_parameter("input_topic")
            .get_parameter_value()
            .string_value
        )

        self.debug_image_topic = (
            self.get_parameter("debug_image_topic")
            .get_parameter_value()
            .string_value
        )

        # -----------------------------
        # OpenCV <-> ROS image converter
        # -----------------------------
        self.bridge = CvBridge()

        # -----------------------------
        # Subscriber: input image
        # -----------------------------
        self.image_sub = self.create_subscription(
            Image,
            self.input_topic,
            self.image_callback,
            10,
        )

        # -----------------------------
        # Publisher: debug image
        # -----------------------------
        self.debug_pub = self.create_publisher(
            Image,
            self.debug_image_topic,
            10,
        )

        # -----------------------------
        # FPS calculation variables
        # -----------------------------
        self.frame_count = 0
        self.last_time = time.time()
        self.fps = 0.0

        self.get_logger().info("======================================")
        self.get_logger().info("Image Debug Node started")
        self.get_logger().info(f"Subscribing to: {self.input_topic}")
        self.get_logger().info(f"Publishing to:  {self.debug_image_topic}")
        self.get_logger().info("Waiting for image messages...")
        self.get_logger().info("======================================")

    def image_callback(self, msg: Image):
        """
        This function runs every time an image arrives.
        """

        # -----------------------------
        # Convert ROS Image message to OpenCV image
        # -----------------------------
        try:
            cv_image = self.bridge.imgmsg_to_cv2(
                msg,
                desired_encoding="bgr8",
            )
        except CvBridgeError as error:
            self.get_logger().error(f"cv_bridge input error: {error}")
            return

        # -----------------------------
        # Read image size
        # -----------------------------
        height, width = cv_image.shape[:2]

        # -----------------------------
        # Calculate FPS
        # -----------------------------
        self.frame_count += 1
        now = time.time()
        elapsed = now - self.last_time

        if elapsed >= 1.0:
            self.fps = self.frame_count / elapsed
            self.frame_count = 0
            self.last_time = now

        # -----------------------------
        # Draw title text
        # -----------------------------
        cv2.putText(
            cv_image,
            "Humanoid Perception - Step 1",
            (20, 40),
            cv2.FONT_HERSHEY_SIMPLEX,
            1.0,
            (0, 255, 0),
            2,
        )

        # -----------------------------
        # Draw image status
        # -----------------------------
        cv2.putText(
            cv_image,
            f"Image OK | size={width}x{height} | fps={self.fps:.1f}",
            (20, 80),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.75,
            (0, 255, 0),
            2,
        )

        # -----------------------------
        # Draw camera center point
        # Later, YOLO person center will be compared with this point.
        # -----------------------------
        center_x = width // 2
        center_y = height // 2

        cv2.circle(
            cv_image,
            (center_x, center_y),
            8,
            (0, 0, 255),
            -1,
        )

        cv2.line(
            cv_image,
            (center_x - 30, center_y),
            (center_x + 30, center_y),
            (0, 0, 255),
            2,
        )

        cv2.line(
            cv_image,
            (center_x, center_y - 30),
            (center_x, center_y + 30),
            (0, 0, 255),
            2,
        )

        cv2.putText(
            cv_image,
            "camera center",
            (center_x + 15, center_y - 15),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.6,
            (0, 0, 255),
            2,
        )

        # -----------------------------
        # Convert OpenCV image back to ROS Image
        # -----------------------------
        try:
            debug_msg = self.bridge.cv2_to_imgmsg(
                cv_image,
                encoding="bgr8",
            )
        except CvBridgeError as error:
            self.get_logger().error(f"cv_bridge output error: {error}")
            return

        # Keep same timestamp and frame ID as input image
        debug_msg.header = msg.header

        # Publish debug image
        self.debug_pub.publish(debug_msg)


def main(args=None):
    rclpy.init(args=args)

    node = ImageDebugNode()

    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        node.get_logger().info("Keyboard interrupt. Shutting down.")

    node.destroy_node()
    rclpy.shutdown()


if __name__ == "__main__":
    main()
