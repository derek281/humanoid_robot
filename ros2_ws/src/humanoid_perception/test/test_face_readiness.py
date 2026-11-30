"""Bundle 7 tests: identity integrity + readiness gate (+ pipeline gating)."""

import shutil
import sqlite3

import numpy as np
import pytest

from humanoid_perception.arcface_embedder import EmbeddingResult
from humanoid_perception.face_alignment import ARCFACE_TEMPLATE_112
from humanoid_perception.face_enrollment_service import (
    ENROLLED, FaceEnrollmentService, MULTIPLE_FACES, NO_FACE)
from humanoid_perception.face_identity_db import FaceIdentityDB
from humanoid_perception.face_identity_integrity import (
    find_duplicate_identities, INTEGRITY_BLOCKED, INTEGRITY_DUPLICATE, INTEGRITY_OK,
    TrackIdentityView)
from humanoid_perception.face_matcher import FaceMatcher
from humanoid_perception.face_observation_pipeline import (
    DetectionInput, FaceObservationPipeline, PipelineConfig)
from humanoid_perception.face_quality import QualityConfig
from humanoid_perception.face_readiness import (
    BLOCKED, DatabaseHealthMonitor, DEGRADED, evaluate_readiness, ModelIntegrityMonitor,
    NOT_READY, READY, ReadinessInputs)
from humanoid_perception.face_recognition_policy import RecognitionPolicy
from humanoid_perception.identity_stabilizer import STABLE_KNOWN, STABLE_UNKNOWN, StableIdentity
from humanoid_perception.onnx_session import sha256_file


GOOD = ReadinessInputs(
    model_loaded=True, model_file_ok=True, model_hash_ok=True, database_ok=True,
    schema_ok=True, integrity_ok=True, revision_ok=True, input_ok=True, input_error='')


# ---------------------------------------------------------------------------
# Pure readiness evaluation
# ---------------------------------------------------------------------------

def test_good_system_is_ready():
    status = evaluate_readiness(GOOD)
    assert status.state == READY and status.identity_use_allowed


@pytest.mark.parametrize('change, fragment', [
    ({'model_file_ok': False, 'model_error': 'gone'}, 'missing'),
    ({'model_hash_ok': False}, 'hash mismatch'),
    ({'model_loaded': False}, 'not loaded'),
    ({'database_ok': False}, 'database unavailable'),
    ({'schema_ok': False}, 'schema unsupported'),
    ({'integrity_ok': False}, 'integrity'),
    ({'revision_ok': False}, 'revision'),
])
def test_blocking_conditions(change, fragment):
    status = evaluate_readiness(ReadinessInputs(**{**GOOD.__dict__, **change}))
    assert status.state == BLOCKED and not status.identity_use_allowed
    assert fragment in status.reason


def test_stale_input_is_not_ready():
    status = evaluate_readiness(ReadinessInputs(**{**GOOD.__dict__, 'input_ok': False,
                                                   'input_error': 'camera down'}))
    assert status.state == NOT_READY and not status.identity_use_allowed


def test_conflict_and_incompatible_embeddings_degrade_fail_closed():
    conflict = evaluate_readiness(ReadinessInputs(**{**GOOD.__dict__,
                                                     'duplicate_person_ids': ('psn_a',)}))
    assert conflict.state == DEGRADED and conflict.conflict_detected
    assert not conflict.identity_use_allowed
    incompatible = evaluate_readiness(ReadinessInputs(**{**GOOD.__dict__,
                                                         'incompatible_embedding_count': 2}))
    assert incompatible.state == DEGRADED and not incompatible.identity_use_allowed
    opted_in = evaluate_readiness(ReadinessInputs(**{**GOOD.__dict__,
                                                     'incompatible_embedding_count': 2}),
                                  allow_identity_when_degraded=True)
    assert opted_in.identity_use_allowed


# ---------------------------------------------------------------------------
# Monitors
# ---------------------------------------------------------------------------

@pytest.fixture
def model_file(tmp_path):
    path = tmp_path / 'models' / 'w600k_r50.onnx'
    path.parent.mkdir()
    path.write_bytes(b'fake model weights')
    return path


