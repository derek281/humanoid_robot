"""Authoritative NanoPC motion-library Dashboard view adapter.

Layer 09-07.07.10.04C

Purpose
-------
Expose the authoritative NanoPC motion database to the Dashboard
without changing the database's canonical schema.

Authoritative DB:
    /home/member1/robot_project/humanoid_robot/data/motion_library.db

This adapter is READ ONLY.

It translates:

    motion_library.db
        poses.joint_names_json
        poses.positions_json
        action_steps.transition_duration_sec

into the legacy JSON shape expected by the Dashboard frontend.

It does NOT execute motion.
It does NOT write motion data.
It does NOT use dashboard.db.
"""

from __future__ import annotations

import json
import math
import sqlite3
from pathlib import Path


MOTION_DATABASE = (
    Path(__file__)
    .resolve()
    .parents[3]
    / "data"
    / "motion_library.db"
)


def _connect() -> sqlite3.Connection:
    if not MOTION_DATABASE.is_file():
        raise RuntimeError(
            "authoritative motion database does not exist: "
            f"{MOTION_DATABASE}"
        )

    connection = sqlite3.connect(
        f"file:{MOTION_DATABASE}?mode=ro",
        uri=True,
    )

    connection.row_factory = sqlite3.Row

    connection.execute(
        "PRAGMA foreign_keys = ON"
    )

    return connection


def _decode_pose_vectors(
    row: sqlite3.Row,
) -> tuple[list[str], list[float]]:

    try:
        joint_names = json.loads(
            row["joint_names_json"]
        )

        positions = json.loads(
            row["positions_json"]
        )

    except Exception as exc:
        raise RuntimeError(
            f"pose {row['id']} contains invalid JSON: {exc}"
        ) from exc

    if not isinstance(
        joint_names,
        list,
    ):
        raise RuntimeError(
            f"pose {row['id']} joint_names_json is not a list"
        )

    if not isinstance(
        positions,
        list,
    ):
        raise RuntimeError(
            f"pose {row['id']} positions_json is not a list"
        )

    if len(joint_names) != len(positions):
        raise RuntimeError(
            f"pose {row['id']} joint/position count mismatch"
        )

    if len(joint_names) != 23:
        raise RuntimeError(
            f"pose {row['id']} has "
            f"{len(joint_names)} joints; expected 23"
        )

    if len(set(joint_names)) != len(joint_names):
        raise RuntimeError(
            f"pose {row['id']} contains duplicate joint names"
        )

    converted = []

    for value in positions:
        value = float(value)

        if not math.isfinite(value):
            raise RuntimeError(
                f"pose {row['id']} contains nonfinite position"
            )

        converted.append(value)

    return (
        [str(name) for name in joint_names],
        converted,
    )


def list_poses() -> list[dict]:

    with _connect() as connection:

        rows = connection.execute(
            """
            SELECT
                id,
                name,
                description,
                category,
                transition_duration_sec,
                version,
                is_initial,
                joint_names_json,
                positions_json
            FROM poses
            ORDER BY id
            """
        ).fetchall()

        output = []

        for row in rows:

            joint_names, positions = (
                _decode_pose_vectors(
                    row
                )
            )

            joints = []

            for name, position in zip(
                joint_names,
                positions,
            ):
                joints.append(
                    {
                        "joint_name":
                            name,

                        "position":
                            position,

                        "velocity":
                            None,

                        "kp":
                            None,

                        "kd":
                            None,

                        "tau_ff":
                            0.0,
                    }
                )

            output.append(
                {
                    "id":
                        int(row["id"]),

                    "name":
                        str(row["name"]),

                    "description":
                        str(
                            row["description"]
                            or ""
                        ),

                    "category":
                        str(
                            row["category"]
                            or ""
                        ),

                    # Compatibility field expected
                    # by existing Dashboard UI.
                    "default_duration":
                        float(
                            row[
                                "transition_duration_sec"
                            ]
                        ),

                    "transition_duration_sec":
                        float(
                            row[
                                "transition_duration_sec"
                            ]
                        ),

                    "version":
                        int(row["version"]),

                    "is_initial":
                        bool(
                            row["is_initial"]
                        ),

                    "joints":
                        joints,

                    "joint_count":
                        len(joints),

                    "data_source":
                        "motion_library.db",
                }
            )

        return output


