"""Tests for aggregator JointState and pelvis-IMU input callbacks."""

from pathlib import Path
import math

from ament_index_python.packages import get_package_share_directory
import pytest
import rclpy
from rclpy.context import Context
from sensor_msgs.msg import Imu, JointState

from humanoid_state_processing.contract_loader import (
    load_and_validate_configuration,
)
from humanoid_state_processing.humanoid_state_aggregator import (
    HumanoidStateAggregator,
)


def _configuration():
    """Load the installed validated production configuration."""

    runtime_file = (
        Path(get_package_share_directory("humanoid_state_processing"))
        / "config/state_aggregator.yaml"
    )

    return load_and_validate_configuration(runtime_file)


@pytest.fixture
def node():
    """Create one isolated node for each callback test."""

    context = Context()
    rclpy.init(args=[], context=context)

    created_node = HumanoidStateAggregator(
        configuration=_configuration(),
        context=context,
    )

    yield created_node

    created_node.destroy_node()
    rclpy.shutdown(context=context)


def _valid_joint_message(configuration):
    """Create a complete shuffled JointState message."""

    canonical = configuration.canonical_joint_order
    source_names = tuple(reversed(canonical))

    message = JointState()
    message.header.stamp.sec = 10
    message.header.stamp.nanosec = 25_000_000
    message.name = list(source_names)

    canonical_index = {
        name: index
        for index, name in enumerate(canonical)
    }

    message.position = [
        float(canonical_index[name]) + 0.25
        for name in source_names
    ]

    message.velocity = [
        float(canonical_index[name]) + 100.0
        for name in source_names
    ]

    message.effort = [
        float(canonical_index[name]) + 200.0
        for name in source_names
    ]

    return message


def _valid_imu_message():
    """Create one finite pelvis IMU inside quaternion tolerance."""

    message = Imu()
    message.header.stamp.sec = 10
    message.header.stamp.nanosec = 30_000_000
    message.header.frame_id = "pelvis_link"

    message.orientation.x = 0.0
    message.orientation.y = 0.0
    message.orientation.z = 0.0
    message.orientation.w = 1.005

    message.angular_velocity.x = 0.1
    message.angular_velocity.y = -0.2
    message.angular_velocity.z = 0.3

    message.linear_acceleration.x = 0.0
    message.linear_acceleration.y = 0.0
    message.linear_acceleration.z = 9.81

    return message


def test_valid_joint_callback_maps_and_caches_canonical_record(node):
    """A shuffled valid JointState must be cached canonically."""

    message = _valid_joint_message(node.configuration)

    node._on_joint_state(message)

    snapshot = node.source_cache.snapshot()
    record = snapshot.joint_state

    assert record is not None

    assert (
        record.canonical_joint_names
        == node.configuration.canonical_joint_order
    )

    assert record.position == tuple(
        float(index) + 0.25
        for index in range(25)
    )

    assert record.velocity == tuple(
        float(index) + 100.0
        for index in range(25)
    )

    assert record.effort == tuple(
        float(index) + 200.0
        for index in range(25)
    )

    assert record.effort_valid is True


def test_valid_joint_callback_updates_accept_counters(node):
    """An accepted joint callback increments received and accepted."""

    node._on_joint_state(
        _valid_joint_message(node.configuration)
    )

    counters = node.diagnostics_tracker.snapshot()

    assert counters.joint_messages_received == 1
    assert counters.joint_messages_accepted == 1
    assert counters.joint_messages_rejected == 0


def test_invalid_joint_records_rejection_and_leaves_cache_empty(node):
    """A duplicate joint name must be rejected before cache storage."""

    message = _valid_joint_message(node.configuration)
    message.name[1] = message.name[0]

    node._on_joint_state(message)

    cache = node.source_cache.snapshot()
    counters = node.diagnostics_tracker.snapshot()

    assert cache.joint_state is None
    assert counters.joint_messages_received == 1
    assert counters.joint_messages_accepted == 0
    assert counters.joint_messages_rejected == 1

    assert counters.joint_rejection_counts == (
        ("duplicate_joint_name", 1),
    )

    assert (
        counters.last_joint_error_code
        == "duplicate_joint_name"
    )


def test_invalid_joint_does_not_erase_last_valid_record(node):
    """A rejected joint callback must preserve the prior valid cache."""

    valid = _valid_joint_message(node.configuration)
    node._on_joint_state(valid)

    before = node.source_cache.snapshot().joint_state

    invalid = _valid_joint_message(node.configuration)
    invalid.name[1] = invalid.name[0]
    node._on_joint_state(invalid)

    after = node.source_cache.snapshot().joint_state
    counters = node.diagnostics_tracker.snapshot()

    assert after is before
    assert counters.joint_messages_received == 2
    assert counters.joint_messages_accepted == 1
    assert counters.joint_messages_rejected == 1


