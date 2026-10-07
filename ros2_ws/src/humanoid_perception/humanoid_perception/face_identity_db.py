#!/usr/bin/env python3
"""Shared multi-robot face identity database (SQLite, ROS-independent).

One database for every robot (ASIMOV, Unitree R1, Booster T2, ...):

    /home/member1/robot_project/shared/face_recognition/database/face_identity.db

Design rules
------------
* ``person_id`` is a random UUID-based id (``psn_<32 hex>``), never derived
  from the display name or the machine, so it is stable across robots.
* Embeddings are stored as little-endian float32 BLOBs of exactly 512 values,
  L2-normalized, together with the producing model id and model SHA256.
  Embeddings from a different model are never compared (see face_matcher).
* Every mutating operation runs in one ``BEGIN IMMEDIATE`` transaction that
  also increments ``database_revision``; readers use the revision to know
  when to reload. A failure rolls the whole operation back.
* ``audit_events`` records actions (who/what/when/revision); it never
  contains embeddings.
* There is no generic SQL entry point: only the explicit operations below.
"""

from __future__ import annotations

from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import datetime, timezone
import json
from pathlib import Path
import sqlite3
import threading
from typing import Dict, Iterator, List, Optional, Tuple
import uuid

import numpy as np


DEFAULT_DATABASE_PATH = (
    '/home/member1/robot_project/shared/face_recognition/database/face_identity.db')
SCHEMA_VERSION = 1
EMBEDDING_DIM = 512
EMBEDDING_DTYPE = 'float32_le'
NORM_TOLERANCE = 1e-3


class FaceDatabaseError(RuntimeError):
    """Base class for identity database errors."""


class DatabaseUnavailableError(FaceDatabaseError):
    """The database file cannot be opened or queried."""


class SchemaUnsupportedError(FaceDatabaseError):
    """The database schema is newer than this code supports (or unreadable)."""


class EmbeddingValidationError(FaceDatabaseError, ValueError):
    """An embedding failed dimension / finiteness / normalization checks."""


class RecordNotFoundError(FaceDatabaseError, KeyError):
    """A person or embedding id does not exist."""


class PersonDisabledError(FaceDatabaseError):
    """The operation requires an enabled person."""


# version -> statements that migrate from version-1 to version.
MIGRATIONS: Dict[int, List[str]] = {
    1: [
        """
        CREATE TABLE database_metadata (
            singleton         INTEGER PRIMARY KEY CHECK (singleton = 1),
            schema_version    INTEGER NOT NULL,
            database_revision INTEGER NOT NULL DEFAULT 0,
            database_uuid     TEXT    NOT NULL,
            created_at        TEXT    NOT NULL,
            updated_at        TEXT    NOT NULL
        )
        """,
        """
        CREATE TABLE persons (
            person_id     TEXT PRIMARY KEY,
            display_name  TEXT NOT NULL CHECK (length(trim(display_name)) > 0),
            enabled       INTEGER NOT NULL DEFAULT 1 CHECK (enabled IN (0, 1)),
            created_at    TEXT NOT NULL,
            updated_at    TEXT NOT NULL,
            metadata_json TEXT NOT NULL DEFAULT '{}'
        )
        """,
        """
        CREATE TABLE face_embeddings (
            embedding_id    TEXT PRIMARY KEY,
            person_id       TEXT NOT NULL REFERENCES persons(person_id) ON DELETE RESTRICT,
            embedding       BLOB NOT NULL,
            embedding_dim   INTEGER NOT NULL CHECK (embedding_dim = 512),
            embedding_dtype TEXT NOT NULL DEFAULT 'float32_le'
                            CHECK (embedding_dtype = 'float32_le'),
            model_id        TEXT NOT NULL,
            model_sha256    TEXT NOT NULL CHECK (length(model_sha256) = 64),
            quality_score   REAL,
            source_robot    TEXT NOT NULL DEFAULT '',
            source_camera   TEXT NOT NULL DEFAULT '',
            enabled         INTEGER NOT NULL DEFAULT 1 CHECK (enabled IN (0, 1)),
            created_at      TEXT NOT NULL,
            revoked_at      TEXT,
            revoke_reason   TEXT,
            CHECK (length(embedding) = embedding_dim * 4)
        )
        """,
        'CREATE INDEX idx_face_embeddings_person ON face_embeddings(person_id)',
        'CREATE INDEX idx_face_embeddings_model ON face_embeddings(model_sha256, enabled)',
        """
        CREATE TABLE audit_events (
            event_id          INTEGER PRIMARY KEY AUTOINCREMENT,
            created_at        TEXT NOT NULL,
            action            TEXT NOT NULL,
            person_id         TEXT,
            embedding_id      TEXT,
            requested_by      TEXT NOT NULL DEFAULT '',
            source_robot      TEXT NOT NULL DEFAULT '',
            database_revision INTEGER NOT NULL,
            details_json      TEXT NOT NULL DEFAULT '{}'
        )
        """,
    ],
}


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec='milliseconds')


