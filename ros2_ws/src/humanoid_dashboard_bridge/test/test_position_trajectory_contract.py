import math

import pytest

from humanoid_dashboard_bridge.position_trajectory_contract import (
    PASSIVE_STATE_ONLY_JOINTS,
    POSITION_COMMAND_JOINTS,
    POSITION_COMMAND_JOINT_COUNT,
    POSITION_LIMITS_RAD,
    validate_position_trajectory_command,
)


def valid_names():

    return list(
        POSITION_COMMAND_JOINTS
    )


def valid_positions():

    return [
        0.0
        for _ in
        POSITION_COMMAND_JOINTS
    ]


def expect_rejected(
    *,
    names=None,
    positions=None,
    duration=1.0,
    message=None,
):

    with pytest.raises(
        ValueError,
        match=message,
    ):

        validate_position_trajectory_command(
            joint_names=(
                valid_names()
                if names is None
                else names
            ),

            positions=(
                valid_positions()
                if positions is None
                else positions
            ),

            transition_duration_sec=
                duration,
        )


def test_contract_has_23_unique_command_joints():

    assert (
        POSITION_COMMAND_JOINT_COUNT
        ==
        23
    )

    assert (
        len(
            set(
                POSITION_COMMAND_JOINTS
            )
        )
        ==
        23
    )

    assert (
        set(
            POSITION_LIMITS_RAD
        )
        ==
        set(
            POSITION_COMMAND_JOINTS
        )
    )


def test_valid_zero_pose_is_accepted():

    result = (
        validate_position_trajectory_command(
            joint_names=
                valid_names(),

            positions=
                valid_positions(),

            transition_duration_sec=
                1.0,
        )
    )

    assert (
        result["joint_names"]
        ==
        list(
            POSITION_COMMAND_JOINTS
        )
    )

    assert (
        len(
            result["positions"]
        )
        ==
        23
    )

    assert (
        result[
            "transition_duration_sec"
        ]
        ==
        1.0
    )


def test_22_joint_goal_rejected():

    expect_rejected(
        names=
            valid_names()[:-1],

        positions=
            valid_positions()[:-1],

        message=
            "exactly 23 joint names",
    )


def test_position_count_mismatch_rejected():

    expect_rejected(
        positions=
            valid_positions()[:-1],

        message=
            "exactly 23 positions",
    )


def test_duplicate_joint_rejected():

    names = valid_names()

    names[-1] = names[-2]

    expect_rejected(
        names=names,

        message=
            "duplicate joint",
    )


def test_unknown_joint_rejected():

    names = valid_names()

    names[-1] = (
        "not_a_real_joint"
    )

    expect_rejected(
        names=names,

        message=
            "unknown command joint",
    )


def test_passive_wrist_rejected():

    names = valid_names()

    names[-1] = sorted(
        PASSIVE_STATE_ONLY_JOINTS
    )[0]

    expect_rejected(
        names=names,

        message=
            "state-only wrist",
    )


def test_wrong_order_rejected():

    names = valid_names()

    names[0], names[1] = (
        names[1],
        names[0],
    )

    expect_rejected(
        names=names,

        message=
            "controller order",
    )


def test_nan_position_rejected():

    values = valid_positions()

    values[0] = math.nan

    expect_rejected(
        positions=values,

        message=
            "position must be finite",
    )


def test_inf_position_rejected():

    values = valid_positions()

    values[0] = math.inf

    expect_rejected(
        positions=values,

        message=
            "position must be finite",
    )


def test_upper_limit_rejected():

    values = valid_positions()

    name = (
        POSITION_COMMAND_JOINTS[
            0
        ]
    )

    maximum = (
        POSITION_LIMITS_RAD[
            name
        ][1]
    )

    values[0] = (
        maximum
        +
        0.001
    )

    expect_rejected(
        positions=values,

        message=
            "above maximum",
    )


def test_lower_limit_rejected():

    values = valid_positions()

    name = (
        POSITION_COMMAND_JOINTS[
            0
        ]
    )

    minimum = (
        POSITION_LIMITS_RAD[
            name
        ][0]
    )

    values[0] = (
        minimum
        -
        0.001
    )

    expect_rejected(
        positions=values,

        message=
            "below minimum",
    )


@pytest.mark.parametrize(
    "duration",
    [
        0.0,
        -1.0,
        math.nan,
        math.inf,
    ],
)
def test_invalid_duration_rejected(
    duration,
):

    expect_rejected(
        duration=duration,

        message=
            "duration must be finite and > 0",
    )


def test_elbow_limits_include_mjcf_reference_offset():
    values = valid_positions()
    values[POSITION_COMMAND_JOINTS.index('right_elbow_joint')] = 0.045052
    values[POSITION_COMMAND_JOINTS.index('left_elbow_joint')] = -0.045052
    validate_position_trajectory_command(joint_names=valid_names(), positions=values, transition_duration_sec=2.0)
    assert POSITION_LIMITS_RAD['right_elbow_joint'] == (-1.654602, 0.785398)
    assert POSITION_LIMITS_RAD['left_elbow_joint'] == (-0.785398, 1.654602)
