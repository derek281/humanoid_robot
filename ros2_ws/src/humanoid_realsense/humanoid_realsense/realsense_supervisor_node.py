#!/usr/bin/env python3
"""Layer 02-03 RealSense runtime supervisor.

The Intel/RealSense upstream realsense2_camera node remains the hardware driver.
This node adds project-owned, backend-neutral runtime validation without copying
or republishing image data.
"""

from collections import deque
from dataclasses import dataclass, field
import math
import time
from typing import Deque, Dict, Optional, Sequence, Tuple

import rclpy
from diagnostic_msgs.msg import DiagnosticArray, DiagnosticStatus, KeyValue
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import CameraInfo, Image, Imu, PointCloud2
from std_srvs.srv import Empty, Trigger


@dataclass
class StreamTracker:
    name: str
    expected_rate_hz: float = 0.0
    expected_encoding: str = ''
    expected_size: Tuple[int, int] = (0, 0)
    required: bool = True
    arrivals: Deque[float] = field(default_factory=lambda: deque(maxlen=600))
    last_arrival_monotonic: Optional[float] = None
    last_stamp_ns: Optional[int] = None
    stamp_regressions: int = 0
    zero_stamps: int = 0
    messages: int = 0
    encoding: str = ''
    width: int = 0
    height: int = 0
    frame_id: str = ''
    semantic_error: str = ''

    def record_header(self, header, arrival_monotonic: float) -> None:
        self.messages += 1
        self.last_arrival_monotonic = arrival_monotonic
        self.arrivals.append(arrival_monotonic)
        self.frame_id = header.frame_id
        stamp_ns = int(header.stamp.sec) * 1_000_000_000 + int(header.stamp.nanosec)
        if stamp_ns == 0:
            self.zero_stamps += 1
        if self.last_stamp_ns is not None and stamp_ns < self.last_stamp_ns:
            self.stamp_regressions += 1
        self.last_stamp_ns = stamp_ns

    def rate_hz(self, window_sec: float) -> float:
        if len(self.arrivals) < 2:
            return 0.0
        newest = self.arrivals[-1]
        while len(self.arrivals) > 2 and newest - self.arrivals[0] > window_sec:
            self.arrivals.popleft()
        dt = self.arrivals[-1] - self.arrivals[0]
        if dt <= 0.0:
            return 0.0
        return float(len(self.arrivals) - 1) / dt

    def age_sec(self, now_monotonic: float) -> float:
        if self.last_arrival_monotonic is None:
            return math.inf
        return max(0.0, now_monotonic - self.last_arrival_monotonic)


