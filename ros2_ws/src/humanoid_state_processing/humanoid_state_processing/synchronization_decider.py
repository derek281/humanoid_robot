"""Evaluate source freshness, timestamp skew, and synchronization validity.

This module receives immutable records that have already passed structural
validation:

- CanonicalJointState from joint_state_mapper;
- ValidatedPelvisImu from pelvis_imu_validator.

It evaluates only source availability and temporal consistency. It creates no
ROS publishers, subscriptions, timers, services, or actuator commands.

Cache ownership and backward-clock-jump handling remain separate concerns.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
import math
from typing import Any, Mapping, Optional

from humanoid_state_processing.joint_state_mapper import CanonicalJointState
from humanoid_state_processing.pelvis_imu_validator import ValidatedPelvisImu


NANOSECONDS_PER_SECOND = 1_000_000_000


class SynchronizationReason(str, Enum):
    """Deterministic result of one synchronization decision."""

    MISSING_BOTH_SOURCES = "missing_both_sources"
    MISSING_JOINT_STATE = "missing_joint_state"
    MISSING_PELVIS_IMU = "missing_pelvis_imu"
    BOTH_SOURCES_FROM_FUTURE = "both_sources_from_future"
    JOINT_STATE_FROM_FUTURE = "joint_state_from_future"
    PELVIS_IMU_FROM_FUTURE = "pelvis_imu_from_future"
    BOTH_SOURCES_STALE = "both_sources_stale"
    JOINT_STATE_STALE = "joint_state_stale"
    PELVIS_IMU_STALE = "pelvis_imu_stale"
    SOURCE_SKEW_EXCEEDED = "source_skew_exceeded"
    SYNCHRONIZED = "synchronized"


@dataclass(frozen=True)
class SourceTimingStatus:
    """Temporal status of one structurally validated source record."""

    present: bool
    source_stamp_nanoseconds: int
    signed_age_sec: float
    age_sec: float
    future_offset_sec: float
    timestamp_within_future_tolerance: bool
    fresh: bool
    valid_for_synchronization: bool


@dataclass(frozen=True)
class SynchronizationDecision:
    """Immutable result of one aggregation-time synchronization evaluation."""

    decision_time_nanoseconds: int
    startup_epoch_nanoseconds: int
    elapsed_since_startup_sec: float
    within_startup_grace: bool

    joint_timing: SourceTimingStatus
    imu_timing: SourceTimingStatus

    source_skew_sec: float
    source_skew_within_limit: bool

    output_stamp_sec: int
    output_stamp_nanosec: int
    output_stamp_nanoseconds: int

    joint_state_valid: bool
    imu_valid: bool
    synchronized: bool
    reason: SynchronizationReason
    should_publish: bool


class SynchronizationDecider:
    """Apply the frozen Layer 03-01 temporal synchronization policy."""

    def __init__(self, parameters: Mapping[str, Any]) -> None:
        """Copy and validate the contract-bound timing parameters."""

        self._max_joint_age_sec = self._require_positive_number(
            parameters.get("max_joint_age_sec"),
            "max_joint_age_sec",
        )

        self._max_imu_age_sec = self._require_positive_number(
            parameters.get("max_imu_age_sec"),
            "max_imu_age_sec",
        )

        self._max_source_skew_sec = self._require_positive_number(
            parameters.get("max_source_skew_sec"),
            "max_source_skew_sec",
        )

        self._future_stamp_tolerance_sec = self._require_positive_number(
            parameters.get("future_stamp_tolerance_sec"),
            "future_stamp_tolerance_sec",
        )

        self._startup_grace_period_sec = self._require_positive_number(
            parameters.get("startup_grace_period_sec"),
            "startup_grace_period_sec",
        )

        self._publish_during_startup = self._require_bool(
            parameters.get("publish_during_startup"),
            "publish_during_startup",
        )

        self._publish_invalid_snapshots = self._require_bool(
            parameters.get("publish_invalid_snapshots"),
            "publish_invalid_snapshots",
        )

        synchronization_method = self._require_nonempty_string(
            parameters.get("synchronization_method"),
            "synchronization_method",
        )

        interpolation_policy = self._require_nonempty_string(
            parameters.get("interpolation_policy"),
            "interpolation_policy",
        )

        extrapolation_policy = self._require_nonempty_string(
            parameters.get("extrapolation_policy"),
            "extrapolation_policy",
        )

        output_stamp_policy = self._require_nonempty_string(
            parameters.get("output_stamp_policy"),
            "output_stamp_policy",
        )

        source_skew_policy = self._require_nonempty_string(
            parameters.get("source_skew_policy"),
            "source_skew_policy",
        )

        if synchronization_method != "latest_validated_sample_snapshot":
            raise ValueError(
                "synchronization_method must be "
                "'latest_validated_sample_snapshot'"
            )

        if interpolation_policy != "none":
            raise ValueError("interpolation_policy must be 'none'")

        if extrapolation_policy != "none":
            raise ValueError("extrapolation_policy must be 'none'")

        if output_stamp_policy != "latest_source_stamp":
            raise ValueError(
                "output_stamp_policy must be 'latest_source_stamp'"
            )

        if source_skew_policy != "absolute_difference":
            raise ValueError(
                "source_skew_policy must be 'absolute_difference'"
            )

        if self._max_source_skew_sec > min(
            self._max_joint_age_sec,
            self._max_imu_age_sec,
        ):
            raise ValueError(
                "max_source_skew_sec must not exceed a freshness limit"
            )

        if (
            self._future_stamp_tolerance_sec
            > self._max_source_skew_sec
        ):
            raise ValueError(
                "future_stamp_tolerance_sec must not exceed "
                "max_source_skew_sec"
            )

        self._max_joint_age_ns = self._seconds_to_nanoseconds(
            self._max_joint_age_sec
        )

        self._max_imu_age_ns = self._seconds_to_nanoseconds(
            self._max_imu_age_sec
        )

        self._max_source_skew_ns = self._seconds_to_nanoseconds(
            self._max_source_skew_sec
        )

        self._future_stamp_tolerance_ns = self._seconds_to_nanoseconds(
            self._future_stamp_tolerance_sec
        )

        self._startup_grace_period_ns = self._seconds_to_nanoseconds(
            self._startup_grace_period_sec
        )

    @staticmethod
    def _require_bool(value: Any, name: str) -> bool:
        """Require one exact Boolean parameter."""

        if not isinstance(value, bool):
            raise ValueError(
                f"{name} must be bool, received {value!r}"
            )

        return value

    @staticmethod
    def _require_nonempty_string(value: Any, name: str) -> str:
        """Require one nonempty string parameter."""

        if not isinstance(value, str) or not value:
            raise ValueError(
                f"{name} must be a nonempty string, received {value!r}"
            )

        return value

    @staticmethod
    def _require_positive_number(value: Any, name: str) -> float:
        """Require one finite positive numeric parameter."""

        if (
            isinstance(value, bool)
            or not isinstance(value, (int, float))
            or not math.isfinite(float(value))
            or float(value) <= 0.0
        ):
            raise ValueError(
                f"{name} must be a finite positive number, "
                f"received {value!r}"
            )

        return float(value)

    @staticmethod
    def _seconds_to_nanoseconds(value_sec: float) -> int:
        """Convert a positive duration to an integer nanosecond threshold."""

        return int(round(value_sec * NANOSECONDS_PER_SECOND))

    @staticmethod
    def _validate_nanosecond_time(value: Any, name: str) -> int:
        """Require a nonnegative integer ROS-time value."""

        if (
            isinstance(value, bool)
            or not isinstance(value, int)
            or value < 0
        ):
            raise ValueError(
                f"{name} must be a nonnegative integer, received {value!r}"
            )

        return value

    @property
    def max_joint_age_sec(self) -> float:
        """Return the maximum accepted joint-source age."""

        return self._max_joint_age_sec

    @property
    def max_imu_age_sec(self) -> float:
        """Return the maximum accepted IMU-source age."""

        return self._max_imu_age_sec

    @property
    def max_source_skew_sec(self) -> float:
        """Return the maximum accepted absolute source timestamp skew."""

        return self._max_source_skew_sec

    @property
    def future_stamp_tolerance_sec(self) -> float:
        """Return the accepted source lead over current ROS time."""

        return self._future_stamp_tolerance_sec

    @property
    def startup_grace_period_sec(self) -> float:
        """Return the initial grace period for broadcaster startup."""

        return self._startup_grace_period_sec

    def decide(
        self,
        *,
        joint_state: Optional[CanonicalJointState],
        pelvis_imu: Optional[ValidatedPelvisImu],
        current_time_nanoseconds: int,
        startup_epoch_nanoseconds: int,
    ) -> SynchronizationDecision:
        """Evaluate one pair of latest validated source records."""

        current_ns = self._validate_nanosecond_time(
            current_time_nanoseconds,
            "current_time_nanoseconds",
        )

        startup_ns = self._validate_nanosecond_time(
            startup_epoch_nanoseconds,
            "startup_epoch_nanoseconds",
        )

        if current_ns < startup_ns:
            raise ValueError(
                "current_time_nanoseconds is earlier than "
                "startup_epoch_nanoseconds; the time-reset manager must "
                "establish a new startup epoch before synchronization"
            )

        if joint_state is not None and not isinstance(
            joint_state,
            CanonicalJointState,
        ):
            raise TypeError(
                "joint_state must be CanonicalJointState or None"
            )

        if pelvis_imu is not None and not isinstance(
            pelvis_imu,
            ValidatedPelvisImu,
        ):
            raise TypeError(
                "pelvis_imu must be ValidatedPelvisImu or None"
            )

        elapsed_ns = current_ns - startup_ns
        within_startup_grace = (
            elapsed_ns <= self._startup_grace_period_ns
        )

        joint_timing = self._evaluate_source(
            source_stamp_nanoseconds=(
                None
                if joint_state is None
                else joint_state.stamp_nanoseconds
            ),
            current_time_nanoseconds=current_ns,
            maximum_age_nanoseconds=self._max_joint_age_ns,
        )

        imu_timing = self._evaluate_source(
            source_stamp_nanoseconds=(
                None
                if pelvis_imu is None
                else pelvis_imu.stamp_nanoseconds
            ),
            current_time_nanoseconds=current_ns,
            maximum_age_nanoseconds=self._max_imu_age_ns,
        )

        (
            source_skew_sec,
            source_skew_within_limit,
        ) = self._evaluate_source_skew(
            joint_timing,
            imu_timing,
        )

        reason = self._select_reason(
            joint_timing,
            imu_timing,
            source_skew_within_limit,
        )

        synchronized = (
            reason == SynchronizationReason.SYNCHRONIZED
        )

        output_stamp_ns = self._select_output_stamp(
            joint_timing,
            imu_timing,
        )

        output_stamp_sec = (
            output_stamp_ns // NANOSECONDS_PER_SECOND
        )

        output_stamp_nanosec = (
            output_stamp_ns % NANOSECONDS_PER_SECOND
        )

        should_publish = self._select_publish_decision(
            synchronized=synchronized,
            within_startup_grace=within_startup_grace,
        )

        return SynchronizationDecision(
            decision_time_nanoseconds=current_ns,
            startup_epoch_nanoseconds=startup_ns,
            elapsed_since_startup_sec=(
                elapsed_ns / NANOSECONDS_PER_SECOND
            ),
            within_startup_grace=within_startup_grace,
            joint_timing=joint_timing,
            imu_timing=imu_timing,
            source_skew_sec=source_skew_sec,
            source_skew_within_limit=source_skew_within_limit,
            output_stamp_sec=output_stamp_sec,
            output_stamp_nanosec=output_stamp_nanosec,
            output_stamp_nanoseconds=output_stamp_ns,
            joint_state_valid=(
                joint_timing.valid_for_synchronization
            ),
            imu_valid=(
                imu_timing.valid_for_synchronization
            ),
            synchronized=synchronized,
            reason=reason,
            should_publish=should_publish,
        )

    def _evaluate_source(
        self,
        *,
        source_stamp_nanoseconds: Optional[int],
        current_time_nanoseconds: int,
        maximum_age_nanoseconds: int,
    ) -> SourceTimingStatus:
        """Evaluate availability, future offset, and freshness for one source."""

        if source_stamp_nanoseconds is None:
            return SourceTimingStatus(
                present=False,
                source_stamp_nanoseconds=0,
                signed_age_sec=math.nan,
                age_sec=math.nan,
                future_offset_sec=math.nan,
                timestamp_within_future_tolerance=False,
                fresh=False,
                valid_for_synchronization=False,
            )

        source_ns = self._validate_nanosecond_time(
            source_stamp_nanoseconds,
            "source_stamp_nanoseconds",
        )

        signed_age_ns = current_time_nanoseconds - source_ns
        future_offset_ns = max(0, -signed_age_ns)

        timestamp_within_future_tolerance = (
            future_offset_ns <= self._future_stamp_tolerance_ns
        )

        nonnegative_age_ns = max(0, signed_age_ns)

        fresh = (
            timestamp_within_future_tolerance
            and nonnegative_age_ns <= maximum_age_nanoseconds
        )

        return SourceTimingStatus(
            present=True,
            source_stamp_nanoseconds=source_ns,
            signed_age_sec=(
                signed_age_ns / NANOSECONDS_PER_SECOND
            ),
            age_sec=(
                nonnegative_age_ns / NANOSECONDS_PER_SECOND
            ),
            future_offset_sec=(
                future_offset_ns / NANOSECONDS_PER_SECOND
            ),
            timestamp_within_future_tolerance=(
                timestamp_within_future_tolerance
            ),
            fresh=fresh,
            valid_for_synchronization=fresh,
        )

    def _evaluate_source_skew(
        self,
        joint_timing: SourceTimingStatus,
        imu_timing: SourceTimingStatus,
    ) -> tuple[float, bool]:
        """Calculate absolute skew only when both source records exist."""

        if not joint_timing.present or not imu_timing.present:
            return math.nan, False

        skew_ns = abs(
            joint_timing.source_stamp_nanoseconds
            - imu_timing.source_stamp_nanoseconds
        )

        return (
            skew_ns / NANOSECONDS_PER_SECOND,
            skew_ns <= self._max_source_skew_ns,
        )

    @staticmethod
    def _select_output_stamp(
        joint_timing: SourceTimingStatus,
        imu_timing: SourceTimingStatus,
    ) -> int:
        """Use the latest available source timestamp, or zero if absent."""

        source_stamps = []

        if joint_timing.present:
            source_stamps.append(
                joint_timing.source_stamp_nanoseconds
            )

        if imu_timing.present:
            source_stamps.append(
                imu_timing.source_stamp_nanoseconds
            )

        if not source_stamps:
            return 0

        return max(source_stamps)

    def _select_publish_decision(
        self,
        *,
        synchronized: bool,
        within_startup_grace: bool,
    ) -> bool:
        """Apply startup and invalid-snapshot publication policy."""

        if synchronized:
            return True

        if within_startup_grace:
            return self._publish_during_startup

        return self._publish_invalid_snapshots

    @staticmethod
    def _select_reason(
        joint_timing: SourceTimingStatus,
        imu_timing: SourceTimingStatus,
        source_skew_within_limit: bool,
    ) -> SynchronizationReason:
        """Choose one deterministic reason using the frozen precedence order."""

        if not joint_timing.present and not imu_timing.present:
            return SynchronizationReason.MISSING_BOTH_SOURCES

        if not joint_timing.present:
            return SynchronizationReason.MISSING_JOINT_STATE

        if not imu_timing.present:
            return SynchronizationReason.MISSING_PELVIS_IMU

        joint_future_invalid = (
            not joint_timing.timestamp_within_future_tolerance
        )

        imu_future_invalid = (
            not imu_timing.timestamp_within_future_tolerance
        )

        if joint_future_invalid and imu_future_invalid:
            return SynchronizationReason.BOTH_SOURCES_FROM_FUTURE

        if joint_future_invalid:
            return SynchronizationReason.JOINT_STATE_FROM_FUTURE

        if imu_future_invalid:
            return SynchronizationReason.PELVIS_IMU_FROM_FUTURE

        joint_stale = not joint_timing.fresh
        imu_stale = not imu_timing.fresh

        if joint_stale and imu_stale:
            return SynchronizationReason.BOTH_SOURCES_STALE

        if joint_stale:
            return SynchronizationReason.JOINT_STATE_STALE

        if imu_stale:
            return SynchronizationReason.PELVIS_IMU_STALE

        if not source_skew_within_limit:
            return SynchronizationReason.SOURCE_SKEW_EXCEEDED

        return SynchronizationReason.SYNCHRONIZED


__all__ = [
    "SourceTimingStatus",
    "SynchronizationDecider",
    "SynchronizationDecision",
    "SynchronizationReason",
]
