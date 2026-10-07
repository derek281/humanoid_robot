"""Bundle 5 tests: cached gallery matching + KNOWN/UNKNOWN policy."""

from pathlib import Path

import cv2
import numpy as np
import pytest

from humanoid_perception.face_identity_db import FaceIdentityDB
from humanoid_perception.face_matcher import (
    FaceMatcher,
    MATCH_DATABASE_UNAVAILABLE,
    MATCH_OK,
    MatchResult,
)
from humanoid_perception.face_recognition_policy import (
    KNOWN,
    REASON_BELOW_THRESHOLD,
    REASON_DATABASE_EMPTY,
    REASON_DATABASE_UNAVAILABLE,
    REASON_INVALID_QUERY,
    REASON_KNOWN,
    REASON_LOW_MARGIN,
    REASON_MODEL_MISMATCH,
    REASON_NO_VALID_EMBEDDINGS,
    RecognitionPolicy,
    UNKNOWN,
)


SHA_A = 'a' * 64
SHA_B = 'b' * 64
MODEL_DIR = Path('/home/member1/robot_project/offline_packages/models/face_recognition/production')
TEST_IMAGE_DIR = Path(__file__).resolve().parents[1] / 'offline_pkg' / '06_TEST_IMAGES'


def unit(seed=None, base=None, noise=0.0):
    rng = np.random.default_rng(seed)
    vec = rng.standard_normal(512) if base is None else base + noise * rng.standard_normal(512)
    return (vec / np.linalg.norm(vec)).astype(np.float32)


def mix(a, b, weight):
    """Unit vector whose cosine to ``a`` is controlled by ``weight``."""
    vec = weight * a + (1 - weight) * b
    return (vec / np.linalg.norm(vec)).astype(np.float32)


@pytest.fixture
def db(tmp_path):
    database = FaceIdentityDB(str(tmp_path / 'face_identity.db'))
    yield database
    database.close()


@pytest.fixture
def gallery(db):
    """Alice (3 samples) and Bob (1 sample) with the runtime model; returns vectors."""
    alice_face, bob_face = unit(1), unit(2)
    alice = db.create_person('Alice')
    bob = db.create_person('Bob')
    for i in range(3):
        db.add_embedding(alice, unit(10 + i, base=alice_face, noise=0.03), 'w600k_r50', SHA_A)
    db.add_embedding(bob, bob_face, 'w600k_r50', SHA_A)
    return {'alice': alice, 'bob': bob, 'alice_face': alice_face, 'bob_face': bob_face}


def matcher_for(db, **kwargs):
    matcher = FaceMatcher(db, SHA_A, revision_poll_interval_sec=0.0, **kwargs)
    matcher.refresh(force=True)
    return matcher


POLICY = RecognitionPolicy(recognition_threshold=0.5, margin_threshold=0.08)


def test_identical_embedding_scores_high(db, gallery):
    result = matcher_for(db).match(gallery['bob_face'], SHA_A)
    assert result.status == MATCH_OK
    assert result.best_person_id == gallery['bob'] and result.best_score == pytest.approx(1.0)


def test_unrelated_embedding_scores_low_and_is_unknown(db, gallery):
    result = matcher_for(db).match(unit(999), SHA_A)
    assert abs(result.best_score) < 0.25
    decision = POLICY.decide(result)
    assert decision.state == UNKNOWN and decision.reason == REASON_BELOW_THRESHOLD
    assert decision.person_id == '' and decision.display_name == ''


def test_correct_nearest_person_is_known(db, gallery):
    query = unit(50, base=gallery['alice_face'], noise=0.03)
    result = matcher_for(db).match(query, SHA_A)
    decision = POLICY.decide(result)
    assert decision.state == KNOWN and decision.reason == REASON_KNOWN
    assert decision.person_id == gallery['alice'] and decision.display_name == 'Alice'
    assert result.second_person_id == gallery['bob']


def test_threshold_rejection(db, gallery):
    query = mix(gallery['alice_face'], unit(77), 0.35)
    result = matcher_for(db).match(query, SHA_A)
    assert result.best_person_id == gallery['alice'] and result.best_score < 0.5
    assert POLICY.decide(result).reason == REASON_BELOW_THRESHOLD