def list_actions() -> list[dict]:

    with _connect() as connection:

        action_rows = connection.execute(
            """
            SELECT
                id,
                name,
                category,
                description,
                loopable,
                action_type,
                version,
                sort_order,
                is_default,
                is_protected
            FROM actions
            ORDER BY
                sort_order,
                id
            """
        ).fetchall()

        output = []

        for action in action_rows:

            step_rows = connection.execute(
                """
                SELECT
                    s.sequence,
                    s.pose_id,
                    p.name AS pose_name,
                    s.transition_duration_sec,
                    s.interpolation,
                    s.support_state
                FROM action_steps AS s
                JOIN poses AS p
                  ON p.id = s.pose_id
                WHERE s.action_id = ?
                ORDER BY s.sequence
                """,
                (
                    int(action["id"]),
                ),
            ).fetchall()

            steps = []

            for step in step_rows:

                duration = float(
                    step[
                        "transition_duration_sec"
                    ]
                )

                steps.append(
                    {
                        "sequence":
                            int(
                                step["sequence"]
                            ),

                        "pose_id":
                            int(
                                step["pose_id"]
                            ),

                        "pose_name":
                            str(
                                step["pose_name"]
                            ),

                        # Existing frontend name.
                        "duration":
                            duration,

                        # Canonical DB name also
                        # exposed for diagnostics.
                        "transition_duration_sec":
                            duration,

                        "interpolation":
                            str(
                                step[
                                    "interpolation"
                                ]
                                or ""
                            ),

                        "support_state":
                            str(
                                step[
                                    "support_state"
                                ]
                                or ""
                            ),
                    }
                )

            output.append(
                {
                    "id":
                        int(action["id"]),

                    "name":
                        str(action["name"]),

                    "description":
                        str(
                            action["description"]
                            or ""
                        ),

                    "category":
                        str(
                            action["category"]
                            or ""
                        ),

                    "action_type":
                        str(
                            action["action_type"]
                            or ""
                        ),

                    "loopable":
                        bool(
                            action["loopable"]
                        ),

                    "version":
                        int(action["version"]),

                    "sort_order":
                        int(
                            action["sort_order"]
                        ),

                    "is_default":
                        bool(
                            action["is_default"]
                        ),

                    "is_protected":
                        bool(
                            action["is_protected"]
                        ),

                    "steps":
                        steps,

                    "data_source":
                        "motion_library.db",
                }
            )

        return output


def source_status() -> dict:

    with _connect() as connection:

        integrity = connection.execute(
            "PRAGMA integrity_check"
        ).fetchone()[0]

        pose_count = connection.execute(
            "SELECT COUNT(*) FROM poses"
        ).fetchone()[0]

        action_count = connection.execute(
            "SELECT COUNT(*) FROM actions"
        ).fetchone()[0]

        initial_count = connection.execute(
            """
            SELECT COUNT(*)
            FROM poses
            WHERE is_initial = 1
            """
        ).fetchone()[0]

    return {
        "ok":
            integrity == "ok",

        "mode":
            "authoritative_read_only_view",

        "database_path":
            str(MOTION_DATABASE),

        "integrity_check":
            str(integrity),

        "pose_count":
            int(pose_count),

        "action_count":
            int(action_count),

        "initial_pose_count":
            int(initial_count),

        "command_joint_count":
            23,
    }


# ==============================================================
# Layer 09-07.07.10.05.02
# Authoritative write operations
# ==============================================================

import time


