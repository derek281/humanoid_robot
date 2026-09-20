"""Unit tests for JointState validation and canonical name mapping."""

from pathlib import Path
import math

from ament_index_python.packages import get_package_share_directory
import pytest
from sensor_msgs.msg import JointState

from humanoid_state_processing.contract_loader import (
    load_and_validate_configuration,
)
from humanoid_state_processing.joint_state_mapper import (
    JointStateErrorCode,
    JointStateMapper,
    JointStateValidationError,
)


def _configuration():
    """Load the installed, contract-validated production configuration."""

    runtime_file = (
        Path(get_package_share_directory("humanoid_state_processing"))
        / "config/state_aggregator.yaml"
    )

    return load_and_validate_configuration(runtime_file)


def _mapper():
    """Construct one mapper from the frozen canonical configuration."""

    configuration = _configuration()

    return JointStateMapper(
        configuration.canonical_joint_order,
        configuration.parameters,
    )


def _valid_message(
    names=None,
    include_effort=False,
):
    """Create a complete finite JointState with a nonzero timestamp."""

    configuration = _configuration()

    source_names = list(
        names
        if names is not None
        else configuration.canonical_joint_order
    )

    message = JointState()
    message.header.stamp.sec = 10
    message.header.stamp.nanosec = 25_000_000
    message.name = source_names

    message.position = [
        float(index)
        for index in range(len(source_names))
    ]

    message.velocity = [
        float(index + 100)
        for index in range(len(source_names))
    ]

    if include_effort:
        message.effort = [
            float(index + 200)
            for index in range(len(source_names))
        ]
    else:
        message.effort = []

    return message


def test_canonical_input_maps_without_reordering():
    """Already canonical input must retain its exact numeric vectors."""

    mapper = _mapper()
    message = _valid_message()

    result = mapper.validate_and_map(message)

    assert result.canonical_joint_names == mapper.canonical_joint_order
    assert result.position == tuple(float(index) for index in range(25))
    assert result.velocity == tuple(
        float(index + 100)
        for index in range(25)
    )

    assert result.effort_valid is False
    assert len(result.effort) == 25
    assert all(math.isnan(value) for value in result.effort)


def test_reversed_input_maps_by_name():
    """Input order must not influence canonical output order."""

    mapper = _mapper()
    source_names = list(reversed(mapper.canonical_joint_order))
    message = _valid_message(names=source_names)

    result = mapper.validate_and_map(message)

    expected_position = tuple(
        float(source_names.index(name))
        for name in mapper.canonical_joint_order
    )

    expected_velocity = tuple(
        float(source_names.index(name) + 100)
        for name in mapper.canonical_joint_order
    )

    assert result.position == expected_position
    assert result.velocity == expected_velocity
    assert result.source_joint_names == tuple(source_names)


def test_complete_effort_maps_by_name_and_is_valid():
    """A complete finite effort array must be accepted and reordered."""

    mapper = _mapper()
    source_names = list(reversed(mapper.canonical_joint_order))
    message = _valid_message(
        names=source_names,
        include_effort=True,
    )

    result = mapper.validate_and_map(message)

    expected_effort = tuple(
        float(source_names.index(name) + 200)
        for name in mapper.canonical_joint_order
    )

    assert result.effort_valid is True
    assert result.effort == expected_effort


def test_both_state_only_wrist_joints_are_preserved():
    """State-only wrist-yaw records remain mandatory canonical entries."""

    mapper = _mapper()
    source_names = list(reversed(mapper.canonical_joint_order))
    message = _valid_message(names=source_names)

    result = mapper.validate_and_map(message)

    left_index = result.canonical_joint_names.index(
        "left_wrist_yaw_joint"
    )
    right_index = result.canonical_joint_names.index(
        "right_wrist_yaw_joint"
    )

    assert result.position[left_index] == float(
        source_names.index("left_wrist_yaw_joint")
    )

    assert result.position[right_index] == float(
        source_names.index("right_wrist_yaw_joint")
    )


def test_zero_timestamp_is_rejected():
    """A zero source timestamp must not enter synchronization caching."""

    mapper = _mapper()
    message = _valid_message()
    message.header.stamp.sec = 0
    message.header.stamp.nanosec = 0

    with pytest.raises(JointStateValidationError) as captured:
        mapper.validate_and_map(message)

    assert captured.value.code == JointStateErrorCode.ZERO_TIMESTAMP


def test_duplicate_name_is_rejected():
    """A duplicate name must be reported before canonical mapping."""

    mapper = _mapper()
    message = _valid_message()
    message.name[1] = message.name[0]

    with pytest.raises(JointStateValidationError) as captured:
        mapper.validate_and_map(message)

    assert (
        captured.value.code
        == JointStateErrorCode.DUPLICATE_JOINT_NAME
    )


