#!/usr/bin/env python3
"""ROS 2 wrapper around the SCRFD face detector core (Bundle 2).

/camera/color/image_raw (sensor_msgs/Image)
  -> latest-frame buffer (image callback only stores the message)
  -> rate-limited processing timer: cv_bridge -> SCRFDDetector.detect
  -> /humanoid/perception/face_detections (FaceDetectionArray)
  -> optional /humanoid/perception/face_detector/debug_image
  -> /diagnostics (DiagnosticArray)

Observation only: publishes face geometry and confidence. No identity, no
database access, and nothing here may authorize robot motion.
"""

from __future__ import annotations

import signal
import threading
import time
from typing import Optional

from cv_bridge import CvBridge
from diagnostic_msgs.msg import DiagnosticArray, DiagnosticStatus, KeyValue
from humanoid_perception_msgs.msg import FaceDetection as FaceDetectionMsg
from humanoid_perception_msgs.msg import FaceDetectionArray
import rclpy
from rclpy.callback_groups import MutuallyExclusiveCallbackGroup
from rclpy.executors import ExternalShutdownException, MultiThreadedExecutor
from rclpy.node import Node
from rclpy.qos import HistoryPolicy, QoSProfile, ReliabilityPolicy
from sensor_msgs.msg import Image

from humanoid_perception.face_detection_visualizer import draw_face_detections
from humanoid_perception.scrfd_detector import (
    DEFAULT_CONFIDENCE_THRESHOLD,
    DEFAULT_EXECUTION_PROVIDER,
    DEFAULT_INPUT_HEIGHT,
    DEFAULT_INPUT_WIDTH,
    DEFAULT_MINIMUM_FACE_SIZE,
    DEFAULT_NMS_THRESHOLD,
    DetectionResult,
    SCRFDDetector,
    SCRFDError,
)

DEFAULT_MODEL_PATH = (
    '/home/member1/robot_project/offline_packages/models/face_recognition/production/scrfd.onnx')
DIAGNOSTIC_NAME = 'humanoid_perception/face_detector'


def detections_to_msg(header, result: DetectionResult) -> FaceDetectionArray:
    """Convert a core ``DetectionResult`` into a ``FaceDetectionArray``."""
    width, height = result.image_width, result.image_height
    out = FaceDetectionArray()
    out.header = header
    out.image_width = width
    out.image_height = height
    for det in result.detections:
        face = FaceDetectionMsg()
        face.confidence = float(det.confidence)
        face.bbox = [float(v) for v in det.bbox]
        face.bbox_normalized = [float(v) for v in det.normalized_bbox(width, height)]
        face.landmarks = [float(v) for v in det.landmarks.reshape(-1)]
        face.landmarks_normalized = [
            float(v) for v in det.normalized_landmarks(width, height).reshape(-1)]
        out.faces.append(face)
    out.face_count = len(out.faces)
    return out


