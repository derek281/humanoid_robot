#!/usr/bin/env python3

"""
Humanoid WBC position-reference integrator self-test.

Layer 05-05.09.

All numeric limits in this test are SYNTHETIC TEST VALUES.
They are NOT qualified ENCOS production limits.
"""

from pathlib import Path

import numpy as np
import yaml

from humanoid_control.wbc_position_reference_integrator import (
    WbcPositionReferenceIntegrator,
    make_joint_reference_limits,
)


WORKSPACE = Path(
    __file__
).resolve().parents[3]

CONTRACT_PATH = (
    WORKSPACE
    / "src"
    / "humanoid_control"
    / "config"
    / "humanoid_v1_wbc_position_reference_integration_contract.yaml"
)


N = 23


def expect(
    condition,
    message,
):

    if not condition:
        raise AssertionError(
            message
        )


def expect_raises(
    function,
    message,
):

    try:
        function()

    except (
        ValueError,
        RuntimeError,
        TypeError,
    ):
        return

    raise AssertionError(
        message
    )


def synthetic_limits():

    # TEST VALUES ONLY.
    return make_joint_reference_limits(
        position_lower=np.full(
            N,
            -1.0,
        ),
        position_upper=np.full(
            N,
            +1.0,
        ),
        velocity_max=np.full(
            N,
            2.0,
        ),
        acceleration_max=np.full(
            N,
            4.0,
        ),
    )


