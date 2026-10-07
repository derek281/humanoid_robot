#!/usr/bin/env python3
"""Face identity readiness gate (ROS-independent).

States (fail-closed):

    BLOCKED    model missing / hash mismatch / not loaded, database
               unavailable, schema unsupported, integrity check failed,
               revision unreadable                 -> identity_use_allowed = False
    NOT_READY  starting up, or no fresh detector input
                                                   -> identity_use_allowed = False
    DEGRADED   duplicate-identity conflict, or enabled embeddings from an
               incompatible model present          -> identity_use_allowed = False
               (unless allow_identity_when_degraded is explicitly enabled)
    READY      everything verified                 -> identity_use_allowed = True

Readiness only gates *named identity exposure*. It is observation context
and never authorizes robot motion.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import os
import time
from typing import List, Optional, Tuple

from humanoid_perception.face_identity_db import (
    DatabaseUnavailableError, FaceDatabaseError, FaceIdentityDB, SCHEMA_VERSION)
from humanoid_perception.onnx_session import sha256_file


READY = 'READY'
NOT_READY = 'NOT_READY'
DEGRADED = 'DEGRADED'
BLOCKED = 'BLOCKED'


@dataclass(frozen=True)
class ReadinessInputs:
    model_loaded: bool = False
    model_file_ok: bool = False
    model_hash_ok: bool = False
    model_error: str = ''
    database_ok: bool = False
    schema_ok: bool = False
    integrity_ok: bool = False
    revision_ok: bool = False
    database_error: str = ''
    input_ok: bool = False
    input_error: str = 'no detector input yet'
    incompatible_embedding_count: int = 0
    duplicate_person_ids: Tuple[str, ...] = ()
    active_track_count: int = 0
    known_track_count: int = 0
    database_revision: int = -1
    enabled_person_count: int = 0
    compatible_embedding_count: int = 0


@dataclass(frozen=True)
class ReadinessStatus:
    state: str
    identity_use_allowed: bool
    reason: str
    model_ok: bool
    model_match_ok: bool
    database_ok: bool
    schema_ok: bool
    integrity_ok: bool
    conflict_detected: bool
    inputs: ReadinessInputs = field(repr=False, default_factory=ReadinessInputs)


def evaluate_readiness(inputs: ReadinessInputs,
                       allow_identity_when_degraded: bool = False) -> ReadinessStatus:
    blocked: List[str] = []
    if not inputs.model_file_ok:
        blocked.append(f'ArcFace model missing ({inputs.model_error})')
    elif not inputs.model_hash_ok:
        blocked.append(f'ArcFace model hash mismatch ({inputs.model_error})')
    elif not inputs.model_loaded:
        blocked.append(f'ArcFace model not loaded ({inputs.model_error})')
    if not inputs.database_ok:
        blocked.append(f'database unavailable ({inputs.database_error})')
    else:
        if not inputs.schema_ok:
            blocked.append(f'database schema unsupported ({inputs.database_error})')
        if not inputs.integrity_ok:
            blocked.append(f'database integrity check failed ({inputs.database_error})')
        if not inputs.revision_ok:
            blocked.append('database revision unreadable')

    conflict = bool(inputs.duplicate_person_ids)
    degraded: List[str] = []
    if conflict:
        degraded.append(f'duplicate identity on separate faces: '
                        f'{",".join(inputs.duplicate_person_ids)}')
    if inputs.incompatible_embedding_count:
        degraded.append(f'{inputs.incompatible_embedding_count} enabled embeddings from an '
                        'incompatible model (re-enroll or revoke)')

    model_ok = inputs.model_file_ok and inputs.model_loaded
    common = dict(model_ok=model_ok, model_match_ok=inputs.model_hash_ok,
                  database_ok=inputs.database_ok, schema_ok=inputs.schema_ok,
                  integrity_ok=inputs.integrity_ok, conflict_detected=conflict, inputs=inputs)
    if blocked:
        return ReadinessStatus(BLOCKED, False, '; '.join(blocked), **common)
    if not inputs.input_ok:
        return ReadinessStatus(NOT_READY, False, inputs.input_error, **common)
    if degraded:
        return ReadinessStatus(DEGRADED, bool(allow_identity_when_degraded),
                               '; '.join(degraded), **common)
    return ReadinessStatus(READY, True, 'all identity checks passed', **common)


class ModelIntegrityMonitor:
    """Watches the ArcFace model file; re-hashes only when size/mtime change."""

    def __init__(self, model_path: str, expected_sha256: str, loaded_sha256: str = '',
                 check_interval_sec: float = 10.0) -> None:
        self.model_path = model_path
        self.expected_sha256 = (expected_sha256 or '').lower()
        self.loaded_sha256 = (loaded_sha256 or '').lower()
        self.check_interval_sec = float(check_interval_sec)
        self._last_check = -1e9
        self._signature: Optional[Tuple[int, int, str]] = None
        self._file_sha = ''
        self.file_ok = False
        self.hash_ok = False
        self.error = 'not checked'

    def check(self, force: bool = False) -> Tuple[bool, bool, str]:
        now = time.monotonic()
        if not force and now - self._last_check < self.check_interval_sec:
            return self.file_ok, self.hash_ok, self.error
        self._last_check = now
        try:
            real = os.path.realpath(self.model_path)
            stat = os.stat(real)
        except OSError as exc:
            self.file_ok, self.hash_ok, self.error = False, False, str(exc)
            self._signature = None
            return self.file_ok, self.hash_ok, self.error
        signature = (stat.st_size, stat.st_mtime_ns, real)
        if signature != self._signature:
            try:
                self._file_sha = sha256_file(real)
            except OSError as exc:
                self.file_ok, self.hash_ok, self.error = False, False, str(exc)
                return self.file_ok, self.hash_ok, self.error
            self._signature = signature
        self.file_ok = True
        if not self.expected_sha256:
            self.hash_ok, self.error = False, 'expected_arcface_sha256 is not configured'
        elif self._file_sha != self.expected_sha256:
            self.hash_ok, self.error = False, f'file {self._file_sha[:12]} != expected ' \
                                              f'{self.expected_sha256[:12]}'
        elif self.loaded_sha256 and self.loaded_sha256 != self._file_sha:
            self.hash_ok, self.error = False, 'model file changed since it was loaded'
        else:
            self.hash_ok, self.error = True, ''
        return self.file_ok, self.hash_ok, self.error


class DatabaseHealthMonitor:
    """Schema / revision / periodic SQLite quick_check on the identity DB."""

    def __init__(self, db: Optional[FaceIdentityDB], integrity_interval_sec: float = 600.0,
                 check_interval_sec: float = 2.0) -> None:
        self.db = db
        self.integrity_interval_sec = float(integrity_interval_sec)
        self.check_interval_sec = float(check_interval_sec)
        self._last_check = -1e9
        self._last_integrity = -1e9
        self.database_ok = False
        self.schema_ok = False
        self.integrity_ok = False
        self.revision_ok = False
        self.revision = -1
        self.error = 'not checked'

    def check(self, force: bool = False):
        now = time.monotonic()
        if not force and now - self._last_check < self.check_interval_sec:
            return self
        self._last_check = now
        if self.db is None:
            self.database_ok = self.schema_ok = self.integrity_ok = self.revision_ok = False
            self.error = 'no database configured'
            return self
        try:
            # An open SQLite handle keeps working on a deleted/moved file, so
            # check that the shared path itself still exists.
            if not os.path.exists(self.db.path):
                raise DatabaseUnavailableError(f'database file missing: {self.db.path}')
            if not self.db.is_open:
                self.db.reopen()
            version = self.db.schema_version()
            self.database_ok = True
            self.schema_ok = version == SCHEMA_VERSION
            try:
                self.revision = self.db.revision()
                self.revision_ok = True
            except FaceDatabaseError:
                self.revision_ok = False
            if force or now - self._last_integrity >= self.integrity_interval_sec \
                    or not self.integrity_ok:
                ok, messages = self.db.integrity_check(full=False)
                self.integrity_ok = ok
                self._last_integrity = now
                self.error = '' if ok else '; '.join(messages[:3])
            else:
                self.error = ''
            if not self.schema_ok:
                self.error = f'schema v{version}, supported v{SCHEMA_VERSION}'
        except FaceDatabaseError as exc:
            self.database_ok = self.schema_ok = self.integrity_ok = self.revision_ok = False
            self.error = f'{type(exc).__name__}: {exc}'
            try:
                self.db.close()
            except Exception:
                pass
        return self
