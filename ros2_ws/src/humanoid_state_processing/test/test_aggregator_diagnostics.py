"""Unit tests for aggregator counters and DiagnosticStatus generation."""

from dataclasses import replace
from pathlib import Path
import math

from ament_index_python.packages import get_package_share_directory
from diagnostic_msgs.msg import DiagnosticStatus
from humanoid_control_msgs.msg import HumanoidState
import pytest

from humanoid_state_processing.aggregator_diagnostics import (
    AggregatorDiagnosticStatusBuilder,
    AggregatorDiagnosticsTracker,
)
from humanoid_state_processing.contract_loader import (
    load_and_validate_configuration,
)
from humanoid_state_processing.humanoid_state_snapshot_builder import (
    SnapshotBuildError,
    SnapshotBuildErrorCode,
)
from humanoid_state_processing.joint_state_mapper import (
    CanonicalJointState,
    JointStateErrorCode,
    JointStateValidationError,
)
from humanoid_state_processing.pelvis_imu_validator import (
    PelvisImuErrorCode,
    PelvisImuValidationError,
    ValidatedPelvisImu,
)
from humanoid_state_processing.synchronization_decider import (
    SynchronizationDecider,
)
from humanoid_state_processing.validated_source_cache import (
    ValidatedSourceCache,
)


def _configuration():
    """Load the installed contract-validated configuration."""

    runtime_file = (
        Path(get_package_share_directory("humanoid_state_processing"))
        / "config/state_aggregator.yaml"
    )

    return load_and_validate_configuration(runtime_file)


def _status_builder():
    """Construct the diagnostic status builder."""

    return AggregatorDiagnosticStatusBuilder(
        _configuration().parameters
    )


def _joint(stamp_nanoseconds):
    """Create one valid immutable canonical joint record."""

    configuration = _configuration()

    return CanonicalJointState(
        stamp_sec=stamp_nanoseconds // 1_000_000_000,
        stamp_nanosec=stamp_nanoseconds % 1_000_000_000,
        stamp_nanoseconds=stamp_nanoseconds,
        canonical_joint_names=configuration.canonical_joint_order,
        position=tuple(0.0 for _ in range(25)),
        velocity=tuple(0.0 for _ in range(25)),
        effort=tuple(math.nan for _ in range(25)),
        effort_valid=False,
        source_joint_names=configuration.canonical_joint_order,
    )


def _imu(stamp_nanoseconds):
    """Create one valid immutable pelvis IMU record."""

    return ValidatedPelvisImu(
        stamp_sec=stamp_nanoseconds // 1_000_000_000,
        stamp_nanosec=stamp_nanoseconds % 1_000_000_000,
        stamp_nanoseconds=stamp_nanoseconds,
        frame_id="pelvis_link",
        orientation_xyzw=(0.0, 0.0, 0.0, 1.0),
        source_quaternion_norm=1.0,
        quaternion_was_normalized=False,
        angular_velocity_xyz=(0.0, 0.0, 0.0),
        linear_acceleration_xyz=(0.0, 0.0, 9.81),
    )


def _scenario(
    *,
    startup_time_nanoseconds,
    current_time_nanoseconds,
    joint_stamp_nanoseconds=None,
    imu_stamp_nanoseconds=None,
):
    """Create one internally consistent cache snapshot and decision."""

    configuration = _configuration()
    cache = ValidatedSourceCache(configuration.parameters)
    decider = SynchronizationDecider(configuration.parameters)

    cache.observe_ros_time(startup_time_nanoseconds)

    if joint_stamp_nanoseconds is not None:
        cache.store_joint_state(
            _joint(joint_stamp_nanoseconds)
        )

    if imu_stamp_nanoseconds is not None:
        cache.store_pelvis_imu(
            _imu(imu_stamp_nanoseconds)
        )

    if current_time_nanoseconds != startup_time_nanoseconds:
        cache.observe_ros_time(current_time_nanoseconds)

    snapshot = cache.snapshot()

    decision = decider.decide(
        joint_state=snapshot.joint_state,
        pelvis_imu=snapshot.pelvis_imu,
        current_time_nanoseconds=(
            snapshot.effective_time_nanoseconds
        ),
        startup_epoch_nanoseconds=(
            snapshot.epoch_start_nanoseconds
        ),
    )

    return cache, snapshot, decision


def _values(status):
    """Convert DiagnosticStatus values into a test dictionary."""

    return {
        item.key: item.value
        for item in status.values
    }


def test_initial_snapshot_is_zero():
    """A new tracker must expose zero process-lifetime counters."""

    counters = AggregatorDiagnosticsTracker().snapshot()

    assert counters.joint_messages_received == 0
    assert counters.imu_messages_received == 0
    assert counters.publications_total == 0
    assert counters.snapshot_build_errors_total == 0
    assert counters.internal_error_active is False


