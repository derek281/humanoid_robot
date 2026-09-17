from __future__ import annotations

import json
import math
import sqlite3
import time
from pathlib import Path
from typing import Any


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


STATE_ONLY_JOINTS = [
    "left_wrist_yaw_joint",
    "right_wrist_yaw_joint",
]

EXPECTED_STATE_JOINTS = (
    COMMAND_JOINTS
    + STATE_ONLY_JOINTS
)


class MotionLibraryError(RuntimeError):
    pass


class MotionLibraryDB:

    def __init__(self, database_path: str) -> None:
        self.database_path = str(database_path)

        if not Path(self.database_path).is_file():
            raise MotionLibraryError(
                f"motion database not found: {self.database_path}"
            )

    # ==========================================================
    # Connection
    # ==========================================================

    def _connect(self) -> sqlite3.Connection:
        con = sqlite3.connect(self.database_path)

        con.row_factory = sqlite3.Row

        con.execute(
            "PRAGMA foreign_keys = ON"
        )

        return con

    # ==========================================================
    # Validation
    # ==========================================================

    @staticmethod
    def _validate_name(name: str) -> str:
        name = str(name).strip()

        if not name:
            raise MotionLibraryError(
                "pose name must not be empty"
            )

        if len(name) > 100:
            raise MotionLibraryError(
                "pose name exceeds 100 characters"
            )

        return name

    @staticmethod
    def _validate_positions(
        positions: list[Any],
    ) -> list[float]:

        if not isinstance(positions, list):
            raise MotionLibraryError(
                "positions must be a list"
            )

        if len(positions) != 23:
            raise MotionLibraryError(
                "expected exactly 23 joint positions; "
                f"received {len(positions)}"
            )

        result: list[float] = []

        for index, value in enumerate(positions):

            try:
                value = float(value)
            except Exception as exc:
                raise MotionLibraryError(
                    f"position[{index}] is not numeric"
                ) from exc

            if not math.isfinite(value):
                raise MotionLibraryError(
                    f"position[{index}] is not finite"
                )

            result.append(value)

        return result

    @staticmethod
    def _validate_duration(
        duration_sec: Any,
    ) -> float:

        try:
            duration = float(duration_sec)
        except Exception as exc:
            raise MotionLibraryError(
                "transition duration is not numeric"
            ) from exc

        if not math.isfinite(duration):
            raise MotionLibraryError(
                "transition duration is not finite"
            )

        if duration <= 0.0:
            raise MotionLibraryError(
                "transition duration must be > 0"
            )

        return duration

    # ==========================================================
    # Pose READ
    # ==========================================================

    def list_poses(self) -> list[dict[str, Any]]:

        with self._connect() as con:

            rows = con.execute(
                """
                SELECT
                    id,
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
                FROM poses
                ORDER BY
                    is_initial DESC,
                    id ASC
                """
            ).fetchall()

        return [
            self._pose_row_to_dict(row)
            for row in rows
        ]

    def get_pose(
        self,
        pose_id: int,
    ) -> dict[str, Any]:

        with self._connect() as con:

            row = con.execute(
                """
                SELECT
                    id,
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
                FROM poses
                WHERE id = ?
                """,
                (int(pose_id),),
            ).fetchone()

        if row is None:
            raise MotionLibraryError(
                f"pose {pose_id} not found"
            )

        return self._pose_row_to_dict(row)

    # ==========================================================
    # Pose CREATE
    # ==========================================================

    def create_pose(
        self,
        *,
        name: str,
        positions: list[Any],
        transition_duration_sec: float = 1.0,
        description: str = "",
        category: str = "custom",
        copy_from_initial: bool = False,
    ) -> int:

        name = self._validate_name(name)

        duration = self._validate_duration(
            transition_duration_sec
        )

        if copy_from_initial:

            initial = self.get_initial_pose()

            positions = initial["positions"]

        positions = self._validate_positions(
            positions
        )

        now = time.time()

        with self._connect() as con:

            try:
                cur = con.execute(
                    """
                    INSERT INTO poses
                    (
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
                    VALUES
                    (
                        ?, ?, ?, ?, ?, ?, ?, ?, 1, 0
                    )
                    """,
                    (
                        name,
                        str(description),
                        duration,
                        json.dumps(COMMAND_JOINTS),
                        json.dumps(positions),
                        now,
                        now,
                        str(category),
                    ),
                )

                con.commit()

                return int(cur.lastrowid)

            except sqlite3.IntegrityError as exc:
                raise MotionLibraryError(
                    f"cannot create pose {name!r}: {exc}"
                ) from exc

    # ==========================================================
    # Pose UPDATE
    # ==========================================================

    def update_pose(
        self,
        pose_id: int,
        *,
        name: str | None = None,
        positions: list[Any] | None = None,
        transition_duration_sec: float | None = None,
        description: str | None = None,
        category: str | None = None,
    ) -> None:

        pose = self.get_pose(pose_id)

        new_name = (
            self._validate_name(name)
            if name is not None
            else pose["name"]
        )

        new_positions = (
            self._validate_positions(positions)
            if positions is not None
            else pose["positions"]
        )

        new_duration = (
            self._validate_duration(
                transition_duration_sec
            )
            if transition_duration_sec is not None
            else pose["transition_duration_sec"]
        )

        new_description = (
            str(description)
            if description is not None
            else pose["description"]
        )

        new_category = (
            str(category)
            if category is not None
            else pose["category"]
        )

        now = time.time()

        with self._connect() as con:

            try:
                cur = con.execute(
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
                        version = version + 1
                    WHERE id = ?
                    """,
                    (
                        new_name,
                        new_description,
                        new_duration,
                        json.dumps(COMMAND_JOINTS),
                        json.dumps(new_positions),
                        now,
                        new_category,
                        int(pose_id),
                    ),
                )

                if cur.rowcount != 1:
                    raise MotionLibraryError(
                        f"pose {pose_id} update failed"
                    )

                con.commit()

            except sqlite3.IntegrityError as exc:
                raise MotionLibraryError(
                    f"cannot update pose {pose_id}: {exc}"
                ) from exc

    # ==========================================================
    # Pose DELETE
    # ==========================================================

    def delete_pose(
        self,
        pose_id: int,
    ) -> None:

        pose = self.get_pose(pose_id)

        if pose["is_initial"]:
            raise MotionLibraryError(
                "canonical initial pose cannot be deleted"
            )

        with self._connect() as con:

            usage = con.execute(
                """
                SELECT COUNT(*)
                FROM action_steps
                WHERE pose_id = ?
                """,
                (int(pose_id),),
            ).fetchone()[0]

            if usage > 0:
                raise MotionLibraryError(
                    f"pose {pose_id} is used by "
                    f"{usage} action step(s)"
                )

            cur = con.execute(
                """
                DELETE FROM poses
                WHERE id = ?
                """,
                (int(pose_id),),
            )

            if cur.rowcount != 1:
                raise MotionLibraryError(
                    f"pose {pose_id} delete failed"
                )

            con.commit()

    # ==========================================================
    # Initial pose
    # ==========================================================

    def get_initial_pose(
        self,
    ) -> dict[str, Any]:

        with self._connect() as con:

            rows = con.execute(
                """
                SELECT
                    id,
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
                FROM poses
                WHERE is_initial = 1
                """
            ).fetchall()

        if len(rows) != 1:
            raise MotionLibraryError(
                "motion library must contain exactly "
                f"one initial pose; found {len(rows)}"
            )

        return self._pose_row_to_dict(
            rows[0]
        )

    # ==========================================================
    # Action READ
    # ==========================================================

    def list_actions(self) -> list[dict[str, Any]]:

        with self._connect() as con:

            rows = con.execute(
                """
                SELECT
                    id,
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
                FROM actions
                ORDER BY
                    sort_order ASC,
                    id ASC
                """
            ).fetchall()

        return [
            self._action_row_to_dict(row)
            for row in rows
        ]


    def get_action(
        self,
        action_id: int,
    ) -> dict[str, Any]:

        with self._connect() as con:

            row = con.execute(
                """
                SELECT
                    id,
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
                FROM actions
                WHERE id = ?
                """,
                (int(action_id),),
            ).fetchone()

        if row is None:
            raise MotionLibraryError(
                f"action {action_id} not found"
            )

        return self._action_row_to_dict(row)


    # ==========================================================
    # Action CREATE
    # ==========================================================

    def create_action(
        self,
        *,
        name: str,
        category: str = "custom",
        description: str = "",
        loopable: bool = False,
        action_type: str = "sequence",
        sort_order: int = 1000,
    ) -> int:

        name = self._validate_name(name)

        action_type = str(action_type).strip()

        if action_type != "sequence":
            raise MotionLibraryError(
                "only action_type='sequence' is supported"
            )

        now = time.time()

        with self._connect() as con:

            try:

                cur = con.execute(
                    """
                    INSERT INTO actions
                    (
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
                    VALUES
                    (
                        ?, ?, ?, ?, ?, ?, ?, 1, ?, 0, 0
                    )
                    """,
                    (
                        name,
                        str(category),
                        str(description),
                        int(bool(loopable)),
                        now,
                        now,
                        action_type,
                        int(sort_order),
                    ),
                )

                con.commit()

                return int(cur.lastrowid)

            except sqlite3.IntegrityError as exc:

                raise MotionLibraryError(
                    f"cannot create action {name!r}: {exc}"
                ) from exc


    # ==========================================================
    # Action UPDATE
    # ==========================================================

    def update_action(
        self,
        action_id: int,
        *,
        name: str | None = None,
        category: str | None = None,
        description: str | None = None,
        loopable: bool | None = None,
        sort_order: int | None = None,
    ) -> None:

        action = self.get_action(action_id)

        new_name = (
            self._validate_name(name)
            if name is not None
            else action["name"]
        )

        new_category = (
            str(category)
            if category is not None
            else action["category"]
        )

        new_description = (
            str(description)
            if description is not None
            else action["description"]
        )

        new_loopable = (
            int(bool(loopable))
            if loopable is not None
            else int(action["loopable"])
        )

        new_sort_order = (
            int(sort_order)
            if sort_order is not None
            else action["sort_order"]
        )

        now = time.time()

        with self._connect() as con:

            try:

                cur = con.execute(
                    """
                    UPDATE actions
                    SET
                        name = ?,
                        category = ?,
                        description = ?,
                        loopable = ?,
                        updated_at_unix = ?,
                        sort_order = ?,
                        version = version + 1
                    WHERE id = ?
                    """,
                    (
                        new_name,
                        new_category,
                        new_description,
                        new_loopable,
                        now,
                        new_sort_order,
                        int(action_id),
                    ),
                )

                if cur.rowcount != 1:
                    raise MotionLibraryError(
                        f"action {action_id} update failed"
                    )

                con.commit()

            except sqlite3.IntegrityError as exc:

                raise MotionLibraryError(
                    f"cannot update action {action_id}: {exc}"
                ) from exc


    # ==========================================================
    # Action DELETE
    # ==========================================================

    def delete_action(
        self,
        action_id: int,
    ) -> None:

        action = self.get_action(action_id)

        if action["is_protected"]:
            raise MotionLibraryError(
                f"protected action {action_id} "
                f"{action['name']!r} cannot be deleted"
            )

        with self._connect() as con:

            cur = con.execute(
                """
                DELETE FROM actions
                WHERE id = ?
                """,
                (int(action_id),),
            )

            if cur.rowcount != 1:
                raise MotionLibraryError(
                    f"action {action_id} delete failed"
                )

            con.commit()


    # ==========================================================
    # Action helpers
    # ==========================================================

    @staticmethod
    def _action_row_to_dict(
        row: sqlite3.Row,
    ) -> dict[str, Any]:

        return {
            "id": int(row["id"]),
            "name": row["name"],
            "category": row["category"],
            "description": row["description"],
            "loopable": bool(row["loopable"]),
            "created_at_unix": float(
                row["created_at_unix"]
            ),
            "updated_at_unix": float(
                row["updated_at_unix"]
            ),
            "action_type": row["action_type"],
            "version": int(row["version"]),
            "sort_order": int(row["sort_order"]),
            "is_default": bool(
                row["is_default"]
            ),
            "is_protected": bool(
                row["is_protected"]
            ),
        }


    # ==========================================================
    # Action steps
    # ==========================================================

    def list_action_steps(
        self,
        action_id: int,
    ) -> list[dict[str, Any]]:

        self.get_action(action_id)

        with self._connect() as con:

            rows = con.execute(
                """
                SELECT
                    s.action_id,
                    s.sequence,
                    s.pose_id,
                    s.transition_duration_sec,
                    s.interpolation,
                    s.support_state,
                    p.name AS pose_name,
                    p.joint_names_json,
                    p.positions_json
                FROM action_steps AS s
                JOIN poses AS p
                  ON p.id = s.pose_id
                WHERE s.action_id = ?
                ORDER BY s.sequence ASC
                """,
                (int(action_id),),
            ).fetchall()

        result = []

        for row in rows:

            joint_names = json.loads(
                row["joint_names_json"]
            )

            positions = json.loads(
                row["positions_json"]
            )

            if joint_names != COMMAND_JOINTS:
                raise MotionLibraryError(
                    f"pose {row['pose_id']} has invalid joint order"
                )

            positions = self._validate_positions(
                positions
            )

            result.append(
                {
                    "action_id": int(row["action_id"]),
                    "sequence": int(row["sequence"]),
                    "pose_id": int(row["pose_id"]),
                    "pose_name": row["pose_name"],
                    "transition_duration_sec": float(
                        row["transition_duration_sec"]
                    ),
                    "interpolation": row["interpolation"],
                    "support_state": row["support_state"],
                    "joint_names": joint_names,
                    "positions": positions,
                }
            )

        return result


    def _renumber_action_steps(
        self,
        con: sqlite3.Connection,
        action_id: int,
    ) -> None:

        rows = con.execute(
            """
            SELECT
                sequence,
                pose_id,
                transition_duration_sec,
                interpolation,
                support_state
            FROM action_steps
            WHERE action_id = ?
            ORDER BY sequence ASC
            """,
            (int(action_id),),
        ).fetchall()

        con.execute(
            """
            DELETE FROM action_steps
            WHERE action_id = ?
            """,
            (int(action_id),),
        )

        for index, row in enumerate(
            rows,
            start=1,
        ):

            con.execute(
                """
                INSERT INTO action_steps
                (
                    action_id,
                    sequence,
                    pose_id,
                    transition_duration_sec,
                    interpolation,
                    support_state
                )
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    int(action_id),
                    index,
                    int(row["pose_id"]),
                    float(
                        row["transition_duration_sec"]
                    ),
                    row["interpolation"],
                    row["support_state"],
                ),
            )


    def add_action_step(
        self,
        action_id: int,
        pose_id: int,
        *,
        transition_duration_sec: float | None = None,
        interpolation: str = "cubic",
        support_state: str | None = None,
        sequence: int | None = None,
    ) -> None:

        action = self.get_action(action_id)
        pose = self.get_pose(pose_id)

        if pose["is_initial"]:
            raise MotionLibraryError(
                "canonical initial pose is implicit and "
                "must not be inserted into action_steps"
            )

        duration = (
            self._validate_duration(
                transition_duration_sec
            )
            if transition_duration_sec is not None
            else pose["transition_duration_sec"]
        )

        interpolation = str(
            interpolation
        ).strip()

        if interpolation not in (
            "linear",
            "cubic",
        ):
            raise MotionLibraryError(
                "interpolation must be 'linear' or 'cubic'"
            )

        with self._connect() as con:

            rows = con.execute(
                """
                SELECT
                    sequence,
                    pose_id,
                    transition_duration_sec,
                    interpolation,
                    support_state
                FROM action_steps
                WHERE action_id = ?
                ORDER BY sequence ASC
                """,
                (int(action_id),),
            ).fetchall()

            step_list = [
                {
                    "pose_id": int(r["pose_id"]),
                    "duration": float(
                        r["transition_duration_sec"]
                    ),
                    "interpolation": r["interpolation"],
                    "support_state": r["support_state"],
                }
                for r in rows
            ]

            new_step = {
                "pose_id": int(pose_id),
                "duration": duration,
                "interpolation": interpolation,
                "support_state": support_state,
            }

            if sequence is None:
                insert_index = len(step_list)
            else:
                seq = int(sequence)

                if seq < 1 or seq > len(step_list) + 1:
                    raise MotionLibraryError(
                        f"sequence must be between 1 and "
                        f"{len(step_list) + 1}"
                    )

                insert_index = seq - 1

            step_list.insert(
                insert_index,
                new_step,
            )

            con.execute(
                """
                DELETE FROM action_steps
                WHERE action_id = ?
                """,
                (int(action_id),),
            )

            for index, step in enumerate(
                step_list,
                start=1,
            ):
                con.execute(
                    """
                    INSERT INTO action_steps
                    (
                        action_id,
                        sequence,
                        pose_id,
                        transition_duration_sec,
                        interpolation,
                        support_state
                    )
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (
                        int(action_id),
                        index,
                        step["pose_id"],
                        step["duration"],
                        step["interpolation"],
                        step["support_state"],
                    ),
                )

            con.execute(
                """
                UPDATE actions
                SET
                    version = version + 1,
                    updated_at_unix = ?
                WHERE id = ?
                """,
                (
                    time.time(),
                    int(action["id"]),
                ),
            )

            con.commit()


    def remove_action_step(
        self,
        action_id: int,
        sequence: int,
    ) -> None:

        self.get_action(action_id)

        with self._connect() as con:

            cur = con.execute(
                """
                DELETE FROM action_steps
                WHERE action_id = ?
                  AND sequence = ?
                """,
                (
                    int(action_id),
                    int(sequence),
                ),
            )

            if cur.rowcount != 1:
                raise MotionLibraryError(
                    f"action {action_id} sequence "
                    f"{sequence} not found"
                )

            self._renumber_action_steps(
                con,
                action_id,
            )

            con.execute(
                """
                UPDATE actions
                SET
                    version = version + 1,
                    updated_at_unix = ?
                WHERE id = ?
                """,
                (
                    time.time(),
                    int(action_id),
                ),
            )

            con.commit()


    def replace_action_step(
        self,
        action_id: int,
        sequence: int,
        *,
        pose_id: int | None = None,
        transition_duration_sec: float | None = None,
        interpolation: str | None = None,
        support_state: str | None = None,
    ) -> None:

        self.get_action(action_id)

        steps = self.list_action_steps(
            action_id
        )

        current = next(
            (
                step
                for step in steps
                if step["sequence"] == int(sequence)
            ),
            None,
        )

        if current is None:
            raise MotionLibraryError(
                f"action {action_id} sequence "
                f"{sequence} not found"
            )

        new_pose_id = (
            int(pose_id)
            if pose_id is not None
            else current["pose_id"]
        )

        pose = self.get_pose(
            new_pose_id
        )

        if pose["is_initial"]:
            raise MotionLibraryError(
                "canonical initial pose is implicit and "
                "must not be inserted into action_steps"
            )

        new_duration = (
            self._validate_duration(
                transition_duration_sec
            )
            if transition_duration_sec is not None
            else current[
                "transition_duration_sec"
            ]
        )

        new_interpolation = (
            str(interpolation).strip()
            if interpolation is not None
            else current["interpolation"]
        )

        if new_interpolation not in (
            "linear",
            "cubic",
        ):
            raise MotionLibraryError(
                "interpolation must be 'linear' or 'cubic'"
            )

        new_support_state = (
            support_state
            if support_state is not None
            else current["support_state"]
        )

        with self._connect() as con:

            con.execute(
                """
                UPDATE action_steps
                SET
                    pose_id = ?,
                    transition_duration_sec = ?,
                    interpolation = ?,
                    support_state = ?
                WHERE action_id = ?
                  AND sequence = ?
                """,
                (
                    new_pose_id,
                    new_duration,
                    new_interpolation,
                    new_support_state,
                    int(action_id),
                    int(sequence),
                ),
            )

            con.execute(
                """
                UPDATE actions
                SET
                    version = version + 1,
                    updated_at_unix = ?
                WHERE id = ?
                """,
                (
                    time.time(),
                    int(action_id),
                ),
            )

            con.commit()


    def move_action_step(
        self,
        action_id: int,
        from_sequence: int,
        to_sequence: int,
    ) -> None:

        self.get_action(action_id)

        steps = self.list_action_steps(
            action_id
        )

        count = len(steps)

        from_sequence = int(
            from_sequence
        )

        to_sequence = int(
            to_sequence
        )

        if (
            from_sequence < 1
            or from_sequence > count
        ):
            raise MotionLibraryError(
                f"from_sequence must be between 1 and {count}"
            )

        if (
            to_sequence < 1
            or to_sequence > count
        ):
            raise MotionLibraryError(
                f"to_sequence must be between 1 and {count}"
            )

        reordered = list(steps)

        item = reordered.pop(
            from_sequence - 1
        )

        reordered.insert(
            to_sequence - 1,
            item,
        )

        with self._connect() as con:

            con.execute(
                """
                DELETE FROM action_steps
                WHERE action_id = ?
                """,
                (int(action_id),),
            )

            for index, step in enumerate(
                reordered,
                start=1,
            ):
                con.execute(
                    """
                    INSERT INTO action_steps
                    (
                        action_id,
                        sequence,
                        pose_id,
                        transition_duration_sec,
                        interpolation,
                        support_state
                    )
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (
                        int(action_id),
                        index,
                        int(step["pose_id"]),
                        float(
                            step[
                                "transition_duration_sec"
                            ]
                        ),
                        step["interpolation"],
                        step["support_state"],
                    ),
                )

            con.execute(
                """
                UPDATE actions
                SET
                    version = version + 1,
                    updated_at_unix = ?
                WHERE id = ?
                """,
                (
                    time.time(),
                    int(action_id),
                ),
            )

            con.commit()


    # ==========================================================
    # Initial-Pose contract
    # ==========================================================

    def validate_initial_pose_contract(
        self,
    ) -> dict[str, Any]:

        initial = self.get_initial_pose()

        if initial["joint_names"] != COMMAND_JOINTS:
            raise MotionLibraryError(
                "initial pose joint order does not match "
                "canonical 23-joint command contract"
            )

        if len(initial["positions"]) != len(COMMAND_JOINTS):
            raise MotionLibraryError(
                "initial pose must contain exactly "
                "23 positions"
            )

        for index, value in enumerate(
            initial["positions"]
        ):
            if not math.isfinite(float(value)):
                raise MotionLibraryError(
                    f"initial pose position[{index}] "
                    "is not finite"
                )

        with self._connect() as con:

            explicit_usage = con.execute(
                """
                SELECT COUNT(*)
                FROM action_steps
                WHERE pose_id = ?
                """,
                (int(initial["id"]),),
            ).fetchone()[0]

        if explicit_usage != 0:
            raise MotionLibraryError(
                "canonical initial pose must not appear "
                "explicitly in action_steps"
            )

        return {
            "valid": True,
            "pose_id": initial["id"],
            "pose_name": initial["name"],
            "joint_count": len(
                initial["joint_names"]
            ),
            "position_count": len(
                initial["positions"]
            ),
            "explicit_action_step_usage":
                int(explicit_usage),
        }


    # ==========================================================
    # Full database integrity validation
    # ==========================================================

    def validate_database_integrity(
        self,
    ) -> dict[str, Any]:

        errors: list[str] = []

        # ------------------------------------------------------
        # SQLite integrity / foreign keys
        # ------------------------------------------------------

        with self._connect() as con:

            integrity = con.execute(
                "PRAGMA integrity_check"
            ).fetchone()[0]

            if integrity != "ok":
                errors.append(
                    f"sqlite integrity_check failed: {integrity}"
                )

            foreign_key_errors = con.execute(
                "PRAGMA foreign_key_check"
            ).fetchall()

            if foreign_key_errors:
                errors.append(
                    "sqlite foreign_key_check failed: "
                    f"{len(foreign_key_errors)} violation(s)"
                )

        # ------------------------------------------------------
        # Initial Pose contract
        # ------------------------------------------------------

        try:
            initial_result = (
                self.validate_initial_pose_contract()
            )

        except MotionLibraryError as exc:
            errors.append(
                f"initial pose contract: {exc}"
            )
            initial_result = None

        # ------------------------------------------------------
        # All poses
        # ------------------------------------------------------

        pose_count = 0

        try:
            poses = self.list_poses()
            pose_count = len(poses)

            for pose in poses:

                try:
                    if (
                        pose["joint_names"]
                        != COMMAND_JOINTS
                    ):
                        raise MotionLibraryError(
                            "joint order mismatch"
                        )

                    self._validate_positions(
                        pose["positions"]
                    )

                    self._validate_duration(
                        pose[
                            "transition_duration_sec"
                        ]
                    )

                except MotionLibraryError as exc:
                    errors.append(
                        f"pose {pose['id']} "
                        f"{pose['name']!r}: {exc}"
                    )

        except Exception as exc:
            errors.append(
                f"pose validation failed: {exc}"
            )

        # ------------------------------------------------------
        # All actions and action steps
        # ------------------------------------------------------

        action_count = 0
        step_count = 0

        try:
            actions = self.list_actions()
            action_count = len(actions)

            for action in actions:

                action_id = action["id"]

                try:
                    steps = self.list_action_steps(
                        action_id
                    )

                    step_count += len(steps)

                    sequences = [
                        step["sequence"]
                        for step in steps
                    ]

                    expected = list(
                        range(
                            1,
                            len(steps) + 1,
                        )
                    )

                    if sequences != expected:
                        errors.append(
                            f"action {action_id} "
                            f"{action['name']!r}: "
                            "non-contiguous sequence "
                            f"{sequences}"
                        )

                    for step in steps:

                        try:
                            self._validate_duration(
                                step[
                                    "transition_duration_sec"
                                ]
                            )

                            if step[
                                "interpolation"
                            ] not in (
                                "linear",
                                "cubic",
                            ):
                                raise MotionLibraryError(
                                    "invalid interpolation "
                                    f"{step['interpolation']!r}"
                                )

                            pose = self.get_pose(
                                step["pose_id"]
                            )

                            if pose["is_initial"]:
                                raise MotionLibraryError(
                                    "Initial Pose must not "
                                    "appear in action_steps"
                                )

                        except MotionLibraryError as exc:
                            errors.append(
                                f"action {action_id} "
                                f"sequence "
                                f"{step['sequence']}: "
                                f"{exc}"
                            )

                except Exception as exc:
                    errors.append(
                        f"action {action_id} "
                        f"{action['name']!r}: "
                        f"validation failed: {exc}"
                    )

        except Exception as exc:
            errors.append(
                f"action validation failed: {exc}"
            )

        result = {
            "valid": len(errors) == 0,
            "database_path": self.database_path,
            "pose_count": pose_count,
            "action_count": action_count,
            "action_step_count": step_count,
            "initial_pose": initial_result,
            "errors": errors,
        }

        if errors:
            raise MotionLibraryError(
                "motion database integrity validation failed:\n"
                + "\n".join(
                    f"- {error}"
                    for error in errors
                )
            )

        return result


    # ==========================================================
    # Backup / Restore
    # ==========================================================

    def backup_database(
        self,
        backup_path: str,
    ) -> str:

        backup_path = str(
            Path(backup_path).expanduser()
        )

        destination = Path(backup_path)

        destination.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        if destination.resolve() == Path(
            self.database_path
        ).resolve():
            raise MotionLibraryError(
                "backup path must differ from source database"
            )

        with sqlite3.connect(
            self.database_path
        ) as src:

            with sqlite3.connect(
                backup_path
            ) as dst:

                src.backup(dst)

        backup_library = MotionLibraryDB(
            backup_path
        )

        backup_library.validate_database_integrity()

        return backup_path


    def restore_database(
        self,
        backup_path: str,
    ) -> None:

        backup_path = str(
            Path(backup_path).expanduser()
        )

        if not Path(backup_path).is_file():
            raise MotionLibraryError(
                f"backup database not found: "
                f"{backup_path}"
            )

        backup_library = MotionLibraryDB(
            backup_path
        )

        backup_library.validate_database_integrity()

        source = Path(
            self.database_path
        )

        restore_temp = source.with_suffix(
            source.suffix + ".restore_tmp"
        )

        if restore_temp.exists():
            restore_temp.unlink()

        with sqlite3.connect(
            backup_path
        ) as src:

            with sqlite3.connect(
                str(restore_temp)
            ) as dst:

                src.backup(dst)

        restored = MotionLibraryDB(
            str(restore_temp)
        )

        restored.validate_database_integrity()

        restore_temp.replace(
            source
        )


    # ==========================================================
    # Deployment
    # ==========================================================

    def deploy_database(
        self,
        destination_path: str,
    ) -> str:

        destination_path = str(
            Path(destination_path).expanduser()
        )

        destination = Path(
            destination_path
        )

        source = Path(
            self.database_path
        )

        if source.resolve() == destination.resolve():
            raise MotionLibraryError(
                "deployment destination must differ "
                "from development database"
            )

        # Validate source before deployment.
        self.validate_database_integrity()

        destination.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        temp_path = destination.with_suffix(
            destination.suffix + ".deploy_tmp"
        )

        if temp_path.exists():
            temp_path.unlink()

        # Use SQLite backup so deployment is consistent
        # even if the source database is open.
        with sqlite3.connect(
            self.database_path
        ) as src:

            with sqlite3.connect(
                str(temp_path)
            ) as dst:

                src.backup(dst)

        # Validate the temporary deployed copy.
        deployed = MotionLibraryDB(
            str(temp_path)
        )

        deployed.validate_database_integrity()

        # Atomic replacement.
        temp_path.replace(
            destination
        )

        # Final validation after replacement.
        MotionLibraryDB(
            str(destination)
        ).validate_database_integrity()

        return str(destination)


    # ==========================================================
    # Helpers
    # ==========================================================

    @staticmethod
    def _pose_row_to_dict(
        row: sqlite3.Row,
    ) -> dict[str, Any]:

        joint_names = json.loads(
            row["joint_names_json"]
        )

        positions = json.loads(
            row["positions_json"]
        )

        if joint_names != COMMAND_JOINTS:
            raise MotionLibraryError(
                f"pose {row['id']} has invalid "
                "23-joint command ordering"
            )

        positions = MotionLibraryDB._validate_positions(
            positions
        )

        return {
            "id": int(row["id"]),
            "name": row["name"],
            "description": row["description"],
            "transition_duration_sec": float(
                row["transition_duration_sec"]
            ),
            "joint_names": joint_names,
            "positions": positions,
            "created_at_unix": float(
                row["created_at_unix"]
            ),
            "updated_at_unix": float(
                row["updated_at_unix"]
            ),
            "category": row["category"],
            "version": int(row["version"]),
            "is_initial": bool(
                row["is_initial"]
            ),
        }