COMMAND_JOINTS = [
    "left_hip_pitch_joint",
    "left_hip_roll_joint",
    "left_hip_yaw_joint",
    "left_knee_joint",
    "left_ankle_pitch_joint",
    "left_ankle_roll_joint",

    "right_hip_pitch_joint",
    "right_hip_roll_joint",
    "right_hip_yaw_joint",
    "right_knee_joint",
    "right_ankle_pitch_joint",
    "right_ankle_roll_joint",

    "waist_yaw_joint",

    "neck_yaw_joint",
    "neck_pitch_joint",

    "right_shoulder_pitch_joint",
    "right_shoulder_roll_joint",
    "right_shoulder_yaw_joint",
    "right_elbow_joint",

    "left_shoulder_pitch_joint",
    "left_shoulder_roll_joint",
    "left_shoulder_yaw_joint",
    "left_elbow_joint",
]


PASSIVE_WRISTS = {
    "left_wrist_yaw_joint",
    "right_wrist_yaw_joint",
}


def _connect_rw() -> sqlite3.Connection:

    if not MOTION_DATABASE.is_file():
        raise RuntimeError(
            "authoritative motion database does not exist: "
            f"{MOTION_DATABASE}"
        )

    connection = sqlite3.connect(
        MOTION_DATABASE
    )

    connection.row_factory = sqlite3.Row

    connection.execute(
        "PRAGMA foreign_keys = ON"
    )

    return connection


def _validate_pose_input(
    pose,
) -> tuple[list[str], list[float]]:

    joints = list(
        pose.joints
    )

    if len(joints) != 23:
        raise ValueError(
            "pose must contain exactly "
            "23 command joints"
        )

    positions_by_name = {}

    for joint in joints:

        name = str(
            joint.joint_name
        )

        if name in positions_by_name:
            raise ValueError(
                f"duplicate joint: {name}"
            )

        if name in PASSIVE_WRISTS:
            raise ValueError(
                f"state-only wrist cannot be commanded: "
                f"{name}"
            )

        value = float(
            joint.position
        )

        if not math.isfinite(value):
            raise ValueError(
                f"nonfinite position: {name}"
            )

        positions_by_name[name] = value

    expected = set(
        COMMAND_JOINTS
    )

    actual = set(
        positions_by_name
    )

    if actual != expected:

        missing = sorted(
            expected - actual
        )

        unexpected = sorted(
            actual - expected
        )

        raise ValueError(
            "23-joint command contract invalid; "
            f"missing={missing}; "
            f"unexpected={unexpected}"
        )

    names = list(
        COMMAND_JOINTS
    )

    positions = [
        positions_by_name[name]
        for name in names
    ]

    return names, positions


def _pose_by_id(
    connection,
    pose_id: int,
):

    return connection.execute(
        """
        SELECT *
        FROM poses
        WHERE id = ?
        """,
        (
            int(pose_id),
        ),
    ).fetchone()


def _action_by_id(
    connection,
    action_id: int,
):

    return connection.execute(
        """
        SELECT *
        FROM actions
        WHERE id = ?
        """,
        (
            int(action_id),
        ),
    ).fetchone()


