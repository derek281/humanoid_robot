#!/usr/bin/env python3
"""Lightweight deterministic multi-face tracker (ROS-independent).

Associates per-frame face detections with persistent ``track_id`` values
using bbox IoU and size-normalized center distance, with a size-ratio gate so
a near face never inherits a far face's track. Assignment is greedy on a
deterministic ordering (score desc, then track_id, then detection index).

``track_id`` is a per-process observation handle, separate from
``person_id``: a person who leaves and comes back gets a new track_id (and
may be recognized as the same person_id again).
"""

from __future__ import annotations

from dataclasses import dataclass, field
import itertools
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np


TRACK_NEW = 'NEW'
TRACK_ACTIVE = 'ACTIVE'
TRACK_LOST = 'LOST'
TRACK_EXPIRED = 'EXPIRED'


@dataclass(frozen=True)
class TrackerConfig:
    iou_threshold: float = 0.30
    # Center distance divided by the mean sqrt(area) of the two boxes.
    max_center_distance: float = 0.60
    max_size_ratio: float = 2.5          # larger area / smaller area (linear size)
    max_missed_frames: int = 5
    min_hits_to_activate: int = 2


@dataclass(frozen=True)
class TrackedDetection:
    bbox: np.ndarray                     # [4]
    landmarks: np.ndarray                # [N, 2]; may be empty for box-only detections
    confidence: float


@dataclass
class FaceTrack:
    track_id: int
    bbox: np.ndarray
    landmarks: np.ndarray
    confidence: float
    first_seen: float
    last_seen: float
    state: str = TRACK_NEW
    age_frames: int = 1
    hits: int = 1
    missed_frames: int = 0
    # Free-form per-track data owned by higher layers (stabilizer, last
    # recognition time, last private sample for enrollment, ...).
    data: Dict[str, Any] = field(default_factory=dict)

    @property
    def visible(self) -> bool:
        return self.missed_frames == 0


@dataclass(frozen=True)
class TrackerUpdate:
    visible: List[Tuple[FaceTrack, int]]     # (track, detection index), detection order
    lost: List[FaceTrack]
    expired: List[FaceTrack]


def bbox_iou(a: np.ndarray, b: np.ndarray) -> float:
    inter_w = max(0.0, min(a[2], b[2]) - max(a[0], b[0]))
    inter_h = max(0.0, min(a[3], b[3]) - max(a[1], b[1]))
    inter = inter_w * inter_h
    union = (max(0.0, a[2] - a[0]) * max(0.0, a[3] - a[1])
             + max(0.0, b[2] - b[0]) * max(0.0, b[3] - b[1]) - inter)
    return float(inter / union) if union > 0.0 else 0.0


def _center(b: np.ndarray) -> np.ndarray:
    return np.array([(b[0] + b[2]) / 2.0, (b[1] + b[3]) / 2.0])


def _size(b: np.ndarray) -> float:
    return float(np.sqrt(max(1e-6, (b[2] - b[0]) * (b[3] - b[1]))))


class FaceTracker:

    def __init__(self, config: TrackerConfig = TrackerConfig()) -> None:
        if config.max_missed_frames < 0 or config.min_hits_to_activate < 1:
            raise ValueError('invalid tracker config')
        self.config = config
        self._tracks: Dict[int, FaceTrack] = {}
        self._ids = itertools.count(1)

    @property
    def tracks(self) -> List[FaceTrack]:
        return [self._tracks[k] for k in sorted(self._tracks)]

    def get(self, track_id: int) -> Optional[FaceTrack]:
        return self._tracks.get(track_id)

    def association_score(self, track_bbox: np.ndarray, det_bbox: np.ndarray) -> Optional[float]:
        """Return a match score, or None if the pair is gated out."""
        size_t, size_d = _size(track_bbox), _size(det_bbox)
        if max(size_t, size_d) / min(size_t, size_d) > self.config.max_size_ratio:
            return None
        iou = bbox_iou(track_bbox, det_bbox)
        distance = float(np.linalg.norm(_center(track_bbox) - _center(det_bbox)))
        normalized = distance / ((size_t + size_d) / 2.0)
        if iou < self.config.iou_threshold and normalized > self.config.max_center_distance:
            return None
        return iou + 0.5 * max(0.0, 1.0 - normalized / max(self.config.max_center_distance, 1e-6))

    def update(self, detections: Sequence[TrackedDetection], stamp: float) -> TrackerUpdate:
        track_ids = sorted(self._tracks)
        pairs = []
        for track_id in track_ids:
            track = self._tracks[track_id]
            for det_index, det in enumerate(detections):
                score = self.association_score(track.bbox, np.asarray(det.bbox, np.float64))
                if score is not None:
                    pairs.append((-score, track_id, det_index))
        pairs.sort()

        matched_tracks, matched_dets = set(), {}
        for _, track_id, det_index in pairs:
            if track_id in matched_tracks or det_index in matched_dets:
                continue
            matched_tracks.add(track_id)
            matched_dets[det_index] = track_id

        for det_index, track_id in matched_dets.items():
            det, track = detections[det_index], self._tracks[track_id]
            track.bbox = np.asarray(det.bbox, np.float64).copy()
            track.landmarks = np.asarray(det.landmarks, np.float64).copy()
            track.confidence = float(det.confidence)
            track.last_seen = stamp
            track.age_frames += 1
            track.hits += 1
            track.missed_frames = 0
            if track.state == TRACK_NEW and track.hits < self.config.min_hits_to_activate:
                track.state = TRACK_NEW
            else:
                track.state = TRACK_ACTIVE

        for det_index, det in enumerate(detections):
            if det_index in matched_dets:
                continue
            track = FaceTrack(
                track_id=next(self._ids), bbox=np.asarray(det.bbox, np.float64).copy(),
                landmarks=np.asarray(det.landmarks, np.float64).copy(),
                confidence=float(det.confidence), first_seen=stamp, last_seen=stamp,
                state=TRACK_ACTIVE if self.config.min_hits_to_activate <= 1 else TRACK_NEW)
            self._tracks[track.track_id] = track
            matched_dets[det_index] = track.track_id

        lost, expired = [], []
        for track_id in track_ids:
            if track_id in matched_tracks:
                continue
            track = self._tracks[track_id]
            track.age_frames += 1
            track.missed_frames += 1
            if track.missed_frames > self.config.max_missed_frames:
                track.state = TRACK_EXPIRED
                expired.append(self._tracks.pop(track_id))
            else:
                track.state = TRACK_LOST
                lost.append(track)

        visible = [(self._tracks[matched_dets[i]], i) for i in range(len(detections))]
        return TrackerUpdate(visible=visible, lost=lost, expired=expired)

    def clear(self) -> List[FaceTrack]:
        """Expire every track (e.g. camera stream reset)."""
        expired = self.tracks
        for track in expired:
            track.state = TRACK_EXPIRED
        self._tracks.clear()
        return expired
