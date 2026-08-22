#!/usr/bin/env python3

import os

import cv2

import rclpy
from rclpy.node import Node

from sensor_msgs.msg import Image
from cv_bridge import CvBridge

class SaveSegmentationImageOnce(Node):
    def __init__(self):
        super().__init__("save_segmentation_image_once")

        self.declare_parameter(
            "topic_name",
            "/perception/segmentation/debug_image"
        )

        self.declare_parameter(
            "output_path",
            "/root/robot_project/debug_outputs/segmentation_debug.jpg"
        )

        self.declare_parameter(
            "encoding",
            "bgr8"
        )

        self.topic_name = self.get_parameter(
            "topic_name"
        ).get_parameter_value().string_value

        self.output_path = self.get_parameter(
            "output_path"
        ).get_parameter_value().string_value

        self.encoding = self.get_parameter(
            "encoding"
        ).get_parameter_value().string_value

        self.bridge = CvBridge()
        self.saved = False

        self.sub = self.create_subscription(
            Image,
            self.topic_name,
            self.image_callback,
            10
        )

        self.get_logger().info(
            f"Waiting for image topic: {self.topic_name}"
        )

        self.get_logger().info(
            f"Output path: {self.output_path}"
        )

        self.get_logger().info(
            f"Encoding: {self.encoding}"
        )

    def image_callback(self, msg):
        if self.saved:
            return

        try:
            image = self.bridge.imgmsg_to_cv2(
                msg,
                desired_encoding=self.encoding
            )

            os.makedirs(
                os.path.dirname(self.output_path),
                exist_ok=True
            )

            ok = cv2.imwrite(
                self.output_path,
                image
            )

            if not ok:
                self.get_logger().error(
                    f"cv2.imwrite failed: {self.output_path}"
                )
                return

            self.get_logger().info(
                f"Saved image: {self.output_path}"
            )

            self.saved = True

            rclpy.shutdown()

        except Exception as e:
            self.get_logger().error(
                f"Failed to save image: {str(e)}"
            )

def main(args=None):
    rclpy.init(args=args)

    node = SaveSegmentationImageOnce()

    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass

    node.destroy_node()

if __name__ == "__main__":
    main()
