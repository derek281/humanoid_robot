"""Dashboard motion-library delete operations.

Layer 05-03.17B3.

Delete Action:
    deletes the action and its action_steps.
    It DOES NOT delete poses.

Delete Pose:
    deletes the pose itself.
    Any action_steps referencing that pose are removed.
    Remaining steps in affected actions are resequenced.
"""

from __future__ import annotations

from pathlib import Path
import sqlite3

from fastapi import HTTPException


DATABASE = (
    Path(__file__)
    .resolve()
    .parents[1]
    /
    "data"
    /
    "dashboard.db"
)


def _connect():

    connection = sqlite3.connect(
        DATABASE
    )

    connection.row_factory = sqlite3.Row

    connection.execute(
        "PRAGMA foreign_keys = ON"
    )

    return connection


def delete_motion_action(
    action_id: int,
):

    connection = _connect()

    try:

        action = connection.execute(
            """
            SELECT id, name
            FROM actions
            WHERE id = ?
            """,
            (
                action_id,
            ),
        ).fetchone()


        if action is None:

            raise HTTPException(
                status_code=404,
                detail={
                    "error":
                        "action_not_found",

                    "action_id":
                        action_id,
                },
            )


        connection.execute(
            """
            DELETE FROM action_steps
            WHERE action_id = ?
            """,
            (
                action_id,
            ),
        )


        connection.execute(
            """
            DELETE FROM actions
            WHERE id = ?
            """,
            (
                action_id,
            ),
        )


        connection.commit()


        return {
            "ok":
                True,

            "deleted_action_id":
                int(
                    action[
                        "id"
                    ]
                ),

            "deleted_action_name":
                str(
                    action[
                        "name"
                    ]
                ),

            "poses_deleted":
                False,
        }


    finally:

        connection.close()


def _resequence_action(
    connection,
    action_id,
):

    rows = connection.execute(
        """
        SELECT
            pose_id,
            duration,
            interpolation,
            support_state
        FROM action_steps
        WHERE action_id = ?
        ORDER BY sequence
        """,
        (
            action_id,
        ),
    ).fetchall()


    connection.execute(
        """
        DELETE FROM action_steps
        WHERE action_id = ?
        """,
        (
            action_id,
        ),
    )


    for sequence, row in enumerate(
        rows,
        start=1,
    ):

        connection.execute(
            """
            INSERT INTO action_steps(
                action_id,
                sequence,
                pose_id,
                duration,
                interpolation,
                support_state
            )
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                action_id,
                sequence,
                int(
                    row[
                        "pose_id"
                    ]
                ),
                float(
                    row[
                        "duration"
                    ]
                ),
                str(
                    row[
                        "interpolation"
                    ]
                ),
                row[
                    "support_state"
                ],
            ),
        )


def delete_motion_pose(
    pose_id: int,
):

    connection = _connect()

    try:

        pose = connection.execute(
            """
            SELECT id, name
            FROM poses
            WHERE id = ?
            """,
            (
                pose_id,
            ),
        ).fetchone()


        if pose is None:

            raise HTTPException(
                status_code=404,
                detail={
                    "error":
                        "pose_not_found",

                    "pose_id":
                        pose_id,
                },
            )


        affected_rows = connection.execute(
            """
            SELECT DISTINCT action_id
            FROM action_steps
            WHERE pose_id = ?
            ORDER BY action_id
            """,
            (
                pose_id,
            ),
        ).fetchall()


        affected_action_ids = [
            int(
                row[
                    "action_id"
                ]
            )
            for row in affected_rows
        ]


        # Remove every action reference to this pose first.
        connection.execute(
            """
            DELETE FROM action_steps
            WHERE pose_id = ?
            """,
            (
                pose_id,
            ),
        )


        # Keep action step numbers contiguous after deletion.
        for action_id in affected_action_ids:

            _resequence_action(
                connection,
                action_id,
            )


        connection.execute(
            """
            DELETE FROM pose_joints
            WHERE pose_id = ?
            """,
            (
                pose_id,
            ),
        )


        connection.execute(
            """
            DELETE FROM poses
            WHERE id = ?
            """,
            (
                pose_id,
            ),
        )


        connection.commit()


        return {
            "ok":
                True,

            "deleted_pose_id":
                int(
                    pose[
                        "id"
                    ]
                ),

            "deleted_pose_name":
                str(
                    pose[
                        "name"
                    ]
                ),

            "affected_action_ids":
                affected_action_ids,
        }


    finally:

        connection.close()
