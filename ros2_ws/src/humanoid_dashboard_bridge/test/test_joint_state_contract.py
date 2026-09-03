from pathlib import Path

from humanoid_dashboard_bridge.joint_contract import (
    CANONICAL_JOINTS,
    JOINT_COUNT,
)


PACKAGE_ROOT=(
    Path(__file__)
    .resolve()
    .parents[1]
)


def test_joint_count():

    assert JOINT_COUNT == 20


def test_joint_names_unique():

    assert (
        len(
            set(
                CANONICAL_JOINTS
            )
        )
        ==
        JOINT_COUNT
    )


def test_canonical_joint_order():

    assert list(
        CANONICAL_JOINTS
    ) == [

        "left_hip_yaw",
        "left_hip_roll",
        "left_hip_pitch",
        "left_knee",
        "left_ankle_pitch",
        "left_ankle_roll",

        "right_hip_yaw",
        "right_hip_roll",
        "right_hip_pitch",
        "right_knee",
        "right_ankle_pitch",
        "right_ankle_roll",

        "left_shoulder_pitch",
        "left_shoulder_roll",
        "left_elbow",

        "right_shoulder_pitch",
        "right_shoulder_roll",
        "right_elbow",

        "neck_yaw",
        "neck_pitch",
    ]


def test_joint_state_config_enabled():

    text=(
        PACKAGE_ROOT
        .joinpath(
            "config",
            "dashboard_bridge.yaml",
        )
        .read_text()
    )

    assert (
        "enable_joint_state_subscription: true"
        in text
    )

    assert (
        "joint_state_topic: /joint_states"
        in text
    )


def test_no_physical_output():

    fixture=(
        PACKAGE_ROOT
        .joinpath(
            "humanoid_dashboard_bridge",
            "virtual_joint_state_fixture.py",
        )
        .read_text()
    )

    bridge=(
        PACKAGE_ROOT
        .joinpath(
            "humanoid_dashboard_bridge",
            "joint_state_bridge.py",
        )
        .read_text()
    )


    assert (
        "physical_output=true"
        in fixture
    )

    assert (
        '"physical_output":\n                    False'
        in bridge
    )


def test_no_actuator_topic():

    text=(
        PACKAGE_ROOT
        .joinpath(
            "humanoid_dashboard_bridge",
            "virtual_joint_state_fixture.py",
        )
        .read_text()
    )


    assert "/joint_commands" not in text
    assert "/motor_commands" not in text
