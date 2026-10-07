#!/usr/bin/env python3
"""Debug drawing for SCRFD face detections (ROS-independent, optional)."""

from __future__ import annotations

from typing import Iterable, Optional

import cv2
import numpy as np

from humanoid_perception.scrfd_detector import FaceDetection


BOX_COLOR_BGR = (0, 255, 0)
# left eye, right eye, nose, left mouth corner, right mouth corner
LANDMARK_COLORS_BGR = (
    (255, 0, 0),
    (0, 0, 255),
    (0, 255, 255),
    (255, 0, 255),
    (255, 255, 0),
)


def draw_face_detections(
    image: np.ndarray,
    detections: Iterable[FaceDetection],
    status_text: Optional[str] = None,
    copy: bool = True,
) -> np.ndarray:
    """Draw boxes, confidences and the five landmarks onto a BGR image."""
    canvas = image.copy() if copy else image
    height, width = canvas.shape[:2]
    thickness = max(1, int(round(min(width, height) / 400)))
    font_scale = max(0.4, min(width, height) / 1200)
    radius = max(2, thickness + 1)

    for detection in detections:
        x1, y1, x2, y2 = (int(round(v)) for v in detection.bbox)
        cv2.rectangle(canvas, (x1, y1), (x2, y2), BOX_COLOR_BGR, thickness)
        cv2.putText(
            canvas, f'face {detection.confidence:.2f}', (x1, max(12, y1 - 6)),
            cv2.FONT_HERSHEY_SIMPLEX, font_scale, BOX_COLOR_BGR, thickness, cv2.LINE_AA)
        for (px, py), color in zip(detection.landmarks, LANDMARK_COLORS_BGR):
            cv2.circle(canvas, (int(round(px)), int(round(py))), radius, color, -1, cv2.LINE_AA)

    if status_text:
        cv2.putText(
            canvas, status_text, (8, int(24 * font_scale / 0.5)),
            cv2.FONT_HERSHEY_SIMPLEX, font_scale, (0, 0, 0), thickness + 2, cv2.LINE_AA)
        cv2.putText(
            canvas, status_text, (8, int(24 * font_scale / 0.5)),
            cv2.FONT_HERSHEY_SIMPLEX, font_scale, (255, 255, 255), thickness, cv2.LINE_AA)
    return canvas


def draw_face_observations(image: np.ndarray, observations, status_text: Optional[str] = None,
                           copy: bool = True) -> np.ndarray:
    """Draw tracked faces with track id and gated identity (debug only).

    Names appear only when the observation itself allows identity use.
    """
    canvas = image.copy() if copy else image
    height, width = canvas.shape[:2]
    thickness = max(1, int(round(min(width, height) / 400)))
    font_scale = max(0.4, min(width, height) / 1200)
    for obs in observations:
        x1, y1, x2, y2 = (int(round(v)) for v in obs.bbox)
        color = (0, 200, 0) if obs.identity_use_allowed else (0, 200, 255)
        label = (f'#{obs.track_id} {obs.display_name}' if obs.identity_use_allowed
                 else f'#{obs.track_id} {obs.stable_identity_state}')
        cv2.rectangle(canvas, (x1, y1), (x2, y2), color, thickness)
        cv2.putText(canvas, label, (x1, max(12, y1 - 6)), cv2.FONT_HERSHEY_SIMPLEX,
                    font_scale, color, thickness, cv2.LINE_AA)
        for (px, py), lm_color in zip(np.asarray(obs.landmarks).reshape(5, 2),
                                      LANDMARK_COLORS_BGR):
            cv2.circle(canvas, (int(round(px)), int(round(py))), thickness + 1, lm_color, -1)
    if status_text:
        cv2.putText(canvas, status_text, (8, int(24 * font_scale / 0.5)),
                    cv2.FONT_HERSHEY_SIMPLEX, font_scale, (255, 255, 255), thickness, cv2.LINE_AA)
    return canvas
