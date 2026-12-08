"""Tests for the fixed-rate HumanoidState publication timer."""

from dataclasses import replace
from pathlib import Path
import math

from ament_index_python.packages import get_package_share_directory
from humanoid_control_msgs.msg import HumanoidState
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
from humanoid_state_processing.humanoid_state_snapshot_builder import (
    SnapshotBuildError,
    SnapshotBuildErrorCode,
    UINT64_MAX,
)


class CapturingPublisher:
    """Capture published messages without requiring a ROS subscriber."""

    def __init__(self):
        self.messages = []

    def publish(self, message):
        self.messages.append(message)


def _configuration():
    """Load the installed validated production configuration."""

    runtime_file = (
        Path(get_package_share_directory("humanoid_state_processing"))
        / "config/state_aggregator.yaml"
    )

    return load_and_validate_configuration(runtime_file)


@pytest.fixture
def node():
    """Create one isolated aggregator node for every timer test."""

    context = Context()
    # The constructor and injected timer timestamps must use the same epoch.
    rclpy.init(args=["--ros-args", "-p", "use_sim_time:=true"], context=context)

    created_node = HumanoidStateAggregator(
        configuration=_configuration(),
        context=context,
    )

    created_node._state_publisher = CapturingPublisher()

    yield created_node

    created_node.destroy_node()
    rclpy.shutdown(context=context)


def _set_timer_time(monkeypatch, node, time_nanoseconds):
    """Inject one deterministic ROS-time value into the timer."""

    monkeypatch.setattr(
        node,
        "_current_ros_time_nanoseconds",
        lambda: time_nanoseconds,
    )


def _valid_joint_message(configuration, stamp_nanoseconds):
    """Create a complete shuffled valid JointState source message."""

    canonical = configuration.canonical_joint_order
    source_names = tuple(reversed(canonical))

    canonical_index = {
        name: index
        for index, name in enumerate(canonical)
    }

    message = JointState()
    message.header.stamp.sec = (
        stamp_nanoseconds // 1_000_000_000
    )
    message.header.stamp.nanosec = (
        stamp_nanoseconds % 1_000_000_000
    )
    message.name = list(source_names)

    message.position = [
        float(canonical_index[name]) + 0.25
        for name in source_names
    ]

    message.velocity = [
        float(canonical_index[name]) + 100.0
        for name in source_names
    ]

    message.effort = []

    return message


def _valid_imu_message(stamp_nanoseconds):
    """Create one valid pelvis IMU source message."""

    message = Imu()
    message.header.stamp.sec = (
        stamp_nanoseconds // 1_000_000_000
    )
    message.header.stamp.nanosec = (
        stamp_nanoseconds % 1_000_000_000
    )
    message.header.frame_id = "pelvis_link"

    message.orientation.w = 1.0
    message.angular_velocity.x = 0.1
    message.angular_velocity.y = -0.2
    message.angular_velocity.z = 0.3
    message.linear_acceleration.z = 9.81

    return message


def _cache_valid_sources(
    node,
    joint_stamp_nanoseconds,
    imu_stamp_nanoseconds,
):
    """Send one valid record through each input callback."""

    node._on_joint_state(
        _valid_joint_message(
            node.configuration,
            joint_stamp_nanoseconds,
        )
    )

    node._on_pelvis_imu(
        _valid_imu_message(
            imu_stamp_nanoseconds,
        )
    )


def test_startup_missing_sources_publishes_explicit_invalid_state(
    node,
    monkeypatch,
):
    """Startup policy must publish a complete invalid snapshot."""

    _set_timer_time(
        monkeypatch,
        node,
        1_000_000_000,
    )

    initial_sequence = node.next_output_sequence
    initial_counters = node.diagnostics_tracker.snapshot()

    node._on_state_timer()

    assert len(node._state_publisher.messages) == 1

    message = node._state_publisher.messages[0]

    assert isinstance(message, HumanoidState)
    assert message.sequence == initial_sequence
    assert message.joint_state_valid is False
    assert message.imu_valid is False
    assert message.synchronized is False
    assert all(math.isnan(value) for value in message.position)
    assert math.isnan(message.pelvis_orientation.w)

    counters = node.diagnostics_tracker.snapshot()

    assert (
        counters.time_observations_total
        == initial_counters.time_observations_total + 1
    )
    assert counters.synchronization_decisions_total == 1
    assert counters.publications_total == 1
    assert counters.invalid_publications == 1
    assert node.next_output_sequence == initial_sequence + 1


