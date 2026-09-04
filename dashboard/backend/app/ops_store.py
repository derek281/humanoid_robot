"""Dashboard 02-71~02-74 operations persistence.

Provides:
- fault current state
- fault transition history
- command audit history
- runtime configuration versions

Uses the existing dashboard SQLite database.
"""

from __future__ import annotations

import json
from pathlib import Path
import sqlite3
import time


DATABASE_PATH = (
    Path(__file__).resolve()
    .parent
    .parent
    /
    "data"
    /
    "dashboard.db"
)


DEFAULT_CONFIG = {
    "schema_version":
        "humanoid.dashboard.runtime-config.v1",

    "frontend_poll_ms":
        500,

    "fault_refresh_ms":
        1000,

    "distributed_stale_after_sec":
        2.0,

    "history_limit":
        100,

    "simulation_only":
        True,

    "physical_output":
        False,

    "physical_transport":
        False,
}


def _connect():

    DATABASE_PATH.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    connection = sqlite3.connect(
        DATABASE_PATH
    )

    connection.row_factory = (
        sqlite3.Row
    )

    return connection


def initialize():

    with _connect() as db:

        db.execute(
            """
            CREATE TABLE IF NOT EXISTS dashboard_fault_state (
                code TEXT PRIMARY KEY,
                active INTEGER NOT NULL,
                severity TEXT NOT NULL,
                source TEXT NOT NULL,
                summary TEXT NOT NULL,
                detail TEXT NOT NULL,
                first_seen REAL NOT NULL,
                last_seen REAL NOT NULL,
                last_change REAL NOT NULL
            )
            """
        )


        db.execute(
            """
            CREATE TABLE IF NOT EXISTS dashboard_fault_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp REAL NOT NULL,
                code TEXT NOT NULL,
                transition TEXT NOT NULL,
                severity TEXT NOT NULL,
                source TEXT NOT NULL,
                summary TEXT NOT NULL,
                detail TEXT NOT NULL
            )
            """
        )


        db.execute(
            """
            CREATE TABLE IF NOT EXISTS dashboard_command_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp REAL NOT NULL,
                method TEXT NOT NULL,
                path TEXT NOT NULL,
                status_code INTEGER NOT NULL,
                source TEXT NOT NULL
            )
            """
        )


        db.execute(
            """
            CREATE TABLE IF NOT EXISTS dashboard_config_versions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                version INTEGER NOT NULL UNIQUE,
                timestamp REAL NOT NULL,
                config_json TEXT NOT NULL
            )
            """
        )


        row = db.execute(
            """
            SELECT COUNT(*) AS count
            FROM dashboard_config_versions
            """
        ).fetchone()


        if int(
            row[
                "count"
            ]
        ) == 0:

            db.execute(
                """
                INSERT INTO dashboard_config_versions (
                    version,
                    timestamp,
                    config_json
                )
                VALUES (?, ?, ?)
                """,
                (
                    1,
                    time.time(),
                    json.dumps(
                        DEFAULT_CONFIG,
                        separators=(
                            ",",
                            ":",
                        ),
                    ),
                ),
            )


        db.commit()


