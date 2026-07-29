"""Unit tests for complete HumanoidState snapshot construction."""

from dataclasses import replace
from pathlib import Path
import math

from ament_index_python.packages import get_package_share_directory
import pytest

from humanoid_state_processing.contract_loader import (
    load_and_validate_configuration,
)
from humanoid_state_processing.humanoid_state_snapshot_builder import (
    HumanoidStateSnapshotBuilder,
    SnapshotBuildError,
    SnapshotBuildErrorCode,
    UINT64_MAX,
)
from humanoid_state_processing.joint_state_mapper import (
    CanonicalJointState,
)
from humanoid_state_processing.pelvis_imu_validator import (
    ValidatedPelvisImu,
)
from humanoid_state_processing.synchronization_decider import (
    SynchronizationDecider,
)
from humanoid_state_processing.validated_source_cache import (
    ValidatedSourceCache,
)


def _configuration():
    """Load the installed contract-validated production configuration."""

    runtime_file = (
        Path(get_package_share_directory("humanoid_state_processing"))
        / "config/state_aggregator.yaml"
    )

    return load_and_validate_configuration(runtime_file)


def _builder():
    """Construct the message builder from the frozen contract."""

    configuration = _configuration()

    return HumanoidStateSnapshotBuilder(
        configuration.canonical_joint_order,
        configuration.parameters,
    )


def _joint(
    stamp_nanoseconds,
    *,
    effort_valid=False,
):
    """Create one immutable canonical joint record."""

    configuration = _configuration()

    effort = (
        tuple(float(index + 200) for index in range(25))
        if effort_valid
        else tuple(math.nan for _ in range(25))
    )

    return CanonicalJointState(
        stamp_sec=stamp_nanoseconds // 1_000_000_000,
        stamp_nanosec=stamp_nanoseconds % 1_000_000_000,
        stamp_nanoseconds=stamp_nanoseconds,
        canonical_joint_names=configuration.canonical_joint_order,
        position=tuple(float(index) for index in range(25)),
        velocity=tuple(
            float(index + 100)
            for index in range(25)
        ),
        effort=effort,
        effort_valid=effort_valid,
        source_joint_names=configuration.canonical_joint_order,
    )


def _imu(stamp_nanoseconds):
    """Create one immutable validated pelvis IMU record."""

    return ValidatedPelvisImu(
        stamp_sec=stamp_nanoseconds // 1_000_000_000,
        stamp_nanosec=stamp_nanoseconds % 1_000_000_000,
        stamp_nanoseconds=stamp_nanoseconds,
        frame_id="pelvis_link",
        orientation_xyzw=(0.0, 0.0, 0.0, 1.0),
        source_quaternion_norm=1.0,
        quaternion_was_normalized=False,
        angular_velocity_xyz=(0.1, 0.2, 0.3),
        linear_acceleration_xyz=(0.0, 0.0, 9.81),
    )


def _snapshot_and_decision(
    *,
    current_time_nanoseconds,
    joint_state=None,
    pelvis_imu=None,
):
    """Build one internally consistent cache snapshot and decision."""

    configuration = _configuration()
    cache = ValidatedSourceCache(configuration.parameters)
    decider = SynchronizationDecider(configuration.parameters)

    cache.observe_ros_time(current_time_nanoseconds)

    if joint_state is not None:
        cache.store_joint_state(joint_state)

    if pelvis_imu is not None:
        cache.store_pelvis_imu(pelvis_imu)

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

    return snapshot, decision


def test_synchronized_snapshot_copies_all_valid_values():
    """A valid synchronized pair must populate every state field."""

    snapshot, decision = _snapshot_and_decision(
        current_time_nanoseconds=10_100_000_000,
        joint_state=_joint(10_000_000_000),
        pelvis_imu=_imu(10_020_000_000),
    )

    message = _builder().build(
        sequence=7,
        cache_snapshot=snapshot,
        decision=decision,
    )

    assert message.sequence == 7
    assert message.header.frame_id == "pelvis_link"
    assert message.header.stamp.sec == 10
    assert message.header.stamp.nanosec == 20_000_000
    assert len(message.joint_names) == 25
    assert list(message.position) == [
        float(index)
        for index in range(25)
    ]
    assert message.pelvis_orientation.w == 1.0
    assert message.joint_state_valid is True
    assert message.imu_valid is True
    assert message.synchronized is True


