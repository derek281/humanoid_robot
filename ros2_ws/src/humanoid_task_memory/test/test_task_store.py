"""Verify task history, idempotence and SQLite persistence."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from itertools import count
import json
from pathlib import Path
import sqlite3
from threading import Barrier
from types import SimpleNamespace

from humanoid_skill_interfaces.msg import SkillCommand, TaskRecord
from humanoid_task_memory import task_store
import pytest
from rosidl_runtime_py.convert import message_to_ordereddict


@pytest.fixture
def path(tmp_path):
    """Use a dedicated database under the test directory."""
    return str(tmp_path / 'memory' / 'tasks.sqlite3')


def command(request_id='request-01', source='vla'):
    """Build a grounded grasp command with an exact acquisition reference."""
    message = SkillCommand(
        request_id=request_id, source=source, skill='grasp_object', requires_confirmation=True,
        object_name='빨간 컵', has_detection=True, detection_index=7, detection_class='cup',
    )
    message.detection_header.frame_id = 'camera_color_optical_frame'
    message.detection_header.stamp.sec = 24
    message.detection_header.stamp.nanosec = 91
    return message


def get_one(store, source='vla', request_id='request-01'):
    """Retrieve one exact task by its composite identity."""
    ok, reason, tasks = store.get(source, request_id)
    assert ok and reason == 'found'
    task, = tasks
    return task


def test_context_and_state_restore_after_restart(path):
    """Persist typed arguments, detection metadata, and latest state."""
    original = command()
    with closing(task_store.TaskStore(path, 512)) as store:
        assert store.record(original) == (True, 'recorded')
        created = get_one(store)
        assert created.state == TaskRecord.PROPOSED
        assert store.update('vla', original.request_id, TaskRecord.CONFIRMED, 'user approved') == (
            True, 'updated',
        )
        assert store.update('vla', original.request_id, TaskRecord.RUNNING, '') == (
            True, 'updated',
        )
        assert store.update('vla', original.request_id, TaskRecord.SUCCEEDED, 'picked up') == (
            True, 'updated',
        )

    with closing(task_store.TaskStore(path, 512)) as store:
        result = get_one(store)
        assert result.command == original
        assert result.state == TaskRecord.SUCCEEDED and result.reason == 'picked up'
        assert result.created_at_ns == created.created_at_ns
        assert result.updated_at_ns > created.updated_at_ns
        assert store.record(original) == (True, 'duplicate')
        assert get_one(store) == result


def test_distinct_sources_and_command_conflict(path):
    """Distinguish sources and preserve a command's original arguments."""
    with closing(task_store.TaskStore(path, 512)) as store:
        original = command()
        assert store.record(original) == (True, 'recorded')
        assert store.record(command(source='voice')) == (True, 'recorded')
        changed = command()
        changed.object_name = 'blue cup'
        assert store.record(changed) == (False, 'command_conflict')
        assert get_one(store).command == original
        assert get_one(store, 'voice').command.source == 'voice'


def test_duplicate_updates_and_no_state_regression(path):
    """Keep a terminal result and its timestamp through retries or late updates."""
    with closing(task_store.TaskStore(path, 512)) as store:
        store.record(command())
        assert store.update('vla', 'request-01', TaskRecord.REJECTED, 'declined') == (
            True, 'updated',
        )
        original = get_one(store)
        assert store.update('vla', 'request-01', TaskRecord.REJECTED, 'declined') == (
            True, 'duplicate',
        )
        for state, reason in ((TaskRecord.REJECTED, 'different'), (TaskRecord.RUNNING, '')):
            assert store.update('vla', 'request-01', state, reason) == (
                False, 'invalid_transition',
            )
        assert get_one(store) == original


def test_confirmation_update_binds_exact_proposed_candidate(path):
    """Require the exact review snapshot and allow one confirming transition."""
    original = command()
    altered = command()
    altered.detection_header.stamp.nanosec += 1
    with closing(task_store.TaskStore(path, 512)) as store:
        store.record(original)
        assert store.update('vla', original.request_id, TaskRecord.CONFIRMED, 'approved',
                            altered) == (False, 'candidate_mismatch')
        assert store.update('vla', original.request_id, TaskRecord.CONFIRMED, 'approved',
                            original) == (True, 'updated')
        assert store.update('vla', original.request_id, TaskRecord.CONFIRMED, 'approved',
                            original) == (False, 'task_not_proposed')
        assert get_one(store).command == original


def test_execution_result_can_arrive_without_intermediate_events(path):
    """Remember an observed outcome even when the executor only reported its result."""
    with closing(task_store.TaskStore(path, 512)) as store:
        store.record(command())
        assert store.update('vla', 'request-01', TaskRecord.FAILED, 'target lost') == (
            True, 'updated',
        )
        assert store.update('vla', 'missing', TaskRecord.FAILED, 'target lost') == (
            False, 'task_not_found',
        )
        assert get_one(store).state == TaskRecord.FAILED