def update_fault(
    *,
    code,
    active,
    severity,
    source,
    summary,
    detail,
):

    initialize()

    now = time.time()


    with _connect() as db:

        current = db.execute(
            """
            SELECT *
            FROM dashboard_fault_state
            WHERE code = ?
            """,
            (
                code,
            ),
        ).fetchone()


        if current is None:

            db.execute(
                """
                INSERT INTO dashboard_fault_state (
                    code,
                    active,
                    severity,
                    source,
                    summary,
                    detail,
                    first_seen,
                    last_seen,
                    last_change
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    code,
                    1 if active else 0,
                    severity,
                    source,
                    summary,
                    detail,
                    now,
                    now,
                    now,
                ),
            )


            if active:

                db.execute(
                    """
                    INSERT INTO dashboard_fault_events (
                        timestamp,
                        code,
                        transition,
                        severity,
                        source,
                        summary,
                        detail
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        now,
                        code,
                        "ACTIVE",
                        severity,
                        source,
                        summary,
                        detail,
                    ),
                )


        else:

            previous_active = bool(
                current[
                    "active"
                ]
            )


            changed = (
                previous_active
                !=
                bool(
                    active
                )
            )


            db.execute(
                """
                UPDATE dashboard_fault_state
                SET active = ?,
                    severity = ?,
                    source = ?,
                    summary = ?,
                    detail = ?,
                    last_seen = ?,
                    last_change = ?
                WHERE code = ?
                """,
                (
                    1 if active else 0,
                    severity,
                    source,
                    summary,
                    detail,
                    now,
                    (
                        now
                        if changed
                        else
                        float(
                            current[
                                "last_change"
                            ]
                        )
                    ),
                    code,
                ),
            )


            if changed:

                db.execute(
                    """
                    INSERT INTO dashboard_fault_events (
                        timestamp,
                        code,
                        transition,
                        severity,
                        source,
                        summary,
                        detail
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        now,
                        code,
                        (
                            "ACTIVE"
                            if active
                            else
                            "RESOLVED"
                        ),
                        severity,
                        source,
                        summary,
                        detail,
                    ),
                )


        db.commit()


def active_faults():

    initialize()


    with _connect() as db:

        rows = db.execute(
            """
            SELECT *
            FROM dashboard_fault_state
            WHERE active = 1
            ORDER BY
                CASE severity
                    WHEN 'ERROR' THEN 0
                    WHEN 'WARN' THEN 1
                    ELSE 2
                END,
                last_change DESC
            """
        ).fetchall()


    return [
        dict(
            row
        )
        for row in rows
    ]


def fault_detail(
    code,
):

    initialize()


    with _connect() as db:

        row = db.execute(
            """
            SELECT *
            FROM dashboard_fault_state
            WHERE code = ?
            """,
            (
                code,
            ),
        ).fetchone()


        history = db.execute(
            """
            SELECT *
            FROM dashboard_fault_events
            WHERE code = ?
            ORDER BY id DESC
            LIMIT 100
            """,
            (
                code,
            ),
        ).fetchall()


    return {
        "state":
            (
                dict(
                    row
                )
                if row
                else None
            ),

        "history":
            [
                dict(
                    item
                )
                for item in history
            ],
    }


def fault_history(
    limit=100,
):

    initialize()


    limit = max(
        1,
        min(
            500,
            int(
                limit
            ),
        ),
    )


    with _connect() as db:

        rows = db.execute(
            """
            SELECT *
            FROM dashboard_fault_events
            ORDER BY id DESC
            LIMIT ?
            """,
            (
                limit,
            ),
        ).fetchall()


    return [
        dict(
            row
        )
        for row in rows
    ]


def log_command_event(
    *,
    method,
    path,
    status_code,
    source="dashboard_http",
):

    initialize()


    with _connect() as db:

        db.execute(
            """
            INSERT INTO dashboard_command_events (
                timestamp,
                method,
                path,
                status_code,
                source
            )
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                time.time(),
                method,
                path,
                int(
                    status_code
                ),
                source,
            ),
        )


        db.commit()


def command_history(
    limit=100,
):

    initialize()


    limit = max(
        1,
        min(
            500,
            int(
                limit
            ),
        ),
    )


    with _connect() as db:

        rows = db.execute(
            """
            SELECT *
            FROM dashboard_command_events
            ORDER BY id DESC
            LIMIT ?
            """,
            (
                limit,
            ),
        ).fetchall()


    return [
        dict(
            row
        )
        for row in rows
    ]


def current_config():

    initialize()


    with _connect() as db:

        row = db.execute(
            """
            SELECT *
            FROM dashboard_config_versions
            ORDER BY version DESC
            LIMIT 1
            """
        ).fetchone()


    return {
        "version":
            int(
                row[
                    "version"
                ]
            ),

        "timestamp":
            float(
                row[
                    "timestamp"
                ]
            ),

        "config":
            json.loads(
                row[
                    "config_json"
                ]
            ),
    }


def save_config(
    config,
):

    initialize()


    with _connect() as db:

        row = db.execute(
            """
            SELECT MAX(version) AS version
            FROM dashboard_config_versions
            """
        ).fetchone()


        next_version = (
            int(
                row[
                    "version"
                ]
                or
                0
            )
            +
            1
        )


        timestamp = time.time()


        db.execute(
            """
            INSERT INTO dashboard_config_versions (
                version,
                timestamp,
                config_json
            )
            VALUES (?, ?, ?)
            """,
            (
                next_version,
                timestamp,
                json.dumps(
                    config,
                    separators=(
                        ",",
                        ":",
                    ),
                ),
            ),
        )


        db.commit()


    return {
        "version":
            next_version,

        "timestamp":
            timestamp,

        "config":
            config,
    }


def config_versions(
    limit=50,
):

    initialize()


    limit = max(
        1,
        min(
            200,
            int(
                limit
            ),
        ),
    )


    with _connect() as db:

        rows = db.execute(
            """
            SELECT *
            FROM dashboard_config_versions
            ORDER BY version DESC
            LIMIT ?
            """,
            (
                limit,
            ),
        ).fetchall()


    return [
        {
            "version":
                int(
                    row[
                        "version"
                    ]
                ),

            "timestamp":
                float(
                    row[
                        "timestamp"
                    ]
                ),

            "config":
                json.loads(
                    row[
                        "config_json"
                    ]
                ),
        }
        for row in rows
    ]


initialize()