def main():

    print(
        "============================================================"
    )
    print(
        "HUMANOID WBC POSITION-REFERENCE INTEGRATOR SELF-TEST"
    )
    print(
        "Layer 05-05.09"
    )
    print(
        "============================================================"
    )

    print(
        "NOTE: all numeric limits below are synthetic test values."
    )


    contract = yaml.safe_load(
        CONTRACT_PATH.read_text(
            encoding="utf-8"
        )
    )[
        "humanoid_wbc_position_reference_integration_contract"
    ]


    # --------------------------------------------------------
    # Limit validation.
    # --------------------------------------------------------

    limits = synthetic_limits()

    expect(
        limits.position_lower.shape
        == (
            N,
        ),
        "position lower-limit shape wrong",
    )

    expect(
        limits.velocity_max.shape
        == (
            N,
        ),
        "velocity-limit shape wrong",
    )

    print(
        "PASS: 23-joint generic limit container"
    )


    expect_raises(
        lambda:
            make_joint_reference_limits(
                position_lower=np.zeros(
                    N
                ),
                position_upper=np.zeros(
                    N
                ),
                velocity_max=np.ones(
                    N
                ),
                acceleration_max=np.ones(
                    N
                ),
            ),
        "equal lower/upper limits accepted",
    )

    expect_raises(
        lambda:
            make_joint_reference_limits(
                position_lower=np.full(
                    N,
                    -1.0,
                ),
                position_upper=np.full(
                    N,
                    +1.0,
                ),
                velocity_max=np.zeros(
                    N
                ),
                acceleration_max=np.ones(
                    N
                ),
            ),
        "zero velocity limit accepted",
    )

    print(
        "PASS: malformed limits rejected"
    )


    # --------------------------------------------------------
    # Initialization.
    # --------------------------------------------------------

    integrator = WbcPositionReferenceIntegrator(
        limits=limits,

        # SYNTHETIC TEST dt ceiling only.
        maximum_dt_sec=0.02,
    )

    expect(
        not integrator.initialized,
        "integrator unexpectedly initialized",
    )

    initial_position = np.linspace(
        -0.2,
        +0.2,
        N,
    )

    initial_velocity = np.zeros(
        N
    )

    reference = integrator.reset(
        position=initial_position,
        velocity=initial_velocity,
    )

    expect(
        integrator.initialized,
        "reset failed to initialize",
    )

    expect(
        np.array_equal(
            reference.position,
            initial_position,
        ),
        "initial position not preserved",
    )

    expect(
        np.array_equal(
            reference.velocity,
            initial_velocity,
        ),
        "initial velocity not preserved",
    )

    print(
        "PASS: initialization from measured q/qdot"
    )


    # --------------------------------------------------------
    # Constant-acceleration integration.
    #
    # Starting from v=0:
    #
    # a = 1 rad/s^2
    # dt = 0.01
    #
    # v1 = 0.01
    # q increment = 0.5*(0 + 0.01)*0.01
    #             = 0.00005 rad
    # --------------------------------------------------------

    q_before = integrator.snapshot().position.copy()

    result = integrator.advance(
        desired_acceleration=np.ones(
            N
        ),
        dt_sec=0.01,
        accepted_solution=True,
    )

    expect(
        np.allclose(
            result.reference.velocity,
            0.01,
        ),
        "velocity integration incorrect",
    )

    expect(
        np.allclose(
            result.reference.position,
            q_before
            +
            0.00005,
        ),
        "trapezoidal position integration incorrect",
    )

    expect(
        np.allclose(
            result.reference.acceleration,
            1.0,
        ),
        "realized acceleration incorrect",
    )

    expect(
        not result.held,
        "valid cycle unexpectedly held",
    )

    print(
        "PASS: qddot -> qdot -> q integration"
    )

    print(
        "PASS: trapezoidal position integration"
    )


    # --------------------------------------------------------
    # Acceleration clipping.
    # --------------------------------------------------------

    integrator.reset(
        position=np.zeros(
            N
        ),
        velocity=np.zeros(
            N
        ),
    )

    result = integrator.advance(
        desired_acceleration=np.full(
            N,
            100.0,
        ),
        dt_sec=0.01,
        accepted_solution=True,
    )

    expect(
        result.acceleration_limited,
        "acceleration saturation not reported",
    )

    expect(
        np.allclose(
            result.reference.acceleration,
            4.0,
        ),
        "acceleration limit not applied",
    )

    print(
        "PASS: acceleration limiting"
    )


    # --------------------------------------------------------
    # Velocity clipping.
    # --------------------------------------------------------

    integrator.reset(
        position=np.zeros(
            N
        ),
        velocity=np.full(
            N,
            1.99,
        ),
    )

    result = integrator.advance(
        desired_acceleration=np.full(
            N,
            4.0,
        ),
        dt_sec=0.01,
        accepted_solution=True,
    )

    expect(
        result.velocity_limited,
        "velocity saturation not reported",
    )

    expect(
        np.all(
            result.reference.velocity
            <= 2.0
            + 1.0e-12
        ),
        "velocity limit violated",
    )

    print(
        "PASS: velocity limiting"
    )


    # --------------------------------------------------------
    # Position boundary + outward velocity cancellation.
    # --------------------------------------------------------

    integrator.reset(
        position=np.full(
            N,
            0.999,
        ),
        velocity=np.full(
            N,
            1.0,
        ),
    )

    result = integrator.advance(
        desired_acceleration=np.zeros(
            N
        ),
        dt_sec=0.01,
        accepted_solution=True,
    )

    expect(
        result.position_limited,
        "position saturation not reported",
    )

    expect(
        np.allclose(
            result.reference.position,
            1.0,
        ),
        "upper position limit not enforced",
    )

    expect(
        np.allclose(
            result.reference.velocity,
            0.0,
        ),
        "outward velocity not cancelled "
        "at upper limit",
    )

    print(
        "PASS: position limiting"
    )

    print(
        "PASS: position-limit velocity windup prevented"
    )


    # --------------------------------------------------------
    # Rejected WBC solution = hold.
    # --------------------------------------------------------

    integrator.reset(
        position=np.full(
            N,
            0.25,
        ),
        velocity=np.full(
            N,
            0.5,
        ),
    )

    held = integrator.advance(
        desired_acceleration=np.full(
            N,
            3.0,
        ),
        dt_sec=0.01,
        accepted_solution=False,
    )

    expect(
        held.held,
        "rejected WBC solution did not hold",
    )

    expect(
        held.status
        == "WBC_SOLUTION_REJECTED",
        "unexpected hold status",
    )

    expect(
        np.allclose(
            held.reference.position,
            0.25,
        ),
        "hold changed position",
    )

    expect(
        np.allclose(
            held.reference.velocity,
            0.0,
        ),
        "hold failed to cancel velocity",
    )

    expect(
        np.allclose(
            held.reference.acceleration,
            0.0,
        ),
        "hold failed to cancel acceleration",
    )

    print(
        "PASS: rejected WBC result fails closed to hold"
    )


    # --------------------------------------------------------
    # Invalid cycle input must cancel stale motion.
    # --------------------------------------------------------

    integrator.reset(
        position=np.zeros(
            N
        ),
        velocity=np.full(
            N,
            0.5,
        ),
    )

    bad_acceleration = np.zeros(
        N
    )

    bad_acceleration[
        3
    ] = np.nan

    expect_raises(
        lambda:
            integrator.advance(
                desired_acceleration=bad_acceleration,
                dt_sec=0.01,
                accepted_solution=True,
            ),
        "NaN acceleration accepted",
    )

    after_error = integrator.snapshot()

    expect(
        np.allclose(
            after_error.velocity,
            0.0,
        ),
        "malformed cycle left stale velocity active",
    )

    expect(
        np.allclose(
            after_error.acceleration,
            0.0,
        ),
        "malformed cycle left stale acceleration active",
    )

    print(
        "PASS: malformed cycle fails closed"
    )

    print(
        "PASS: stale nonzero motion is not reused"
    )


    # --------------------------------------------------------
    # Invalid dt must also hold.
    # --------------------------------------------------------

    integrator.reset(
        position=np.zeros(
            N
        ),
        velocity=np.full(
            N,
            0.5,
        ),
    )

    expect_raises(
        lambda:
            integrator.advance(
                desired_acceleration=np.zeros(
                    N
                ),
                dt_sec=0.03,
                accepted_solution=True,
            ),
        "oversized dt accepted",
    )

    after_bad_dt = integrator.snapshot()

    expect(
        np.allclose(
            after_bad_dt.velocity,
            0.0,
        ),
        "invalid dt did not fail closed",
    )

    print(
        "PASS: invalid/oversized dt rejected fail closed"
    )


    # --------------------------------------------------------
    # Invalid initialization.
    # --------------------------------------------------------

    fresh = WbcPositionReferenceIntegrator(
        limits=limits,
        maximum_dt_sec=0.02,
    )

    expect_raises(
        lambda:
            fresh.advance(
                desired_acceleration=np.zeros(
                    N
                ),
                dt_sec=0.01,
                accepted_solution=True,
            ),
        "advance permitted before initialization",
    )

    expect_raises(
        lambda:
            fresh.reset(
                position=np.full(
                    N,
                    2.0,
                ),
                velocity=np.zeros(
                    N
                ),
            ),
        "out-of-range initial position accepted",
    )

    print(
        "PASS: invalid initialization rejected"
    )


    # --------------------------------------------------------
    # Contract / authority checks.
    # --------------------------------------------------------

    expect(
        contract[
            "limiting"
        ][
            "velocity"
        ][
            "production_encos_limits_qualified"
        ]
        is False,
        "unqualified ENCOS velocity limits "
        "treated as qualified",
    )

    expect(
        contract[
            "limiting"
        ][
            "acceleration"
        ][
            "production_encos_limits_qualified"
        ]
        is False,
        "unqualified ENCOS acceleration limits "
        "treated as qualified",
    )

    expect(
        contract[
            "runtime"
        ][
            "production_runtime_enabled"
        ]
        is False,
        "production runtime enabled prematurely",
    )

    authority = contract[
        "control_authority"
    ]

    expect(
        authority[
            "direct_ros2_control_claim"
        ]
        is False,
        "integrator cannot claim ros2_control",
    )

    expect(
        authority[
            "direct_follow_joint_trajectory_goal"
        ]
        is False,
        "integrator cannot send trajectory goals",
    )

    expect(
        authority[
            "direct_effort_command"
        ]
        is False,
        "integrator cannot command effort",
    )

    print(
        "PASS: ENCOS production dynamic limits remain unqualified"
    )

    print(
        "PASS: production runtime remains disabled"
    )

    print(
        "PASS: no actuator/control authority"
    )


    print()
    print(
        "============================================================"
    )
    print(
        "LAYER 05-05.09 POSITION-REFERENCE INTEGRATOR: PASS"
    )
    print(
        "============================================================"
    )

    print(
        "command joints:                 23"
    )

    print(
        "qddot limiting:                PASS"
    )

    print(
        "qdot integration/limiting:     PASS"
    )

    print(
        "q integration/limiting:        PASS"
    )

    print(
        "invalid WBC hold:              PASS"
    )

    print(
        "stale nonzero reuse:           NONE"
    )

    print(
        "physical ENCOS limits:         PENDING"
    )

    print(
        "actuator publication:          NONE"
    )

    return 0


if __name__ == "__main__":
    raise SystemExit(
        main()
    )