def test_margin_rejection_for_ambiguous_face(db, gallery):
    # Equidistant between a stored Alice sample and Bob's sample: above
    # threshold for both, near-zero margin.
    alice_sample = db.list_embeddings(gallery['alice'])[0].embedding
    query = mix(alice_sample, gallery['bob_face'], 0.5)
    result = matcher_for(db).match(query, SHA_A)
    assert result.best_score >= 0.5
    decision = POLICY.decide(result)
    assert decision.state == UNKNOWN and decision.reason == REASON_LOW_MARGIN
    assert decision.person_id == '' and decision.display_name == ''


def test_policy_margin_is_explicit():
    decision = RecognitionPolicy(0.5, 0.1).decide(
        MatchResult(MATCH_OK, 'p1', 'P1', 0.80, 'p2', 0.75))
    assert decision.reason == REASON_LOW_MARGIN and decision.margin == pytest.approx(0.05)
    single = RecognitionPolicy(0.5, 0.1).decide(MatchResult(MATCH_OK, 'p1', 'P1', 0.6))
    assert single.state == KNOWN and single.second_score == 0.0


def test_empty_database(db):
    decision = POLICY.decide(matcher_for(db).match(unit(1), SHA_A))
    assert decision.reason == REASON_DATABASE_EMPTY and decision.person_id == ''


def test_disabled_person_ignored(db, gallery):
    db.set_person_enabled(gallery['bob'], False)
    matcher = matcher_for(db)
    result = matcher.match(gallery['bob_face'], SHA_A)
    assert result.best_person_id != gallery['bob']
    assert POLICY.decide(result).state == UNKNOWN
    assert not matcher.has_person(gallery['bob'])


def test_disabled_embedding_ignored(db):
    face = unit(5)
    carol = db.create_person('Carol')
    db.add_embedding(carol, unit(6), 'w600k_r50', SHA_A)
    revoked = db.add_embedding(carol, face, 'w600k_r50', SHA_A)
    db.revoke_embedding(revoked)
    result = matcher_for(db).match(face, SHA_A)
    assert result.best_score < 0.3


def test_multiple_embeddings_use_max_policy(db, gallery):
    matcher = matcher_for(db)
    assert matcher.state.compatible_embedding_count == 4
    sample = db.list_embeddings(gallery['alice'])[1].embedding
    assert matcher.match(sample, SHA_A).best_score == pytest.approx(1.0, abs=1e-5)
    mean_matcher = matcher_for(db, person_score_policy='mean_top2')
    assert mean_matcher.match(sample, SHA_A).best_score < 1.0


def test_unknown_policy_name_rejected(db):
    with pytest.raises(ValueError):
        FaceMatcher(db, SHA_A, person_score_policy='average_everyone')


@pytest.mark.parametrize('query', [np.ones(511) / np.sqrt(511), np.full(512, np.nan),
                                   np.r_[np.inf, np.zeros(511)], np.ones(512), None])
def test_invalid_query_rejected(db, gallery, query):
    decision = POLICY.decide(matcher_for(db).match(query, SHA_A))
    assert decision.reason == REASON_INVALID_QUERY and decision.person_id == ''


def test_model_hash_mismatch_never_compared(db, gallery):
    # Query from another model.
    decision = POLICY.decide(matcher_for(db).match(gallery['bob_face'], SHA_B))
    assert decision.reason == REASON_MODEL_MISMATCH and decision.person_id == ''
    # Gallery rows from another model are excluded and counted.
    dave = db.create_person('Dave')
    dave_face = unit(8)
    db.add_embedding(dave, dave_face, 'other_model', SHA_B)
    matcher = matcher_for(db)
    assert matcher.state.incompatible_embedding_count == 1
    assert matcher.match(dave_face, SHA_A).best_person_id != dave


def test_only_incompatible_embeddings_gives_no_valid_embeddings(db):
    erin = db.create_person('Erin')
    db.add_embedding(erin, unit(9), 'other_model', SHA_B)
    decision = POLICY.decide(matcher_for(db).match(unit(9), SHA_A))
    assert decision.reason == REASON_NO_VALID_EMBEDDINGS


