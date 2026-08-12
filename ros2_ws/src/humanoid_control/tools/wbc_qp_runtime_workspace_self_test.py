#!/usr/bin/env python3

"""
Layer 05-05.11 persistent OSQP workspace self-test.

Validates:

- one setup per workspace,
- repeated numerical QP updates,
- repeated solves,
- finite solutions,
- canonical solution slicing,
- FLIGHT / SINGLE / DOUBLE dimensions,
- incompatible contact-mode rejection,
- basic update/solve timing characterization.
"""

from __future__ import annotations

import sys
import time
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

from humanoid_control.wbc_qp_runtime_workspace import (
    WbcQpRuntimeWorkspace,
)


def expect(condition, message):

    if not condition:
        raise AssertionError(message)


def make_selection():

    matrix = np.zeros(
        (23, 31),
        dtype=float,
    )

    for index in range(23):
        matrix[index, 6 + index] = 1.0

    return matrix


def make_contact_jacobian(
    contact_dim,
    scale,
):

    if contact_dim == 0:
        return np.zeros(
            (0, 31),
            dtype=float,
        )

    matrix = np.zeros(
        (contact_dim, 31),
        dtype=float,
    )

    for row in range(contact_dim):

        matrix[row, row] = (
            1.0
            + 0.0001 * scale
        )

        secondary = (
            6 + row
        ) % 31

        matrix[
            row,
            secondary
        ] += (
            0.05
            + 0.00001 * scale
        )

    return matrix


def build_problem(
    contact_dim,
    scale,
):

    M = np.eye(
        31,
        dtype=float,
    )

    M *= (
        1.0
        + 0.0001 * scale
    )

    h = np.zeros(
        31,
        dtype=float,
    )

    S = make_selection()

    J = make_contact_jacobian(
        contact_dim,
        scale,
    )

    jdot_v = np.zeros(
        contact_dim,
        dtype=float,
    )

    equality = (
        build_equality_constraints(
            M,
            h,
            S,
            J,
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
            contact_dim,
            parameters,
        )
    )

    posture = (
        build_posture_objective(
            np.zeros(
                25,
                dtype=float,
            ),
            weight=(
                10.0
                + 0.001 * scale
            ),
            contact_wrench_dim=(
                contact_dim
            ),
        )
    )

    torque = (
        build_torque_regularization(
            weight=0.01,
            contact_wrench_dim=(
                contact_dim
            ),
        )
    )

    objectives = [
        posture,
        torque,
    ]

    if contact_dim > 0:

        objectives.append(
            build_contact_wrench_regularization(
                weight=0.001,
                contact_wrench_dim=(
                    contact_dim
                ),
            )
        )

    objective = combine_objectives(
        objectives,
        regularization=1.0e-8,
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
            contact_dim
        ),
    )


def validate_mode(
    name,
    contact_dim,
    cycles=50,
):

    print()
    print(
        f"--- {name} ---"
    )

    initial_problem = (
        build_problem(
            contact_dim,
            0,
        )
    )

    workspace = (
        WbcQpRuntimeWorkspace(
            initial_problem
        )
    )

    wall_times = []

    final_result = None

    for cycle in range(cycles):

        problem = build_problem(
            contact_dim,
            cycle + 1,
        )

        start = time.perf_counter()

        result = (
            workspace.update_and_solve(
                problem
            )
        )

        elapsed = (
            time.perf_counter()
            - start
        )

        wall_times.append(
            elapsed
        )

        expect(
            result.accepted,
            (
                f"{name}: cycle {cycle} "
                f"failed: {result.status} "
                f"{result.reason}"
            ),
        )

        expect(
            result.actuator_torque
            is not None,
            f"{name}: torque missing",
        )

        expect(
            result.actuator_torque.shape
            == (23,),
            f"{name}: torque shape mismatch",
        )

        expect(
            result.generalized_acceleration.shape
            == (31,),
            f"{name}: acceleration shape mismatch",
        )

        expect(
            result.contact_wrench.shape
            == (contact_dim,),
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

        final_result = result

    wall_times = np.asarray(
        wall_times,
        dtype=float,
    )

    print(
        "decision dimension:     "
        f"{workspace.decision_dim}"
    )

    print(
        "constraint rows:        "
        f"{workspace.constraint_rows}"
    )

    print(
        "setup count:            "
        f"{workspace.setup_count}"
    )

    print(
        "update count:           "
        f"{workspace.update_count}"
    )

    print(
        "solve count:            "
        f"{workspace.solve_count}"
    )

    print(
        "final iterations:       "
        f"{final_result.iteration_count}"
    )

    print(
        "OSQP update time [s]:   "
        f"{final_result.update_time_sec}"
    )

    print(
        "OSQP solve time [s]:    "
        f"{final_result.solve_time_sec}"
    )

    print(
        "wall mean [s]:          "
        f"{np.mean(wall_times):.9f}"
    )

    print(
        "wall p95 [s]:           "
        f"{np.percentile(wall_times,95):.9f}"
    )

    print(
        "wall max [s]:           "
        f"{np.max(wall_times):.9f}"
    )

    expect(
        workspace.setup_count == 1,
        f"{name}: workspace was set up more than once",
    )

    expect(
        workspace.update_count == cycles,
        f"{name}: update count mismatch",
    )

    expect(
        workspace.solve_count == cycles,
        f"{name}: solve count mismatch",
    )

    print(
        "persistent setup:       PASS"
    )

    print(
        "repeated updates:       PASS"
    )

    print(
        "finite solutions:       PASS"
    )


def validate_mode_mismatch():

    print()
    print(
        "--- CONTACT MODE DIMENSION MISMATCH ---"
    )

    single = build_problem(
        6,
        0,
    )

    double = build_problem(
        12,
        0,
    )

    workspace = (
        WbcQpRuntimeWorkspace(
            single
        )
    )

    result = (
        workspace.update_and_solve(
            double
        )
    )

    print(
        "accepted:               "
        f"{result.accepted}"
    )

    print(
        "status:                 "
        f"{result.status}"
    )

    print(
        "torque exposed:         "
        f"{result.actuator_torque}"
    )

    expect(
        not result.accepted,
        "incompatible problem accepted",
    )

    expect(
        result.status
        == "INCOMPATIBLE_PROBLEM",
        "unexpected mismatch status",
    )

    expect(
        result.actuator_torque
        is None,
        "mismatch exposed torque",
    )

    print(
        "fail-closed mismatch:   PASS"
    )


def main():

    print(
        "============================================================"
    )

    print(
        "ASIMOV v1 PERSISTENT WBC OSQP WORKSPACE SELF-TEST"
    )

    print(
        "Layer 05-05.11"
    )

    print(
        "============================================================"
    )

    validate_mode(
        "FLIGHT",
        0,
    )

    validate_mode(
        "SINGLE SUPPORT",
        6,
    )

    validate_mode(
        "DOUBLE SUPPORT",
        12,
    )

    validate_mode_mismatch()

    print()

    print(
        "============================================================"
    )

    print(
        "LAYER 05-05.11 PERSISTENT WORKSPACE SELF-TEST: PASS"
    )

    print(
        "============================================================"
    )

    print(
        "workspace setup per mode:  ONE"
    )

    print(
        "automatic previous-state reuse: ENABLED BY BACKEND"
    )

    print(
        "actuator publication:      NONE"
    )


if __name__ == "__main__":
    main()
