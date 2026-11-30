"""Bundle 4 tests: shared identity database + explicit enrollment.

All tests use a temporary database; the shared production database is never
touched.
"""

from pathlib import Path
import re
import sqlite3

import numpy as np
import pytest

from humanoid_perception.arcface_embedder import EmbeddingResult
from humanoid_perception.face_alignment import AlignmentResult
from humanoid_perception.face_embedding_pipeline import FaceSample
from humanoid_perception.face_enrollment_service import (
    DUPLICATE_CONFLICT,
    ENROLLED,
    FaceEnrollmentService,
    INVALID_EMBEDDING,
    LOW_QUALITY,
    MODEL_MISMATCH,
    PERSON_DISABLED,
    PERSON_NOT_FOUND,
)
from humanoid_perception.face_identity_db import (
    DatabaseUnavailableError,
    EmbeddingValidationError,
    FaceIdentityDB,
    PersonDisabledError,
    RecordNotFoundError,
    SCHEMA_VERSION,
    SchemaUnsupportedError,
)
from humanoid_perception.face_quality import FaceQuality


SHA_A = 'a' * 64
SHA_B = 'b' * 64
PACKAGE_DIR = Path(__file__).resolve().parents[1] / 'humanoid_perception'


def unit(seed=None, base=None, noise=0.0):
    rng = np.random.default_rng(seed)
    vec = rng.standard_normal(512) if base is None else base + noise * rng.standard_normal(512)
    return (vec / np.linalg.norm(vec)).astype(np.float32)


def sample(embedding, sha=SHA_A, passed=True, score=0.9, valid=True):
    quality = FaceQuality(score, passed, () if passed else ('FACE_TOO_SMALL',), 0.9, 100.0,
                          200.0, 1.0)
    result = EmbeddingResult(valid=valid, reason='OK' if valid else 'NON_FINITE_EMBEDDING',
                             model_id='w600k_r50', model_sha256=sha, latency_ms=1.0,
                             embedding=embedding if valid else None)
    return FaceSample(alignment=AlignmentResult(True, 'OK'), quality=quality,
                      embedding=result, alignment_ms=0.1)


@pytest.fixture
def db(tmp_path):
    database = FaceIdentityDB(str(tmp_path / 'database' / 'face_identity.db'))
    yield database
    database.close()


@pytest.fixture
def service(db):
    return FaceEnrollmentService(db, 'w600k_r50', SHA_A, duplicate_conflict_threshold=0.5,
                                 source_robot='asimov_test')


# ---------------------------------------------------------------------------
# Creation / schema
# ---------------------------------------------------------------------------

def test_database_created_with_schema_and_wal(db):
    assert Path(db.path).is_file()
    assert db.schema_version() == SCHEMA_VERSION
    assert db.revision() == 0
    conn = sqlite3.connect(db.path)
    tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    assert {'database_metadata', 'persons', 'face_embeddings', 'audit_events'} <= tables
    assert conn.execute('PRAGMA journal_mode').fetchone()[0] == 'wal'
    conn.close()
    ok, messages = db.integrity_check(full=True)
    assert ok, messages


def test_reopen_preserves_data_and_identity(db):
    person_id = db.create_person('Alice')
    uuid_before = db.stats().database_uuid
    db.close()
    with pytest.raises(DatabaseUnavailableError):
        db.revision()
    db.reopen()
    assert db.get_person(person_id).display_name == 'Alice'
    assert db.stats().database_uuid == uuid_before
    assert db.revision() == 1


def test_missing_database_without_create_is_unavailable(tmp_path):
    with pytest.raises(DatabaseUnavailableError):
        FaceIdentityDB(str(tmp_path / 'missing.db'), create=False)


def test_newer_schema_is_unsupported(db):
    path = db.path
    db.close()
    conn = sqlite3.connect(path)
    conn.execute('PRAGMA user_version = 99')
    conn.close()
    with pytest.raises(SchemaUnsupportedError):
        FaceIdentityDB(path)


def test_foreign_sqlite_file_is_unsupported(tmp_path):
    path = tmp_path / 'other.db'
    conn = sqlite3.connect(path)
    conn.execute('CREATE TABLE something (x INTEGER)')
    conn.close()
    with pytest.raises(SchemaUnsupportedError):
        FaceIdentityDB(str(path))


