#!/usr/bin/env python3

"""
ASIMOV v1 Layer 05-05 final WBC timing characterization.

This is a deterministic synthetic mathematical benchmark.

It measures:

    validated WBC dry-run problem construction
        +
    persistent OSQP update
        +
    OSQP solve
        +
    solution validation

It does NOT claim complete live robot 250-Hz qualification because
ROS transport, live Pinocchio state construction, scheduling jitter,
and the production floating-base estimator are outside this synthetic
benchmark.
"""

from __future__ import annotations

import statistics
import sys
import time
from pathlib import Path

import numpy as np


THIS_FILE = Path(__file__).resolve()
PACKAGE_ROOT = THIS_FILE.parents[1]

if str(PACKAGE_ROOT) not in sys.path:
    sys.path.insert(0, str(PACKAGE_ROOT))


from humanoid_control.wbc_inequality_constraints import (
    ContactConstraintParameters,
)

from humanoid_control.wbc_runtime_dry_run import (
    WbcRuntimeCycleInput,
    WbcRuntimeDryRunPipeline,
)


CONTROL_RATE_HZ = 250.0
CONTROL_PERIOD_SEC = 1.0 / CONTROL_RATE_HZ

WARMUP_CYCLES = 10
MEASURED_CYCLES = 200


def expect(condition, message):
    if not condition:
        raise AssertionError(message)


def make_selection_matrix():

    matrix = np.zeros(
        (23, 31),
        dtype=float,
    )

    for index in range(23):
        matrix[index, 6 + index] = 1.0

    return matrix


def make_contact_jacobian(contact_dim):

    matrix = np.zeros(
        (contact_dim, 31),
        dtype=float,
    )

    for row in range(contact_dim):
        matrix[row, row] = 1.0

    return matrix


