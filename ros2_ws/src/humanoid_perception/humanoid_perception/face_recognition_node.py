#!/usr/bin/env python3
"""ROS 2 face observation layer (Bundles 3-8), thin wrapper over the pipeline.

Inputs
  /humanoid/perception/face_detections   FaceDetectionArray (Bundle 2 detector)
  /camera/color/image_raw                sensor_msgs/Image (paired by exact stamp)

Outputs
  /humanoid/perception/face_observations FaceObservationArray (source header kept)
  /humanoid/perception/face_readiness    FaceReadiness (periodic + on change)
  /humanoid/perception/face/debug_image  optional annotated image
  /diagnostics                           DiagnosticArray

Services (explicit enrollment/administration only)
  /humanoid/perception/face_identity/create_person
  /humanoid/perception/face_identity/enroll_face
  /humanoid/perception/face_identity/set_person_enabled
  /humanoid/perception/face_identity/revoke_embedding
  /humanoid/perception/face_identity/get_database_info

All identity logic lives in ``FaceObservationPipeline``. Embeddings never
leave this process. Observation/context only: this node publishes nothing
that authorizes robot motion and subscribes to no motion/safety topics.
"""

from __future__ import annotations

from collections import OrderedDict
import json
import math
import signal
import threading
from typing import Optional

from builtin_interfaces.msg import Time as TimeMsg
from cv_bridge import CvBridge
from diagnostic_msgs.msg import DiagnosticArray, DiagnosticStatus, KeyValue
from humanoid_perception_msgs.msg import (
    FaceDetectionArray, FaceObservation, FaceObservationArray, FaceReadiness)
from humanoid_perception_msgs.srv import (
    CreateFacePerson, EnrollFace, GetFaceDatabaseInfo, RevokeFaceEmbedding,
    SetFacePersonEnabled)
import numpy as np
import rclpy
from rclpy.callback_groups import MutuallyExclusiveCallbackGroup
from rclpy.executors import ExternalShutdownException, MultiThreadedExecutor
from rclpy.node import Node
from rclpy.qos import HistoryPolicy, QoSProfile, ReliabilityPolicy
from sensor_msgs.msg import Image

from humanoid_perception.arcface_embedder import ArcFaceEmbedder
from humanoid_perception.face_detection_visualizer import draw_face_observations
from humanoid_perception.face_enrollment_service import FaceEnrollmentService
from humanoid_perception.face_identity_db import (
    DEFAULT_DATABASE_PATH, FaceDatabaseError, FaceIdentityDB)
from humanoid_perception.face_identity_integrity import IntegrityConfig
from humanoid_perception.face_matcher import FaceMatcher
from humanoid_perception.face_observation_pipeline import (
    DetectionInput, FaceObservationPipeline, FrameResult, PipelineConfig)
from humanoid_perception.face_quality import ENROLLMENT_QUALITY, RECOGNITION_QUALITY
from humanoid_perception.face_readiness import (
    DatabaseHealthMonitor, ModelIntegrityMonitor, ReadinessStatus)
from humanoid_perception.face_recognition_policy import RecognitionPolicy
from humanoid_perception.face_tracker import TrackerConfig
from humanoid_perception.identity_stabilizer import StabilizerConfig
from humanoid_perception.onnx_session import ModelLoadError

DEFAULT_ARCFACE_PATH = (
    '/home/member1/robot_project/offline_packages/models/face_recognition/production/'
    'arcface.onnx')
SERVICE_PREFIX = '/humanoid/perception/face_identity'
DIAGNOSTIC_NAME = 'humanoid_perception/face_recognition'


def _stamp_key(stamp) -> tuple:
    return (int(stamp.sec), int(stamp.nanosec))


def _stamp_seconds(stamp) -> float:
    return float(stamp.sec) + float(stamp.nanosec) * 1e-9


def _time_msg(seconds: float) -> TimeMsg:
    sec = int(math.floor(seconds))
    return TimeMsg(sec=sec, nanosec=int(round((seconds - sec) * 1e9)) % 1_000_000_000)


