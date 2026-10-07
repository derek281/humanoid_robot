#!/usr/bin/env python3
"""Per-track temporal identity stabilization (ROS-independent).

Single-frame recognition flickers. Each track keeps a short history of
per-frame decisions and only reports a stable identity when the evidence is
consistent:

* STABLE_KNOWN(p): >= min_observations, >= min_known_votes for p,
  vote ratio >= min_vote_ratio, mean similarity of p's votes >=
  min_mean_similarity, and no second person with >= conflict_min_votes.
* STABLE_UNKNOWN: enough UNKNOWN votes at >= min_vote_ratio.
* CONFLICT: two different persons each have >= conflict_min_votes in the
  window (also breaks an existing STABLE_KNOWN: suppress, never silently flip).
* CANDIDATE: some KNOWN evidence but not enough (candidate is internal only).
* UNRESOLVED: no usable evidence yet.

Hysteresis: once STABLE_KNOWN, a track keeps its identity while that
person's vote ratio stays >= release_vote_ratio, so one weak UNKNOWN frame
cannot overwrite it. But max_consecutive_contradictions (default 2)
consecutive contradicting observations drop the name immediately, so a track
swap (another person in the same place) cannot keep the old name.
Decisions that are not evidence about the face (database unavailable, model
mismatch, invalid embedding) are ignored.
"""

from __future__ import annotations

from collections import Counter, deque
from dataclasses import dataclass
from typing import Deque, Dict, Optional

from humanoid_perception.face_recognition_policy import KNOWN, RecognitionDecision


UNRESOLVED = 'UNRESOLVED'
CANDIDATE = 'CANDIDATE'
STABLE_KNOWN = 'STABLE_KNOWN'
STABLE_UNKNOWN = 'STABLE_UNKNOWN'
CONFLICT = 'CONFLICT'


@dataclass(frozen=True)
class StabilizerConfig:
    history_size: int = 10
    min_observations: int = 3
    min_known_votes: int = 3
    min_vote_ratio: float = 0.70
    min_mean_similarity: float = 0.50
    min_unknown_votes: int = 3
    release_vote_ratio: float = 0.40
    conflict_min_votes: int = 2
    # A STABLE_KNOWN identity held only by hysteresis is dropped after this
    # many CONSECUTIVE contradicting observations (track swap / person
    # stepped into another's place). 0 disables. Must be >= 2 so one bad
    # frame never flips or drops an identity.
    max_consecutive_contradictions: int = 2

    def __post_init__(self):
        if self.history_size < 1 or self.min_observations < 1:
            raise ValueError('history_size and min_observations must be >= 1')
        if self.min_known_votes > self.history_size:
            raise ValueError('min_known_votes cannot exceed history_size')
        if not 0.0 < self.min_vote_ratio <= 1.0 or not 0.0 <= self.release_vote_ratio <= 1.0:
            raise ValueError('vote ratios must be in (0, 1]')
        if self.conflict_min_votes < 1:
            raise ValueError('conflict_min_votes must be >= 1')
        if self.max_consecutive_contradictions == 1 or self.max_consecutive_contradictions < 0:
            raise ValueError('max_consecutive_contradictions must be 0 (off) or >= 2')


@dataclass(frozen=True)
class _Observation:
    known: bool
    person_id: str
    similarity: float


@dataclass(frozen=True)
class StableIdentity:
    state: str
    person_id: str = ''              # only set for STABLE_KNOWN
    vote_ratio: float = 0.0
    votes: int = 0
    observations: int = 0
    mean_similarity: float = 0.0
    candidate_person_id: str = ''    # internal; never exposed as an identity
    conflicting_person_ids: tuple = ()


