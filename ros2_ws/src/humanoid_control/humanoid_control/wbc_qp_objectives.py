"""
ASIMOV v1 WBC quadratic objective builder.

Layer 05-05.08

Builds the quadratic objective

    0.5 * x.T @ H @ x + g.T @ x

for decision vector

    x = [vdot, tau, lambda]

where:

    vdot   : 31 generalized accelerations
    tau    : 23 actuator torques
    lambda : 0 / 6 / 12 contact-wrench variables

This module builds mathematical objectives only.

It contains:
- no ROS interface,
- no QP solver,
- no controller interaction,
- no actuator command output.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np


GENERALIZED_ACCELERATION_DIM = 31
ACTUATED_TORQUE_DIM = 23
CANONICAL_JOINT_DIM = 25


@dataclass(frozen=True)
class QuadraticObjective:
    hessian: np.ndarray
    gradient: np.ndarray
    decision_dim: int

    @property
    def shape(self) -> tuple[int, int]:
        return self.hessian.shape


def decision_dimension(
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


def _finite_matrix(
    value,
    *,
    name: str,
) -> np.ndarray:

    matrix = np.asarray(
        value,
        dtype=float,
    )

    if matrix.ndim != 2:
        raise ValueError(
            f"{name} must be a 2-D matrix"
        )

    if not np.all(
        np.isfinite(matrix)
    ):
        raise ValueError(
            f"{name} contains non-finite values"
        )

    return matrix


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


def _validate_weight(
    weight: float,
    *,
    name: str,
) -> float:

    value = float(weight)

    if not np.isfinite(value):
        raise ValueError(
            f"{name} must be finite"
        )

    if value < 0.0:
        raise ValueError(
            f"{name} must be non-negative"
        )

    return value


def empty_objective(
    contact_wrench_dim: int,
) -> QuadraticObjective:

    dim = decision_dimension(
        contact_wrench_dim
    )

    return QuadraticObjective(
        hessian=np.zeros(
            (
                dim,
                dim,
            ),
            dtype=float,
        ),
        gradient=np.zeros(
            dim,
            dtype=float,
        ),
        decision_dim=dim,
    )


def build_weighted_least_squares_objective(
    task_matrix,
    task_target,
    *,
    weight: float,
    contact_wrench_dim: int,
) -> QuadraticObjective:
    """
    Build

        0.5 * weight * ||A x - b||^2

    represented as

        0.5 x^T H x + g^T x

    where

        H = weight * A^T A
        g = -weight * A^T b
    """

    matrix = _finite_matrix(
        task_matrix,
        name="task_matrix",
    )

    target = _finite_vector(
        task_target,
        name="task_target",
    )

    task_weight = _validate_weight(
        weight,
        name="weight",
    )

    dim = decision_dimension(
        contact_wrench_dim
    )

    if matrix.shape[1] != dim:
        raise ValueError(
            "task_matrix decision dimension "
            f"mismatch: expected {dim}, "
            f"received {matrix.shape[1]}"
        )

    if target.shape != (
        matrix.shape[0],
    ):
        raise ValueError(
            "task_target row dimension mismatch"
        )

    hessian = (
        task_weight
        * matrix.T
        @ matrix
    )

    gradient = (
        -task_weight
        * matrix.T
        @ target
    )

    hessian = 0.5 * (
        hessian
        + hessian.T
    )

    return QuadraticObjective(
        hessian=hessian,
        gradient=gradient,
        decision_dim=dim,
    )


def build_acceleration_task_objective(
    jacobian,
    desired_task_acceleration,
    jdot_v,
    *,
    weight: float,
    contact_wrench_dim: int,
) -> QuadraticObjective:
    """
    Build task objective

        J vdot + Jdot*v ~= a_des

    or

        J vdot ~= a_des - Jdot*v.
    """

    jacobian = _finite_matrix(
        jacobian,
        name="jacobian",
    )

    desired = _finite_vector(
        desired_task_acceleration,
        name="desired_task_acceleration",
    )

    bias = _finite_vector(
        jdot_v,
        name="jdot_v",
    )

    if (
        jacobian.shape[1]
        != GENERALIZED_ACCELERATION_DIM
    ):
        raise ValueError(
            "jacobian must have 31 columns"
        )

    task_dim = int(
        jacobian.shape[0]
    )

    if desired.shape != (
        task_dim,
    ):
        raise ValueError(
            "desired_task_acceleration "
            "dimension mismatch"
        )

    if bias.shape != (
        task_dim,
    ):
        raise ValueError(
            "jdot_v dimension mismatch"
        )

    dim = decision_dimension(
        contact_wrench_dim
    )

    task_matrix = np.zeros(
        (
            task_dim,
            dim,
        ),
        dtype=float,
    )

    task_matrix[
        :,
        0:GENERALIZED_ACCELERATION_DIM
    ] = jacobian

    target = (
        desired
        - bias
    )

    return (
        build_weighted_least_squares_objective(
            task_matrix,
            target,
            weight=weight,
            contact_wrench_dim=(
                contact_wrench_dim
            ),
        )
    )


def build_posture_objective(
    desired_joint_acceleration,
    *,
    weight: float,
    contact_wrench_dim: int,
) -> QuadraticObjective:
    """
    Track desired canonical 25-joint acceleration.

    Generalized acceleration ordering:

        [floating-base acceleration 6,
         canonical joint acceleration 25]
    """

    desired = _finite_vector(
        desired_joint_acceleration,
        name="desired_joint_acceleration",
    )

    if desired.shape != (
        CANONICAL_JOINT_DIM,
    ):
        raise ValueError(
            "desired_joint_acceleration must "
            "have shape (25,)"
        )

    selector = np.zeros(
        (
            CANONICAL_JOINT_DIM,
            GENERALIZED_ACCELERATION_DIM,
        ),
        dtype=float,
    )

    selector[
        :,
        6:31
    ] = np.eye(
        CANONICAL_JOINT_DIM
    )

    return (
        build_acceleration_task_objective(
            selector,
            desired,
            np.zeros(
                CANONICAL_JOINT_DIM,
                dtype=float,
            ),
            weight=weight,
            contact_wrench_dim=(
                contact_wrench_dim
            ),
        )
    )


def build_torque_regularization(
    *,
    weight: float,
    contact_wrench_dim: int,
) -> QuadraticObjective:

    task_weight = _validate_weight(
        weight,
        name="weight",
    )

    dim = decision_dimension(
        contact_wrench_dim
    )

    task_matrix = np.zeros(
        (
            ACTUATED_TORQUE_DIM,
            dim,
        ),
        dtype=float,
    )

    start = (
        GENERALIZED_ACCELERATION_DIM
    )

    end = (
        start
        + ACTUATED_TORQUE_DIM
    )

    task_matrix[
        :,
        start:end
    ] = np.eye(
        ACTUATED_TORQUE_DIM
    )

    return (
        build_weighted_least_squares_objective(
            task_matrix,
            np.zeros(
                ACTUATED_TORQUE_DIM,
                dtype=float,
            ),
            weight=task_weight,
            contact_wrench_dim=(
                contact_wrench_dim
            ),
        )
    )


def build_contact_wrench_regularization(
    *,
    weight: float,
    contact_wrench_dim: int,
    reference=None,
) -> QuadraticObjective:

    task_weight = _validate_weight(
        weight,
        name="weight",
    )

    dim = decision_dimension(
        contact_wrench_dim
    )

    if contact_wrench_dim == 0:
        return empty_objective(
            contact_wrench_dim
        )

    if reference is None:
        reference_vector = np.zeros(
            contact_wrench_dim,
            dtype=float,
        )
    else:
        reference_vector = _finite_vector(
            reference,
            name="reference",
        )

        if reference_vector.shape != (
            contact_wrench_dim,
        ):
            raise ValueError(
                "contact wrench reference "
                "dimension mismatch"
            )

    task_matrix = np.zeros(
        (
            contact_wrench_dim,
            dim,
        ),
        dtype=float,
    )

    start = (
        GENERALIZED_ACCELERATION_DIM
        + ACTUATED_TORQUE_DIM
    )

    task_matrix[
        :,
        start:start + contact_wrench_dim
    ] = np.eye(
        contact_wrench_dim
    )

    return (
        build_weighted_least_squares_objective(
            task_matrix,
            reference_vector,
            weight=task_weight,
            contact_wrench_dim=(
                contact_wrench_dim
            ),
        )
    )


def combine_objectives(
    objectives,
    *,
    regularization: float = 0.0,
) -> QuadraticObjective:

    objective_list = list(
        objectives
    )

    if not objective_list:
        raise ValueError(
            "at least one objective is required"
        )

    dim = int(
        objective_list[0].decision_dim
    )

    hessian = np.zeros(
        (
            dim,
            dim,
        ),
        dtype=float,
    )

    gradient = np.zeros(
        dim,
        dtype=float,
    )

    for objective in objective_list:

        if (
            objective.decision_dim
            != dim
        ):
            raise ValueError(
                "objective decision dimensions "
                "do not match"
            )

        if objective.hessian.shape != (
            dim,
            dim,
        ):
            raise ValueError(
                "objective Hessian shape mismatch"
            )

        if objective.gradient.shape != (
            dim,
        ):
            raise ValueError(
                "objective gradient shape mismatch"
            )

        if not np.all(
            np.isfinite(
                objective.hessian
            )
        ):
            raise ValueError(
                "objective Hessian contains "
                "non-finite values"
            )

        if not np.all(
            np.isfinite(
                objective.gradient
            )
        ):
            raise ValueError(
                "objective gradient contains "
                "non-finite values"
            )

        hessian += (
            objective.hessian
        )

        gradient += (
            objective.gradient
        )

    epsilon = _validate_weight(
        regularization,
        name="regularization",
    )

    if epsilon > 0.0:
        hessian += (
            epsilon
            * np.eye(
                dim,
                dtype=float,
            )
        )

    hessian = 0.5 * (
        hessian
        + hessian.T
    )

    return QuadraticObjective(
        hessian=hessian,
        gradient=gradient,
        decision_dim=dim,
    )
