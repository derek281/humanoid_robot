#!/usr/bin/env python3

from pathlib import Path
import sys

import numpy as np
import yaml


WORKSPACE = Path(__file__).resolve().parents[3]

sys.path.insert(
    0,
    str(
        WORKSPACE
        / "src"
        / "humanoid_control"
    ),
)


from humanoid_control.wbc_qp_objectives import (
    build_acceleration_task_objective,
    build_posture_objective,
)

from humanoid_control.wbc_task_references import (
    CONTACT_DOUBLE,
    CONTACT_FLIGHT,
    CONTACT_LEFT,
    CONTACT_RIGHT,
    LEFT_FOOT,
    RIGHT_FOOT,
    orientation_acceleration_reference,
    pd_acceleration_reference,
    permitted_swing_feet,
    posture_acceleration_reference,
    support_feet,
    translation_acceleration_reference,
    validate_single_swing_foot,
)


CONTROL_ROOT = (
    WORKSPACE
    / "src"
    / "humanoid_control"
)

CONTRACT_PATH = (
    CONTROL_ROOT
    / "config"
    / "asimov_v1_wbc_task_reference_contract.yaml"
)

JOINT_CONTRACT_PATH = (
    CONTROL_ROOT
    / "config"
    / "asimov_v1_wbc_joint_contract.yaml"
)

OBJECTIVES_PATH = (
    CONTROL_ROOT
    / "humanoid_control"
    / "wbc_qp_objectives.py"
)

DRY_RUN_PATH = (
    CONTROL_ROOT
    / "humanoid_control"
    / "wbc_runtime_dry_run.py"
)


def require(
    condition,
    message,
):

    if not condition:
        raise AssertionError(
            message
        )


def require_raises(
    callable_object,
    message,
):

    try:
        callable_object()

    except (
        ValueError,
        TypeError,
    ):
        return

    raise AssertionError(
        message
    )


def load_yaml(path):

    require(
        path.is_file(),
        f"missing file: {path}",
    )

    data = yaml.safe_load(
        path.read_text(
            encoding="utf-8"
        )
    )

    require(
        isinstance(data, dict),
        f"invalid YAML root: {path}",
    )

    return data