class IdentityStabilizer:

    def __init__(self, config: StabilizerConfig = StabilizerConfig()) -> None:
        self.config = config
        self._history: Deque[_Observation] = deque(maxlen=config.history_size)
        self._current = StableIdentity(UNRESOLVED)

    @property
    def current(self) -> StableIdentity:
        return self._current

    @property
    def observation_count(self) -> int:
        return len(self._history)

    def reset(self) -> None:
        self._history.clear()
        self._current = StableIdentity(UNRESOLVED)

    def forget_person(self, person_id: str) -> None:
        """Drop all evidence for a person (disabled / revoked / DB changed)."""
        kept = [o for o in self._history if o.person_id != person_id]
        self._history = deque(kept, maxlen=self.config.history_size)
        if self._current.person_id == person_id or self._current.candidate_person_id == person_id:
            self._current = StableIdentity(UNRESOLVED)
        self._current = self._evaluate()

    def update(self, decision: RecognitionDecision) -> StableIdentity:
        if decision.is_evidence:
            known = decision.state == KNOWN
            self._history.append(_Observation(
                known=known, person_id=decision.person_id if known else '',
                similarity=float(decision.best_score) if known else 0.0))
            self._current = self._evaluate()
            self._release_if_contradicted()
        return self._current

    def contradicts_stable(self, decision: RecognitionDecision) -> bool:
        """True if ``decision`` disagrees with the current STABLE_KNOWN identity."""
        return (self._current.state == STABLE_KNOWN
                and (decision.state != KNOWN or decision.person_id != self._current.person_id))

    def _release_if_contradicted(self) -> None:
        limit = self.config.max_consecutive_contradictions
        if not limit or self._current.state != STABLE_KNOWN or len(self._history) < limit:
            return
        person_id = self._current.person_id
        recent = list(self._history)[-limit:]
        if all(not o.known or o.person_id != person_id for o in recent):
            # Keep only the contradicting evidence; the name must be re-earned.
            self._history = deque(recent, maxlen=self.config.history_size)
            self._current = StableIdentity(UNRESOLVED)
            self._current = self._evaluate()

    def _evaluate(self) -> StableIdentity:
        cfg = self.config
        n = len(self._history)
        if n == 0:
            return StableIdentity(UNRESOLVED)
        votes = Counter(o.person_id for o in self._history if o.known)
        sims: Dict[str, float] = {}
        for person_id in votes:
            values = [o.similarity for o in self._history if o.known and o.person_id == person_id]
            sims[person_id] = sum(values) / len(values)
        unknown_votes = sum(1 for o in self._history if not o.known)
        ranked = sorted(votes.items(), key=lambda item: (-item[1], item[0]))

        def stable_known(person_id: str) -> StableIdentity:
            return StableIdentity(STABLE_KNOWN, person_id=person_id,
                                  vote_ratio=votes[person_id] / n, votes=votes[person_id],
                                  observations=n, mean_similarity=sims[person_id])

        strong = [pid for pid, count in ranked if count >= cfg.conflict_min_votes]
        if len(strong) >= 2:
            return StableIdentity(CONFLICT, observations=n, votes=votes[strong[0]],
                                  vote_ratio=votes[strong[0]] / n,
                                  conflicting_person_ids=tuple(sorted(strong)))

        def acquires(person_id: str) -> bool:
            count = votes.get(person_id, 0)
            return (n >= cfg.min_observations and count >= cfg.min_known_votes
                    and count / n >= cfg.min_vote_ratio
                    and sims[person_id] >= cfg.min_mean_similarity)

        previous: Optional[StableIdentity] = self._current
        top = ranked[0][0] if ranked else ''
        if top and acquires(top):
            return stable_known(top)
        if previous.state == STABLE_KNOWN and votes.get(previous.person_id, 0) / n >= \
                cfg.release_vote_ratio:
            return stable_known(previous.person_id)

        unknown_ratio = unknown_votes / n
        if (n >= cfg.min_observations and unknown_votes >= cfg.min_unknown_votes
                and unknown_ratio >= cfg.min_vote_ratio):
            return StableIdentity(STABLE_UNKNOWN, vote_ratio=unknown_ratio, votes=unknown_votes,
                                  observations=n)
        if previous.state == STABLE_UNKNOWN and unknown_ratio >= cfg.release_vote_ratio \
                and not top:
            return StableIdentity(STABLE_UNKNOWN, vote_ratio=unknown_ratio, votes=unknown_votes,
                                  observations=n)
        if top:
            return StableIdentity(CANDIDATE, vote_ratio=votes[top] / n, votes=votes[top],
                                  observations=n, mean_similarity=sims[top],
                                  candidate_person_id=top)
        return StableIdentity(UNRESOLVED, observations=n)
