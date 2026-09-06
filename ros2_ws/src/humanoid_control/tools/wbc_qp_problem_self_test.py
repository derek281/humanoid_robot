#!/usr/bin/env python3

"""
ASIMOV v1 solver-independent WBC QP problem self-test.

Layer 05-05.07

Tests only formulation/assembly semantics. It does not publish
actuator commands and does not require a robot runtime.
"""

from pathlib import Path
import inspect

import numpy as np
import yaml

from humanoid_control.wbc_qp_problem import (
    build_qp_problem,
    decision_dimension,
)


WORKSPACE = Path(__file__).resolve().parents[3]

CONTRACT_PATH = (
    WORKSPACE
    / "src"
    / "humanoid_control"
    / "config"
    / "asimov_v1_wbc_qp_contract.yaml"
)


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


def build_problem(
    contact_wrench_dim,
    *,
    hessian=None,
    gradient=None,
    equality_matrix=None,
    equality_vector=None,
    inequality_matrix=None,
    inequality_lower=None,
    inequality_upper=None,
):

    dim = decision_dimension(
        contact_wrench_dim
    )

    if hessian is None:
        hessian = np.eye(
            dim,
            dtype=float,
        )

    if gradient is None:
        gradient = np.zeros(
            dim,
            dtype=float,
        )

    if equality_matrix is None:

        equality_matrix = np.zeros(
            (
                2,
                dim,
            ),
            dtype=float,
        )

        equality_matrix[
            0,
            0,
        ] = 1.0

        equality_matrix[
            1,
            1,
        ] = 1.0

    if equality_vector is None:
        equality_vector = np.array(
            [
                0.1,
                -0.2,
            ],
            dtype=float,
        )

    if inequality_matrix is None:

        inequality_matrix = np.zeros(
            (
                3,
                dim,
            ),
            dtype=float,
        )

        inequality_matrix[
            0,
            2,
        ] = 1.0

        inequality_matrix[
            1,
            3,
        ] = 1.0

        inequality_matrix[
            2,
            4,
        ] = 1.0

    if inequality_lower is None:
        inequality_lower = np.array(
            [
                -1.0,
                -2.0,
                -3.0,
            ],
            dtype=float,
        )

    if inequality_upper is None:
        inequality_upper = np.array(
            [
                1.0,
                2.0,
                3.0,
            ],
            dtype=float,
        )

    signature = inspect.signature(
        build_qp_problem
    )

    parameter_names = set(
        signature.parameters.keys()
    )

    candidates = {
        "hessian": hessian,
        "gradient": gradient,
        "equality_matrix": equality_matrix,
        "equality_vector": equality_vector,
        "inequality_matrix": inequality_matrix,
        "inequality_lower": inequality_lower,
        "inequality_upper": inequality_upper,
        "contact_wrench_dim": contact_wrench_dim,
    }

    required = set(
        candidates.keys()
    )

    missing = (
        required
        - parameter_names
    )

    if missing:
        raise AssertionError(
            "unexpected build_qp_problem signature; "
            f"missing parameters: {sorted(missing)}; "
            f"actual={signature}"
        )

    return build_qp_problem(
        **candidates
    )


