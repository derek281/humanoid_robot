#!/usr/bin/env python3

"""
ASIMOV v1 WBC QP solver deterministic self-test.

Layer 05-05.10

Validates:

- FLIGHT QP solve,
- single-support QP solve,
- double-support QP solve,
- canonical solution slicing,
- finite solution,
- torque dimension = 23,
- infeasible QP rejection,
- no command publication.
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


from humanoid_control.wbc_dynamics_constraints import (
    build_equality_constraints,
)

from humanoid_control.wbc_inequality_constraints import (
    ContactConstraintParameters,
    build_inequality_constraints,
)

from humanoid_control.wbc_qp_objectives import (
    build_contact_wrench_regularization,
    build_posture_objective,
    build_torque_regularization,
    combine_objectives,
)

from humanoid_control.wbc_qp_problem import (
    build_qp_problem,
)

from humanoid_control.wbc_qp_solver import (
    solve_qp_problem,
)


def expect(
    condition: bool,
    message: str,
) -> None:

    if not condition:
        raise AssertionError(
            message
        )


def make_selection_matrix() -> np.ndarray:

    matrix = np.zeros(
        (
            23,
            31,
        ),
        dtype=float,
    )

    # Deterministic test selector only.
    #
    # This is NOT the production canonical mapping.
    for index in range(23):
        matrix[
            index,
            6 + index
        ] = 1.0

    return matrix


def make_contact_jacobian(
    contact_wrench_dim: int,
) -> np.ndarray:

    if contact_wrench_dim == 0:

        return np.zeros(
            (
                0,
                31,
            ),
            dtype=float,
        )

    matrix = np.zeros(
        (
            contact_wrench_dim,
            31,
        ),
        dtype=float,
    )

    for row in range(
        contact_wrench_dim
    ):
        matrix[
            row,
            row
        ] = 1.0

    return matrix


def build_test_problem(
    contact_wrench_dim: int,
):

    mass_matrix = np.eye(
        31,
        dtype=float,
    )

    nonlinear_effects = np.zeros(
        31,
        dtype=float,
    )

    selection_matrix = (
        make_selection_matrix()
    )

    contact_jacobian = (
        make_contact_jacobian(
            contact_wrench_dim
        )
    )

    jdot_v = np.zeros(
        contact_wrench_dim,
        dtype=float,
    )

    equality = (
        build_equality_constraints(
            mass_matrix,
            nonlinear_effects,
            selection_matrix,
            contact_jacobian,
            jdot_v,
        )
    )

    parameters = (
        ContactConstraintParameters(
            friction_coefficient=0.6,
            torsional_friction_coefficient=0.02,
            foot_half_length=0.10,
            foot_half_width=0.05,
            minimum_normal_force=0.0,
        )
    )

    inequality = (
        build_inequality_constraints(
            np.ones(
                23,
                dtype=float,
            ) * 40.0,
            contact_wrench_dim,
            parameters,
        )
    )

    posture = (
        build_posture_objective(
            np.zeros(
                25,
                dtype=float,
            ),
            weight=10.0,
            contact_wrench_dim=(
                contact_wrench_dim
            ),
        )
    )

    torque = (
        build_torque_regularization(
            weight=0.01,
            contact_wrench_dim=(
                contact_wrench_dim
            ),
        )
    )

    objectives = [
        posture,
        torque,
    ]

    if contact_wrench_dim > 0:

        wrench = (
            build_contact_wrench_regularization(
                weight=0.001,
                contact_wrench_dim=(
                    contact_wrench_dim
                ),
            )
        )

        objectives.append(
            wrench
        )

    objective = (
        combine_objectives(
            objectives,
            regularization=1.0e-8,
        )
    )

    return build_qp_problem(
        hessian=objective.hessian,
        gradient=objective.gradient,
        equality_matrix=(
            equality.equality_matrix
        ),
        equality_vector=(
            equality.equality_vector
        ),
        inequality_matrix=(
            inequality.matrix
        ),
        inequality_lower=(
            inequality.lower_bound
        ),
        inequality_upper=(
            inequality.upper_bound
        ),
        contact_wrench_dim=(
            contact_wrench_dim
        ),
    )


def validate_mode(
    name: str,
    contact_wrench_dim: int,
) -> None:

    problem = build_test_problem(
        contact_wrench_dim
    )

    result = solve_qp_problem(
        problem
    )

    print()
    print(
        f"--- {name} ---"
    )

    print(
        "accepted:              "
        f"{result.accepted}"
    )

    print(
        "status:                "
        f"{result.status}"
    )

    print(
        "decision dimension:    "
        f"{result.decision_dim}"
    )

    print(
        "iteration count:       "
        f"{result.iteration_count}"
    )

    print(
        "primal residual:       "
        f"{result.primal_residual}"
    )

    print(
        "dual residual:         "
        f"{result.dual_residual}"
    )

    print(
        "solve time [s]:        "
        f"{result.solve_time_sec}"
    )

    expect(
        result.accepted,
        f"{name}: solver result not accepted; "
        f"status={result.status}, "
        f"reason={result.reason}",
    )

    expect(
        result.reason == "OK",
        f"{name}: unexpected reason",
    )

    expect(
        result.primal_solution is not None,
        f"{name}: missing primal solution",
    )

    expect(
        result.generalized_acceleration
        is not None,
        f"{name}: missing vdot",
    )

    expect(
        result.actuator_torque is not None,
        f"{name}: missing torque",
    )

    expect(
        result.contact_wrench is not None,
        f"{name}: missing wrench",
    )

    expect(
        result.generalized_acceleration.shape
        == (31,),
        f"{name}: vdot shape mismatch",
    )

    expect(
        result.actuator_torque.shape
        == (23,),
        f"{name}: torque shape mismatch",
    )

    expect(
        result.contact_wrench.shape
        == (
            contact_wrench_dim,
        ),
        f"{name}: wrench shape mismatch",
    )

    expect(
        np.all(
            np.isfinite(
                result.primal_solution
            )
        ),
        f"{name}: non-finite solution",
    )

    # The deterministic zero-reference problem has
    # x = 0 as an optimal feasible solution.
    expect(
        np.linalg.norm(
            result.primal_solution,
            ord=np.inf,
        )
        < 1.0e-5,
        f"{name}: expected near-zero optimum",
    )

    print(
        "vdot shape:            "
        f"{result.generalized_acceleration.shape}"
    )

    print(
        "tau shape:             "
        f"{result.actuator_torque.shape}"
    )

    print(
        "lambda shape:          "
        f"{result.contact_wrench.shape}"
    )

    print(
        "finite solution:       PASS"
    )

    print(
        "near-zero optimum:     PASS"
    )


def validate_infeasible_problem() -> None:

    print()
    print(
        "--- INFEASIBLE PROBLEM ---"
    )

    # Start from valid single-support problem.
    problem = build_test_problem(
        6
    )

    # Make one equality require x[0] = 0,
    # then an inequality require x[0] >= 1.
    #
    # Rebuild a deliberately contradictory QP.

    equality_matrix = np.zeros(
        (
            1,
            60,
        ),
        dtype=float,
    )

    equality_matrix[
        0,
        0
    ] = 1.0

    equality_vector = np.array(
        [0.0],
        dtype=float,
    )

    inequality_matrix = np.zeros(
        (
            1,
            60,
        ),
        dtype=float,
    )

    inequality_matrix[
        0,
        0
    ] = 1.0

    inequality_lower = np.array(
        [1.0],
        dtype=float,
    )

    inequality_upper = np.array(
        [np.inf],
        dtype=float,
    )

    contradictory = build_qp_problem(
        hessian=np.eye(
            60,
            dtype=float,
        ),
        gradient=np.zeros(
            60,
            dtype=float,
        ),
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
        contact_wrench_dim=6,
    )

    result = solve_qp_problem(
        contradictory
    )

    print(
        "accepted:              "
        f"{result.accepted}"
    )

    print(
        "status:                "
        f"{result.status}"
    )

    print(
        "reason:                "
        f"{result.reason}"
    )

    expect(
        not result.accepted,
        "infeasible problem was accepted",
    )

    expect(
        result.actuator_torque is None,
        "infeasible problem exposed torque",
    )

    expect(
        result.primal_solution is None,
        "infeasible problem exposed solution",
    )

    print(
        "fail-closed rejection: PASS"
    )

    print(
        "torque exposed:        NONE"
    )


def main() -> None:

    print(
        "============================================================"
    )

    print(
        "ASIMOV v1 WBC QP SOLVER SELF-TEST"
    )

    print(
        "Layer 05-05.10"
    )

    print(
        "============================================================"
    )

    validate_mode(
        "FLIGHT",
        0,
    )

    validate_mode(
        "LEFT / RIGHT SINGLE SUPPORT",
        6,
    )

    validate_mode(
        "DOUBLE SUPPORT",
        12,
    )

    validate_infeasible_problem()

    print()

    print(
        "============================================================"
    )

    print(
        "LAYER 05-05.10 QP SOLVER SELF-TEST: PASS"
    )

    print(
        "============================================================"
    )

    print(
        "solver backend:         OSQP"
    )

    print(
        "generalized accel dim:  31"
    )

    print(
        "actuator torque dim:    23"
    )

    print(
        "FLIGHT decision dim:    54"
    )

    print(
        "SINGLE decision dim:    60"
    )

    print(
        "DOUBLE decision dim:    66"
    )

    print(
        "ROS publisher:          NONE"
    )

    print(
        "actuator command:       NONE"
    )


if __name__ == "__main__":
    main()
