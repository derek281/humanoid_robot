"""
ASIMOV v1 whole-body-control dynamics constraint builder.

Layer 05-05.06.01

This module converts floating-base rigid-body dynamics and rigid-contact
acceleration constraints into the equality form

    A_eq x = b_eq

with decision vector

    x = [v_dot, tau, lambda]

where

    v_dot  : generalized acceleration, 31
    tau    : commanded actuator torque, 23
    lambda : contact wrench variables, 0 / 6 / 12

This module contains no ROS interfaces and has no command authority.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np


GENERALIZED_VELOCITY_DIM = 31
ACTUATED_TORQUE_DIM = 23


@dataclass(frozen=True)
class WbcEqualityConstraints:
    """Complete equality-constraint representation for the WBC."""

    dynamics_matrix: np.ndarray
    dynamics_vector: np.ndarray

    contact_matrix: np.ndarray
    contact_vector: np.ndarray

    equality_matrix: np.ndarray
    equality_vector: np.ndarray

    generalized_acceleration_dim: int
    torque_dim: int
    contact_wrench_dim: int
    decision_dim: int

    @property
    def dynamics_equation_count(self) -> int:
        return int(self.dynamics_matrix.shape[0])

    @property
    def contact_equation_count(self) -> int:
        return int(self.contact_matrix.shape[0])

    @property
    def equality_equation_count(self) -> int:
        return int(self.equality_matrix.shape[0])


def _as_float_matrix(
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
            f"{name} must be a 2-D matrix; "
            f"received shape={matrix.shape}"
        )

    if not np.all(np.isfinite(matrix)):
        raise ValueError(
            f"{name} contains non-finite values"
        )

    return matrix


def _as_float_vector(
    value,
    *,
    name: str,
) -> np.ndarray:
    vector = np.asarray(
        value,
        dtype=float,
    ).reshape(-1)

    if not np.all(np.isfinite(vector)):
        raise ValueError(
            f"{name} contains non-finite values"
        )

    return vector


def _validate_model_inputs(
    mass_matrix: np.ndarray,
    nonlinear_effects: np.ndarray,
    selection_matrix: np.ndarray,
) -> None:
    """Validate the ASIMOV v1 generalized model contract."""

    expected_nv = GENERALIZED_VELOCITY_DIM
    expected_tau = ACTUATED_TORQUE_DIM

    if mass_matrix.shape != (
        expected_nv,
        expected_nv,
    ):
        raise ValueError(
            "mass_matrix shape mismatch: "
            f"expected {(expected_nv, expected_nv)}, "
            f"received {mass_matrix.shape}"
        )

    if nonlinear_effects.shape != (
        expected_nv,
    ):
        raise ValueError(
            "nonlinear_effects shape mismatch: "
            f"expected {(expected_nv,)}, "
            f"received {nonlinear_effects.shape}"
        )

    if selection_matrix.shape != (
        expected_tau,
        expected_nv,
    ):
        raise ValueError(
            "selection_matrix shape mismatch: "
            f"expected {(expected_tau, expected_nv)}, "
            f"received {selection_matrix.shape}"
        )

    if not np.allclose(
        mass_matrix,
        mass_matrix.T,
        atol=1.0e-9,
        rtol=1.0e-9,
    ):
        raise ValueError(
            "mass_matrix must be symmetric"
        )

    selection_gram = (
        selection_matrix
        @ selection_matrix.T
    )

    if not np.allclose(
        selection_gram,
        np.eye(expected_tau),
        atol=1.0e-9,
        rtol=1.0e-9,
    ):
        raise ValueError(
            "selection_matrix rows are not "
            "orthonormal actuator selectors"
        )


def _validate_contact_inputs(
    contact_jacobian: np.ndarray,
    jdot_v: np.ndarray,
) -> int:
    """Validate contact Jacobian and Jdot*v dimensions."""

    expected_nv = GENERALIZED_VELOCITY_DIM

    if contact_jacobian.shape[1] != expected_nv:
        raise ValueError(
            "contact_jacobian column mismatch: "
            f"expected {expected_nv}, "
            f"received {contact_jacobian.shape[1]}"
        )

    contact_dim = int(
        contact_jacobian.shape[0]
    )

    if contact_dim not in (
        0,
        6,
        12,
    ):
        raise ValueError(
            "contact_jacobian row count must be "
            "0, 6, or 12; "
            f"received {contact_dim}"
        )

    if jdot_v.shape != (
        contact_dim,
    ):
        raise ValueError(
            "jdot_v shape mismatch: "
            f"expected {(contact_dim,)}, "
            f"received {jdot_v.shape}"
        )

    return contact_dim


def build_dynamics_constraint(
    mass_matrix,
    nonlinear_effects,
    selection_matrix,
    contact_jacobian,
) -> tuple[np.ndarray, np.ndarray]:
    """
    Build floating-base rigid-body dynamics equality.

    Equation:

        M vdot - S.T tau - Jc.T lambda = -h

    Returns
    -------
    A_dyn:
        Dynamics equality matrix.

    b_dyn:
        Dynamics equality vector.
    """

    mass_matrix = _as_float_matrix(
        mass_matrix,
        name="mass_matrix",
    )

    nonlinear_effects = _as_float_vector(
        nonlinear_effects,
        name="nonlinear_effects",
    )

    selection_matrix = _as_float_matrix(
        selection_matrix,
        name="selection_matrix",
    )

    contact_jacobian = _as_float_matrix(
        contact_jacobian,
        name="contact_jacobian",
    )

    _validate_model_inputs(
        mass_matrix,
        nonlinear_effects,
        selection_matrix,
    )

    if (
        contact_jacobian.shape[1]
        != GENERALIZED_VELOCITY_DIM
    ):
        raise ValueError(
            "contact_jacobian must have "
            f"{GENERALIZED_VELOCITY_DIM} columns"
        )

    contact_dim = int(
        contact_jacobian.shape[0]
    )

    if contact_dim not in (
        0,
        6,
        12,
    ):
        raise ValueError(
            "contact dimension must be "
            "0, 6, or 12"
        )

    dynamics_matrix = np.hstack(
        (
            mass_matrix,
            -selection_matrix.T,
            -contact_jacobian.T,
        )
    )

    dynamics_vector = (
        -nonlinear_effects
    )

    expected_decision_dim = (
        GENERALIZED_VELOCITY_DIM
        + ACTUATED_TORQUE_DIM
        + contact_dim
    )

    expected_shape = (
        GENERALIZED_VELOCITY_DIM,
        expected_decision_dim,
    )

    if dynamics_matrix.shape != expected_shape:
        raise RuntimeError(
            "internal dynamics matrix shape error: "
            f"expected {expected_shape}, "
            f"received {dynamics_matrix.shape}"
        )

    return (
        dynamics_matrix,
        dynamics_vector,
    )


def build_contact_acceleration_constraint(
    contact_jacobian,
    jdot_v,
) -> tuple[np.ndarray, np.ndarray]:
    """
    Build rigid-contact acceleration equality.

    Equation:

        Jc vdot = -Jdot_c v

    Expanded for decision vector

        x = [vdot, tau, lambda]

    as

        [Jc, 0, 0] x = -Jdot_c v
    """

    contact_jacobian = _as_float_matrix(
        contact_jacobian,
        name="contact_jacobian",
    )

    jdot_v = _as_float_vector(
        jdot_v,
        name="jdot_v",
    )

    contact_dim = _validate_contact_inputs(
        contact_jacobian,
        jdot_v,
    )

    decision_dim = (
        GENERALIZED_VELOCITY_DIM
        + ACTUATED_TORQUE_DIM
        + contact_dim
    )

    if contact_dim == 0:
        contact_matrix = np.zeros(
            (
                0,
                decision_dim,
            ),
            dtype=float,
        )

        contact_vector = np.zeros(
            0,
            dtype=float,
        )

        return (
            contact_matrix,
            contact_vector,
        )

    torque_zeros = np.zeros(
        (
            contact_dim,
            ACTUATED_TORQUE_DIM,
        ),
        dtype=float,
    )

    wrench_zeros = np.zeros(
        (
            contact_dim,
            contact_dim,
        ),
        dtype=float,
    )

    contact_matrix = np.hstack(
        (
            contact_jacobian,
            torque_zeros,
            wrench_zeros,
        )
    )

    contact_vector = -jdot_v

    return (
        contact_matrix,
        contact_vector,
    )


def build_equality_constraints(
    mass_matrix,
    nonlinear_effects,
    selection_matrix,
    contact_jacobian,
    jdot_v,
) -> WbcEqualityConstraints:
    """
    Build complete WBC physical equality constraints.

    The returned equality system contains:

      1. floating-base rigid-body dynamics
      2. rigid-contact acceleration constraints

    No inequality constraints, task objectives,
    QP solving, or torque publication occurs here.
    """

    mass_matrix = _as_float_matrix(
        mass_matrix,
        name="mass_matrix",
    )

    nonlinear_effects = _as_float_vector(
        nonlinear_effects,
        name="nonlinear_effects",
    )

    selection_matrix = _as_float_matrix(
        selection_matrix,
        name="selection_matrix",
    )

    contact_jacobian = _as_float_matrix(
        contact_jacobian,
        name="contact_jacobian",
    )

    jdot_v = _as_float_vector(
        jdot_v,
        name="jdot_v",
    )

    _validate_model_inputs(
        mass_matrix,
        nonlinear_effects,
        selection_matrix,
    )

    contact_dim = _validate_contact_inputs(
        contact_jacobian,
        jdot_v,
    )

    dynamics_matrix, dynamics_vector = (
        build_dynamics_constraint(
            mass_matrix,
            nonlinear_effects,
            selection_matrix,
            contact_jacobian,
        )
    )

    contact_matrix, contact_vector = (
        build_contact_acceleration_constraint(
            contact_jacobian,
            jdot_v,
        )
    )

    equality_matrix = np.vstack(
        (
            dynamics_matrix,
            contact_matrix,
        )
    )

    equality_vector = np.concatenate(
        (
            dynamics_vector,
            contact_vector,
        )
    )

    decision_dim = (
        GENERALIZED_VELOCITY_DIM
        + ACTUATED_TORQUE_DIM
        + contact_dim
    )

    expected_equation_count = (
        GENERALIZED_VELOCITY_DIM
        + contact_dim
    )

    expected_equality_shape = (
        expected_equation_count,
        decision_dim,
    )

    if (
        equality_matrix.shape
        != expected_equality_shape
    ):
        raise RuntimeError(
            "internal equality matrix shape error: "
            f"expected {expected_equality_shape}, "
            f"received {equality_matrix.shape}"
        )

    if equality_vector.shape != (
        expected_equation_count,
    ):
        raise RuntimeError(
            "internal equality vector shape error: "
            f"expected {(expected_equation_count,)}, "
            f"received {equality_vector.shape}"
        )

    if not np.all(
        np.isfinite(
            equality_matrix
        )
    ):
        raise RuntimeError(
            "equality_matrix contains "
            "non-finite values"
        )

    if not np.all(
        np.isfinite(
            equality_vector
        )
    ):
        raise RuntimeError(
            "equality_vector contains "
            "non-finite values"
        )

    return WbcEqualityConstraints(
        dynamics_matrix=dynamics_matrix,
        dynamics_vector=dynamics_vector,
        contact_matrix=contact_matrix,
        contact_vector=contact_vector,
        equality_matrix=equality_matrix,
        equality_vector=equality_vector,
        generalized_acceleration_dim=(
            GENERALIZED_VELOCITY_DIM
        ),
        torque_dim=ACTUATED_TORQUE_DIM,
        contact_wrench_dim=contact_dim,
        decision_dim=decision_dim,
    )
