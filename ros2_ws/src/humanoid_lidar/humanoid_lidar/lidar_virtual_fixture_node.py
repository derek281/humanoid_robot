#!/usr/bin/env python3

import math

import rclpy
from rclpy.node import Node

from sensor_msgs.msg import LaserScan


class LidarVirtualFixtureNode(Node):

    def __init__(self):
        super().__init__('lidar_virtual_fixture_node')

        self.declare_parameter('topic', '/lidar/scan')
        self.declare_parameter('frame_id', 'lidar_link')
        self.declare_parameter('scan_hz', 20.0)
        self.declare_parameter('fault_mode', 'none')
        self.fault_mode = str(
            self.get_parameter('fault_mode').value
        )
        self.get_logger().info(
            f'fault_mode={self.fault_mode}'
        )

        self.topic = str(
            self.get_parameter('topic').value
        )

        self.frame_id = str(
            self.get_parameter('frame_id').value
        )

        self.scan_hz = float(
            self.get_parameter('scan_hz').value
        )

        if self.scan_hz <= 0.0:
            raise ValueError('scan_hz must be > 0')

        self.publisher = self.create_publisher(
            LaserScan,
            self.topic,
            10
        )

        self.scan_period = 1.0 / self.scan_hz

        self.timer = self.create_timer(
            self.scan_period,
            self.publish_scan
        )

        # LPX-T1-style 270 degree field.
        self.angle_min = math.radians(-135.0)
        self.angle_max = math.radians(135.0)

        # 0.25 degree angular resolution.
        self.angle_increment = math.radians(0.25)

        self.sample_count = int(
            round(
                (self.angle_max - self.angle_min)
                / self.angle_increment
            )
        ) + 1

        self.get_logger().info(
            'Layer 02-04 deterministic virtual LiDAR fixture started'
        )

        self.get_logger().info(
            f'topic={self.topic}, '
            f'frame={self.frame_id}, '
            f'rate={self.scan_hz:.1f} Hz, '
            f'samples={self.sample_count}'
        )

    def publish_scan(self):

        msg = LaserScan()

        msg.header.stamp = self.get_clock().now().to_msg()
        if self.fault_mode == 'zero_stamp':
            msg.header.stamp.sec = 0
            msg.header.stamp.nanosec = 0
        msg.header.frame_id = self.frame_id
        if self.fault_mode == 'wrong_frame':
            msg.header.frame_id = 'wrong_lidar_frame'

        msg.angle_min = self.angle_min
        msg.angle_max = self.angle_max
        msg.angle_increment = self.angle_increment

        if self.fault_mode == 'invalid_geometry':
            msg.angle_increment = 0.0

        msg.scan_time = self.scan_period

        msg.time_increment = (
            self.scan_period / self.sample_count
        )

        msg.range_min = 0.05
        msg.range_max = 40.0

        # Deterministic scene:
        # mostly a 3 m wall,
        # closer object near the front,
        # and valid +Inf no-return sectors.

        ranges = [3.0] * self.sample_count
        if self.fault_mode == 'nan_range':
            ranges[self.sample_count // 2] = float('nan')

        centre = self.sample_count // 2

        # 1.5 m object around forward direction.
        for offset in range(-40, 41):
            index = centre + offset

            if 0 <= index < self.sample_count:
                ranges[index] = 1.5

        # Some legitimate no-return measurements.
        for index in range(0, 40):
            ranges[index] = float('inf')

        for index in range(
            self.sample_count - 40,
            self.sample_count
        ):
            ranges[index] = float('inf')

        msg.ranges = ranges

        # Empty intensity array is legal.
        msg.intensities = []

        self.publisher.publish(msg)


def main(args=None):

    rclpy.init(args=args)

    node = LidarVirtualFixtureNode()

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
