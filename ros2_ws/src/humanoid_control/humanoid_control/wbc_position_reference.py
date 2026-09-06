"""
ASIMOV v1 WBC position-reference extraction.

Layer 05-05.08 responsibilities:

- validate the 31-D generalized-acceleration solution;
- extract the 23 Layer 05-03 command-joint accelerations using
  the authoritative command->Pinocchio-v mapping;
- validate/store the canonical 23-joint motion reference:
    q_ref
    qdot_ref
    qddot_ref

This module intentionally does NOT:

- integrate acceleration into velocity;
- integrate velocity into position;
- apply physical joint limits;
- publish ROS messages;
- send FollowJointTrajectory goals;
- claim ros2_control command interfaces;
- generate ENCOS packets.

Those responsibilities belong to later sections.
"""

from dataclasses import dataclass
from typing import Sequence

import numpy as np


GENERALIZED_ACCELERATION_DIM = 31
COMMAND_JOINT_COUNT = 23


def _finite_vector(
    value,
    *,
    dimension: int,
    name: str,
) -> np.ndarray:

    array = np.asarray(
        value,
        dtype=float,
    )

    if array.shape != (
        dimension,
    ):
        raise ValueError(
            f"{name} must have shape "
            f"({dimension},), got {array.shape}"
        )

    if not np.all(
        np.isfinite(
            array
        )
    ):
        raise ValueError(
            f"{name} contains NaN or Inf"
        )

    return array.copy()


def _validate_command_to_v_index(
    command_to_v_index: Sequence[int],
) -> np.ndarray:

    indices = np.asarray(
        command_to_v_index,
    )

    if indices.shape != (
        COMMAND_JOINT_COUNT,
    ):
        raise ValueError(
            "command_to_v_index must contain "
            f"{COMMAND_JOINT_COUNT} entries"
        )

    if not np.issubdtype(
        indices.dtype,
        np.integer,
    ):
        raise ValueError(
            "command_to_v_index entries must "
            "be integers"
        )

    indices = indices.astype(
        int,
        copy=True,
    )

    if np.any(
        indices < 0
    ) or np.any(
        indices >= GENERALIZED_ACCELERATION_DIM
    ):
        raise ValueError(
            "command_to_v_index contains "
            "out-of-range generalized-velocity index"
        )

    if len(
        set(
            indices.tolist()
        )
    ) != COMMAND_JOINT_COUNT:
        raise ValueError(
            "command_to_v_index must contain "
            "23 unique indices"
        )

    return indices


def extract_command_joint_acceleration(
    generalized_acceleration,
    command_to_v_index: Sequence[int],
) -> np.ndarray:
    """
    Extract the Layer 05-03 command-joint acceleration vector.

    Input:
        generalized_acceleration:
            Pinocchio/WBC vdot vector, shape (31,).

        command_to_v_index:
            authoritative mapping from 23 command joints to
            Pinocchio generalized-velocity coordinates.

    Output:
        qddot_ref in Layer 05-03 command-joint order,
        shape (23,).
    """

    vdot = _finite_vector(
        generalized_acceleration,
        dimension=GENERALIZED_ACCELERATION_DIM,
        name="generalized_acceleration",
    )

    indices = _validate_command_to_v_index(
        command_to_v_index
    )

    result = vdot[
        indices
    ].copy()

    if result.shape != (
        COMMAND_JOINT_COUNT,
    ):
        raise RuntimeError(
            "internal command-joint acceleration "
            "shape mismatch"
        )

    return result


@dataclass(frozen=True)
class JointMotionReference:
    """
    Canonical 23-joint motion-reference snapshot.

    This class is deliberately stateless. 05-05.09 will own
    limiting/integration and produce successive snapshots.
    """

    position: np.ndarray
    velocity: np.ndarray
    acceleration: np.ndarray


def make_joint_motion_reference(
    *,
    position,
    velocity,
    acceleration,
) -> JointMotionReference:

    q_ref = _finite_vector(
        position,
        dimension=COMMAND_JOINT_COUNT,
        name="position",
    )

    qdot_ref = _finite_vector(
        velocity,
        dimension=COMMAND_JOINT_COUNT,
        name="velocity",
    )

    qddot_ref = _finite_vector(
        acceleration,
        dimension=COMMAND_JOINT_COUNT,
        name="acceleration",
    )

    return JointMotionReference(
        position=q_ref,
        velocity=qdot_ref,
        acceleration=qddot_ref,
    )