def test_model_monitor_ok_missing_mismatch_and_changed(model_file):
    sha = sha256_file(str(model_file))
    monitor = ModelIntegrityMonitor(str(model_file), sha, loaded_sha256=sha,
                                    check_interval_sec=0.0)
    assert monitor.check()[:2] == (True, True)
    assert ModelIntegrityMonitor(str(model_file), 'f' * 64, sha).check()[:2] == (True, False)
    assert ModelIntegrityMonitor(str(model_file), '', sha).check()[1] is False
    model_file.write_bytes(b'tampered weights!!')
    assert monitor.check()[:2] == (True, False)
    model_file.unlink()
    assert monitor.check()[:2] == (False, False)


def test_db_monitor_detects_loss_recovery_and_schema(tmp_path):
    path = tmp_path / 'face_identity.db'
    db = FaceIdentityDB(str(path))
    monitor = DatabaseHealthMonitor(db, check_interval_sec=0.0)
    assert monitor.check().database_ok and monitor.schema_ok and monitor.integrity_ok
    shutil.move(str(path), str(tmp_path / 'away.db'))
    assert not monitor.check().database_ok
    shutil.move(str(tmp_path / 'away.db'), str(path))
    db.create = False
    assert monitor.check().database_ok
    conn = sqlite3.connect(str(path))
    conn.execute('PRAGMA user_version = 7')
    conn.close()
    assert monitor.check().schema_ok is False
    db.close()


def test_duplicate_identity_on_separate_faces():
    stable = StableIdentity(STABLE_KNOWN, person_id='psn_a')
    views = [TrackIdentityView(1, np.array([0, 0, 100, 100.]), stable),
             TrackIdentityView(2, np.array([300, 0, 400, 100.]), stable),
             TrackIdentityView(3, np.array([600, 0, 700, 100.]),
                               StableIdentity(STABLE_KNOWN, person_id='psn_b'))]
    assert find_duplicate_identities(views) == {'psn_a': (1, 2)}
    overlapping = [views[0], TrackIdentityView(4, np.array([5, 5, 105, 105.]), stable)]
    assert find_duplicate_identities(overlapping) == {}


# ---------------------------------------------------------------------------
# Pipeline gating with a synthetic scene
# ---------------------------------------------------------------------------

SHA = 'c' * 64
COLORS = {'A': (200, 60, 60), 'B': (60, 60, 200), 'C': (60, 200, 60)}


def _unit(seed):
    vec = np.random.default_rng(seed).standard_normal(512)
    return (vec / np.linalg.norm(vec)).astype(np.float32)


IDENTITY_VECTORS = {key: _unit(i) for i, key in enumerate(COLORS)}


class FakeEmbedder:
    """Maps the dominant color of an aligned crop to a fixed identity vector."""

    model_id = 'w600k_r50'
    model_sha256 = SHA

    def embed_batch(self, faces):
        out = []
        for face in faces:
            mean = face[40:80, 40:80].reshape(-1, 3).mean(axis=0)
            key = min(COLORS, key=lambda k: np.linalg.norm(mean - np.array(COLORS[k])))
            out.append(EmbeddingResult(True, 'OK', self.model_id, SHA, 1.0,
                                       embedding=IDENTITY_VECTORS[key]))
        return out


class Clock:
    def __init__(self):
        self.now = 1000.0

    def __call__(self):
        return self.now


def scene(faces, width=1280, height=720):
    """faces: list of (key, x0, y0). Returns image + detections."""
    rng = np.random.default_rng(1)
    image = rng.integers(0, 40, (height, width, 3), dtype=np.uint8)
    detections = []
    for key, x0, y0 in faces:
        patch = np.array(COLORS[key], np.int16) + rng.integers(-20, 20, (112, 112, 3))
        image[y0:y0 + 112, x0:x0 + 112] = np.clip(patch, 0, 255).astype(np.uint8)
        landmarks = ARCFACE_TEMPLATE_112 + [x0, y0]
        detections.append(DetectionInput(np.array([x0, y0, x0 + 112, y0 + 112], float),
                                         landmarks, 0.9))
    return image, detections


