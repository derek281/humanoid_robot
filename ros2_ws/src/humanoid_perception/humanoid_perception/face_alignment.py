#!/usr/bin/env python3
"""Five-point ArcFace face alignment (ROS-independent).

SCRFD landmarks (left eye, right eye, nose, left mouth corner, right mouth
corner; "left" = image-left) are mapped onto the standard InsightFace ArcFace
112x112 template with a least-squares similarity transform (Umeyama, closed
form, no random sampling, so it is fully deterministic), then the source image
is warped into a 112x112 canonical crop.

This is not a bounding-box crop: rotation, scale and translation all come
from the landmarks. Geometry that cannot be a plausible frontal-ish face
(collapsed eyes in profile view, mirrored order, huge fit residual) is
rejected with an explicit reason instead of producing a misleading crop.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import math
from typing import Optional

import cv2
import numpy as np


ALIGNED_FACE_SIZE = 112
NUM_LANDMARKS = 5

# InsightFace ArcFace canonical template for 112x112 (x, y).
ARCFACE_TEMPLATE_112 = np.array([
    [38.2946, 51.6963],   # left eye (image-left)
    [73.5318, 51.5014],   # right eye
    [56.0252, 71.7366],   # nose
    [41.5493, 92.3655],   # left mouth corner
    [70.7299, 92.2041],   # right mouth corner
], dtype=np.float64)

DEFAULT_MIN_INTEROCULAR_PX = 4.0
# eye distance / (eye-center to mouth-center distance). The template is
# ~0.87; frontal faces are ~0.8-1.0, strong yaw collapses it toward 0.
DEFAULT_MIN_EYE_MOUTH_RATIO = 0.30
DEFAULT_MAX_EYE_MOUTH_RATIO = 3.0
# RMS landmark fit error after alignment, in 112x112 template pixels.
DEFAULT_MAX_RMS_ERROR_PX = 10.0


# Reasons
ALIGN_OK = 'OK'
ALIGN_BAD_SHAPE = 'INVALID_LANDMARK_SHAPE'
ALIGN_NON_FINITE = 'NON_FINITE_LANDMARKS'
ALIGN_BAD_IMAGE = 'INVALID_IMAGE'
ALIGN_DEGENERATE = 'DEGENERATE_GEOMETRY'
ALIGN_ORDER = 'INVALID_LANDMARK_ORDER'
ALIGN_FIT_ERROR = 'ALIGNMENT_RESIDUAL_TOO_HIGH'


@dataclass(frozen=True)
class AlignmentConfig:
    min_interocular_px: float = DEFAULT_MIN_INTEROCULAR_PX
    min_eye_mouth_ratio: float = DEFAULT_MIN_EYE_MOUTH_RATIO
    max_eye_mouth_ratio: float = DEFAULT_MAX_EYE_MOUTH_RATIO
    max_rms_error_px: float = DEFAULT_MAX_RMS_ERROR_PX


@dataclass(frozen=True)
class AlignmentResult:
    valid: bool
    reason: str
    aligned: Optional[np.ndarray] = field(default=None, repr=False)   # 112x112x3 uint8 BGR
    matrix: Optional[np.ndarray] = None       # 2x3 source -> template
    rms_error_px: float = float('nan')        # template pixels
    scale: float = float('nan')
    rotation_deg: float = float('nan')
    interocular_px: float = float('nan')      # source pixels


def estimate_similarity_transform(src: np.ndarray, dst: np.ndarray) -> np.ndarray:
    """Least-squares similarity (rotation + uniform scale + translation), Umeyama 1991.

    Reflections are never produced: if the best orthogonal fit would be a
    reflection, the closest proper rotation is used and the residual grows.
    Returns a 2x3 float64 matrix mapping ``src`` points to ``dst`` points.
    """
    src = np.asarray(src, dtype=np.float64)
    dst = np.asarray(dst, dtype=np.float64)
    n = src.shape[0]
    src_mean = src.mean(axis=0)
    dst_mean = dst.mean(axis=0)
    src_c = src - src_mean
    dst_c = dst - dst_mean
    src_var = (src_c ** 2).sum() / n
    if not src_var > 0.0:
        raise ValueError('source points have zero variance')
    cov = dst_c.T @ src_c / n
    u, s, vt = np.linalg.svd(cov)
    d = np.ones(2)
    if np.linalg.det(u) * np.linalg.det(vt) < 0:
        d[-1] = -1.0
    rotation = u @ np.diag(d) @ vt
    scale = float((s * d).sum() / src_var)
    translation = dst_mean - scale * rotation @ src_mean
    return np.hstack([scale * rotation, translation[:, None]])


def apply_transform(matrix: np.ndarray, points: np.ndarray) -> np.ndarray:
    points = np.asarray(points, dtype=np.float64)
    return points @ matrix[:, :2].T + matrix[:, 2]


def check_landmarks(landmarks, config: AlignmentConfig = AlignmentConfig()):
    """Return ``(points[5,2] float64 or None, reason, interocular_px)``."""
    try:
        points = np.asarray(landmarks, dtype=np.float64)
    except (TypeError, ValueError):
        return None, ALIGN_BAD_SHAPE, float('nan')
    if points.shape == (2 * NUM_LANDMARKS,):
        points = points.reshape(NUM_LANDMARKS, 2)
    if points.shape != (NUM_LANDMARKS, 2):
        return None, ALIGN_BAD_SHAPE, float('nan')
    if not np.isfinite(points).all():
        return None, ALIGN_NON_FINITE, float('nan')

    left_eye, right_eye, nose, left_mouth, right_mouth = points
    interocular = float(np.linalg.norm(right_eye - left_eye))
    if interocular < config.min_interocular_px:
        return None, ALIGN_DEGENERATE, interocular
    eye_center = (left_eye + right_eye) / 2.0
    mouth_center = (left_mouth + right_mouth) / 2.0
    eye_mouth = float(np.linalg.norm(mouth_center - eye_center))
    if eye_mouth <= 0.0:
        return None, ALIGN_DEGENERATE, interocular
    ratio = interocular / eye_mouth
    if not config.min_eye_mouth_ratio <= ratio <= config.max_eye_mouth_ratio:
        return None, ALIGN_DEGENERATE, interocular

    # Order / handedness: with the eye axis as +x, the mouth must be on the
    # +y (downward) side, i.e. the configuration is not mirrored.
    eye_axis = right_eye - left_eye
    to_mouth = mouth_center - eye_center
    if eye_axis[0] * to_mouth[1] - eye_axis[1] * to_mouth[0] <= 0.0:
        return None, ALIGN_ORDER, interocular
    mouth_axis = right_mouth - left_mouth
    if float(np.dot(mouth_axis, eye_axis)) <= 0.0:
        return None, ALIGN_ORDER, interocular
    return points, ALIGN_OK, interocular


def align_face(
    image: np.ndarray,
    landmarks,
    config: AlignmentConfig = AlignmentConfig(),
    output_size: int = ALIGNED_FACE_SIZE,
) -> AlignmentResult:
    """Warp ``image`` (HxWx3 uint8 BGR) to a canonical ArcFace crop."""
    if (not isinstance(image, np.ndarray) or image.dtype != np.uint8 or image.ndim != 3
            or image.shape[2] != 3 or image.shape[0] < 1 or image.shape[1] < 1):
        return AlignmentResult(valid=False, reason=ALIGN_BAD_IMAGE)

    points, reason, interocular = check_landmarks(landmarks, config)
    if points is None:
        return AlignmentResult(valid=False, reason=reason, interocular_px=interocular)

    template = ARCFACE_TEMPLATE_112 * (output_size / ALIGNED_FACE_SIZE)
    try:
        matrix = estimate_similarity_transform(points, template)
    except (ValueError, np.linalg.LinAlgError):
        return AlignmentResult(valid=False, reason=ALIGN_DEGENERATE, interocular_px=interocular)
    if not np.isfinite(matrix).all():
        return AlignmentResult(valid=False, reason=ALIGN_DEGENERATE, interocular_px=interocular)

    scale = float(math.hypot(matrix[0, 0], matrix[1, 0]))
    rotation = float(math.degrees(math.atan2(matrix[1, 0], matrix[0, 0])))
    residual = apply_transform(matrix, points) - template
    rms = float(np.sqrt((residual ** 2).sum(axis=1).mean()) * ALIGNED_FACE_SIZE / output_size)
    if rms > config.max_rms_error_px:
        return AlignmentResult(
            valid=False, reason=ALIGN_FIT_ERROR, matrix=matrix, rms_error_px=rms,
            scale=scale, rotation_deg=rotation, interocular_px=interocular)

    aligned = cv2.warpAffine(
        image, matrix, (output_size, output_size),
        flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=(0, 0, 0))
    return AlignmentResult(
        valid=True, reason=ALIGN_OK, aligned=aligned, matrix=matrix, rms_error_px=rms,
        scale=scale, rotation_deg=rotation, interocular_px=interocular)