def main():

    print(
        "============================================================"
    )
    print(
        "ASIMOV v1 WBC QP PROBLEM SELF-TEST"
    )
    print(
        "Layer 05-05.07"
    )
    print(
        "============================================================"
    )

    contract_doc = yaml.safe_load(
        CONTRACT_PATH.read_text(
            encoding="utf-8"
        )
    )

    contract = contract_doc[
        "wbc_qp_contract"
    ]


    # --------------------------------------------------------
    # Decision-vector contract.
    # --------------------------------------------------------

    expected_dimensions = {
        0: 54,
        6: 60,
        12: 66,
    }

    for contact_dim, expected_dim in (
        expected_dimensions.items()
    ):

        actual = decision_dimension(
            contact_dim
        )

        expect(
            actual == expected_dim,
            (
                f"decision dimension mismatch: "
                f"lambda={contact_dim} "
                f"expected={expected_dim} "
                f"actual={actual}"
            ),
        )

        print(
            f"PASS: lambda={contact_dim:2d} "
            f"decision={actual}"
        )

    expect_raises(
        lambda:
            decision_dimension(
                5
            ),
        "invalid contact-wrench dimension accepted",
    )

    print(
        "PASS: invalid contact-wrench dimension rejected"
    )


    # --------------------------------------------------------
    # Complete assembly for all workspace dimensions.
    # --------------------------------------------------------

    for contact_dim, expected_dim in (
        expected_dimensions.items()
    ):

        problem = build_problem(
            contact_dim
        )

        expect(
            problem.decision_dim
            == expected_dim,
            "problem decision dimension mismatch",
        )

        expect(
            problem.contact_wrench_dim
            == contact_dim,
            "problem contact dimension mismatch",
        )

        expect(
            problem.hessian.shape
            == (
                expected_dim,
                expected_dim,
            ),
            "Hessian shape mismatch",
        )

        expect(
            problem.gradient.shape
            == (
                expected_dim,
            ),
            "gradient shape mismatch",
        )

        expect(
            problem.equality_matrix.shape
            == (
                2,
                expected_dim,
            ),
            "equality matrix shape mismatch",
        )

        expect(
            problem.inequality_matrix.shape
            == (
                3,
                expected_dim,
            ),
            "inequality matrix shape mismatch",
        )

        expect(
            problem.constraint_matrix.shape
            == (
                5,
                expected_dim,
            ),
            "combined constraint shape mismatch",
        )

        expect(
            problem.equality_count
            == 2,
            "equality_count mismatch",
        )

        expect(
            problem.inequality_count
            == 3,
            "inequality_count mismatch",
        )

        expect(
            np.allclose(
                problem.constraint_matrix[
                    :2,
                    :,
                ],
                problem.equality_matrix,
            ),
            "equalities are not first in stacked matrix",
        )

        expect(
            np.allclose(
                problem.constraint_matrix[
                    2:,
                    :,
                ],
                problem.inequality_matrix,
            ),
            "inequalities are not second in stacked matrix",
        )

        expect(
            np.allclose(
                problem.constraint_lower[
                    :2
                ],
                problem.equality_vector,
            ),
            "equality lower bound mismatch",
        )

        expect(
            np.allclose(
                problem.constraint_upper[
                    :2
                ],
                problem.equality_vector,
            ),
            "equality upper bound mismatch",
        )

        expect(
            np.allclose(
                problem.constraint_lower[
                    2:
                ],
                problem.inequality_lower,
            ),
            "inequality lower stacking mismatch",
        )

        expect(
            np.allclose(
                problem.constraint_upper[
                    2:
                ],
                problem.inequality_upper,
            ),
            "inequality upper stacking mismatch",
        )

        print(
            f"PASS: QP assembly lambda={contact_dim}"
        )


    # --------------------------------------------------------
    # Hessian validation.
    # --------------------------------------------------------

    dim = decision_dimension(
        0
    )

    nonsymmetric = np.eye(
        dim,
        dtype=float,
    )

    nonsymmetric[
        0,
        1,
    ] = 1.0

    expect_raises(
        lambda:
            build_problem(
                0,
                hessian=nonsymmetric,
            ),
        "non-symmetric Hessian accepted",
    )

    print(
        "PASS: non-symmetric Hessian rejected"
    )


    indefinite = np.eye(
        dim,
        dtype=float,
    )

    indefinite[
        0,
        0,
    ] = -1.0

    expect_raises(
        lambda:
            build_problem(
                0,
                hessian=indefinite,
            ),
        "indefinite Hessian accepted",
    )

    print(
        "PASS: indefinite Hessian rejected"
    )


    nan_hessian = np.eye(
        dim,
        dtype=float,
    )

    nan_hessian[
        0,
        0,
    ] = np.nan

    expect_raises(
        lambda:
            build_problem(
                0,
                hessian=nan_hessian,
            ),
        "NaN Hessian accepted",
    )

    print(
        "PASS: non-finite Hessian rejected"
    )


    # --------------------------------------------------------
    # Vector/matrix dimension validation.
    # --------------------------------------------------------

    expect_raises(
        lambda:
            build_problem(
                0,
                gradient=np.zeros(
                    dim - 1
                ),
            ),
        "wrong gradient dimension accepted",
    )

    print(
        "PASS: wrong gradient dimension rejected"
    )


    expect_raises(
        lambda:
            build_problem(
                0,
                equality_matrix=np.zeros(
                    (
                        2,
                        dim - 1,
                    )
                ),
            ),
        "wrong equality decision dimension accepted",
    )

    print(
        "PASS: wrong equality width rejected"
    )


    expect_raises(
        lambda:
            build_problem(
                0,
                inequality_lower=np.array(
                    [
                        2.0,
                        -2.0,
                        -3.0,
                    ]
                ),
                inequality_upper=np.array(
                    [
                        1.0,
                        2.0,
                        3.0,
                    ]
                ),
            ),
        "lower > upper inequality accepted",
    )

    print(
        "PASS: invalid inequality bounds rejected"
    )


    # --------------------------------------------------------
    # Formal contract.
    # --------------------------------------------------------

    decision_contract = contract[
        "decision_vector"
    ]

    expect(
        decision_contract[
            "generalized_acceleration"
        ][
            "dimension"
        ] == 31,
        "contract vdot dimension changed",
    )

    expect(
        decision_contract[
            "internal_actuator_effort"
        ][
            "dimension"
        ] == 23,
        "contract internal tau dimension changed",
    )

    expect(
        decision_contract[
            "internal_actuator_effort"
        ][
            "actuator_command_semantics"
        ] is False,
        "internal tau incorrectly became actuator command",
    )

    expected_contract_totals = {
        "FLIGHT": 54,
        "LEFT": 60,
        "RIGHT": 60,
        "DOUBLE": 66,
    }

    expect(
        decision_contract[
            "total_dimension_by_contact_mode"
        ] == expected_contract_totals,
        "contract total decision dimensions changed",
    )


    equalities = contract[
        "equalities"
    ]

    expect(
        equalities[
            "total_equality_rows"
        ] == {
            "FLIGHT": 31,
            "LEFT": 37,
            "RIGHT": 37,
            "DOUBLE": 43,
        },
        "equality-row contract mismatch",
    )


    inequalities = contract[
        "inequalities"
    ]

    expect(
        inequalities[
            "total_inequality_rows"
        ] == {
            "FLIGHT": 23,
            "LEFT": 34,
            "RIGHT": 34,
            "DOUBLE": 45,
        },
        "inequality-row contract mismatch",
    )


    assembled = contract[
        "assembled_problem"
    ]

    expect(
        assembled[
            "total_constraint_rows"
        ] == {
            "FLIGHT": 54,
            "LEFT": 71,
            "RIGHT": 71,
            "DOUBLE": 88,
        },
        "total constraint-row contract mismatch",
    )


    authority = contract[
        "control_authority"
    ]

    expect(
        authority[
            "direct_ros2_control_claim"
        ] is False,
        "QP cannot claim ros2_control",
    )

    expect(
        authority[
            "direct_follow_joint_trajectory_goal"
        ] is False,
        "QP cannot send FollowJointTrajectory",
    )

    expect(
        authority[
            "direct_effort_controller_command"
        ] is False,
        "QP cannot directly command effort",
    )

    expect(
        authority[
            "layer05_03_position_control_remains_actuator_path"
        ] is True,
        "Layer 05-03 position path contract changed",
    )

    expect(
        authority[
            "stale_nonzero_solution_reuse_permitted"
        ] is False,
        "stale nonzero QP solution reuse must remain forbidden",
    )


    print()
    print(
        "PASS: QP standard form validated"
    )
    print(
        "PASS: equality lower == equality upper"
    )
    print(
        "PASS: equality/inequality stack order validated"
    )
    print(
        "PASS: Hessian symmetry/PSD checks validated"
    )
    print(
        "PASS: 54 / 60 / 66 decision dimensions"
    )
    print(
        "PASS: 54 / 71 / 88 complete constraint rows contract"
    )
    print(
        "PASS: tau remains internal dynamics quantity"
    )
    print(
        "PASS: Layer 05-03 position control remains actuator path"
    )

    print()
    print(
        "============================================================"
    )
    print(
        "LAYER 05-05.07 WBC QP PROBLEM SELF-TEST: PASS"
    )
    print(
        "============================================================"
    )

    return 0


if __name__ == "__main__":
    raise SystemExit(
        main()
    )
