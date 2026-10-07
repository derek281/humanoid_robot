"""Bundle 6 tests: face tracking + temporal identity stabilization."""

import numpy as np
import pytest

from humanoid_perception.face_recognition_policy import (
    KNOWN,
    REASON_BELOW_THRESHOLD,
    REASON_DATABASE_UNAVAILABLE,
    REASON_KNOWN,
    RecognitionDecision,
    UNKNOWN,
)
from humanoid_perception.face_tracker import (
    FaceTracker,
    TRACK_ACTIVE,
    TRACK_EXPIRED,
    TRACK_LOST,
    TRACK_NEW,
    TrackedDetection,
    TrackerConfig,
)
from humanoid_perception.identity_stabilizer import (
    CANDIDATE,
    CONFLICT,
    IdentityStabilizer,
    STABLE_KNOWN,
    STABLE_UNKNOWN,
    StabilizerConfig,
    UNRESOLVED,
)


def det(cx, cy, size=80.0, conf=0.9):
    bbox = np.array([cx - size / 2, cy - size / 2, cx + size / 2, cy + size / 2])
    landmarks = np.array([[cx - 15, cy - 10], [cx + 15, cy - 10], [cx, cy],
                          [cx - 12, cy + 15], [cx + 12, cy + 15]], float)
    return TrackedDetection(bbox=bbox, landmarks=landmarks, confidence=conf)


def known(person_id, score=0.7):
    return RecognitionDecision(KNOWN, REASON_KNOWN, person_id=person_id,
                               display_name=person_id.upper(), best_score=score)


def unknown(score=0.2):
    return RecognitionDecision(UNKNOWN, REASON_BELOW_THRESHOLD, best_score=score)


# ---------------------------------------------------------------------------
# Tracker
# ---------------------------------------------------------------------------

def test_same_face_keeps_track_id_while_moving():
    tracker = FaceTracker(TrackerConfig(min_hits_to_activate=2))
    first = tracker.update([det(100, 100)], 0.0).visible[0][0]
    assert first.state == TRACK_NEW
    ids = [first.track_id]
    for step in range(1, 8):
        update = tracker.update([det(100 + 12 * step, 100 + 4 * step)], step * 0.2)
        ids.append(update.visible[0][0].track_id)
    assert len(set(ids)) == 1
    assert tracker.get(ids[0]).state == TRACK_ACTIVE and tracker.get(ids[0]).hits == 8


def test_separate_faces_get_different_ids_in_detection_order():
    tracker = FaceTracker()
    update = tracker.update([det(100, 100), det(400, 100), det(700, 300)], 0.0)
    ids = [t.track_id for t, _ in update.visible]
    assert ids == [1, 2, 3]
    update = tracker.update([det(705, 300), det(100, 102), det(398, 100)], 0.2)
    assert [t.track_id for t, _ in update.visible] == [3, 1, 2]


def test_nearby_crossing_faces_keep_identity():
    tracker = FaceTracker()
    tracker.update([det(100, 200), det(300, 200)], 0.0)
    # Faces approach each other in small steps and pass (crossing), x swaps.
    for step in range(1, 11):
        left, right = 100 + 20 * step, 300 - 20 * step
        update = tracker.update([det(left, 200), det(right, 200)], step * 0.1)
        assert [t.track_id for t, _ in update.visible] == [1, 2], step


def test_far_and_near_face_not_confused():
    tracker = FaceTracker()
    tracker.update([det(300, 300, size=40)], 0.0)
    update = tracker.update([det(305, 300, size=200)], 0.2)     # 5x larger
    assert update.visible[0][0].track_id == 2


def test_track_survives_short_missed_interval():
    tracker = FaceTracker(TrackerConfig(max_missed_frames=3))
    tracker.update([det(100, 100)], 0.0)
    tracker.update([det(102, 100)], 0.1)
    for k in range(3):
        update = tracker.update([], 0.2 + 0.1 * k)
        assert update.lost[0].state == TRACK_LOST and update.lost[0].missed_frames == k + 1
    update = tracker.update([det(104, 100)], 0.6)
    assert update.visible[0][0].track_id == 1 and update.visible[0][0].missed_frames == 0
    assert update.visible[0][0].state == TRACK_ACTIVE


def test_track_expires_and_returning_person_gets_new_track_id():
    tracker = FaceTracker(TrackerConfig(max_missed_frames=2))
    tracker.update([det(100, 100)], 0.0)
    tracker.update([], 0.1)
    tracker.update([], 0.2)
    update = tracker.update([], 0.3)
    assert [t.track_id for t in update.expired] == [1]
    assert update.expired[0].state == TRACK_EXPIRED and tracker.tracks == []
    returning = tracker.update([det(100, 100)], 5.0).visible[0][0]
    assert returning.track_id == 2


def test_tracker_is_deterministic():
    def run():
        tracker = FaceTracker()
        out = []
        for step in range(5):
            dets = [det(100 + 10 * step, 100), det(130 + 10 * step, 105), det(600, 400)]
            out.append([t.track_id for t, _ in tracker.update(dets, step).visible])
        return out
    assert run() == run()


# ---------------------------------------------------------------------------
# Stabilizer
# ---------------------------------------------------------------------------