class RealsenseSupervisor(Node):
    def __init__(self) -> None:
        super().__init__('realsense_supervisor_node')

        # Topic contract
        self.declare_parameter('color_topic', '/camera/color/image_raw')
        self.declare_parameter('color_info_topic', '/camera/color/camera_info')
        self.declare_parameter('depth_topic', '/camera/depth/image_raw')
        self.declare_parameter('depth_info_topic', '/camera/depth/camera_info')
        self.declare_parameter('aligned_depth_topic', '/camera/aligned_depth_to_color/image_raw')
        self.declare_parameter('aligned_depth_info_topic', '/camera/aligned_depth_to_color/camera_info')
        self.declare_parameter('pointcloud_topic', '/camera/depth/points')
        self.declare_parameter('imu_topic', '/camera/imu')

        # Expected operating profile
        self.declare_parameter('expected_color_width', 1280)
        self.declare_parameter('expected_color_height', 720)
        self.declare_parameter('expected_color_rate_hz', 30.0)
        self.declare_parameter('expected_color_encoding', 'rgb8')
        self.declare_parameter('expected_depth_width', 848)
        self.declare_parameter('expected_depth_height', 480)
        self.declare_parameter('expected_depth_rate_hz', 30.0)
        self.declare_parameter('expected_depth_encoding', '16UC1')

        # Health policy
        self.declare_parameter('require_aligned_depth', True)
        self.declare_parameter('require_pointcloud', False)
        self.declare_parameter('require_imu', False)
        self.declare_parameter('freshness_timeout_sec', 0.50)
        self.declare_parameter('startup_grace_sec', 8.0)
        self.declare_parameter('rate_window_sec', 5.0)
        self.declare_parameter('minimum_rate_fraction', 0.70)
        self.declare_parameter('diagnostic_period_sec', 1.0)
        self.declare_parameter('upstream_hw_reset_service', '/camera/hw_reset')

        self.start_monotonic = time.monotonic()
        self.freshness_timeout_sec = float(self.get_parameter('freshness_timeout_sec').value)
        self.startup_grace_sec = float(self.get_parameter('startup_grace_sec').value)
        self.rate_window_sec = float(self.get_parameter('rate_window_sec').value)
        self.minimum_rate_fraction = float(self.get_parameter('minimum_rate_fraction').value)

        cw = int(self.get_parameter('expected_color_width').value)
        ch = int(self.get_parameter('expected_color_height').value)
        dw = int(self.get_parameter('expected_depth_width').value)
        dh = int(self.get_parameter('expected_depth_height').value)

        self.trackers: Dict[str, StreamTracker] = {
            'color': StreamTracker(
                'color',
                float(self.get_parameter('expected_color_rate_hz').value),
                str(self.get_parameter('expected_color_encoding').value),
                (cw, ch),
                True,
            ),
            'color_info': StreamTracker('color_info', 0.0, '', (cw, ch), True),
            'depth': StreamTracker(
                'depth',
                float(self.get_parameter('expected_depth_rate_hz').value),
                str(self.get_parameter('expected_depth_encoding').value),
                (dw, dh),
                True,
            ),
            'depth_info': StreamTracker('depth_info', 0.0, '', (dw, dh), True),
            'aligned_depth': StreamTracker(
                'aligned_depth',
                float(self.get_parameter('expected_depth_rate_hz').value),
                str(self.get_parameter('expected_depth_encoding').value),
                (cw, ch),
                bool(self.get_parameter('require_aligned_depth').value),
            ),
            'aligned_depth_info': StreamTracker(
                'aligned_depth_info',
                0.0,
                '',
                (cw, ch),
                bool(self.get_parameter('require_aligned_depth').value),
            ),
            'pointcloud': StreamTracker(
                'pointcloud',
                0.0,
                '',
                (0, 0),
                bool(self.get_parameter('require_pointcloud').value),
            ),
            'imu': StreamTracker(
                'imu',
                0.0,
                '',
                (0, 0),
                bool(self.get_parameter('require_imu').value),
            ),
        }

        self.create_subscription(
            Image,
            str(self.get_parameter('color_topic').value),
            lambda msg: self._image_cb('color', msg),
            qos_profile_sensor_data,
        )
        self.create_subscription(
            CameraInfo,
            str(self.get_parameter('color_info_topic').value),
            lambda msg: self._camera_info_cb('color_info', msg),
            qos_profile_sensor_data,
        )
        self.create_subscription(
            Image,
            str(self.get_parameter('depth_topic').value),
            lambda msg: self._image_cb('depth', msg),
            qos_profile_sensor_data,
        )
        self.create_subscription(
            CameraInfo,
            str(self.get_parameter('depth_info_topic').value),
            lambda msg: self._camera_info_cb('depth_info', msg),
            qos_profile_sensor_data,
        )
        self.create_subscription(
            Image,
            str(self.get_parameter('aligned_depth_topic').value),
            lambda msg: self._image_cb('aligned_depth', msg),
            qos_profile_sensor_data,
        )
        self.create_subscription(
            CameraInfo,
            str(self.get_parameter('aligned_depth_info_topic').value),
            lambda msg: self._camera_info_cb('aligned_depth_info', msg),
            qos_profile_sensor_data,
        )
        self.create_subscription(
            PointCloud2,
            str(self.get_parameter('pointcloud_topic').value),
            self._pointcloud_cb,
            qos_profile_sensor_data,
        )
        self.create_subscription(
            Imu,
            str(self.get_parameter('imu_topic').value),
            self._imu_cb,
            qos_profile_sensor_data,
        )

        self.diagnostics_pub = self.create_publisher(DiagnosticArray, '/diagnostics', 10)
        self.status_srv = self.create_service(Trigger, '/realsense/get_status', self._get_status_srv)
        self.reset_srv = self.create_service(Trigger, '/realsense/hw_reset', self._reset_srv)
        self.hw_reset_client = self.create_client(
            Empty, str(self.get_parameter('upstream_hw_reset_service').value)
        )

        period = max(0.2, float(self.get_parameter('diagnostic_period_sec').value))
        self.create_timer(period, self._publish_diagnostics)
        self.get_logger().info(
            'Layer 02-03 RealSense supervisor started; image data is monitored, not republished.'
        )

    def _image_cb(self, key: str, msg: Image) -> None:
        tracker = self.trackers[key]
        tracker.record_header(msg.header, time.monotonic())
        tracker.encoding = msg.encoding
        tracker.width = int(msg.width)
        tracker.height = int(msg.height)
        tracker.semantic_error = ''
        if msg.step <= 0 or len(msg.data) == 0:
            tracker.semantic_error = 'image payload is empty'

    def _camera_info_cb(self, key: str, msg: CameraInfo) -> None:
        tracker = self.trackers[key]
        tracker.record_header(msg.header, time.monotonic())
        tracker.width = int(msg.width)
        tracker.height = int(msg.height)
        tracker.semantic_error = ''
        focal_values: Sequence[float] = (msg.k[0], msg.k[4], msg.p[0], msg.p[5])
        if not all(math.isfinite(v) and v > 0.0 for v in focal_values):
            tracker.semantic_error = 'CameraInfo focal/projection values are invalid'
        elif not all(math.isfinite(v) for v in list(msg.k) + list(msg.p) + list(msg.d)):
            tracker.semantic_error = 'CameraInfo contains non-finite calibration values'

    def _pointcloud_cb(self, msg: PointCloud2) -> None:
        tracker = self.trackers['pointcloud']
        tracker.record_header(msg.header, time.monotonic())
        tracker.width = int(msg.width)
        tracker.height = int(msg.height)
        tracker.semantic_error = (
            '' if msg.point_step > 0 and len(msg.data) > 0 else 'invalid or empty PointCloud2 payload'
        )

    def _imu_cb(self, msg: Imu) -> None:
        tracker = self.trackers['imu']
        tracker.record_header(msg.header, time.monotonic())
        tracker.semantic_error = ''
        values = (
            msg.angular_velocity.x,
            msg.angular_velocity.y,
            msg.angular_velocity.z,
            msg.linear_acceleration.x,
            msg.linear_acceleration.y,
            msg.linear_acceleration.z,
        )
        if not all(math.isfinite(v) for v in values):
            tracker.semantic_error = 'IMU contains non-finite motion data'

    @staticmethod
    def _kv(key: str, value) -> KeyValue:
        kv = KeyValue()
        kv.key = key
        kv.value = str(value)
        return kv

    def _evaluate_tracker(self, tracker: StreamTracker, now_monotonic: float) -> DiagnosticStatus:
        status = DiagnosticStatus()
        status.name = f'layer02-03/realsense/{tracker.name}'
        status.hardware_id = 'realsense'

        age = tracker.age_sec(now_monotonic)
        rate = tracker.rate_hz(self.rate_window_sec)
        in_grace = (now_monotonic - self.start_monotonic) < self.startup_grace_sec

        problems = []
        warnings = []

        if tracker.required:
            if tracker.messages == 0:
                problems.append('no messages received')
            elif age > self.freshness_timeout_sec:
                problems.append(f'stale for {age:.3f}s')

        if tracker.messages > 0:
            if tracker.zero_stamps > 0:
                problems.append(f'zero ROS header stamps observed: {tracker.zero_stamps}')
            if tracker.stamp_regressions > 0:
                problems.append(f'non-monotonic stamps observed: {tracker.stamp_regressions}')
            if tracker.semantic_error:
                problems.append(tracker.semantic_error)

            if tracker.expected_encoding and tracker.encoding:
                if tracker.encoding.lower() != tracker.expected_encoding.lower():
                    problems.append(
                        f'encoding {tracker.encoding} != expected {tracker.expected_encoding}'
                    )

            ew, eh = tracker.expected_size
            if ew > 0 and eh > 0 and tracker.width > 0 and tracker.height > 0:
                if (tracker.width, tracker.height) != (ew, eh):
                    problems.append(
                        f'size {tracker.width}x{tracker.height} != expected {ew}x{eh}'
                    )

            if tracker.expected_rate_hz > 0.0 and len(tracker.arrivals) >= 4:
                minimum_rate = tracker.expected_rate_hz * self.minimum_rate_fraction
                if rate < minimum_rate:
                    warnings.append(
                        f'rate {rate:.2f}Hz below {minimum_rate:.2f}Hz '
                        f'({self.minimum_rate_fraction:.0%} of expected)'
                    )

        if problems and not in_grace:
            status.level = DiagnosticStatus.ERROR
            status.message = '; '.join(problems)
        elif problems and in_grace:
            status.level = DiagnosticStatus.WARN
            status.message = 'startup grace: ' + '; '.join(problems)
        elif warnings:
            status.level = DiagnosticStatus.WARN
            status.message = '; '.join(warnings)
        elif not tracker.required and tracker.messages == 0:
            status.level = DiagnosticStatus.OK
            status.message = 'optional / not active'
        else:
            status.level = DiagnosticStatus.OK
            status.message = 'OK'

        status.values = [
            self._kv('required', tracker.required),
            self._kv('messages', tracker.messages),
            self._kv('age_sec', 'inf' if math.isinf(age) else f'{age:.3f}'),
            self._kv('rate_hz', f'{rate:.3f}'),
            self._kv('expected_rate_hz', tracker.expected_rate_hz),
            self._kv('encoding', tracker.encoding),
            self._kv('width', tracker.width),
            self._kv('height', tracker.height),
            self._kv('frame_id', tracker.frame_id),
            self._kv('zero_stamps', tracker.zero_stamps),
            self._kv('stamp_regressions', tracker.stamp_regressions),
        ]
        return status

    def _build_diagnostics(self) -> DiagnosticArray:
        now_monotonic = time.monotonic()
        msg = DiagnosticArray()
        msg.header.stamp = self.get_clock().now().to_msg()
        statuses = [self._evaluate_tracker(t, now_monotonic) for t in self.trackers.values()]

        required_statuses = [
            s for s, tracker in zip(statuses, self.trackers.values()) if tracker.required
        ]
        summary = DiagnosticStatus()
        summary.name = 'layer02-03/realsense/summary'
        summary.hardware_id = 'realsense'
        worst = max((s.level for s in required_statuses), default=DiagnosticStatus.OK)
        summary.level = worst
        if worst == DiagnosticStatus.ERROR:
            summary.message = 'ERROR: one or more required RealSense interfaces are unhealthy'
        elif worst == DiagnosticStatus.WARN:
            summary.message = 'WARN: RealSense interface degraded or starting'
        else:
            summary.message = 'OK: required RealSense interfaces healthy'
        summary.values = [
            self._kv('required_streams', sum(1 for t in self.trackers.values() if t.required)),
            self._kv('startup_grace_sec', self.startup_grace_sec),
            self._kv('freshness_timeout_sec', self.freshness_timeout_sec),
        ]

        msg.status = [summary] + statuses
        return msg

    def _publish_diagnostics(self) -> None:
        self.diagnostics_pub.publish(self._build_diagnostics())

    def _get_status_srv(self, _request: Trigger.Request, response: Trigger.Response) -> Trigger.Response:
        diagnostics = self._build_diagnostics()
        summary = diagnostics.status[0]
        response.success = summary.level == DiagnosticStatus.OK
        response.message = summary.message
        return response

    def _reset_srv(self, _request: Trigger.Request, response: Trigger.Response) -> Trigger.Response:
        if not self.hw_reset_client.service_is_ready():
            self.hw_reset_client.wait_for_service(timeout_sec=0.25)
        if not self.hw_reset_client.service_is_ready():
            response.success = False
            response.message = 'upstream RealSense hw_reset service is not available'
            return response

        self.hw_reset_client.call_async(Empty.Request())
        response.success = True
        response.message = 'RealSense hardware reset request sent; streams will temporarily stop'
        return response


def main(args=None) -> None:
    rclpy.init(args=args)
    node = RealsenseSupervisor()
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