def test_valid_sources_publish_synchronized_state(node, monkeypatch):
    """Fresh sources inside skew must publish one synchronized state."""

    _cache_valid_sources(
        node,
        joint_stamp_nanoseconds=10_000_000_000,
        imu_stamp_nanoseconds=10_020_000_000,
    )

    _set_timer_time(
        monkeypatch,
        node,
        10_100_000_000,
    )

    node._on_state_timer()

    assert len(node._state_publisher.messages) == 1

    message = node._state_publisher.messages[0]

    assert message.joint_state_valid is True
    assert message.imu_valid is True
    assert message.synchronized is True
    assert message.position[0] == 0.25
    assert message.position[24] == 24.25
    assert message.pelvis_orientation.w == 1.0
    assert message.header.stamp.sec == 10
    assert message.header.stamp.nanosec == 20_000_000


def test_latest_source_stamp_becomes_output_stamp(node, monkeypatch):
    """The header must use the latest available source timestamp."""

    _cache_valid_sources(
        node,
        joint_stamp_nanoseconds=20_040_000_000,
        imu_stamp_nanoseconds=20_010_000_000,
    )

    _set_timer_time(
        monkeypatch,
        node,
        20_100_000_000,
    )

    node._on_state_timer()

    message = node._state_publisher.messages[0]

    assert message.header.stamp.sec == 20
    assert message.header.stamp.nanosec == 40_000_000
    assert message.joint_stamp.nanosec == 40_000_000
    assert message.imu_stamp.nanosec == 10_000_000


def test_excessive_skew_publishes_invalid_synchronization(
    node,
    monkeypatch,
):
    """Fresh individual sources can publish with synchronized false."""

    _cache_valid_sources(
        node,
        joint_stamp_nanoseconds=10_000_000_000,
        imu_stamp_nanoseconds=10_060_000_000,
    )

    _set_timer_time(
        monkeypatch,
        node,
        10_100_000_000,
    )

    node._on_state_timer()

    message = node._state_publisher.messages[0]

    assert message.joint_state_valid is True
    assert message.imu_valid is True
    assert message.synchronized is False
    assert message.source_skew_sec == pytest.approx(0.06)

    counters = node.diagnostics_tracker.snapshot()

    assert counters.invalid_publications == 1
    assert counters.synchronized_publications == 0


def test_successful_publication_advances_sequence_once(
    node,
    monkeypatch,
):
    """One successful publication must consume one sequence value."""

    _set_timer_time(
        monkeypatch,
        node,
        1_000_000_000,
    )

    initial_sequence = node.next_output_sequence

    node._on_state_timer()

    assert (
        node._state_publisher.messages[0].sequence
        == initial_sequence
    )
    assert node.next_output_sequence == initial_sequence + 1


def test_two_publications_have_consecutive_sequences(
    node,
    monkeypatch,
):
    """Consecutive published snapshots must have consecutive IDs."""

    times = iter(
        [
            1_000_000_000,
            1_010_000_000,
        ]
    )

    monkeypatch.setattr(
        node,
        "_current_ros_time_nanoseconds",
        lambda: next(times),
    )

    node._on_state_timer()
    node._on_state_timer()

    sequences = [
        message.sequence
        for message in node._state_publisher.messages
    ]

    assert sequences == [0, 1]
    assert node.next_output_sequence == 2


def test_uint64_sequence_wraps_after_maximum(node, monkeypatch):
    """Publication at UINT64_MAX must make the next sequence zero."""

    node._next_output_sequence = UINT64_MAX

    _set_timer_time(
        monkeypatch,
        node,
        1_000_000_000,
    )

    node._on_state_timer()

    assert (
        node._state_publisher.messages[0].sequence
        == UINT64_MAX
    )
    assert node.next_output_sequence == 0


