"""Layer 05-03 synchronized position-trajectory safety contract.

This module is intentionally separate from the historical Dashboard 02
20-joint virtual command contract.

Layer 05-03 contract:
- exactly 23 commandable joints
- exact controller joint ordering
- wrists are state-only and may not be commanded
- finite joint positions only
- per-joint physical position limits
- finite positive transition duration
"""

from __future__ import annotations

import math


POSITION_COMMAND_JOINTS = (

    # Left leg: 0-5
    "left_hip_pitch_joint",
    "left_hip_roll_joint",
    "left_hip_yaw_joint",
    "left_knee_joint",
    "left_ankle_pitch_joint",
    "left_ankle_roll_joint",

    # Right leg: 6-11
    "right_hip_pitch_joint",
    "right_hip_roll_joint",
    "right_hip_yaw_joint",
    "right_knee_joint",
    "right_ankle_pitch_joint",
    "right_ankle_roll_joint",

    # Waist / neck: 12-14
    "waist_yaw_joint",
    "neck_yaw_joint",
    "neck_pitch_joint",

    # Right arm: 15-18
    "right_shoulder_pitch_joint",
    "right_shoulder_roll_joint",
    "right_shoulder_yaw_joint",
    "right_elbow_joint",

    # Left arm: 19-22
    "left_shoulder_pitch_joint",
    "left_shoulder_roll_joint",
    "left_shoulder_yaw_joint",
    "left_elbow_joint",
)


POSITION_COMMAND_JOINT_COUNT = len(
    POSITION_COMMAND_JOINTS
)


PASSIVE_STATE_ONLY_JOINTS = frozenset(
    (
        "left_wrist_yaw_joint",
        "right_wrist_yaw_joint",
    )
)


POSITION_LIMITS_RAD = {

    "left_hip_pitch_joint":
        (-2.094395, 1.0),

    "left_hip_roll_joint":
        (-0.785398, 0.785398),

    "left_hip_yaw_joint":
        (-0.785398, 0.785398),

    "left_knee_joint":
        (0.0, 1.5),

    "left_ankle_pitch_joint":
        (-0.35, 0.35),

    "left_ankle_roll_joint":
        (-0.1, 0.1),


    "right_hip_pitch_joint":
        (-1.0, 2.094395),

    "right_hip_roll_joint":
        (-0.785398, 0.785398),

    "right_hip_yaw_joint":
        (-0.785398, 0.785398),

    "right_knee_joint":
        (-1.5, 0.0),

    "right_ankle_pitch_joint":
        (-0.35, 0.35),

    "right_ankle_roll_joint":
        (-0.1, 0.1),


    "waist_yaw_joint":
        (-1.570796, 1.570796),

    "neck_yaw_joint":
        (-1.570796, 1.570796),

    "neck_pitch_joint":
        (-0.785398, 0.785398),


    "right_shoulder_pitch_joint":
        (-0.872665, 3.141593),

    "right_shoulder_roll_joint":
        (0.0, 1.570796),

    "right_shoulder_yaw_joint":
        (-1.570796, 1.570796),

    "right_elbow_joint":
        (-2.443461, 0.0),


    "left_shoulder_pitch_joint":
        (-3.141593, 0.872665),

    "left_shoulder_roll_joint":
        (-1.570796, 0.0),

    "left_shoulder_yaw_joint":
        (-1.570796, 1.570796),

    "left_elbow_joint":
        (0.0, 2.443461),
}


DEFAULT_TRANSITION_DURATION_SEC = 1.0


def validate_position_trajectory_command(
    *,
    joint_names,
    positions,
    transition_duration_sec,
):
    """Validate one complete Layer 05-03 position target.

    Returns normalized data on success.

    Raises ValueError before any ROS trajectory goal is constructed
    if the command violates the Layer 05-03 contract.
    """

    names = list(
        joint_names
    )

    values = list(
        positions
    )


    # ---------------------------------------------------------
    # Structural validation
    # ---------------------------------------------------------

    if len(names) != POSITION_COMMAND_JOINT_COUNT:

        raise ValueError(
            "position trajectory requires exactly "
            f"{POSITION_COMMAND_JOINT_COUNT} joint names; "
            f"received {len(names)}"
        )


    if len(values) != POSITION_COMMAND_JOINT_COUNT:

        raise ValueError(
            "position trajectory requires exactly "
            f"{POSITION_COMMAND_JOINT_COUNT} positions; "
            f"received {len(values)}"
        )


    if len(set(names)) != len(names):

        duplicates = sorted(
            {
                name
                for name
                in names
                if names.count(name) > 1
            }
        )

        raise ValueError(
            "duplicate joint name(s): "
            + ", ".join(
                duplicates
            )
        )


    passive = [
        name
        for name
        in names
        if name
        in PASSIVE_STATE_ONLY_JOINTS
    ]

    if passive:

        raise ValueError(
            "state-only wrist joint may not be commanded: "
            + ", ".join(
                passive
            )
        )


    expected_set = set(
        POSITION_COMMAND_JOINTS
    )

    actual_set = set(
        names
    )


    unknown = sorted(
        actual_set
        -
        expected_set
    )

    if unknown:

        raise ValueError(
            "unknown command joint(s): "
            + ", ".join(
                unknown
            )
        )


    missing = sorted(
        expected_set
        -
        actual_set
    )

    if missing:

        raise ValueError(
            "missing command joint(s): "
            + ", ".join(
                missing
            )
        )


    if tuple(names) != POSITION_COMMAND_JOINTS:

        raise ValueError(
            "joint names are valid but not in the "
            "authoritative Layer 05-03 controller order"
        )


    # ---------------------------------------------------------
    # Duration validation
    # ---------------------------------------------------------

    try:

        duration = float(
            transition_duration_sec
        )

    except (
        TypeError,
        ValueError,
    ) as exc:

        raise ValueError(
            "transition duration is not numeric"
        ) from exc


    if (
        not math.isfinite(
            duration
        )
        or
        duration <= 0.0
    ):

        raise ValueError(
            "transition duration must be finite and > 0"
        )


    # ---------------------------------------------------------
    # Position validation
    # ---------------------------------------------------------

    normalized = []


    for name, raw_value in zip(
        names,
        values,
    ):

        try:

            value = float(
                raw_value
            )

        except (
            TypeError,
            ValueError,
        ) as exc:

            raise ValueError(
                f"{name}: position is not numeric"
            ) from exc


        if not math.isfinite(
            value
        ):

            raise ValueError(
                f"{name}: position must be finite"
            )


        minimum, maximum = (
            POSITION_LIMITS_RAD[
                name
            ]
        )


        if value < minimum:

            raise ValueError(
                f"{name}: position {value} rad "
                f"is below minimum {minimum} rad"
            )


        if value > maximum:

            raise ValueError(
                f"{name}: position {value} rad "
                f"is above maximum {maximum} rad"
            )


        normalized.append(
            value
        )


    return {
        "joint_names":
            list(
                POSITION_COMMAND_JOINTS
            ),

        "positions":
            normalized,

        "transition_duration_sec":
            duration,
    }