def new_person_id() -> str:
    return f'psn_{uuid.uuid4().hex}'


def new_embedding_id() -> str:
    return f'emb_{uuid.uuid4().hex}'


def validate_embedding(embedding) -> np.ndarray:
    """Return a float32 [512] unit vector or raise ``EmbeddingValidationError``."""
    try:
        vector = np.asarray(embedding, dtype=np.float32)
    except (TypeError, ValueError) as exc:
        raise EmbeddingValidationError(f'embedding is not numeric: {exc}') from exc
    if vector.shape != (EMBEDDING_DIM,):
        raise EmbeddingValidationError(
            f'embedding must have shape ({EMBEDDING_DIM},), got {vector.shape}')
    if not np.isfinite(vector).all():
        raise EmbeddingValidationError('embedding contains NaN or Inf')
    norm = float(np.linalg.norm(vector.astype(np.float64)))
    if abs(norm - 1.0) > NORM_TOLERANCE:
        raise EmbeddingValidationError(f'embedding must be L2-normalized (norm={norm:.6f})')
    return vector


def embedding_to_blob(vector: np.ndarray) -> bytes:
    return np.ascontiguousarray(vector, dtype='<f4').tobytes()


def blob_to_embedding(blob: bytes) -> np.ndarray:
    if len(blob) != EMBEDDING_DIM * 4:
        raise EmbeddingValidationError(f'embedding blob has {len(blob)} bytes')
    return np.frombuffer(blob, dtype='<f4').astype(np.float32)


def _validate_sha256(model_sha256: str) -> str:
    value = (model_sha256 or '').lower()
    if len(value) != 64 or any(c not in '0123456789abcdef' for c in value):
        raise EmbeddingValidationError('model_sha256 must be 64 hex characters')
    return value


@dataclass(frozen=True)
class PersonRecord:
    person_id: str
    display_name: str
    enabled: bool
    created_at: str
    updated_at: str
    metadata: Dict[str, object]
    embedding_count: int = 0
    enabled_embedding_count: int = 0


@dataclass(frozen=True)
class EmbeddingRecord:
    embedding_id: str
    person_id: str
    model_id: str
    model_sha256: str
    quality_score: Optional[float]
    source_robot: str
    source_camera: str
    enabled: bool
    created_at: str
    embedding: np.ndarray = field(repr=False)


@dataclass(frozen=True)
class GallerySnapshot:
    """Consistent read of enabled persons' enabled embeddings at one revision."""

    database_revision: int
    schema_version: int
    records: List[EmbeddingRecord]
    display_names: Dict[str, str]
    enabled_person_count: int


@dataclass(frozen=True)
class DatabaseStats:
    schema_version: int
    database_revision: int
    database_uuid: str
    person_count: int
    enabled_person_count: int
    embedding_count: int
    enabled_embedding_count: int


