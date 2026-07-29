"""Unit tests for validated source caching and ROS-time reset epochs."""

from copy import deepcopy
from pathlib import Path
import math

from ament_index_python.packages import get_package_share_directory
import pytest

from humanoid_state_processing.contract_loader import (
    load_and_validate_configuration,
)
from humanoid_state_processing.joint_state_mapper import CanonicalJointState
from humanoid_state_processing.pelvis_imu_validator import ValidatedPelvisImu
from humanoid_state_processing.validated_source_cache import (
    CacheSource,
    RosTimeObservationKind,
    ValidatedSourceCache,
)


def _configuration():
    """Load the installed contract-validated production configuration."""

    runtime_file = (
        Path(get_package_share_directory("humanoid_state_processing"))
        / "config/state_aggregator.yaml"
    )

    return load_and_validate_configuration(runtime_file)


def _cache():
    """Construct an empty cache from the frozen reset policy."""

    return ValidatedSourceCache(_configuration().parameters)


def _joint(stamp_nanoseconds):
    """Create one structurally valid immutable joint record."""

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
    """Create one structurally valid immutable pelvis IMU record."""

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


def test_first_time_observation_initializes_empty_epoch():
    """The first ROS-time sample must initialize epoch zero."""

    cache = _cache()
    observation = cache.observe_ros_time(5_000_000_000)
    snapshot = cache.snapshot()

    assert observation.kind == RosTimeObservationKind.INITIALIZED
    assert observation.epoch_id == 0
    assert observation.reset_detected is False
    assert snapshot.epoch_start_nanoseconds == 5_000_000_000
    assert snapshot.joint_state is None
    assert snapshot.pelvis_imu is None


def test_joint_and_imu_records_are_stored():
    """Both validated sources must appear in one atomic snapshot."""

    cache = _cache()
    cache.observe_ros_time(10_000_000_000)

    joint_result = cache.store_joint_state(
        _joint(9_990_000_000)
    )

    imu_result = cache.store_pelvis_imu(
        _imu(9_995_000_000)
    )

    snapshot = cache.snapshot()

    assert joint_result.source == CacheSource.JOINT_STATE
    assert imu_result.source == CacheSource.PELVIS_IMU
    assert snapshot.joint_record_present is True
    assert snapshot.imu_record_present is True
    assert snapshot.both_sources_received_in_epoch is True


def test_new_callback_replaces_existing_record():
    """The newest validated callback replaces the previous cache record."""

    cache = _cache()
    cache.observe_ros_time(10_000_000_000)

    cache.store_joint_state(_joint(9_990_000_000))

    result = cache.store_joint_state(
        _joint(9_980_000_000)
    )

    snapshot = cache.snapshot()

    assert result.replaced_existing_record is True
    assert (
        result.previous_source_stamp_nanoseconds
        == 9_990_000_000
    )

    assert (
        snapshot.joint_state.stamp_nanoseconds
        == 9_980_000_000
    )


def test_forward_time_preserves_source_records():
    """Normal forward ROS time must not alter either cache."""

    cache = _cache()
    cache.observe_ros_time(10_000_000_000)
    cache.store_joint_state(_joint(10_000_000_000))
    cache.store_pelvis_imu(_imu(10_000_000_000))

    observation = cache.observe_ros_time(10_100_000_000)
    snapshot = cache.snapshot()

    assert observation.kind == RosTimeObservationKind.FORWARD_OR_EQUAL
    assert observation.reset_detected is False
    assert snapshot.both_sources_received_in_epoch is True


def test_subthreshold_backward_jitter_preserves_caches():
    """A backward movement below 50 ms must not start a new epoch."""

    cache = _cache()
    cache.observe_ros_time(10_000_000_000)
    cache.store_joint_state(_joint(10_000_000_000))
    cache.store_pelvis_imu(_imu(10_000_000_000))
    cache.observe_ros_time(10_100_000_000)

    observation = cache.observe_ros_time(10_051_000_000)
    snapshot = cache.snapshot()

    assert (
        observation.kind
        == RosTimeObservationKind.SUBTHRESHOLD_BACKWARD
    )

    assert observation.reset_detected is False
    assert observation.backward_jump_sec == 0.049
    assert observation.effective_time_nanoseconds == 10_100_000_000
    assert snapshot.both_sources_received_in_epoch is True


def test_exact_threshold_backward_jump_resets():
    """A backward movement of exactly 50 ms must trigger reset."""

    cache = _cache()
    cache.observe_ros_time(10_000_000_000)
    cache.store_joint_state(_joint(10_000_000_000))
    cache.store_pelvis_imu(_imu(10_000_000_000))
    cache.observe_ros_time(10_100_000_000)

    observation = cache.observe_ros_time(10_050_000_000)

    assert observation.kind == RosTimeObservationKind.RESET
    assert observation.reset_detected is True
    assert observation.backward_jump_sec == 0.05


