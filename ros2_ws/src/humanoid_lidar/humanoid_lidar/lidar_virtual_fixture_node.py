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
            raise ValueError(
                'scan_hz must be > 0'
            )

        self.get_logger().info(
            f'fault_mode={self.fault_mode}'
        )

        self.publisher = self.create_publisher(
            LaserScan,
            self.topic,
            10
        )

        self.scan_period = (
            1.0 / self.scan_hz
        )

        # -----------------------------------------------------
        # LPX-T1M4 virtual scan geometry
        #
        # 360 degree field of view.
        #
        # Use 1440 unique directions:
        #
        #   360 deg / 0.25 deg = 1440 samples
        #
        # The last sample is +179.75 deg rather than duplicating
        # the -180 deg direction at +180 deg.
        # -----------------------------------------------------

        self.angle_min = math.radians(
            -180.0
        )

        self.angle_increment = math.radians(
            0.25
        )

        self.sample_count = 1440

        self.angle_max = (
            self.angle_min
            +
            (
                self.sample_count
                -
                1
            )
            *
            self.angle_increment
        )

        # LPX-T1M4 visualization / sensor contract.
        self.range_min = 0.15
        self.range_max = 40.0

        # Reference time for deterministic moving scene.
        self.start_time_ns = (
            self.get_clock()
            .now()
            .nanoseconds
        )

        self.timer = self.create_timer(
            self.scan_period,
            self.publish_scan
        )

        self.get_logger().info(
            'Layer 02-04 time-varying virtual LiDAR '
            'fixture started'
        )

        self.get_logger().info(
            f'topic={self.topic}, '
            f'frame={self.frame_id}, '
            f'rate={self.scan_hz:.1f} Hz, '
            f'samples={self.sample_count}, '
            f'FOV=360 deg, '
            f'range={self.range_min:.2f}-'
            f'{self.range_max:.1f} m'
        )

    @staticmethod
    def angular_distance(
        angle_a,
        angle_b,
    ):
        """
        Smallest signed angular difference.

        Result:
            -pi ... +pi
        """

        return math.atan2(
            math.sin(
                angle_a
                -
                angle_b
            ),
            math.cos(
                angle_a
                -
                angle_b
            ),
        )

    def apply_object(
        self,
        ranges,
        centre_angle,
        half_width,
        object_range,
    ):
        """
        Place one finite-width obstacle into the scan.

        Only replaces a range when the obstacle is closer
        than the current simulated environment.
        """

        for index in range(
            self.sample_count
        ):

            angle = (
                self.angle_min
                +
                index
                *
                self.angle_increment
            )

            angle_error = abs(
                self.angular_distance(
                    angle,
                    centre_angle,
                )
            )

            if angle_error <= half_width:

                # Give the object a slightly curved surface
                # rather than a perfectly flat range block.
                normalized = (
                    angle_error
                    /
                    max(
                        half_width,
                        1.0e-6,
                    )
                )

                curved_range = (
                    object_range
                    +
                    0.15
                    *
                    normalized
                    *
                    normalized
                )

                ranges[index] = min(
                    ranges[index],
                    curved_range,
                )

    def publish_scan(self):

        now = self.get_clock().now()

        elapsed_sec = (
            now.nanoseconds
            -
            self.start_time_ns
        ) * 1.0e-9

        msg = LaserScan()

        msg.header.stamp = (
            now.to_msg()
        )

        if (
            self.fault_mode
            ==
            'zero_stamp'
        ):
            msg.header.stamp.sec = 0
            msg.header.stamp.nanosec = 0

        msg.header.frame_id = (
            self.frame_id
        )

        if (
            self.fault_mode
            ==
            'wrong_frame'
        ):
            msg.header.frame_id = (
                'wrong_lidar_frame'
            )

        msg.angle_min = (
            self.angle_min
        )

        msg.angle_max = (
            self.angle_max
        )

        msg.angle_increment = (
            self.angle_increment
        )

        if (
            self.fault_mode
            ==
            'invalid_geometry'
        ):
            msg.angle_increment = 0.0

        msg.scan_time = (
            self.scan_period
        )

        msg.time_increment = (
            self.scan_period
            /
            self.sample_count
        )

        msg.range_min = (
            self.range_min
        )

        msg.range_max = (
            self.range_max
        )

        # -----------------------------------------------------
        # Time-varying virtual environment.
        #
        # The scene is deterministic, but values change
        # continuously as a function of elapsed simulation time.
        # -----------------------------------------------------

        ranges = []

        for index in range(
            self.sample_count
        ):

            angle = (
                self.angle_min
                +
                index
                *
                self.angle_increment
            )

            # Background environment.
            #
            # Produces an irregular room / outdoor environment
            # mainly between approximately 22 and 35 metres.
            background_range = (
                28.0
                +
                4.0
                *
                math.sin(
                    2.0
                    *
                    angle
                    +
                    0.08
                    *
                    elapsed_sec
                )
                +
                2.0
                *
                math.sin(
                    5.0
                    *
                    angle
                    -
                    0.05
                    *
                    elapsed_sec
                )
            )

            # Small smooth sensor-like time variation.
            background_range += (
                0.03
                *
                math.sin(
                    0.7
                    *
                    elapsed_sec
                    +
                    index
                    *
                    0.17
                )
            )

            background_range = max(
                self.range_min,
                min(
                    self.range_max,
                    background_range,
                ),
            )

            ranges.append(
                background_range
            )

        # -----------------------------------------------------
        # Moving obstacle 1
        #
        # Moves left/right across the front.
        # Distance also changes between about 3 and 7 metres.
        # -----------------------------------------------------

        object_1_angle = (
            math.radians(55.0)
            *
            math.sin(
                0.35
                *
                elapsed_sec
            )
        )

        object_1_range = (
            5.0
            +
            2.0
            *
            math.sin(
                0.48
                *
                elapsed_sec
            )
        )

        self.apply_object(
            ranges=ranges,
            centre_angle=object_1_angle,
            half_width=math.radians(7.0),
            object_range=object_1_range,
        )

        # -----------------------------------------------------
        # Moving obstacle 2
        #
        # Travels around the robot.
        # -----------------------------------------------------

        object_2_angle = (
            -math.pi
            +
            (
                0.22
                *
                elapsed_sec
            )
            %
            (
                2.0
                *
                math.pi
            )
        )

        object_2_range = (
            10.0
            +
            3.0
            *
            math.sin(
                0.27
                *
                elapsed_sec
            )
        )

        self.apply_object(
            ranges=ranges,
            centre_angle=object_2_angle,
            half_width=math.radians(4.0),
            object_range=object_2_range,
        )

        # -----------------------------------------------------
        # Moving obstacle 3
        #
        # Oscillates in the rear-right area and approaches /
        # recedes from the LiDAR.
        # -----------------------------------------------------

        object_3_angle = (
            math.radians(-120.0)
            +
            math.radians(25.0)
            *
            math.sin(
                0.21
                *
                elapsed_sec
            )
        )

        object_3_range = (
            16.0
            +
            6.0
            *
            math.sin(
                0.18
                *
                elapsed_sec
            )
        )

        self.apply_object(
            ranges=ranges,
            centre_angle=object_3_angle,
            half_width=math.radians(10.0),
            object_range=object_3_range,
        )

        # -----------------------------------------------------
        # Dynamic no-return sector.
        #
        # Simulates open space where no object is detected
        # within the 40 metre sensor range.
        # -----------------------------------------------------

        no_return_angle = (
            math.radians(110.0)
            +
            math.radians(15.0)
            *
            math.sin(
                0.12
                *
                elapsed_sec
            )
        )

        no_return_half_width = (
            math.radians(6.0)
        )

        for index in range(
            self.sample_count
        ):

            angle = (
                self.angle_min
                +
                index
                *
                self.angle_increment
            )

            if abs(
                self.angular_distance(
                    angle,
                    no_return_angle,
                )
            ) <= no_return_half_width:

                ranges[index] = (
                    float('inf')
                )

        # Existing fault-injection contract.
        if (
            self.fault_mode
            ==
            'nan_range'
        ):
            ranges[
                self.sample_count
                //
                2
            ] = float('nan')

        msg.ranges = ranges

        # Empty intensity array is legal.
        msg.intensities = []

        self.publisher.publish(
            msg
        )


def main(args=None):

    rclpy.init(
        args=args
    )

    node = (
        LidarVirtualFixtureNode()
    )

    try:
        rclpy.spin(
            node
        )

    except KeyboardInterrupt:
        pass

    finally:
        node.destroy_node()

        if rclpy.ok():
            rclpy.shutdown()


if __name__ == '__main__':
    main()