def test_unknown_joint_is_rejected():
    """A noncanonical joint must not enter the logical state vector."""

    mapper = _mapper()
    message = _valid_message()
    message.name[-1] = "unknown_test_joint"

    with pytest.raises(JointStateValidationError) as captured:
        mapper.validate_and_map(message)

    assert captured.value.code == JointStateErrorCode.UNKNOWN_JOINT_NAME


def test_short_position_array_is_rejected():
    """Every named joint requires a matching position value."""

    mapper = _mapper()
    message = _valid_message()
    message.position = message.position[:-1]

    with pytest.raises(JointStateValidationError) as captured:
        mapper.validate_and_map(message)

    assert (
        captured.value.code
        == JointStateErrorCode.POSITION_LENGTH_MISMATCH
    )


def test_short_velocity_array_is_rejected():
    """Every named joint requires a matching velocity value."""

    mapper = _mapper()
    message = _valid_message()
    message.velocity = message.velocity[:-1]

    with pytest.raises(JointStateValidationError) as captured:
        mapper.validate_and_map(message)

    assert (
        captured.value.code
        == JointStateErrorCode.VELOCITY_LENGTH_MISMATCH
    )


def test_nonfinite_position_is_rejected():
    """NaN position values must not enter the validated state cache."""

    mapper = _mapper()
    message = _valid_message()
    message.position[4] = math.nan

    with pytest.raises(JointStateValidationError) as captured:
        mapper.validate_and_map(message)

    assert captured.value.code == JointStateErrorCode.NONFINITE_POSITION


def test_nonfinite_velocity_is_rejected():
    """Infinite velocity values must not enter the validated state cache."""

    mapper = _mapper()
    message = _valid_message()
    message.velocity[8] = math.inf

    with pytest.raises(JointStateValidationError) as captured:
        mapper.validate_and_map(message)

    assert captured.value.code == JointStateErrorCode.NONFINITE_VELOCITY


def test_partial_effort_is_rejected():
    """A partial effort array must not be mixed with fabricated values."""

    mapper = _mapper()
    message = _valid_message()
    message.effort = [0.0] * 24

    with pytest.raises(JointStateValidationError) as captured:
        mapper.validate_and_map(message)

    assert (
        captured.value.code
        == JointStateErrorCode.EFFORT_LENGTH_MISMATCH
    )


def test_nonfinite_effort_is_rejected():
    """Complete effort input is valid only when every value is finite."""

    mapper = _mapper()
    message = _valid_message(include_effort=True)
    message.effort[3] = math.nan

    with pytest.raises(JointStateValidationError) as captured:
        mapper.validate_and_map(message)

    assert captured.value.code == JointStateErrorCode.NONFINITE_EFFORT

def test_all_nan_effort_is_treated_as_unavailable():
    """All-NaN effort from JointStateBroadcaster means unavailable effort."""

    import math

    from sensor_msgs.msg import JointState

    canonical_names = [
        "left_hip_pitch_joint",
        "left_hip_roll_joint",
        "left_hip_yaw_joint",
        "left_knee_joint",
        "left_ankle_pitch_joint",
        "left_ankle_roll_joint",
        "right_hip_pitch_joint",
        "right_hip_roll_joint",
        "right_hip_yaw_joint",
        "right_knee_joint",
        "right_ankle_pitch_joint",
        "right_ankle_roll_joint",
        "left_shoulder_pitch_joint",
        "left_shoulder_roll_joint",
        "left_shoulder_yaw_joint",
        "left_elbow_joint",
        "left_wrist_yaw_joint",
        "right_shoulder_pitch_joint",
        "right_shoulder_roll_joint",
        "right_shoulder_yaw_joint",
        "right_elbow_joint",
        "right_wrist_yaw_joint",
        "waist_yaw_joint",
        "neck_yaw_joint",
        "neck_pitch_joint",
    ]

    parameters = {
        "expected_joint_count": 25,
        "reject_empty_joint_names": True,
        "reject_duplicate_joint_names": True,
        "reject_unknown_joint_names": True,
        "reject_missing_canonical_joint_names": True,
        "require_position_for_every_joint": True,
        "require_velocity_for_every_joint": True,
        "require_finite_positions": True,
        "require_finite_velocities": True,
        "reject_partial_position_array": True,
        "reject_partial_velocity_array": True,
        "effort_input_policy": "all_valid_or_unavailable",
        "allow_empty_effort_input": True,
        "require_exact_effort_count_when_present": True,
        "require_finite_effort_when_present": True,
        "invalid_effort_output_policy": "nan",
    }

    mapper = JointStateMapper(
        canonical_joint_names=canonical_names,
        parameters=parameters,
    )

    msg = JointState()
    msg.name = list(canonical_names)
    msg.position = [0.0] * 25
    msg.velocity = [0.0] * 25
    msg.effort = [math.nan] * 25

    result = mapper.validate_and_map(msg)

    assert result.effort_valid is False
    assert len(result.effort) == 25
    assert all(math.isnan(value) for value in result.effort)

