#!/usr/bin/env python3
"""Explicit face enrollment logic (ROS-independent).

Enrollment only ever happens through an explicit operator request:

    request -> selected face sample (aligned, quality-checked, embedded)
            -> model compatibility -> quality gate -> person checks
            -> duplicate-identity check -> database insert

Nothing in the perception pipeline calls ``enroll`` on its own; faces that
are merely seen are never added to the database.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Optional

import numpy as np

from humanoid_perception.face_embedding_pipeline import FaceSample
from humanoid_perception.face_identity_db import (
    DatabaseStats,
    EmbeddingValidationError,
    FaceDatabaseError,
    FaceIdentityDB,
    PersonDisabledError,
    RecordNotFoundError,
)


# Provisional, UNCALIBRATED: a new sample whose similarity to another person's
# enabled embedding reaches this value would plausibly be recognized as that
# person, so it is refused unless the operator explicitly overrides.
DEFAULT_DUPLICATE_CONFLICT_THRESHOLD = 0.50

ENROLLED = 'ENROLLED'
PERSON_NOT_FOUND = 'PERSON_NOT_FOUND'
PERSON_DISABLED = 'PERSON_DISABLED'
NO_FACE = 'NO_FACE'
MULTIPLE_FACES = 'MULTIPLE_FACES'
TRACK_NOT_FOUND = 'TRACK_NOT_FOUND'
SAMPLE_TOO_OLD = 'SAMPLE_TOO_OLD'
LOW_QUALITY = 'LOW_QUALITY'
INVALID_EMBEDDING = 'INVALID_EMBEDDING'
MODEL_MISMATCH = 'MODEL_MISMATCH'
DUPLICATE_CONFLICT = 'DUPLICATE_CONFLICT'
DATABASE_ERROR = 'DATABASE_ERROR'


@dataclass(frozen=True)
class EnrollmentOutcome:
    code: str
    message: str
    embedding_id: str = ''
    conflicting_person_id: str = ''
    conflict_similarity: float = 0.0
    quality_score: float = 0.0
    database_revision: int = -1
    track_id: int = 0                 # set by the caller that selected the face

    @property
    def success(self) -> bool:
        return self.code == ENROLLED


class FaceEnrollmentService:
    """Explicit enrollment / administration on top of ``FaceIdentityDB``."""

    def __init__(self, db: FaceIdentityDB, model_id: str, model_sha256: str,
                 duplicate_conflict_threshold: float = DEFAULT_DUPLICATE_CONFLICT_THRESHOLD,
                 source_robot: str = '') -> None:
        self.db = db
        self.model_id = model_id
        self.model_sha256 = model_sha256
        self.duplicate_conflict_threshold = float(duplicate_conflict_threshold)
        self.source_robot = source_robot

    def create_person(self, display_name: str, metadata: Optional[Dict] = None,
                      requested_by: str = '') -> str:
        return self.db.create_person(display_name, metadata, requested_by, self.source_robot)

    def set_person_enabled(self, person_id: str, enabled: bool, reason: str = '',
                           requested_by: str = '') -> int:
        return self.db.set_person_enabled(person_id, enabled, reason, requested_by,
                                          self.source_robot)

    def revoke_embedding(self, embedding_id: str, reason: str = '',
                         requested_by: str = '') -> int:
        return self.db.revoke_embedding(embedding_id, reason, requested_by, self.source_robot)

    def stats(self) -> DatabaseStats:
        return self.db.stats()

    def find_conflict(self, person_id: str, embedding: np.ndarray):
        """Return ``(other_person_id, similarity)`` of the closest other person, if any.

        Compares against every enabled, model-compatible embedding of other
        persons (including currently disabled persons, who may be re-enabled).
        """
        best_person, best_score = '', -1.0
        for record in self.db.list_embeddings(include_disabled=False):
            if record.person_id == person_id or record.model_sha256 != self.model_sha256:
                continue
            score = float(record.embedding @ embedding)
            if score > best_score:
                best_person, best_score = record.person_id, score
        return best_person, best_score

    def enroll(self, person_id: str, sample: FaceSample, source_camera: str = '',
               requested_by: str = '', override_conflict: bool = False) -> EnrollmentOutcome:
        quality = sample.quality
        if not quality.passed:
            return EnrollmentOutcome(
                LOW_QUALITY, f'face sample rejected: {", ".join(quality.reasons)}',
                quality_score=quality.score)
        embedding = sample.embedding
        if embedding is None or not embedding.valid:
            reason = embedding.reason if embedding is not None else 'no embedding'
            return EnrollmentOutcome(INVALID_EMBEDDING, f'invalid embedding: {reason}',
                                     quality_score=quality.score)
        if embedding.model_sha256 != self.model_sha256:
            return EnrollmentOutcome(
                MODEL_MISMATCH,
                f'sample model {embedding.model_id} does not match service model {self.model_id}',
                quality_score=quality.score)

        try:
            person = self.db.get_person(person_id)
            if person is None:
                return EnrollmentOutcome(PERSON_NOT_FOUND, f'unknown person_id {person_id}',
                                         quality_score=quality.score)
            if not person.enabled:
                return EnrollmentOutcome(PERSON_DISABLED, f'person {person_id} is disabled',
                                         quality_score=quality.score)

            other, similarity = self.find_conflict(person_id, embedding.embedding)
            conflict = bool(other) and similarity >= self.duplicate_conflict_threshold
            if conflict and not override_conflict:
                return EnrollmentOutcome(
                    DUPLICATE_CONFLICT,
                    f'sample is similar to existing person {other} '
                    f'(similarity {similarity:.3f} >= {self.duplicate_conflict_threshold:.2f}); '
                    'resolve explicitly (wrong person? disable the other identity? '
                    'or re-request with override_conflict)',
                    conflicting_person_id=other, conflict_similarity=similarity,
                    quality_score=quality.score, database_revision=self.db.revision())

            details = {'quality_reasons': list(quality.reasons),
                       'alignment_rms_px': round(quality.alignment_rms_px, 3),
                       'face_size_px': round(quality.face_size_px, 1)}
            if conflict:
                details.update({'conflict_override': True, 'conflicting_person_id': other,
                                'conflict_similarity': round(similarity, 4)})
            embedding_id = self.db.add_embedding(
                person_id, embedding.embedding, embedding.model_id, embedding.model_sha256,
                quality_score=quality.score, source_robot=self.source_robot,
                source_camera=source_camera, requested_by=requested_by, details=details)
            return EnrollmentOutcome(
                ENROLLED, f'enrolled sample for {person_id}', embedding_id=embedding_id,
                conflicting_person_id=other if conflict else '',
                conflict_similarity=similarity if conflict else 0.0,
                quality_score=quality.score, database_revision=self.db.revision())
        except RecordNotFoundError as exc:
            return EnrollmentOutcome(PERSON_NOT_FOUND, str(exc), quality_score=quality.score)
        except PersonDisabledError as exc:
            return EnrollmentOutcome(PERSON_DISABLED, str(exc), quality_score=quality.score)
        except EmbeddingValidationError as exc:
            return EnrollmentOutcome(INVALID_EMBEDDING, str(exc), quality_score=quality.score)
        except FaceDatabaseError as exc:
            return EnrollmentOutcome(DATABASE_ERROR, str(exc), quality_score=quality.score)
