#!/usr/bin/env python3

"""
Solver-independent WBC task-reference helpers.

Layer 05-05.05

These functions produce desired motion/acceleration references only.

They do NOT:
- command ros2_control;
- send FollowJointTrajectory goals;
- publish actuator effort;
- activate controllers.

The QP objective layer consumes the resulting desired accelerations.
"""

from __future__ import annotations

from typing import Iterable, Optional, Tuple

import numpy as np


CONTACT_FLIGHT = "FLIGHT"
CONTACT_LEFT = "LEFT"
CONTACT_RIGHT = "RIGHT"
CONTACT_DOUBLE = "DOUBLE"

VALID_CONTACT_MODES = (
    CONTACT_FLIGHT,
    CONTACT_LEFT,
    CONTACT_RIGHT,
    CONTACT_DOUBLE,
)

LEFT_FOOT = "left_foot"
RIGHT_FOOT = "right_foot"


def _finite_vector(
    values,
    *,
    dimension: int,
    name: str,
) -> np.ndarray:

    vector = np.asarray(
        values,
        dtype=float,
    ).reshape(-1)

    if vector.shape != (dimension,):
        raise ValueError(
            f"{name} must have shape "
            f"({dimension},), got {vector.shape}"
        )

    if not np.all(
        np.isfinite(vector)
    ):
        raise ValueError(
            f"{name} contains non-finite value"
        )

    return vector


def _gain_vector(
    gain,
    *,
    dimension: int,
    name: str,
) -> np.ndarray:

    array = np.asarray(
        gain,
        dtype=float,
    )

    if array.ndim == 0:

        value = float(array)

        if not np.isfinite(value):
            raise ValueError(
                f"{name} must be finite"
            )

        if value < 0.0:
            raise ValueError(
                f"{name} must be non-negative"
            )

        return np.full(
            dimension,
            value,
            dtype=float,
        )

    vector = array.reshape(-1)

    if vector.shape != (dimension,):
        raise ValueError(
            f"{name} must be scalar or "
            f"shape ({dimension},)"
        )

    if not np.all(
        np.isfinite(vector)
    ):
        raise ValueError(
            f"{name} contains non-finite value"
        )

    if np.any(
        vector < 0.0
    ):
        raise ValueError(
            f"{name} must be non-negative"
        )

    return vector


def pd_acceleration_reference(
    *,
    position_error,
    velocity_error,
    kp,
    kd,
    feedforward_acceleration=None,
) -> np.ndarray:
    """
    Generic task-space PD + feed-forward acceleration law.

        a_des =
            a_ff
            + Kp * position_error
            + Kd * velocity_error

    position_error and velocity_error must have equal dimension.
    """

    position = np.asarray(
        position_error,
        dtype=float,
    ).reshape(-1)

    if position.size == 0:
        raise ValueError(
            "position_error cannot be empty"
        )

    dimension = int(
        position.size
    )

    position = _finite_vector(
        position,
        dimension=dimension,
        name="position_error",
    )

    velocity = _finite_vector(
        velocity_error,
        dimension=dimension,
        name="velocity_error",
    )

    kp_vector = _gain_vector(
        kp,
        dimension=dimension,
        name="kp",
    )

    kd_vector = _gain_vector(
        kd,
        dimension=dimension,
        name="kd",
    )

    if feedforward_acceleration is None:

        feedforward = np.zeros(
            dimension,
            dtype=float,
        )

    else:

        feedforward = _finite_vector(
            feedforward_acceleration,
            dimension=dimension,
            name="feedforward_acceleration",
        )

    desired = (
        feedforward
        + kp_vector * position
        + kd_vector * velocity
    )

    if not np.all(
        np.isfinite(desired)
    ):
        raise ValueError(
            "desired acceleration became non-finite"
        )

    return desired


def posture_acceleration_reference(
    *,
    current_position,
    current_velocity,
    reference_position,
    reference_velocity=None,
    feedforward_acceleration=None,
    kp,
    kd,
) -> np.ndarray:
    """
    Build a desired acceleration for the canonical 25-joint WBC
    posture state.
    """

    dimension = 25

    current_q = _finite_vector(
        current_position,
        dimension=dimension,
        name="current_position",
    )

    current_v = _finite_vector(
        current_velocity,
        dimension=dimension,
        name="current_velocity",
    )

    reference_q = _finite_vector(
        reference_position,
        dimension=dimension,
        name="reference_position",
    )

    if reference_velocity is None:

        reference_v = np.zeros(
            dimension,
            dtype=float,
        )

    else:

        reference_v = _finite_vector(
            reference_velocity,
            dimension=dimension,
            name="reference_velocity",
        )

    return pd_acceleration_reference(
        position_error=(
            reference_q
            - current_q
        ),
        velocity_error=(
            reference_v
            - current_v
        ),
        kp=kp,
        kd=kd,
        feedforward_acceleration=(
            feedforward_acceleration
        ),
    )