def test_valid_imu_callback_normalizes_and_caches_record(node):
    """A valid IMU must be normalized before entering the cache."""

    node._on_pelvis_imu(_valid_imu_message())

    snapshot = node.source_cache.snapshot()
    record = snapshot.pelvis_imu

    assert record is not None
    assert record.frame_id == "pelvis_link"

    norm = math.sqrt(
        sum(
            value * value
            for value in record.orientation_xyzw
        )
    )

    assert math.isclose(
        record.source_quaternion_norm,
        1.005,
        rel_tol=0.0,
        abs_tol=1.0e-12,
    )

    assert math.isclose(
        norm,
        1.0,
        rel_tol=0.0,
        abs_tol=1.0e-12,
    )

    assert record.quaternion_was_normalized is True


def test_valid_imu_callback_updates_accept_counters(node):
    """An accepted IMU callback increments received and accepted."""

    node._on_pelvis_imu(_valid_imu_message())

    counters = node.diagnostics_tracker.snapshot()

    assert counters.imu_messages_received == 1
    assert counters.imu_messages_accepted == 1
    assert counters.imu_messages_rejected == 0


def test_invalid_imu_records_rejection_and_leaves_cache_empty(node):
    """An unexpected IMU frame must be rejected before cache storage."""

    message = _valid_imu_message()
    message.header.frame_id = "imu_link"

    node._on_pelvis_imu(message)

    cache = node.source_cache.snapshot()
    counters = node.diagnostics_tracker.snapshot()

    assert cache.pelvis_imu is None
    assert counters.imu_messages_received == 1
    assert counters.imu_messages_accepted == 0
    assert counters.imu_messages_rejected == 1

    assert counters.imu_rejection_counts == (
        ("unexpected_frame_id", 1),
    )

    assert (
        counters.last_imu_error_code
        == "unexpected_frame_id"
    )


def test_invalid_imu_does_not_erase_last_valid_record(node):
    """A rejected IMU callback must preserve the prior valid cache."""

    valid = _valid_imu_message()
    node._on_pelvis_imu(valid)

    before = node.source_cache.snapshot().pelvis_imu

    invalid = _valid_imu_message()
    invalid.orientation.x = 0.0
    invalid.orientation.y = 0.0
    invalid.orientation.z = 0.0
    invalid.orientation.w = 0.0

    node._on_pelvis_imu(invalid)

    after = node.source_cache.snapshot().pelvis_imu
    counters = node.diagnostics_tracker.snapshot()

    assert after is before
    assert counters.imu_messages_received == 2
    assert counters.imu_messages_accepted == 1
    assert counters.imu_messages_rejected == 1

    assert counters.imu_rejection_counts == (
        ("zero_quaternion_norm", 1),
    )


def test_callbacks_do_not_mutate_source_messages(node):
    """Validators must produce records without modifying ROS inputs."""

    joint = _valid_joint_message(node.configuration)
    imu = _valid_imu_message()

    original_joint_names = list(joint.name)
    original_joint_positions = list(joint.position)
    original_imu_w = imu.orientation.w

    node._on_joint_state(joint)
    node._on_pelvis_imu(imu)

    assert list(joint.name) == original_joint_names
    assert list(joint.position) == original_joint_positions
    assert imu.orientation.w == original_imu_w

    cached_imu = node.source_cache.snapshot().pelvis_imu
    assert cached_imu.orientation_xyzw[3] == 1.0


def test_input_callbacks_do_not_advance_ros_time_epoch(node):
    """Input receipt must not replace source time with callback time."""

    before_cache = node.source_cache.snapshot()
    before_counters = node.diagnostics_tracker.snapshot()

    node._on_joint_state(
        _valid_joint_message(node.configuration)
    )
    node._on_pelvis_imu(_valid_imu_message())

    after_cache = node.source_cache.snapshot()
    after_counters = node.diagnostics_tracker.snapshot()

    assert (
        after_cache.effective_time_nanoseconds
        == before_cache.effective_time_nanoseconds
    )

    assert (
        after_cache.epoch_start_nanoseconds
        == before_cache.epoch_start_nanoseconds
    )

    assert after_cache.epoch_id == before_cache.epoch_id

    assert (
        after_counters.time_observations_total
        == before_counters.time_observations_total
    )

    assert after_counters.synchronization_decisions_total == 0
    assert after_counters.publications_total == 0
