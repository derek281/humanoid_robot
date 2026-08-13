#!/usr/bin/env python3

"""
ASIMOV v1 complete WBC runtime dry-run self-test.

Layer 05-05.12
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


from humanoid_control.wbc_inequality_constraints import (
    ContactConstraintParameters,
)

from humanoid_control.wbc_runtime_dry_run import (
    WbcRuntimeCycleInput,
    WbcRuntimeDryRunPipeline,
)


def expect(condition, message):

    if not condition:
        raise AssertionError(message)


def selection_matrix():

    S = np.zeros(
        (23, 31),
        dtype=float,
    )

    for index in range(23):
        S[index, 6 + index] = 1.0

    return S


def contact_jacobian(contact_dim):

    if contact_dim == 0:

        return np.zeros(
            (0, 31),
            dtype=float,
        )

    J = np.zeros(
        (contact_dim, 31),
        dtype=float,
    )

    for row in range(contact_dim):
        J[row, row] = 1.0

    return J


def make_cycle(
    mode,
    *,
    input_ready=True,
    invalid_reason="",
):

    contact_dims = {
        "FLIGHT": 0,
        "LEFT": 6,
        "RIGHT": 6,
        "DOUBLE": 12,
    }

    contact_dim = contact_dims[
        mode
    ]

    return WbcRuntimeCycleInput(
        input_ready=input_ready,
        invalid_reason=invalid_reason,

        contact_mode=mode,

        mass_matrix=np.eye(
            31,
            dtype=float,
        ),

        nonlinear_effects=np.zeros(
            31,
            dtype=float,
        ),

        selection_matrix=(
            selection_matrix()
        ),

        contact_jacobian=(
            contact_jacobian(
                contact_dim
            )
        ),

        contact_jdot_v=np.zeros(
            contact_dim,
            dtype=float,
        ),

        torque_limits=np.ones(
            23,
            dtype=float,
        ) * 40.0,

        contact_parameters=(
            ContactConstraintParameters(
                friction_coefficient=0.6,
                torsional_friction_coefficient=0.02,
                foot_half_length=0.10,
                foot_half_width=0.05,
                minimum_normal_force=0.0,
            )
        ),

        desired_joint_acceleration=np.zeros(
            25,
            dtype=float,
        ),
    )


def validate_not_ready(
    pipeline,
):

    print()
    print("--- INPUT NOT READY ---")

    result = pipeline.run_cycle(
        make_cycle(
            "DOUBLE",
            input_ready=False,
            invalid_reason=(
                "floating-base state incomplete"
            ),
        )
    )

    print(
        "accepted:          ",
        result.accepted,
    )

    print(
        "qp attempted:      ",
        result.qp_attempted,
    )

    print(
        "status:            ",
        result.status,
    )

    print(
        "dry-run torque:    ",
        result.dry_run_torque,
    )

    expect(
        not result.accepted,
        "invalid input was accepted",
    )

    expect(
        not result.qp_attempted,
        "QP ran despite invalid state",
    )

    expect(
        result.dry_run_torque is None,
        "invalid state exposed torque",
    )

    print(
        "fail-closed gate:   PASS"
    )


def validate_mode(
    pipeline,
    mode,
    expected_decision,
    expected_wrench,
):

    print()
    print(
        f"--- {mode} ---"
    )

    result = pipeline.run_cycle(
        make_cycle(mode)
    )

    print(
        "accepted:          ",
        result.accepted,
    )

    print(
        "status:            ",
        result.status,
    )

    print(
        "decision:          ",
        result.decision_dim,
    )

    print(
        "vdot shape:        ",
        result.generalized_acceleration.shape
        if result.generalized_acceleration
        is not None
        else None,
    )

    print(
        "torque shape:      ",
        result.dry_run_torque.shape
        if result.dry_run_torque
        is not None
        else None,
    )

    print(
        "wrench shape:      ",
        result.contact_wrench.shape
        if result.contact_wrench
        is not None
        else None,
    )

    print(
        "workspace setup:   ",
        result.workspace_setup_count,
    )

    print(
        "workspace updates: ",
        result.workspace_update_count,
    )

    print(
        "workspace solves:  ",
        result.workspace_solve_count,
    )

    expect(
        result.accepted,
        (
            f"{mode}: rejected: "
            f"{result.status} "
            f"{result.reason}"
        ),
    )

    expect(
        result.decision_dim
        == expected_decision,
        f"{mode}: decision mismatch",
    )

    expect(
        result.generalized_acceleration.shape
        == (31,),
        f"{mode}: vdot mismatch",
    )

    expect(
        result.dry_run_torque.shape
        == (23,),
        f"{mode}: torque mismatch",
    )

    expect(
        result.contact_wrench.shape
        == (expected_wrench,),
        f"{mode}: wrench mismatch",
    )

    expect(
        np.all(
            np.isfinite(
                result.dry_run_torque
            )
        ),
        f"{mode}: non-finite torque",
    )

    print(
        "runtime dry-run:    PASS"
    )


def validate_left_right_workspace_reuse(
    pipeline,
):

    print()
    print(
        "--- LEFT -> RIGHT WORKSPACE REUSE ---"
    )

    left = pipeline.run_cycle(
        make_cycle("LEFT")
    )

    right = pipeline.run_cycle(
        make_cycle("RIGHT")
    )

    print(
        "LEFT setup count:   ",
        left.workspace_setup_count,
    )

    print(
        "RIGHT setup count:  ",
        right.workspace_setup_count,
    )

    print(
        "RIGHT update count: ",
        right.workspace_update_count,
    )

    expect(
        left.accepted
        and right.accepted,
        "single-support solve failed",
    )

    expect(
        right.workspace_setup_count == 1,
        "6-D workspace was recreated",
    )

    expect(
        right.workspace_update_count
        > left.workspace_update_count,
        "6-D workspace was not reused",
    )

    print(
        "6-D workspace reuse: PASS"
    )


def validate_bad_input(
    pipeline,
):

    print()
    print("--- MALFORMED CYCLE INPUT ---")

    cycle = make_cycle(
        "LEFT"
    )

    malformed = WbcRuntimeCycleInput(
        input_ready=True,
        invalid_reason="",

        contact_mode="LEFT",

        mass_matrix=np.eye(30),

        nonlinear_effects=(
            cycle.nonlinear_effects
        ),

        selection_matrix=(
            cycle.selection_matrix
        ),

        contact_jacobian=(
            cycle.contact_jacobian
        ),

        contact_jdot_v=(
            cycle.contact_jdot_v
        ),

        torque_limits=(
            cycle.torque_limits
        ),

        contact_parameters=(
            cycle.contact_parameters
        ),

        desired_joint_acceleration=(
            cycle.desired_joint_acceleration
        ),
    )

    result = pipeline.run_cycle(
        malformed
    )

    print(
        "accepted:          ",
        result.accepted,
    )

    print(
        "status:            ",
        result.status,
    )

    print(
        "torque exposed:    ",
        result.dry_run_torque,
    )

    expect(
        not result.accepted,
        "malformed cycle accepted",
    )

    expect(
        result.dry_run_torque is None,
        "malformed cycle exposed torque",
    )

    print(
        "malformed rejection: PASS"
    )


def main():

    print(
        "============================================================"
    )

    print(
        "ASIMOV v1 COMPLETE WBC RUNTIME DRY-RUN SELF-TEST"
    )

    print(
        "Layer 05-05.12"
    )

    print(
        "============================================================"
    )

    pipeline = (
        WbcRuntimeDryRunPipeline()
    )

    validate_not_ready(
        pipeline
    )

    validate_mode(
        pipeline,
        "FLIGHT",
        54,
        0,
    )

    validate_mode(
        pipeline,
        "LEFT",
        60,
        6,
    )

    validate_mode(
        pipeline,
        "RIGHT",
        60,
        6,
    )

    validate_mode(
        pipeline,
        "DOUBLE",
        66,
        12,
    )

    validate_left_right_workspace_reuse(
        pipeline
    )

    validate_bad_input(
        pipeline
    )

    print()

    print(
        "workspace dimensions:",
        pipeline.workspace_dimensions,
    )

    expect(
        pipeline.workspace_dimensions
        == (0, 6, 12),
        "expected three runtime workspace dimensions",
    )

    print(
        "============================================================"
    )

    print(
        "LAYER 05-05.12 COMPLETE RUNTIME DRY-RUN: PASS"
    )

    print(
        "============================================================"
    )

    print(
        "computed torque:       DRY-RUN ONLY"
    )

    print(
        "actuator publication:  NONE"
    )

    print(
        "Layer-04 command path: NOT CONNECTED"
    )


if __name__ == "__main__":
    main()