def test_large_backward_jump_clears_both_sources():
    """A real reset must atomically remove both source records."""

    cache = _cache()
    cache.observe_ros_time(100_000_000_000)
    cache.store_joint_state(_joint(99_990_000_000))
    cache.store_pelvis_imu(_imu(99_995_000_000))

    observation = cache.observe_ros_time(1_000_000_000)
    snapshot = cache.snapshot()

    assert observation.caches_cleared is True
    assert observation.joint_cache_was_present is True
    assert observation.imu_cache_was_present is True
    assert snapshot.joint_state is None
    assert snapshot.pelvis_imu is None


def test_reset_starts_new_epoch_and_requires_new_sources():
    """A reset epoch must remain incomplete until both new sources arrive."""

    cache = _cache()
    cache.observe_ros_time(100_000_000_000)
    cache.store_joint_state(_joint(100_000_000_000))
    cache.store_pelvis_imu(_imu(100_000_000_000))

    cache.observe_ros_time(1_000_000_000)
    empty_snapshot = cache.snapshot()

    cache.store_joint_state(_joint(1_010_000_000))
    joint_only_snapshot = cache.snapshot()

    cache.store_pelvis_imu(_imu(1_015_000_000))
    complete_snapshot = cache.snapshot()

    assert empty_snapshot.epoch_id == 1
    assert empty_snapshot.both_sources_received_in_epoch is False
    assert joint_only_snapshot.both_sources_received_in_epoch is False
    assert complete_snapshot.both_sources_received_in_epoch is True


def test_smaller_post_reset_source_timestamps_are_accepted():
    """Source time may restart at a lower value in a new epoch."""

    cache = _cache()
    cache.observe_ros_time(120_000_000_000)
    cache.store_joint_state(_joint(119_999_000_000))

    cache.observe_ros_time(1_000_000_000)

    result = cache.store_joint_state(
        _joint(1_010_000_000)
    )

    snapshot = cache.snapshot()

    assert result.epoch_id == 1
    assert (
        snapshot.joint_state.stamp_nanoseconds
        == 1_010_000_000
    )


def test_multiple_resets_increment_epoch_and_reset_count():
    """Each real rollback must create exactly one additional epoch."""

    cache = _cache()
    cache.observe_ros_time(100_000_000_000)
    cache.observe_ros_time(1_000_000_000)
    cache.observe_ros_time(2_000_000_000)
    cache.observe_ros_time(500_000_000)

    snapshot = cache.snapshot()

    assert snapshot.epoch_id == 2
    assert snapshot.reset_count == 2
    assert cache.reset_count == 2


def test_store_before_time_initialization_is_rejected():
    """Source storage must not occur before an epoch exists."""

    cache = _cache()

    with pytest.raises(
        RuntimeError,
        match="observe_ros_time",
    ):
        cache.store_joint_state(_joint(1_000_000_000))


def test_snapshot_before_time_initialization_is_rejected():
    """An uninitialized cache cannot produce a decision snapshot."""

    cache = _cache()

    with pytest.raises(
        RuntimeError,
        match="observe_ros_time",
    ):
        cache.snapshot()


def test_wrong_joint_record_type_is_rejected():
    """The joint cache accepts only CanonicalJointState records."""

    cache = _cache()
    cache.observe_ros_time(1_000_000_000)

    with pytest.raises(
        TypeError,
        match="CanonicalJointState",
    ):
        cache.store_joint_state(_imu(1_000_000_000))


def test_wrong_imu_record_type_is_rejected():
    """The IMU cache accepts only ValidatedPelvisImu records."""

    cache = _cache()
    cache.observe_ros_time(1_000_000_000)

    with pytest.raises(
        TypeError,
        match="ValidatedPelvisImu",
    ):
        cache.store_pelvis_imu(_joint(1_000_000_000))


def test_negative_observed_time_is_rejected():
    """Negative ROS time must never enter cache epoch state."""

    cache = _cache()

    with pytest.raises(
        ValueError,
        match="nonnegative integer",
    ):
        cache.observe_ros_time(-1)


def test_disabled_reset_protection_is_rejected():
    """The cache must not run with reset protection disabled."""

    parameters = dict(_configuration().parameters)
    modified = deepcopy(parameters)
    modified["detect_backward_ros_time_jump"] = False

    with pytest.raises(
        ValueError,
        match="must be true",
    ):
        ValidatedSourceCache(modified)
