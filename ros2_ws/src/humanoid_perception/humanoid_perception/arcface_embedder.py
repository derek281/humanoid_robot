#!/usr/bin/env python3
"""ArcFace 512-D face embedding on ONNX Runtime (ROS-independent).

Input contract: a 112x112x3 uint8 **BGR** aligned crop from
``face_alignment.align_face``. Preprocessing for the InsightFace
``w600k_r50`` model (graph starts directly with Conv, no in-graph
normalization):

    BGR -> RGB, (pixel - 127.5) / 127.5, NCHW float32 [N, 3, 112, 112]

The raw 512-D output is validated (finite, non-zero) and L2-normalized, so
cosine similarity between two embeddings is their dot product.

Embeddings are biometric data: ``EmbeddingResult`` hides the vector from its
repr, and nothing in this module logs it.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
import time
from typing import List, Optional, Sequence

import numpy as np

from humanoid_perception.onnx_session import create_session, ModelLoadError, sha256_file


ARCFACE_INPUT_SIZE = 112
ARCFACE_EMBEDDING_DIM = 512
ARCFACE_INPUT_MEAN = 127.5
ARCFACE_INPUT_STD = 127.5
ARCFACE_COLOR_ORDER = 'RGB'      # network input order after conversion from BGR
NORM_TOLERANCE = 1e-3

EMBED_OK = 'OK'
EMBED_INVALID_INPUT = 'INVALID_ALIGNED_FACE'
EMBED_BAD_OUTPUT_SHAPE = 'INVALID_OUTPUT_SHAPE'
EMBED_NON_FINITE = 'NON_FINITE_EMBEDDING'
EMBED_ZERO_NORM = 'ZERO_NORM_EMBEDDING'
EMBED_INFERENCE_ERROR = 'INFERENCE_ERROR'


class ModelHashMismatchError(ModelLoadError):
    """The ArcFace model file does not match the expected SHA256."""


@dataclass(frozen=True)
class EmbeddingResult:
    valid: bool
    reason: str
    model_id: str
    model_sha256: str
    latency_ms: float
    embedding: Optional[np.ndarray] = field(default=None, repr=False)   # float32 [512], L2=1
    raw_norm: float = float('nan')


def preprocess_aligned(aligned_faces: Sequence[np.ndarray]) -> np.ndarray:
    """Stack aligned BGR crops into a normalized RGB NCHW float32 tensor."""
    batch = []
    for face in aligned_faces:
        if (not isinstance(face, np.ndarray) or face.dtype != np.uint8
                or face.shape != (ARCFACE_INPUT_SIZE, ARCFACE_INPUT_SIZE, 3)):
            raise ValueError(
                f'aligned face must be uint8 {ARCFACE_INPUT_SIZE}x{ARCFACE_INPUT_SIZE}x3, got '
                f'{getattr(face, "dtype", type(face))} {getattr(face, "shape", None)}')
        rgb = face[:, :, ::-1].astype(np.float32)
        batch.append(((rgb - ARCFACE_INPUT_MEAN) / ARCFACE_INPUT_STD).transpose(2, 0, 1))
    return np.ascontiguousarray(np.stack(batch), dtype=np.float32)


def l2_normalize(vector: np.ndarray):
    """Return ``(normalized float32 vector or None, raw_norm, reason)``."""
    vector = np.asarray(vector, dtype=np.float32).reshape(-1)
    if vector.shape != (ARCFACE_EMBEDDING_DIM,):
        return None, float('nan'), EMBED_BAD_OUTPUT_SHAPE
    if not np.isfinite(vector).all():
        return None, float('nan'), EMBED_NON_FINITE
    norm = float(np.linalg.norm(vector.astype(np.float64)))
    if not norm > 1e-6:
        return None, norm, EMBED_ZERO_NORM
    normalized = (vector / norm).astype(np.float32)
    if abs(float(np.linalg.norm(normalized)) - 1.0) > NORM_TOLERANCE:
        return None, norm, EMBED_ZERO_NORM
    return normalized, norm, EMBED_OK


class ArcFaceEmbedder:
    """Loads the ArcFace model once and reuses the ONNX Runtime session."""

    def __init__(
        self,
        model_path: str,
        execution_provider: str = 'CPUExecutionProvider',
        intra_op_num_threads: int = 0,
        expected_sha256: str = '',
        session=None,
        model_sha256: Optional[str] = None,
    ) -> None:
        self.model_path = str(Path(model_path).expanduser())
        resolved = Path(self.model_path).resolve()
        # model_id names the actual weights behind the production symlink.
        self.model_id = resolved.stem
        if session is None:
            if not resolved.is_file():
                raise ModelLoadError(f'ArcFace model not found: {self.model_path}')
            self.model_sha256 = sha256_file(str(resolved))
        else:
            self.model_sha256 = model_sha256 or ''
        if expected_sha256 and self.model_sha256 != expected_sha256.lower():
            raise ModelHashMismatchError(
                f'ArcFace model SHA256 {self.model_sha256} != expected {expected_sha256}')

        self._session = session if session is not None else create_session(
            str(resolved), execution_provider, intra_op_num_threads)
        self.execution_provider = self._session.get_providers()[0]

        inputs = self._session.get_inputs()
        if len(inputs) != 1:
            raise ModelLoadError(f'expected 1 ArcFace input, got {len(inputs)}')
        shape = list(inputs[0].shape)
        if len(shape) != 4 or list(shape[1:]) != [3, ARCFACE_INPUT_SIZE, ARCFACE_INPUT_SIZE]:
            raise ModelLoadError(f'expected [N, 3, 112, 112] ArcFace input, got {shape}')
        self.input_name = inputs[0].name
        self.batch_dynamic = not isinstance(shape[0], int)
        outputs = self._session.get_outputs()
        if len(outputs) != 1 or outputs[0].shape[-1] != ARCFACE_EMBEDDING_DIM:
            raise ModelLoadError(
                f'expected one [N, {ARCFACE_EMBEDDING_DIM}] output, '
                f'got {[o.shape for o in outputs]}')
        self.output_name = outputs[0].name

    def _invalid(self, reason: str, latency_ms: float = 0.0) -> EmbeddingResult:
        return EmbeddingResult(
            valid=False, reason=reason, model_id=self.model_id,
            model_sha256=self.model_sha256, latency_ms=latency_ms)

    def embed(self, aligned_face: np.ndarray) -> EmbeddingResult:
        return self.embed_batch([aligned_face])[0]

    def embed_batch(self, aligned_faces: Sequence[np.ndarray]) -> List[EmbeddingResult]:
        """Embed several aligned faces; invalid inputs yield invalid results.

        Never raises for bad data; each result carries ``valid`` + ``reason``.
        """
        results: List[Optional[EmbeddingResult]] = [None] * len(aligned_faces)
        good_indices, good_faces = [], []
        for index, face in enumerate(aligned_faces):
            try:
                preprocess_aligned([face])
            except ValueError:
                results[index] = self._invalid(EMBED_INVALID_INPUT)
                continue
            good_indices.append(index)
            good_faces.append(face)
        if not good_faces:
            return results

        start = time.perf_counter()
        try:
            blob = preprocess_aligned(good_faces)
            if self.batch_dynamic:
                raw = self._session.run([self.output_name], {self.input_name: blob})[0]
            else:
                raw = np.concatenate([
                    self._session.run([self.output_name], {self.input_name: blob[i:i + 1]})[0]
                    for i in range(blob.shape[0])])
        except Exception:
            elapsed = (time.perf_counter() - start) * 1000.0
            for index in good_indices:
                results[index] = self._invalid(EMBED_INFERENCE_ERROR, elapsed)
            return results
        latency = (time.perf_counter() - start) * 1000.0 / len(good_faces)

        raw = np.asarray(raw)
        if raw.ndim != 2 or raw.shape[0] != len(good_faces):
            for index in good_indices:
                results[index] = self._invalid(EMBED_BAD_OUTPUT_SHAPE, latency)
            return results

        for row, index in enumerate(good_indices):
            normalized, norm, reason = l2_normalize(raw[row])
            results[index] = EmbeddingResult(
                valid=normalized is not None, reason=reason, model_id=self.model_id,
                model_sha256=self.model_sha256, latency_ms=latency,
                embedding=normalized, raw_norm=norm)
        return results