def test_cache_reloads_only_on_revision_change(db, gallery):
    matcher = FaceMatcher(db, SHA_A, revision_poll_interval_sec=0.0)
    assert matcher.refresh() is True
    assert matcher.refresh() is False                      # unchanged revision
    frank_face = unit(70)
    frank = db.create_person('Frank')
    db.add_embedding(frank, frank_face, 'w600k_r50', SHA_A)
    assert matcher.match(frank_face, SHA_A).best_person_id != frank   # cache not yet reloaded
    assert matcher.refresh() is True
    assert matcher.state.database_revision == db.revision()
    assert matcher.match(frank_face, SHA_A).best_person_id == frank


def test_revision_poll_interval_limits_db_reads(db, gallery):
    matcher = FaceMatcher(db, SHA_A, revision_poll_interval_sec=3600.0)
    assert matcher.refresh() is True
    db.create_person('Grace')
    assert matcher.refresh() is False                      # throttled
    assert matcher.refresh(force=True) is True


def test_database_unavailable_fails_closed_and_recovers(tmp_path):
    path = tmp_path / 'face_identity.db'
    db = FaceIdentityDB(str(path))
    face = unit(3)
    person = db.create_person('Heidi')
    db.add_embedding(person, face, 'w600k_r50', SHA_A)
    db.close()
    reader = FaceIdentityDB(str(path), create=False)
    matcher = FaceMatcher(reader, SHA_A, revision_poll_interval_sec=0.0)
    matcher.refresh()
    assert POLICY.decide(matcher.match(face, SHA_A)).state == KNOWN
    reader.close()
    moved = tmp_path / 'moved.db'
    for suffix in ('', '-wal', '-shm'):
        if Path(f'{path}{suffix}').exists():
            Path(f'{path}{suffix}').rename(f'{moved}{suffix}')
    reader.create = False
    matcher.refresh()
    assert matcher.state.available is False
    result = matcher.match(face, SHA_A)
    assert result.status == MATCH_DATABASE_UNAVAILABLE
    assert POLICY.decide(result).reason == REASON_DATABASE_UNAVAILABLE
    for suffix in ('', '-wal', '-shm'):
        if Path(f'{moved}{suffix}').exists():
            Path(f'{moved}{suffix}').rename(f'{path}{suffix}')
    matcher.refresh()
    assert matcher.state.available is True
    assert POLICY.decide(matcher.match(face, SHA_A)).state == KNOWN
    reader.close()


def test_policy_rejects_invalid_thresholds():
    with pytest.raises(ValueError):
        RecognitionPolicy(recognition_threshold=1.5)
    with pytest.raises(ValueError):
        RecognitionPolicy(margin_threshold=-0.1)


@pytest.mark.skipif(not (MODEL_DIR / 'arcface.onnx').is_file(), reason='models not installed')
def test_real_images_known_and_unknown(db):
    from humanoid_perception.arcface_embedder import ArcFaceEmbedder
    from humanoid_perception.face_embedding_pipeline import extract_face_samples, FaceInput
    from humanoid_perception.scrfd_detector import SCRFDDetector

    detector = SCRFDDetector(str(MODEL_DIR / 'scrfd.onnx'))
    embedder = ArcFaceEmbedder(str(MODEL_DIR / 'arcface.onnx'))

    def embed(name, shift=0):
        image = cv2.imread(str(TEST_IMAGE_DIR / name))
        if image is None:
            pytest.skip('test images not available')
        if shift:
            image = np.clip(np.roll(image, shift, axis=1).astype(np.int16) + 10,
                            0, 255).astype(np.uint8)
        det = detector.detect(image).detections[0]
        sample = extract_face_samples(
            image, [FaceInput(det.bbox, det.landmarks, det.confidence)], embedder)[0]
        assert sample.usable
        return sample.embedding.embedding

    enrolled = db.create_person('Portrait A')
    db.add_embedding(enrolled, embed('test6.jpg'), embedder.model_id, embedder.model_sha256)
    other = db.create_person('Lab B')
    db.add_embedding(other, embed('test16.jpg'), embedder.model_id, embedder.model_sha256)
    matcher = FaceMatcher(db, embedder.model_sha256, revision_poll_interval_sec=0.0)
    matcher.refresh()
    same = POLICY.decide(matcher.match(embed('test6.jpg', shift=3), embedder.model_sha256))
    assert same.state == KNOWN and same.person_id == enrolled
    stranger = POLICY.decide(matcher.match(embed('test12.jpg'), embedder.model_sha256))
    assert stranger.state == UNKNOWN and stranger.person_id == ''