def test_joint_accept_counter():
    """Accepted joint callbacks increment received and accepted."""

    tracker = AggregatorDiagnosticsTracker()
    tracker.record_joint_accepted()
    counters = tracker.snapshot()

    assert counters.joint_messages_received == 1
    assert counters.joint_messages_accepted == 1
    assert counters.joint_messages_rejected == 0


def test_joint_rejection_counter():
    """Joint rejections are counted by deterministic error code."""

    tracker = AggregatorDiagnosticsTracker()

    tracker.record_joint_rejected(
        JointStateValidationError(
            JointStateErrorCode.DUPLICATE_JOINT_NAME,
            "duplicate test joint",
        )
    )

    counters = tracker.snapshot()

    assert counters.joint_messages_received == 1
    assert counters.joint_messages_rejected == 1
    assert counters.joint_rejection_counts == (
        ("duplicate_joint_name", 1),
    )


def test_imu_accept_and_rejection_counters():
    """IMU callbacks maintain independent accepted and rejected counts."""

    tracker = AggregatorDiagnosticsTracker()
    tracker.record_imu_accepted()

    tracker.record_imu_rejected(
        PelvisImuValidationError(
            PelvisImuErrorCode.UNEXPECTED_FRAME_ID,
            "test frame mismatch",
        )
    )

    counters = tracker.snapshot()

    assert counters.imu_messages_received == 2
    assert counters.imu_messages_accepted == 1
    assert counters.imu_messages_rejected == 1
    assert counters.imu_rejection_counts == (
        ("unexpected_frame_id", 1),
    )


def test_synchronization_reason_counter():
    """Every timer decision is counted by synchronization reason."""

    _, _, decision = _scenario(
        startup_time_nanoseconds=0,
        current_time_nanoseconds=1_000_000_000,
    )

    tracker = AggregatorDiagnosticsTracker()
    tracker.record_synchronization_decision(decision)
    counters = tracker.snapshot()

    assert counters.synchronization_decisions_total == 1
    assert counters.synchronization_reason_counts == (
        ("missing_both_sources", 1),
    )


def test_time_reset_counter():
    """A real backward ROS-time jump increments reset history."""

    configuration = _configuration()
    cache = ValidatedSourceCache(configuration.parameters)
    tracker = AggregatorDiagnosticsTracker()

    tracker.record_time_observation(
        cache.observe_ros_time(100_000_000_000)
    )

    reset = cache.observe_ros_time(1_000_000_000)
    tracker.record_time_observation(reset)

    counters = tracker.snapshot()

    assert counters.time_observations_total == 2
    assert counters.time_resets_total == 1
    assert counters.last_reset_epoch_id == 1


def test_synchronized_publication_counter():
    """A synchronized publication increments the healthy count."""

    tracker = AggregatorDiagnosticsTracker()
    message = HumanoidState()
    message.sequence = 7
    message.synchronized = True

    tracker.record_publication(message)
    counters = tracker.snapshot()

    assert counters.publications_total == 1
    assert counters.synchronized_publications == 1
    assert counters.invalid_publications == 0
    assert counters.last_published_sequence == 7


def test_invalid_publication_counter():
    """An explicitly invalid publication remains independently counted."""

    tracker = AggregatorDiagnosticsTracker()
    message = HumanoidState()
    message.sequence = 8
    message.synchronized = False

    tracker.record_publication(message)
    counters = tracker.snapshot()

    assert counters.publications_total == 1
    assert counters.synchronized_publications == 0
    assert counters.invalid_publications == 1


def test_suppressed_publication_counter():
    """A no-publish policy decision increments suppression history."""

    _, _, decision = _scenario(
        startup_time_nanoseconds=0,
        current_time_nanoseconds=3_000_000_000,
    )

    suppressed = replace(
        decision,
        should_publish=False,
    )

    tracker = AggregatorDiagnosticsTracker()
    tracker.record_suppressed_publication(suppressed)

    assert tracker.snapshot().suppressed_publications == 1


def test_snapshot_build_error_activates_internal_error():
    """A snapshot-construction failure produces an active error."""

    tracker = AggregatorDiagnosticsTracker()

    tracker.record_snapshot_build_error(
        SnapshotBuildError(
            SnapshotBuildErrorCode.DECISION_TIME_MISMATCH,
            "test mismatch",
        )
    )

    counters = tracker.snapshot()

    assert counters.snapshot_build_errors_total == 1
    assert counters.internal_error_active is True
    assert counters.snapshot_error_counts == (
        ("decision_time_mismatch", 1),
    )


def test_successful_publication_clears_internal_error():
    """A later successful publication clears only active error state."""

    tracker = AggregatorDiagnosticsTracker()

    tracker.record_snapshot_build_error(
        SnapshotBuildError(
            SnapshotBuildErrorCode.DECISION_TIME_MISMATCH,
            "test mismatch",
        )
    )

    message = HumanoidState()
    message.sequence = 9
    message.synchronized = True
    tracker.record_publication(message)

    counters = tracker.snapshot()

    assert counters.internal_error_active is False
    assert counters.snapshot_build_errors_total == 1


