"""
ASIMOV v1 WBC physical inequality constraint builder.

Layer 05-05.07

Builds linear physical constraints for the WBC decision vector:

    x = [vdot, tau, lambda]

Supported constraints:

- actuator torque bounds
- non-negative normal contact force
- linearized Coulomb friction pyramid
- center-of-pressure bounds
- torsional contact moment bounds

This module performs mathematics only.

It contains:
- no ROS node,
- no QP/HQP solver,
- no actuator command publisher,
- no Layer-04 safety interaction.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np


GENERALIZED_ACCELERATION_DIM = 31
ACTUATED_TORQUE_DIM = 23


@dataclass(frozen=True)
class ContactConstraintParameters:
    friction_coefficient: float
    torsional_friction_coefficient: float
    foot_half_length: float
    foot_half_width: float
    minimum_normal_force: float = 0.0


@dataclass(frozen=True)
class WbcInequalityConstraints:
    matrix: np.ndarray
    lower_bound: np.ndarray
    upper_bound: np.ndarray

    generalized_acceleration_dim: int
    torque_dim: int
    contact_wrench_dim: int
    decision_dim: int

    @property
    def equation_count(self) -> int:
        return int(self.matrix.shape[0])


def _finite_vector(
    value,
    *,
    name: str,
) -> np.ndarray:

    vector = np.asarray(
        value,
        dtype=float,
    ).reshape(-1)

    if not np.all(
        np.isfinite(vector)
    ):
        raise ValueError(
            f"{name} contains non-finite values"
        )

    return vector


def _validate_contact_parameters(
    parameters: ContactConstraintParameters,
) -> None:

    values = (
        parameters.friction_coefficient,
        parameters.torsional_friction_coefficient,
        parameters.foot_half_length,
        parameters.foot_half_width,
        parameters.minimum_normal_force,
    )

    if not all(
        np.isfinite(value)
        for value in values
    ):
        raise ValueError(
            "contact parameters contain "
            "non-finite values"
        )

    if parameters.friction_coefficient <= 0.0:
        raise ValueError(
            "friction_coefficient must be positive"
        )

    if (
        parameters.torsional_friction_coefficient
        <= 0.0
    ):
        raise ValueError(
            "torsional_friction_coefficient "
            "must be positive"
        )

    if parameters.foot_half_length <= 0.0:
        raise ValueError(
            "foot_half_length must be positive"
        )

    if parameters.foot_half_width <= 0.0:
        raise ValueError(
            "foot_half_width must be positive"
        )

    if parameters.minimum_normal_force < 0.0:
        raise ValueError(
            "minimum_normal_force must be "
            "non-negative"
        )


def _decision_dimension(
    contact_wrench_dim: int,
) -> int:

    if contact_wrench_dim not in (
        0,
        6,
        12,
    ):
        raise ValueError(
            "contact_wrench_dim must be "
            "0, 6, or 12"
        )

    return (
        GENERALIZED_ACCELERATION_DIM
        + ACTUATED_TORQUE_DIM
        + contact_wrench_dim
    )


def build_torque_bounds(
    torque_limits,
    contact_wrench_dim: int,
) -> tuple[
    np.ndarray,
    np.ndarray,
    np.ndarray,
]:

    limits = _finite_vector(
        torque_limits,
        name="torque_limits",
    )

    if limits.shape != (
        ACTUATED_TORQUE_DIM,
    ):
        raise ValueError(
            "torque_limits must have shape "
            f"({ACTUATED_TORQUE_DIM},)"
        )

    if np.any(
        limits <= 0.0
    ):
        raise ValueError(
            "all torque limits must be positive"
        )

    decision_dim = _decision_dimension(
        contact_wrench_dim
    )

    matrix = np.zeros(
        (
            ACTUATED_TORQUE_DIM,
            decision_dim,
        ),
        dtype=float,
    )

    torque_start = (
        GENERALIZED_ACCELERATION_DIM
    )

    torque_end = (
        torque_start
        + ACTUATED_TORQUE_DIM
    )

    matrix[
        :,
        torque_start:torque_end
    ] = np.eye(
        ACTUATED_TORQUE_DIM
    )

    lower = -limits.copy()
    upper = limits.copy()

    return (
        matrix,
        lower,
        upper,
    )


def build_single_contact_wrench_constraints(
    parameters: ContactConstraintParameters,
) -> tuple[
    np.ndarray,
    np.ndarray,
    np.ndarray,
]:

    _validate_contact_parameters(
        parameters
    )

    mu = float(
        parameters.friction_coefficient
    )

    mu_z = float(
        parameters.torsional_friction_coefficient
    )

    half_length = float(
        parameters.foot_half_length
    )

    half_width = float(
        parameters.foot_half_width
    )

    min_fz = float(
        parameters.minimum_normal_force
    )

    rows = []

    lower = []
    upper = []

    inf = np.inf

    # Wrench ordering:
    #
    # [Fx, Fy, Fz, Mx, My, Mz]

    # --------------------------------------------------
    # Normal force:
    #
    # Fz >= min_fz
    # --------------------------------------------------

    row = np.zeros(
        6,
        dtype=float,
    )

    row[2] = 1.0

    rows.append(row)
    lower.append(min_fz)
    upper.append(inf)

    # --------------------------------------------------
    # Friction pyramid:
    #
    # Fx - mu Fz <= 0
    # -Fx - mu Fz <= 0
    # Fy - mu Fz <= 0
    # -Fy - mu Fz <= 0
    # --------------------------------------------------

    for tangential_index in (
        0,
        1,
    ):

        row_positive = np.zeros(
            6,
            dtype=float,
        )

        row_positive[
            tangential_index
        ] = 1.0

        row_positive[2] = -mu

        rows.append(
            row_positive
        )

        lower.append(
            -inf
        )

        upper.append(
            0.0
        )

        row_negative = np.zeros(
            6,
            dtype=float,
        )

        row_negative[
            tangential_index
        ] = -1.0

        row_negative[2] = -mu

        rows.append(
            row_negative
        )

        lower.append(
            -inf
        )

        upper.append(
            0.0
        )

    # --------------------------------------------------
    # CoP x:
    #
    # |My| <= half_length * Fz
    # --------------------------------------------------

    for sign in (
        1.0,
        -1.0,
    ):

        row = np.zeros(
            6,
            dtype=float,
        )

        row[4] = sign
        row[2] = -half_length

        rows.append(row)
        lower.append(-inf)
        upper.append(0.0)

    # --------------------------------------------------
    # CoP y:
    #
    # |Mx| <= half_width * Fz
    # --------------------------------------------------

    for sign in (
        1.0,
        -1.0,
    ):

        row = np.zeros(
            6,
            dtype=float,
        )

        row[3] = sign
        row[2] = -half_width

        rows.append(row)
        lower.append(-inf)
        upper.append(0.0)

    # --------------------------------------------------
    # Torsional moment:
    #
    # |Mz| <= mu_z * Fz
    # --------------------------------------------------

    for sign in (
        1.0,
        -1.0,
    ):

        row = np.zeros(
            6,
            dtype=float,
        )

        row[5] = sign
        row[2] = -mu_z

        rows.append(row)
        lower.append(-inf)
        upper.append(0.0)

    matrix = np.asarray(
        rows,
        dtype=float,
    )

    lower_bound = np.asarray(
        lower,
        dtype=float,
    )

    upper_bound = np.asarray(
        upper,
        dtype=float,
    )

    return (
        matrix,
        lower_bound,
        upper_bound,
    )


def build_contact_wrench_bounds(
    contact_wrench_dim: int,
    parameters: ContactConstraintParameters,
) -> tuple[
    np.ndarray,
    np.ndarray,
    np.ndarray,
]:

    decision_dim = _decision_dimension(
        contact_wrench_dim
    )

    if contact_wrench_dim == 0:

        return (
            np.zeros(
                (
                    0,
                    decision_dim,
                ),
                dtype=float,
            ),
            np.zeros(
                0,
                dtype=float,
            ),
            np.zeros(
                0,
                dtype=float,
            ),
        )

    single_matrix, single_lower, single_upper = (
        build_single_contact_wrench_constraints(
            parameters
        )
    )

    contact_count = (
        contact_wrench_dim // 6
    )

    rows_per_contact = int(
        single_matrix.shape[0]
    )

    total_rows = (
        rows_per_contact
        * contact_count
    )

    matrix = np.zeros(
        (
            total_rows,
            decision_dim,
        ),
        dtype=float,
    )

    lower = np.zeros(
        total_rows,
        dtype=float,
    )

    upper = np.zeros(
        total_rows,
        dtype=float,
    )

    lambda_start = (
        GENERALIZED_ACCELERATION_DIM
        + ACTUATED_TORQUE_DIM
    )

    for contact_index in range(
        contact_count
    ):

        row_start = (
            contact_index
            * rows_per_contact
        )

        row_end = (
            row_start
            + rows_per_contact
        )

        wrench_start = (
            lambda_start
            + 6 * contact_index
        )

        wrench_end = (
            wrench_start
            + 6
        )

        matrix[
            row_start:row_end,
            wrench_start:wrench_end
        ] = single_matrix

        lower[
            row_start:row_end
        ] = single_lower

        upper[
            row_start:row_end
        ] = single_upper

    return (
        matrix,
        lower,
        upper,
    )


def build_inequality_constraints(
    torque_limits,
    contact_wrench_dim: int,
    contact_parameters: ContactConstraintParameters,
) -> WbcInequalityConstraints:

    torque_matrix, torque_lower, torque_upper = (
        build_torque_bounds(
            torque_limits,
            contact_wrench_dim,
        )
    )

    contact_matrix, contact_lower, contact_upper = (
        build_contact_wrench_bounds(
            contact_wrench_dim,
            contact_parameters,
        )
    )

    matrix = np.vstack(
        (
            torque_matrix,
            contact_matrix,
        )
    )

    lower = np.concatenate(
        (
            torque_lower,
            contact_lower,
        )
    )

    upper = np.concatenate(
        (
            torque_upper,
            contact_upper,
        )
    )

    decision_dim = _decision_dimension(
        contact_wrench_dim
    )

    if matrix.shape[1] != decision_dim:
        raise RuntimeError(
            "internal inequality decision "
            "dimension mismatch"
        )

    if lower.shape != (
        matrix.shape[0],
    ):
        raise RuntimeError(
            "internal lower-bound shape mismatch"
        )

    if upper.shape != (
        matrix.shape[0],
    ):
        raise RuntimeError(
            "internal upper-bound shape mismatch"
        )

    if np.any(
        lower > upper
    ):
        raise RuntimeError(
            "lower inequality bound exceeds "
            "upper bound"
        )

    return WbcInequalityConstraints(
        matrix=matrix,
        lower_bound=lower,
        upper_bound=upper,
        generalized_acceleration_dim=(
            GENERALIZED_ACCELERATION_DIM
        ),
        torque_dim=(
            ACTUATED_TORQUE_DIM
        ),
        contact_wrench_dim=(
            contact_wrench_dim
        ),
        decision_dim=decision_dim,
    )
