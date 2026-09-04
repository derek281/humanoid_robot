"""
ASIMOV v1 WBC canonical QP problem assembly.

Layer 05-05.09

Combines:

    quadratic objective:
        0.5 * x.T @ H @ x + g.T @ x

    equality constraints:
        A_eq @ x = b_eq

    physical inequality constraints:
        lower_ineq <= A_ineq @ x <= upper_ineq

into the canonical solver-ready form:

    minimize
        0.5 * x.T @ H @ x + g.T @ x

    subject to
        lower <= A @ x <= upper

where:

    A = [A_eq
         A_ineq]

    lower = [b_eq
             lower_ineq]

    upper = [b_eq
             upper_ineq]

Decision vector:

    x = [vdot, tau, lambda]

Dimensions:

    FLIGHT  : 31 + 23      = 54
    SINGLE  : 31 + 23 + 6  = 60
    DOUBLE  : 31 + 23 + 12 = 66

This module performs mathematical assembly only.

It contains:
- no ROS interface,
- no QP solver,
- no actuator publisher,
- no Layer-04 command path.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np


GENERALIZED_ACCELERATION_DIM = 31
ACTUATED_TORQUE_DIM = 23


@dataclass(frozen=True)
class WbcQpProblem:
    """
    Solver-independent WBC quadratic-program representation.
    """

    hessian: np.ndarray
    gradient: np.ndarray

    equality_matrix: np.ndarray
    equality_vector: np.ndarray

    inequality_matrix: np.ndarray
    inequality_lower: np.ndarray
    inequality_upper: np.ndarray

    constraint_matrix: np.ndarray
    constraint_lower: np.ndarray
    constraint_upper: np.ndarray

    contact_wrench_dim: int
    decision_dim: int

    @property
    def equality_count(self) -> int:
        return int(
            self.equality_matrix.shape[0]
        )

    @property
    def inequality_count(self) -> int:
        return int(
            self.inequality_matrix.shape[0]
        )

    @property
    def total_constraint_count(self) -> int:
        return int(
            self.constraint_matrix.shape[0]
        )


def decision_dimension(
    contact_wrench_dim: int,
) -> int:
    """
    Return canonical WBC decision dimension.
    """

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
    """
    Convert and validate a finite 2-D matrix.
    """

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
    """
    Convert and validate a finite 1-D vector.
    """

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


def _bound_vector(
    value,
    *,
    name: str,
) -> np.ndarray:
    """
    Validate an inequality-bound vector.

    +/- infinity is allowed.

    NaN is forbidden.
    """

    vector = np.asarray(
        value,
        dtype=float,
    ).reshape(-1)

    if np.any(
        np.isnan(vector)
    ):
        raise ValueError(
            f"{name} contains NaN"
        )

    return vector


def _validate_hessian(
    hessian: np.ndarray,
    *,
    decision_dim: int,
) -> None:
    """
    Validate basic convex-QP Hessian contract.
    """

    if hessian.shape != (
        decision_dim,
        decision_dim,
    ):
        raise ValueError(
            "hessian shape mismatch: "
            f"expected "
            f"({decision_dim}, {decision_dim}), "
            f"received {hessian.shape}"
        )

    if not np.allclose(
        hessian,
        hessian.T,
        atol=1.0e-10,
        rtol=1.0e-10,
    ):
        raise ValueError(
            "hessian must be symmetric"
        )

    eigenvalues = np.linalg.eigvalsh(
        hessian
    )

    minimum_eigenvalue = float(
        np.min(eigenvalues)
    )

    # Permit very small negative numerical noise,
    # but reject truly indefinite objectives.
    if minimum_eigenvalue < -1.0e-9:
        raise ValueError(
            "hessian must be positive "
            "semidefinite; "
            f"minimum eigenvalue="
            f"{minimum_eigenvalue}"
        )


def build_qp_problem(
    *,
    hessian,
    gradient,
    equality_matrix,
    equality_vector,
    inequality_matrix,
    inequality_lower,
    inequality_upper,
    contact_wrench_dim: int,
) -> WbcQpProblem:
    """
    Assemble and validate a complete solver-independent WBC QP.
    """

    dim = decision_dimension(
        contact_wrench_dim
    )

    hessian = _finite_matrix(
        hessian,
        name="hessian",
    )

    gradient = _finite_vector(
        gradient,
        name="gradient",
    )

    equality_matrix = _finite_matrix(
        equality_matrix,
        name="equality_matrix",
    )

    equality_vector = _finite_vector(
        equality_vector,
        name="equality_vector",
    )

    inequality_matrix = _finite_matrix(
        inequality_matrix,
        name="inequality_matrix",
    )

    inequality_lower = _bound_vector(
        inequality_lower,
        name="inequality_lower",
    )

    inequality_upper = _bound_vector(
        inequality_upper,
        name="inequality_upper",
    )

    _validate_hessian(
        hessian,
        decision_dim=dim,
    )

    if gradient.shape != (
        dim,
    ):
        raise ValueError(
            "gradient shape mismatch: "
            f"expected ({dim},), "
            f"received {gradient.shape}"
        )

    if equality_matrix.shape[1] != dim:
        raise ValueError(
            "equality_matrix decision "
            "dimension mismatch"
        )

    if equality_vector.shape != (
        equality_matrix.shape[0],
    ):
        raise ValueError(
            "equality_vector row "
            "dimension mismatch"
        )

    if inequality_matrix.shape[1] != dim:
        raise ValueError(
            "inequality_matrix decision "
            "dimension mismatch"
        )

    inequality_rows = int(
        inequality_matrix.shape[0]
    )

    if inequality_lower.shape != (
        inequality_rows,
    ):
        raise ValueError(
            "inequality_lower row "
            "dimension mismatch"
        )

    if inequality_upper.shape != (
        inequality_rows,
    ):
        raise ValueError(
            "inequality_upper row "
            "dimension mismatch"
        )

    if np.any(
        inequality_lower
        > inequality_upper
    ):
        raise ValueError(
            "inequality lower bound exceeds "
            "upper bound"
        )

    # Equality constraints become lower == upper.
    equality_lower = (
        equality_vector.copy()
    )

    equality_upper = (
        equality_vector.copy()
    )

    constraint_matrix = np.vstack(
        (
            equality_matrix,
            inequality_matrix,
        )
    )

    constraint_lower = np.concatenate(
        (
            equality_lower,
            inequality_lower,
        )
    )

    constraint_upper = np.concatenate(
        (
            equality_upper,
            inequality_upper,
        )
    )

    total_rows = int(
        constraint_matrix.shape[0]
    )

    if constraint_matrix.shape[1] != dim:
        raise RuntimeError(
            "internal constraint matrix "
            "decision dimension mismatch"
        )

    if constraint_lower.shape != (
        total_rows,
    ):
        raise RuntimeError(
            "internal lower-bound "
            "dimension mismatch"
        )

    if constraint_upper.shape != (
        total_rows,
    ):
        raise RuntimeError(
            "internal upper-bound "
            "dimension mismatch"
        )

    if np.any(
        np.isnan(
            constraint_lower
        )
    ):
        raise RuntimeError(
            "assembled lower bounds "
            "contain NaN"
        )

    if np.any(
        np.isnan(
            constraint_upper
        )
    ):
        raise RuntimeError(
            "assembled upper bounds "
            "contain NaN"
        )

    return WbcQpProblem(
        hessian=hessian,
        gradient=gradient,

        equality_matrix=(
            equality_matrix
        ),
        equality_vector=(
            equality_vector
        ),

        inequality_matrix=(
            inequality_matrix
        ),
        inequality_lower=(
            inequality_lower
        ),
        inequality_upper=(
            inequality_upper
        ),

        constraint_matrix=(
            constraint_matrix
        ),
        constraint_lower=(
            constraint_lower
        ),
        constraint_upper=(
            constraint_upper
        ),

        contact_wrench_dim=(
            contact_wrench_dim
        ),
        decision_dim=dim,
    )