def test_corrupt_file_reports_error(tmp_path):
    path = tmp_path / 'corrupt.db'
    path.write_bytes(b'this is not a sqlite database' * 100)
    with pytest.raises((DatabaseUnavailableError, SchemaUnsupportedError)):
        FaceIdentityDB(str(path))


# ---------------------------------------------------------------------------
# Persons / embeddings
# ---------------------------------------------------------------------------

def test_create_person_ids_are_random_not_name_derived(db):
    first, second = db.create_person('Derek'), db.create_person('Derek')
    assert first != second
    assert re.fullmatch(r'psn_[0-9a-f]{32}', first)
    assert 'derek' not in first.lower()
    with pytest.raises(ValueError):
        db.create_person('   ')


def test_multiple_embeddings_per_person_with_model_hash(db):
    person_id = db.create_person('Alice')
    ids = [db.add_embedding(person_id, unit(i), 'w600k_r50', SHA_A, quality_score=0.8,
                            source_robot='booster_t2', source_camera='head')
           for i in range(4)]
    assert len(set(ids)) == 4
    records = db.list_embeddings(person_id)
    assert len(records) == 4
    assert {r.model_sha256 for r in records} == {SHA_A}
    assert {r.model_id for r in records} == {'w600k_r50'}
    assert records[0].source_robot == 'booster_t2'
    np.testing.assert_array_equal(records[0].embedding, unit(0))
    assert db.get_person(person_id).enabled_embedding_count == 4


@pytest.mark.parametrize('bad', [
    np.ones(511) / np.sqrt(511),
    np.ones((1, 512)) / np.sqrt(512),
    np.full(512, np.nan),
    np.r_[np.inf, np.zeros(511)],
    np.ones(512),                                  # not normalized
    'not numeric',
])
def test_invalid_embeddings_rejected(db, bad):
    person_id = db.create_person('Alice')
    revision = db.revision()
    with pytest.raises(EmbeddingValidationError):
        db.add_embedding(person_id, bad, 'w600k_r50', SHA_A)
    assert db.revision() == revision
    assert db.list_embeddings(person_id) == []


def test_invalid_model_hash_rejected(db):
    person_id = db.create_person('Alice')
    with pytest.raises(EmbeddingValidationError):
        db.add_embedding(person_id, unit(1), 'w600k_r50', 'not-a-hash')


def test_disabled_person_excluded_and_cannot_enroll(db):
    alice, bob = db.create_person('Alice'), db.create_person('Bob')
    db.add_embedding(alice, unit(1), 'w600k_r50', SHA_A)
    db.add_embedding(bob, unit(2), 'w600k_r50', SHA_A)
    db.set_person_enabled(bob, False, reason='left company')
    snapshot = db.gallery_snapshot()
    assert {r.person_id for r in snapshot.records} == {alice}
    assert bob not in snapshot.display_names
    with pytest.raises(PersonDisabledError):
        db.add_embedding(bob, unit(3), 'w600k_r50', SHA_A)
    db.set_person_enabled(bob, True)
    assert {r.person_id for r in db.gallery_snapshot().records} == {alice, bob}


def test_revoked_embedding_excluded(db):
    alice = db.create_person('Alice')
    keep = db.add_embedding(alice, unit(1), 'w600k_r50', SHA_A)
    revoke = db.add_embedding(alice, unit(2), 'w600k_r50', SHA_A)
    db.revoke_embedding(revoke, reason='bad sample')
    assert [r.embedding_id for r in db.gallery_snapshot().records] == [keep]
    assert len(db.list_embeddings(alice)) == 2          # kept for audit, disabled
    with pytest.raises(RecordNotFoundError):
        db.revoke_embedding('emb_missing')


def test_unknown_person_rejected(db):
    with pytest.raises(RecordNotFoundError):
        db.add_embedding('psn_missing', unit(1), 'w600k_r50', SHA_A)
    with pytest.raises(RecordNotFoundError):
        db.set_person_enabled('psn_missing', False)


# ---------------------------------------------------------------------------
# Revision / transactions / audit
# ---------------------------------------------------------------------------

def test_revision_increments_on_every_write(db):
    revisions = [db.revision()]
    alice = db.create_person('Alice')
    revisions.append(db.revision())
    emb = db.add_embedding(alice, unit(1), 'w600k_r50', SHA_A)
    revisions.append(db.revision())
    db.revoke_embedding(emb)
    revisions.append(db.revision())
    db.set_person_enabled(alice, False)
    revisions.append(db.revision())
    assert revisions == [0, 1, 2, 3, 4]