@pytest.fixture
def system(tmp_path, model_file):
    db = FaceIdentityDB(str(tmp_path / 'face_identity.db'))
    db.create = False
    matcher = FaceMatcher(db, SHA, revision_poll_interval_sec=0.0)
    clock = Clock()
    lenient = QualityConfig(min_sharpness=0.0, min_quality_score=0.0)
    config = PipelineConfig(stable_recognition_interval_sec=0.0, recognition_quality=lenient,
                            enrollment_quality=lenient, input_timeout_sec=3.0)
    file_sha = sha256_file(str(model_file))
    monitor = ModelIntegrityMonitor(str(model_file), file_sha, file_sha, check_interval_sec=0.0)
    pipeline = FaceObservationPipeline(
        FakeEmbedder(), matcher, RecognitionPolicy(0.5, 0.08),
        FaceEnrollmentService(db, 'w600k_r50', SHA, source_robot='test'),
        monitor, DatabaseHealthMonitor(db, check_interval_sec=0.0), config, clock=clock)
    yield {'db': db, 'pipeline': pipeline, 'clock': clock, 'path': tmp_path / 'face_identity.db',
           'model_file': model_file, 'monitor': monitor}
    db.close()


def run(system, faces, frames=1):
    image, detections = scene(faces)
    result = None
    for _ in range(frames):
        system['clock'].now += 0.2
        result = system['pipeline'].process_frame(image, detections, 1280, 720,
                                                  system['clock'].now)
    return result


def enroll_a(system):
    run(system, [('A', 100, 100)])
    person = system['db'].create_person('Alice')
    outcome = system['pipeline'].enroll(person, requested_by='test')
    assert outcome.code == ENROLLED, outcome.message
    return person


def test_unknown_face_ready_and_unnamed(system):
    result = run(system, [('B', 500, 200)], frames=3)
    assert result.readiness.state == READY
    obs = result.observations[0]
    assert obs.stable_identity_state == STABLE_UNKNOWN and obs.integrity_state == INTEGRITY_OK
    assert obs.person_id == '' and obs.display_name == '' and not obs.identity_use_allowed


def test_known_face_named_only_after_stabilization(system):
    person = enroll_a(system)
    first = run(system, [('A', 100, 100)])
    assert first.observations[0].recognition_state == 'KNOWN'
    result = run(system, [('A', 100, 100)], frames=3)
    obs = result.observations[0]
    assert obs.stable_identity_state == STABLE_KNOWN and obs.identity_use_allowed
    assert obs.person_id == person and obs.display_name == 'Alice'
    assert 0.0 <= obs.bbox_normalized.min() and obs.bbox_normalized.max() <= 1.0


def test_database_loss_suppresses_name_and_no_stale_identity_after_recovery(system):
    person = enroll_a(system)
    assert run(system, [('A', 100, 100)], frames=4).observations[0].person_id == person
    shutil.move(str(system['path']), str(system['path']) + '.away')
    lost = run(system, [('A', 100, 100)])
    assert lost.readiness.state == BLOCKED
    obs = lost.observations[0]
    assert obs.track_id > 0 and obs.bbox.shape == (4,)          # face still observed
    assert obs.person_id == '' and obs.display_name == '' and not obs.identity_use_allowed
    assert obs.integrity_state == INTEGRITY_BLOCKED
    shutil.move(str(system['path']) + '.away', str(system['path']))
    recovered = run(system, [('A', 100, 100)])
    assert recovered.readiness.state == READY
    assert recovered.observations[0].person_id == ''            # must re-earn identity
    assert run(system, [('A', 100, 100)], frames=3).observations[0].person_id == person


def test_model_missing_and_hash_mismatch_block(system):
    enroll_a(system)
    assert run(system, [('A', 100, 100)], frames=4).observations[0].identity_use_allowed
    system['monitor'].expected_sha256 = 'f' * 64
    blocked = run(system, [('A', 100, 100)])
    assert blocked.readiness.state == BLOCKED and not blocked.readiness.model_match_ok
    assert blocked.observations[0].person_id == ''
    system['model_file'].unlink()
    missing = run(system, [('A', 100, 100)])
    assert missing.readiness.state == BLOCKED and not missing.readiness.model_ok


def test_schema_unsupported_blocks(system):
    enroll_a(system)
    conn = sqlite3.connect(str(system['path']))
    conn.execute('PRAGMA user_version = 42')
    conn.close()
    result = run(system, [('A', 100, 100)])
    assert result.readiness.state == BLOCKED and not result.readiness.schema_ok
    assert result.observations[0].person_id == ''


