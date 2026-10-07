#!/usr/bin/env python3
"""Face sample quality scoring (ROS-independent).

The score is a simple, explainable heuristic in [0, 1] (mean of detection
confidence, face size, sharpness and alignment-fit components). It is used to
gate enrollment and to skip recognition on unusable faces. It is NOT a
calibrated biometric quality measure.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional, Tuple

import cv2
import numpy as np

from humanoid_perception.face_alignment import AlignmentResult


@dataclass(frozen=True)
class QualityConfig:
    min_detection_confidence: float = 0.50
    min_face_size_px: float = 32.0          # shorter bbox side, source pixels
    good_face_size_px: float = 112.0
    min_sharpness: float = 15.0             # Laplacian variance of the aligned crop
    good_sharpness: float = 150.0
    max_alignment_rms_px: float = 10.0
    min_quality_score: float = 0.0


# Enrollment is stricter than live recognition: a bad template hurts every
# later match for that person.
ENROLLMENT_QUALITY = QualityConfig(
    min_detection_confidence=0.70, min_face_size_px=48.0, min_sharpness=25.0,
    max_alignment_rms_px=6.0, min_quality_score=0.55)
RECOGNITION_QUALITY = QualityConfig()


@dataclass(frozen=True)
class FaceQuality:
    score: float
    passed: bool
    reasons: Tuple[str, ...]
    detection_confidence: float
    face_size_px: float
    sharpness: float
    alignment_rms_px: float


def sharpness(aligned_face: np.ndarray) -> float:
    gray = cv2.cvtColor(aligned_face, cv2.COLOR_BGR2GRAY)
    return float(cv2.Laplacian(gray, cv2.CV_64F).var())


def assess_quality(detection_confidence: float, bbox, alignment: Optional[AlignmentResult],
                   config: QualityConfig = RECOGNITION_QUALITY) -> FaceQuality:
    bbox = np.asarray(bbox, dtype=np.float64)
    face_size = float(min(bbox[2] - bbox[0], bbox[3] - bbox[1]))
    reasons = []
    if alignment is None or not alignment.valid:
        reasons.append(f'ALIGNMENT_FAILED:{alignment.reason if alignment else "MISSING"}')
        return FaceQuality(0.0, False, tuple(reasons), float(detection_confidence),
                           face_size, 0.0, float('nan'))

    sharp = sharpness(alignment.aligned)
    rms = float(alignment.rms_error_px)
    if detection_confidence < config.min_detection_confidence:
        reasons.append('LOW_DETECTION_CONFIDENCE')
    if face_size < config.min_face_size_px:
        reasons.append('FACE_TOO_SMALL')
    if sharp < config.min_sharpness:
        reasons.append('TOO_BLURRY')
    if rms > config.max_alignment_rms_px:
        reasons.append('POOR_ALIGNMENT')

    components = (
        float(np.clip((detection_confidence - 0.5) / 0.4, 0.0, 1.0)),
        float(np.clip(face_size / config.good_face_size_px, 0.0, 1.0)),
        float(np.clip(sharp / config.good_sharpness, 0.0, 1.0)),
        float(np.clip(1.0 - rms / max(config.max_alignment_rms_px, 1e-6), 0.0, 1.0)),
    )
    score = float(np.mean(components))
    if score < config.min_quality_score:
        reasons.append('LOW_QUALITY_SCORE')
    return FaceQuality(score, not reasons, tuple(reasons), float(detection_confidence),
                       face_size, sharp, rms)
