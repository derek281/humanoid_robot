"""Track aggregator outcomes and build one ROS DiagnosticStatus message.

The diagnostics tracker records cumulative, process-lifetime counters for:

- accepted and rejected JointState messages;
- accepted and rejected pelvis IMU messages;
- synchronization decisions by reason;
- ROS-time observations and resets;
- synchronized, invalid, and suppressed publications;
- internal HumanoidState snapshot-construction errors.

The status builder combines those counters with the current cache snapshot and
synchronization decision.

This module creates no ROS publisher, subscription, timer, service, or
actuator command. The future aggregator node will publish the generated status
through its /diagnostics publisher.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
import math
from threading import RLock
from typing import Any, Mapping, Optional

from diagnostic_msgs.msg import DiagnosticStatus, KeyValue
from humanoid_control_msgs.msg import HumanoidState

from humanoid_state_processing.humanoid_state_snapshot_builder import (
    SnapshotBuildError,
)
from humanoid_state_processing.joint_state_mapper import (
    JointStateValidationError,
)
from humanoid_state_processing.pelvis_imu_validator import (
    PelvisImuValidationError,
)
from humanoid_state_processing.synchronization_decider import (
    SynchronizationDecision,
    SynchronizationReason,
)
from humanoid_state_processing.validated_source_cache import (
    RosTimeObservation,
    ValidatedSourceCacheSnapshot,
)


@dataclass(frozen=True)
class DiagnosticsCountersSnapshot:
    """Immutable process-lifetime diagnostic counters and latest events."""

    joint_messages_received: int
    joint_messages_accepted: int
    joint_messages_rejected: int

    imu_messages_received: int
    imu_messages_accepted: int
    imu_messages_rejected: int

    synchronization_decisions_total: int
    time_observations_total: int
    time_resets_total: int

    publications_total: int
    synchronized_publications: int
    invalid_publications: int
    suppressed_publications: int

    snapshot_build_errors_total: int
    internal_error_active: bool

    last_joint_error_code: str
    last_joint_error_detail: str
    last_imu_error_code: str
    last_imu_error_detail: str
    last_synchronization_reason: str
    last_snapshot_error_code: str
    last_snapshot_error_detail: str

    last_published_sequence: Optional[int]
    last_reset_epoch_id: Optional[int]
    last_backward_jump_sec: float

    joint_rejection_counts: tuple[tuple[str, int], ...]
    imu_rejection_counts: tuple[tuple[str, int], ...]
    synchronization_reason_counts: tuple[tuple[str, int], ...]
    snapshot_error_counts: tuple[tuple[str, int], ...]


class AggregatorDiagnosticsTracker:
    """Thread-safe process-lifetime diagnostic event tracker."""

    def __init__(self) -> None:
        """Initialize all counters and latest-event fields."""

        self._lock = RLock()

        self._joint_messages_received = 0
        self._joint_messages_accepted = 0
        self._joint_messages_rejected = 0

        self._imu_messages_received = 0
        self._imu_messages_accepted = 0
        self._imu_messages_rejected = 0

        self._synchronization_decisions_total = 0
        self._time_observations_total = 0
        self._time_resets_total = 0

        self._publications_total = 0
        self._synchronized_publications = 0
        self._invalid_publications = 0
        self._suppressed_publications = 0

        self._snapshot_build_errors_total = 0
        self._internal_error_active = False

        self._last_joint_error_code = ""
        self._last_joint_error_detail = ""
        self._last_imu_error_code = ""
        self._last_imu_error_detail = ""
        self._last_synchronization_reason = ""
        self._last_snapshot_error_code = ""
        self._last_snapshot_error_detail = ""

        self._last_published_sequence: Optional[int] = None
        self._last_reset_epoch_id: Optional[int] = None
        self._last_backward_jump_sec = math.nan

        self._joint_rejection_counts: Counter[str] = Counter()
        self._imu_rejection_counts: Counter[str] = Counter()
        self._synchronization_reason_counts: Counter[str] = Counter()
        self._snapshot_error_counts: Counter[str] = Counter()

    def record_joint_accepted(self) -> None:
        """Record one structurally accepted JointState callback."""

        with self._lock:
            self._joint_messages_received += 1
            self._joint_messages_accepted += 1

    def record_joint_rejected(
        self,
        error: JointStateValidationError,
    ) -> None:
        """Record one rejected JointState and its deterministic reason."""

        if not isinstance(error, JointStateValidationError):
            raise TypeError(
                "error must be JointStateValidationError"
            )

        code = error.code.value

        with self._lock:
            self._joint_messages_received += 1
            self._joint_messages_rejected += 1
            self._joint_rejection_counts[code] += 1
            self._last_joint_error_code = code
            self._last_joint_error_detail = error.detail

    def record_imu_accepted(self) -> None:
        """Record one structurally accepted pelvis IMU callback."""

        with self._lock:
            self._imu_messages_received += 1
            self._imu_messages_accepted += 1

    def record_imu_rejected(
        self,
        error: PelvisImuValidationError,
    ) -> None:
        """Record one rejected pelvis IMU and its deterministic reason."""

        if not isinstance(error, PelvisImuValidationError):
            raise TypeError(
                "error must be PelvisImuValidationError"
            )

        code = error.code.value

        with self._lock:
            self._imu_messages_received += 1
            self._imu_messages_rejected += 1
            self._imu_rejection_counts[code] += 1
            self._last_imu_error_code = code
            self._last_imu_error_detail = error.detail

    def record_synchronization_decision(
        self,
        decision: SynchronizationDecision,
    ) -> None:
        """Record one fixed-rate synchronization decision."""

        if not isinstance(decision, SynchronizationDecision):
            raise TypeError(
                "decision must be SynchronizationDecision"
            )

        reason = decision.reason.value

        with self._lock:
            self._synchronization_decisions_total += 1
            self._synchronization_reason_counts[reason] += 1
            self._last_synchronization_reason = reason

    def record_time_observation(
        self,
        observation: RosTimeObservation,
    ) -> None:
        """Record one ROS-time observation and any detected reset."""

        if not isinstance(observation, RosTimeObservation):
            raise TypeError(
                "observation must be RosTimeObservation"
            )

        with self._lock:
            self._time_observations_total += 1

            if observation.reset_detected:
                self._time_resets_total += 1
                self._last_reset_epoch_id = observation.epoch_id
                self._last_backward_jump_sec = (
                    observation.backward_jump_sec
                )

    def record_publication(
        self,
        message: HumanoidState,
    ) -> None:
        """Record one successful HumanoidState publication.

        A successful publication clears the active internal-error condition.
        Historical error counters and last-error fields remain available.
        """

        if not isinstance(message, HumanoidState):
            raise TypeError(
                "message must be humanoid_control_msgs.msg.HumanoidState"
            )

        with self._lock:
            self._publications_total += 1
            self._last_published_sequence = int(message.sequence)

            if message.synchronized:
                self._synchronized_publications += 1
            else:
                self._invalid_publications += 1

            self._internal_error_active = False

    def record_suppressed_publication(
        self,
        decision: SynchronizationDecision,
    ) -> None:
        """Record a valid no-publish decision from runtime policy."""

        if not isinstance(decision, SynchronizationDecision):
            raise TypeError(
                "decision must be SynchronizationDecision"
            )

        if decision.should_publish:
            raise ValueError(
                "cannot record a suppressed publication when "
                "decision.should_publish is true"
            )

        with self._lock:
            self._suppressed_publications += 1

    def record_snapshot_build_error(
        self,
        error: SnapshotBuildError,
    ) -> None:
        """Record an internal message-construction failure."""

        if not isinstance(error, SnapshotBuildError):
            raise TypeError(
                "error must be SnapshotBuildError"
            )

        code = error.code.value

        with self._lock:
            self._snapshot_build_errors_total += 1
            self._snapshot_error_counts[code] += 1
            self._last_snapshot_error_code = code
            self._last_snapshot_error_detail = error.detail
            self._internal_error_active = True

    def snapshot(self) -> DiagnosticsCountersSnapshot:
        """Return one immutable atomic view of all diagnostic history."""

        with self._lock:
            return DiagnosticsCountersSnapshot(
                joint_messages_received=(
                    self._joint_messages_received
                ),
                joint_messages_accepted=(
                    self._joint_messages_accepted
                ),
                joint_messages_rejected=(
                    self._joint_messages_rejected
                ),
                imu_messages_received=(
                    self._imu_messages_received
                ),
                imu_messages_accepted=(
                    self._imu_messages_accepted
                ),
                imu_messages_rejected=(
                    self._imu_messages_rejected
                ),
                synchronization_decisions_total=(
                    self._synchronization_decisions_total
                ),
                time_observations_total=(
                    self._time_observations_total
                ),
                time_resets_total=self._time_resets_total,
                publications_total=self._publications_total,
                synchronized_publications=(
                    self._synchronized_publications
                ),
                invalid_publications=(
                    self._invalid_publications
                ),
                suppressed_publications=(
                    self._suppressed_publications
                ),
                snapshot_build_errors_total=(
                    self._snapshot_build_errors_total
                ),
                internal_error_active=(
                    self._internal_error_active
                ),
                last_joint_error_code=(
                    self._last_joint_error_code
                ),
                last_joint_error_detail=(
                    self._last_joint_error_detail
                ),
                last_imu_error_code=self._last_imu_error_code,
                last_imu_error_detail=self._last_imu_error_detail,
                last_synchronization_reason=(
                    self._last_synchronization_reason
                ),
                last_snapshot_error_code=(
                    self._last_snapshot_error_code
                ),
                last_snapshot_error_detail=(
                    self._last_snapshot_error_detail
                ),
                last_published_sequence=(
                    self._last_published_sequence
                ),
                last_reset_epoch_id=self._last_reset_epoch_id,
                last_backward_jump_sec=(
                    self._last_backward_jump_sec
                ),
                joint_rejection_counts=tuple(
                    sorted(self._joint_rejection_counts.items())
                ),
                imu_rejection_counts=tuple(
                    sorted(self._imu_rejection_counts.items())
                ),
                synchronization_reason_counts=tuple(
                    sorted(
                        self._synchronization_reason_counts.items()
                    )
                ),
                snapshot_error_counts=tuple(
                    sorted(self._snapshot_error_counts.items())
                ),
            )


class AggregatorDiagnosticStatusBuilder:
    """Build one DiagnosticStatus from current and historical state."""

    STATUS_NAME = "humanoid_state_aggregator"
    HARDWARE_ID = "asimov_v1"
    LAYER = "03-01"

    def __init__(self, parameters: Mapping[str, Any]) -> None:
        """Load the diagnostic identity and publication contract."""

        diagnostics_topic = parameters.get("diagnostics_topic")
        synchronized_state_topic = parameters.get(
            "synchronized_state_topic"
        )
        publish_rate_hz = parameters.get(
            "diagnostics_publish_rate_hz"
        )

        if (
            not isinstance(diagnostics_topic, str)
            or not diagnostics_topic.startswith("/")
            or diagnostics_topic == "/"
        ):
            raise ValueError(
                "diagnostics_topic must be a non-root absolute topic"
            )

        if (
            not isinstance(synchronized_state_topic, str)
            or not synchronized_state_topic.startswith("/")
            or synchronized_state_topic == "/"
        ):
            raise ValueError(
                "synchronized_state_topic must be a non-root "
                "absolute topic"
            )

        if (
            isinstance(publish_rate_hz, bool)
            or not isinstance(publish_rate_hz, (int, float))
            or not math.isfinite(float(publish_rate_hz))
            or float(publish_rate_hz) <= 0.0
        ):
            raise ValueError(
                "diagnostics_publish_rate_hz must be a finite "
                "positive number"
            )

        self._diagnostics_topic = diagnostics_topic
        self._state_output_topic = synchronized_state_topic
        self._publish_rate_hz = float(publish_rate_hz)

    @property
    def diagnostics_topic(self) -> str:
        """Return the configured diagnostics output topic."""

        return self._diagnostics_topic

    @property
    def state_output_topic(self) -> str:
        """Return the synchronized state topic being diagnosed."""

        return self._state_output_topic

    @property
    def publish_rate_hz(self) -> float:
        """Return the fixed diagnostic publication rate."""

        return self._publish_rate_hz

    def build(
        self,
        *,
        counters: DiagnosticsCountersSnapshot,
        cache_snapshot: ValidatedSourceCacheSnapshot,
        decision: SynchronizationDecision,
    ) -> DiagnosticStatus:
        """Build one complete status without changing state decisions."""

        if not isinstance(counters, DiagnosticsCountersSnapshot):
            raise TypeError(
                "counters must be DiagnosticsCountersSnapshot"
            )

        if not isinstance(
            cache_snapshot,
            ValidatedSourceCacheSnapshot,
        ):
            raise TypeError(
                "cache_snapshot must be "
                "ValidatedSourceCacheSnapshot"
            )

        if not isinstance(decision, SynchronizationDecision):
            raise TypeError(
                "decision must be SynchronizationDecision"
            )

        self._validate_current_consistency(
            cache_snapshot,
            decision,
        )

        status = DiagnosticStatus()
        status.name = self.STATUS_NAME
        status.hardware_id = self.HARDWARE_ID

        status.level, status.message = self._select_level_and_message(
            counters,
            decision,
        )

        values = [
            self._key_value("layer", self.LAYER),
            self._key_value(
                "state_output_topic",
                self._state_output_topic,
            ),
            self._key_value(
                "diagnostics_topic",
                self._diagnostics_topic,
            ),
            self._key_value(
                "diagnostics_publish_rate_hz",
                self._format_float(self._publish_rate_hz),
            ),
            self._key_value(
                "synchronization_reason",
                decision.reason.value,
            ),
            self._key_value(
                "synchronized",
                self._format_bool(decision.synchronized),
            ),
            self._key_value(
                "should_publish",
                self._format_bool(decision.should_publish),
            ),
            self._key_value(
                "within_startup_grace",
                self._format_bool(
                    decision.within_startup_grace
                ),
            ),
            self._key_value(
                "epoch_id",
                str(cache_snapshot.epoch_id),
            ),
            self._key_value(
                "reset_count",
                str(cache_snapshot.reset_count),
            ),
            self._key_value(
                "joint_present",
                self._format_bool(
                    cache_snapshot.joint_record_present
                ),
            ),
            self._key_value(
                "joint_valid",
                self._format_bool(
                    decision.joint_state_valid
                ),
            ),
            self._key_value(
                "joint_age_sec",
                self._format_float(
                    decision.joint_timing.age_sec
                ),
            ),
            self._key_value(
                "imu_present",
                self._format_bool(
                    cache_snapshot.imu_record_present
                ),
            ),
            self._key_value(
                "imu_valid",
                self._format_bool(decision.imu_valid),
            ),
            self._key_value(
                "imu_age_sec",
                self._format_float(
                    decision.imu_timing.age_sec
                ),
            ),
            self._key_value(
                "source_skew_sec",
                self._format_float(
                    decision.source_skew_sec
                ),
            ),
            self._key_value(
                "source_skew_within_limit",
                self._format_bool(
                    decision.source_skew_within_limit
                ),
            ),
            self._key_value(
                "joint_updates_in_epoch",
                str(cache_snapshot.joint_updates_in_epoch),
            ),
            self._key_value(
                "imu_updates_in_epoch",
                str(cache_snapshot.imu_updates_in_epoch),
            ),
            self._key_value(
                "joint_messages_received",
                str(counters.joint_messages_received),
            ),
            self._key_value(
                "joint_messages_accepted",
                str(counters.joint_messages_accepted),
            ),
            self._key_value(
                "joint_messages_rejected",
                str(counters.joint_messages_rejected),
            ),
            self._key_value(
                "imu_messages_received",
                str(counters.imu_messages_received),
            ),
            self._key_value(
                "imu_messages_accepted",
                str(counters.imu_messages_accepted),
            ),
            self._key_value(
                "imu_messages_rejected",
                str(counters.imu_messages_rejected),
            ),
            self._key_value(
                "synchronization_decisions_total",
                str(
                    counters.synchronization_decisions_total
                ),
            ),
            self._key_value(
                "time_observations_total",
                str(counters.time_observations_total),
            ),
            self._key_value(
                "time_resets_total",
                str(counters.time_resets_total),
            ),
            self._key_value(
                "publications_total",
                str(counters.publications_total),
            ),
            self._key_value(
                "synchronized_publications",
                str(counters.synchronized_publications),
            ),
            self._key_value(
                "invalid_publications",
                str(counters.invalid_publications),
            ),
            self._key_value(
                "suppressed_publications",
                str(counters.suppressed_publications),
            ),
            self._key_value(
                "snapshot_build_errors_total",
                str(counters.snapshot_build_errors_total),
            ),
            self._key_value(
                "internal_error_active",
                self._format_bool(
                    counters.internal_error_active
                ),
            ),
            self._key_value(
                "last_joint_error_code",
                counters.last_joint_error_code,
            ),
            self._key_value(
                "last_imu_error_code",
                counters.last_imu_error_code,
            ),
            self._key_value(
                "last_synchronization_reason",
                counters.last_synchronization_reason,
            ),
            self._key_value(
                "last_snapshot_error_code",
                counters.last_snapshot_error_code,
            ),
            self._key_value(
                "last_published_sequence",
                self._format_optional_int(
                    counters.last_published_sequence
                ),
            ),
            self._key_value(
                "last_reset_epoch_id",
                self._format_optional_int(
                    counters.last_reset_epoch_id
                ),
            ),
            self._key_value(
                "last_backward_jump_sec",
                self._format_float(
                    counters.last_backward_jump_sec
                ),
            ),
        ]

        self._append_counter_group(
            values,
            "joint_rejection",
            counters.joint_rejection_counts,
        )
        self._append_counter_group(
            values,
            "imu_rejection",
            counters.imu_rejection_counts,
        )
        self._append_counter_group(
            values,
            "synchronization_reason",
            counters.synchronization_reason_counts,
        )
        self._append_counter_group(
            values,
            "snapshot_error",
            counters.snapshot_error_counts,
        )

        status.values = values

        return status

    @staticmethod
    def _validate_current_consistency(
        cache_snapshot: ValidatedSourceCacheSnapshot,
        decision: SynchronizationDecision,
    ) -> None:
        """Ensure the diagnostic decision belongs to the supplied snapshot."""

        if (
            cache_snapshot.effective_time_nanoseconds
            != decision.decision_time_nanoseconds
        ):
            raise ValueError(
                "cache effective time differs from decision time"
            )

        if (
            cache_snapshot.epoch_start_nanoseconds
            != decision.startup_epoch_nanoseconds
        ):
            raise ValueError(
                "cache epoch start differs from decision startup epoch"
            )

        if (
            cache_snapshot.joint_record_present
            != decision.joint_timing.present
        ):
            raise ValueError(
                "joint source presence differs between cache "
                "and decision"
            )

        if (
            cache_snapshot.imu_record_present
            != decision.imu_timing.present
        ):
            raise ValueError(
                "IMU source presence differs between cache "
                "and decision"
            )

    @staticmethod
    def _select_level_and_message(
        counters: DiagnosticsCountersSnapshot,
        decision: SynchronizationDecision,
    ) -> tuple[int, str]:
        """Select deterministic ROS diagnostic severity and summary."""

        if counters.internal_error_active:
            code = (
                counters.last_snapshot_error_code
                or "unknown_internal_error"
            )

            return (
                DiagnosticStatus.ERROR,
                f"Active snapshot-construction error: {code}",
            )

        if decision.synchronized:
            return (
                DiagnosticStatus.OK,
                "Synchronized joint and pelvis IMU state is healthy",
            )

        if (
            not decision.within_startup_grace
            and decision.reason
            in {
                SynchronizationReason.MISSING_BOTH_SOURCES,
                SynchronizationReason.BOTH_SOURCES_STALE,
            }
        ):
            return (
                DiagnosticStatus.STALE,
                "Both required state sources are missing or stale",
            )

        if decision.within_startup_grace:
            return (
                DiagnosticStatus.WARN,
                "Waiting for valid synchronized sources during startup",
            )

        reason_messages = {
            SynchronizationReason.MISSING_BOTH_SOURCES: (
                "Both required state sources are missing"
            ),
            SynchronizationReason.MISSING_JOINT_STATE: (
                "Joint state source is missing"
            ),
            SynchronizationReason.MISSING_PELVIS_IMU: (
                "Pelvis IMU source is missing"
            ),
            SynchronizationReason.BOTH_SOURCES_FROM_FUTURE: (
                "Both source timestamps exceed future tolerance"
            ),
            SynchronizationReason.JOINT_STATE_FROM_FUTURE: (
                "Joint state timestamp exceeds future tolerance"
            ),
            SynchronizationReason.PELVIS_IMU_FROM_FUTURE: (
                "Pelvis IMU timestamp exceeds future tolerance"
            ),
            SynchronizationReason.BOTH_SOURCES_STALE: (
                "Both required state sources are stale"
            ),
            SynchronizationReason.JOINT_STATE_STALE: (
                "Joint state source is stale"
            ),
            SynchronizationReason.PELVIS_IMU_STALE: (
                "Pelvis IMU source is stale"
            ),
            SynchronizationReason.SOURCE_SKEW_EXCEEDED: (
                "Joint and pelvis IMU timestamp skew exceeds limit"
            ),
        }

        return (
            DiagnosticStatus.WARN,
            reason_messages.get(
                decision.reason,
                f"State is degraded: {decision.reason.value}",
            ),
        )

    @staticmethod
    def _key_value(key: str, value: str) -> KeyValue:
        """Create one ROS diagnostic key-value entry."""

        item = KeyValue()
        item.key = key
        item.value = value
        return item

    @staticmethod
    def _format_bool(value: bool) -> str:
        """Use stable lowercase Boolean text."""

        return "true" if value else "false"

    @staticmethod
    def _format_float(value: float) -> str:
        """Format finite values consistently and preserve NaN explicitly."""

        if math.isnan(value):
            return "nan"

        if math.isinf(value):
            return "inf" if value > 0.0 else "-inf"

        return f"{value:.9f}"

    @staticmethod
    def _format_optional_int(value: Optional[int]) -> str:
        """Represent an unavailable integer as an empty string."""

        return "" if value is None else str(value)

    @classmethod
    def _append_counter_group(
        cls,
        values: list[KeyValue],
        prefix: str,
        counters: tuple[tuple[str, int], ...],
    ) -> None:
        """Append one stable sorted group of failure-reason counters."""

        for code, count in counters:
            values.append(
                cls._key_value(
                    f"{prefix}.{code}",
                    str(count),
                )
            )


__all__ = [
    "AggregatorDiagnosticStatusBuilder",
    "AggregatorDiagnosticsTracker",
    "DiagnosticsCountersSnapshot",
]