def save_pose(
    pose_id,
    pose,
):

    names, positions = (
        _validate_pose_input(
            pose
        )
    )

    now = time.time()

    with _connect_rw() as connection:

        if pose_id is None:

            cursor = connection.execute(
                """
                INSERT INTO poses(
                    name,
                    description,
                    transition_duration_sec,
                    joint_names_json,
                    positions_json,
                    created_at_unix,
                    updated_at_unix,
                    category,
                    version,
                    is_initial
                )
                VALUES(
                    ?, ?, ?, ?, ?,
                    ?, ?, ?, ?, 0
                )
                """,
                (
                    str(pose.name),
                    str(
                        pose.description
                        or ""
                    ),
                    float(
                        pose.default_duration
                    ),
                    json.dumps(names),
                    json.dumps(
                        positions
                    ),
                    now,
                    now,
                    str(
                        pose.category
                        or "custom"
                    ),
                    max(
                        1,
                        int(
                            pose.version
                        ),
                    ),
                ),
            )

            pose_id = int(
                cursor.lastrowid
            )

        else:

            existing = _pose_by_id(
                connection,
                int(pose_id),
            )

            if existing is None:
                raise ValueError(
                    f"pose not found: "
                    f"{pose_id}"
                )

            # Preserve initial-pose ownership.
            is_initial = int(
                existing["is_initial"]
            )

            connection.execute(
                """
                UPDATE poses
                SET
                    name = ?,
                    description = ?,
                    transition_duration_sec = ?,
                    joint_names_json = ?,
                    positions_json = ?,
                    updated_at_unix = ?,
                    category = ?,
                    version = version + 1,
                    is_initial = ?
                WHERE id = ?
                """,
                (
                    str(pose.name),
                    str(
                        pose.description
                        or ""
                    ),
                    float(
                        pose.default_duration
                    ),
                    json.dumps(names),
                    json.dumps(
                        positions
                    ),
                    now,
                    str(
                        pose.category
                        or "custom"
                    ),
                    is_initial,
                    int(pose_id),
                ),
            )

        connection.commit()

    return next(
        item
        for item in list_poses()
        if int(item["id"])
        == int(pose_id)
    )


class PoseNotFoundError(ValueError):
    """The pose does not exist."""


class PoseDeletionRefusedError(ValueError):
    """The pose exists but must not be deleted."""


def delete_pose(
    pose_id: int,
):
    """
    Permanently delete one pose.

    A pose is deleted only when no action uses it: deleting it must never
    change an action, including the protected default walking actions.
    """

    with _connect_rw() as connection:

        pose = _pose_by_id(
            connection,
            pose_id,
        )

        if pose is None:
            raise PoseNotFoundError(
                f"pose not found: {pose_id}"
            )

        if int(
            pose["is_initial"]
        ) == 1:
            raise PoseDeletionRefusedError(
                f'Pose "{pose["name"]}" is the initial pose '
                "and cannot be deleted."
            )

        references = connection.execute(
            """
            SELECT
                s.action_id,
                s.sequence,
                a.name AS action_name
            FROM action_steps AS s
            JOIN actions AS a
                ON a.id = s.action_id
            WHERE s.pose_id = ?
            ORDER BY
                s.action_id,
                s.sequence
            """,
            (
                int(pose_id),
            ),
        ).fetchall()

        if references:
            uses = ", ".join(
                f'{row["action_name"]} (pose {int(row["sequence"])})'
                for row in references
            )

            raise PoseDeletionRefusedError(
                f'Pose "{pose["name"]}" is still used by: {uses}. '
                "Remove it from those actions with × and save them, "
                "then delete it."
            )

        connection.execute(
            """
            DELETE FROM poses
            WHERE id = ?
            """,
            (
                int(pose_id),
            ),
        )

        connection.commit()

    return {
        "ok": True,
        "deleted_pose_id":
            int(pose_id),
        "deleted_pose_name":
            str(pose["name"]),
    }


def _validate_action_steps(
    connection,
    action,
):

    steps = list(
        action.steps
    )

    sequences = [
        int(step.sequence)
        for step in steps
    ]

    expected = list(
        range(
            1,
            len(steps) + 1,
        )
    )

    if sequences != expected:
        raise ValueError(
            "action step sequence must be "
            "continuous starting at 1"
        )

    normalized = []

    for step in steps:

        pose = _pose_by_id(
            connection,
            int(step.pose_id),
        )

        if pose is None:
            raise ValueError(
                "action references missing pose: "
                f"{step.pose_id}"
            )

        duration = float(
            step.duration
        )

        if (
            not math.isfinite(
                duration
            )
            or duration <= 0.02
            or duration > 20.0
        ):
            raise ValueError(
                "invalid action step duration"
            )

        normalized.append(
            {
                "sequence":
                    int(step.sequence),

                "pose_id":
                    int(step.pose_id),

                "transition_duration_sec":
                    duration,

                "interpolation":
                    str(
                        step.interpolation
                        or "cubic"
                    ),

                "support_state":
                    (
                        None
                        if step.support_state
                        is None
                        else str(
                            step.support_state
                        )
                    ),
            }
        )

    return normalized


