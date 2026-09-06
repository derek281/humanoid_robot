#!/usr/bin/env python3

"""
Layer 05-05.06 WBC inequality-constraint self-test.

Validates:
- 23 internal torque bounds;
- normal-force lower bound;
- linearized Coulomb friction pyramid;
- CoP / support-moment limits;
- torsional moment limits;
- 0 / 6 / 12 contact-wrench dimensions;
- malformed/non-finite input rejection.

This test does not publish actuator commands.
"""

import numpy as np

from humanoid_control.wbc_inequality_constraints import (
    ContactConstraintParameters,
    build_contact_wrench_bounds,
    build_inequality_constraints,
    build_single_contact_wrench_constraints,
    build_torque_bounds,
)


VDOT_DIM = 31
TORQUE_DIM = 23
BASE_DECISION_DIM = 54


def expect(condition, message):

    if not condition:
        raise AssertionError(message)


def expect_raises(function, message):

    try:
        function()

    except (
        ValueError,
        TypeError,
        RuntimeError,
    ):
        return

    raise AssertionError(message)


def satisfies(
    matrix,
    lower,
    upper,
    vector,
    *,
    tolerance=1.0e-10,
):

    value = matrix @ vector

    lower_ok = np.all(
        value >= lower - tolerance
    )

    upper_ok = np.all(
        value <= upper + tolerance
    )

    return bool(
        lower_ok
        and upper_ok
    )


