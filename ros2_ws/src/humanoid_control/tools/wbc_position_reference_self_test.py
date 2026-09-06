#!/usr/bin/env python3

"""
ASIMOV v1 WBC position-reference extraction self-test.

Layer 05-05.08
"""

from pathlib import Path

import numpy as np
import yaml

from humanoid_control.wbc_position_reference import (
    COMMAND_JOINT_COUNT,
    GENERALIZED_ACCELERATION_DIM,
    extract_command_joint_acceleration,
    make_joint_motion_reference,
)


WORKSPACE = Path(
    __file__
).resolve().parents[3]

JOINT_CONTRACT_PATH = (
    WORKSPACE
    / "src"
    / "humanoid_control"
    / "config"
    / "asimov_v1_wbc_joint_contract.yaml"
)

POSITION_CONTRACT_PATH = (
    WORKSPACE
    / "src"
    / "humanoid_control"
    / "config"
    / "asimov_v1_wbc_position_reference_contract.yaml"
)

MODULE_PATH = (
    WORKSPACE
    / "src"
    / "humanoid_control"
    / "humanoid_control"
    / "wbc_position_reference.py"
)


EXPECTED_MAPPING = [
     6,  7,  8,  9, 10, 11,
    12, 13, 14, 15, 16, 17,
    28, 29, 30,
    23, 24, 25, 26,
    18, 19, 20, 21,
]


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
        TypeError,
        RuntimeError,
    ):
        return

    raise AssertionError(
        message
    )