def save_action(
    action_id,
    action,
):

    now = time.time()

    with _connect_rw() as connection:

        steps = _validate_action_steps(
            connection,
            action,
        )

        if action_id is None:

            cursor = connection.execute(
                """
                INSERT INTO actions(
                    name,
                    category,
                    description,
                    loopable,
                    created_at_unix,
                    updated_at_unix,
                    action_type,
                    version,
                    sort_order,
                    is_default,
                    is_protected
                )
                VALUES(
                    ?, ?, ?, ?,
                    ?, ?, ?, ?,
                    1000, 0, 0
                )
                """,
                (
                    str(action.name),
                    str(
                        action.category
                        or ""
                    ),
                    str(
                        action.description
                        or ""
                    ),
                    int(
                        bool(
                            action.loopable
                        )
                    ),
                    now,
                    now,
                    str(
                        action.action_type
                        or "sequence"
                    ),
                    max(
                        1,
                        int(
                            action.version
                        ),
                    ),
                ),
            )

            action_id = int(
                cursor.lastrowid
            )

        else:

            existing = _action_by_id(
                connection,
                int(action_id),
            )

            if existing is None:
                raise ValueError(
                    f"action not found: "
                    f"{action_id}"
                )

            # Preserve default/protected ownership.
            is_default = int(
                existing["is_default"]
            )

            is_protected = int(
                existing["is_protected"]
            )

            sort_order = int(
                existing["sort_order"]
            )

            connection.execute(
                """
                UPDATE actions
                SET
                    name = ?,
                    category = ?,
                    description = ?,
                    loopable = ?,
                    updated_at_unix = ?,
                    action_type = ?,
                    version = version + 1,
                    sort_order = ?,
                    is_default = ?,
                    is_protected = ?
                WHERE id = ?
                """,
                (
                    str(action.name),
                    str(
                        action.category
                        or ""
                    ),
                    str(
                        action.description
                        or ""
                    ),
                    int(
                        bool(
                            action.loopable
                        )
                    ),
                    now,
                    str(
                        action.action_type
                        or "sequence"
                    ),
                    sort_order,
                    is_default,
                    is_protected,
                    int(action_id),
                ),
            )

            connection.execute(
                """
                DELETE FROM action_steps
                WHERE action_id = ?
                """,
                (
                    int(action_id),
                ),
            )

        for step in steps:

            connection.execute(
                """
                INSERT INTO action_steps(
                    action_id,
                    sequence,
                    pose_id,
                    transition_duration_sec,
                    interpolation,
                    support_state
                )
                VALUES(
                    ?, ?, ?, ?, ?, ?
                )
                """,
                (
                    int(action_id),
                    step["sequence"],
                    step["pose_id"],
                    step[
                        "transition_duration_sec"
                    ],
                    step["interpolation"],
                    step["support_state"],
                ),
            )

        connection.commit()

    return next(
        item
        for item in list_actions()
        if int(item["id"])
        == int(action_id)
    )


def delete_action(
    action_id: int,
):

    with _connect_rw() as connection:

        action = _action_by_id(
            connection,
            action_id,
        )

        if action is None:
            raise ValueError(
                f"action not found: "
                f"{action_id}"
            )

        if int(
            action["is_protected"]
        ) == 1:
            raise ValueError(
                "protected action cannot be deleted"
            )

        connection.execute(
            """
            DELETE FROM action_steps
            WHERE action_id = ?
            """,
            (
                int(action_id),
            ),
        )

        connection.execute(
            """
            DELETE FROM actions
            WHERE id = ?
            """,
            (
                int(action_id),
            ),
        )

        connection.commit()

    return {
        "ok": True,
        "deleted_action_id":
            int(action_id),
        "deleted_action_name":
            str(action["name"]),
    }