def test_ok_status_for_synchronized_state():
    """Fresh sources within skew must produce DiagnosticStatus.OK."""

    _, snapshot, decision = _scenario(
        startup_time_nanoseconds=9_000_000_000,
        current_time_nanoseconds=10_100_000_000,
        joint_stamp_nanoseconds=10_000_000_000,
        imu_stamp_nanoseconds=10_020_000_000,
    )

    tracker = AggregatorDiagnosticsTracker()
    tracker.record_synchronization_decision(decision)

    status = _status_builder().build(
        counters=tracker.snapshot(),
        cache_snapshot=snapshot,
        decision=decision,
    )

    assert status.level == DiagnosticStatus.OK
    assert status.name == "humanoid_state_aggregator"
    assert status.hardware_id == "asimov_v1"


def test_warn_status_during_startup_wait():
    """Missing startup sources must be WARN rather than STALE."""

    _, snapshot, decision = _scenario(
        startup_time_nanoseconds=0,
        current_time_nanoseconds=1_000_000_000,
    )

    status = _status_builder().build(
        counters=AggregatorDiagnosticsTracker().snapshot(),
        cache_snapshot=snapshot,
        decision=decision,
    )

    assert status.level == DiagnosticStatus.WARN
    assert "startup" in status.message.lower()


def test_stale_status_after_grace_with_missing_both():
    """Both sources missing after startup must report STALE."""

    _, snapshot, decision = _scenario(
        startup_time_nanoseconds=0,
        current_time_nanoseconds=3_000_000_000,
    )

    status = _status_builder().build(
        counters=AggregatorDiagnosticsTracker().snapshot(),
        cache_snapshot=snapshot,
        decision=decision,
    )

    assert status.level == DiagnosticStatus.STALE


def test_warn_status_for_excessive_skew():
    """Fresh but temporally separated sources must report WARN."""

    _, snapshot, decision = _scenario(
        startup_time_nanoseconds=7_000_000_000,
        current_time_nanoseconds=10_100_000_000,
        joint_stamp_nanoseconds=10_000_000_000,
        imu_stamp_nanoseconds=10_060_000_000,
    )

    status = _status_builder().build(
        counters=AggregatorDiagnosticsTracker().snapshot(),
        cache_snapshot=snapshot,
        decision=decision,
    )

    assert status.level == DiagnosticStatus.WARN
    assert "skew" in status.message.lower()


def test_error_status_for_active_internal_failure():
    """An active snapshot-build error must override source health."""

    _, snapshot, decision = _scenario(
        startup_time_nanoseconds=9_000_000_000,
        current_time_nanoseconds=10_100_000_000,
        joint_stamp_nanoseconds=10_000_000_000,
        imu_stamp_nanoseconds=10_020_000_000,
    )

    tracker = AggregatorDiagnosticsTracker()

    tracker.record_snapshot_build_error(
        SnapshotBuildError(
            SnapshotBuildErrorCode.SOURCE_STAMP_MISMATCH,
            "test internal failure",
        )
    )

    status = _status_builder().build(
        counters=tracker.snapshot(),
        cache_snapshot=snapshot,
        decision=decision,
    )

    assert status.level == DiagnosticStatus.ERROR
    assert "source_stamp_mismatch" in status.message


def test_status_values_include_failure_counters():
    """Diagnostic values must expose stable reason-counter keys."""

    _, snapshot, decision = _scenario(
        startup_time_nanoseconds=0,
        current_time_nanoseconds=1_000_000_000,
    )

    tracker = AggregatorDiagnosticsTracker()

    tracker.record_joint_rejected(
        JointStateValidationError(
            JointStateErrorCode.UNKNOWN_JOINT_NAME,
            "unknown test joint",
        )
    )

    tracker.record_imu_rejected(
        PelvisImuValidationError(
            PelvisImuErrorCode.ZERO_QUATERNION_NORM,
            "zero test quaternion",
        )
    )

    tracker.record_synchronization_decision(decision)

    status = _status_builder().build(
        counters=tracker.snapshot(),
        cache_snapshot=snapshot,
        decision=decision,
    )

    values = _values(status)

    assert values["joint_rejection.unknown_joint_name"] == "1"
    assert values["imu_rejection.zero_quaternion_norm"] == "1"
    assert (
        values[
            "synchronization_reason.missing_both_sources"
        ]
        == "1"
    )


def test_wrong_record_types_are_rejected():
    """Tracker and builder APIs must reject unrelated objects."""

    tracker = AggregatorDiagnosticsTracker()

    with pytest.raises(TypeError):
        tracker.record_joint_rejected(object())

    with pytest.raises(TypeError):
        tracker.record_imu_rejected(object())

    with pytest.raises(TypeError):
        tracker.record_synchronization_decision(object())

    with pytest.raises(TypeError):
        tracker.record_snapshot_build_error(object())
