#!/usr/bin/env python3
"""Per-frame KNOWN / UNKNOWN decision policy (ROS-independent).

A face is KNOWN only if BOTH hold:

    best_score >= recognition_threshold
    best_score - second_best_score >= margin_threshold

where second_best_score is the best score of a *different* person (0.0 when
the gallery holds only one person). Being the nearest candidate is never
enough on its own. For every non-KNOWN result person_id and display_name are
empty: unknown people are never given a name.

The default thresholds are PROVISIONAL and UNCALIBRATED. They must be
replaced by values from a FAR/FRR qualification on the target robots'
cameras before identity is relied upon.
"""

from __future__ import annotations

from dataclasses import dataclass
import math

from humanoid_perception.face_matcher import (
    MATCH_DATABASE_EMPTY,
    MATCH_DATABASE_UNAVAILABLE,
    MATCH_INVALID_QUERY,
    MATCH_MODEL_MISMATCH,
    MATCH_NO_VALID_EMBEDDINGS,
    MATCH_OK,
    MatchResult,
)


# UNCALIBRATED. Raised from 0.50 after live validation: on the WSL test image
# set, different people reached 0.53-0.64 cosine similarity with w600k_r50.
PROVISIONAL_RECOGNITION_THRESHOLD = 0.65
PROVISIONAL_MARGIN_THRESHOLD = 0.08        # UNCALIBRATED

KNOWN = 'KNOWN'
UNKNOWN = 'UNKNOWN'

REASON_KNOWN = 'KNOWN'
REASON_BELOW_THRESHOLD = 'UNKNOWN_BELOW_THRESHOLD'
REASON_LOW_MARGIN = 'UNKNOWN_LOW_MARGIN'
REASON_DATABASE_EMPTY = 'UNKNOWN_DATABASE_EMPTY'
REASON_NO_VALID_EMBEDDINGS = 'UNKNOWN_NO_VALID_EMBEDDINGS'
REASON_MODEL_MISMATCH = 'MODEL_MISMATCH'
REASON_DATABASE_UNAVAILABLE = 'DATABASE_UNAVAILABLE'
REASON_INVALID_QUERY = 'INVALID_QUERY_EMBEDDING'

# Reasons that are real evidence about the face (usable by the stabilizer);
# the others mean "no decision could be made".
EVIDENCE_REASONS = frozenset({
    REASON_KNOWN, REASON_BELOW_THRESHOLD, REASON_LOW_MARGIN,
    REASON_DATABASE_EMPTY, REASON_NO_VALID_EMBEDDINGS})

_STATUS_TO_REASON = {
    MATCH_DATABASE_EMPTY: REASON_DATABASE_EMPTY,
    MATCH_NO_VALID_EMBEDDINGS: REASON_NO_VALID_EMBEDDINGS,
    MATCH_MODEL_MISMATCH: REASON_MODEL_MISMATCH,
    MATCH_DATABASE_UNAVAILABLE: REASON_DATABASE_UNAVAILABLE,
    MATCH_INVALID_QUERY: REASON_INVALID_QUERY,
}


@dataclass(frozen=True)
class RecognitionDecision:
    state: str                      # KNOWN or UNKNOWN
    reason: str
    person_id: str = ''
    display_name: str = ''
    best_score: float = float('nan')
    second_score: float = float('nan')
    margin: float = float('nan')
    database_revision: int = -1

    @property
    def is_evidence(self) -> bool:
        return self.reason in EVIDENCE_REASONS


@dataclass(frozen=True)
class RecognitionPolicy:
    recognition_threshold: float = PROVISIONAL_RECOGNITION_THRESHOLD
    margin_threshold: float = PROVISIONAL_MARGIN_THRESHOLD
    calibrated: bool = False

    def __post_init__(self):
        if not -1.0 <= self.recognition_threshold <= 1.0:
            raise ValueError('recognition_threshold must be in [-1, 1]')
        if not 0.0 <= self.margin_threshold <= 2.0:
            raise ValueError('margin_threshold must be in [0, 2]')

    def decide(self, match: MatchResult) -> RecognitionDecision:
        if match.status != MATCH_OK:
            return RecognitionDecision(
                UNKNOWN, _STATUS_TO_REASON.get(match.status, REASON_DATABASE_UNAVAILABLE),
                database_revision=match.database_revision)

        best = float(match.best_score)
        second = 0.0 if math.isnan(match.second_score) else float(match.second_score)
        margin = best - second
        common = dict(best_score=best, second_score=second, margin=margin,
                      database_revision=match.database_revision)
        if not best >= self.recognition_threshold:
            return RecognitionDecision(UNKNOWN, REASON_BELOW_THRESHOLD, **common)
        if not margin >= self.margin_threshold:
            return RecognitionDecision(UNKNOWN, REASON_LOW_MARGIN, **common)
        return RecognitionDecision(
            KNOWN, REASON_KNOWN, person_id=match.best_person_id,
            display_name=match.best_display_name, **common)
