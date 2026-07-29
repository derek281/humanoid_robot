"""Unit tests for source freshness, skew, and synchronization decisions."""

from pathlib import Path
import math

from ament_index_python.packages import get_package_share_directory
import pytest

from humanoid_state_processing.contract_loader import (
    load_and_validate_configuration,
)
from humanoid_state_processing.joint_state_mapper import CanonicalJointState
from humanoid_state_processing.pelvis_imu_validator import ValidatedPelvisImu
from humanoid_state_processing.synchronization_decider import (
    SynchronizationDecider,
    SynchronizationReason,
)


def _configuration():
    """Load the installed contract-validated production configuration."""

    runtime_file = (
        Path(get_package_share_directory("humanoid_state_processing"))
        / "config/state_aggregator.yaml"
    )

    return load_and_validate_configuration(runtime_file)


def _decider():
    """Construct the decider from the frozen timing policy."""

    return SynchronizationDecider(_configuration().parameters)


def _joint(stamp_nanoseconds):
    """Create one immutable structurally valid canonical joint record."""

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
    """Create one immutable structurally valid pelvis IMU record."""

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


def test_fresh_sources_within_skew_are_synchronized():
    """Fresh records no more than 50 ms apart must synchronize."""

    decision = _decider().decide(
        joint_state=_joint(10_000_000_000),
        pelvis_imu=_imu(10_020_000_000),
        current_time_nanoseconds=10_100_000_000,
        startup_epoch_nanoseconds=9_000_000_000,
    )

    assert decision.reason == SynchronizationReason.SYNCHRONIZED
    assert decision.synchronized is True
    assert decision.joint_state_valid is True
    assert decision.imu_valid is True
    assert decision.source_skew_sec == 0.02


def test_missing_both_sources_is_reported():
    """The absence of both caches must be deterministic."""

    decision = _decider().decide(
        joint_state=None,
        pelvis_imu=None,
        current_time_nanoseconds=1_000_000_000,
        startup_epoch_nanoseconds=0,
    )

    assert (
        decision.reason
        == SynchronizationReason.MISSING_BOTH_SOURCES
    )

    assert decision.synchronized is False
    assert decision.output_stamp_nanoseconds == 0
    assert math.isnan(decision.joint_timing.age_sec)
    assert math.isnan(decision.imu_timing.age_sec)


def test_missing_joint_source_is_reported():
    """One available IMU must not hide a missing joint source."""

    decision = _decider().decide(
        joint_state=None,
        pelvis_imu=_imu(1_000_000_000),
        current_time_nanoseconds=1_100_000_000,
        startup_epoch_nanoseconds=0,
    )

    assert (
        decision.reason
        == SynchronizationReason.MISSING_JOINT_STATE
    )

    assert decision.output_stamp_nanoseconds == 1_000_000_000


def test_missing_imu_source_is_reported():
    """One available joint record must not hide a missing IMU."""

    decision = _decider().decide(
        joint_state=_joint(1_000_000_000),
        pelvis_imu=None,
        current_time_nanoseconds=1_100_000_000,
        startup_epoch_nanoseconds=0,
    )

    assert (
        decision.reason
        == SynchronizationReason.MISSING_PELVIS_IMU
    )

    assert decision.output_stamp_nanoseconds == 1_000_000_000


def test_joint_source_stale_is_reported():
    """A joint source older than 250 ms must be invalid."""

    decision = _decider().decide(
        joint_state=_joint(10_000_000_000),
        pelvis_imu=_imu(10_300_000_000),
        current_time_nanoseconds=10_310_000_000,
        startup_epoch_nanoseconds=8_000_000_000,
    )

    assert (
        decision.reason
        == SynchronizationReason.JOINT_STATE_STALE
    )

    assert decision.joint_state_valid is False
    assert decision.imu_valid is True
    assert decision.synchronized is False


def test_imu_source_stale_is_reported():
    """An IMU source older than 250 ms must be invalid."""

    decision = _decider().decide(
        joint_state=_joint(10_300_000_000),
        pelvis_imu=_imu(10_000_000_000),
        current_time_nanoseconds=10_310_000_000,
        startup_epoch_nanoseconds=8_000_000_000,
    )

    assert (
        decision.reason
        == SynchronizationReason.PELVIS_IMU_STALE
    )

    assert decision.joint_state_valid is True
    assert decision.imu_valid is False