def test_missing_both_sources_produces_complete_nan_snapshot():
    """Startup output must be complete without fabricating state values."""

    snapshot, decision = _snapshot_and_decision(
        current_time_nanoseconds=1_000_000_000,
    )

    message = _builder().build(
        sequence=0,
        cache_snapshot=snapshot,
        decision=decision,
    )

    assert len(message.joint_names) == 25
    assert all(math.isnan(value) for value in message.position)
    assert all(math.isnan(value) for value in message.velocity)
    assert all(math.isnan(value) for value in message.effort)
    assert math.isnan(message.pelvis_orientation.w)
    assert math.isnan(message.joint_age_sec)
    assert math.isnan(message.imu_age_sec)
    assert math.isnan(message.source_skew_sec)
    assert message.joint_state_valid is False
    assert message.imu_valid is False
    assert message.synchronized is False


def test_stale_joint_masks_joint_values_and_preserves_valid_imu():
    """One stale source must not invalidate the other source's values."""

    snapshot, decision = _snapshot_and_decision(
        current_time_nanoseconds=10_310_000_000,
        joint_state=_joint(10_000_000_000),
        pelvis_imu=_imu(10_300_000_000),
    )

    message = _builder().build(
        sequence=1,
        cache_snapshot=snapshot,
        decision=decision,
    )

    assert all(math.isnan(value) for value in message.position)
    assert all(math.isnan(value) for value in message.velocity)
    assert message.pelvis_orientation.w == 1.0
    assert message.joint_state_valid is False
    assert message.imu_valid is True
    assert message.synchronized is False
    assert message.joint_age_sec == 0.31


def test_stale_imu_masks_imu_values_and_preserves_valid_joint():
    """A stale IMU must not erase individually valid joint values."""

    snapshot, decision = _snapshot_and_decision(
        current_time_nanoseconds=10_310_000_000,
        joint_state=_joint(10_300_000_000),
        pelvis_imu=_imu(10_000_000_000),
    )

    message = _builder().build(
        sequence=2,
        cache_snapshot=snapshot,
        decision=decision,
    )

    assert message.position[4] == 4.0
    assert math.isnan(message.pelvis_orientation.w)
    assert math.isnan(message.pelvis_angular_velocity.x)
    assert message.joint_state_valid is True
    assert message.imu_valid is False
    assert message.synchronized is False


def test_excessive_skew_preserves_individually_valid_sources():
    """Fresh source values remain visible while synchronized is false."""

    snapshot, decision = _snapshot_and_decision(
        current_time_nanoseconds=10_100_000_000,
        joint_state=_joint(10_000_000_000),
        pelvis_imu=_imu(10_060_000_000),
    )

    message = _builder().build(
        sequence=3,
        cache_snapshot=snapshot,
        decision=decision,
    )

    assert message.position[0] == 0.0
    assert message.pelvis_orientation.w == 1.0
    assert message.joint_state_valid is True
    assert message.imu_valid is True
    assert message.synchronized is False
    assert message.source_skew_sec == 0.06


def test_unavailable_effort_produces_nan_vector():
    """Valid joint state may explicitly report unavailable effort."""

    snapshot, decision = _snapshot_and_decision(
        current_time_nanoseconds=10_100_000_000,
        joint_state=_joint(
            10_000_000_000,
            effort_valid=False,
        ),
        pelvis_imu=_imu(10_020_000_000),
    )

    message = _builder().build(
        sequence=4,
        cache_snapshot=snapshot,
        decision=decision,
    )

    assert message.effort_valid is False
    assert all(math.isnan(value) for value in message.effort)


def test_complete_effort_is_preserved():
    """A complete finite effort vector must remain valid."""

    snapshot, decision = _snapshot_and_decision(
        current_time_nanoseconds=10_100_000_000,
        joint_state=_joint(
            10_000_000_000,
            effort_valid=True,
        ),
        pelvis_imu=_imu(10_020_000_000),
    )

    message = _builder().build(
        sequence=5,
        cache_snapshot=snapshot,
        decision=decision,
    )

    assert message.effort_valid is True
    assert message.effort[0] == 200.0
    assert message.effort[24] == 224.0


