#!/usr/bin/env python3
"""Cross-track identity integrity checks (ROS-independent).

Recognition success is not permission to expose a name. Per visible track:

    IDENTITY_BLOCKED     readiness does not allow named identity
    TRACK_CONFLICT       the track's own evidence names two persons
    REVOKED              stable person no longer enabled in the gallery
    DUPLICATE_IDENTITY   the same person_id is STABLE_KNOWN on another clearly
                         separate face visible in the same frame
    NOT_STABLE           identity not (yet) stable
    OK                   STABLE_KNOWN or STABLE_UNKNOWN with no integrity issue

Only OK + STABLE_KNOWN + identity_use_allowed may publish a name.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from typing import Callable, Dict, List, Sequence, Set, Tuple

import numpy as np

from humanoid_perception.face_tracker import bbox_iou
from humanoid_perception.identity_stabilizer import (
    CONFLICT, STABLE_KNOWN, STABLE_UNKNOWN, StableIdentity)


INTEGRITY_OK = 'OK'
INTEGRITY_NOT_STABLE = 'NOT_STABLE'
INTEGRITY_TRACK_CONFLICT = 'TRACK_CONFLICT'
INTEGRITY_REVOKED = 'REVOKED'
INTEGRITY_DUPLICATE = 'DUPLICATE_IDENTITY'
INTEGRITY_BLOCKED = 'IDENTITY_BLOCKED'


@dataclass(frozen=True)
class IntegrityConfig:
    # Two boxes overlapping less than this are "clearly separate faces".
    duplicate_max_iou: float = 0.30


@dataclass(frozen=True)
class TrackIdentityView:
    track_id: int
    bbox: np.ndarray
    stable: StableIdentity


def find_duplicate_identities(views: Sequence[TrackIdentityView],
                              config: IntegrityConfig = IntegrityConfig()
                              ) -> Dict[str, Tuple[int, ...]]:
    """Return {person_id: track_ids} for persons stable on separate visible faces."""
    by_person: Dict[str, List[TrackIdentityView]] = defaultdict(list)
    for view in views:
        if view.stable.state == STABLE_KNOWN and view.stable.person_id:
            by_person[view.stable.person_id].append(view)
    duplicates = {}
    for person_id, group in by_person.items():
        involved: Set[int] = set()
        for i in range(len(group)):
            for j in range(i + 1, len(group)):
                if bbox_iou(group[i].bbox, group[j].bbox) < config.duplicate_max_iou:
                    involved.update((group[i].track_id, group[j].track_id))
        if involved:
            duplicates[person_id] = tuple(sorted(involved))
    return duplicates


def track_integrity(stable: StableIdentity, identity_use_allowed: bool,
                    duplicates: Dict[str, Tuple[int, ...]], track_id: int,
                    gallery_has_person: Callable[[str], bool]) -> str:
    if not identity_use_allowed:
        return INTEGRITY_BLOCKED
    if stable.state == CONFLICT:
        return INTEGRITY_TRACK_CONFLICT
    if stable.state == STABLE_KNOWN:
        if not gallery_has_person(stable.person_id):
            return INTEGRITY_REVOKED
        if track_id in duplicates.get(stable.person_id, ()):
            return INTEGRITY_DUPLICATE
        return INTEGRITY_OK
    if stable.state == STABLE_UNKNOWN:
        return INTEGRITY_OK
    return INTEGRITY_NOT_STABLE


def named_identity_allowed(stable: StableIdentity, integrity: str,
                           identity_use_allowed: bool) -> bool:
    """The single gate for exposing person_id / display_name."""
    return (identity_use_allowed and integrity == INTEGRITY_OK
            and stable.state == STABLE_KNOWN and bool(stable.person_id))