class FaceRecognitionNode(Node):

    def __init__(self) -> None:
        super().__init__('face_recognition_node')
        p = self._declare_parameters()

        self.bridge = CvBridge()
        self._image_lock = threading.Lock()
        self._images: 'OrderedDict[tuple, Image]' = OrderedDict()
        self.frames_processed = 0
        self.frames_without_image = 0
        self.processing_failures = 0
        self.last_error = ''
        self._last_state: Optional[str] = None
        self._state_lock = threading.Lock()
        self._last_frame: Optional[FrameResult] = None

        # --- models / database / pipeline --------------------------------
        model_error = ''
        embedder = None
        try:
            embedder = ArcFaceEmbedder(
                p['arcface_model_path'], p['execution_provider'], p['intra_op_num_threads'],
                expected_sha256=p['expected_arcface_sha256'])
        except (ModelLoadError, ValueError) as exc:
            model_error = f'{type(exc).__name__}: {exc}'
            self.get_logger().error(f'ArcFace load FAILED (identity BLOCKED): {model_error}')
        self.embedder = embedder

        self.db = FaceIdentityDB(p['database_path'], create=p['create_database_if_missing'],
                                 open_now=False)
        self.matcher = FaceMatcher(
            self.db, embedder.model_sha256 if embedder else '',
            person_score_policy=p['person_score_policy'],
            revision_poll_interval_sec=p['revision_poll_interval_sec'])
        enrollment = None
        if embedder is not None:
            enrollment = FaceEnrollmentService(
                self.db, embedder.model_id, embedder.model_sha256,
                duplicate_conflict_threshold=p['duplicate_conflict_threshold'],
                source_robot=p['robot_id'])
        self.policy = RecognitionPolicy(
            p['recognition_threshold'], p['margin_threshold'], p['thresholds_calibrated'])

        recognition_quality = RECOGNITION_QUALITY.__class__(
            **{**RECOGNITION_QUALITY.__dict__,
               'min_face_size_px': p['recognition_min_face_size_px']})
        enrollment_quality = ENROLLMENT_QUALITY.__class__(
            **{**ENROLLMENT_QUALITY.__dict__,
               'min_face_size_px': p['enrollment_min_face_size_px'],
               'min_quality_score': p['enrollment_min_quality_score']})
        config = PipelineConfig(
            stable_recognition_interval_sec=p['stable_recognition_interval_sec'],
            unstable_recognition_interval_sec=p['unstable_recognition_interval_sec'],
            max_recognitions_per_frame=p['max_recognitions_per_frame'],
            enrollment_sample_max_age_sec=p['enrollment_sample_max_age_sec'],
            input_timeout_sec=p['input_timeout_sec'],
            reset_identities_when_blocked=p['reset_identities_when_blocked'],
            allow_identity_when_degraded=p['allow_identity_when_degraded'],
            tracker=TrackerConfig(
                iou_threshold=p['tracker_iou_threshold'],
                max_center_distance=p['tracker_max_center_distance'],
                max_size_ratio=p['tracker_max_size_ratio'],
                max_missed_frames=p['tracker_max_missed_frames'],
                min_hits_to_activate=p['tracker_min_hits_to_activate']),
            stabilizer=StabilizerConfig(
                history_size=p['stabilizer_history_size'],
                min_observations=p['stabilizer_min_observations'],
                min_known_votes=p['stabilizer_min_known_votes'],
                min_vote_ratio=p['stabilizer_min_vote_ratio'],
                min_mean_similarity=p['stabilizer_min_mean_similarity'],
                min_unknown_votes=p['stabilizer_min_unknown_votes'],
                release_vote_ratio=p['stabilizer_release_vote_ratio'],
                conflict_min_votes=p['stabilizer_conflict_min_votes'],
                max_consecutive_contradictions=p['stabilizer_max_consecutive_contradictions']),
            integrity=IntegrityConfig(duplicate_max_iou=p['duplicate_max_iou']),
            recognition_quality=recognition_quality,
            enrollment_quality=enrollment_quality)
        self.pipeline = FaceObservationPipeline(
            embedder, self.matcher, self.policy, enrollment,
            ModelIntegrityMonitor(
                p['arcface_model_path'], p['expected_arcface_sha256'],
                embedder.model_sha256 if embedder else '', p['model_check_interval_sec']),
            DatabaseHealthMonitor(self.db, p['database_integrity_interval_sec'],
                                  p['database_check_interval_sec']),
            config, model_error=model_error)

        # --- ROS interfaces ---------------------------------------------
        self._rx_group = MutuallyExclusiveCallbackGroup()
        self._work_group = MutuallyExclusiveCallbackGroup()
        self._service_group = MutuallyExclusiveCallbackGroup()
        self._timer_group = MutuallyExclusiveCallbackGroup()

        self.observations_pub = self.create_publisher(
            FaceObservationArray, p['observations_topic'], 10)
        self.readiness_pub = self.create_publisher(FaceReadiness, p['readiness_topic'], 10)
        self.diagnostics_pub = self.create_publisher(DiagnosticArray, '/diagnostics', 10)
        self.debug_pub = (self.create_publisher(Image, p['debug_image_topic'], 1)
                          if p['publish_debug_image'] else None)

        camera_qos = QoSProfile(
            history=HistoryPolicy.KEEP_LAST, depth=2,
            reliability=(ReliabilityPolicy.BEST_EFFORT if p['camera_qos_best_effort']
                         else ReliabilityPolicy.RELIABLE))
        self.create_subscription(Image, p['camera_topic'], self._image_callback, camera_qos,
                                 callback_group=self._rx_group)
        self.create_subscription(FaceDetectionArray, p['detections_topic'],
                                 self._detections_callback, 10,
                                 callback_group=self._work_group)
        self.create_timer(p['readiness_period_sec'], self._readiness_timer,
                          callback_group=self._timer_group)

        for srv_type, name, handler in (
                (CreateFacePerson, 'create_person', self._srv_create_person),
                (EnrollFace, 'enroll_face', self._srv_enroll_face),
                (SetFacePersonEnabled, 'set_person_enabled', self._srv_set_person_enabled),
                (RevokeFaceEmbedding, 'revoke_embedding', self._srv_revoke_embedding),
                (GetFaceDatabaseInfo, 'get_database_info', self._srv_get_database_info)):
            self.create_service(srv_type, f'{SERVICE_PREFIX}/{name}', self._safe(handler),
                                callback_group=self._service_group)

        calibrated = 'CALIBRATED' if p['thresholds_calibrated'] else 'PROVISIONAL/UNCALIBRATED'
        arcface_state = f'LOADED {embedder.model_id}' if embedder else 'FAILED'
        self.get_logger().info(
            f'face_recognition_node started: arcface={arcface_state}, '
            f'db={p["database_path"]}, robot={p["robot_id"]}, '
            f'threshold={p["recognition_threshold"]} margin={p["margin_threshold"]} '
            f'({calibrated}), detections={p["detections_topic"]}, camera={p["camera_topic"]}, '
            f'out={p["observations_topic"]}, readiness={p["readiness_topic"]}')
        if not p['thresholds_calibrated']:
            self.get_logger().warning(
                'Recognition thresholds are PROVISIONAL and UNCALIBRATED (no FAR/FRR '
                'qualification yet). Do not rely on identity for consequential decisions.')

    # ------------------------------------------------------------------
    # Parameters
    # ------------------------------------------------------------------

    def _declare_parameters(self) -> dict:
        defaults = {
            'detections_topic': '/humanoid/perception/face_detections',
            'camera_topic': '/camera/color/image_raw',
            'observations_topic': '/humanoid/perception/face_observations',
            'readiness_topic': '/humanoid/perception/face_readiness',
            'debug_image_topic': '/humanoid/perception/face/debug_image',
            'publish_debug_image': False,
            'camera_qos_best_effort': False,
            'image_buffer_size': 10,
            'robot_id': 'asimov',
            'camera_id': 'head_color',
            'arcface_model_path': DEFAULT_ARCFACE_PATH,
            'expected_arcface_sha256': '',
            'execution_provider': 'CPUExecutionProvider',
            'intra_op_num_threads': 2,
            'database_path': DEFAULT_DATABASE_PATH,
            'create_database_if_missing': False,
            'recognition_threshold': 0.65,
            'margin_threshold': 0.08,
            'thresholds_calibrated': False,
            'person_score_policy': 'max',
            'revision_poll_interval_sec': 1.0,
            'duplicate_conflict_threshold': 0.50,
            'recognition_min_face_size_px': 32.0,
            'enrollment_min_face_size_px': 48.0,
            'enrollment_min_quality_score': 0.55,
            'stable_recognition_interval_sec': 1.0,
            'unstable_recognition_interval_sec': 0.0,
            'max_recognitions_per_frame': 4,
            'enrollment_sample_max_age_sec': 2.0,
            'input_timeout_sec': 3.0,
            'reset_identities_when_blocked': True,
            'allow_identity_when_degraded': False,
            'tracker_iou_threshold': 0.30,
            'tracker_max_center_distance': 0.60,
            'tracker_max_size_ratio': 2.5,
            'tracker_max_missed_frames': 5,
            'tracker_min_hits_to_activate': 2,
            'stabilizer_history_size': 10,
            'stabilizer_min_observations': 3,
            'stabilizer_min_known_votes': 3,
            'stabilizer_min_vote_ratio': 0.70,
            'stabilizer_min_mean_similarity': 0.50,
            'stabilizer_min_unknown_votes': 3,
            'stabilizer_release_vote_ratio': 0.40,
            'stabilizer_conflict_min_votes': 2,
            'stabilizer_max_consecutive_contradictions': 2,
            'duplicate_max_iou': 0.30,
            'readiness_period_sec': 1.0,
            'model_check_interval_sec': 10.0,
            'database_check_interval_sec': 2.0,
            'database_integrity_interval_sec': 600.0,
        }
        values = {}
        for name, default in defaults.items():
            value = self.declare_parameter(name, default).value
            values[name] = type(default)(value) if not isinstance(default, bool) else bool(value)
        self.params = values
        return values

    # ------------------------------------------------------------------
    # Topics
    # ------------------------------------------------------------------

    def _image_callback(self, msg: Image) -> None:
        with self._image_lock:
            self._images[_stamp_key(msg.header.stamp)] = msg
            while len(self._images) > max(1, self.params['image_buffer_size']):
                self._images.popitem(last=False)

    def _take_image(self, stamp) -> Optional[Image]:
        with self._image_lock:
            return self._images.get(_stamp_key(stamp))

    def _detections_callback(self, msg: FaceDetectionArray) -> None:
        try:
            image = None
            image_msg = self._take_image(msg.header.stamp)
            if image_msg is not None:
                image = self.bridge.imgmsg_to_cv2(image_msg, desired_encoding='bgr8')
                if image.shape[1] != msg.image_width or image.shape[0] != msg.image_height:
                    raise ValueError(
                        f'image {image.shape[1]}x{image.shape[0]} does not match detection '
                        f'geometry {msg.image_width}x{msg.image_height}')
            else:
                self.frames_without_image += 1
            detections = [
                DetectionInput(np.asarray(f.bbox, np.float64),
                               np.asarray(f.landmarks, np.float64).reshape(5, 2),
                               float(f.confidence))
                for f in msg.faces]
            result = self.pipeline.process_frame(
                image, detections, int(msg.image_width), int(msg.image_height),
                _stamp_seconds(msg.header.stamp))
        except Exception as exc:  # one bad frame must not take the node down
            self.processing_failures += 1
            self.last_error = f'{type(exc).__name__}: {exc}'
            self.get_logger().error(f'face frame failed: {self.last_error}',
                                    throttle_duration_sec=5.0)
            return

        self.frames_processed += 1
        self._last_frame = result
        self.observations_pub.publish(self._to_msg(msg, result))
        self._publish_readiness(result.readiness)
        if (self.debug_pub is not None and image is not None
                and self.debug_pub.get_subscription_count() > 0):
            self._publish_debug(image_msg, image, result)

    def _to_msg(self, source: FaceDetectionArray, result: FrameResult) -> FaceObservationArray:
        out = FaceObservationArray()
        out.header = source.header
        out.image_width = int(source.image_width)
        out.image_height = int(source.image_height)
        out.readiness_state = result.readiness.state
        out.identity_use_allowed = bool(result.readiness.identity_use_allowed)
        out.database_revision = int(result.readiness.inputs.database_revision)
        for obs in result.observations:
            face = FaceObservation()
            face.track_id = int(obs.track_id)
            face.track_state = obs.track_state
            face.first_seen = _time_msg(obs.first_seen)
            face.age_frames = int(obs.age_frames)
            face.detection_confidence = float(obs.detection_confidence)
            face.bbox = [float(v) for v in obs.bbox]
            face.bbox_normalized = [float(v) for v in obs.bbox_normalized]
            face.landmarks = [float(v) for v in obs.landmarks.reshape(-1)]
            face.landmarks_normalized = [float(v) for v in obs.landmarks_normalized.reshape(-1)]
            face.recognition_state = obs.recognition_state
            face.recognition_reason = obs.recognition_reason
            face.recognition_similarity = float(obs.recognition_similarity)
            face.recognition_updated = bool(obs.recognition_updated)
            face.quality_score = float(obs.quality_score)
            face.stable_identity_state = obs.stable_identity_state
            face.identity_vote_ratio = float(obs.identity_vote_ratio)
            face.integrity_state = obs.integrity_state
            face.identity_use_allowed = bool(obs.identity_use_allowed)
            face.person_id = obs.person_id if obs.identity_use_allowed else ''
            face.display_name = obs.display_name if obs.identity_use_allowed else ''
            out.faces.append(face)
        out.face_count = len(out.faces)
        return out

    def _publish_debug(self, image_msg: Image, image, result: FrameResult) -> None:
        try:
            annotated = draw_face_observations(
                image, result.observations,
                status_text=f'{result.readiness.state} faces={len(result.observations)}')
            out = self.bridge.cv2_to_imgmsg(annotated, encoding='bgr8')
            out.header = image_msg.header
            self.debug_pub.publish(out)
        except Exception as exc:
            self.get_logger().warning(f'debug image failed: {exc}', throttle_duration_sec=5.0)

    # ------------------------------------------------------------------
    # Readiness / diagnostics
    # ------------------------------------------------------------------

    def _readiness_timer(self) -> None:
        try:
            self._publish_readiness(self.pipeline.readiness(), periodic=True)
        except Exception as exc:  # never let the health timer kill the node
            self.get_logger().error(f'readiness evaluation failed: {type(exc).__name__}: {exc}',
                                    throttle_duration_sec=5.0)

    def _publish_readiness(self, status: ReadinessStatus, periodic: bool = False) -> None:
        with self._state_lock:      # timer and frame threads both publish
            changed = status.state != self._last_state
            previous = self._last_state
            self._last_state = status.state
        if changed:
            # rclpy forbids one call site logging at different severities.
            text = f'face readiness {previous or "START"} -> {status.state}: {status.reason}'
            if status.state == 'READY':
                self.get_logger().info(text)
            else:
                self.get_logger().warning(text)
        if not (periodic or changed):
            return
        inputs = status.inputs
        msg = FaceReadiness()
        msg.header.stamp = self.get_clock().now().to_msg()
        msg.state = status.state
        msg.identity_use_allowed = bool(status.identity_use_allowed)
        msg.model_ok = bool(status.model_ok)
        msg.model_match_ok = bool(status.model_match_ok)
        msg.database_ok = bool(status.database_ok)
        msg.schema_ok = bool(status.schema_ok)
        msg.integrity_ok = bool(status.integrity_ok)
        msg.conflict_detected = bool(status.conflict_detected)
        msg.active_track_count = int(inputs.active_track_count)
        msg.known_track_count = int(inputs.known_track_count)
        msg.database_revision = int(inputs.database_revision)
        msg.enabled_person_count = int(inputs.enabled_person_count)
        msg.compatible_embedding_count = int(inputs.compatible_embedding_count)
        msg.incompatible_embedding_count = int(inputs.incompatible_embedding_count)
        msg.model_id = self.embedder.model_id if self.embedder else ''
        msg.thresholds_calibrated = bool(self.policy.calibrated)
        msg.reason = status.reason
        self.readiness_pub.publish(msg)
        if periodic:
            self._publish_diagnostics(status)

    def _publish_diagnostics(self, status: ReadinessStatus) -> None:
        timing = self.pipeline.last_timing
        level = {'READY': DiagnosticStatus.OK, 'NOT_READY': DiagnosticStatus.WARN,
                 'DEGRADED': DiagnosticStatus.WARN}.get(status.state, DiagnosticStatus.ERROR)
        values = {
            'readiness_state': status.state,
            'identity_use_allowed': str(status.identity_use_allowed),
            'reason': status.reason,
            'frames_processed': str(self.frames_processed),
            'frames_without_image': str(self.frames_without_image),
            'processing_failures': str(self.processing_failures),
            'last_error': self.last_error or 'none',
            'database_revision': str(status.inputs.database_revision),
            'active_tracks': str(status.inputs.active_track_count),
            'known_tracks': str(status.inputs.known_track_count),
            'last_recognitions': str(timing.recognitions),
            'last_tracking_ms': f'{timing.tracking_ms:.2f}',
            'last_alignment_ms': f'{timing.alignment_ms:.2f}',
            'last_embedding_ms': f'{timing.embedding_ms:.1f}',
            'last_matching_ms': f'{timing.matching_ms:.2f}',
            'last_pipeline_total_ms': f'{timing.total_ms:.1f}',
            'thresholds_calibrated': str(self.policy.calibrated),
        }
        diag = DiagnosticStatus(
            level=level, name=DIAGNOSTIC_NAME, hardware_id='arcface',
            message=f'{status.state}: {status.reason}',
            values=[KeyValue(key=k, value=v) for k, v in values.items()])
        array = DiagnosticArray()
        array.header.stamp = self.get_clock().now().to_msg()
        array.status = [diag]
        self.diagnostics_pub.publish(array)

    # ------------------------------------------------------------------
    # Services (explicit operator actions; audit lines carry no biometrics)
    # ------------------------------------------------------------------

    def _safe(self, handler):
        """Wrap a service handler so an unexpected error fails the call, not the node."""
        def wrapped(request, response):
            try:
                return handler(request, response)
            except Exception as exc:
                self.get_logger().error(f'{handler.__name__} failed: {type(exc).__name__}: {exc}')
                if hasattr(response, 'success'):
                    response.success = False
                if hasattr(response, 'message'):
                    response.message = f'internal error: {type(exc).__name__}: {exc}'
                return response
        return wrapped

    def _audit_log(self, action: str, **fields) -> None:
        self.get_logger().info(f'AUDIT {action} ' + json.dumps(fields, sort_keys=True))

    def _db_ready(self) -> Optional[str]:
        try:
            if not self.db.is_open:
                self.db.reopen()
            return None
        except FaceDatabaseError as exc:
            return f'database unavailable: {exc}'

    def _srv_create_person(self, request, response):
        error = self._db_ready()
        if error:
            response.success, response.message, response.database_revision = False, error, -1
            return response
        try:
            metadata = json.loads(request.metadata_json) if request.metadata_json else {}
            if not isinstance(metadata, dict):
                raise ValueError('metadata_json must be a JSON object')
            with self.pipeline._lock:
                person_id = self.db.create_person(request.display_name, metadata,
                                                  request.requested_by, self.params['robot_id'])
                revision = self.db.revision()
            response.success, response.person_id = True, person_id
            response.database_revision = revision
            response.message = 'person created'
            self._audit_log('CREATE_PERSON', person_id=person_id, revision=revision,
                            requested_by=request.requested_by)
        except (ValueError, FaceDatabaseError) as exc:
            response.success, response.message, response.database_revision = False, str(exc), -1
        return response

    def _srv_enroll_face(self, request, response):
        error = self._db_ready()
        if error:
            response.success, response.result_code = False, 'DATABASE_ERROR'
            response.message, response.database_revision = error, -1
            return response
        outcome = self.pipeline.enroll(
            request.person_id, int(request.track_id), bool(request.override_conflict),
            request.requested_by, source_camera=self.params['camera_id'])
        response.success = outcome.success
        response.track_id = int(outcome.track_id)
        response.result_code = outcome.code
        response.embedding_id = outcome.embedding_id
        response.conflicting_person_id = outcome.conflicting_person_id
        response.conflict_similarity = float(outcome.conflict_similarity)
        response.quality_score = float(outcome.quality_score)
        response.database_revision = int(outcome.database_revision)
        response.message = outcome.message
        self._audit_log('ENROLL_FACE', person_id=request.person_id, result=outcome.code,
                        embedding_id=outcome.embedding_id,
                        requested_track_id=int(request.track_id), track_id=outcome.track_id,
                        override_conflict=bool(request.override_conflict),
                        revision=outcome.database_revision, requested_by=request.requested_by)
        return response

    def _srv_set_person_enabled(self, request, response):
        error = self._db_ready()
        if error:
            response.success, response.message, response.database_revision = False, error, -1
            return response
        try:
            with self.pipeline._lock:
                revision = self.db.set_person_enabled(
                    request.person_id, bool(request.enabled), request.reason,
                    request.requested_by, self.params['robot_id'])
                self.matcher.refresh(force=True)
            response.success, response.database_revision = True, revision
            response.message = 'enabled' if request.enabled else 'disabled'
            self._audit_log('SET_PERSON_ENABLED', person_id=request.person_id,
                            enabled=bool(request.enabled), revision=revision,
                            requested_by=request.requested_by)
        except FaceDatabaseError as exc:
            response.success, response.message, response.database_revision = False, str(exc), -1
        return response

    def _srv_revoke_embedding(self, request, response):
        error = self._db_ready()
        if error:
            response.success, response.message, response.database_revision = False, error, -1
            return response
        try:
            with self.pipeline._lock:
                revision = self.db.revoke_embedding(
                    request.embedding_id, request.reason, request.requested_by,
                    self.params['robot_id'])
                self.matcher.refresh(force=True)
            response.success, response.database_revision = True, revision
            response.message = 'revoked'
            self._audit_log('REVOKE_EMBEDDING', embedding_id=request.embedding_id,
                            revision=revision, requested_by=request.requested_by)
        except FaceDatabaseError as exc:
            response.success, response.message, response.database_revision = False, str(exc), -1
        return response

    def _srv_get_database_info(self, request, response):
        response.database_path = self.db.path
        response.runtime_model_id = self.embedder.model_id if self.embedder else ''
        response.runtime_model_sha256 = self.embedder.model_sha256 if self.embedder else ''
        error = self._db_ready()
        if error:
            response.success, response.message, response.database_revision = False, error, -1
            return response
        try:
            with self.pipeline._lock:
                stats = self.db.stats()
                persons = self.db.list_persons()
            response.success = True
            response.schema_version = stats.schema_version
            response.database_revision = stats.database_revision
            response.person_count = stats.person_count
            response.enabled_person_count = stats.enabled_person_count
            response.embedding_count = stats.embedding_count
            response.enabled_embedding_count = stats.enabled_embedding_count
            response.person_ids = [p.person_id for p in persons]
            response.display_names = [p.display_name for p in persons]
            response.person_enabled = [bool(p.enabled) for p in persons]
            response.enabled_embedding_counts = [int(p.enabled_embedding_count) for p in persons]
            response.message = 'ok'
        except FaceDatabaseError as exc:
            response.success, response.message, response.database_revision = False, str(exc), -1
        return response

    def destroy_node(self):
        try:
            self.db.close()
        finally:
            super().destroy_node()


def main(args=None) -> None:
    rclpy.init(args=args)
    node = FaceRecognitionNode()
    executor = MultiThreadedExecutor(num_threads=4)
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
