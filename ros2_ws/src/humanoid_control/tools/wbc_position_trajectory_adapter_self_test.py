#!/usr/bin/env python3

"""
Humanoid WBC position-trajectory adapter self-test.

Layer 05-05.10.

The short horizon used here is a SYNTHETIC TEST VALUE.
It is not a qualified production WBC streaming period.
"""

from pathlib import Path

import numpy as np
import yaml

from trajectory_msgs.msg import (
    JointTrajectory,
)

from humanoid_control.wbc_position_reference import (
    make_joint_motion_reference,
)

from humanoid_control.wbc_position_trajectory_adapter import (
    WbcPositionTrajectoryAdapter,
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


ADAPTER_CONTRACT_PATH = (
    WORKSPACE
    / "src"
    / "humanoid_control"
    / "config"
    / "humanoid_v1_wbc_position_trajectory_adapter_contract.yaml"
)


MODULE_PATH = (
    WORKSPACE
    / "src"
    / "humanoid_control"
    / "humanoid_control"
    / "wbc_position_trajectory_adapter.py"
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
        "HUMANOID WBC POSITION-TRAJECTORY ADAPTER SELF-TEST"
    )
    print(
        "Layer 05-05.10"
    )
    print(
        "============================================================"
    )


    joint_contract = yaml.safe_load(
        JOINT_CONTRACT_PATH.read_text(
            encoding="utf-8"
        )
    )[
        "wbc_joint_contract"
    ]


    adapter_contract = yaml.safe_load(
        ADAPTER_CONTRACT_PATH.read_text(
            encoding="utf-8"
        )
    )[
        "humanoid_wbc_position_trajectory_adapter_contract"
    ]


    authoritative_names = (
        joint_contract[
            "command_joint_order"
        ]
    )


    expect(
        len(
            authoritative_names
        )
        == N,
        "authoritative joint count changed",
    )

    print(
        "PASS: authoritative command joint count = 23"
    )


    adapter = WbcPositionTrajectoryAdapter(
        authoritative_command_joint_order=
            authoritative_names,
    )


    expect(
        list(
            adapter.joint_names
        )
        == authoritative_names,
        "adapter changed authoritative joint order",
    )

    print(
        "PASS: exact Layer 05-03 joint order preserved"
    )


    # --------------------------------------------------------
    # Canonical test reference.
    # --------------------------------------------------------

    q_ref = np.linspace(
        -0.5,
        +0.5,
        N,
    )

    qdot_ref = np.linspace(
        -1.0,
        +1.0,
        N,
    )

    qddot_ref = np.linspace(
        -2.0,
        +2.0,
        N,
    )


    reference = make_joint_motion_reference(
        position=q_ref,
        velocity=qdot_ref,
        acceleration=qddot_ref,
    )


    # SYNTHETIC TEST HORIZON ONLY.
    trajectory = adapter.build_trajectory(
        reference=reference,
        time_from_start_sec=0.01,
    )


    expect(
        isinstance(
            trajectory,
            JointTrajectory,
        ),
        "adapter did not produce JointTrajectory",
    )

    expect(
        trajectory.joint_names
        == authoritative_names,
        "trajectory joint order mismatch",
    )

    expect(
        len(
            trajectory.points
        )
        == 1,
        "expected exactly one trajectory point",
    )


    point = trajectory.points[
        0
    ]


    expect(
        len(
            point.positions
        )
        == N,
        "trajectory position dimension mismatch",
    )

    expect(
        len(
            point.velocities
        )
        == N,
        "trajectory velocity dimension mismatch",
    )

    expect(
        len(
            point.accelerations
        )
        == N,
        "trajectory acceleration dimension mismatch",
    )

    expect(
        len(
            point.effort
        )
        == 0,
        "trajectory effort must remain empty",
    )


    expect(
        np.allclose(
            point.positions,
            q_ref,
        ),
        "q_ref not preserved",
    )

    expect(
        np.allclose(
            point.velocities,
            qdot_ref,
        ),
        "qdot_ref not preserved",
    )

    expect(
        np.allclose(
            point.accelerations,
            qddot_ref,
        ),
        "qddot_ref not preserved",
    )


    expect(
        point.time_from_start.sec
        == 0,
        "unexpected whole seconds",
    )

    expect(
        point.time_from_start.nanosec
        == 10_000_000,
        "0.01 second horizon conversion incorrect",
    )


    expect(
        trajectory.header.stamp.sec
        == 0
        and
        trajectory.header.stamp.nanosec
        == 0,
        "adapter unexpectedly assigned absolute start time",
    )


    print(
        "PASS: JointTrajectory message constructed"
    )

    print(
        "PASS: q_ref -> positions[23]"
    )

    print(
        "PASS: qdot_ref -> velocities[23]"
    )

    print(
        "PASS: qddot_ref -> accelerations[23]"
    )

    print(
        "PASS: effort field remains empty"
    )

    print(
        "PASS: positive short-horizon duration encoded"
    )


    # --------------------------------------------------------
    # Joint-order validation.
    # --------------------------------------------------------

    expect_raises(
        lambda:
            WbcPositionTrajectoryAdapter(
                authoritative_command_joint_order=
                    authoritative_names[:-1],
            ),
        "22-joint order accepted",
    )


    duplicate_names = list(
        authoritative_names
    )

    duplicate_names[
        -1
    ] = duplicate_names[
        -2
    ]


    expect_raises(
        lambda:
            WbcPositionTrajectoryAdapter(
                authoritative_command_joint_order=
                    duplicate_names,
            ),
        "duplicate command joint accepted",
    )


    passive_names = list(
        authoritative_names
    )

    passive_names[
        -1
    ] = "left_wrist_yaw_joint"


    expect_raises(
        lambda:
            WbcPositionTrajectoryAdapter(
                authoritative_command_joint_order=
                    passive_names,
            ),
        "state-only wrist accepted",
    )


    print(
        "PASS: malformed/partial joint order rejected"
    )

    print(
        "PASS: state-only wrist command rejected"
    )


    # --------------------------------------------------------
    # Timing validation.
    # --------------------------------------------------------

    for bad_horizon in (
        0.0,
        -0.01,
        float(
            "nan"
        ),
        float(
            "inf"
        ),
    ):

        expect_raises(
            lambda value=bad_horizon:
                adapter.build_trajectory(
                    reference=reference,
                    time_from_start_sec=value,
                ),
            (
                "invalid trajectory horizon accepted: "
                f"{bad_horizon}"
            ),
        )


    print(
        "PASS: invalid trajectory horizon rejected"
    )


    # --------------------------------------------------------
    # Reference validation.
    # --------------------------------------------------------

    expect_raises(
        lambda:
            adapter.build_trajectory(
                reference=None,
                time_from_start_sec=0.01,
            ),
        "non-reference object accepted",
    )


    # JointMotionReference is frozen but contained numpy arrays
    # remain mutable, so deliberately corrupt one after creation.
    corrupted = make_joint_motion_reference(
        position=np.zeros(
            N
        ),
        velocity=np.zeros(
            N
        ),
        acceleration=np.zeros(
            N
        ),
    )

    corrupted.position[
        4
    ] = np.nan


    expect_raises(
        lambda:
            adapter.build_trajectory(
                reference=corrupted,
                time_from_start_sec=0.01,
            ),
        "corrupted NaN reference accepted",
    )


    print(
        "PASS: malformed/corrupted reference rejected"
    )


    # --------------------------------------------------------
    # Contract semantics.
    # --------------------------------------------------------

    output = adapter_contract[
        "output"
    ]

    expect(
        output[
            "controller_topic"
        ][
            "value"
        ]
        ==
        "/position_trajectory_controller/joint_trajectory",
        "WBC trajectory target topic changed",
    )


    streaming = adapter_contract[
        "streaming_semantics"
    ]

    expect(
        streaming[
            "follow_joint_trajectory_action_used_for_every_wbc_cycle"
        ][
            "value"
        ]
        is False,
        "WBC must not send an action goal every cycle",
    )

    expect(
        streaming[
            "dashboard_pose_action_path_remains_unchanged"
        ][
            "value"
        ]
        is True,
        "Dashboard action path changed",
    )


    controller = adapter_contract[
        "controller_semantics"
    ]

    expect(
        controller[
            "ros2_control_command_interfaces"
        ]
        == [
            "position",
        ],
        "Layer 05-03 command interface changed",
    )

    expect(
        controller[
            "qdot_ref_is_direct_hardware_velocity_command"
        ][
            "value"
        ]
        is False,
        "qdot_ref became a velocity command interface",
    )


    runtime = adapter_contract[
        "runtime"
    ]

    expect(
        runtime[
            "adapter_message_construction_enabled"
        ][
            "value"
        ]
        is True,
        "adapter construction unexpectedly disabled",
    )

    expect(
        runtime[
            "wbc_trajectory_publication_enabled"
        ][
            "value"
        ]
        is False,
        "WBC trajectory publication enabled too early",
    )

    expect(
        runtime[
            "production_streaming_enabled"
        ][
            "value"
        ]
        is False,
        "production WBC streaming enabled too early",
    )


    arbitration = adapter_contract[
        "source_arbitration"
    ]

    expect(
        arbitration[
            "simultaneous_unarbitrated_commanding_permitted"
        ][
            "value"
        ]
        is False,
        "uncontrolled Dashboard/WBC competition permitted",
    )

    expect(
        arbitration[
            "deferred_to"
        ][
            "value"
        ]
        == "05-05.11",
        "source arbitration not deferred to 05-05.11",
    )


    authority = adapter_contract[
        "control_authority"
    ]

    for key in (
        "direct_ros2_control_claim",
        "direct_controller_activation",
        "direct_controller_switching",
        "direct_follow_joint_trajectory_action_goal",
        "direct_effort_command",
        "estop_reset_authority",
        "fault_reset_authority",
    ):

        expect(
            authority[
                key
            ][
                "value"
            ]
            is False,
            f"forbidden authority enabled: {key}",
        )


    expect(
        authority[
            "layer04_retains_final_command_authority"
        ][
            "value"
        ]
        is True,
        "Layer 04 command authority changed",
    )


    print(
        "PASS: WBC topic transport contract"
    )

    print(
        "PASS: Dashboard action path remains separate"
    )

    print(
        "PASS: production publication remains disabled"
    )

    print(
        "PASS: source arbitration deferred to 05-05.11"
    )

    print(
        "PASS: no controller/safety authority"
    )


    # --------------------------------------------------------
    # Source-code prohibition checks.
    # --------------------------------------------------------

    source = MODULE_PATH.read_text(
        encoding="utf-8"
    )


    for forbidden in (
        "import rclpy",
        "from rclpy",
        "create_publisher(",
        "ActionClient(",
        "control_msgs.action",
    ):

        expect(
            forbidden not in source,
            (
                "adapter unexpectedly contains runtime "
                f"transport/control code: {forbidden}"
            ),
        )


    print(
        "PASS: adapter builds messages but does not publish"
    )


    print()
    print(
        "============================================================"
    )
    print(
        "LAYER 05-05.10 POSITION-TRAJECTORY ADAPTER: PASS"
    )
    print(
        "============================================================"
    )

    print(
        "trajectory message:             JointTrajectory"
    )

    print(
        "trajectory points/update:       1"
    )

    print(
        "joint count:                    23"
    )

    print(
        "positions:                      q_ref"
    )

    print(
        "velocities:                     qdot_ref"
    )

    print(
        "accelerations:                  qddot_ref"
    )

    print(
        "hardware command interface:     position"
    )

    print(
        "FollowJointTrajectory/WBC loop: NO"
    )

    print(
        "runtime publication:            DISABLED"
    )

    print(
        "actuator publication:           NONE"
    )

    return 0


if __name__ == "__main__":
    raise SystemExit(
        main()
    )