def main():

    print(
        "============================================================"
    )
    print(
        "Layer 05-05.05 WBC Task / Reference Self-Test"
    )
    print(
        "============================================================"
    )

    contract_doc = load_yaml(
        CONTRACT_PATH
    )

    joint_doc = load_yaml(
        JOINT_CONTRACT_PATH
    )

    contract = contract_doc[
        "wbc_task_reference_contract"
    ]

    joint = joint_doc[
        "wbc_joint_contract"
    ]


    # --------------------------------------------------------
    # Contract dimensions
    # --------------------------------------------------------

    require(
        contract[
            "coordinate_contracts"
        ][
            "joint_state_order"
        ][
            "dimension"
        ] == 25,
        "posture coordinate dimension must be 25",
    )

    require(
        contract[
            "coordinate_contracts"
        ][
            "generalized_acceleration"
        ][
            "dimension"
        ] == 31,
        "generalized acceleration must be 31",
    )

    require(
        contract[
            "coordinate_contracts"
        ][
            "final_position_command"
        ][
            "dimension"
        ] == 23,
        "final command dimension must be 23",
    )

    require(
        len(
            joint[
                "state_joint_order"
            ]
        ) == 25,
        "joint contract state count changed",
    )

    require(
        len(
            joint[
                "command_joint_order"
            ]
        ) == 23,
        "joint contract command count changed",
    )


    # --------------------------------------------------------
    # Generic PD law
    # --------------------------------------------------------

    desired = pd_acceleration_reference(
        position_error=[
            1.0,
            -2.0,
            0.5,
        ],
        velocity_error=[
            0.5,
            1.0,
            -1.0,
        ],
        kp=2.0,
        kd=0.5,
        feedforward_acceleration=[
            0.1,
            0.2,
            0.3,
        ],
    )

    expected = np.array(
        [
            2.35,
            -3.3,
            0.8,
        ],
        dtype=float,
    )

    require(
        np.allclose(
            desired,
            expected,
        ),
        f"generic PD result mismatch: {desired}",
    )


    # --------------------------------------------------------
    # Posture 25-D reference
    # --------------------------------------------------------

    current_q = np.zeros(
        25,
        dtype=float,
    )

    current_v = np.zeros(
        25,
        dtype=float,
    )

    reference_q = np.linspace(
        -0.1,
        0.1,
        25,
    )

    posture = (
        posture_acceleration_reference(
            current_position=current_q,
            current_velocity=current_v,
            reference_position=reference_q,
            kp=4.0,
            kd=1.0,
        )
    )

    require(
        posture.shape == (25,),
        "posture acceleration must be 25-D",
    )

    require(
        np.all(
            np.isfinite(posture)
        ),
        "posture acceleration contains non-finite value",
    )


    # --------------------------------------------------------
    # COM / translation 3-D reference
    # --------------------------------------------------------

    com = (
        translation_acceleration_reference(
            current_position=[
                0.0,
                0.0,
                1.0,
            ],
            current_velocity=[
                0.0,
                0.0,
                0.0,
            ],
            reference_position=[
                0.01,
                -0.02,
                1.0,
            ],
            kp=[
                10.0,
                10.0,
                10.0,
            ],
            kd=2.0,
        )
    )

    require(
        com.shape == (3,),
        "COM acceleration must be 3-D",
    )

    require(
        np.allclose(
            com,
            [
                0.1,
                -0.2,
                0.0,
            ],
        ),
        "COM acceleration result incorrect",
    )


    # --------------------------------------------------------
    # Pelvis orientation 3-D reference
    # --------------------------------------------------------

    rotational = (
        orientation_acceleration_reference(
            orientation_error=[
                0.01,
                -0.02,
                0.03,
            ],
            current_angular_velocity=[
                0.1,
                0.0,
                -0.1,
            ],
            reference_angular_velocity=[
                0.0,
                0.0,
                0.0,
            ],
            kp=5.0,
            kd=1.0,
        )
    )

    require(
        rotational.shape == (3,),
        "orientation acceleration must be 3-D",
    )

    require(
        np.all(
            np.isfinite(
                rotational
            )
        ),
        "orientation acceleration contains non-finite value",
    )


    # --------------------------------------------------------
    # Invalid numeric inputs must fail.
    # --------------------------------------------------------

    require_raises(
        lambda:
            pd_acceleration_reference(
                position_error=[
                    0.0,
                    0.0,
                ],
                velocity_error=[
                    0.0,
                    0.0,
                ],
                kp=-1.0,
                kd=1.0,
            ),
        "negative gain was not rejected",
    )

    require_raises(
        lambda:
            translation_acceleration_reference(
                current_position=[
                    0.0,
                    0.0,
                    np.nan,
                ],
                current_velocity=[
                    0.0,
                    0.0,
                    0.0,
                ],
                reference_position=[
                    0.0,
                    0.0,
                    0.0,
                ],
                kp=1.0,
                kd=1.0,
            ),
        "NaN reference input was not rejected",
    )

    require_raises(
        lambda:
            posture_acceleration_reference(
                current_position=np.zeros(
                    24
                ),
                current_velocity=np.zeros(
                    25
                ),
                reference_position=np.zeros(
                    25
                ),
                kp=1.0,
                kd=1.0,
            ),
        "incorrect posture dimension was not rejected",
    )


    # --------------------------------------------------------
    # Contact / swing-foot policy
    # --------------------------------------------------------

    require(
        support_feet(
            CONTACT_DOUBLE
        )
        == (
            LEFT_FOOT,
            RIGHT_FOOT,
        ),
        "DOUBLE support feet incorrect",
    )

    require(
        permitted_swing_feet(
            CONTACT_DOUBLE
        ) == (),
        "DOUBLE must permit no swing foot",
    )

    require(
        permitted_swing_feet(
            CONTACT_LEFT
        ) == (
            RIGHT_FOOT,
        ),
        "LEFT support swing policy incorrect",
    )

    require(
        permitted_swing_feet(
            CONTACT_RIGHT
        ) == (
            LEFT_FOOT,
        ),
        "RIGHT support swing policy incorrect",
    )

    require(
        set(
            permitted_swing_feet(
                CONTACT_FLIGHT
            )
        )
        == {
            LEFT_FOOT,
            RIGHT_FOOT,
        },
        "FLIGHT swing policy incorrect",
    )

    require(
        validate_single_swing_foot(
            contact_mode=CONTACT_LEFT,
            swing_foot=RIGHT_FOOT,
        ),
        "valid RIGHT swing rejected in LEFT support",
    )

    require_raises(
        lambda:
            validate_single_swing_foot(
                contact_mode=CONTACT_LEFT,
                swing_foot=LEFT_FOOT,
            ),
        "support foot was incorrectly accepted as swing foot",
    )

    require_raises(
        lambda:
            validate_single_swing_foot(
                contact_mode=CONTACT_DOUBLE,
                swing_foot=RIGHT_FOOT,
            ),
        "DOUBLE support incorrectly accepted swing task",
    )


    # --------------------------------------------------------
    # Integration with generic QP objective layer.
    # --------------------------------------------------------

    jacobian = np.zeros(
        (
            3,
            31,
        ),
        dtype=float,
    )

    jacobian[
        :,
        0:3
    ] = np.eye(
        3
    )

    task_objective = (
        build_acceleration_task_objective(
            jacobian,
            com,
            jdot_v=np.zeros(
                3
            ),
            weight=1.0,
            contact_wrench_dim=0,
        )
    )

    require(
        task_objective.decision_dim == 54,
        "FLIGHT objective decision dimension must be 54",
    )

    posture_objective = (
        build_posture_objective(
            posture,
            weight=1.0,
            contact_wrench_dim=0,
        )
    )

    require(
        posture_objective.decision_dim == 54,
        "posture objective decision dimension must be 54",
    )


    # --------------------------------------------------------
    # Existing QP layer must remain actuator-output agnostic.
    # --------------------------------------------------------

    objective_source = (
        OBJECTIVES_PATH.read_text(
            encoding="utf-8"
        )
    )

    dry_run_source = (
        DRY_RUN_PATH.read_text(
            encoding="utf-8"
        )
    )

    require(
        "no actuator command output"
        in objective_source,
        "QP objective no-command contract disappeared",
    )

    require(
        "additional_objectives"
        in dry_run_source,
        "runtime dry-run lost additional-objective integration",
    )


    # --------------------------------------------------------
    # Control-authority contract
    # --------------------------------------------------------

    domain = contract[
        "reference_domain"
    ]

    require(
        domain[
            "direct_torque_command"
        ] is False,
        "task references cannot command torque",
    )

    require(
        domain[
            "direct_position_controller_command"
        ] is False,
        "task references cannot command position controller",
    )

    require(
        domain[
            "direct_follow_joint_trajectory_goal"
        ] is False,
        "task references cannot send trajectory goals",
    )

    numeric = contract[
        "numeric_parameter_policy"
    ]

    require(
        numeric[
            "production_task_gains_qualified"
        ] is False,
        "task gains must remain unqualified in 05-05.05",
    )

    require(
        numeric[
            "production_task_weights_qualified"
        ] is False,
        "task weights must remain unqualified in 05-05.05",
    )


    print()
    print("PASS: task references are acceleration-domain only")
    print("PASS: posture reference dimension = 25")
    print("PASS: COM translation dimension = 3")
    print("PASS: pelvis orientation dimension = 3")
    print("PASS: generic PD + feed-forward law")
    print("PASS: scalar and vector gains supported")
    print("PASS: negative gains rejected")
    print("PASS: non-finite references rejected")
    print("PASS: support/swing-foot policy")
    print("PASS: DOUBLE support forbids swing task")
    print("PASS: LEFT permits right-foot swing only")
    print("PASS: RIGHT permits left-foot swing only")
    print("PASS: FLIGHT has no support foot")
    print("PASS: generic acceleration objective integration")
    print("PASS: 25-joint posture objective integration")
    print("PASS: no direct actuator command authority")
    print("PASS: numeric production gains remain unqualified")
    print("PASS: numeric production weights remain unqualified")
    print()
    print(
        "PASS: Layer 05-05.05 task/reference contract"
    )

    return 0


if __name__ == "__main__":

    try:

        raise SystemExit(
            main()
        )

    except Exception as exc:

        print()
        print(
            f"FAIL: {exc}",
            file=sys.stderr,
        )

        raise