def test_duplicate_identity_conflict_suppresses_names(system):
    enroll_a(system)
    result = run(system, [('A', 100, 100), ('A', 800, 300)], frames=4)
    assert result.readiness.state == DEGRADED and result.readiness.conflict_detected
    assert [o.integrity_state for o in result.observations] == [
        INTEGRITY_BLOCKED, INTEGRITY_BLOCKED]
    assert all(o.person_id == '' for o in result.observations)
    # Conflict clears when one face leaves.
    result = run(system, [('A', 100, 100)], frames=1)
    assert result.readiness.state == READY
    assert result.observations[0].person_id != ''


def test_duplicate_integrity_state_when_degraded_identity_opted_in(system):
    pipeline = system['pipeline']
    pipeline.config = PipelineConfig(**{**pipeline.config.__dict__,
                                        'allow_identity_when_degraded': True})
    enroll_a(system)
    result = run(system, [('A', 100, 100), ('A', 800, 300)], frames=4)
    assert [o.integrity_state for o in result.observations] == [
        INTEGRITY_DUPLICATE, INTEGRITY_DUPLICATE]
    assert all(o.person_id == '' for o in result.observations)


def test_revoked_person_suppressed_immediately(system):
    person = enroll_a(system)
    assert run(system, [('A', 100, 100)], frames=4).observations[0].person_id == person
    system['db'].set_person_enabled(person, False, reason='revoked')
    result = run(system, [('A', 100, 100)])
    obs = result.observations[0]
    assert obs.person_id == '' and obs.display_name == ''
    assert obs.stable_identity_state != STABLE_KNOWN


def test_stale_input_makes_not_ready(system):
    run(system, [('B', 100, 100)])
    system['clock'].now += 10.0
    status = system['pipeline'].readiness()
    assert status.state == NOT_READY and not status.identity_use_allowed


def test_no_automatic_enrollment(system):
    revision = system['db'].revision()
    run(system, [('A', 100, 100), ('B', 600, 100), ('C', 900, 400)], frames=10)
    assert system['db'].revision() == revision
    assert system['db'].stats().embedding_count == 0


def test_explicit_enrollment_selection_errors(system):
    person = system['db'].create_person('Alice')
    assert system['pipeline'].enroll(person).code == NO_FACE
    run(system, [('A', 100, 100), ('B', 600, 100)])
    assert system['pipeline'].enroll(person).code == MULTIPLE_FACES
    track_id = system['pipeline'].visible_track_ids()[0]
    outcome = system['pipeline'].enroll(person, track_id=track_id)
    assert outcome.code == ENROLLED and outcome.track_id == track_id


def test_stable_tracks_are_not_re_recognized_every_frame(system):
    pipeline = system['pipeline']
    pipeline.config = PipelineConfig(**{**pipeline.config.__dict__,
                                        'stable_recognition_interval_sec': 1.0})
    run(system, [('B', 100, 100)], frames=3)                   # becomes STABLE_UNKNOWN
    counts = [run(system, [('B', 100, 100)]).timing.recognitions for _ in range(10)]
    assert sum(counts) == 2                                    # 0.2 s frames, 1 s interval


def test_in_place_face_swap_drops_name_quickly(system):
    """Another person appears where a named person was (same track_id)."""
    pipeline = system['pipeline']
    pipeline.config = PipelineConfig(**{**pipeline.config.__dict__,
                                        'stable_recognition_interval_sec': 1.0})
    person = enroll_a(system)
    named = run(system, [('A', 100, 100)], frames=4).observations[0]
    assert named.person_id == person
    track_id = named.track_id
    names = []
    for _ in range(10):                                        # 0.2 s per frame
        obs = run(system, [('B', 100, 100)]).observations[0]
        assert obs.track_id == track_id                        # tracker kept the track
        names.append(obs.person_id)
    # Held at most until the next slow re-check (<= 1 s), then dropped within
    # two fast re-checks, and never again.
    first_clear = names.index('')
    assert first_clear <= 7
    assert all(n == '' for n in names[first_clear:])
