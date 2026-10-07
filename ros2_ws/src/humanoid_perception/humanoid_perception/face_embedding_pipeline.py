#!/usr/bin/env python3
"""Detected face -> alignment -> quality -> ArcFace embedding (ROS-independent).

Shared by explicit enrollment and live recognition so both produce
embeddings through exactly the same preprocessing.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import time
from typing import List, Optional, Sequence

import numpy as np

from humanoid_perception.arcface_embedder import ArcFaceEmbedder, EmbeddingResult
from humanoid_perception.face_alignment import AlignmentConfig, AlignmentResult, align_face
from humanoid_perception.face_quality import (
    assess_quality, FaceQuality, QualityConfig, RECOGNITION_QUALITY)


@dataclass(frozen=True)
class FaceInput:
    """Geometry of one detected face in source-image pixels."""

    bbox: np.ndarray                 # [4] x1, y1, x2, y2
    landmarks: np.ndarray            # [5, 2]
    confidence: float


@dataclass(frozen=True)
class FaceSample:
    alignment: AlignmentResult = field(repr=False)
    quality: FaceQuality
    embedding: Optional[EmbeddingResult]       # None when quality/alignment failed
    alignment_ms: float

    @property
    def usable(self) -> bool:
        return self.embedding is not None and self.embedding.valid


def extract_face_samples(
    image: np.ndarray,
    faces: Sequence[FaceInput],
    embedder: ArcFaceEmbedder,
    quality_config: QualityConfig = RECOGNITION_QUALITY,
    alignment_config: AlignmentConfig = AlignmentConfig(),
) -> List[FaceSample]:
    """Align, quality-gate and (batch-)embed faces from one image."""
    staged = []
    for face in faces:
        start = time.perf_counter()
        alignment = align_face(image, face.landmarks, alignment_config)
        elapsed = (time.perf_counter() - start) * 1000.0
        quality = assess_quality(face.confidence, face.bbox, alignment, quality_config)
        staged.append((alignment, quality, elapsed))

    to_embed = [i for i, (_, quality, _) in enumerate(staged) if quality.passed]
    embeddings = embedder.embed_batch([staged[i][0].aligned for i in to_embed]) if to_embed \
        else []
    by_index = dict(zip(to_embed, embeddings))
    return [
        FaceSample(alignment=alignment, quality=quality, embedding=by_index.get(i),
                   alignment_ms=elapsed)
        for i, (alignment, quality, elapsed) in enumerate(staged)
    ]