def test_failed_write_rolls_back_everything(db):
    alice = db.create_person('Alice')
    revision = db.revision()
    events = len(db.recent_audit_events(100))
    with pytest.raises(RuntimeError):
        with db._write('TEST_FAIL', person_id=alice) as (conn, _):
            conn.execute("UPDATE persons SET display_name = 'Mallory' WHERE person_id = ?",
                         (alice,))
            raise RuntimeError('simulated crash mid-transaction')
    assert db.get_person(alice).display_name == 'Alice'
    assert db.revision() == revision
    assert len(db.recent_audit_events(100)) == events


def test_audit_events_record_actions_without_embeddings(db):
    alice = db.create_person('Alice', requested_by='operator')
    db.add_embedding(alice, unit(1), 'w600k_r50', SHA_A, requested_by='operator')
    events = db.recent_audit_events()
    assert [e['action'] for e in events] == ['ADD_EMBEDDING', 'CREATE_PERSON']
    assert events[0]['requested_by'] == 'operator' and events[0]['database_revision'] == 2
    raw = sqlite3.connect(db.path).execute('SELECT details_json FROM audit_events').fetchall()
    assert all(len(r[0]) < 500 for r in raw)


def test_concurrent_handle_sees_revision_changes(db):
    other = FaceIdentityDB(db.path, create=False)
    try:
        before = other.revision()
        db.create_person('Alice')
        assert other.revision() == before + 1
    finally:
        other.close()


# ---------------------------------------------------------------------------
# Explicit enrollment
# ---------------------------------------------------------------------------

def test_enroll_success_multiple_samples(service, db):
    alice = service.create_person('Alice', requested_by='operator')
    base = unit(10)
    for i in range(3):
        outcome = service.enroll(alice, sample(unit(100 + i, base=base, noise=0.02)),
                                 source_camera='head', requested_by='operator')
        assert outcome.success and outcome.code == ENROLLED, outcome.message
        assert outcome.embedding_id.startswith('emb_')
    assert db.get_person(alice).enabled_embedding_count == 3
    assert db.list_embeddings(alice)[0].source_robot == 'asimov_test'


def test_enroll_duplicate_face_conflict_requires_explicit_resolution(service, db):
    alice, bob = service.create_person('Alice'), service.create_person('Bob')
    face = unit(20)
    assert service.enroll(alice, sample(face)).success
    revision = db.revision()
    conflict = service.enroll(bob, sample(unit(21, base=face, noise=0.01)))
    assert conflict.code == DUPLICATE_CONFLICT and not conflict.success
    assert conflict.conflicting_person_id == alice and conflict.conflict_similarity > 0.9
    assert db.revision() == revision and db.list_embeddings(bob) == []
    override = service.enroll(bob, sample(unit(21, base=face, noise=0.01)),
                              override_conflict=True, requested_by='supervisor')
    assert override.success and override.conflicting_person_id == alice
    assert db.recent_audit_events(1)[0]['details']['conflict_override'] is True


def test_enroll_unrelated_person_has_no_conflict(service):
    alice, bob = service.create_person('Alice'), service.create_person('Bob')
    assert service.enroll(alice, sample(unit(30))).success
    assert service.enroll(bob, sample(unit(31))).success


def test_enroll_rejections(service, db):
    alice = service.create_person('Alice')
    assert service.enroll(alice, sample(unit(1), passed=False)).code == LOW_QUALITY
    assert service.enroll(alice, sample(unit(1), valid=False)).code == INVALID_EMBEDDING
    assert service.enroll(alice, sample(unit(1), sha=SHA_B)).code == MODEL_MISMATCH
    assert service.enroll('psn_missing', sample(unit(1))).code == PERSON_NOT_FOUND
    service.set_person_enabled(alice, False)
    assert service.enroll(alice, sample(unit(1))).code == PERSON_DISABLED
    assert db.list_embeddings(alice) == []


def test_only_explicit_enrollment_writes_embeddings():
    """No perception module may add embeddings except the enrollment service."""
    allowed = {'face_identity_db.py', 'face_enrollment_service.py'}
    offenders = [
        path.name for path in PACKAGE_DIR.glob('*.py')
        if path.name not in allowed and 'add_embedding(' in path.read_text()
    ]
    assert offenders == []
