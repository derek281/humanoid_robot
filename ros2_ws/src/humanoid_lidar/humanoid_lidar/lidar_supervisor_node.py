#!/usr/bin/env python3

import math
import time
from collections import deque

import rclpy
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data

from sensor_msgs.msg import LaserScan
from diagnostic_msgs.msg import DiagnosticArray
from diagnostic_msgs.msg import DiagnosticStatus
from diagnostic_msgs.msg import KeyValue
from std_srvs.srv import Trigger


class LidarSupervisorNode(Node):

    def __init__(self):
        super().__init__('lidar_supervisor_node')

        # ---------------------------------------------------------
        # Parameters
        # ---------------------------------------------------------

        self.declare_parameter('source_mode', 'physical')

        self.declare_parameter('scan_topic', '/lidar/scan')
        self.declare_parameter('expected_frame', 'lidar_link')

        self.declare_parameter('startup_grace_sec', 5.0)
        self.declare_parameter('stale_timeout_sec', 0.5)

        self.declare_parameter('min_scan_hz', 15.0)
        self.declare_parameter('max_scan_hz', 45.0)

        self.declare_parameter('warmup_sec', 120.0)

        self.declare_parameter('diagnostic_period_sec', 1.0)

        self.declare_parameter('required_publisher_count', 1)

        self.source_mode = str(
            self.get_parameter('source_mode').value
        )

        self.scan_topic = str(
            self.get_parameter('scan_topic').value
        )

        self.expected_frame = str(
            self.get_parameter('expected_frame').value
        )

        self.startup_grace_sec = float(
            self.get_parameter('startup_grace_sec').value
        )

        self.stale_timeout_sec = float(
            self.get_parameter('stale_timeout_sec').value
        )

        self.min_scan_hz = float(
            self.get_parameter('min_scan_hz').value
        )

        self.max_scan_hz = float(
            self.get_parameter('max_scan_hz').value
        )

        self.warmup_sec = float(
            self.get_parameter('warmup_sec').value
        )

        self.diagnostic_period_sec = float(
            self.get_parameter('diagnostic_period_sec').value
        )

        self.required_publisher_count = int(
            self.get_parameter('required_publisher_count').value
        )

        # ---------------------------------------------------------
        # Runtime state
        # ---------------------------------------------------------

        self.start_monotonic = time.monotonic()

        self.first_scan_monotonic = None
        self.last_scan_monotonic = None

        self.last_header_stamp_ns = None

        self.scan_count = 0
        self.timestamp_regressions = 0

        self.last_ranges_count = 0
        self.last_finite_count = 0
        self.last_infinite_count = 0
        self.last_nan_count = 0

        self.last_frame_id = ''

        self.last_angle_min = 0.0
        self.last_angle_max = 0.0
        self.last_angle_increment = 0.0

        self.last_range_min = 0.0
        self.last_range_max = 0.0

        self.last_scan_errors = []

        # Receipt timestamps used for rate calculation.
        self.receipt_times = deque(maxlen=200)

        # ---------------------------------------------------------
        # ROS interfaces
        # ---------------------------------------------------------

        self.scan_subscription = self.create_subscription(
            LaserScan,
            self.scan_topic,
            self.scan_callback,
            qos_profile_sensor_data
        )

        self.diagnostics_publisher = self.create_publisher(
            DiagnosticArray,
            '/diagnostics',
            10
        )

        self.status_service = self.create_service(
            Trigger,
            '/lidar/get_status',
            self.get_status_callback
        )

        self.diagnostic_timer = self.create_timer(
            self.diagnostic_period_sec,
            self.publish_diagnostics
        )

        self.get_logger().info(
            'Layer 02-04 LiDAR supervisor started'
        )

        self.get_logger().info(
            f'source_mode={self.source_mode}, '
            f'scan_topic={self.scan_topic}, '
            f'expected_frame={self.expected_frame}'
        )

    # =============================================================
    # LaserScan validation
    # =============================================================

    def scan_callback(self, msg: LaserScan):

        now = time.monotonic()

        if self.first_scan_monotonic is None:
            self.first_scan_monotonic = now

        self.last_scan_monotonic = now
        self.receipt_times.append(now)

        self.scan_count += 1

        errors = []

        # ---------------------------------------------------------
        # Frame
        # ---------------------------------------------------------

        self.last_frame_id = msg.header.frame_id

        if msg.header.frame_id != self.expected_frame:
            errors.append(
                f'frame mismatch: expected={self.expected_frame}, '
                f'actual={msg.header.frame_id}'
            )

        # ---------------------------------------------------------
        # Timestamp
        # ---------------------------------------------------------

        stamp_ns = (
            int(msg.header.stamp.sec) * 1_000_000_000
            + int(msg.header.stamp.nanosec)
        )

        if stamp_ns == 0:
            errors.append('zero timestamp')

        if (
            self.last_header_stamp_ns is not None
            and stamp_ns < self.last_header_stamp_ns
        ):
            self.timestamp_regressions += 1
            errors.append('timestamp regression')

        self.last_header_stamp_ns = stamp_ns

        # ---------------------------------------------------------
        # Scan geometry
        # ---------------------------------------------------------

        self.last_angle_min = msg.angle_min
        self.last_angle_max = msg.angle_max
        self.last_angle_increment = msg.angle_increment

        if not math.isfinite(msg.angle_min):
            errors.append('angle_min is not finite')

        if not math.isfinite(msg.angle_max):
            errors.append('angle_max is not finite')

        if not math.isfinite(msg.angle_increment):
            errors.append('angle_increment is not finite')

        elif msg.angle_increment <= 0.0:
            errors.append('angle_increment <= 0')

        if (
            math.isfinite(msg.angle_min)
            and math.isfinite(msg.angle_max)
            and msg.angle_max <= msg.angle_min
        ):
            errors.append('angle_max <= angle_min')

        # ---------------------------------------------------------
        # Range metadata
        # ---------------------------------------------------------

        self.last_range_min = msg.range_min
        self.last_range_max = msg.range_max

        if not math.isfinite(msg.range_min):
            errors.append('range_min is not finite')

        if not math.isfinite(msg.range_max):
            errors.append('range_max is not finite')

        if (
            math.isfinite(msg.range_min)
            and msg.range_min < 0.0
        ):
            errors.append('range_min < 0')

        if (
            math.isfinite(msg.range_min)
            and math.isfinite(msg.range_max)
            and msg.range_max <= msg.range_min
        ):
            errors.append('range_max <= range_min')

        # ---------------------------------------------------------
        # Range samples
        # ---------------------------------------------------------

        ranges_count = len(msg.ranges)

        finite_count = 0
        infinite_count = 0
        nan_count = 0

        if ranges_count == 0:
            errors.append('ranges array empty')

        for value in msg.ranges:

            if math.isnan(value):
                nan_count += 1
                continue

            if math.isinf(value):

                if value > 0.0:
                    # +Inf is a valid no-return LaserScan value.
                    infinite_count += 1
                    continue

                errors.append('negative infinity in ranges')
                continue

            finite_count += 1

            if value < 0.0:
                errors.append('negative finite range')
                break

        if nan_count > 0:
            errors.append(
                f'NaN range samples={nan_count}'
            )

        self.last_ranges_count = ranges_count
        self.last_finite_count = finite_count
        self.last_infinite_count = infinite_count
        self.last_nan_count = nan_count

        # ---------------------------------------------------------
        # Intensity structural validation
        # ---------------------------------------------------------

        if (
            len(msg.intensities) != 0
            and len(msg.intensities) != ranges_count
        ):
            errors.append(
                'intensities length does not match ranges length'
            )

        self.last_scan_errors = errors

    # =============================================================
    # Helpers
    # =============================================================

    def measured_scan_hz(self):

        if len(self.receipt_times) < 2:
            return 0.0

        elapsed = (
            self.receipt_times[-1]
            - self.receipt_times[0]
        )

        if elapsed <= 0.0:
            return 0.0

        return (
            len(self.receipt_times) - 1
        ) / elapsed

    def scan_age_sec(self):

        if self.last_scan_monotonic is None:
            return float('inf')

        return (
            time.monotonic()
            - self.last_scan_monotonic
        )

    def publisher_count(self):

        return len(
            self.get_publishers_info_by_topic(
                self.scan_topic
            )
        )

    # =============================================================
    # Overall state
    # =============================================================

    def evaluate_state(self):

        now = time.monotonic()

        startup_elapsed = (
            now - self.start_monotonic
        )

        # ---------------------------------------------------------
        # No scan yet
        # ---------------------------------------------------------

        if self.last_scan_monotonic is None:

            if startup_elapsed < self.startup_grace_sec:
                return (
                    DiagnosticStatus.WARN,
                    'WAITING: waiting for LiDAR scan'
                )

            return (
                DiagnosticStatus.ERROR,
                'ERROR: LiDAR scan not received'
            )

        # ---------------------------------------------------------
        # Staleness
        # ---------------------------------------------------------

        age = self.scan_age_sec()

        if age > self.stale_timeout_sec:
            return (
                DiagnosticStatus.ERROR,
                f'ERROR: LiDAR scan stale ({age:.3f}s)'
            )

        # ---------------------------------------------------------
        # Structural/semantic errors
        # ---------------------------------------------------------

        if self.last_scan_errors:
            return (
                DiagnosticStatus.ERROR,
                'ERROR: ' + '; '.join(self.last_scan_errors)
            )

        # ---------------------------------------------------------
        # Publisher ownership
        # ---------------------------------------------------------

        pub_count = self.publisher_count()

        if pub_count != self.required_publisher_count:
            return (
                DiagnosticStatus.ERROR,
                'ERROR: canonical scan publisher count '
                f'is {pub_count}, expected '
                f'{self.required_publisher_count}'
            )

        # ---------------------------------------------------------
        # Physical warm-up
        # ---------------------------------------------------------

        if (
            self.source_mode == 'physical'
            and self.warmup_sec > 0.0
            and self.first_scan_monotonic is not None
        ):

            warmup_elapsed = (
                now - self.first_scan_monotonic
            )

            if warmup_elapsed < self.warmup_sec:
                remaining = (
                    self.warmup_sec - warmup_elapsed
                )

                return (
                    DiagnosticStatus.WARN,
                    'WARMING_UP: '
                    f'{remaining:.1f}s remaining'
                )

        # ---------------------------------------------------------
        # Scan rate
        # ---------------------------------------------------------

        hz = self.measured_scan_hz()

        if len(self.receipt_times) >= 10:

            if hz < self.min_scan_hz:
                return (
                    DiagnosticStatus.WARN,
                    f'WARN: scan rate low ({hz:.2f} Hz)'
                )

            if hz > self.max_scan_hz:
                return (
                    DiagnosticStatus.WARN,
                    f'WARN: scan rate high ({hz:.2f} Hz)'
                )

        return (
            DiagnosticStatus.OK,
            'OK: required LiDAR interfaces healthy'
        )

    # =============================================================
    # Diagnostics
    # =============================================================

    @staticmethod
    def kv(key, value):

        return KeyValue(
            key=str(key),
            value=str(value)
        )

    def publish_diagnostics(self):

        level, message = self.evaluate_state()

        hz = self.measured_scan_hz()
        age = self.scan_age_sec()
        pubs = self.publisher_count()

        status = DiagnosticStatus()

        status.level = level
        status.name = 'layer02-04/lidar/summary'
        status.hardware_id = 'slamtec_lpx_t1m4'
        status.message = message

        status.values = [
            self.kv('source_mode', self.source_mode),
            self.kv('scan_topic', self.scan_topic),
            self.kv('expected_frame', self.expected_frame),
            self.kv('actual_frame', self.last_frame_id),

            self.kv('scan_count', self.scan_count),
            self.kv('measured_scan_hz', f'{hz:.3f}'),

            self.kv(
                'scan_age_sec',
                'inf'
                if math.isinf(age)
                else f'{age:.3f}'
            ),

            self.kv(
                'publisher_count',
                pubs
            ),

            self.kv(
                'timestamp_regressions',
                self.timestamp_regressions
            ),

            self.kv(
                'ranges_count',
                self.last_ranges_count
            ),

            self.kv(
                'finite_ranges',
                self.last_finite_count
            ),

            self.kv(
                'infinite_ranges',
                self.last_infinite_count
            ),

            self.kv(
                'nan_ranges',
                self.last_nan_count
            ),

            self.kv(
                'angle_min',
                self.last_angle_min
            ),

            self.kv(
                'angle_max',
                self.last_angle_max
            ),

            self.kv(
                'angle_increment',
                self.last_angle_increment
            ),

            self.kv(
                'range_min',
                self.last_range_min
            ),

            self.kv(
                'range_max',
                self.last_range_max
            ),
        ]

        array = DiagnosticArray()
        array.header.stamp = self.get_clock().now().to_msg()
        array.status = [status]

        self.diagnostics_publisher.publish(array)

    # =============================================================
    # Status service
    # =============================================================

    def get_status_callback(self, request, response):

        del request

        level, message = self.evaluate_state()

        response.success = (
            level == DiagnosticStatus.OK
        )

        response.message = message

        return response


def main(args=None):

    rclpy.init(args=args)

    node = LidarSupervisorNode()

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
