#!/usr/bin/env python3
"""Face observation pipeline core: Bundles 3-7 behind one ROS-free API.

Per detector frame (FaceDetectionArray + the matching camera image):

    detections -> tracker (track_id)
               -> for tracks due for recognition (rate-limited):
                  align -> quality -> ArcFace -> cached gallery match
                  -> KNOWN/UNKNOWN policy -> per-track stabilizer
               -> duplicate-identity check -> readiness gate
               -> per-face observation (name only if every gate passes)

The ROS node (face_recognition_node) only converts messages and hosts
services; all identity decisions are made here so they can be unit tested.

Fail-closed rules enforced here:
* named identity requires readiness.identity_use_allowed AND per-track
  integrity OK AND a STABLE_KNOWN identity still present in the gallery;
* when readiness becomes BLOCKED, every track's identity history is reset
  so no stale name survives a database/model outage;
* nothing here enrolls automatically: ``enroll`` is only called by an
  explicit operator request.

Embeddings stay in process memory (per-track latest sample for explicit
enrollment) and are dropped with the track.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
import threading
import time
from typing import Callable, List, Optional, Sequence

import numpy as np

from humanoid_perception.arcface_embedder import ArcFaceEmbedder
from humanoid_perception.face_alignment import AlignmentConfig
from humanoid_perception.face_embedding_pipeline import extract_face_samples, FaceInput
from humanoid_perception.face_enrollment_service import (
    EnrollmentOutcome, FaceEnrollmentService, MULTIPLE_FACES, NO_FACE, SAMPLE_TOO_OLD,
    TRACK_NOT_FOUND, DATABASE_ERROR, LOW_QUALITY)
from humanoid_perception.face_identity_integrity import (
    find_duplicate_identities, IntegrityConfig, named_identity_allowed, track_integrity,
    TrackIdentityView)
from humanoid_perception.face_matcher import FaceMatcher
from humanoid_perception.face_quality import (
    assess_quality, ENROLLMENT_QUALITY, QualityConfig, RECOGNITION_QUALITY)
from humanoid_perception.face_readiness import (
    BLOCKED, DatabaseHealthMonitor, evaluate_readiness, ModelIntegrityMonitor,
    ReadinessInputs, ReadinessStatus)
from humanoid_perception.face_recognition_policy import (
    KNOWN, RecognitionDecision, RecognitionPolicy)
from humanoid_perception.face_tracker import FaceTrack, FaceTracker, TrackedDetection, \
    TrackerConfig
from humanoid_perception.identity_stabilizer import (
    IdentityStabilizer, STABLE_KNOWN, STABLE_UNKNOWN, StabilizerConfig)


RECOGNITION_NOT_EVALUATED = 'NOT_EVALUATED'


@dataclass(frozen=True)
class PipelineConfig:
    stable_recognition_interval_sec: float = 1.0
    unstable_recognition_interval_sec: float = 0.0
    max_recognitions_per_frame: int = 4
    enrollment_sample_max_age_sec: float = 2.0
    input_timeout_sec: float = 3.0
    reset_identities_when_blocked: bool = True
    allow_identity_when_degraded: bool = False
    tracker: TrackerConfig = TrackerConfig()
    stabilizer: StabilizerConfig = StabilizerConfig()
    integrity: IntegrityConfig = IntegrityConfig()
    recognition_quality: QualityConfig = RECOGNITION_QUALITY
    enrollment_quality: QualityConfig = ENROLLMENT_QUALITY
    alignment: AlignmentConfig = AlignmentConfig()


@dataclass(frozen=True)
class DetectionInput:
    bbox: np.ndarray            # [4] source pixels
    landmarks: np.ndarray       # [5, 2] source pixels
    confidence: float


@dataclass(frozen=True)
class FaceObservation:
    track_id: int
    track_state: str
    bbox: np.ndarray
    bbox_normalized: np.ndarray
    landmarks: np.ndarray
    landmarks_normalized: np.ndarray
    detection_confidence: float
    recognition_state: str            # KNOWN / UNKNOWN / NOT_EVALUATED (this frame)
    recognition_reason: str
    recognition_similarity: float     # best similarity of the latest decision (nan if none)
    recognition_updated: bool         # recognition ran on this frame
    quality_score: float
    stable_identity_state: str
    identity_vote_ratio: float
    integrity_state: str
    identity_use_allowed: bool        # name exposed for this face
    person_id: str
    display_name: str
    age_frames: int
    missed_frames: int
    first_seen: float


@dataclass(frozen=True)
class PipelineTiming:
    tracking_ms: float = 0.0
    alignment_ms: float = 0.0
    embedding_ms: float = 0.0
    matching_ms: float = 0.0
    total_ms: float = 0.0
    recognitions: int = 0


@dataclass(frozen=True)
class FrameResult:
    stamp: float
    image_width: int
    image_height: int
    observations: List[FaceObservation]
    readiness: ReadinessStatus
    timing: PipelineTiming
    expired_track_ids: List[int] = field(default_factory=list)


def _normalize(points: np.ndarray, width: int, height: int) -> np.ndarray:
    scale = np.array([width, height] * (points.size // 2), dtype=np.float64).reshape(points.shape)
    return np.clip(points / scale, 0.0, 1.0)


class FaceObservationPipeline:

    def __init__(
        self,
        embedder: Optional[ArcFaceEmbedder],
        matcher: Optional[FaceMatcher],
        policy: RecognitionPolicy,
        enrollment: Optional[FaceEnrollmentService],
        model_monitor: Optional[ModelIntegrityMonitor],
        db_monitor: DatabaseHealthMonitor,
        config: PipelineConfig = PipelineConfig(),
        model_error: str = '',
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.embedder = embedder
        self.matcher = matcher
        self.policy = policy
        self.enrollment = enrollment
        self.model_monitor = model_monitor
        self.db_monitor = db_monitor
        self.config = config
        self.model_error = model_error
        self.clock = clock
        self.tracker = FaceTracker(config.tracker)
        self._lock = threading.RLock()
        self._last_input: Optional[float] = None
        self._last_duplicates: tuple = ()
        self._readiness: Optional[ReadinessStatus] = None
        self.last_timing = PipelineTiming()

    # ------------------------------------------------------------------
    # Readiness
    # ------------------------------------------------------------------

    def _readiness_inputs(self, duplicates=(),
                          visible: Sequence[FaceTrack] = ()) -> ReadinessInputs:
        now = self.clock()
        if self.model_monitor is not None:
            file_ok, hash_ok, model_error = self.model_monitor.check()
        else:
            file_ok, hash_ok, model_error = False, False, self.model_error or 'no model monitor'
        db = self.db_monitor.check()
        if self.matcher is not None:
            if db.database_ok:
                self.matcher.refresh()          # revision-polled, cheap when unchanged
            else:
                self.matcher.invalidate(db.error)
        gallery = self.matcher.state if self.matcher is not None else None
        database_ok = db.database_ok and gallery is not None and gallery.available
        database_error = db.error or (gallery.error if gallery is not None else 'no matcher')
        if self._last_input is None:
            input_ok, input_error = False, 'no detector input yet'
        elif now - self._last_input > self.config.input_timeout_sec:
            input_ok, input_error = False, \
                f'no detector input for {now - self._last_input:.1f}s (camera/detector down?)'
        else:
            input_ok, input_error = True, ''
        known = sum(1 for t in visible
                    if self._stabilizer(t).current.state == STABLE_KNOWN)
        return ReadinessInputs(
            model_loaded=self.embedder is not None, model_file_ok=file_ok, model_hash_ok=hash_ok,
            model_error=model_error or self.model_error,
            database_ok=database_ok, schema_ok=db.schema_ok, integrity_ok=db.integrity_ok,
            revision_ok=db.revision_ok, database_error=database_error,
            input_ok=input_ok, input_error=input_error,
            incompatible_embedding_count=gallery.incompatible_embedding_count if gallery else 0,
            duplicate_person_ids=tuple(sorted(duplicates)),
            active_track_count=len(visible), known_track_count=known,
            database_revision=gallery.database_revision if gallery else -1,
            enabled_person_count=gallery.enabled_person_count if gallery else 0,
            compatible_embedding_count=gallery.compatible_embedding_count if gallery else 0)

    def readiness(self) -> ReadinessStatus:
        """Current readiness (also usable when no frames arrive)."""
        with self._lock:
            visible = [t for t in self.tracker.tracks if t.visible]
            status = evaluate_readiness(
                self._readiness_inputs(self._last_duplicates, visible),
                self.config.allow_identity_when_degraded)
            self._apply_readiness(status)
            return status

    def _apply_readiness(self, status: ReadinessStatus) -> None:
        if status.state == BLOCKED and self.config.reset_identities_when_blocked:
            for track in self.tracker.tracks:
                self._stabilizer(track).reset()
                track.data.pop('decision', None)
                track.data.pop('sample', None)
        self._readiness = status

    # ------------------------------------------------------------------
    # Per-frame processing
    # ------------------------------------------------------------------

    def _stabilizer(self, track: FaceTrack) -> IdentityStabilizer:
        stabilizer = track.data.get('stabilizer')
        if stabilizer is None:
            stabilizer = IdentityStabilizer(self.config.stabilizer)
            track.data['stabilizer'] = stabilizer
        return stabilizer

    def _due_for_recognition(self, track: FaceTrack, now: float) -> bool:
        last = track.data.get('last_recognition')
        if last is None:
            return True
        stabilizer = self._stabilizer(track)
        state = stabilizer.current.state
        decision = track.data.get('decision')
        # Re-verify immediately when the latest check disagreed with (or could
        # not confirm) the stable identity, instead of waiting the slow interval.
        doubt_known = state == STABLE_KNOWN and (
            decision is None or stabilizer.contradicts_stable(decision))
        doubt_unknown = (state == STABLE_UNKNOWN and decision is not None
                         and decision.state == KNOWN)
        in_doubt = doubt_known or doubt_unknown
        interval = (self.config.stable_recognition_interval_sec
                    if state in (STABLE_KNOWN, STABLE_UNKNOWN) and not in_doubt
                    else self.config.unstable_recognition_interval_sec)
        return now - last >= interval

    def process_frame(self, image: Optional[np.ndarray], detections: Sequence[DetectionInput],
                      image_width: int, image_height: int, stamp: float) -> FrameResult:
        """Process one detector frame. ``image`` may be None (identity not updated)."""
        with self._lock:
            start = time.perf_counter()
            now = self.clock()
            self._last_input = now

            t0 = time.perf_counter()
            update = self.tracker.update(
                [TrackedDetection(np.asarray(d.bbox, np.float64),
                                  np.asarray(d.landmarks, np.float64), float(d.confidence))
                 for d in detections], stamp)
            tracking_ms = (time.perf_counter() - t0) * 1000.0
            visible = [track for track, _ in update.visible]

            # Pre-check readiness: never run identity against a blocked system.
            pre = evaluate_readiness(self._readiness_inputs(self._last_duplicates, visible),
                                     self.config.allow_identity_when_degraded)
            self._apply_readiness(pre)

            alignment_ms = embedding_ms = matching_ms = 0.0
            recognitions = 0
            ran_this_frame = set()
            if (pre.state != BLOCKED and image is not None and self.embedder is not None
                    and self.matcher is not None):
                for track in visible:                     # drop revoked/disabled persons
                    current = self._stabilizer(track).current
                    for pid in (current.person_id, current.candidate_person_id):
                        if pid and not self.matcher.has_person(pid):
                            self._stabilizer(track).forget_person(pid)

                due = [(track, idx) for track, idx in update.visible
                       if self._due_for_recognition(track, now)]
                due.sort(key=lambda item: (
                    item[0].data.get('last_recognition', -1e18),
                    -(item[0].bbox[2] - item[0].bbox[0]), item[0].track_id))
                due = due[:max(0, self.config.max_recognitions_per_frame)]
                if due:
                    samples = extract_face_samples(
                        image,
                        [FaceInput(detections[idx].bbox, detections[idx].landmarks,
                                   detections[idx].confidence) for _, idx in due],
                        self.embedder, self.config.recognition_quality, self.config.alignment)
                    for (track, idx), sample in zip(due, samples):
                        recognitions += 1
                        ran_this_frame.add(track.track_id)
                        track.data['last_recognition'] = now
                        track.data['quality'] = sample.quality.score
                        alignment_ms += sample.alignment_ms
                        if not sample.usable:
                            track.data['decision'] = None
                            track.data['skip_reason'] = (
                                'QUALITY:' + '|'.join(sample.quality.reasons)
                                if not sample.quality.passed
                                else f'EMBEDDING:{sample.embedding.reason}')
                            continue
                        embedding_ms += sample.embedding.latency_ms
                        match = self.matcher.match(sample.embedding.embedding,
                                                   sample.embedding.model_sha256)
                        matching_ms += match.matching_ms
                        decision = self.policy.decide(match)
                        track.data['decision'] = decision
                        track.data['skip_reason'] = ''
                        track.data['sample'] = (sample, now, idx, detections[idx])
                        self._stabilizer(track).update(decision)

            views = [TrackIdentityView(t.track_id, t.bbox, self._stabilizer(t).current)
                     for t in visible]
            duplicates = find_duplicate_identities(views, self.config.integrity)
            self._last_duplicates = tuple(duplicates)
            status = evaluate_readiness(self._readiness_inputs(duplicates, visible),
                                        self.config.allow_identity_when_degraded)
            self._apply_readiness(status)

            observations = [
                self._observation(track, detections[idx], image_width, image_height,
                                  status, duplicates, track.track_id in ran_this_frame)
                for track, idx in update.visible]
            timing = PipelineTiming(
                tracking_ms=tracking_ms, alignment_ms=alignment_ms, embedding_ms=embedding_ms,
                matching_ms=matching_ms, total_ms=(time.perf_counter() - start) * 1000.0,
                recognitions=recognitions)
            self.last_timing = timing
            return FrameResult(
                stamp=stamp, image_width=image_width, image_height=image_height,
                observations=observations, readiness=status, timing=timing,
                expired_track_ids=[t.track_id for t in update.expired])

    def _observation(self, track: FaceTrack, detection: DetectionInput, width: int, height: int,
                     status: ReadinessStatus, duplicates, updated: bool) -> FaceObservation:
        stable = self._stabilizer(track).current
        has_person = self.matcher.has_person if self.matcher is not None else (lambda _: False)
        integrity = track_integrity(stable, status.identity_use_allowed, duplicates,
                                    track.track_id, has_person)
        allowed = named_identity_allowed(stable, integrity, status.identity_use_allowed)
        person_id = stable.person_id if allowed else ''
        display_name = self.matcher.display_name(person_id) if allowed else ''
        if allowed and not display_name:           # vanished between checks: fail closed
            allowed, person_id = False, ''

        decision: Optional[RecognitionDecision] = track.data.get('decision')
        if decision is not None:
            rec_state, rec_reason = decision.state, decision.reason
            similarity = float(decision.best_score)
        else:
            rec_state = RECOGNITION_NOT_EVALUATED
            rec_reason = track.data.get('skip_reason') or (
                'IDENTITY_BLOCKED' if status.state == BLOCKED else 'PENDING')
            similarity = float('nan')
        bbox = np.asarray(detection.bbox, np.float64)
        landmarks = np.asarray(detection.landmarks, np.float64).reshape(5, 2)
        stable_state = stable.state
        return FaceObservation(
            track_id=track.track_id, track_state=track.state, bbox=bbox,
            bbox_normalized=_normalize(bbox, width, height), landmarks=landmarks,
            landmarks_normalized=_normalize(landmarks, width, height),
            detection_confidence=float(detection.confidence), recognition_state=rec_state,
            recognition_reason=rec_reason, recognition_similarity=similarity,
            recognition_updated=updated, quality_score=float(track.data.get('quality', 0.0)),
            stable_identity_state=stable_state,
            identity_vote_ratio=float(stable.vote_ratio),
            integrity_state=integrity, identity_use_allowed=allowed,
            person_id=person_id, display_name=display_name, age_frames=track.age_frames,
            missed_frames=track.missed_frames, first_seen=track.first_seen)

    # ------------------------------------------------------------------
    # Explicit enrollment
    # ------------------------------------------------------------------

    def enroll(self, person_id: str, track_id: int = 0, override_conflict: bool = False,
               requested_by: str = '', source_camera: str = '') -> EnrollmentOutcome:
        """Enroll the latest sample of one currently visible face (explicit request)."""
        with self._lock:
            if self.enrollment is None:
                return EnrollmentOutcome(DATABASE_ERROR, 'enrollment service unavailable')
            visible = [t for t in self.tracker.tracks if t.visible]
            if track_id == 0:
                if not visible:
                    return EnrollmentOutcome(NO_FACE, 'no face is currently visible')
                if len(visible) > 1:
                    return EnrollmentOutcome(
                        MULTIPLE_FACES, f'{len(visible)} faces visible '
                        f'(track_ids {[t.track_id for t in visible]}); specify track_id')
                track = visible[0]
            else:
                track = self.tracker.get(track_id)
                if track is None or not track.visible:
                    return EnrollmentOutcome(TRACK_NOT_FOUND,
                                             f'track {track_id} is not currently visible')
            entry = track.data.get('sample')
            if entry is None:
                reason = track.data.get('skip_reason') or 'no usable face sample yet'
                return EnrollmentOutcome(LOW_QUALITY, f'track {track.track_id}: {reason}')
            sample, sampled_at, _, detection = entry
            age = self.clock() - sampled_at
            if age > self.config.enrollment_sample_max_age_sec:
                return EnrollmentOutcome(
                    SAMPLE_TOO_OLD, f'latest sample of track {track.track_id} is {age:.1f}s old '
                    f'(max {self.config.enrollment_sample_max_age_sec}s); retry')
            strict = assess_quality(detection.confidence, detection.bbox, sample.alignment,
                                    self.config.enrollment_quality)
            outcome = self.enrollment.enroll(
                person_id, replace(sample, quality=strict), source_camera=source_camera,
                requested_by=requested_by, override_conflict=override_conflict)
            if outcome.success and self.matcher is not None:
                self.matcher.refresh(force=True)
            return replace(outcome, track_id=track.track_id)

    def visible_track_ids(self) -> List[int]:
        with self._lock:
            return [t.track_id for t in self.tracker.tracks if t.visible]