def main():

    print(
        "============================================================"
    )
    print(
        "ASIMOV v1 WBC INEQUALITY CONSTRAINT SELF-TEST"
    )
    print(
        "Layer 05-05.06"
    )
    print(
        "============================================================"
    )


    parameters = ContactConstraintParameters(
        friction_coefficient=0.6,
        torsional_friction_coefficient=0.02,
        foot_half_length=0.10,
        foot_half_width=0.05,
        minimum_normal_force=5.0,
    )


    # --------------------------------------------------------
    # Single-contact wrench contract.
    #
    # wrench = [Fx, Fy, Fz, Mx, My, Mz]
    #
    # Expected rows:
    #
    # 1  normal force
    # 4  friction pyramid
    # 2  CoP-x / My
    # 2  CoP-y / Mx
    # 2  torsion / Mz
    #
    # total = 11
    # --------------------------------------------------------

    (
        single_matrix,
        single_lower,
        single_upper,
    ) = build_single_contact_wrench_constraints(
        parameters
    )

    expect(
        single_matrix.shape == (11, 6),
        "single-contact matrix must be 11x6",
    )

    expect(
        single_lower.shape == (11,),
        "single-contact lower bound must be 11-D",
    )

    expect(
        single_upper.shape == (11,),
        "single-contact upper bound must be 11-D",
    )

    expect(
        np.all(
            np.isfinite(
                single_matrix
            )
        ),
        "single-contact matrix contains non-finite values",
    )

    print(
        "PASS: single contact = 11 inequalities"
    )


    # --------------------------------------------------------
    # Feasible wrench.
    # --------------------------------------------------------

    feasible = np.array(
        [
            10.0,   # Fx
            -12.0,  # Fy
            100.0,  # Fz
            2.0,    # Mx <= 0.05 * 100 = 5
            -5.0,   # My <= 0.10 * 100 = 10
            1.0,    # Mz <= 0.02 * 100 = 2
        ],
        dtype=float,
    )

    expect(
        satisfies(
            single_matrix,
            single_lower,
            single_upper,
            feasible,
        ),
        "known feasible wrench was rejected",
    )

    print(
        "PASS: feasible contact wrench accepted"
    )


    # --------------------------------------------------------
    # Normal-force bound.
    # --------------------------------------------------------

    bad_normal = feasible.copy()
    bad_normal[2] = 4.0

    expect(
        not satisfies(
            single_matrix,
            single_lower,
            single_upper,
            bad_normal,
        ),
        "minimum normal force violation accepted",
    )

    print(
        "PASS: minimum normal-force bound"
    )


    # --------------------------------------------------------
    # Friction:
    #
    # |Fx| <= mu Fz
    # |Fy| <= mu Fz
    # --------------------------------------------------------

    bad_fx = np.array(
        [
            60.1,
            0.0,
            100.0,
            0.0,
            0.0,
            0.0,
        ]
    )

    bad_fy = np.array(
        [
            0.0,
            -60.1,
            100.0,
            0.0,
            0.0,
            0.0,
        ]
    )

    expect(
        not satisfies(
            single_matrix,
            single_lower,
            single_upper,
            bad_fx,
        ),
        "Fx friction violation accepted",
    )

    expect(
        not satisfies(
            single_matrix,
            single_lower,
            single_upper,
            bad_fy,
        ),
        "Fy friction violation accepted",
    )

    print(
        "PASS: Coulomb friction pyramid"
    )


    # --------------------------------------------------------
    # CoP / support moment:
    #
    # |My| <= half_length * Fz
    # |Mx| <= half_width  * Fz
    # --------------------------------------------------------

    bad_my = np.array(
        [
            0.0,
            0.0,
            100.0,
            0.0,
            10.1,
            0.0,
        ]
    )

    bad_mx = np.array(
        [
            0.0,
            0.0,
            100.0,
            5.1,
            0.0,
            0.0,
        ]
    )

    expect(
        not satisfies(
            single_matrix,
            single_lower,
            single_upper,
            bad_my,
        ),
        "CoP-x / My violation accepted",
    )

    expect(
        not satisfies(
            single_matrix,
            single_lower,
            single_upper,
            bad_mx,
        ),
        "CoP-y / Mx violation accepted",
    )

    print(
        "PASS: CoP / foot moment bounds"
    )


    # --------------------------------------------------------
    # Torsion:
    #
    # |Mz| <= mu_z Fz
    # --------------------------------------------------------

    bad_mz = np.array(
        [
            0.0,
            0.0,
            100.0,
            0.0,
            0.0,
            2.1,
        ]
    )

    expect(
        not satisfies(
            single_matrix,
            single_lower,
            single_upper,
            bad_mz,
        ),
        "torsional moment violation accepted",
    )

    print(
        "PASS: torsional moment bound"
    )


    # --------------------------------------------------------
    # Torque bounds.
    #
    # Decision vector:
    #
    # [vdot(31), tau(23), lambda]
    # --------------------------------------------------------

    torque_limits = np.linspace(
        50.0,
        100.0,
        TORQUE_DIM,
    )

    (
        torque_matrix,
        torque_lower,
        torque_upper,
    ) = build_torque_bounds(
        torque_limits,
        6,
    )

    expect(
        torque_matrix.shape
        == (
            TORQUE_DIM,
            BASE_DECISION_DIM + 6,
        ),
        "torque-bound matrix shape mismatch",
    )

    expect(
        np.allclose(
            torque_matrix[
                :,
                VDOT_DIM:
                VDOT_DIM + TORQUE_DIM
            ],
            np.eye(
                TORQUE_DIM
            ),
        ),
        "torque selector is not I23",
    )

    expect(
        np.allclose(
            torque_lower,
            -torque_limits,
        ),
        "torque lower bounds incorrect",
    )

    expect(
        np.allclose(
            torque_upper,
            torque_limits,
        ),
        "torque upper bounds incorrect",
    )

    print(
        "PASS: internal 23-DOF torque bounds"
    )


    # --------------------------------------------------------
    # Contact dimensions.
    # --------------------------------------------------------

    expected = {
        0: {
            "decision": 54,
            "contact_rows": 0,
            "total_rows": 23,
        },
        6: {
            "decision": 60,
            "contact_rows": 11,
            "total_rows": 34,
        },
        12: {
            "decision": 66,
            "contact_rows": 22,
            "total_rows": 45,
        },
    }

    for contact_dim, values in expected.items():

        (
            contact_matrix,
            contact_lower,
            contact_upper,
        ) = build_contact_wrench_bounds(
            contact_dim,
            parameters,
        )

        expect(
            contact_matrix.shape
            == (
                values["contact_rows"],
                values["decision"],
            ),
            (
                f"contact matrix shape mismatch "
                f"for dim={contact_dim}"
            ),
        )

        expect(
            contact_lower.shape
            == (
                values["contact_rows"],
            ),
            "contact lower-bound shape mismatch",
        )

        expect(
            contact_upper.shape
            == (
                values["contact_rows"],
            ),
            "contact upper-bound shape mismatch",
        )

        constraints = (
            build_inequality_constraints(
                torque_limits,
                contact_dim,
                parameters,
            )
        )

        expect(
            constraints.decision_dim
            == values["decision"],
            (
                f"decision dimension mismatch "
                f"for contact_dim={contact_dim}"
            ),
        )

        expect(
            constraints.contact_wrench_dim
            == contact_dim,
            "reported contact dimension mismatch",
        )

        expect(
            constraints.matrix.shape
            == (
                values["total_rows"],
                values["decision"],
            ),
            (
                f"combined inequality shape mismatch "
                f"for contact_dim={contact_dim}"
            ),
        )

        expect(
            constraints.lower_bound.shape
            == (
                values["total_rows"],
            ),
            "combined lower-bound shape mismatch",
        )

        expect(
            constraints.upper_bound.shape
            == (
                values["total_rows"],
            ),
            "combined upper-bound shape mismatch",
        )

        expect(
            np.all(
                constraints.lower_bound
                <= constraints.upper_bound
            ),
            "lower inequality bound exceeds upper",
        )

        print(
            "PASS: contact_dim="
            f"{contact_dim} "
            "decision="
            f"{values['decision']} "
            "rows="
            f"{values['total_rows']}"
        )


    # --------------------------------------------------------
    # DOUBLE contact must contain two independent 6-D blocks.
    # --------------------------------------------------------

    (
        double_matrix,
        _,
        _,
    ) = build_contact_wrench_bounds(
        12,
        parameters,
    )

    first_contact = (
        double_matrix[
            :11,
            54:60
        ]
    )

    second_contact = (
        double_matrix[
            11:22,
            60:66
        ]
    )

    expect(
        np.allclose(
            first_contact,
            single_matrix,
        ),
        "DOUBLE left-contact block mismatch",
    )

    expect(
        np.allclose(
            second_contact,
            single_matrix,
        ),
        "DOUBLE right-contact block mismatch",
    )

    expect(
        np.allclose(
            double_matrix[
                :11,
                60:66
            ],
            0.0,
        ),
        "left constraint leaks into right wrench",
    )

    expect(
        np.allclose(
            double_matrix[
                11:22,
                54:60
            ],
            0.0,
        ),
        "right constraint leaks into left wrench",
    )

    print(
        "PASS: DOUBLE contact uses independent wrench blocks"
    )


    # --------------------------------------------------------
    # Malformed-input rejection.
    # --------------------------------------------------------

    expect_raises(
        lambda:
            build_contact_wrench_bounds(
                5,
                parameters,
            ),
        "invalid contact dimension was accepted",
    )

    expect_raises(
        lambda:
            build_torque_bounds(
                np.ones(
                    22
                ),
                6,
            ),
        "wrong torque-limit dimension was accepted",
    )

    expect_raises(
        lambda:
            build_single_contact_wrench_constraints(
                ContactConstraintParameters(
                    friction_coefficient=-0.1,
                    torsional_friction_coefficient=0.02,
                    foot_half_length=0.10,
                    foot_half_width=0.05,
                    minimum_normal_force=0.0,
                )
            ),
        "negative friction coefficient accepted",
    )

    expect_raises(
        lambda:
            build_single_contact_wrench_constraints(
                ContactConstraintParameters(
                    friction_coefficient=0.6,
                    torsional_friction_coefficient=0.02,
                    foot_half_length=0.0,
                    foot_half_width=0.05,
                    minimum_normal_force=0.0,
                )
            ),
        "zero foot half-length accepted",
    )

    expect_raises(
        lambda:
            build_single_contact_wrench_constraints(
                ContactConstraintParameters(
                    friction_coefficient=0.6,
                    torsional_friction_coefficient=0.02,
                    foot_half_length=0.10,
                    foot_half_width=0.05,
                    minimum_normal_force=np.nan,
                )
            ),
        "NaN contact parameter accepted",
    )

    print(
        "PASS: malformed contact inputs rejected"
    )


    print()
    print(
        "============================================================"
    )
    print(
        "LAYER 05-05.06 INEQUALITY CONSTRAINT SELF-TEST: PASS"
    )
    print(
        "============================================================"
    )
    print(
        "vdot dimension:          31"
    )
    print(
        "internal torque dimension: 23"
    )
    print(
        "FLIGHT inequalities:     23"
    )
    print(
        "LEFT inequalities:       34"
    )
    print(
        "RIGHT inequalities:      34"
    )
    print(
        "DOUBLE inequalities:     45"
    )
    print(
        "actuator publication:     NONE"
    )

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
