#!/usr/bin/env python3

import json
import time

import rclpy
from rclpy.node import Node

from cv_bridge import CvBridge
from sensor_msgs.msg import Image
from std_msgs.msg import String


class OCRNode(Node):

    def __init__(self):
        super().__init__('ocr_node')

        self.declare_parameter(
            'input_topic',
            '/camera/color/image_raw'
        )

        self.declare_parameter(
            'status_topic',
            '/humanoid/perception/ocr/status'
        )

        self.declare_parameter(
            'expected_frame_id',
            'camera_color_optical_frame'
        )

        self.declare_parameter(
            'status_publish_rate_hz',
            1.0
        )

        self.declare_parameter(
            'log_interval_sec',
            5.0
        )

        self.input_topic = (
            self.get_parameter('input_topic')
            .get_parameter_value()
            .string_value
        )

        self.status_topic = (
            self.get_parameter('status_topic')
            .get_parameter_value()
            .string_value
        )

        self.expected_frame_id = (
            self.get_parameter('expected_frame_id')
            .get_parameter_value()
            .string_value
        )

        self.status_publish_rate_hz = (
            self.get_parameter('status_publish_rate_hz')
            .get_parameter_value()
            .double_value
        )

        self.log_interval_sec = (
            self.get_parameter('log_interval_sec')
            .get_parameter_value()
            .double_value
        )

        if self.status_publish_rate_hz <= 0.0:
            self.status_publish_rate_hz = 1.0

        if self.log_interval_sec <= 0.0:
            self.log_interval_sec = 5.0

        self.bridge = CvBridge()

        self.image_received = False
        self.conversion_ok = False
        self.image_count = 0

        self.width = 0
        self.height = 0
        self.encoding = ''
        self.frame_id = ''

        self.last_stamp_sec = 0
        self.last_stamp_nanosec = 0

        self.last_receive_monotonic = None
        self.last_log_monotonic = 0.0

        self.last_error = ''

        self.subscription = self.create_subscription(
            Image,
            self.input_topic,
            self.image_callback,
            10
        )

        self.status_publisher = self.create_publisher(
            String,
            self.status_topic,
            10
        )

        self.status_timer = self.create_timer(
            1.0 / self.status_publish_rate_hz,
            self.publish_status
        )

        self.get_logger().info(
            'OCR camera subscription validator started'
        )

        self.get_logger().info(
            f'input_topic={self.input_topic}'
        )

        self.get_logger().info(
            f'status_topic={self.status_topic}'
        )

        self.get_logger().info(
            f'expected_frame_id={self.expected_frame_id}'
        )

    def image_callback(self, msg):
        self.image_received = True
        self.image_count += 1

        self.width = int(msg.width)
        self.height = int(msg.height)
        self.encoding = str(msg.encoding)
        self.frame_id = str(msg.header.frame_id)

        self.last_stamp_sec = int(msg.header.stamp.sec)
        self.last_stamp_nanosec = int(msg.header.stamp.nanosec)

        self.last_receive_monotonic = time.monotonic()

        try:
            image = self.bridge.imgmsg_to_cv2(
                msg,
                desired_encoding='bgr8'
            )

            if image is None:
                raise RuntimeError(
                    'CvBridge returned None'
                )

            if image.ndim != 3:
                raise RuntimeError(
                    f'unexpected OpenCV ndim={image.ndim}'
                )

            actual_height, actual_width = image.shape[:2]

            if actual_width != self.width:
                raise RuntimeError(
                    'OpenCV width differs from ROS width'
                )

            if actual_height != self.height:
                raise RuntimeError(
                    'OpenCV height differs from ROS height'
                )

            self.conversion_ok = True
            self.last_error = ''

        except Exception as exc:
            self.conversion_ok = False
            self.last_error = str(exc)

            self.get_logger().error(
                f'Image conversion failed: {exc}'
            )

        now = time.monotonic()

        if (
            now - self.last_log_monotonic
            >= self.log_interval_sec
        ):
            self.last_log_monotonic = now

            self.get_logger().info(
                'camera_input '
                f'count={self.image_count} '
                f'width={self.width} '
                f'height={self.height} '
                f'encoding={self.encoding} '
                f'frame_id={self.frame_id} '
                f'conversion_ok={self.conversion_ok}'
            )

    def publish_status(self):
        age_sec = None

        if self.last_receive_monotonic is not None:
            age_sec = round(
                time.monotonic()
                - self.last_receive_monotonic,
                3
            )

        frame_id_ok = (
            not self.expected_frame_id
            or self.frame_id == self.expected_frame_id
        )

        dimensions_ok = (
            self.width > 0
            and self.height > 0
        )

        timestamp_ok = (
            self.last_stamp_sec > 0
            or self.last_stamp_nanosec > 0
        )

        input_fresh = (
            age_sec is not None
            and age_sec <= 2.0
        )

        ready = (
            self.image_received
            and self.conversion_ok
            and dimensions_ok
            and frame_id_ok
            and input_fresh
        )

        if ready:
            state = 'READY'
        elif self.image_received:
            state = 'DEGRADED'
        else:
            state = 'WAITING_FOR_IMAGE'

        payload = {
            'schema': 1,
            'node': 'ocr_node',
            'state': state,

            'input_topic': self.input_topic,

            'image_received': self.image_received,
            'image_count': self.image_count,

            'width': self.width,
            'height': self.height,
            'dimensions_ok': dimensions_ok,

            'encoding': self.encoding,

            'frame_id': self.frame_id,
            'expected_frame_id': self.expected_frame_id,
            'frame_id_ok': frame_id_ok,

            'stamp_sec': self.last_stamp_sec,
            'stamp_nanosec': self.last_stamp_nanosec,
            'timestamp_ok': timestamp_ok,

            'conversion_ok': self.conversion_ok,

            'last_image_age_sec': age_sec,
            'input_fresh': input_fresh,

            'last_error': self.last_error,
        }

        msg = String()
        msg.data = json.dumps(
            payload,
            separators=(',', ':')
        )

        self.status_publisher.publish(msg)


def main(args=None):
    rclpy.init(args=args)

    node = OCRNode()

    try:
        rclpy.spin(node)

    except KeyboardInterrupt:
        pass

    finally:
        node.destroy_node()

        if rclpy.ok():
            rclpy.shutdown()


if __name__ == '__main__':
    main()
