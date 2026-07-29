"""Store validated source records and manage ROS-time reset epochs.

The cache stores only immutable records that have already passed structural
validation:

- CanonicalJointState;
- ValidatedPelvisImu.

This module also observes ROS time across calls. A backward time jump at or
above the configured threshold atomically clears both source caches and begins
a new synchronization epoch.

The module intentionally creates no ROS publishers, subscriptions, timers,
services, or actuator commands.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
import math
from threading import RLock
from typing import Any, Mapping, Optional

from humanoid_state_processing.joint_state_mapper import CanonicalJointState
from humanoid_state_processing.pelvis_imu_validator import ValidatedPelvisImu


NANOSECONDS_PER_SECOND = 1_000_000_000


class RosTimeObservationKind(str, Enum):
    """Classification of one observed ROS-time value."""

    INITIALIZED = "initialized"
    FORWARD_OR_EQUAL = "forward_or_equal"
    SUBTHRESHOLD_BACKWARD = "subthreshold_backward"
    RESET = "reset"


class CacheSource(str, Enum):
    """Validated source record stored by the cache."""

    JOINT_STATE = "joint_state"
    PELVIS_IMU = "pelvis_imu"


@dataclass(frozen=True)
class CacheStoreResult:
    """Result of replacing one validated source record."""

    source: CacheSource
    epoch_id: int
    source_stamp_nanoseconds: int
    replaced_existing_record: bool
    previous_source_stamp_nanoseconds: int
    source_updates_in_epoch: int
    total_source_updates: int


@dataclass(frozen=True)
class RosTimeObservation:
    """Immutable result of one stateful ROS-time observation."""

    kind: RosTimeObservationKind
    observed_time_nanoseconds: int
    previous_effective_time_nanoseconds: Optional[int]
    effective_time_nanoseconds: int
    epoch_start_nanoseconds: int
    epoch_id: int

    backward_jump_sec: float
    reset_threshold_sec: float

    reset_detected: bool
    caches_cleared: bool
    joint_cache_was_present: bool
    imu_cache_was_present: bool
    reset_count: int


@dataclass(frozen=True)
class ValidatedSourceCacheSnapshot:
    """Atomic immutable view of the current synchronization epoch."""

    epoch_id: int
    epoch_start_nanoseconds: int
    effective_time_nanoseconds: int
    latest_observed_time_nanoseconds: int

    joint_state: Optional[CanonicalJointState]
    pelvis_imu: Optional[ValidatedPelvisImu]

    joint_record_present: bool
    imu_record_present: bool
    both_sources_received_in_epoch: bool

    joint_updates_in_epoch: int
    imu_updates_in_epoch: int
    total_joint_updates: int
    total_imu_updates: int
    reset_count: int


class ValidatedSourceCache:
    """Thread-safe validated source cache with ROS-time reset handling."""

    def __init__(self, parameters: Mapping[str, Any]) -> None:
        """Load the contract-bound reset policy and initialize empty state."""

        threshold = parameters.get(
            "backward_time_jump_threshold_sec"
        )

        if (
            isinstance(threshold, bool)
            or not isinstance(threshold, (int, float))
            or not math.isfinite(float(threshold))
            or float(threshold) <= 0.0
        ):
            raise ValueError(
                "backward_time_jump_threshold_sec must be a finite "
                f"positive number, received {threshold!r}"
            )

        self._reset_threshold_sec = float(threshold)
        self._reset_threshold_ns = int(
            round(
                self._reset_threshold_sec
                * NANOSECONDS_PER_SECOND
            )
        )

        self._detect_backward_jump = self._require_bool(
            parameters.get("detect_backward_ros_time_jump"),
            "detect_backward_ros_time_jump",
        )

        self._clear_after_backward_jump = self._require_bool(
            parameters.get(
                "clear_cached_sources_after_backward_time_jump"
            ),
            "clear_cached_sources_after_backward_time_jump",
        )

        self._require_new_after_backward_jump = self._require_bool(
            parameters.get(
                "require_new_sources_after_backward_time_jump"
            ),
            "require_new_sources_after_backward_time_jump",
        )

        # The clean Layer 03-01 architecture requires all three protections.
        # Unsupported alternatives are rejected during object construction.
        if not self._detect_backward_jump:
            raise ValueError(
                "detect_backward_ros_time_jump must be true"
            )

        if not self._clear_after_backward_jump:
            raise ValueError(
                "clear_cached_sources_after_backward_time_jump "
                "must be true"
            )

        if not self._require_new_after_backward_jump:
            raise ValueError(
                "require_new_sources_after_backward_time_jump "
                "must be true"
            )

        # One lock protects clock state, epoch state, both source caches, and
        # counters. A snapshot can therefore never combine different epochs.
        self._lock = RLock()

        self._epoch_id = 0
        self._epoch_start_ns: Optional[int] = None
        self._effective_time_ns: Optional[int] = None
        self._latest_observed_time_ns: Optional[int] = None

        self._joint_state: Optional[CanonicalJointState] = None
        self._pelvis_imu: Optional[ValidatedPelvisImu] = None

        self._joint_updates_in_epoch = 0
        self._imu_updates_in_epoch = 0
        self._total_joint_updates = 0
        self._total_imu_updates = 0
        self._reset_count = 0

    @staticmethod
    def _require_bool(value: Any, name: str) -> bool:
        """Require one exact Boolean contract parameter."""

        if not isinstance(value, bool):
            raise ValueError(
                f"{name} must be bool, received {value!r}"
            )

        return value

    @staticmethod
    def _validate_nanosecond_time(value: Any, name: str) -> int:
        """Require one nonnegative integer ROS-time value."""

        if (
            isinstance(value, bool)
            or not isinstance(value, int)
            or value < 0
        ):
            raise ValueError(
                f"{name} must be a nonnegative integer, "
                f"received {value!r}"
            )

        return value

    @property
    def reset_threshold_sec(self) -> float:
        """Return the inclusive backward-jump reset threshold."""

        return self._reset_threshold_sec

    @property
    def reset_count(self) -> int:
        """Return the number of detected ROS-time resets."""

        with self._lock:
            return self._reset_count

    @property
    def epoch_id(self) -> int:
        """Return the current synchronization epoch identifier."""

        with self._lock:
            return self._epoch_id

    def observe_ros_time(
        self,
        current_time_nanoseconds: int,
    ) -> RosTimeObservation:
        """Observe ROS time and atomically reset caches when required."""

        current_ns = self._validate_nanosecond_time(
            current_time_nanoseconds,
            "current_time_nanoseconds",
        )

        with self._lock:
            previous_effective_ns = self._effective_time_ns

            # The first observation establishes epoch zero.
            if previous_effective_ns is None:
                self._epoch_start_ns = current_ns
                self._effective_time_ns = current_ns
                self._latest_observed_time_ns = current_ns

                return RosTimeObservation(
                    kind=RosTimeObservationKind.INITIALIZED,
                    observed_time_nanoseconds=current_ns,
                    previous_effective_time_nanoseconds=None,
                    effective_time_nanoseconds=current_ns,
                    epoch_start_nanoseconds=current_ns,
                    epoch_id=self._epoch_id,
                    backward_jump_sec=0.0,
                    reset_threshold_sec=self._reset_threshold_sec,
                    reset_detected=False,
                    caches_cleared=False,
                    joint_cache_was_present=False,
                    imu_cache_was_present=False,
                    reset_count=self._reset_count,
                )

            self._latest_observed_time_ns = current_ns

            # Normal forward or repeated time advances the effective clock.
            if current_ns >= previous_effective_ns:
                self._effective_time_ns = current_ns

                return RosTimeObservation(
                    kind=RosTimeObservationKind.FORWARD_OR_EQUAL,
                    observed_time_nanoseconds=current_ns,
                    previous_effective_time_nanoseconds=(
                        previous_effective_ns
                    ),
                    effective_time_nanoseconds=current_ns,
                    epoch_start_nanoseconds=self._required_epoch_start(),
                    epoch_id=self._epoch_id,
                    backward_jump_sec=0.0,
                    reset_threshold_sec=self._reset_threshold_sec,
                    reset_detected=False,
                    caches_cleared=False,
                    joint_cache_was_present=(
                        self._joint_state is not None
                    ),
                    imu_cache_was_present=(
                        self._pelvis_imu is not None
                    ),
                    reset_count=self._reset_count,
                )

            backward_jump_ns = previous_effective_ns - current_ns
            backward_jump_sec = (
                backward_jump_ns / NANOSECONDS_PER_SECOND
            )

            # Small backward observations are treated as clock-observation
            # jitter. The effective clock remains at its monotonic high-water
            # mark, and no source record is removed.
            if backward_jump_ns < self._reset_threshold_ns:
                return RosTimeObservation(
                    kind=(
                        RosTimeObservationKind.SUBTHRESHOLD_BACKWARD
                    ),
                    observed_time_nanoseconds=current_ns,
                    previous_effective_time_nanoseconds=(
                        previous_effective_ns
                    ),
                    effective_time_nanoseconds=previous_effective_ns,
                    epoch_start_nanoseconds=self._required_epoch_start(),
                    epoch_id=self._epoch_id,
                    backward_jump_sec=backward_jump_sec,
                    reset_threshold_sec=self._reset_threshold_sec,
                    reset_detected=False,
                    caches_cleared=False,
                    joint_cache_was_present=(
                        self._joint_state is not None
                    ),
                    imu_cache_was_present=(
                        self._pelvis_imu is not None
                    ),
                    reset_count=self._reset_count,
                )

            # A real reset begins a new epoch. Both caches are cleared under
            # the same lock so no mixed-generation snapshot can be produced.
            joint_was_present = self._joint_state is not None
            imu_was_present = self._pelvis_imu is not None

            self._clear_sources_locked()

            self._reset_count += 1
            self._epoch_id += 1
            self._epoch_start_ns = current_ns
            self._effective_time_ns = current_ns

            return RosTimeObservation(
                kind=RosTimeObservationKind.RESET,
                observed_time_nanoseconds=current_ns,
                previous_effective_time_nanoseconds=(
                    previous_effective_ns
                ),
                effective_time_nanoseconds=current_ns,
                epoch_start_nanoseconds=current_ns,
                epoch_id=self._epoch_id,
                backward_jump_sec=backward_jump_sec,
                reset_threshold_sec=self._reset_threshold_sec,
                reset_detected=True,
                caches_cleared=True,
                joint_cache_was_present=joint_was_present,
                imu_cache_was_present=imu_was_present,
                reset_count=self._reset_count,
            )

    def store_joint_state(
        self,
        record: CanonicalJointState,
    ) -> CacheStoreResult:
        """Replace the latest validated joint record in the current epoch."""

        if not isinstance(record, CanonicalJointState):
            raise TypeError(
                "record must be CanonicalJointState"
            )

        with self._lock:
            self._require_initialized_locked()

            previous = self._joint_state
            self._joint_state = record
            self._joint_updates_in_epoch += 1
            self._total_joint_updates += 1

            return CacheStoreResult(
                source=CacheSource.JOINT_STATE,
                epoch_id=self._epoch_id,
                source_stamp_nanoseconds=record.stamp_nanoseconds,
                replaced_existing_record=previous is not None,
                previous_source_stamp_nanoseconds=(
                    0
                    if previous is None
                    else previous.stamp_nanoseconds
                ),
                source_updates_in_epoch=(
                    self._joint_updates_in_epoch
                ),
                total_source_updates=self._total_joint_updates,
            )

    def store_pelvis_imu(
        self,
        record: ValidatedPelvisImu,
    ) -> CacheStoreResult:
        """Replace the latest validated IMU record in the current epoch."""

        if not isinstance(record, ValidatedPelvisImu):
            raise TypeError(
                "record must be ValidatedPelvisImu"
            )

        with self._lock:
            self._require_initialized_locked()

            previous = self._pelvis_imu
            self._pelvis_imu = record
            self._imu_updates_in_epoch += 1
            self._total_imu_updates += 1

            return CacheStoreResult(
                source=CacheSource.PELVIS_IMU,
                epoch_id=self._epoch_id,
                source_stamp_nanoseconds=record.stamp_nanoseconds,
                replaced_existing_record=previous is not None,
                previous_source_stamp_nanoseconds=(
                    0
                    if previous is None
                    else previous.stamp_nanoseconds
                ),
                source_updates_in_epoch=(
                    self._imu_updates_in_epoch
                ),
                total_source_updates=self._total_imu_updates,
            )

    def snapshot(self) -> ValidatedSourceCacheSnapshot:
        """Return one atomic immutable view of the current epoch."""

        with self._lock:
            self._require_initialized_locked()

            joint_present = self._joint_state is not None
            imu_present = self._pelvis_imu is not None

            return ValidatedSourceCacheSnapshot(
                epoch_id=self._epoch_id,
                epoch_start_nanoseconds=self._required_epoch_start(),
                effective_time_nanoseconds=(
                    self._required_effective_time()
                ),
                latest_observed_time_nanoseconds=(
                    self._required_latest_observed_time()
                ),
                joint_state=self._joint_state,
                pelvis_imu=self._pelvis_imu,
                joint_record_present=joint_present,
                imu_record_present=imu_present,
                both_sources_received_in_epoch=(
                    joint_present and imu_present
                ),
                joint_updates_in_epoch=(
                    self._joint_updates_in_epoch
                ),
                imu_updates_in_epoch=self._imu_updates_in_epoch,
                total_joint_updates=self._total_joint_updates,
                total_imu_updates=self._total_imu_updates,
                reset_count=self._reset_count,
            )

    def _clear_sources_locked(self) -> None:
        """Clear both sources and reset per-epoch counters under the lock."""

        self._joint_state = None
        self._pelvis_imu = None
        self._joint_updates_in_epoch = 0
        self._imu_updates_in_epoch = 0

    def _require_initialized_locked(self) -> None:
        """Require at least one ROS-time observation before cache use."""

        if (
            self._epoch_start_ns is None
            or self._effective_time_ns is None
            or self._latest_observed_time_ns is None
        ):
            raise RuntimeError(
                "observe_ros_time() must initialize the cache "
                "before source storage or snapshot generation"
            )

    def _required_epoch_start(self) -> int:
        """Return initialized epoch time for internal locked callers."""

        if self._epoch_start_ns is None:
            raise RuntimeError("cache epoch is not initialized")

        return self._epoch_start_ns

    def _required_effective_time(self) -> int:
        """Return initialized effective time for internal locked callers."""

        if self._effective_time_ns is None:
            raise RuntimeError("effective ROS time is not initialized")

        return self._effective_time_ns

    def _required_latest_observed_time(self) -> int:
        """Return the most recently supplied raw ROS-time observation."""

        if self._latest_observed_time_ns is None:
            raise RuntimeError("observed ROS time is not initialized")

        return self._latest_observed_time_ns


__all__ = [
    "CacheSource",
    "CacheStoreResult",
    "RosTimeObservation",
    "RosTimeObservationKind",
    "ValidatedSourceCache",
    "ValidatedSourceCacheSnapshot",
]
