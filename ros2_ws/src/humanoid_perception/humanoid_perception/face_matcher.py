#!/usr/bin/env python3
"""Revision-cached identity gallery + cosine matching (ROS-independent).

The gallery is an in-memory matrix of enabled, model-compatible embeddings
of enabled persons. It is reloaded only when ``database_revision`` changes
(checked at most every ``revision_poll_interval_sec``), so the SQLite file is
not queried per frame.

Embeddings produced by a different ArcFace model (different SHA256) are
never compared; they are counted as incompatible and reported upward.

Person scoring is modular (``PERSON_SCORE_POLICIES``); the initial policy is
the maximum similarity over a person's enabled samples. Identities are never
averaged together.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import threading
import time
from typing import Callable, Dict, List, Optional

import numpy as np

from humanoid_perception.face_identity_db import (
    EMBEDDING_DIM, FaceDatabaseError, FaceIdentityDB, SCHEMA_VERSION)


def _max_policy(scores: np.ndarray) -> float:
    return float(scores.max())


def _mean_top2_policy(scores: np.ndarray) -> float:
    top = np.sort(scores)[-2:]
    return float(top.mean())


PERSON_SCORE_POLICIES: Dict[str, Callable[[np.ndarray], float]] = {
    'max': _max_policy,
    'mean_top2': _mean_top2_policy,
}


# Match status (inputs to the recognition policy)
MATCH_OK = 'OK'
MATCH_DATABASE_EMPTY = 'DATABASE_EMPTY'
MATCH_NO_VALID_EMBEDDINGS = 'NO_VALID_EMBEDDINGS'
MATCH_MODEL_MISMATCH = 'MODEL_MISMATCH'
MATCH_DATABASE_UNAVAILABLE = 'DATABASE_UNAVAILABLE'
MATCH_INVALID_QUERY = 'INVALID_QUERY_EMBEDDING'


@dataclass(frozen=True)
class MatchResult:
    status: str
    best_person_id: str = ''
    best_display_name: str = ''
    best_score: float = float('nan')
    second_person_id: str = ''
    second_score: float = float('nan')
    database_revision: int = -1
    matching_ms: float = 0.0


@dataclass
class GalleryState:
    """Snapshot of what the matcher currently holds (for readiness/diagnostics)."""

    available: bool = False
    error: str = 'not loaded'
    database_revision: int = -1
    schema_version: int = -1
    enabled_person_count: int = 0
    compatible_embedding_count: int = 0
    incompatible_embedding_count: int = 0
    matchable_person_count: int = 0
    loaded_monotonic: float = 0.0
    person_ids: List[str] = field(default_factory=list)


class FaceMatcher:
    """Thread-safe revision-cached gallery and matcher."""

    def __init__(self, db: Optional[FaceIdentityDB], model_sha256: str,
                 person_score_policy: str = 'max',
                 revision_poll_interval_sec: float = 1.0) -> None:
        if person_score_policy not in PERSON_SCORE_POLICIES:
            raise ValueError(f'unknown person_score_policy {person_score_policy!r}; '
                             f'choose from {sorted(PERSON_SCORE_POLICIES)}')
        self.db = db
        self.model_sha256 = model_sha256
        self.policy_name = person_score_policy
        self._policy = PERSON_SCORE_POLICIES[person_score_policy]
        self.revision_poll_interval_sec = float(revision_poll_interval_sec)
        self._lock = threading.Lock()
        self._state = GalleryState()
        self._matrix = np.zeros((0, EMBEDDING_DIM), np.float32)
        self._row_person: np.ndarray = np.zeros((0,), dtype=object)
        self._person_rows: Dict[str, np.ndarray] = {}
        self._display_names: Dict[str, str] = {}
        self._last_poll = -1e9

    # ------------------------------------------------------------------
    # Cache maintenance
    # ------------------------------------------------------------------

    @property
    def state(self) -> GalleryState:
        with self._lock:
            return GalleryState(**{**self._state.__dict__,
                                   'person_ids': list(self._state.person_ids)})

    def _mark_unavailable(self, error: str) -> None:
        # Fail closed: drop the cached gallery so stale identities cannot match.
        self._state = GalleryState(available=False, error=error)
        self._matrix = np.zeros((0, EMBEDDING_DIM), np.float32)
        self._row_person = np.zeros((0,), dtype=object)
        self._person_rows = {}
        self._display_names = {}

    def invalidate(self, error: str) -> None:
        """Drop the cached gallery (e.g. the health monitor lost the database)."""
        with self._lock:
            self._mark_unavailable(error)
            self._last_poll = -1e9

    def refresh(self, force: bool = False) -> bool:
        """Reload the gallery if the DB revision changed. Returns True on reload."""
        now = time.monotonic()
        with self._lock:
            if not force and now - self._last_poll < self.revision_poll_interval_sec:
                return False
            self._last_poll = now
            if self.db is None:
                self._mark_unavailable('no database configured')
                return False
            try:
                if not self.db.is_open:
                    self.db.reopen()
                revision = self.db.revision()
                if (not force and self._state.available
                        and revision == self._state.database_revision):
                    return False
                snapshot = self.db.gallery_snapshot()
            except FaceDatabaseError as exc:
                self._mark_unavailable(f'{type(exc).__name__}: {exc}')
                try:
                    self.db.close()       # reopen on the next poll
                except Exception:
                    pass
                return False

            compatible = [r for r in snapshot.records if r.model_sha256 == self.model_sha256]
            incompatible = len(snapshot.records) - len(compatible)
            if compatible:
                matrix = np.stack([r.embedding for r in compatible]).astype(np.float32)
                norms = np.linalg.norm(matrix, axis=1)
                if not (np.isfinite(matrix).all() and np.all(np.abs(norms - 1.0) < 1e-3)):
                    self._mark_unavailable('gallery contains invalid embeddings')
                    return False
            else:
                matrix = np.zeros((0, EMBEDDING_DIM), np.float32)
            row_person = np.array([r.person_id for r in compatible], dtype=object)
            person_rows = {pid: np.flatnonzero(row_person == pid)
                           for pid in dict.fromkeys(row_person.tolist())}

            self._matrix = matrix
            self._row_person = row_person
            self._person_rows = person_rows
            self._display_names = dict(snapshot.display_names)
            self._state = GalleryState(
                available=True, error='', database_revision=snapshot.database_revision,
                schema_version=snapshot.schema_version,
                enabled_person_count=snapshot.enabled_person_count,
                compatible_embedding_count=len(compatible),
                incompatible_embedding_count=incompatible,
                matchable_person_count=len(person_rows), loaded_monotonic=now,
                person_ids=list(person_rows))
            return True

    def has_person(self, person_id: str) -> bool:
        with self._lock:
            return person_id in self._person_rows

    def display_name(self, person_id: str) -> str:
        with self._lock:
            return self._display_names.get(person_id, '')

    # ------------------------------------------------------------------
    # Matching
    # ------------------------------------------------------------------

    def match(self, query, query_model_sha256: str) -> MatchResult:
        start = time.perf_counter()

        def done(status, **kwargs):
            return MatchResult(status=status, database_revision=revision,
                               matching_ms=(time.perf_counter() - start) * 1000.0, **kwargs)

        with self._lock:
            state = self._state
            revision = state.database_revision
            if not state.available:
                return done(MATCH_DATABASE_UNAVAILABLE)
            if query_model_sha256 != self.model_sha256:
                return done(MATCH_MODEL_MISMATCH)
            vector = np.asarray(query, dtype=np.float32) if query is not None else None
            if (vector is None or vector.shape != (EMBEDDING_DIM,)
                    or not np.isfinite(vector).all()
                    or abs(float(np.linalg.norm(vector)) - 1.0) > 1e-3):
                return done(MATCH_INVALID_QUERY)
            if state.enabled_person_count == 0:
                return done(MATCH_DATABASE_EMPTY)
            if not self._person_rows:
                return done(MATCH_NO_VALID_EMBEDDINGS)

            similarities = self._matrix @ vector
            scored = sorted(
                ((self._policy(similarities[rows]), pid)
                 for pid, rows in self._person_rows.items()),
                key=lambda item: (-item[0], item[1]))
            best_score, best_pid = scored[0]
            second_score, second_pid = scored[1] if len(scored) > 1 else (float('nan'), '')
            return done(
                MATCH_OK, best_person_id=best_pid,
                best_display_name=self._display_names.get(best_pid, ''),
                best_score=best_score, second_person_id=second_pid, second_score=second_score)


def schema_supported(version: int) -> bool:
    return version == SCHEMA_VERSION