def main():

    print(
        "============================================================"
    )
    print(
        "ASIMOV v1 WBC POSITION-REFERENCE SELF-TEST"
    )
    print(
        "Layer 05-05.08"
    )
    print(
        "============================================================"
    )


    joint_doc = yaml.safe_load(
        JOINT_CONTRACT_PATH.read_text(
            encoding="utf-8"
        )
    )

    position_doc = yaml.safe_load(
        POSITION_CONTRACT_PATH.read_text(
            encoding="utf-8"
        )
    )

    joint_contract = joint_doc[
        "wbc_joint_contract"
    ]

    position_contract = position_doc[
        "wbc_position_reference_contract"
    ]


    # --------------------------------------------------------
    # Dimensions.
    # --------------------------------------------------------

    expect(
        GENERALIZED_ACCELERATION_DIM
        == 31,
        "generalized acceleration dimension changed",
    )

    expect(
        COMMAND_JOINT_COUNT
        == 23,
        "command joint count changed",
    )

    print(
        "PASS: generalized acceleration dimension = 31"
    )

    print(
        "PASS: command reference dimension = 23"
    )


    # --------------------------------------------------------
    # Authoritative mapping.
    # --------------------------------------------------------

    mapping = (
        joint_contract[
            "generalized_coordinates"
        ][
            "command_to_v_index"
        ]
    )

    expect(
        mapping
        == EXPECTED_MAPPING,
        "authoritative command_to_v_index changed",
    )

    expect(
        position_contract[
            "extraction"
        ][
            "command_to_v_index"
        ]
        == mapping,
        "position-reference contract mapping "
        "does not match joint contract",
    )

    print(
        "PASS: position extraction uses authoritative v mapping"
    )


    # --------------------------------------------------------
    # Exact extraction test.
    #
    # Every generalized coordinate contains its own index,
    # therefore expected output is exactly the mapping vector.
    # --------------------------------------------------------

    generalized_acceleration = np.arange(
        GENERALIZED_ACCELERATION_DIM,
        dtype=float,
    )

    extracted = (
        extract_command_joint_acceleration(
            generalized_acceleration,
            mapping,
        )
    )

    expect(
        extracted.shape
        == (
            COMMAND_JOINT_COUNT,
        ),
        "extracted acceleration shape mismatch",
    )

    expect(
        np.array_equal(
            extracted,
            np.asarray(
                EXPECTED_MAPPING,
                dtype=float,
            ),
        ),
        "generalized->command extraction incorrect",
    )

    print(
        "PASS: exact 31 -> 23 acceleration extraction"
    )


    # --------------------------------------------------------
    # Floating-base coordinates excluded.
    # --------------------------------------------------------

    floating_base_indices = set(
        range(
            6
        )
    )

    expect(
        floating_base_indices.isdisjoint(
            set(
                mapping
            )
        ),
        "floating-base acceleration leaked "
        "into command reference",
    )

    print(
        "PASS: floating-base coordinates excluded"
    )


    # --------------------------------------------------------
    # State-only wrist velocity coordinates excluded.
    # --------------------------------------------------------

    state_only_v = (
        joint_contract[
            "generalized_coordinates"
        ][
            "state_only_v_indices"
        ]
    )

    state_only_indices = set(
        state_only_v.values()
    )

    expect(
        state_only_indices
        == {
            22,
            27,
        },
        "unexpected state-only wrist v indices",
    )

    expect(
        state_only_indices.isdisjoint(
            set(
                mapping
            )
        ),
        "state-only wrist acceleration leaked "
        "into command reference",
    )

    print(
        "PASS: wrist-yaw state-only coordinates excluded"
    )


    # --------------------------------------------------------
    # Invalid generalized acceleration rejection.
    # --------------------------------------------------------

    expect_raises(
        lambda:
            extract_command_joint_acceleration(
                np.zeros(
                    30
                ),
                mapping,
            ),
        "wrong generalized-acceleration dimension accepted",
    )

    bad_vdot = np.zeros(
        31
    )

    bad_vdot[
        10
    ] = np.nan

    expect_raises(
        lambda:
            extract_command_joint_acceleration(
                bad_vdot,
                mapping,
            ),
        "NaN generalized acceleration accepted",
    )

    print(
        "PASS: malformed generalized acceleration rejected"
    )


    # --------------------------------------------------------
    # Invalid mapping rejection.
    # --------------------------------------------------------

    expect_raises(
        lambda:
            extract_command_joint_acceleration(
                np.zeros(
                    31
                ),
                mapping[:-1],
            ),
        "22-entry mapping accepted",
    )

    duplicate_mapping = list(
        mapping
    )

    duplicate_mapping[
        -1
    ] = duplicate_mapping[
        -2
    ]

    expect_raises(
        lambda:
            extract_command_joint_acceleration(
                np.zeros(
                    31
                ),
                duplicate_mapping,
            ),
        "duplicate mapping index accepted",
    )

    out_of_range = list(
        mapping
    )

    out_of_range[
        0
    ] = 31

    expect_raises(
        lambda:
            extract_command_joint_acceleration(
                np.zeros(
                    31
                ),
                out_of_range,
            ),
        "out-of-range mapping index accepted",
    )

    print(
        "PASS: malformed command mapping rejected"
    )


    # --------------------------------------------------------
    # Canonical q/qdot/qddot representation.
    # --------------------------------------------------------

    q = np.linspace(
        -0.5,
        0.5,
        23,
    )

    qdot = np.linspace(
        -1.0,
        1.0,
        23,
    )

    qddot = np.linspace(
        -2.0,
        2.0,
        23,
    )

    reference = (
        make_joint_motion_reference(
            position=q,
            velocity=qdot,
            acceleration=qddot,
        )
    )

    expect(
        reference.position.shape
        == (
            23,
        ),
        "q_ref shape mismatch",
    )

    expect(
        reference.velocity.shape
        == (
            23,
        ),
        "qdot_ref shape mismatch",
    )

    expect(
        reference.acceleration.shape
        == (
            23,
        ),
        "qddot_ref shape mismatch",
    )

    expect(
        np.array_equal(
            reference.position,
            q,
        ),
        "q_ref value mismatch",
    )

    expect(
        np.array_equal(
            reference.velocity,
            qdot,
        ),
        "qdot_ref value mismatch",
    )

    expect(
        np.array_equal(
            reference.acceleration,
            qddot,
        ),
        "qddot_ref value mismatch",
    )

    print(
        "PASS: canonical q/qdot/qddot reference"
    )


    # Inputs must be copied.
    q[
        0
    ] = 999.0

    qdot[
        0
    ] = 999.0

    qddot[
        0
    ] = 999.0

    expect(
        reference.position[
            0
        ] != 999.0,
        "q_ref aliases caller storage",
    )

    expect(
        reference.velocity[
            0
        ] != 999.0,
        "qdot_ref aliases caller storage",
    )

    expect(
        reference.acceleration[
            0
        ] != 999.0,
        "qddot_ref aliases caller storage",
    )

    print(
        "PASS: canonical reference owns independent copies"
    )


    # --------------------------------------------------------
    # Bad canonical vectors rejected.
    # --------------------------------------------------------

    expect_raises(
        lambda:
            make_joint_motion_reference(
                position=np.zeros(
                    22
                ),
                velocity=np.zeros(
                    23
                ),
                acceleration=np.zeros(
                    23
                ),
            ),
        "22-D position reference accepted",
    )

    bad_velocity = np.zeros(
        23
    )

    bad_velocity[
        5
    ] = np.inf

    expect_raises(
        lambda:
            make_joint_motion_reference(
                position=np.zeros(
                    23
                ),
                velocity=bad_velocity,
                acceleration=np.zeros(
                    23
                ),
            ),
        "Inf velocity reference accepted",
    )

    print(
        "PASS: malformed canonical reference rejected"
    )


    # --------------------------------------------------------
    # Section-boundary contract.
    # --------------------------------------------------------

    boundary = position_contract[
        "section_boundary"
    ]

    expect(
        boundary[
            "generalized_acceleration_to_command_acceleration_extraction"
        ][
            "implemented_in_05_05_08"
        ]
        is True,
        "05-05.08 extraction contract missing",
    )

    expect(
        boundary[
            "velocity_integration"
        ][
            "implemented_in_05_05_08"
        ]
        is False,
        "velocity integration must remain deferred",
    )

    expect(
        boundary[
            "position_integration"
        ][
            "implemented_in_05_05_08"
        ]
        is False,
        "position integration must remain deferred",
    )

    expect(
        boundary[
            "trajectory_transport"
        ][
            "implemented_in_05_05_08"
        ]
        is False,
        "trajectory transport must remain deferred",
    )

    print(
        "PASS: 05-05.08 / 05-05.09 boundary preserved"
    )


    # --------------------------------------------------------
    # MuJoCo / ENCOS semantics.
    # --------------------------------------------------------

    mujoco = position_contract[
        "simulation_semantics"
    ][
        "mujoco"
    ]

    expect(
        mujoco[
            "normal_actuator_mode"
        ]
        == "position",
        "MuJoCo actuator mode changed",
    )

    expect(
        mujoco[
            "qdot_ref_direct_actuator_command"
        ]
        is False,
        "qdot_ref must not directly command "
        "MuJoCo actuator",
    )


    encos = position_contract[
        "physical_semantics"
    ][
        "encos"
    ]

    expect(
        encos[
            "future_target_position_source"
        ]
        == "q_ref",
        "ENCOS target position source changed",
    )

    expect(
        encos[
            "future_target_speed_source"
        ]
        == "qdot_ref",
        "ENCOS target speed source changed",
    )

    expect(
        encos[
            "physical_velocity_limits_qualified"
        ]
        is False,
        "unqualified ENCOS velocity limits "
        "must not be treated as qualified",
    )

    print(
        "PASS: MuJoCo / future ENCOS reference semantics"
    )


    # --------------------------------------------------------
    # Runtime/control authority remains disabled.
    # --------------------------------------------------------

    runtime = position_contract[
        "runtime"
    ]

    expect(
        runtime[
            "position_reference_runtime_enabled"
        ]
        is False,
        "runtime position output enabled too early",
    )

    expect(
        runtime[
            "position_reference_publication_enabled"
        ]
        is False,
        "position publication enabled too early",
    )


    authority = position_contract[
        "control_authority"
    ]

    expect(
        authority[
            "direct_ros2_control_claim"
        ]
        is False,
        "reference extraction cannot claim ros2_control",
    )

    expect(
        authority[
            "direct_follow_joint_trajectory_goal"
        ]
        is False,
        "reference extraction cannot send trajectory goals",
    )

    expect(
        authority[
            "direct_effort_controller_command"
        ]
        is False,
        "reference extraction cannot command effort",
    )

    expect(
        authority[
            "layer05_03_position_controller_remains_target"
        ]
        is True,
        "Layer 05-03 position path changed",
    )

    print(
        "PASS: position-reference runtime remains disabled"
    )

    print(
        "PASS: no direct actuator/control authority"
    )


    # Pure calculation module must remain ROS-independent.
    module_source = MODULE_PATH.read_text(
        encoding="utf-8"
    )

    for forbidden in (
        "import rclpy",
        "from rclpy",
        "control_msgs",
        "trajectory_msgs",
    ):

        expect(
            forbidden not in module_source,
            (
                "pure reference module contains "
                f"forbidden runtime dependency: {forbidden}"
            ),
        )

    print(
        "PASS: extraction module is ROS-independent"
    )


    print()
    print(
        "============================================================"
    )
    print(
        "LAYER 05-05.08 POSITION-REFERENCE EXTRACTION: PASS"
    )
    print(
        "============================================================"
    )

    print(
        "input generalized acceleration: 31"
    )

    print(
        "output command acceleration:    23"
    )

    print(
        "canonical q_ref:                23"
    )

    print(
        "canonical qdot_ref:             23"
    )

    print(
        "canonical qddot_ref:            23"
    )

    print(
        "integration:                    DEFERRED 05-05.09"
    )

    print(
        "trajectory transport:           DEFERRED 05-05.10"
    )

    print(
        "actuator publication:           NONE"
    )

    return 0


if __name__ == "__main__":
    raise SystemExit(
        main()
    )
