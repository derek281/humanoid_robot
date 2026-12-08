"""Tests for DiagnosticArray publication by the aggregator node."""

from pathlib import Path

from ament_index_python.packages import get_package_share_directory
from diagnostic_msgs.msg import (
    DiagnosticArray,
    DiagnosticStatus,
)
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
)


class CapturingPublisher:
    """Capture messages published by one node endpoint."""

    def __init__(self):
        self.messages = []

    def publish(self, message):
        self.messages.append(message)


class FailingPublisher:
    """Fail if an isolated timer uses the wrong publisher."""

    def publish(self, message):
        raise AssertionError(
            f"unexpected publication: {type(message).__name__}"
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
    """Create one isolated aggregator node for every test."""

    context = Context()
    # The constructor and injected timer timestamps must use the same epoch.
    rclpy.init(args=["--ros-args", "-p", "use_sim_time:=true"], context=context)

    created_node = HumanoidStateAggregator(
        configuration=_configuration(),
        context=context,
    )

    created_node._diagnostics_publisher = (
        CapturingPublisher()
    )

    yield created_node

    created_node.destroy_node()
    rclpy.shutdown(context=context)


def _set_timer_time(monkeypatch, node, nanoseconds):
    """Inject one deterministic current ROS time."""

    monkeypatch.setattr(
        node,
        "_current_ros_time_nanoseconds",
        lambda: nanoseconds,
    )


def _valid_joint_message(configuration, stamp_nanoseconds):
    """Create one complete finite JointState message."""

    message = JointState()
    message.header.stamp.sec = (
        stamp_nanoseconds // 1_000_000_000
    )
    message.header.stamp.nanosec = (
        stamp_nanoseconds % 1_000_000_000
    )

    message.name = list(
        configuration.canonical_joint_order
    )
    message.position = [
        float(index)
        for index in range(25)
    ]
    message.velocity = [
        float(index) + 100.0
        for index in range(25)
    ]
    message.effort = []

    return message


def _valid_imu_message(stamp_nanoseconds):
    """Create one valid pelvis IMU message."""

    message = Imu()
    message.header.stamp.sec = (
        stamp_nanoseconds // 1_000_000_000
    )
    message.header.stamp.nanosec = (
        stamp_nanoseconds % 1_000_000_000
    )
    message.header.frame_id = "pelvis_link"

    message.orientation.w = 1.0
    message.angular_velocity.z = 0.1
    message.linear_acceleration.z = 9.81

    return message


def _cache_valid_sources(
    node,
    *,
    joint_stamp_nanoseconds,
    imu_stamp_nanoseconds,
):
    """Place one validated record from each source into the cache."""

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


def _status_values(array):
    """Convert the first DiagnosticStatus values to a dictionary."""

    return {
        item.key: item.value
        for item in array.status[0].values
    }


def test_startup_missing_sources_publish_warn(node, monkeypatch):
    """Missing sources inside startup grace must report WARN."""

    _set_timer_time(
        monkeypatch,
        node,
        1_000_000_000,
    )

    node._on_diagnostics_timer()

    assert len(node._diagnostics_publisher.messages) == 1

    array = node._diagnostics_publisher.messages[0]

    assert isinstance(array, DiagnosticArray)
    assert len(array.status) == 1
    assert array.status[0].level == DiagnosticStatus.WARN
    assert "startup" in array.status[0].message.lower()


def test_missing_sources_after_grace_publish_stale(
    node,
    monkeypatch,
):
    """Missing required sources after startup must report STALE."""

    _set_timer_time(
        monkeypatch,
        node,
        3_000_000_000,
    )

    node._on_diagnostics_timer()

    array = node._diagnostics_publisher.messages[0]

    assert array.status[0].level == DiagnosticStatus.STALE


def test_healthy_sources_publish_ok(node, monkeypatch):
    """Fresh synchronized sources must report OK."""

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

    node._on_diagnostics_timer()

    array = node._diagnostics_publisher.messages[0]
    status = array.status[0]

    assert status.level == DiagnosticStatus.OK
    assert status.name == "humanoid_state_aggregator"
    assert status.hardware_id == "asimov_v1"
    assert "healthy" in status.message.lower()


def test_excessive_skew_publishes_warn(node, monkeypatch):
    """Fresh but temporally separated sources must report WARN."""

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

    node._on_diagnostics_timer()

    status = node._diagnostics_publisher.messages[0].status[0]

    assert status.level == DiagnosticStatus.WARN
    assert "skew" in status.message.lower()


def test_active_internal_error_overrides_source_health(
    node,
    monkeypatch,
):
    """An active snapshot error must produce ERROR diagnostics."""

    _cache_valid_sources(
        node,
        joint_stamp_nanoseconds=10_000_000_000,
        imu_stamp_nanoseconds=10_020_000_000,
    )

    node.diagnostics_tracker.record_snapshot_build_error(
        SnapshotBuildError(
            SnapshotBuildErrorCode.DECISION_TIME_MISMATCH,
            "diagnostics timer test",
        )
    )

    _set_timer_time(
        monkeypatch,
        node,
        10_100_000_000,
    )

    node._on_diagnostics_timer()

    status = node._diagnostics_publisher.messages[0].status[0]

    assert status.level == DiagnosticStatus.ERROR
    assert "decision_time_mismatch" in status.message


def test_array_header_uses_current_ros_time(node, monkeypatch):
    """DiagnosticArray header must use evaluation time."""

    _set_timer_time(
        monkeypatch,
        node,
        12_345_678_901,
    )

    node._on_diagnostics_timer()

    array = node._diagnostics_publisher.messages[0]

    assert array.header.stamp.sec == 12
    assert array.header.stamp.nanosec == 345_678_901


def test_status_contains_current_and_historical_values(
    node,
    monkeypatch,
):
    """Published values must include current health and counters."""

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

    node._on_diagnostics_timer()

    array = node._diagnostics_publisher.messages[0]
    values = _status_values(array)

    assert values["synchronized"] == "true"
    assert values["joint_messages_accepted"] == "1"
    assert values["imu_messages_accepted"] == "1"
    assert values["synchronization_decisions_total"] == "1"
    assert (
        values["synchronization_reason.synchronized"]
        == "1"
    )


def test_diagnostics_timer_does_not_advance_state_sequence(
    node,
    monkeypatch,
):
    """Diagnostic publication must not consume state sequence IDs."""

    initial_sequence = node.next_output_sequence

    _set_timer_time(
        monkeypatch,
        node,
        1_000_000_000,
    )

    node._on_diagnostics_timer()

    assert node.next_output_sequence == initial_sequence


def test_diagnostics_timer_does_not_publish_state(
    node,
    monkeypatch,
):
    """Diagnostics callback must never use the state publisher."""

    node._state_publisher = FailingPublisher()

    _set_timer_time(
        monkeypatch,
        node,
        1_000_000_000,
    )

    node._on_diagnostics_timer()

    assert len(node._diagnostics_publisher.messages) == 1


def test_diagnostics_do_not_change_state_publication_counters(
    node,
    monkeypatch,
):
    """DiagnosticArray publication is not a HumanoidState publication."""

    before = node.diagnostics_tracker.snapshot()

    _set_timer_time(
        monkeypatch,
        node,
        1_000_000_000,
    )

    node._on_diagnostics_timer()

    after = node.diagnostics_tracker.snapshot()

    assert after.publications_total == before.publications_total
    assert (
        after.synchronized_publications
        == before.synchronized_publications
    )
    assert after.invalid_publications == before.invalid_publications
    assert (
        after.suppressed_publications
        == before.suppressed_publications
    )


def test_time_and_decision_counters_increment_once(
    node,
    monkeypatch,
):
    """One diagnostic cycle creates one time and decision event."""

    before = node.diagnostics_tracker.snapshot()

    _set_timer_time(
        monkeypatch,
        node,
        1_000_000_000,
    )

    node._on_diagnostics_timer()

    after = node.diagnostics_tracker.snapshot()

    assert (
        after.time_observations_total
        == before.time_observations_total + 1
    )

    assert (
        after.synchronization_decisions_total
        == before.synchronization_decisions_total + 1
    )


def test_backward_time_jump_clears_cache_and_reports_startup(
    node,
    monkeypatch,
):
    """Diagnostics timer must independently process clock resets."""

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

    node._on_diagnostics_timer()
    node._on_diagnostics_timer()

    first = node._diagnostics_publisher.messages[0]
    second = node._diagnostics_publisher.messages[1]

    snapshot = node.source_cache.snapshot()
    counters = node.diagnostics_tracker.snapshot()

    assert first.status[0].level == DiagnosticStatus.OK
    assert second.status[0].level == DiagnosticStatus.WARN
    assert "startup" in second.status[0].message.lower()

    assert snapshot.epoch_id == 1
    assert snapshot.joint_state is None
    assert snapshot.pelvis_imu is None
    assert counters.time_resets_total == 1
