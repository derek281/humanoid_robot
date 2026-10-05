#!/usr/bin/env python3

import json
import time
from typing import Any, Dict, List

import cv2
import numpy as np
import rclpy

from cv_bridge import CvBridge
from rclpy.node import Node
from sensor_msgs.msg import Image
from std_msgs.msg import String


class FaceDetectorNode(Node):

    def __init__(self):
        super().__init__('face_detector_node')

        # ------------------------------------------------------------
        # Parameters
        # ------------------------------------------------------------

        self.declare_parameter(
            'camera_topic',
            '/camera/color/image_raw'
        )

        self.declare_parameter(
            'faces_topic',
            '/humanoid/perception/faces'
        )

        self.declare_parameter(
            'debug_image_topic',
            '/humanoid/perception/face_detection/image'
        )

        self.declare_parameter(
            'model_root',
            ''
        )

        self.declare_parameter(
            'model_name',
            'buffalo_l'
        )

        self.declare_parameter(
            'det_size',
            640
        )

        self.declare_parameter(
            'detection_threshold',
            0.50
        )

        self.declare_parameter(
            'publish_debug_image',
            True
        )

        self.declare_parameter(
            'process_every_n_frames',
            1
        )

        # ------------------------------------------------------------
        # Read parameters
        # ------------------------------------------------------------

        self.camera_topic = (
            self.get_parameter('camera_topic')
            .get_parameter_value()
            .string_value
        )

        self.faces_topic = (
            self.get_parameter('faces_topic')
            .get_parameter_value()
            .string_value
        )

        self.debug_image_topic = (
            self.get_parameter('debug_image_topic')
            .get_parameter_value()
            .string_value
        )

        self.model_root = (
            self.get_parameter('model_root')
            .get_parameter_value()
            .string_value
        )

        self.model_name = (
            self.get_parameter('model_name')
            .get_parameter_value()
            .string_value
        )

        self.det_size = (
            self.get_parameter('det_size')
            .get_parameter_value()
            .integer_value
        )

        self.detection_threshold = (
            self.get_parameter('detection_threshold')
            .get_parameter_value()
            .double_value
        )

        self.publish_debug_image = (
            self.get_parameter('publish_debug_image')
            .get_parameter_value()
            .bool_value
        )

        self.process_every_n_frames = max(
            1,
            self.get_parameter('process_every_n_frames')
            .get_parameter_value()
            .integer_value
        )

        # ------------------------------------------------------------
        # Runtime state
        # ------------------------------------------------------------

        self.bridge = CvBridge()

        self.frame_count = 0
        self.processed_frame_count = 0

        self.last_log_time = time.monotonic()

        self.face_app = None

        # ------------------------------------------------------------
        # Initialize detector
        # ------------------------------------------------------------

        self._initialize_detector()

        # ------------------------------------------------------------
        # Publishers
        # ------------------------------------------------------------

        self.faces_publisher = self.create_publisher(
            String,
            self.faces_topic,
            10
        )

        self.debug_image_publisher = self.create_publisher(
            Image,
            self.debug_image_topic,
            10
        )

        # ------------------------------------------------------------
        # Subscriber
        # ------------------------------------------------------------

        self.image_subscription = self.create_subscription(
            Image,
            self.camera_topic,
            self._image_callback,
            10
        )

        self.get_logger().info(
            '============================================================'
        )

        self.get_logger().info(
            'HUMANOID FACE DETECTOR NODE STARTED'
        )

        self.get_logger().info(
            f'camera_topic={self.camera_topic}'
        )

        self.get_logger().info(
            f'faces_topic={self.faces_topic}'
        )

        self.get_logger().info(
            f'debug_image_topic={self.debug_image_topic}'
        )

        self.get_logger().info(
            f'model_name={self.model_name}'
        )

        self.get_logger().info(
            f'model_root={self.model_root or "DEFAULT"}'
        )

        self.get_logger().info(
            f'det_size={self.det_size}'
        )

        self.get_logger().info(
            f'detection_threshold={self.detection_threshold}'
        )

        self.get_logger().info(
            f'process_every_n_frames={self.process_every_n_frames}'
        )

        self.get_logger().info(
            '============================================================'
        )

    # ================================================================
    # Detector initialization
    # ================================================================

    def _initialize_detector(self):

        try:
            import insightface
            from insightface.app import FaceAnalysis

            self.get_logger().info(
                'InsightFace import PASS'
            )

            kwargs = {
                'name': self.model_name,
                'providers': [
                    'CPUExecutionProvider'
                ],
            }

            if self.model_root:
                kwargs['root'] = self.model_root

            self.get_logger().info(
                'Creating InsightFace FaceAnalysis...'
            )

            self.face_app = FaceAnalysis(
                **kwargs
            )

            self.face_app.prepare(
                ctx_id=-1,
                det_size=(
                    self.det_size,
                    self.det_size,
                )
            )

            self.get_logger().info(
                'SCRFD detector initialization PASS'
            )

        except Exception as exc:

            self.get_logger().error(
                'SCRFD detector initialization FAIL: '
                f'{type(exc).__name__}: {exc}'
            )

            self.face_app = None

    # ================================================================
    # Image callback
    # ================================================================

    def _image_callback(
        self,
        msg: Image
    ):

        self.frame_count += 1

        if (
            self.frame_count
            % self.process_every_n_frames
            != 0
        ):
            return

        if self.face_app is None:

            self.get_logger().error(
                'Detector is unavailable.'
            )

            return

        try:

            frame = self.bridge.imgmsg_to_cv2(
                msg,
                desired_encoding='bgr8'
            )

        except Exception as exc:

            self.get_logger().error(
                'cv_bridge conversion failed: '
                f'{type(exc).__name__}: {exc}'
            )

            return

        if frame is None:

            self.get_logger().warning(
                'Received empty image frame.'
            )

            return

        start_time = time.perf_counter()

        try:

            detected_faces = self.face_app.get(
                frame
            )

        except Exception as exc:

            self.get_logger().error(
                'Face detection inference failed: '
                f'{type(exc).__name__}: {exc}'
            )

            return

        inference_ms = (
            time.perf_counter() - start_time
        ) * 1000.0

        self.processed_frame_count += 1

        detections = self._convert_faces(
            detected_faces,
            frame.shape
        )

        self._publish_detections(
            msg,
            detections,
            inference_ms,
            frame.shape
        )

        if self.publish_debug_image:

            self._publish_debug_image(
                msg,
                frame,
                detections
            )

        self._log_runtime_status(
            detections,
            inference_ms
        )

    # ================================================================
    # Convert InsightFace output
    # ================================================================

    def _convert_faces(
        self,
        faces,
        frame_shape
    ) -> List[Dict[str, Any]]:

        frame_height = int(
            frame_shape[0]
        )

        frame_width = int(
            frame_shape[1]
        )

        output = []

        for face_index, face in enumerate(
            faces
        ):

            score = float(
                getattr(
                    face,
                    'det_score',
                    0.0
                )
            )

            if (
                score
                < self.detection_threshold
            ):
                continue

            bbox = np.asarray(
                face.bbox,
                dtype=np.float32
            )

            if bbox.size != 4:
                continue

            x1 = float(
                np.clip(
                    bbox[0],
                    0,
                    frame_width - 1
                )
            )

            y1 = float(
                np.clip(
                    bbox[1],
                    0,
                    frame_height - 1
                )
            )

            x2 = float(
                np.clip(
                    bbox[2],
                    0,
                    frame_width - 1
                )
            )

            y2 = float(
                np.clip(
                    bbox[3],
                    0,
                    frame_height - 1
                )
            )

            landmarks = []

            kps = getattr(
                face,
                'kps',
                None
            )

            if kps is not None:

                for point in kps:

                    landmarks.append({
                        'x': float(point[0]),
                        'y': float(point[1]),
                    })

            detection = {

                'detection_index':
                    len(output),

                'bbox': {
                    'x1': x1,
                    'y1': y1,
                    'x2': x2,
                    'y2': y2,

                    'width':
                        max(
                            0.0,
                            x2 - x1
                        ),

                    'height':
                        max(
                            0.0,
                            y2 - y1
                        ),
                },

                'center': {
                    'x':
                        (x1 + x2)
                        / 2.0,

                    'y':
                        (y1 + y2)
                        / 2.0,
                },

                'score': score,

                'landmarks':
                    landmarks,
            }

            output.append(
                detection
            )

        return output

    # ================================================================
    # Publish detection JSON
    # ================================================================

    def _publish_detections(
        self,
        image_msg,
        detections,
        inference_ms,
        frame_shape
    ):

        payload = {

            'schema': 1,

            'source': {
                'node':
                    self.get_name(),

                'camera_topic':
                    self.camera_topic,
            },

            'header': {
                'stamp': {
                    'sec':
                        int(
                            image_msg
                            .header
                            .stamp
                            .sec
                        ),

                    'nanosec':
                        int(
                            image_msg
                            .header
                            .stamp
                            .nanosec
                        ),
                },

                'frame_id':
                    image_msg
                    .header
                    .frame_id,
            },

            'image': {
                'width':
                    int(
                        frame_shape[1]
                    ),

                'height':
                    int(
                        frame_shape[0]
                    ),
            },

            'detector': {
                'model_name':
                    self.model_name,

                'det_size':
                    self.det_size,

                'threshold':
                    self.detection_threshold,

                'inference_ms':
                    round(
                        inference_ms,
                        3
                    ),
            },

            'face_count':
                len(detections),

            'faces':
                detections,
        }

        msg = String()

        msg.data = json.dumps(
            payload,
            separators=(',', ':')
        )

        self.faces_publisher.publish(
            msg
        )

    # ================================================================
    # Debug image
    # ================================================================

    def _publish_debug_image(
        self,
        source_msg,
        frame,
        detections
    ):

        debug_frame = frame.copy()

        for detection in detections:

            bbox = detection['bbox']

            x1 = int(
                round(
                    bbox['x1']
                )
            )

            y1 = int(
                round(
                    bbox['y1']
                )
            )

            x2 = int(
                round(
                    bbox['x2']
                )
            )

            y2 = int(
                round(
                    bbox['y2']
                )
            )

            score = detection[
                'score'
            ]

            cv2.rectangle(
                debug_frame,
                (x1, y1),
                (x2, y2),
                (0, 255, 0),
                2
            )

            cv2.putText(
                debug_frame,
                f'face {score:.2f}',
                (
                    x1,
                    max(
                        20,
                        y1 - 10
                    )
                ),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.6,
                (0, 255, 0),
                2,
                cv2.LINE_AA
            )

            for point in detection[
                'landmarks'
            ]:

                px = int(
                    round(
                        point['x']
                    )
                )

                py = int(
                    round(
                        point['y']
                    )
                )

                cv2.circle(
                    debug_frame,
                    (px, py),
                    3,
                    (0, 0, 255),
                    -1
                )

        try:

            output_msg = (
                self.bridge.cv2_to_imgmsg(
                    debug_frame,
                    encoding='bgr8'
                )
            )

            output_msg.header = (
                source_msg.header
            )

            self.debug_image_publisher.publish(
                output_msg
            )

        except Exception as exc:

            self.get_logger().warning(
                'Debug image publication failed: '
                f'{type(exc).__name__}: {exc}'
            )

    # ================================================================
    # Runtime diagnostics
    # ================================================================

    def _log_runtime_status(
        self,
        detections,
        inference_ms
    ):

        now = time.monotonic()

        if (
            now
            - self.last_log_time
            < 5.0
        ):
            return

        self.last_log_time = now

        self.get_logger().info(
            'Face detector running: '
            f'frames={self.frame_count}, '
            f'processed={self.processed_frame_count}, '
            f'faces={len(detections)}, '
            f'inference={inference_ms:.1f} ms'
        )


def main(args=None):

    rclpy.init(
        args=args
    )

    node = FaceDetectorNode()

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