def test_known_votes_stabilize_identity():
    stab = IdentityStabilizer(StabilizerConfig())
    assert stab.update(known('alice')).state == CANDIDATE
    assert stab.current.person_id == ''                # candidate is not exposed
    assert stab.update(known('alice')).state == CANDIDATE
    stable = stab.update(known('alice'))
    assert stable.state == STABLE_KNOWN and stable.person_id == 'alice'
    assert stable.votes == 3 and stable.vote_ratio == 1.0


def test_one_bad_frame_does_not_flip_identity():
    stab = IdentityStabilizer()
    for _ in range(5):
        stab.update(known('alice'))
    assert stab.update(unknown()).state == STABLE_KNOWN        # one weak UNKNOWN
    assert stab.update(known('alice')).person_id == 'alice'
    assert stab.update(known('bob')).person_id == 'alice'      # one weak alternative
    assert stab.current.state == STABLE_KNOWN


def test_consecutive_contradictions_drop_held_name():
    # Track swap: another face now occupies alice's track.
    stab = IdentityStabilizer()
    for _ in range(8):
        stab.update(known('alice'))
    assert stab.update(unknown()).person_id == 'alice'         # one: still held
    dropped = stab.update(unknown())                           # two in a row: drop
    assert dropped.state != STABLE_KNOWN and dropped.person_id == ''
    assert stab.observation_count == 2
    # The new face must earn its own identity from scratch.
    stab.update(known('bob'))
    assert stab.current.state != STABLE_KNOWN


def test_contradiction_release_can_be_disabled():
    stab = IdentityStabilizer(StabilizerConfig(max_consecutive_contradictions=0))
    for _ in range(8):
        stab.update(known('alice'))
    stab.update(unknown())
    stab.update(unknown())
    assert stab.current.person_id == 'alice'


def test_identity_flicker_is_suppressed():
    stab = IdentityStabilizer()
    sequence = [known('alice')] * 4 + [unknown(), known('alice'), unknown(), known('alice'),
                                       known('alice'), unknown(), known('alice')]
    states = [stab.update(d).person_id for d in sequence][3:]
    assert set(states) == {'alice'}


def test_unknown_stabilization():
    stab = IdentityStabilizer()
    stab.update(unknown())
    stab.update(unknown())
    assert stab.current.state == UNRESOLVED
    assert stab.update(unknown()).state == STABLE_UNKNOWN
    assert stab.current.person_id == ''


def test_stable_unknown_becomes_known_only_with_majority():
    stab = IdentityStabilizer()
    for _ in range(3):
        stab.update(unknown())
    stab.update(known('alice'))
    assert stab.current.state == STABLE_UNKNOWN
    for _ in range(7):
        stab.update(known('alice'))
    assert stab.current.state == STABLE_KNOWN and stab.current.person_id == 'alice'


def test_conflicting_candidates_suppress_identity():
    stab = IdentityStabilizer()
    for _ in range(4):
        stab.update(known('alice'))
    assert stab.current.state == STABLE_KNOWN
    stab.update(known('bob'))
    conflict = stab.update(known('bob'))
    assert conflict.state == CONFLICT and conflict.person_id == ''
    assert conflict.conflicting_person_ids == ('alice', 'bob')


def test_identity_released_after_sustained_contrary_evidence():
    stab = IdentityStabilizer(StabilizerConfig(history_size=10))
    for _ in range(4):
        stab.update(known('alice'))
    for _ in range(10):
        stab.update(unknown())
    assert stab.current.state == STABLE_UNKNOWN and stab.current.person_id == ''


def test_non_evidence_decisions_ignored():
    stab = IdentityStabilizer()
    for _ in range(3):
        stab.update(known('alice'))
    unavailable = RecognitionDecision(UNKNOWN, REASON_DATABASE_UNAVAILABLE)
    for _ in range(20):
        stab.update(unavailable)
    assert stab.observation_count == 3 and stab.current.person_id == 'alice'


def test_low_similarity_votes_do_not_stabilize():
    stab = IdentityStabilizer(StabilizerConfig(min_mean_similarity=0.6))
    for _ in range(5):
        stab.update(known('alice', score=0.52))
    assert stab.current.state == CANDIDATE


def test_forget_person_drops_identity():
    stab = IdentityStabilizer()
    for _ in range(4):
        stab.update(known('alice'))
    stab.forget_person('alice')
    assert stab.current.state == UNRESOLVED and stab.observation_count == 0


def test_returning_person_new_track_same_person_id():
    tracker = FaceTracker(TrackerConfig(max_missed_frames=1))
    first = tracker.update([det(100, 100)], 0.0).visible[0][0]
    first.data['stabilizer'] = IdentityStabilizer()
    for _ in range(3):
        first.data['stabilizer'].update(known('alice'))
    tracker.update([], 1.0)
    tracker.update([], 2.0)                                   # expired
    second = tracker.update([det(100, 100)], 10.0).visible[0][0]
    second.data['stabilizer'] = IdentityStabilizer()
    for _ in range(3):
        second.data['stabilizer'].update(known('alice'))
    assert second.track_id != first.track_id
    assert second.data['stabilizer'].current.person_id == \
        first.data['stabilizer'].current.person_id == 'alice'


def test_invalid_stabilizer_config_rejected():
    with pytest.raises(ValueError):
        StabilizerConfig(history_size=3, min_known_votes=5)
    with pytest.raises(ValueError):
        StabilizerConfig(min_vote_ratio=0.0)
    with pytest.raises(ValueError):
        StabilizerConfig(max_consecutive_contradictions=1)     # one frame must not drop
