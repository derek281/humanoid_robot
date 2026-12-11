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


def _mapper(**parameter_overrides):
    """Construct one mapper from the frozen canonical configuration."""

    configuration = _configuration()

    return JointStateMapper(
        configuration.canonical_joint_order,
        {**configuration.parameters, **parameter_overrides},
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


def test_nonfinite_effort_is_rejected_when_required():
    """Strict effort validation rejects a non-finite effort sample."""

    mapper = _mapper(require_finite_effort_when_present=True)
    message = _valid_message(include_effort=True)
    message.effort[3] = math.nan

    with pytest.raises(JointStateValidationError) as captured:
        mapper.validate_and_map(message)

    assert captured.value.code == JointStateErrorCode.NONFINITE_EFFORT


def test_position_runtime_preserves_mixed_effort_as_unavailable():
    """An invalid effort sample does not discard finite positions and velocities."""

    message = _valid_message(include_effort=True)
    message.effort[3] = math.nan

    result = _mapper().validate_and_map(message)

    assert result.effort_valid is False
    assert math.isnan(result.effort[3])
    assert result.effort[4] == message.effort[4]
    assert result.position == tuple(message.position)
    assert result.velocity == tuple(message.velocity)


def test_all_nan_effort_is_treated_as_unavailable():
    """A full NaN vector represents an unavailable effort channel."""

    message = _valid_message(include_effort=True)
    message.effort = [math.nan] * len(message.name)

    result = _mapper(require_finite_effort_when_present=True).validate_and_map(message)

    assert result.effort_valid is False
    assert len(result.effort) == len(message.name)
    assert all(math.isnan(value) for value in result.effort)