class FaceIdentityDB:
    """Thread-safe handle on the shared SQLite identity database."""

    def __init__(self, path: str = DEFAULT_DATABASE_PATH, create: bool = True,
                 busy_timeout_ms: int = 5000, open_now: bool = True) -> None:
        """Open (or, with ``create``, initialize) the database.

        ``open_now=False`` defers opening to the first ``reopen()``, so a
        long-running node can start, report the database as unavailable and
        retry instead of failing at construction.
        """
        self.path = str(Path(path).expanduser())
        self.create = create
        self.busy_timeout_ms = int(busy_timeout_ms)
        self._lock = threading.RLock()
        self._conn: Optional[sqlite3.Connection] = None
        if open_now:
            self.open()

    # ------------------------------------------------------------------
    # Connection management
    # ------------------------------------------------------------------

    def open(self) -> None:
        with self._lock:
            self.close()
            path = Path(self.path)
            if not path.exists() and not self.create:
                raise DatabaseUnavailableError(f'database does not exist: {self.path}')
            try:
                path.parent.mkdir(parents=True, exist_ok=True)
                conn = sqlite3.connect(
                    self.path, timeout=self.busy_timeout_ms / 1000.0,
                    isolation_level=None, check_same_thread=False)
                conn.execute(f'PRAGMA busy_timeout = {self.busy_timeout_ms}')
                conn.execute('PRAGMA foreign_keys = ON')
                mode = conn.execute('PRAGMA journal_mode = WAL').fetchone()[0]
                if str(mode).lower() != 'wal':
                    raise DatabaseUnavailableError(f'cannot enable WAL (journal_mode={mode})')
                # Enrollment writes are rare; favor durability over speed.
                conn.execute('PRAGMA synchronous = FULL')
            except sqlite3.Error as exc:
                raise DatabaseUnavailableError(f'cannot open {self.path}: {exc}') from exc
            self._conn = conn
            try:
                self._migrate()
            except Exception:
                self.close()
                raise

    def close(self) -> None:
        with self._lock:
            if self._conn is not None:
                try:
                    self._conn.close()
                finally:
                    self._conn = None

    def reopen(self) -> None:
        self.open()

    @property
    def is_open(self) -> bool:
        return self._conn is not None

    def _connection(self) -> sqlite3.Connection:
        if self._conn is None:
            raise DatabaseUnavailableError(f'database is closed: {self.path}')
        return self._conn

    def __enter__(self) -> 'FaceIdentityDB':
        return self

    def __exit__(self, *exc) -> None:
        self.close()

    # ------------------------------------------------------------------
    # Schema
    # ------------------------------------------------------------------

    def _migrate(self) -> None:
        conn = self._connection()
        try:
            current = int(conn.execute('PRAGMA user_version').fetchone()[0])
        except sqlite3.DatabaseError as exc:
            raise DatabaseUnavailableError(f'cannot read schema of {self.path}: {exc}') from exc
        if current > SCHEMA_VERSION:
            raise SchemaUnsupportedError(
                f'database schema v{current} is newer than supported v{SCHEMA_VERSION}')
        if current == 0:
            tables = conn.execute(
                "SELECT count(*) FROM sqlite_master WHERE type='table'").fetchone()[0]
            if tables:
                raise SchemaUnsupportedError(
                    f'{self.path} has tables but no face-identity schema version')
        for version in range(current + 1, SCHEMA_VERSION + 1):
            now = utc_now()
            try:
                conn.execute('BEGIN IMMEDIATE')
                for statement in MIGRATIONS[version]:
                    conn.execute(statement)
                if version == 1:
                    conn.execute(
                        'INSERT INTO database_metadata (singleton, schema_version, '
                        'database_revision, database_uuid, created_at, updated_at) '
                        'VALUES (1, ?, 0, ?, ?, ?)',
                        (version, uuid.uuid4().hex, now, now))
                conn.execute(
                    'UPDATE database_metadata SET schema_version = ?, updated_at = ?',
                    (version, now))
                conn.execute(f'PRAGMA user_version = {version}')
                conn.execute('COMMIT')
            except Exception as exc:
                conn.execute('ROLLBACK')
                raise FaceDatabaseError(f'migration to schema v{version} failed: {exc}') from exc

        row = conn.execute(
            'SELECT schema_version FROM database_metadata WHERE singleton = 1').fetchone()
        if row is None or int(row[0]) != SCHEMA_VERSION:
            raise SchemaUnsupportedError(f'database_metadata inconsistent: {row}')

    def schema_version(self) -> int:
        with self._lock:
            return int(self._query_one('PRAGMA user_version')[0])

    def revision(self) -> int:
        with self._lock:
            row = self._query_one(
                'SELECT database_revision FROM database_metadata WHERE singleton = 1')
            if row is None:
                raise SchemaUnsupportedError('database_metadata row missing')
            return int(row[0])

    def integrity_check(self, full: bool = False) -> Tuple[bool, List[str]]:
        """Run SQLite quick/integrity check plus foreign-key check."""
        with self._lock:
            pragma = 'PRAGMA integrity_check' if full else 'PRAGMA quick_check'
            try:
                messages = [str(r[0]) for r in self._connection().execute(pragma).fetchall()]
                fk = self._connection().execute('PRAGMA foreign_key_check').fetchall()
            except sqlite3.Error as exc:
                return False, [f'integrity check failed to run: {exc}']
            problems = [m for m in messages if m != 'ok']
            problems += [f'foreign key violation: {tuple(r)}' for r in fk]
            return not problems, problems or ['ok']

    def _query_one(self, sql: str, params: Tuple = ()):
        try:
            return self._connection().execute(sql, params).fetchone()
        except sqlite3.Error as exc:
            raise DatabaseUnavailableError(f'query failed: {exc}') from exc

    # ------------------------------------------------------------------
    # Write transaction (every write bumps database_revision)
    # ------------------------------------------------------------------

    @contextmanager
    def _write(self, action: str, person_id: Optional[str] = None,
               embedding_id: Optional[str] = None, requested_by: str = '',
               source_robot: str = '', details: Optional[Dict] = None) -> Iterator:
        with self._lock:
            conn = self._connection()
            try:
                conn.execute('BEGIN IMMEDIATE')
            except sqlite3.Error as exc:
                raise DatabaseUnavailableError(f'cannot start transaction: {exc}') from exc
            try:
                audit = {'person_id': person_id, 'embedding_id': embedding_id,
                         'details': dict(details or {})}
                yield conn, audit
                now = utc_now()
                conn.execute(
                    'UPDATE database_metadata SET database_revision = database_revision + 1, '
                    'updated_at = ? WHERE singleton = 1', (now,))
                revision = conn.execute(
                    'SELECT database_revision FROM database_metadata').fetchone()[0]
                conn.execute(
                    'INSERT INTO audit_events (created_at, action, person_id, embedding_id, '
                    'requested_by, source_robot, database_revision, details_json) '
                    'VALUES (?, ?, ?, ?, ?, ?, ?, ?)',
                    (now, action, audit['person_id'], audit['embedding_id'], requested_by,
                     source_robot, revision, json.dumps(audit['details'], sort_keys=True)))
                conn.execute('COMMIT')
            except BaseException:
                try:
                    conn.execute('ROLLBACK')
                except sqlite3.Error:
                    pass
                raise

    # ------------------------------------------------------------------
    # Persons
    # ------------------------------------------------------------------

    def create_person(self, display_name: str, metadata: Optional[Dict] = None,
                      requested_by: str = '', source_robot: str = '') -> str:
        name = (display_name or '').strip()
        if not name:
            raise ValueError('display_name must not be empty')
        metadata_json = json.dumps(metadata or {}, sort_keys=True)
        person_id = new_person_id()
        now = utc_now()
        with self._write('CREATE_PERSON', person_id=person_id, requested_by=requested_by,
                         source_robot=source_robot) as (conn, _):
            conn.execute(
                'INSERT INTO persons (person_id, display_name, enabled, created_at, '
                'updated_at, metadata_json) VALUES (?, ?, 1, ?, ?, ?)',
                (person_id, name, now, now, metadata_json))
        return person_id

    def _person_from_row(self, row) -> PersonRecord:
        return PersonRecord(
            person_id=row[0], display_name=row[1], enabled=bool(row[2]), created_at=row[3],
            updated_at=row[4], metadata=json.loads(row[5] or '{}'),
            embedding_count=int(row[6] or 0), enabled_embedding_count=int(row[7] or 0))

    _PERSON_SELECT = (
        'SELECT p.person_id, p.display_name, p.enabled, p.created_at, p.updated_at, '
        'p.metadata_json, count(e.embedding_id), coalesce(sum(e.enabled), 0) '
        'FROM persons p LEFT JOIN face_embeddings e ON e.person_id = p.person_id ')

    def get_person(self, person_id: str) -> Optional[PersonRecord]:
        with self._lock:
            row = self._query_one(
                self._PERSON_SELECT + 'WHERE p.person_id = ? GROUP BY p.person_id',
                (person_id,))
            return self._person_from_row(row) if row else None

    def list_persons(self, include_disabled: bool = True) -> List[PersonRecord]:
        with self._lock:
            where = '' if include_disabled else 'WHERE p.enabled = 1 '
            try:
                rows = self._connection().execute(
                    self._PERSON_SELECT + where +
                    'GROUP BY p.person_id ORDER BY p.created_at, p.person_id').fetchall()
            except sqlite3.Error as exc:
                raise DatabaseUnavailableError(f'query failed: {exc}') from exc
            return [self._person_from_row(r) for r in rows]

    def set_person_enabled(self, person_id: str, enabled: bool, reason: str = '',
                           requested_by: str = '', source_robot: str = '') -> int:
        action = 'ENABLE_PERSON' if enabled else 'DISABLE_PERSON'
        with self._write(action, person_id=person_id, requested_by=requested_by,
                         source_robot=source_robot, details={'reason': reason}) as (conn, _):
            cursor = conn.execute(
                'UPDATE persons SET enabled = ?, updated_at = ? WHERE person_id = ?',
                (1 if enabled else 0, utc_now(), person_id))
            if cursor.rowcount != 1:
                raise RecordNotFoundError(f'person not found: {person_id}')
        return self.revision()

    # ------------------------------------------------------------------
    # Embeddings
    # ------------------------------------------------------------------

    def add_embedding(self, person_id: str, embedding, model_id: str, model_sha256: str,
                      quality_score: Optional[float] = None, source_robot: str = '',
                      source_camera: str = '', requested_by: str = '',
                      details: Optional[Dict] = None) -> str:
        vector = validate_embedding(embedding)
        sha = _validate_sha256(model_sha256)
        if not model_id:
            raise EmbeddingValidationError('model_id must not be empty')
        if quality_score is not None and not np.isfinite(quality_score):
            raise EmbeddingValidationError('quality_score must be finite')
        embedding_id = new_embedding_id()
        audit_details = dict(details or {})
        audit_details.update({'model_id': model_id, 'source_camera': source_camera,
                              'quality_score': quality_score})
        with self._write('ADD_EMBEDDING', person_id=person_id, embedding_id=embedding_id,
                         requested_by=requested_by, source_robot=source_robot,
                         details=audit_details) as (conn, _):
            row = conn.execute(
                'SELECT enabled FROM persons WHERE person_id = ?', (person_id,)).fetchone()
            if row is None:
                raise RecordNotFoundError(f'person not found: {person_id}')
            if not row[0]:
                raise PersonDisabledError(f'person is disabled: {person_id}')
            conn.execute(
                'INSERT INTO face_embeddings (embedding_id, person_id, embedding, '
                'embedding_dim, embedding_dtype, model_id, model_sha256, quality_score, '
                'source_robot, source_camera, enabled, created_at) '
                'VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?)',
                (embedding_id, person_id, embedding_to_blob(vector), EMBEDDING_DIM,
                 EMBEDDING_DTYPE, model_id, sha,
                 None if quality_score is None else float(quality_score),
                 source_robot, source_camera, utc_now()))
        return embedding_id

    def revoke_embedding(self, embedding_id: str, reason: str = '', requested_by: str = '',
                         source_robot: str = '') -> int:
        with self._write('REVOKE_EMBEDDING', embedding_id=embedding_id,
                         requested_by=requested_by, source_robot=source_robot,
                         details={'reason': reason}) as (conn, audit):
            row = conn.execute(
                'SELECT person_id FROM face_embeddings WHERE embedding_id = ?',
                (embedding_id,)).fetchone()
            if row is None:
                raise RecordNotFoundError(f'embedding not found: {embedding_id}')
            audit['person_id'] = row[0]
            conn.execute(
                'UPDATE face_embeddings SET enabled = 0, revoked_at = ?, revoke_reason = ? '
                'WHERE embedding_id = ?', (utc_now(), reason, embedding_id))
        return self.revision()

    def list_embeddings(self, person_id: Optional[str] = None,
                        include_disabled: bool = True) -> List[EmbeddingRecord]:
        clauses, params = [], []
        if person_id is not None:
            clauses.append('person_id = ?')
            params.append(person_id)
        if not include_disabled:
            clauses.append('enabled = 1')
        where = ('WHERE ' + ' AND '.join(clauses)) if clauses else ''
        with self._lock:
            try:
                rows = self._connection().execute(
                    'SELECT embedding_id, person_id, model_id, model_sha256, quality_score, '
                    'source_robot, source_camera, enabled, created_at, embedding '
                    f'FROM face_embeddings {where} ORDER BY created_at, embedding_id',
                    params).fetchall()
            except sqlite3.Error as exc:
                raise DatabaseUnavailableError(f'query failed: {exc}') from exc
        return [self._embedding_from_row(r) for r in rows]

    @staticmethod
    def _embedding_from_row(row) -> EmbeddingRecord:
        return EmbeddingRecord(
            embedding_id=row[0], person_id=row[1], model_id=row[2], model_sha256=row[3],
            quality_score=row[4], source_robot=row[5], source_camera=row[6],
            enabled=bool(row[7]), created_at=row[8], embedding=blob_to_embedding(row[9]))

    def gallery_snapshot(self) -> GallerySnapshot:
        """Read enabled embeddings of enabled persons at one consistent revision."""
        with self._lock:
            conn = self._connection()
            try:
                conn.execute('BEGIN')
                try:
                    meta = conn.execute(
                        'SELECT database_revision, schema_version FROM database_metadata '
                        'WHERE singleton = 1').fetchone()
                    rows = conn.execute(
                        'SELECT e.embedding_id, e.person_id, e.model_id, e.model_sha256, '
                        'e.quality_score, e.source_robot, e.source_camera, e.enabled, '
                        'e.created_at, e.embedding FROM face_embeddings e '
                        'JOIN persons p ON p.person_id = e.person_id '
                        'WHERE e.enabled = 1 AND p.enabled = 1 '
                        'ORDER BY e.person_id, e.embedding_id').fetchall()
                    persons = conn.execute(
                        'SELECT person_id, display_name FROM persons WHERE enabled = 1'
                    ).fetchall()
                finally:
                    conn.execute('COMMIT')
            except sqlite3.Error as exc:
                raise DatabaseUnavailableError(f'gallery read failed: {exc}') from exc
        if meta is None:
            raise SchemaUnsupportedError('database_metadata row missing')
        records = []
        for row in rows:
            records.append(self._embedding_from_row(row))
        return GallerySnapshot(
            database_revision=int(meta[0]), schema_version=int(meta[1]), records=records,
            display_names={pid: name for pid, name in persons},
            enabled_person_count=len(persons))

    # ------------------------------------------------------------------
    # Info / audit
    # ------------------------------------------------------------------

    def stats(self) -> DatabaseStats:
        with self._lock:
            meta = self._query_one(
                'SELECT schema_version, database_revision, database_uuid '
                'FROM database_metadata WHERE singleton = 1')
            persons = self._query_one(
                'SELECT count(*), coalesce(sum(enabled), 0) FROM persons')
            embeddings = self._query_one(
                'SELECT count(*), coalesce(sum(enabled), 0) FROM face_embeddings')
        return DatabaseStats(
            schema_version=int(meta[0]), database_revision=int(meta[1]),
            database_uuid=str(meta[2]), person_count=int(persons[0]),
            enabled_person_count=int(persons[1]), embedding_count=int(embeddings[0]),
            enabled_embedding_count=int(embeddings[1]))

    def recent_audit_events(self, limit: int = 20) -> List[Dict[str, object]]:
        with self._lock:
            try:
                rows = self._connection().execute(
                    'SELECT event_id, created_at, action, person_id, embedding_id, '
                    'requested_by, source_robot, database_revision, details_json '
                    'FROM audit_events ORDER BY event_id DESC LIMIT ?', (int(limit),)).fetchall()
            except sqlite3.Error as exc:
                raise DatabaseUnavailableError(f'query failed: {exc}') from exc
        keys = ('event_id', 'created_at', 'action', 'person_id', 'embedding_id',
                'requested_by', 'source_robot', 'database_revision', 'details')
        return [dict(zip(keys, row[:-1] + (json.loads(row[-1]),))) for row in rows]