def test_recency_and_retention(path, monkeypatch):
    """Keep recently updated tasks and enforce query and storage limits."""
    clock = count(start=1_000)
    monkeypatch.setattr(task_store, 'time', SimpleNamespace(time_ns=lambda: next(clock)))
    with closing(task_store.TaskStore(path, 2)) as store:
        store.record(command('first'))
        store.record(command('second'))
        store.update('vla', 'first', TaskRecord.RUNNING, '')
        store.record(command('third'))
        ok, _, tasks = store.get()
        assert ok and [task.command.request_id for task in tasks] == ['third', 'first']
        assert len(store.get(limit=1)[2]) == 1
        assert store.get('vla', 'second') == (False, 'task_not_found', [])
        assert store.get('vla', '') == (False, 'invalid_identity', [])
        assert store.get(limit=201) == (False, 'invalid_limit', [])

    with closing(task_store.TaskStore(path, 1)) as store:
        assert [task.command.request_id for task in store.get()[2]] == ['third']


def test_wall_clock_rollback_does_not_evict_new_writes(path, monkeypatch):
    """Retain newly created and updated tasks across a backwards clock adjustment."""
    clock = iter((1_000, 1_100, 900, 901))
    monkeypatch.setattr(task_store, 'time', SimpleNamespace(time_ns=lambda: next(clock)))
    with closing(task_store.TaskStore(path, 2)) as store:
        store.record(command('first'))
        store.record(command('second'))
        store.update('vla', 'first', TaskRecord.RUNNING, '')
        assert [task.command.request_id for task in store.get()[2]] == ['first', 'second']
        assert store.record(command('third')) == (True, 'recorded')
        assert [task.command.request_id for task in store.get()[2]] == ['third', 'first']
        assert store.get('vla', 'second') == (False, 'task_not_found', [])


def test_migrate_version_one_context_and_order(path, monkeypatch):
    """Preserve legacy task records, timestamps and recency on upgrade."""
    Path(path).parent.mkdir()
    original = command('first')
    with closing(sqlite3.connect(path)) as db, db:
        db.executescript("""
            CREATE TABLE skill_tasks (
                source TEXT NOT NULL,
                request_id TEXT NOT NULL,
                command_json TEXT NOT NULL,
                state TEXT NOT NULL,
                reason TEXT NOT NULL,
                created_at_ns INTEGER NOT NULL,
                updated_at_ns INTEGER NOT NULL,
                PRIMARY KEY (source, request_id)
            );
            CREATE INDEX skill_tasks_recent ON skill_tasks(updated_at_ns DESC);
            PRAGMA user_version = 1;
        """)
        for value in (original, command('second')):
            encoded = json.dumps(message_to_ordereddict(value), separators=(',', ':'))
            db.execute('INSERT INTO skill_tasks VALUES (?, ?, ?, ?, ?, ?, ?)',
                       ('vla', value.request_id, encoded, TaskRecord.RUNNING, 'observed', 20, 50))

    monkeypatch.setattr(task_store, 'time', SimpleNamespace(time_ns=lambda: 10))
    with closing(task_store.TaskStore(path, 3)) as store:
        assert [task.command.request_id for task in store.get()[2]] == ['second', 'first']
        restored = get_one(store, request_id='first')
        assert restored == TaskRecord(
            command=original, state=TaskRecord.RUNNING, reason='observed',
            created_at_ns=20, updated_at_ns=50,
        )
        store.record(command('third'))

    with closing(task_store.TaskStore(path, 3)) as store:
        assert [task.command.request_id for task in store.get()[2]] == ['third', 'second', 'first']
        assert get_one(store, request_id='first') == restored


def test_rollback_keeps_old_rows_on_failed_prune(path, monkeypatch):
    """Roll back both insertion and retention when the transaction fails."""
    with closing(task_store.TaskStore(path, 1)) as store:
        assert store.record(command('original')) == (True, 'recorded')

        def fail():
            raise sqlite3.OperationalError('simulated storage failure')

        monkeypatch.setattr(store, 'prune', fail)
        with pytest.raises(sqlite3.OperationalError, match='simulated storage failure'):
            store.record(command('new'))
        assert store.get('vla', 'new') == (False, 'task_not_found', [])
        assert get_one(store, request_id='original').state == TaskRecord.PROPOSED


def test_concurrent_updates_do_not_overwrite_a_terminal_state(path):
    """Serialize competing terminal results from separate SQLite connections."""
    with closing(task_store.TaskStore(path, 2)) as store:
        store.record(command())
    barrier = Barrier(2, timeout=10)

    def update(state):
        with closing(task_store.TaskStore(path, 2)) as store:
            barrier.wait()
            return store.update('vla', 'request-01', state, state)

    outcomes = TaskRecord.REJECTED, TaskRecord.CANCELED
    with ThreadPoolExecutor(max_workers=2) as pool:
        assert set(pool.map(update, outcomes)) == {
            (True, 'updated'), (False, 'invalid_transition'),
        }
    with closing(task_store.TaskStore(path, 2)) as store:
        assert get_one(store).state in outcomes


def test_refuse_existing_unrelated_database(path):
    """Keep the saved-action database separate from task state storage."""
    with closing(task_store.TaskStore(path, 1)):
        pass
    with closing(sqlite3.connect(path)) as connection, connection:
        connection.execute('DROP TABLE skill_tasks')
        connection.execute('CREATE TABLE saved_poses (id INTEGER PRIMARY KEY)')
        connection.execute('PRAGMA user_version = 0')
    with pytest.raises(ValueError, match='Unsupported task memory database'):
        task_store.TaskStore(path, 1)
    with closing(sqlite3.connect(path)) as connection:
        tables = connection.execute("SELECT name FROM sqlite_master WHERE type='table'")
        assert [row[0] for row in tables] == ['saved_poses']
