"""Transactional task memory with bounded retention."""

import json
from pathlib import Path
import sqlite3
import time

from humanoid_skill_interfaces.msg import SkillCommand, TaskRecord
from rosidl_runtime_py import set_message_fields
from rosidl_runtime_py.convert import message_to_ordereddict


OUTCOMES = frozenset((TaskRecord.SUCCEEDED, TaskRecord.FAILED, TaskRecord.CANCELED))
TRANSITIONS = {
    TaskRecord.PROPOSED: OUTCOMES | {
        TaskRecord.CONFIRMED, TaskRecord.RUNNING, TaskRecord.REJECTED,
    },
    TaskRecord.CONFIRMED: OUTCOMES | {TaskRecord.RUNNING},
    TaskRecord.RUNNING: OUTCOMES,
}


def valid_identity(source, request_id):
    """Check the identity of a decoded command."""
    return all(0 < len(value) <= 128 and value.isprintable() and bool(value.strip())
               for value in (source, request_id))


def as_task(row):
    """Restore the ROS task record and its embedded skill command."""
    command = SkillCommand()
    set_message_fields(command, json.loads(row['command_json']))
    return TaskRecord(
        command=command, state=row['state'], reason=row['reason'],
        created_at_ns=row['created_at_ns'], updated_at_ns=row['updated_at_ns'],
    )


def encode_command(command):
    """Serialize the full typed command for storage and comparison."""
    return json.dumps(message_to_ordereddict(command), separators=(',', ':'))