class FaceDetectorNode(Node):

    def __init__(self) -> None:
        super().__init__('face_detector_node')

        self.camera_topic = self.declare_parameter(
            'camera_topic', '/camera/color/image_raw').value
        self.detections_topic = self.declare_parameter(
            'detections_topic', '/humanoid/perception/face_detections').value
        self.debug_image_topic = self.declare_parameter(
            'debug_image_topic', '/humanoid/perception/face_detector/debug_image').value
        self.model_path = self.declare_parameter('model_path', DEFAULT_MODEL_PATH).value
        self.input_width = int(self.declare_parameter('input_width', DEFAULT_INPUT_WIDTH).value)
        self.input_height = int(
            self.declare_parameter('input_height', DEFAULT_INPUT_HEIGHT).value)
        self.confidence_threshold = float(self.declare_parameter(
            'confidence_threshold', DEFAULT_CONFIDENCE_THRESHOLD).value)
        self.nms_threshold = float(
            self.declare_parameter('nms_threshold', DEFAULT_NMS_THRESHOLD).value)
        self.minimum_face_size = float(self.declare_parameter(
            'minimum_face_size', DEFAULT_MINIMUM_FACE_SIZE).value)
        self.execution_provider = self.declare_parameter(
            'execution_provider', DEFAULT_EXECUTION_PROVIDER).value
        self.intra_op_num_threads = int(
            self.declare_parameter('intra_op_num_threads', 0).value)
        self.publish_debug_image = bool(
            self.declare_parameter('publish_debug_image', False).value)
        self.max_processing_rate_hz = float(
            self.declare_parameter('max_processing_rate_hz', 5.0).value)
        self.camera_qos_best_effort = bool(
            self.declare_parameter('camera_qos_best_effort', False).value)
        self.camera_timeout_sec = float(
            self.declare_parameter('camera_timeout_sec', 3.0).value)
        self.diagnostics_period_sec = float(
            self.declare_parameter('diagnostics_period_sec', 1.0).value)
        self.status_log_period_sec = float(
            self.declare_parameter('status_log_period_sec', 10.0).value)

        if self.max_processing_rate_hz <= 0.0:
            raise ValueError('max_processing_rate_hz must be > 0')

        self.bridge = CvBridge()
        self._lock = threading.Lock()
        self._latest_msg: Optional[Image] = None
        self._last_frame_monotonic: Optional[float] = None

        # Counters / status (read by diagnostics; written under _lock).
        self.frames_received = 0
        self.frames_processed = 0
        self.frames_dropped = 0          # superseded before processing (throttle)
        self.conversion_failures = 0
        self.inference_failures = 0
        self.last_face_count = 0
        self.last_result: Optional[DetectionResult] = None
        self.last_error = ''
        self.last_input_size = ''
        self.model_error = ''
        self._last_status_log = time.monotonic()
        self._processed_times = []

        self.detector: Optional[SCRFDDetector] = None
        try:
            self.detector = SCRFDDetector(
                self.model_path,
                input_width=self.input_width,
                input_height=self.input_height,
                confidence_threshold=self.confidence_threshold,
                nms_threshold=self.nms_threshold,
                minimum_face_size=self.minimum_face_size,
                execution_provider=self.execution_provider,
                intra_op_num_threads=self.intra_op_num_threads,
            )
        except (SCRFDError, ValueError) as exc:
            self.model_error = f'{type(exc).__name__}: {exc}'
            self.get_logger().error(f'SCRFD model load FAILED: {self.model_error}')

        self.detections_pub = self.create_publisher(
            FaceDetectionArray, self.detections_topic, 10)
        self.debug_pub = None
        if self.publish_debug_image:
            self.debug_pub = self.create_publisher(Image, self.debug_image_topic, 1)
        self.diagnostics_pub = self.create_publisher(DiagnosticArray, '/diagnostics', 10)

        camera_qos = QoSProfile(
            history=HistoryPolicy.KEEP_LAST,
            depth=1,
            reliability=(ReliabilityPolicy.BEST_EFFORT if self.camera_qos_best_effort
                         else ReliabilityPolicy.RELIABLE),
        )
        # Image callback and processing run in separate groups so slow
        # inference never blocks frame reception or diagnostics.
        self._rx_group = MutuallyExclusiveCallbackGroup()
        self._work_group = MutuallyExclusiveCallbackGroup()
        self.create_subscription(
            Image, self.camera_topic, self._image_callback, camera_qos,
            callback_group=self._rx_group)
        self.create_timer(
            1.0 / self.max_processing_rate_hz, self._process_latest,
            callback_group=self._work_group)
        self.create_timer(
            self.diagnostics_period_sec, self._publish_diagnostics,
            callback_group=self._rx_group)

        state = 'LOADED' if self.detector else 'NOT LOADED'
        self.get_logger().info(
            f'face_detector_node started: model {state} ({self.model_path}), '
            f'provider={self.detector.execution_provider if self.detector else "n/a"}, '
            f'input={self.input_width}x{self.input_height}, '
            f'conf={self.confidence_threshold}, nms={self.nms_threshold}, '
            f'min_face={self.minimum_face_size}px, rate<={self.max_processing_rate_hz}Hz, '
            f'camera={self.camera_topic}, out={self.detections_topic}, '
            f'debug_image={"on" if self.publish_debug_image else "off"}')

    # ------------------------------------------------------------------
    # Callbacks
    # ------------------------------------------------------------------

    def _image_callback(self, msg: Image) -> None:
        with self._lock:
            if self._latest_msg is not None:
                self.frames_dropped += 1
            self._latest_msg = msg
            self.frames_received += 1
            self._last_frame_monotonic = time.monotonic()

    def _process_latest(self) -> None:
        with self._lock:
            msg, self._latest_msg = self._latest_msg, None
        if msg is None or self.detector is None:
            return

        try:
            frame = self.bridge.imgmsg_to_cv2(msg, desired_encoding='bgr8')
        except Exception as exc:  # cv_bridge raises several exception types
            self._record_failure('conversion', f'cv_bridge ({msg.encoding}): {exc}')
            return

        try:
            result = self.detector.detect(frame)
        except Exception as exc:  # never let one bad frame kill the node
            self._record_failure('inference', f'{type(exc).__name__}: {exc}')
            return

        self.detections_pub.publish(detections_to_msg(msg.header, result))

        now = time.monotonic()
        with self._lock:
            self.frames_processed += 1
            self.last_result = result
            self.last_face_count = len(result.detections)
            self.last_input_size = f'{result.image_width}x{result.image_height}'
            self.last_error = ''
            self._processed_times = [t for t in self._processed_times if now - t < 5.0] + [now]

        if self.debug_pub is not None and self.debug_pub.get_subscription_count() > 0:
            self._publish_debug(msg, frame, result)

        if now - self._last_status_log >= self.status_log_period_sec:
            self._last_status_log = now
            self.get_logger().info(
                f'frames rx={self.frames_received} processed={self.frames_processed} '
                f'dropped={self.frames_dropped} faces={self.last_face_count} '
                f'total={result.timing.total_ms:.1f}ms '
                f'(inference {result.timing.inference_ms:.1f}ms) '
                f'input={self.last_input_size}')

    def _record_failure(self, kind: str, message: str) -> None:
        with self._lock:
            if kind == 'conversion':
                self.conversion_failures += 1
            else:
                self.inference_failures += 1
            self.last_error = f'{kind}: {message}'
        self.get_logger().error(
            f'face detection {kind} failure: {message}', throttle_duration_sec=5.0)

    def _publish_debug(self, msg: Image, frame, result: DetectionResult) -> None:
        try:
            annotated = draw_face_detections(
                frame, result.detections,
                status_text=(f'faces={len(result.detections)} '
                             f'{result.timing.total_ms:.0f}ms'))
            out = self.bridge.cv2_to_imgmsg(annotated, encoding='bgr8')
            out.header = msg.header
            self.debug_pub.publish(out)
        except Exception as exc:
            self.get_logger().warning(
                f'debug image publish failed: {exc}', throttle_duration_sec=5.0)

    # ------------------------------------------------------------------
    # Diagnostics
    # ------------------------------------------------------------------

    def _publish_diagnostics(self) -> None:
        now = time.monotonic()
        with self._lock:
            last_frame = self._last_frame_monotonic
            result = self.last_result
            rate = len([t for t in self._processed_times if now - t < 5.0]) / 5.0
            values = {
                'model_loaded': str(self.detector is not None),
                'model_path': self.model_path,
                'execution_provider': (
                    self.detector.execution_provider if self.detector else 'n/a'),
                'detector_input_size': f'{self.input_width}x{self.input_height}',
                'camera_topic': self.camera_topic,
                'input_image_size': self.last_input_size or 'n/a',
                'frames_received': str(self.frames_received),
                'frames_processed': str(self.frames_processed),
                'frames_dropped_by_throttle': str(self.frames_dropped),
                'conversion_failures': str(self.conversion_failures),
                'inference_failures': str(self.inference_failures),
                'current_face_count': str(self.last_face_count),
                'max_processing_rate_hz': f'{self.max_processing_rate_hz:.2f}',
                'measured_processing_rate_hz': f'{rate:.2f}',
                'last_total_latency_ms': f'{result.timing.total_ms:.1f}' if result else 'n/a',
                'last_inference_latency_ms': (
                    f'{result.timing.inference_ms:.1f}' if result else 'n/a'),
                'seconds_since_last_frame': (
                    f'{now - last_frame:.2f}' if last_frame is not None else 'never'),
                'last_error': self.last_error or 'none',
            }
            last_error = self.last_error

        status = DiagnosticStatus()
        status.name = DIAGNOSTIC_NAME
        status.hardware_id = 'scrfd'
        if self.detector is None:
            status.level = DiagnosticStatus.ERROR
            status.message = f'model not loaded: {self.model_error}'
        elif last_frame is None:
            status.level = DiagnosticStatus.WARN
            status.message = f'no frames received on {self.camera_topic}'
        elif now - last_frame > self.camera_timeout_sec:
            status.level = DiagnosticStatus.WARN
            status.message = f'camera stale ({now - last_frame:.1f}s since last frame)'
        elif last_error:
            status.level = DiagnosticStatus.WARN
            status.message = f'last frame failed: {last_error}'
        else:
            status.level = DiagnosticStatus.OK
            status.message = f'OK: {values["current_face_count"]} face(s)'
        status.values = [KeyValue(key=k, value=v) for k, v in values.items()]

        array = DiagnosticArray()
        array.header.stamp = self.get_clock().now().to_msg()
        array.status = [status]
        self.diagnostics_pub.publish(array)


def main(args=None) -> None:
    rclpy.init(args=args)
    node = FaceDetectorNode()
    executor = MultiThreadedExecutor(num_threads=2)
    executor.add_node(node)
    try:
        executor.spin()
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        # Ctrl+C and `ros2 launch` both deliver SIGINT; a second one must not
        # interrupt cleanup half way.
        signal.signal(signal.SIGINT, signal.SIG_IGN)
        # Bounded: after SIGINT invalidates the context an in-flight callback
        # may never report completion, and an unbounded wait hangs shutdown.
        executor.shutdown(timeout_sec=2.0)
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == '__main__':
    main()