def test_uint64_maximum_sequence_is_accepted():
    """The largest representable uint64 sequence must be supported."""

    snapshot, decision = _snapshot_and_decision(
        current_time_nanoseconds=1_000_000_000,
    )

    message = _builder().build(
        sequence=UINT64_MAX,
        cache_snapshot=snapshot,
        decision=decision,
    )

    assert message.sequence == UINT64_MAX


@pytest.mark.parametrize(
    "invalid_sequence",
    [-1, UINT64_MAX + 1, 1.5, True],
)
def test_invalid_sequences_are_rejected(invalid_sequence):
    """Non-uint64 sequence values must stop construction."""

    snapshot, decision = _snapshot_and_decision(
        current_time_nanoseconds=1_000_000_000,
    )

    with pytest.raises(SnapshotBuildError) as captured:
        _builder().build(
            sequence=invalid_sequence,
            cache_snapshot=snapshot,
            decision=decision,
        )

    assert (
        captured.value.code
        == SnapshotBuildErrorCode.INVALID_SEQUENCE
    )


def test_decision_time_mismatch_is_rejected():
    """A decision from another cache generation must not be combined."""

    snapshot, decision = _snapshot_and_decision(
        current_time_nanoseconds=1_000_000_000,
    )

    altered = replace(
        decision,
        decision_time_nanoseconds=1_001_000_000,
    )

    with pytest.raises(SnapshotBuildError) as captured:
        _builder().build(
            sequence=0,
            cache_snapshot=snapshot,
            decision=altered,
        )

    assert (
        captured.value.code
        == SnapshotBuildErrorCode.DECISION_TIME_MISMATCH
    )


def test_source_stamp_mismatch_is_rejected():
    """Cached records and decision timestamps must be identical."""

    snapshot, decision = _snapshot_and_decision(
        current_time_nanoseconds=10_100_000_000,
        joint_state=_joint(10_000_000_000),
        pelvis_imu=_imu(10_020_000_000),
    )

    altered_joint_timing = replace(
        decision.joint_timing,
        source_stamp_nanoseconds=10_001_000_000,
    )

    altered = replace(
        decision,
        joint_timing=altered_joint_timing,
    )

    with pytest.raises(SnapshotBuildError) as captured:
        _builder().build(
            sequence=0,
            cache_snapshot=snapshot,
            decision=altered,
        )

    assert (
        captured.value.code
        == SnapshotBuildErrorCode.SOURCE_STAMP_MISMATCH
    )


def test_wrong_cached_joint_order_is_rejected():
    """A manually malformed cached joint record must not be published."""

    configuration = _configuration()
    cache = ValidatedSourceCache(configuration.parameters)
    decider = SynchronizationDecider(configuration.parameters)

    cache.observe_ros_time(10_100_000_000)

    malformed_joint = replace(
        _joint(10_000_000_000),
        canonical_joint_names=tuple(
            reversed(configuration.canonical_joint_order)
        ),
    )

    cache.store_joint_state(malformed_joint)
    cache.store_pelvis_imu(_imu(10_020_000_000))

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

    with pytest.raises(SnapshotBuildError) as captured:
        _builder().build(
            sequence=0,
            cache_snapshot=snapshot,
            decision=decision,
        )

    assert (
        captured.value.code
        == SnapshotBuildErrorCode.CANONICAL_JOINT_ORDER_MISMATCH
    )


def test_suppressed_decision_is_rejected():
    """The builder must not override a no-publish decision."""

    snapshot, decision = _snapshot_and_decision(
        current_time_nanoseconds=1_000_000_000,
    )

    suppressed = replace(
        decision,
        should_publish=False,
    )

    with pytest.raises(SnapshotBuildError) as captured:
        _builder().build(
            sequence=0,
            cache_snapshot=snapshot,
            decision=suppressed,
        )

    assert (
        captured.value.code
        == SnapshotBuildErrorCode.PUBLISH_SUPPRESSED
    )