class TaskStore:
    """Persist the latest observed state for each source and request ID."""

    def __init__(self, path, max_tasks):
        """Open or initialize a dedicated SQLite database."""
        if not 1 <= max_tasks <= 10_000:
            raise ValueError('max_tasks must be between 1 and 10000')
        if not path.strip():
            raise ValueError('database_path must identify a file')
        path = Path(path).expanduser().resolve()
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.max_tasks = max_tasks
        self.db = sqlite3.connect(path, timeout=2.0)
        self.db.row_factory = sqlite3.Row
        try:
            with self.db:
                self.db.execute('BEGIN IMMEDIATE')
                self.initialize()
                self.prune()
        except (ValueError, sqlite3.Error):
            self.close()
            raise

    def initialize(self):
        """Create a versioned schema without altering an unrelated database."""
        version = self.db.execute('PRAGMA user_version').fetchone()[0]
        tables = {
            row[0] for row in self.db.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'",
            )
        }
        if version == 2 and tables == {'skill_tasks'}:
            return
        if version == 1 and tables == {'skill_tasks'}:
            self.migrate_activity_order()
        elif version == 0 and not tables:
            self.create_tasks_table()
        else:
            raise ValueError('Unsupported task memory database')
        self.db.execute('CREATE INDEX skill_tasks_recent ON skill_tasks(activity_order DESC)')
        self.db.execute('PRAGMA user_version = 2')

    def create_tasks_table(self):
        """Create the task table in an empty database."""
        self.db.execute("""
            CREATE TABLE skill_tasks (
                source TEXT NOT NULL,
                request_id TEXT NOT NULL,
                command_json TEXT NOT NULL,
                state TEXT NOT NULL,
                reason TEXT NOT NULL,
                created_at_ns INTEGER NOT NULL,
                updated_at_ns INTEGER NOT NULL,
                activity_order INTEGER NOT NULL,
                PRIMARY KEY (source, request_id)
            )
        """)

    def migrate_activity_order(self):
        """Retain existing task context and relative recency when upgrading from version 1."""
        self.db.execute(
            'ALTER TABLE skill_tasks ADD COLUMN activity_order INTEGER NOT NULL DEFAULT 0',
        )
        rows = self.db.execute(
            'SELECT rowid FROM skill_tasks ORDER BY updated_at_ns, rowid',
        ).fetchall()
        self.db.executemany(
            'UPDATE skill_tasks SET activity_order = ? WHERE rowid = ?',
            ((activity_order, row[0]) for activity_order, row in enumerate(rows, start=1)),
        )
        self.db.execute('DROP INDEX IF EXISTS skill_tasks_recent')

    def next_activity_order(self):
        """Allocate a write order inside the transaction, independent of wall-clock changes."""
        return self.db.execute(
            'SELECT COALESCE(MAX(activity_order), 0) + 1 FROM skill_tasks',
        ).fetchone()[0]

    def prune(self):
        """Keep the most recently updated tasks within the configured capacity."""
        self.db.execute("""
            DELETE FROM skill_tasks
            WHERE rowid IN (
                SELECT rowid FROM skill_tasks
                ORDER BY activity_order DESC
                LIMIT -1 OFFSET ?
            )
        """, (self.max_tasks,))

    def find(self, source, request_id):
        """Find the unique SQLite record for one request."""
        return self.db.execute(
            'SELECT * FROM skill_tasks WHERE source = ? AND request_id = ?', (source, request_id),
        ).fetchone()

    def record(self, command):
        """Store an immutable candidate and treat an exact replay as idempotent."""
        if (not valid_identity(command.source, command.request_id)
                or not 0 < len(command.skill) <= 128 or not command.skill.isprintable()
                or not command.skill.strip()):
            return False, 'invalid_command'
        if any(len(value) > 512 for value in (
            command.object_name, command.destination, command.detection_class,
            command.detection_header.frame_id,
        )):
            return False, 'invalid_command'
        encoded = encode_command(command)
        with self.db:
            self.db.execute('BEGIN IMMEDIATE')
            row = self.find(command.source, command.request_id)
            if row is not None:
                if row['command_json'] == encoded:
                    return True, 'duplicate'
                return False, 'command_conflict'
            now = time.time_ns()
            self.db.execute("""
                INSERT INTO skill_tasks
                    (source, request_id, command_json, state, reason, created_at_ns, updated_at_ns,
                     activity_order)
                VALUES (?, ?, ?, ?, '', ?, ?, ?)
            """, (command.source, command.request_id, encoded, TaskRecord.PROPOSED, now, now,
                  self.next_activity_order()))
            self.prune()
        return True, 'recorded'

    def update(self, source, request_id, state, reason, expected_candidate=None):
        """Record an observed lifecycle update and keep retries idempotent."""
        if not valid_identity(source, request_id):
            return False, 'invalid_identity'
        if len(reason) > 512:
            return False, 'invalid_reason'
        with self.db:
            self.db.execute('BEGIN IMMEDIATE')
            row = self.find(source, request_id)
            if row is None:
                return False, 'task_not_found'
            current = row['state']
            if expected_candidate is not None:
                if row['command_json'] != encode_command(expected_candidate):
                    return False, 'candidate_mismatch'
                if current != TaskRecord.PROPOSED:
                    return False, 'task_not_proposed'
            if state == current and reason == row['reason']:
                return True, 'duplicate'
            if state not in TRANSITIONS.get(current, ()):
                return False, 'invalid_transition'
            now = max(time.time_ns(), row['updated_at_ns'] + 1)
            self.db.execute("""
                UPDATE skill_tasks SET state = ?, reason = ?, updated_at_ns = ?, activity_order = ?
                WHERE source = ? AND request_id = ?
            """, (state, reason, now, self.next_activity_order(), source, request_id))
        return True, 'updated'

    def get(self, source='', request_id='', limit=0):
        """Read an exact task or a bounded list ordered by most recent update."""
        if source or request_id:
            if not valid_identity(source, request_id):
                return False, 'invalid_identity', []
            row = self.find(source, request_id)
            if row is None:
                return False, 'task_not_found', []
            return True, 'found', [as_task(row)]
        if not 0 <= limit <= 200:
            return False, 'invalid_limit', []
        rows = self.db.execute("""
            SELECT * FROM skill_tasks ORDER BY activity_order DESC LIMIT ?
        """, (limit or 20,))
        return True, 'found', [as_task(row) for row in rows]

    def close(self):
        """Close the task memory database."""
        self.db.close()
