#!/usr/bin/env python3
"""Shared ONNX Runtime session + model-file helpers (ROS-independent)."""

from __future__ import annotations

import hashlib
from pathlib import Path


class ModelLoadError(RuntimeError):
    """An ONNX model or execution provider could not be loaded/validated."""


def sha256_file(path: str, chunk_size: int = 1 << 20) -> str:
    digest = hashlib.sha256()
    with open(path, 'rb') as handle:
        for chunk in iter(lambda: handle.read(chunk_size), b''):
            digest.update(chunk)
    return digest.hexdigest()


def create_session(model_path: str, provider: str, intra_op_num_threads: int = 0):
    """Create an ``onnxruntime.InferenceSession`` on exactly ``provider``.

    Never falls back silently to another provider; raises ``ModelLoadError``.
    """
    try:
        import onnxruntime as ort
    except ImportError as exc:
        raise ModelLoadError(f'onnxruntime is not importable: {exc}') from exc

    if not Path(model_path).is_file():
        raise ModelLoadError(f'model file not found: {model_path}')
    available = ort.get_available_providers()
    if provider not in available:
        raise ModelLoadError(
            f'execution provider {provider} not available (available: {available})')

    options = ort.SessionOptions()
    # Dynamic-shape models log benign VerifyOutputSizes warnings when the
    # runtime shape differs from the exported one; keep only errors.
    options.log_severity_level = 3
    if intra_op_num_threads > 0:
        options.intra_op_num_threads = intra_op_num_threads
        options.inter_op_num_threads = 1
    try:
        session = ort.InferenceSession(model_path, sess_options=options, providers=[provider])
    except Exception as exc:
        raise ModelLoadError(f'failed to load {model_path}: {exc}') from exc
    active = session.get_providers()[0]
    if active != provider:
        raise ModelLoadError(f'requested {provider} but session is using {active}')
    return session
