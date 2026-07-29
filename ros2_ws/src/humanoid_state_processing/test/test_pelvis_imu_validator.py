"""Unit tests for raw pelvis IMU validation and normalization."""

from pathlib import Path
import math

from ament_index_python.packages import get_package_share_directory
import pytest
from sensor_msgs.msg import Imu
from std_msgs.msg import Header

from humanoid_state_processing.contract_loader import (
    load_and_validate_configuration,
)
from humanoid_state_processing.pelvis_imu_validator import (
    PelvisImuErrorCode,
    PelvisImuValidationError,
    PelvisImuValidator,
)


def _configuration():
    """Load the installed contract-validated production configuration."""

    runtime_file = (
        Path(get_package_share_directory("humanoid_state_processing"))
        / "config/state_aggregator.yaml"
    )

    return load_and_validate_configuration(runtime_file)


def _validator():
    """Construct the validator from the frozen runtime policy."""

    return PelvisImuValidator(_configuration().parameters)


def _valid_message(
    quaternion=(0.0, 0.0, 0.0, 1.0),
):
    """Create one complete finite pelvis IMU message."""

    message = Imu()
    message.header.stamp.sec = 10
    message.header.stamp.nanosec = 25_000_000
    message.header.frame_id = "pelvis_link"

    (
        message.orientation.x,
        message.orientation.y,
        message.orientation.z,
        message.orientation.w,
    ) = quaternion

    message.angular_velocity.x = 0.1
    message.angular_velocity.y = -0.2
    message.angular_velocity.z = 0.3

    message.linear_acceleration.x = 0.0
    message.linear_acceleration.y = 0.0
    message.linear_acceleration.z = 9.81

    return message


def test_valid_unit_quaternion_is_accepted():
    """A complete unit-quaternion pelvis IMU must pass unchanged."""

    validator = _validator()
    message = _valid_message()

    result = validator.validate(message)

    assert result.stamp_sec == 10
    assert result.stamp_nanosec == 25_000_000
    assert result.stamp_nanoseconds == 10_025_000_000
    assert result.frame_id == "pelvis_link"
    assert result.orientation_xyzw == (0.0, 0.0, 0.0, 1.0)
    assert result.source_quaternion_norm == 1.0
    assert result.quaternion_was_normalized is False
    assert result.angular_velocity_xyz == (0.1, -0.2, 0.3)
    assert result.linear_acceleration_xyz == (0.0, 0.0, 9.81)


def test_slight_norm_error_is_normalized():
    """A quaternion inside tolerance must be converted to unit norm."""

    validator = _validator()
    message = _valid_message(
        quaternion=(0.0, 0.0, 0.0, 1.005)
    )

    result = validator.validate(message)

    normalized_norm = math.sqrt(
        sum(
            value * value
            for value in result.orientation_xyzw
        )
    )

    assert math.isclose(
        result.source_quaternion_norm,
        1.005,
        rel_tol=0.0,
        abs_tol=1.0e-12,
    )

    assert math.isclose(
        normalized_norm,
        1.0,
        rel_tol=0.0,
        abs_tol=1.0e-12,
    )

    assert result.orientation_xyzw == (0.0, 0.0, 0.0, 1.0)
    assert result.quaternion_was_normalized is True
    assert message.orientation.w == 1.005


def test_wrong_message_type_is_rejected():
    """A non-Imu ROS message must receive a deterministic error code."""

    validator = _validator()

    with pytest.raises(PelvisImuValidationError) as captured:
        validator.validate(Header())

    assert captured.value.code == PelvisImuErrorCode.WRONG_MESSAGE_TYPE


def test_zero_timestamp_is_rejected():
    """A zero IMU timestamp must not enter the synchronization cache."""

    validator = _validator()
    message = _valid_message()
    message.header.stamp.sec = 0
    message.header.stamp.nanosec = 0

    with pytest.raises(PelvisImuValidationError) as captured:
        validator.validate(message)

    assert captured.value.code == PelvisImuErrorCode.ZERO_TIMESTAMP


def test_negative_timestamp_is_rejected():
    """Negative ROS source time must be rejected."""

    validator = _validator()
    message = _valid_message()
    message.header.stamp.sec = -1

    with pytest.raises(PelvisImuValidationError) as captured:
        validator.validate(message)

    assert captured.value.code == PelvisImuErrorCode.NEGATIVE_TIMESTAMP


def test_empty_frame_is_rejected():
    """An empty frame is forbidden by the Layer 03-01 contract."""

    validator = _validator()
    message = _valid_message()
    message.header.frame_id = ""

    with pytest.raises(PelvisImuValidationError) as captured:
        validator.validate(message)

    assert captured.value.code == PelvisImuErrorCode.EMPTY_FRAME_ID


def test_wrong_frame_is_rejected():
    """Layer 03-01 must not silently transform another IMU frame."""

    validator = _validator()
    message = _valid_message()
    message.header.frame_id = "imu_link"

    with pytest.raises(PelvisImuValidationError) as captured:
        validator.validate(message)

    assert captured.value.code == PelvisImuErrorCode.UNEXPECTED_FRAME_ID


def test_nonfinite_quaternion_is_rejected():
    """NaN quaternion components must not enter state synchronization."""

    validator = _validator()
    message = _valid_message()
    message.orientation.x = math.nan

    with pytest.raises(PelvisImuValidationError) as captured:
        validator.validate(message)

    assert (
        captured.value.code
        == PelvisImuErrorCode.NONFINITE_QUATERNION
    )


def test_zero_quaternion_is_rejected():
    """A zero quaternion cannot represent pelvis orientation."""

    validator = _validator()
    message = _valid_message(
        quaternion=(0.0, 0.0, 0.0, 0.0)
    )

    with pytest.raises(PelvisImuValidationError) as captured:
        validator.validate(message)

    assert (
        captured.value.code
        == PelvisImuErrorCode.ZERO_QUATERNION_NORM
    )


def test_quaternion_outside_tolerance_is_rejected():
    """A quaternion whose norm differs too much from one must stop."""

    validator = _validator()
    message = _valid_message(
        quaternion=(0.0, 0.0, 0.0, 1.02)
    )

    with pytest.raises(PelvisImuValidationError) as captured:
        validator.validate(message)

    assert (
        captured.value.code
        == PelvisImuErrorCode.QUATERNION_NORM_OUT_OF_RANGE
    )


def test_nonfinite_angular_velocity_is_rejected():
    """Infinite gyroscope values must not enter the validated cache."""

    validator = _validator()
    message = _valid_message()
    message.angular_velocity.y = math.inf

    with pytest.raises(PelvisImuValidationError) as captured:
        validator.validate(message)

    assert (
        captured.value.code
        == PelvisImuErrorCode.NONFINITE_ANGULAR_VELOCITY
    )


def test_nonfinite_linear_acceleration_is_rejected():
    """NaN accelerometer values must not enter the validated cache."""

    validator = _validator()
    message = _valid_message()
    message.linear_acceleration.z = math.nan

    with pytest.raises(PelvisImuValidationError) as captured:
        validator.validate(message)

    assert (
        captured.value.code
        == PelvisImuErrorCode.NONFINITE_LINEAR_ACCELERATION
    )
