#!/usr/bin/env python3

import time

import cv2
import rclpy
from rclpy.node import Node
from sensor_msgs.msg import Image
from cv_bridge import CvBridge, CvBridgeError


class ImageDebugNode(Node):
    """
    Phase 14 Step 06 - Step 01

    This node only tests image input and debug image output.

    Input:
        /camera/color/image_raw

    Output:
        /perception/debug_image

    Later we will add:
        YOLO detection
        bounding boxes
        confidence filtering
        class filtering
        human-only detection
    """

    def __init__(self):
        super().__init__("image_debug_node")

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

        self.bridge = CvBridge()

        self.image_sub = self.create_subscription(
            Image,
            self.input_topic,
            self.image_callback,
            10,
        )

        self.debug_pub = self.create_publisher(
            Image,
            self.debug_image_topic,
            10,
        )

        self.frame_count = 0
        self.last_time = time.time()
        self.fps = 0.0

        self.get_logger().info("Image Debug Node started")
        self.get_logger().info(f"Subscribing: {self.input_topic}")
        self.get_logger().info(f"Publishing:  {self.debug_image_topic}")

    def image_callback(self, msg: Image):
        try:
            cv_image = self.bridge.imgmsg_to_cv2(
                msg,
                desired_encoding="bgr8",
            )
        except CvBridgeError as error:
            self.get_logger().error(f"cv_bridge error: {error}")
            return

        self.frame_count += 1
        now = time.time()

        if now - self.last_time >= 1.0:
            self.fps = self.frame_count / (now - self.last_time)
            self.frame_count = 0
            self.last_time = now

        height, width = cv_image.shape[:2]

        cv2.putText(
            cv_image,
            "Humanoid Phase 14 Step 06",
            (20, 40),
            cv2.FONT_HERSHEY_SIMPLEX,
            1.0,
            (0, 255, 0),
            2,
        )

        cv2.putText(
            cv_image,
            f"Image OK  size={width}x{height}  fps={self.fps:.1f}",
            (20, 80),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.8,
            (0, 255, 0),
            2,
        )

        cv2.circle(
            cv_image,
            (width // 2, height // 2),
            6,
            (0, 0, 255),
            -1,
        )

        cv2.putText(
            cv_image,
            "camera center",
            (width // 2 + 10, height // 2),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.6,
            (0, 0, 255),
            2,
        )

        try:
            debug_msg = self.bridge.cv2_to_imgmsg(
                cv_image,
                encoding="bgr8",
            )
        except CvBridgeError as error:
            self.get_logger().error(f"cv_bridge publish error: {error}")
            return

        debug_msg.header = msg.header
        self.debug_pub.publish(debug_msg)


def main(args=None):
    rclpy.init(args=args)

    node = ImageDebugNode()

    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass

    node.destroy_node()
    rclpy.shutdown()


if __name__ == "__main__":
    main()