def test_both_sources_stale_are_reported():
    """Two individually stale sources must receive the combined reason."""

    decision = _decider().decide(
        joint_state=_joint(10_000_000_000),
        pelvis_imu=_imu(10_010_000_000),
        current_time_nanoseconds=10_400_000_000,
        startup_epoch_nanoseconds=8_000_000_000,
    )

    assert (
        decision.reason
        == SynchronizationReason.BOTH_SOURCES_STALE
    )

    assert decision.joint_state_valid is False
    assert decision.imu_valid is False


def test_source_skew_over_limit_is_reported():
    """Fresh sources more than 50 ms apart must not synchronize."""

    decision = _decider().decide(
        joint_state=_joint(10_000_000_000),
        pelvis_imu=_imu(10_060_000_000),
        current_time_nanoseconds=10_100_000_000,
        startup_epoch_nanoseconds=9_000_000_000,
    )

    assert (
        decision.reason
        == SynchronizationReason.SOURCE_SKEW_EXCEEDED
    )

    assert decision.joint_state_valid is True
    assert decision.imu_valid is True
    assert decision.source_skew_sec == 0.06
    assert decision.synchronized is False


def test_small_future_offset_is_accepted_and_age_is_clamped():
    """A source no more than 10 ms ahead is accepted with age zero."""

    decision = _decider().decide(
        joint_state=_joint(10_005_000_000),
        pelvis_imu=_imu(10_000_000_000),
        current_time_nanoseconds=10_000_000_000,
        startup_epoch_nanoseconds=9_000_000_000,
    )

    assert decision.synchronized is True
    assert decision.joint_timing.signed_age_sec == -0.005
    assert decision.joint_timing.age_sec == 0.0
    assert decision.joint_timing.future_offset_sec == 0.005


def test_joint_too_far_in_future_is_rejected():
    """A joint timestamp more than 10 ms ahead must be invalid."""

    decision = _decider().decide(
        joint_state=_joint(10_020_000_000),
        pelvis_imu=_imu(10_000_000_000),
        current_time_nanoseconds=10_000_000_000,
        startup_epoch_nanoseconds=9_000_000_000,
    )

    assert (
        decision.reason
        == SynchronizationReason.JOINT_STATE_FROM_FUTURE
    )

    assert decision.joint_state_valid is False


def test_imu_too_far_in_future_is_rejected():
    """An IMU timestamp more than 10 ms ahead must be invalid."""

    decision = _decider().decide(
        joint_state=_joint(10_000_000_000),
        pelvis_imu=_imu(10_020_000_000),
        current_time_nanoseconds=10_000_000_000,
        startup_epoch_nanoseconds=9_000_000_000,
    )

    assert (
        decision.reason
        == SynchronizationReason.PELVIS_IMU_FROM_FUTURE
    )

    assert decision.imu_valid is False


def test_both_sources_too_far_in_future_are_rejected():
    """Two future-invalid records must receive the combined reason."""

    decision = _decider().decide(
        joint_state=_joint(10_020_000_000),
        pelvis_imu=_imu(10_030_000_000),
        current_time_nanoseconds=10_000_000_000,
        startup_epoch_nanoseconds=9_000_000_000,
    )

    assert (
        decision.reason
        == SynchronizationReason.BOTH_SOURCES_FROM_FUTURE
    )


def test_output_stamp_uses_latest_source():
    """Output stamp must use max(joint_stamp, imu_stamp)."""

    decision = _decider().decide(
        joint_state=_joint(10_030_000_000),
        pelvis_imu=_imu(10_010_000_000),
        current_time_nanoseconds=10_100_000_000,
        startup_epoch_nanoseconds=9_000_000_000,
    )

    assert decision.output_stamp_sec == 10
    assert decision.output_stamp_nanosec == 30_000_000
    assert decision.output_stamp_nanoseconds == 10_030_000_000


def test_invalid_startup_snapshot_is_publishable():
    """Missing startup data remains observable under the runtime policy."""

    decision = _decider().decide(
        joint_state=None,
        pelvis_imu=None,
        current_time_nanoseconds=1_000_000_000,
        startup_epoch_nanoseconds=0,
    )

    assert decision.within_startup_grace is True
    assert decision.should_publish is True


def test_current_time_before_startup_epoch_is_rejected():
    """Clock rollback must be handled before temporal synchronization."""

    with pytest.raises(
        ValueError,
        match="time-reset manager",
    ):
        _decider().decide(
            joint_state=None,
            pelvis_imu=None,
            current_time_nanoseconds=1_000_000_000,
            startup_epoch_nanoseconds=2_000_000_000,
        )
