#!/usr/bin/env python3

"""
Layer 05-05.06
ASIMOV v1 WBC dynamics-constraint deterministic self-test.

Validates:

- nv = 31
- actuator torque dimension = 23
- FLIGHT / LEFT / RIGHT / DOUBLE dimensions
- rigid-body dynamics equality
- rigid-contact acceleration equality
- combined A_eq x = b_eq
- S S^T = I_23 contract
- malformed input rejection
- NaN/Inf rejection
- no optimizer or actuator output

This test deliberately uses deterministic numerical model data so that
constraint construction can be validated independently of ROS and Pinocchio.
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np


THIS_FILE = Path(__file__).resolve()
PACKAGE_ROOT = THIS_FILE.parents[1]

if str(PACKAGE_ROOT) not in sys.path:
    sys.path.insert(
        0,
        str(PACKAGE_ROOT),
    )


from humanoid_control.wbc_dynamics_constraints import (  # noqa: E402
    ACTUATED_TORQUE_DIM,
    GENERALIZED_VELOCITY_DIM,
    build_contact_acceleration_constraint,
    build_dynamics_constraint,
    build_equality_constraints,
)


NV = GENERALIZED_VELOCITY_DIM
NTAU = ACTUATED_TORQUE_DIM


def fail(message: str) -> None:
    raise AssertionError(message)


def expect(
    condition: bool,
    message: str,
) -> None:
    if not condition:
        fail(message)


def expect_shape(
    value: np.ndarray,
    expected_shape: tuple[int, ...],
    name: str,
) -> None:
    if value.shape != expected_shape:
        fail(
            f"{name}: expected shape "
            f"{expected_shape}, "
            f"received {value.shape}"
        )


def expect_finite(
    value: np.ndarray,
    name: str,
) -> None:
    if not np.all(
        np.isfinite(value)
    ):
        fail(
            f"{name} contains non-finite values"
        )


def make_selection_matrix() -> np.ndarray:
    """
    Build a deterministic 23 x 31 actuator selector.

    Generalized velocity convention:

        indices 0..5   floating base
        indices 6..30  canonical 25 joints

    Two canonical wrist-yaw states are deliberately unactuated.

    For this mathematical unit test only, select 23 of the
    25 joint generalized velocities.
    """

    selector = np.zeros(
        (
            NTAU,
            NV,
        ),
        dtype=float,
    )

    # Canonical state joint columns start at generalized
    # velocity index 6.
    #
    # Two columns are deliberately omitted to represent
    # the reserved wrist-yaw state joints.
    joint_columns = [
        6,
        7,
        8,
        9,
        10,
        11,
        12,
        13,
        14,
        15,
        16,
        17,
        18,
        19,
        20,
        21,
        # skip generalized column 22
        23,
        24,
        25,
        26,
        # skip generalized column 27
        28,
        29,
        30,
    ]

    expect(
        len(joint_columns) == NTAU,
        "selection column count is not 23",
    )

    for row, column in enumerate(
        joint_columns
    ):
        selector[row, column] = 1.0

    return selector


def make_mass_matrix() -> np.ndarray:
    """
    Create deterministic symmetric positive-definite M.
    """

    diagonal = np.linspace(
        1.0,
        4.0,
        NV,
        dtype=float,
    )

    matrix = np.diag(diagonal)

    # Small symmetric couplings make this less trivial
    # than a pure diagonal identity test while preserving
    # positive definiteness.
    for index in range(NV - 1):
        coupling = 0.0025
        matrix[index, index + 1] = coupling
        matrix[index + 1, index] = coupling

    return matrix


def make_nonlinear_effects() -> np.ndarray:
    return np.linspace(
        -2.5,
        3.5,
        NV,
        dtype=float,
    )


def make_contact_jacobian(
    contact_dim: int,
) -> np.ndarray:
    """
    Deterministic full-row-rank contact Jacobian.
    """

    if contact_dim == 0:
        return np.zeros(
            (
                0,
                NV,
            ),
            dtype=float,
        )

    matrix = np.zeros(
        (
            contact_dim,
            NV,
        ),
        dtype=float,
    )

    for row in range(contact_dim):
        matrix[row, row] = 1.0

        secondary = (
            6 + row
        ) % NV

        matrix[
            row,
            secondary
        ] += 0.1 * (
            row + 1
        )

    return matrix


def make_jdot_v(
    contact_dim: int,
) -> np.ndarray:
    if contact_dim == 0:
        return np.zeros(
            0,
            dtype=float,
        )

    return np.linspace(
        -0.03,
        0.04,
        contact_dim,
        dtype=float,
    )


def expected_decision_dim(
    contact_dim: int,
) -> int:
    return (
        NV
        + NTAU
        + contact_dim
    )


def validate_selection_matrix(
    selection_matrix: np.ndarray,
) -> None:
    print(
        "\n--- Actuator selection matrix ---"
    )

    expect_shape(
        selection_matrix,
        (
            23,
            31,
        ),
        "S",
    )

    gram = (
        selection_matrix
        @ selection_matrix.T
    )

    expect(
        np.allclose(
            gram,
            np.eye(23),
            atol=1.0e-12,
            rtol=1.0e-12,
        ),
        "S*S^T != I23",
    )

    floating_base_columns = (
        selection_matrix[:, 0:6]
    )

    expect(
        np.allclose(
            floating_base_columns,
            0.0,
        ),
        "floating-base DOFs are incorrectly actuated",
    )

    print(
        "S shape:                 "
        f"{selection_matrix.shape}"
    )

    print(
        "S*S^T = I23:             PASS"
    )

    print(
        "floating base unactuated: PASS"
    )


def validate_mass_matrix(
    mass_matrix: np.ndarray,
) -> None:
    print(
        "\n--- Mass matrix ---"
    )

    expect_shape(
        mass_matrix,
        (
            31,
            31,
        ),
        "M",
    )

    expect(
        np.allclose(
            mass_matrix,
            mass_matrix.T,
        ),
        "M is not symmetric",
    )

    eigenvalues = (
        np.linalg.eigvalsh(
            mass_matrix
        )
    )

    expect(
        np.min(eigenvalues) > 0.0,
        "M is not positive definite",
    )

    print(
        "M shape:                 "
        f"{mass_matrix.shape}"
    )

    print(
        "M symmetric:             PASS"
    )

    print(
        "M positive definite:     PASS"
    )

    print(
        "minimum eigenvalue:       "
        f"{np.min(eigenvalues):.9f}"
    )


def validate_mode(
    name: str,
    contact_dim: int,
    mass_matrix: np.ndarray,
    nonlinear_effects: np.ndarray,
    selection_matrix: np.ndarray,
) -> None:
    print(
        f"\n--- {name} ---"
    )

    contact_jacobian = (
        make_contact_jacobian(
            contact_dim
        )
    )

    jdot_v = make_jdot_v(
        contact_dim
    )

    decision_dim = (
        expected_decision_dim(
            contact_dim
        )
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

    constraints = (
        build_equality_constraints(
            mass_matrix,
            nonlinear_effects,
            selection_matrix,
            contact_jacobian,
            jdot_v,
        )
    )

    expect_shape(
        dynamics_matrix,
        (
            31,
            decision_dim,
        ),
        f"{name} A_dyn",
    )

    expect_shape(
        dynamics_vector,
        (
            31,
        ),
        f"{name} b_dyn",
    )

    expect_shape(
        contact_matrix,
        (
            contact_dim,
            decision_dim,
        ),
        f"{name} A_contact",
    )

    expect_shape(
        contact_vector,
        (
            contact_dim,
        ),
        f"{name} b_contact",
    )

    equality_rows = (
        31
        + contact_dim
    )

    expect_shape(
        constraints.equality_matrix,
        (
            equality_rows,
            decision_dim,
        ),
        f"{name} A_eq",
    )

    expect_shape(
        constraints.equality_vector,
        (
            equality_rows,
        ),
        f"{name} b_eq",
    )

    expect(
        constraints.generalized_acceleration_dim
        == 31,
        f"{name}: vdot dimension mismatch",
    )

    expect(
        constraints.torque_dim
        == 23,
        f"{name}: torque dimension mismatch",
    )

    expect(
        constraints.contact_wrench_dim
        == contact_dim,
        f"{name}: lambda dimension mismatch",
    )

    expect(
        constraints.decision_dim
        == decision_dim,
        f"{name}: decision dimension mismatch",
    )

    expect_finite(
        constraints.equality_matrix,
        f"{name} A_eq",
    )

    expect_finite(
        constraints.equality_vector,
        f"{name} b_eq",
    )

    # --------------------------------------------------
    # Verify exact matrix block structure.
    # --------------------------------------------------

    np.testing.assert_allclose(
        dynamics_matrix[:, 0:31],
        mass_matrix,
    )

    np.testing.assert_allclose(
        dynamics_matrix[:, 31:54],
        -selection_matrix.T,
    )

    if contact_dim > 0:
        np.testing.assert_allclose(
            dynamics_matrix[:, 54:],
            -contact_jacobian.T,
        )

    np.testing.assert_allclose(
        dynamics_vector,
        -nonlinear_effects,
    )

    np.testing.assert_allclose(
        contact_matrix[:, 0:31],
        contact_jacobian,
    )

    if contact_dim > 0:
        np.testing.assert_allclose(
            contact_matrix[:, 31:],
            0.0,
        )

    np.testing.assert_allclose(
        contact_vector,
        -jdot_v,
    )

    # --------------------------------------------------
    # Verify stacking.
    # --------------------------------------------------

    np.testing.assert_allclose(
        constraints.equality_matrix[
            0:31,
            :
        ],
        dynamics_matrix,
    )

    np.testing.assert_allclose(
        constraints.equality_vector[
            0:31
        ],
        dynamics_vector,
    )

    if contact_dim > 0:
        np.testing.assert_allclose(
            constraints.equality_matrix[
                31:,
                :
            ],
            contact_matrix,
        )

        np.testing.assert_allclose(
            constraints.equality_vector[
                31:
            ],
            contact_vector,
        )

    print(
        f"contact wrench dimension: {contact_dim}"
    )

    print(
        f"decision dimension:       {decision_dim}"
    )

    print(
        "A_dyn shape:              "
        f"{dynamics_matrix.shape}"
    )

    print(
        "A_contact shape:          "
        f"{contact_matrix.shape}"
    )

    print(
        "A_eq shape:               "
        f"{constraints.equality_matrix.shape}"
    )

    print(
        "matrix block structure:   PASS"
    )

    print(
        "finite values:            PASS"
    )


def expect_value_error(
    description: str,
    callback,
) -> None:
    try:
        callback()
    except ValueError:
        print(
            f"{description}: PASS"
        )
        return

    fail(
        f"{description}: expected ValueError"
    )


def validate_rejection_cases(
    mass_matrix: np.ndarray,
    nonlinear_effects: np.ndarray,
    selection_matrix: np.ndarray,
) -> None:
    print(
        "\n--- Malformed input rejection ---"
    )

    contact_6 = (
        make_contact_jacobian(6)
    )

    jdot_v_6 = (
        make_jdot_v(6)
    )

    expect_value_error(
        "wrong M shape rejected",
        lambda: build_equality_constraints(
            np.eye(30),
            nonlinear_effects,
            selection_matrix,
            contact_6,
            jdot_v_6,
        ),
    )

    expect_value_error(
        "wrong h length rejected",
        lambda: build_equality_constraints(
            mass_matrix,
            np.zeros(30),
            selection_matrix,
            contact_6,
            jdot_v_6,
        ),
    )

    expect_value_error(
        "wrong S shape rejected",
        lambda: build_equality_constraints(
            mass_matrix,
            nonlinear_effects,
            np.zeros(
                (
                    22,
                    31,
                )
            ),
            contact_6,
            jdot_v_6,
        ),
    )

    expect_value_error(
        "invalid contact dimension rejected",
        lambda: build_equality_constraints(
            mass_matrix,
            nonlinear_effects,
            selection_matrix,
            make_contact_jacobian(5),
            make_jdot_v(5),
        ),
    )

    expect_value_error(
        "wrong Jdot*v length rejected",
        lambda: build_equality_constraints(
            mass_matrix,
            nonlinear_effects,
            selection_matrix,
            contact_6,
            np.zeros(5),
        ),
    )

    bad_mass = (
        mass_matrix.copy()
    )

    bad_mass[
        0,
        1
    ] += 0.5

    expect_value_error(
        "non-symmetric M rejected",
        lambda: build_equality_constraints(
            bad_mass,
            nonlinear_effects,
            selection_matrix,
            contact_6,
            jdot_v_6,
        ),
    )

    bad_h = (
        nonlinear_effects.copy()
    )

    bad_h[0] = np.nan

    expect_value_error(
        "NaN rejected",
        lambda: build_equality_constraints(
            mass_matrix,
            bad_h,
            selection_matrix,
            contact_6,
            jdot_v_6,
        ),
    )

    bad_jacobian = (
        contact_6.copy()
    )

    bad_jacobian[
        0,
        0
    ] = np.inf

    expect_value_error(
        "Inf rejected",
        lambda: build_equality_constraints(
            mass_matrix,
            nonlinear_effects,
            selection_matrix,
            bad_jacobian,
            jdot_v_6,
        ),
    )


def main() -> None:
    print(
        "============================================================"
    )

    print(
        "ASIMOV v1 WBC DYNAMICS CONSTRAINT SELF-TEST"
    )

    print(
        "Layer 05-05.06"
    )

    print(
        "============================================================"
    )

    expect(
        NV == 31,
        "generalized velocity dimension must be 31",
    )

    expect(
        NTAU == 23,
        "actuated torque dimension must be 23",
    )

    mass_matrix = make_mass_matrix()

    nonlinear_effects = (
        make_nonlinear_effects()
    )

    selection_matrix = (
        make_selection_matrix()
    )

    validate_mass_matrix(
        mass_matrix
    )

    validate_selection_matrix(
        selection_matrix
    )

    validate_mode(
        "FLIGHT",
        0,
        mass_matrix,
        nonlinear_effects,
        selection_matrix,
    )

    validate_mode(
        "LEFT",
        6,
        mass_matrix,
        nonlinear_effects,
        selection_matrix,
    )

    validate_mode(
        "RIGHT",
        6,
        mass_matrix,
        nonlinear_effects,
        selection_matrix,
    )

    validate_mode(
        "DOUBLE",
        12,
        mass_matrix,
        nonlinear_effects,
        selection_matrix,
    )

    validate_rejection_cases(
        mass_matrix,
        nonlinear_effects,
        selection_matrix,
    )

    print()

    print(
        "============================================================"
    )

    print(
        "LAYER 05-05.06 DYNAMICS CONSTRAINT SELF-TEST: PASS"
    )

    print(
        "============================================================"
    )

    print(
        "nv:                       31"
    )

    print(
        "actuated torque DOF:      23"
    )

    print(
        "FLIGHT decision:          54"
    )

    print(
        "LEFT decision:            60"
    )

    print(
        "RIGHT decision:           60"
    )

    print(
        "DOUBLE decision:          66"
    )

    print(
        "torque publication:       NONE"
    )

    print(
        "QP/HQP solver:            NONE"
    )


if __name__ == "__main__":
    main()