def test_suppressed_decision_does_not_publish_or_advance(
    node,
    monkeypatch,
):
    """A no-publish policy decision must preserve the sequence."""

    original_decider = node.synchronization_decider

    class SuppressingDecider:
        def decide(self, **kwargs):
            decision = original_decider.decide(**kwargs)
            return replace(
                decision,
                should_publish=False,
            )

    node._synchronization_decider = SuppressingDecider()

    _set_timer_time(
        monkeypatch,
        node,
        3_000_000_000,
    )

    initial_sequence = node.next_output_sequence

    node._on_state_timer()

    counters = node.diagnostics_tracker.snapshot()

    assert node._state_publisher.messages == []
    assert counters.suppressed_publications == 1
    assert counters.publications_total == 0
    assert node.next_output_sequence == initial_sequence


def test_snapshot_build_error_is_recorded_without_publication(
    node,
    monkeypatch,
):
    """Expected builder failures must not consume sequence values."""

    class FailingBuilder:
        def build(self, **kwargs):
            raise SnapshotBuildError(
                SnapshotBuildErrorCode.DECISION_TIME_MISMATCH,
                "timer test failure",
            )

    node._snapshot_builder = FailingBuilder()

    _set_timer_time(
        monkeypatch,
        node,
        1_000_000_000,
    )

    initial_sequence = node.next_output_sequence

    node._on_state_timer()

    counters = node.diagnostics_tracker.snapshot()

    assert node._state_publisher.messages == []
    assert counters.snapshot_build_errors_total == 1
    assert counters.internal_error_active is True
    assert node.next_output_sequence == initial_sequence


def test_backward_time_jump_clears_sources_before_decision(
    node,
    monkeypatch,
):
    """A clock reset must prevent pre-reset records from publication."""

    _cache_valid_sources(
        node,
        joint_stamp_nanoseconds=99_990_000_000,
        imu_stamp_nanoseconds=99_995_000_000,
    )

    times = iter(
        [
            100_000_000_000,
            1_000_000_000,
        ]
    )

    monkeypatch.setattr(
        node,
        "_current_ros_time_nanoseconds",
        lambda: next(times),
    )

    node._on_state_timer()
    node._on_state_timer()

    first = node._state_publisher.messages[0]
    second = node._state_publisher.messages[1]

    assert first.synchronized is True
    assert second.joint_state_valid is False
    assert second.imu_valid is False
    assert second.synchronized is False

    snapshot = node.source_cache.snapshot()
    counters = node.diagnostics_tracker.snapshot()

    assert snapshot.epoch_id == 1
    assert snapshot.joint_state is None
    assert snapshot.pelvis_imu is None
    assert counters.time_resets_total == 1


def test_sequence_continues_across_clock_reset(node, monkeypatch):
    """A simulation reset must not reset process-lifetime sequence."""

    _cache_valid_sources(
        node,
        joint_stamp_nanoseconds=99_990_000_000,
        imu_stamp_nanoseconds=99_995_000_000,
    )

    times = iter(
        [
            100_000_000_000,
            1_000_000_000,
        ]
    )

    monkeypatch.setattr(
        node,
        "_current_ros_time_nanoseconds",
        lambda: next(times),
    )

    node._on_state_timer()
    node._on_state_timer()

    sequences = [
        message.sequence
        for message in node._state_publisher.messages
    ]

    assert sequences == [0, 1]
    assert node.next_output_sequence == 2


def test_state_timer_does_not_publish_diagnostics(node, monkeypatch):
    """State timer must use only the HumanoidState publisher."""

    class FailingDiagnosticsPublisher:
        def publish(self, message):
            raise AssertionError(
                "state timer attempted diagnostic publication"
            )

    node._diagnostics_publisher = FailingDiagnosticsPublisher()

    _set_timer_time(
        monkeypatch,
        node,
        1_000_000_000,
    )

    node._on_state_timer()

    assert len(node._state_publisher.messages) == 1


def test_time_and_decision_counters_increment_once_per_cycle(
    node,
    monkeypatch,
):
    """One timer cycle must produce one time and one decision event."""

    before = node.diagnostics_tracker.snapshot()

    _set_timer_time(
        monkeypatch,
        node,
        1_000_000_000,
    )

    node._on_state_timer()

    after = node.diagnostics_tracker.snapshot()

    assert (
        after.time_observations_total
        == before.time_observations_total + 1
    )

    assert (
        after.synchronization_decisions_total
        == before.synchronization_decisions_total + 1
    )

    assert after.publications_total == before.publications_total + 1
