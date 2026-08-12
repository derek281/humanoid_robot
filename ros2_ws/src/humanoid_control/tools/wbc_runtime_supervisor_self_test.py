#!/usr/bin/env python3

"""
ASIMOV v1 WBC runtime supervisor deterministic self-test.

Layer 05-05.13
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
    WbcRuntimeDryRunResult,
)

from humanoid_control.wbc_runtime_supervisor import (
    WbcRuntimeSupervisor,
    WbcRuntimeSupervisorSettings,
)


def expect(
    condition,
    message,
):

    if not condition:
        raise AssertionError(
            message
        )


def make_selection():

    S = np.zeros(
        (23, 31),
        dtype=float,
    )

    for index in range(23):

        S[
            index,
            6 + index
        ] = 1.0

    return S


def make_contact_jacobian(
    contact_dim,
):

    J = np.zeros(
        (
            contact_dim,
            31,
        ),
        dtype=float,
    )

    for row in range(
        contact_dim
    ):

        J[
            row,
            row
        ] = 1.0

    return J


def make_cycle(
    mode,
    *,
    input_ready=True,
    invalid_reason="",
):

    dimensions = {
        "FLIGHT": 0,
        "LEFT": 6,
        "RIGHT": 6,
        "DOUBLE": 12,
    }

    contact_dim = (
        dimensions.get(
            mode,
            0,
        )
    )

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
            make_selection()
        ),

        contact_jacobian=(
            make_contact_jacobian(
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


def initialize_double(
    supervisor,
):

    first = supervisor.supervise_cycle(
        make_cycle(
            "DOUBLE"
        )
    )

    print(
        "initial cycle 1:",
        first.status,
    )

    expect(
        not first.accepted,
        "first initial sample accepted",
    )

    expect(
        first.status
        == "MODE_INITIALIZATION_PENDING",
        "unexpected initialization status",
    )

    expect(
        first.dry_run_torque
        is None,
        "pending initialization exposed torque",
    )

    second = supervisor.supervise_cycle(
        make_cycle(
            "DOUBLE"
        )
    )

    print(
        "initial cycle 2:",
        second.status,
    )

    print(
        "active mode:",
        second.active_mode,
    )

    expect(
        second.accepted,
        "stable initial DOUBLE not accepted",
    )

    expect(
        second.active_mode
        == "DOUBLE",
        "DOUBLE not activated",
    )

    expect(
        second.dry_run_torque
        is not None,
        "confirmed DOUBLE missing torque",
    )

    print(
        "initial qualification: PASS"
    )


def validate_double_to_left(
    supervisor,
):

    print()
    print(
        "--- DOUBLE -> LEFT ---"
    )

    first = supervisor.supervise_cycle(
        make_cycle(
            "LEFT"
        )
    )

    print(
        "transition cycle 1:",
        first.status,
    )

    print(
        "torque:",
        first.dry_run_torque,
    )

    expect(
        first.status
        == "MODE_TRANSITION_PENDING",
        "transition did not enter pending",
    )

    expect(
        not first.qp_attempted,
        "QP attempted during pending transition",
    )

    expect(
        first.dry_run_torque
        is None,
        "pending transition exposed stale torque",
    )

    second = supervisor.supervise_cycle(
        make_cycle(
            "LEFT"
        )
    )

    print(
        "transition cycle 2:",
        second.status,
    )

    print(
        "active mode:",
        second.active_mode,
    )

    expect(
        second.accepted,
        "confirmed LEFT rejected",
    )

    expect(
        second.active_mode
        == "LEFT",
        "LEFT not activated",
    )

    expect(
        second.dry_run_torque
        is not None,
        "confirmed LEFT missing dry-run torque",
    )

    print(
        "transition debounce: PASS"
    )


def validate_direct_left_to_right(
    supervisor,
):

    print()
    print(
        "--- INVALID LEFT -> RIGHT ---"
    )

    result = supervisor.supervise_cycle(
        make_cycle(
            "RIGHT"
        )
    )

    print(
        "accepted:",
        result.accepted,
    )

    print(
        "status:",
        result.status,
    )

    print(
        "active mode:",
        result.active_mode,
    )

    print(
        "torque:",
        result.dry_run_torque,
    )

    expect(
        not result.accepted,
        "direct LEFT->RIGHT accepted",
    )

    expect(
        result.status
        == "INVALID_TRANSITION",
        "wrong invalid-transition status",
    )

    expect(
        result.active_mode
        == "LEFT",
        "invalid transition changed active mode",
    )

    expect(
        result.dry_run_torque
        is None,
        "invalid transition exposed torque",
    )

    print(
        "direct swap rejection: PASS"
    )


def validate_not_ready():

    print()
    print(
        "--- INPUT NOT READY ---"
    )

    supervisor = (
        WbcRuntimeSupervisor()
    )

    result = supervisor.supervise_cycle(
        make_cycle(
            "DOUBLE",
            input_ready=False,
            invalid_reason=(
                "floating-base state incomplete"
            ),
        )
    )

    print(
        "status:",
        result.status,
    )

    print(
        "failures:",
        result.consecutive_failures,
    )

    print(
        "fault latched:",
        result.fault_latched,
    )

    expect(
        result.status
        == "INPUT_NOT_READY",
        "wrong readiness status",
    )

    expect(
        result.consecutive_failures
        == 0,
        "readiness block incremented fault counter",
    )

    expect(
        not result.fault_latched,
        "startup readiness block latched fault",
    )

    expect(
        result.dry_run_torque
        is None,
        "invalid state exposed torque",
    )

    print(
        "non-latching readiness block: PASS"
    )


class RejectingPipeline:

    def __init__(
        self,
    ):

        self.call_count = 0

    def run_cycle(
        self,
        cycle,
    ):

        self.call_count += 1

        mode = str(
            cycle.contact_mode
        ).strip().upper()

        contact_dim = {
            "FLIGHT": 0,
            "LEFT": 6,
            "RIGHT": 6,
            "DOUBLE": 12,
        }[
            mode
        ]

        return WbcRuntimeDryRunResult(
            input_ready=True,
            qp_attempted=True,
            accepted=False,

            contact_mode=mode,
            contact_wrench_dim=(
                contact_dim
            ),

            decision_dim=(
                54
                + contact_dim
            ),

            status="primal infeasible",
            reason="deterministic test failure",

            generalized_acceleration=None,
            dry_run_torque=None,
            contact_wrench=None,

            solver_iterations=25,

            workspace_setup_count=1,
            workspace_update_count=1,
            workspace_solve_count=1,
        )


def validate_failure_latch():

    print()
    print(
        "--- FAILURE LATCH ---"
    )

    pipeline = (
        RejectingPipeline()
    )

    supervisor = (
        WbcRuntimeSupervisor(
            pipeline=pipeline,
            settings=(
                WbcRuntimeSupervisorSettings(
                    transition_confirmation_cycles=1,
                    fault_latch_failure_count=3,
                )
            ),
        )
    )

    for index in range(3):

        result = (
            supervisor.supervise_cycle(
                make_cycle(
                    "DOUBLE"
                )
            )
        )

        print(
            f"failure cycle {index + 1}:",
            result.status,
            "count=",
            result.consecutive_failures,
        )

        expect(
            not result.accepted,
            "failing pipeline accepted",
        )

        expect(
            result.dry_run_torque
            is None,
            "failing pipeline exposed torque",
        )

    expect(
        supervisor.fault_latched,
        "fault did not latch after threshold",
    )

    calls_before = (
        pipeline.call_count
    )

    blocked = supervisor.supervise_cycle(
        make_cycle(
            "DOUBLE"
        )
    )

    print(
        "post-latch status:",
        blocked.status,
    )

    print(
        "pipeline calls before:",
        calls_before,
    )

    print(
        "pipeline calls after:",
        pipeline.call_count,
    )

    expect(
        blocked.status
        == "FAULT_LATCHED",
        "latched supervisor did not block",
    )

    expect(
        pipeline.call_count
        == calls_before,
        "pipeline executed despite latched fault",
    )

    expect(
        blocked.dry_run_torque
        is None,
        "latched supervisor exposed torque",
    )

    print(
        "failure latch: PASS"
    )

    supervisor.reset_fault()

    print(
        "fault after reset:",
        supervisor.fault_latched,
    )

    print(
        "active mode after reset:",
        supervisor.active_mode,
    )

    expect(
        not supervisor.fault_latched,
        "explicit reset failed",
    )

    expect(
        supervisor.active_mode
        is None,
        "reset retained active contact mode",
    )

    print(
        "explicit reset: PASS"
    )


def main():

    print(
        "============================================================"
    )

    print(
        "ASIMOV v1 WBC RUNTIME SUPERVISOR SELF-TEST"
    )

    print(
        "Layer 05-05.13"
    )

    print(
        "============================================================"
    )

    supervisor = (
        WbcRuntimeSupervisor()
    )

    initialize_double(
        supervisor
    )

    validate_double_to_left(
        supervisor
    )

    validate_direct_left_to_right(
        supervisor
    )

    validate_not_ready()

    validate_failure_latch()

    print()

    print(
        "============================================================"
    )

    print(
        "LAYER 05-05.13 WBC SUPERVISOR SELF-TEST: PASS"
    )

    print(
        "============================================================"
    )

    print(
        "transition confirmation cycles: 2"
    )

    print(
        "fault latch failures:           3"
    )

    print(
        "stale torque reuse:             NONE"
    )

    print(
        "actuator publication:           NONE"
    )


if __name__ == "__main__":

    main()