def translation_acceleration_reference(
    *,
    current_position,
    current_velocity,
    reference_position,
    reference_velocity=None,
    feedforward_acceleration=None,
    kp,
    kd,
) -> np.ndarray:
    """
    3-D translational task reference.

    Appropriate for:
    - COM translation;
    - swing-foot translation;
    - other Cartesian point tasks.
    """

    dimension = 3

    current_p = _finite_vector(
        current_position,
        dimension=dimension,
        name="current_position",
    )

    current_v = _finite_vector(
        current_velocity,
        dimension=dimension,
        name="current_velocity",
    )

    reference_p = _finite_vector(
        reference_position,
        dimension=dimension,
        name="reference_position",
    )

    if reference_velocity is None:

        reference_v = np.zeros(
            dimension,
            dtype=float,
        )

    else:

        reference_v = _finite_vector(
            reference_velocity,
            dimension=dimension,
            name="reference_velocity",
        )

    return pd_acceleration_reference(
        position_error=(
            reference_p
            - current_p
        ),
        velocity_error=(
            reference_v
            - current_v
        ),
        kp=kp,
        kd=kd,
        feedforward_acceleration=(
            feedforward_acceleration
        ),
    )


def orientation_acceleration_reference(
    *,
    orientation_error,
    current_angular_velocity,
    reference_angular_velocity=None,
    feedforward_angular_acceleration=None,
    kp,
    kd,
) -> np.ndarray:
    """
    3-D rotational task reference.

    orientation_error must already be represented in a 3-D tangent
    space / rotation-vector form. Quaternion subtraction is not
    performed here.
    """

    dimension = 3

    error = _finite_vector(
        orientation_error,
        dimension=dimension,
        name="orientation_error",
    )

    current_omega = _finite_vector(
        current_angular_velocity,
        dimension=dimension,
        name="current_angular_velocity",
    )

    if reference_angular_velocity is None:

        reference_omega = np.zeros(
            dimension,
            dtype=float,
        )

    else:

        reference_omega = _finite_vector(
            reference_angular_velocity,
            dimension=dimension,
            name="reference_angular_velocity",
        )

    return pd_acceleration_reference(
        position_error=error,
        velocity_error=(
            reference_omega
            - current_omega
        ),
        kp=kp,
        kd=kd,
        feedforward_acceleration=(
            feedforward_angular_acceleration
        ),
    )


def support_feet(
    contact_mode: str,
) -> Tuple[str, ...]:

    mode = str(
        contact_mode
    ).upper()

    if mode == CONTACT_DOUBLE:
        return (
            LEFT_FOOT,
            RIGHT_FOOT,
        )

    if mode == CONTACT_LEFT:
        return (
            LEFT_FOOT,
        )

    if mode == CONTACT_RIGHT:
        return (
            RIGHT_FOOT,
        )

    if mode == CONTACT_FLIGHT:
        return ()

    raise ValueError(
        f"unsupported contact mode: {contact_mode}"
    )


def permitted_swing_feet(
    contact_mode: str,
) -> Tuple[str, ...]:

    mode = str(
        contact_mode
    ).upper()

    if mode == CONTACT_DOUBLE:
        return ()

    if mode == CONTACT_LEFT:
        return (
            RIGHT_FOOT,
        )

    if mode == CONTACT_RIGHT:
        return (
            LEFT_FOOT,
        )

    if mode == CONTACT_FLIGHT:
        return (
            LEFT_FOOT,
            RIGHT_FOOT,
        )

    raise ValueError(
        f"unsupported contact mode: {contact_mode}"
    )


def validate_single_swing_foot(
    *,
    contact_mode: str,
    swing_foot: Optional[str],
) -> bool:
    """
    Validate one optional swing-foot task against the active contact
    mode.

    None always means "no active swing-foot objective".
    """

    if swing_foot is None:
        support_feet(
            contact_mode
        )
        return True

    foot = str(
        swing_foot
    )

    if foot not in (
        LEFT_FOOT,
        RIGHT_FOOT,
    ):
        raise ValueError(
            f"unsupported swing foot: {swing_foot}"
        )

    allowed = permitted_swing_feet(
        contact_mode
    )

    if foot not in allowed:
        raise ValueError(
            f"{foot} cannot be a swing foot "
            f"during {str(contact_mode).upper()} support"
        )

    return True
