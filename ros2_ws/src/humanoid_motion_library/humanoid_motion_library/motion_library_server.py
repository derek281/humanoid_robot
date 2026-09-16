#!/usr/bin/env python3

from __future__ import annotations

import json
import math
import os
import sqlite3
import threading
import time

import rclpy

from rclpy.node import Node

from humanoid_motion_interfaces.srv import (
    DeleteAction,
    DeletePose,
    GetAction,
    GetMotionLibraryStatus,
    GetPose,
    ListActions,
    ListPoses,
    ResolveAction,
    SaveAction,
    SavePose,
)


SCHEMA_VERSION = "humanoid.motion-library.v1"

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

COMMAND_JOINT_COUNT = len(COMMAND_JOINTS)


class MotionLibraryServer(Node):

    def __init__(self) -> None:

        super().__init__(
            "motion_library_server"
        )

        self.declare_parameter(
            "database_path",
            "/var/lib/humanoid/motion_library.db",
        )

        self._database_path = str(
            self.get_parameter(
                "database_path"
            ).value
        )

        self._lock = threading.RLock()

        self._prepare_database()

        self.create_service(
            ListPoses,
            "/humanoid/motion/library/list_poses",
            self._list_poses,
        )

        self.create_service(
            GetPose,
            "/humanoid/motion/library/get_pose",
            self._get_pose,
        )

        self.create_service(
            SavePose,
            "/humanoid/motion/library/save_pose",
            self._save_pose,
        )

        self.create_service(
            DeletePose,
            "/humanoid/motion/library/delete_pose",
            self._delete_pose,
        )

        self.create_service(
            ListActions,
            "/humanoid/motion/library/list_actions",
            self._list_actions,
        )

        self.create_service(
            GetAction,
            "/humanoid/motion/library/get_action",
            self._get_action,
        )

        self.create_service(
            SaveAction,
            "/humanoid/motion/library/save_action",
            self._save_action,
        )

        self.create_service(
            DeleteAction,
            "/humanoid/motion/library/delete_action",
            self._delete_action,
        )

        self.create_service(
            ResolveAction,
            "/humanoid/motion/library/resolve_action",
            self._resolve_action,
        )

        self.create_service(
            GetMotionLibraryStatus,
            "/humanoid/motion/library/status",
            self._status,
        )

        self.get_logger().info(
            "NanoPC authoritative motion library started"
        )

        self.get_logger().info(
            f"database={self._database_path}"
        )

        self.get_logger().info(
            f"schema={SCHEMA_VERSION}"
        )

        self.get_logger().info(
            "command_joint_count=23"
        )


    # ========================================================
    # DATABASE
    # ========================================================

    def _connect(self):

        db = sqlite3.connect(
            self._database_path,
            timeout=5.0,
        )

        db.row_factory = sqlite3.Row

        db.execute(
            "PRAGMA foreign_keys = ON"
        )

        db.execute(
            "PRAGMA journal_mode = WAL"
        )

        return db


    def _prepare_database(self):

        parent = os.path.dirname(
            self._database_path
        )

        if parent:
            os.makedirs(
                parent,
                exist_ok=True,
            )

        with self._connect() as db:

            db.executescript(
                """
                CREATE TABLE IF NOT EXISTS metadata
                (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS poses
                (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,

                    name TEXT NOT NULL UNIQUE,

                    description TEXT NOT NULL DEFAULT '',

                    transition_duration_sec
                        REAL NOT NULL,

                    joint_names_json
                        TEXT NOT NULL,

                    positions_json
                        TEXT NOT NULL,

                    created_at_unix
                        REAL NOT NULL,

                    updated_at_unix
                        REAL NOT NULL
                );

                CREATE TABLE IF NOT EXISTS actions
                (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,

                    name TEXT NOT NULL UNIQUE,

                    category TEXT NOT NULL DEFAULT '',

                    description TEXT NOT NULL DEFAULT '',

                    loopable INTEGER NOT NULL DEFAULT 0,

                    created_at_unix
                        REAL NOT NULL,

                    updated_at_unix
                        REAL NOT NULL
                );

                CREATE TABLE IF NOT EXISTS action_steps
                (
                    action_id INTEGER NOT NULL,

                    sequence INTEGER NOT NULL,

                    pose_id INTEGER NOT NULL,

                    transition_duration_sec
                        REAL NOT NULL,

                    PRIMARY KEY
                    (
                        action_id,
                        sequence
                    ),

                    FOREIGN KEY(action_id)
                        REFERENCES actions(id)
                        ON DELETE CASCADE,

                    FOREIGN KEY(pose_id)
                        REFERENCES poses(id)
                        ON DELETE RESTRICT
                );

                CREATE INDEX IF NOT EXISTS
                    idx_action_steps_pose
                ON
                    action_steps(pose_id);
                """
            )

            db.execute(
                """
                INSERT INTO metadata(key, value)
                VALUES('schema_version', ?)
                ON CONFLICT(key)
                DO UPDATE SET value=excluded.value
                """,
                (
                    SCHEMA_VERSION,
                ),
            )

            db.commit()


    # ========================================================
    # VALIDATION
    # ========================================================

    @staticmethod
    def _validate_pose(
        *,
        name,
        joint_names,
        positions,
        duration,
    ):

        name = str(name).strip()

        if not name:
            raise ValueError(
                "pose name is required"
            )

        names = list(
            joint_names
        )

        values = list(
            positions
        )

        if len(names) != COMMAND_JOINT_COUNT:
            raise ValueError(
                "pose must contain exactly "
                "23 joint names"
            )

        if names != COMMAND_JOINTS:
            raise ValueError(
                "pose joint_names must exactly match "
                "the canonical 23-joint JTC order"
            )

        if len(values) != COMMAND_JOINT_COUNT:
            raise ValueError(
                "pose must contain exactly "
                "23 positions"
            )

        if len(set(names)) != len(names):
            raise ValueError(
                "pose contains duplicate joint names"
            )

        for value in values:

            if not math.isfinite(
                float(value)
            ):
                raise ValueError(
                    "pose contains non-finite position"
                )

        duration = float(
            duration
        )

        if (
            not math.isfinite(duration)
            or duration <= 0.0
        ):
            raise ValueError(
                "transition_duration_sec "
                "must be finite and > 0"
            )

        return (
            name,
            names,
            [
                float(value)
                for value
                in values
            ],
            duration,
        )


    # ========================================================
    # POSE CRUD
    # ========================================================

    def _list_poses(
        self,
        request,
        response,
    ):

        del request

        try:

            with self._lock, self._connect() as db:

                rows = db.execute(
                    """
                    SELECT
                        id,
                        name,
                        description,
                        transition_duration_sec,
                        created_at_unix,
                        updated_at_unix
                    FROM poses
                    ORDER BY name
                    """
                ).fetchall()

            response.ok = True

            response.json = json.dumps(
                [
                    dict(row)
                    for row in rows
                ],
                separators=(",", ":"),
            )

            response.reason = ""

        except Exception as exc:

            response.ok = False
            response.json = "[]"
            response.reason = str(exc)

        return response


    def _get_pose(
        self,
        request,
        response,
    ):

        try:

            with self._lock, self._connect() as db:

                row = db.execute(
                    """
                    SELECT *
                    FROM poses
                    WHERE id=?
                    """,
                    (
                        int(request.pose_id),
                    ),
                ).fetchone()

            if row is None:

                raise ValueError(
                    f"pose {request.pose_id} not found"
                )

            pose = dict(row)

            pose["joint_names"] = json.loads(
                pose.pop("joint_names_json")
            )

            pose["positions"] = json.loads(
                pose.pop("positions_json")
            )

            response.ok = True

            response.json = json.dumps(
                pose,
                separators=(",", ":"),
            )

            response.reason = ""

        except Exception as exc:

            response.ok = False
            response.json = "{}"
            response.reason = str(exc)

        return response


    def _save_pose(
        self,
        request,
        response,
    ):

        try:

            (
                name,
                names,
                positions,
                duration,
            ) = self._validate_pose(
                name=request.name,
                joint_names=request.joint_names,
                positions=request.positions,
                duration=request.transition_duration_sec,
            )

            now = time.time()

            with self._lock, self._connect() as db:

                if request.pose_id > 0:

                    existing = db.execute(
                        """
                        SELECT id
                        FROM poses
                        WHERE id=?
                        """,
                        (
                            int(request.pose_id),
                        ),
                    ).fetchone()

                    if existing is None:

                        raise ValueError(
                            f"pose {request.pose_id} not found"
                        )

                    db.execute(
                        """
                        UPDATE poses
                        SET
                            name=?,
                            description=?,
                            transition_duration_sec=?,
                            joint_names_json=?,
                            positions_json=?,
                            updated_at_unix=?
                        WHERE id=?
                        """,
                        (
                            name,
                            request.description,
                            duration,
                            json.dumps(names),
                            json.dumps(positions),
                            now,
                            int(request.pose_id),
                        ),
                    )

                    pose_id = int(
                        request.pose_id
                    )

                else:

                    cursor = db.execute(
                        """
                        INSERT INTO poses
                        (
                            name,
                            description,
                            transition_duration_sec,
                            joint_names_json,
                            positions_json,
                            created_at_unix,
                            updated_at_unix
                        )
                        VALUES (?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            name,
                            request.description,
                            duration,
                            json.dumps(names),
                            json.dumps(positions),
                            now,
                            now,
                        ),
                    )

                    pose_id = int(
                        cursor.lastrowid
                    )

                db.commit()

            response.ok = True
            response.pose_id = pose_id
            response.reason = ""

            self.get_logger().info(
                f"pose saved id={pose_id} "
                f"name={name}"
            )

        except Exception as exc:

            response.ok = False
            response.pose_id = -1
            response.reason = str(exc)

        return response


    def _delete_pose(
        self,
        request,
        response,
    ):

        try:

            with self._lock, self._connect() as db:

                references = db.execute(
                    """
                    SELECT COUNT(*)
                    FROM action_steps
                    WHERE pose_id=?
                    """,
                    (
                        int(request.pose_id),
                    ),
                ).fetchone()[0]

                if references:

                    raise ValueError(
                        "pose is referenced by "
                        f"{references} action step(s)"
                    )

                cursor = db.execute(
                    """
                    DELETE FROM poses
                    WHERE id=?
                    """,
                    (
                        int(request.pose_id),
                    ),
                )

                if cursor.rowcount != 1:

                    raise ValueError(
                        f"pose {request.pose_id} not found"
                    )

                db.commit()

            response.ok = True
            response.reason = ""

        except Exception as exc:

            response.ok = False
            response.reason = str(exc)

        return response


    # ========================================================
    # ACTION CRUD
    # ========================================================

    def _list_actions(
        self,
        request,
        response,
    ):

        del request

        try:

            with self._lock, self._connect() as db:

                rows = db.execute(
                    """
                    SELECT
                        a.id,
                        a.name,
                        a.category,
                        a.description,
                        a.loopable,
                        COUNT(s.sequence)
                            AS step_count,
                        a.created_at_unix,
                        a.updated_at_unix
                    FROM actions a
                    LEFT JOIN action_steps s
                        ON s.action_id=a.id
                    GROUP BY a.id
                    ORDER BY
                        a.is_default DESC,
                        a.sort_order ASC,
                        a.id ASC
                    """
                ).fetchall()

            values = []

            for row in rows:

                item = dict(row)

                item["loopable"] = bool(
                    item["loopable"]
                )

                values.append(
                    item
                )

            response.ok = True

            response.json = json.dumps(
                values,
                separators=(",", ":"),
            )

            response.reason = ""

        except Exception as exc:

            response.ok = False
            response.json = "[]"
            response.reason = str(exc)

        return response


    def _get_action(
        self,
        request,
        response,
    ):

        try:

            with self._lock, self._connect() as db:

                action = db.execute(
                    """
                    SELECT *
                    FROM actions
                    WHERE id=?
                    """,
                    (
                        int(request.action_id),
                    ),
                ).fetchone()

                if action is None:

                    raise ValueError(
                        f"action {request.action_id} not found"
                    )

                steps = db.execute(
                    """
                    SELECT
                        sequence,
                        pose_id,
                        transition_duration_sec
                    FROM action_steps
                    WHERE action_id=?
                    ORDER BY sequence
                    """,
                    (
                        int(request.action_id),
                    ),
                ).fetchall()

            result = dict(
                action
            )

            result["loopable"] = bool(
                result["loopable"]
            )

            result["steps"] = [
                dict(row)
                for row
                in steps
            ]

            response.ok = True

            response.json = json.dumps(
                result,
                separators=(",", ":"),
            )

            response.reason = ""

        except Exception as exc:

            response.ok = False
            response.json = "{}"
            response.reason = str(exc)

        return response


    def _save_action(
        self,
        request,
        response,
    ):

        try:

            name = request.name.strip()

            if not name:

                raise ValueError(
                    "action name is required"
                )

            pose_ids = [
                int(value)
                for value
                in request.pose_ids
            ]

            durations = [
                float(value)
                for value
                in request.transition_duration_sec
            ]

            if not pose_ids:

                raise ValueError(
                    "action requires at least one pose"
                )

            if len(pose_ids) != len(durations):

                raise ValueError(
                    "pose_ids and transition durations "
                    "must have equal length"
                )

            for duration in durations:

                if (
                    not math.isfinite(duration)
                    or duration <= 0.0
                ):
                    raise ValueError(
                        "all action durations must be > 0"
                    )

            now = time.time()

            with self._lock, self._connect() as db:

                for pose_id in pose_ids:

                    pose = db.execute(
                        """
                        SELECT id
                        FROM poses
                        WHERE id=?
                        """,
                        (
                            pose_id,
                        ),
                    ).fetchone()

                    if pose is None:

                        raise ValueError(
                            f"pose {pose_id} not found"
                        )

                if request.action_id > 0:

                    existing = db.execute(
                        """
                        SELECT id
                        FROM actions
                        WHERE id=?
                        """,
                        (
                            int(request.action_id),
                        ),
                    ).fetchone()

                    if existing is None:

                        raise ValueError(
                            f"action {request.action_id} not found"
                        )

                    db.execute(
                        """
                        UPDATE actions
                        SET
                            name=?,
                            category=?,
                            description=?,
                            loopable=?,
                            updated_at_unix=?
                        WHERE id=?
                        """,
                        (
                            name,
                            request.category,
                            request.description,
                            int(request.loopable),
                            now,
                            int(request.action_id),
                        ),
                    )

                    action_id = int(
                        request.action_id
                    )

                    db.execute(
                        """
                        DELETE FROM action_steps
                        WHERE action_id=?
                        """,
                        (
                            action_id,
                        ),
                    )

                else:

                    cursor = db.execute(
                        """
                        INSERT INTO actions
                        (
                            name,
                            category,
                            description,
                            loopable,
                            created_at_unix,
                            updated_at_unix
                        )
                        VALUES (?, ?, ?, ?, ?, ?)
                        """,
                        (
                            name,
                            request.category,
                            request.description,
                            int(request.loopable),
                            now,
                            now,
                        ),
                    )

                    action_id = int(
                        cursor.lastrowid
                    )

                for index, (
                    pose_id,
                    duration,
                ) in enumerate(
                    zip(
                        pose_ids,
                        durations,
                    ),
                    start=1,
                ):

                    db.execute(
                        """
                        INSERT INTO action_steps
                        (
                            action_id,
                            sequence,
                            pose_id,
                            transition_duration_sec
                        )
                        VALUES (?, ?, ?, ?)
                        """,
                        (
                            action_id,
                            index,
                            pose_id,
                            duration,
                        ),
                    )

                db.commit()

            response.ok = True
            response.action_id = action_id
            response.reason = ""

            self.get_logger().info(
                f"action saved id={action_id} "
                f"name={name} "
                f"steps={len(pose_ids)}"
            )

        except Exception as exc:

            response.ok = False
            response.action_id = -1
            response.reason = str(exc)

        return response


    def _delete_action(
        self,
        request,
        response,
    ):

        try:

            with self._lock, self._connect() as db:

                action = db.execute(
                    """
                    SELECT
                        id,
                        name,
                        is_protected
                    FROM actions
                    WHERE id=?
                    """,
                    (
                        int(request.action_id),
                    ),
                ).fetchone()

                if action is None:
                    raise ValueError(
                        f"action {request.action_id} not found"
                    )

                if bool(action["is_protected"]):
                    raise ValueError(
                        "default action cannot be deleted: "
                        + str(action["name"])
                    )

                cursor = db.execute(
                    """
                    DELETE FROM actions
                    WHERE id=?
                    """,
                    (
                        int(request.action_id),
                    ),
                )

                if cursor.rowcount != 1:

                    raise ValueError(
                        f"action {request.action_id} not found"
                    )

                db.commit()

            response.ok = True
            response.reason = ""

        except Exception as exc:

            response.ok = False
            response.reason = str(exc)

        return response


    # ========================================================
    # ACTION RESOLUTION
    # ========================================================

    def _resolve_action(
        self,
        request,
        response,
    ):

        try:

            with self._lock, self._connect() as db:

                action = db.execute(
                    """
                    SELECT *
                    FROM actions
                    WHERE id=?
                    """,
                    (
                        int(request.action_id),
                    ),
                ).fetchone()

                if action is None:

                    raise ValueError(
                        f"action {request.action_id} not found"
                    )

                rows = db.execute(
                    """
                    SELECT
                        s.sequence,
                        s.pose_id,
                        s.transition_duration_sec,

                        p.name AS pose_name,
                        p.description AS pose_description,
                        p.joint_names_json,
                        p.positions_json

                    FROM action_steps s

                    JOIN poses p
                        ON p.id=s.pose_id

                    WHERE s.action_id=?

                    ORDER BY s.sequence
                    """,
                    (
                        int(request.action_id),
                    ),
                ).fetchall()

            if not rows:

                raise ValueError(
                    "action contains no pose steps"
                )

            action_data = dict(
                action
            )

            action_data["loopable"] = bool(
                action_data["loopable"]
            )

            action_data["schema_version"] = (
                SCHEMA_VERSION
            )

            action_data["command_joint_count"] = (
                COMMAND_JOINT_COUNT
            )

            action_data["steps"] = []

            for row in rows:

                joint_names = json.loads(
                    row["joint_names_json"]
                )

                positions = json.loads(
                    row["positions_json"]
                )

                self._validate_pose(
                    name=row["pose_name"],
                    joint_names=joint_names,
                    positions=positions,
                    duration=row[
                        "transition_duration_sec"
                    ],
                )

                action_data["steps"].append(
                    {
                        "sequence":
                            int(row["sequence"]),

                        "pose_id":
                            int(row["pose_id"]),

                        "pose_name":
                            row["pose_name"],

                        "joint_names":
                            joint_names,

                        "positions":
                            positions,

                        "transition_duration_sec":
                            float(
                                row[
                                    "transition_duration_sec"
                                ]
                            ),
                    }
                )

            response.ok = True

            response.json = json.dumps(
                action_data,
                separators=(",", ":"),
            )

            response.reason = ""

        except Exception as exc:

            response.ok = False
            response.json = "{}"
            response.reason = str(exc)

        return response


    # ========================================================
    # STATUS
    # ========================================================

    def _status(
        self,
        request,
        response,
    ):

        del request

        try:

            with self._lock, self._connect() as db:

                pose_count = db.execute(
                    """
                    SELECT COUNT(*)
                    FROM poses
                    """
                ).fetchone()[0]

                action_count = db.execute(
                    """
                    SELECT COUNT(*)
                    FROM actions
                    """
                ).fetchone()[0]

            response.ok = True

            response.database_path = (
                self._database_path
            )

            response.pose_count = int(
                pose_count
            )

            response.action_count = int(
                action_count
            )

            response.schema_version = (
                SCHEMA_VERSION
            )

            response.reason = ""

        except Exception as exc:

            response.ok = False

            response.database_path = (
                self._database_path
            )

            response.pose_count = 0
            response.action_count = 0

            response.schema_version = (
                SCHEMA_VERSION
            )

            response.reason = str(exc)

        return response


def main(
    args=None,
):

    rclpy.init(
        args=args
    )

    node = (
        MotionLibraryServer()
    )

    try:

        rclpy.spin(
            node
        )

    except KeyboardInterrupt:

        pass

    finally:

        node.destroy_node()

        if rclpy.ok():

            rclpy.shutdown()


if __name__ == "__main__":

    main()