def make_cycle(mode):

    dimensions = {
        "FLIGHT": 0,
        "LEFT": 6,
        "RIGHT": 6,
        "DOUBLE": 12,
    }

    contact_dim = dimensions[mode]

    return WbcRuntimeCycleInput(
        input_ready=True,
        invalid_reason="",

        contact_mode=mode,

        mass_matrix=np.eye(
            31,
            dtype=float,
        ),

        nonlinear_effects=np.zeros(
            31,
            dtype=float,
        ),

        selection_matrix=make_selection_matrix(),

        contact_jacobian=make_contact_jacobian(
            contact_dim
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


def percentile(values, percentage):

    ordered = sorted(values)

    index = int(
        round(
            (len(ordered) - 1)
            * percentage
        )
    )

    return ordered[index]


def benchmark_mode(
    pipeline,
    mode,
):

    cycle = make_cycle(mode)

    for _ in range(WARMUP_CYCLES):

        result = pipeline.run_cycle(cycle)

        expect(
            result.accepted,
            f"{mode}: warm-up solve rejected: "
            f"{result.status} {result.reason}",
        )

    samples = []

    final_result = None

    for _ in range(MEASURED_CYCLES):

        start = time.perf_counter()

        result = pipeline.run_cycle(cycle)

        elapsed = (
            time.perf_counter()
            - start
        )

        expect(
            result.accepted,
            f"{mode}: measured solve rejected: "
            f"{result.status} {result.reason}",
        )

        expect(
            result.dry_run_torque is not None,
            f"{mode}: accepted solve has no torque",
        )

        expect(
            result.dry_run_torque.shape == (23,),
            f"{mode}: torque dimension invalid",
        )

        expect(
            np.all(
                np.isfinite(
                    result.dry_run_torque
                )
            ),
            f"{mode}: torque is non-finite",
        )

        samples.append(elapsed)

        final_result = result

    mean_sec = statistics.mean(samples)
    p95_sec = percentile(samples, 0.95)
    max_sec = max(samples)

    print()
    print(f"--- {mode} ---")
    print(
        f"samples:              "
        f"{MEASURED_CYCLES}"
    )
    print(
        f"decision dimension:   "
        f"{final_result.decision_dim}"
    )
    print(
        f"workspace setup:      "
        f"{final_result.workspace_setup_count}"
    )
    print(
        f"workspace updates:    "
        f"{final_result.workspace_update_count}"
    )
    print(
        f"workspace solves:     "
        f"{final_result.workspace_solve_count}"
    )
    print(
        f"mean [ms]:            "
        f"{mean_sec * 1000.0:.6f}"
    )
    print(
        f"p95 [ms]:             "
        f"{p95_sec * 1000.0:.6f}"
    )
    print(
        f"max [ms]:             "
        f"{max_sec * 1000.0:.6f}"
    )

    if p95_sec <= CONTROL_PERIOD_SEC:

        print(
            "p95 versus 4-ms period: BELOW"
        )

    else:

        print(
            "p95 versus 4-ms period: ABOVE"
        )

    return (
        mean_sec,
        p95_sec,
        max_sec,
    )


def validate_fail_closed(
    pipeline,
):

    print()
    print("--- INVALID INPUT FAIL-CLOSED ---")

    valid = make_cycle("DOUBLE")

    invalid = WbcRuntimeCycleInput(
        input_ready=False,
        invalid_reason=(
            "deterministic incomplete-state test"
        ),

        contact_mode="DOUBLE",

        mass_matrix=valid.mass_matrix,
        nonlinear_effects=(
            valid.nonlinear_effects
        ),
        selection_matrix=(
            valid.selection_matrix
        ),
        contact_jacobian=(
            valid.contact_jacobian
        ),
        contact_jdot_v=(
            valid.contact_jdot_v
        ),
        torque_limits=(
            valid.torque_limits
        ),
        contact_parameters=(
            valid.contact_parameters
        ),
        desired_joint_acceleration=(
            valid.desired_joint_acceleration
        ),
    )

    result = pipeline.run_cycle(
        invalid
    )

    print(
        "accepted:             ",
        result.accepted,
    )
    print(
        "QP attempted:         ",
        result.qp_attempted,
    )
    print(
        "status:               ",
        result.status,
    )
    print(
        "torque exposed:       ",
        result.dry_run_torque,
    )

    expect(
        not result.accepted,
        "invalid input accepted",
    )

    expect(
        not result.qp_attempted,
        "invalid input reached QP",
    )

    expect(
        result.dry_run_torque is None,
        "invalid input exposed torque",
    )

    print(
        "fail-closed behavior: PASS"
    )


def main():

    print(
        "============================================================"
    )
    print(
        "ASIMOV v1 LAYER 05-05 FINAL WBC TIMING AUDIT"
    )
    print(
        "============================================================"
    )

    print(
        f"nominal controller rate: "
        f"{CONTROL_RATE_HZ:.1f} Hz"
    )

    print(
        f"nominal period:          "
        f"{CONTROL_PERIOD_SEC * 1000.0:.3f} ms"
    )

    print(
        "qualification scope:    "
        "SYNTHETIC MATHEMATICAL PIPELINE"
    )

    pipeline = WbcRuntimeDryRunPipeline()

    results = {}

    for mode in (
        "FLIGHT",
        "LEFT",
        "RIGHT",
        "DOUBLE",
    ):

        results[mode] = benchmark_mode(
            pipeline,
            mode,
        )

    validate_fail_closed(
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
        "runtime workspace set invalid",
    )

    print()
    print(
        "============================================================"
    )
    print(
        "LAYER 05-05.15 TIMING CHARACTERIZATION: PASS"
    )
    print(
        "============================================================"
    )

    print(
        "250-Hz mathematical benchmark: CHARACTERIZED"
    )

    print(
        "250-Hz complete live robot WBC: NOT YET QUALIFIED"
    )

    print(
        "invalid-state torque exposure: NONE"
    )

    print(
        "actuator publication by audit: NONE"
    )


if __name__ == "__main__":
    main()
