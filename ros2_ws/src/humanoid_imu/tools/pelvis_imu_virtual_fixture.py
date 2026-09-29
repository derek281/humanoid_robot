#!/usr/bin/env python3

import math

import rclpy
from rclpy.node import Node
from sensor_msgs.msg import Imu


class PelvisImuVirtualFixture(Node):

    def __init__(self):
        super().__init__('pelvis_imu_virtual_fixture')

        self.publisher = self.create_publisher(
            Imu,
            '/microstrain/imu/data',
            10,
        )

        # 50 Hz
        self.timer = self.create_timer(
            0.02,
            self.publish_imu,
        )

        self.get_logger().info(
            'Virtual pelvis IMU fixture started: '
            '/microstrain/imu/data @ 50 Hz'
        )

    def publish_imu(self):

        msg = Imu()

        msg.header.stamp = self.get_clock().now().to_msg()
        msg.header.frame_id = 'pelvis_imu_link'

        # Upright, zero rotation.
        msg.orientation.x = 0.0
        msg.orientation.y = 0.0
        msg.orientation.z = 0.0
        msg.orientation.w = 1.0

        # No angular motion.
        msg.angular_velocity.x = 0.0
        msg.angular_velocity.y = 0.0
        msg.angular_velocity.z = 0.0

        # Stationary IMU with gravity.
        msg.linear_acceleration.x = 0.0
        msg.linear_acceleration.y = 0.0
        msg.linear_acceleration.z = 9.80665

        # Virtual-fixture covariance.
        msg.orientation_covariance = [
            0.001, 0.0,   0.0,
            0.0,   0.001, 0.0,
            0.0,   0.0,   0.001,
        ]

        msg.angular_velocity_covariance = [
            0.001, 0.0,   0.0,
            0.0,   0.001, 0.0,
            0.0,   0.0,   0.001,
        ]

        msg.linear_acceleration_covariance = [
            0.01, 0.0,  0.0,
            0.0,  0.01, 0.0,
            0.0,  0.0,  0.01,
        ]

        self.publisher.publish(msg)


def main(args=None):

    rclpy.init(args=args)

    node = PelvisImuVirtualFixture()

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
