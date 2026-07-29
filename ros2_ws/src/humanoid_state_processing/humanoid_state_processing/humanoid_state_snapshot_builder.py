"""Build complete HumanoidState messages from validated temporal snapshots.

This module is the final pure-processing boundary before ROS publication.

Inputs:
- one atomic ValidatedSourceCacheSnapshot;
- one SynchronizationDecision derived from that snapshot;
- one process-lifetime uint64 output sequence.

Output:
- one structurally complete humanoid_control_msgs/msg/HumanoidState.

The builder creates no publisher, subscription, timer, service, or actuator
command. The future aggregator node owns those ROS runtime entities.
"""

from __future__ import annotations

from enum import Enum
import math
from typing import Any, Mapping, Sequence

from humanoid_control_msgs.msg import HumanoidState

from humanoid_state_processing.synchronization_decider import (
    SynchronizationDecision,
)
from humanoid_state_processing.validated_source_cache import (
    ValidatedSourceCacheSnapshot,
)


UINT64_MAX = (1 << 64) - 1


class SnapshotBuildErrorCode(str, Enum):
    """Stable failure codes for inconsistent snapshot construction."""

    WRONG_CACHE_SNAPSHOT_TYPE = "wrong_cache_snapshot_type"
    WRONG_DECISION_TYPE = "wrong_decision_type"
    INVALID_SEQUENCE = "invalid_sequence"
    PUBLISH_SUPPRESSED = "publish_suppressed"
    DECISION_TIME_MISMATCH = "decision_time_mismatch"
    STARTUP_EPOCH_MISMATCH = "startup_epoch_mismatch"
    SOURCE_PRESENCE_MISMATCH = "source_presence_mismatch"
    SOURCE_STAMP_MISMATCH = "source_stamp_mismatch"
    VALIDITY_FLAG_MISMATCH = "validity_flag_mismatch"
    OUTPUT_STAMP_MISMATCH = "output_stamp_mismatch"
    CANONICAL_JOINT_ORDER_MISMATCH = "canonical_joint_order_mismatch"
    JOINT_ARRAY_LENGTH_MISMATCH = "joint_array_length_mismatch"
    IMU_ARRAY_LENGTH_MISMATCH = "imu_array_length_mismatch"
    INVALID_VALID_SOURCE_VALUE = "invalid_valid_source_value"


class SnapshotBuildError(ValueError):
    """Report one deterministic reason that message construction stopped."""

    def __init__(
        self,
        code: SnapshotBuildErrorCode,
        detail: str,
    ) -> None:
        super().__init__(f"{code.value}: {detail}")
        self.code = code
        self.detail = detail


class HumanoidStateSnapshotBuilder:
    """Construct complete valid or explicitly invalid HumanoidState messages."""

    def __init__(
        self,
        canonical_joint_order: Sequence[str],
        parameters: Mapping[str, Any],
    ) -> None:
        """Freeze the canonical output shape and invalid-value policy."""

        canonical = tuple(canonical_joint_order)

        expected_joint_count = parameters.get("expected_joint_count")

        if (
            isinstance(expected_joint_count, bool)
            or not isinstance(expected_joint_count, int)
            or expected_joint_count <= 0
        ):
            raise ValueError(
                "expected_joint_count must be a positive integer"
            )

        if len(canonical) != expected_joint_count:
            raise ValueError(
                "canonical joint count differs from "
                f"expected_joint_count: {len(canonical)} "
                f"!= {expected_joint_count}"
            )

        if len(set(canonical)) != len(canonical):
            raise ValueError(
                "canonical_joint_order contains duplicate names"
            )

        if not all(
            isinstance(name, str) and name
            for name in canonical
        ):
            raise ValueError(
                "every canonical joint name must be a nonempty string"
            )

        output_frame_id = parameters.get("output_frame_id")

        if (
            not isinstance(output_frame_id, str)
            or not output_frame_id
        ):
            raise ValueError(
                "output_frame_id must be a nonempty string"
            )

        invalid_effort_policy = parameters.get(
            "invalid_effort_output_policy"
        )

        if invalid_effort_policy != "nan":
            raise ValueError(
                "invalid_effort_output_policy must be 'nan'"
            )

        output_stamp_policy = parameters.get("output_stamp_policy")

        if output_stamp_policy != "latest_source_stamp":
            raise ValueError(
                "output_stamp_policy must be "
                "'latest_source_stamp'"
            )

        self._canonical_joint_order = canonical
        self._expected_joint_count = expected_joint_count
        self._output_frame_id = output_frame_id
        self._nan_joint_vector = tuple(
            math.nan
            for _ in range(expected_joint_count)
        )

    @property
    def canonical_joint_order(self) -> tuple[str, ...]:
        """Return the immutable output joint order."""

        return self._canonical_joint_order

    @property
    def output_frame_id(self) -> str:
        """Return the exact synchronized-state frame."""

        return self._output_frame_id

    @property
    def expected_joint_count(self) -> int:
        """Return the fixed logical joint-vector size."""

        return self._expected_joint_count

    def build(
        self,
        *,
        sequence: int,
        cache_snapshot: ValidatedSourceCacheSnapshot,
        decision: SynchronizationDecision,
    ) -> HumanoidState:
        """Validate snapshot consistency and construct one complete message."""

        sequence_value = self._validate_sequence(sequence)

        if not isinstance(
            cache_snapshot,
            ValidatedSourceCacheSnapshot,
        ):
            raise SnapshotBuildError(
                SnapshotBuildErrorCode.WRONG_CACHE_SNAPSHOT_TYPE,
                "cache_snapshot must be "
                "ValidatedSourceCacheSnapshot",
            )

        if not isinstance(decision, SynchronizationDecision):
            raise SnapshotBuildError(
                SnapshotBuildErrorCode.WRONG_DECISION_TYPE,
                "decision must be SynchronizationDecision",
            )

        if not decision.should_publish:
            raise SnapshotBuildError(
                SnapshotBuildErrorCode.PUBLISH_SUPPRESSED,
                "synchronization policy suppressed this snapshot",
            )

        self._validate_snapshot_decision_consistency(
            cache_snapshot,
            decision,
        )

        self._validate_cached_record_shapes(cache_snapshot)

        message = HumanoidState()

        self._set_time(
            message.header.stamp,
            decision.output_stamp_nanoseconds,
        )
        message.header.frame_id = self._output_frame_id
        message.sequence = sequence_value

        self._set_optional_source_time(
            message.joint_stamp,
            cache_snapshot.joint_state,
        )
        self._set_optional_source_time(
            message.imu_stamp,
            cache_snapshot.pelvis_imu,
        )

        message.joint_age_sec = float(
            decision.joint_timing.age_sec
        )
        message.imu_age_sec = float(
            decision.imu_timing.age_sec
        )
        message.source_skew_sec = float(
            decision.source_skew_sec
        )

        # Fixed-size ROS arrays are always populated with exactly 25 values.
        message.joint_names = list(self._canonical_joint_order)

        self._populate_joint_fields(
            message,
            cache_snapshot,
            decision,
        )

        self._populate_imu_fields(
            message,
            cache_snapshot,
            decision,
        )

        message.joint_state_valid = bool(
            decision.joint_state_valid
        )
        message.imu_valid = bool(decision.imu_valid)
        message.synchronized = bool(decision.synchronized)

        return message

    @staticmethod
    def _validate_sequence(sequence: Any) -> int:
        """Require a value representable by the uint64 message field."""

        if (
            isinstance(sequence, bool)
            or not isinstance(sequence, int)
            or sequence < 0
            or sequence > UINT64_MAX
        ):
            raise SnapshotBuildError(
                SnapshotBuildErrorCode.INVALID_SEQUENCE,
                f"sequence must be an integer in [0, {UINT64_MAX}], "
                f"received {sequence!r}",
            )

        return sequence

    def _validate_snapshot_decision_consistency(
        self,
        cache_snapshot: ValidatedSourceCacheSnapshot,
        decision: SynchronizationDecision,
    ) -> None:
        """Reject a decision that was not derived from this exact snapshot."""

        if (
            cache_snapshot.effective_time_nanoseconds
            != decision.decision_time_nanoseconds
        ):
            raise SnapshotBuildError(
                SnapshotBuildErrorCode.DECISION_TIME_MISMATCH,
                "cache effective time differs from decision time",
            )

        if (
            cache_snapshot.epoch_start_nanoseconds
            != decision.startup_epoch_nanoseconds
        ):
            raise SnapshotBuildError(
                SnapshotBuildErrorCode.STARTUP_EPOCH_MISMATCH,
                "cache epoch start differs from decision startup epoch",
            )

        if (
            cache_snapshot.joint_record_present
            != decision.joint_timing.present
        ):
            raise SnapshotBuildError(
                SnapshotBuildErrorCode.SOURCE_PRESENCE_MISMATCH,
                "joint source presence differs between snapshot "
                "and decision",
            )

        if (
            cache_snapshot.imu_record_present
            != decision.imu_timing.present
        ):
            raise SnapshotBuildError(
                SnapshotBuildErrorCode.SOURCE_PRESENCE_MISMATCH,
                "IMU source presence differs between snapshot "
                "and decision",
            )

        if cache_snapshot.joint_state is not None:
            if (
                cache_snapshot.joint_state.stamp_nanoseconds
                != decision.joint_timing.source_stamp_nanoseconds
            ):
                raise SnapshotBuildError(
                    SnapshotBuildErrorCode.SOURCE_STAMP_MISMATCH,
                    "joint source stamp differs between snapshot "
                    "and decision",
                )

        if cache_snapshot.pelvis_imu is not None:
            if (
                cache_snapshot.pelvis_imu.stamp_nanoseconds
                != decision.imu_timing.source_stamp_nanoseconds
            ):
                raise SnapshotBuildError(
                    SnapshotBuildErrorCode.SOURCE_STAMP_MISMATCH,
                    "IMU source stamp differs between snapshot "
                    "and decision",
                )

        if (
            decision.joint_state_valid
            != decision.joint_timing.valid_for_synchronization
        ):
            raise SnapshotBuildError(
                SnapshotBuildErrorCode.VALIDITY_FLAG_MISMATCH,
                "joint validity flag differs from joint timing status",
            )

        if (
            decision.imu_valid
            != decision.imu_timing.valid_for_synchronization
        ):
            raise SnapshotBuildError(
                SnapshotBuildErrorCode.VALIDITY_FLAG_MISMATCH,
                "IMU validity flag differs from IMU timing status",
            )

        expected_synchronized = (
            decision.joint_state_valid
            and decision.imu_valid
            and decision.source_skew_within_limit
        )

        if decision.synchronized != expected_synchronized:
            raise SnapshotBuildError(
                SnapshotBuildErrorCode.VALIDITY_FLAG_MISMATCH,
                "synchronized flag is inconsistent with source "
                "validity and skew",
            )

        available_stamps = []

        if cache_snapshot.joint_state is not None:
            available_stamps.append(
                cache_snapshot.joint_state.stamp_nanoseconds
            )

        if cache_snapshot.pelvis_imu is not None:
            available_stamps.append(
                cache_snapshot.pelvis_imu.stamp_nanoseconds
            )

        expected_output_stamp = (
            max(available_stamps)
            if available_stamps
            else 0
        )

        if (
            decision.output_stamp_nanoseconds
            != expected_output_stamp
        ):
            raise SnapshotBuildError(
                SnapshotBuildErrorCode.OUTPUT_STAMP_MISMATCH,
                "decision output stamp is not the latest "
                "available source stamp",
            )

    def _validate_cached_record_shapes(
        self,
        cache_snapshot: ValidatedSourceCacheSnapshot,
    ) -> None:
        """Apply a final defensive shape check to immutable cached records."""

        joint = cache_snapshot.joint_state

        if joint is not None:
            if (
                joint.canonical_joint_names
                != self._canonical_joint_order
            ):
                raise SnapshotBuildError(
                    SnapshotBuildErrorCode.CANONICAL_JOINT_ORDER_MISMATCH,
                    "cached canonical joint order differs from "
                    "builder contract",
                )

            for field_name, values in (
                ("position", joint.position),
                ("velocity", joint.velocity),
                ("effort", joint.effort),
            ):
                if len(values) != self._expected_joint_count:
                    raise SnapshotBuildError(
                        SnapshotBuildErrorCode.JOINT_ARRAY_LENGTH_MISMATCH,
                        f"{field_name} contains {len(values)} values, "
                        f"expected {self._expected_joint_count}",
                    )

            if joint.effort_valid and not all(
                math.isfinite(value)
                for value in joint.effort
            ):
                raise SnapshotBuildError(
                    SnapshotBuildErrorCode.INVALID_VALID_SOURCE_VALUE,
                    "effort_valid is true but effort contains "
                    "a non-finite value",
                )

        imu = cache_snapshot.pelvis_imu

        if imu is not None:
            for field_name, values, expected_length in (
                ("orientation_xyzw", imu.orientation_xyzw, 4),
                (
                    "angular_velocity_xyz",
                    imu.angular_velocity_xyz,
                    3,
                ),
                (
                    "linear_acceleration_xyz",
                    imu.linear_acceleration_xyz,
                    3,
                ),
            ):
                if len(values) != expected_length:
                    raise SnapshotBuildError(
                        SnapshotBuildErrorCode.IMU_ARRAY_LENGTH_MISMATCH,
                        f"{field_name} contains {len(values)} values, "
                        f"expected {expected_length}",
                    )

    @staticmethod
    def _set_time(time_message: Any, stamp_ns: int) -> None:
        """Set one ROS Time message from nonnegative integer nanoseconds."""

        if (
            isinstance(stamp_ns, bool)
            or not isinstance(stamp_ns, int)
            or stamp_ns < 0
        ):
            raise SnapshotBuildError(
                SnapshotBuildErrorCode.SOURCE_STAMP_MISMATCH,
                f"invalid nanosecond timestamp: {stamp_ns!r}",
            )

        time_message.sec = stamp_ns // 1_000_000_000
        time_message.nanosec = stamp_ns % 1_000_000_000

    def _set_optional_source_time(
        self,
        time_message: Any,
        source_record: Any,
    ) -> None:
        """Preserve an available source timestamp or write zero when absent."""

        source_stamp_ns = (
            0
            if source_record is None
            else source_record.stamp_nanoseconds
        )

        self._set_time(time_message, source_stamp_ns)

    def _populate_joint_fields(
        self,
        message: HumanoidState,
        cache_snapshot: ValidatedSourceCacheSnapshot,
        decision: SynchronizationDecision,
    ) -> None:
        """Copy valid joint values or apply the explicit NaN mask."""

        joint = cache_snapshot.joint_state

        if decision.joint_state_valid:
            if joint is None:
                raise SnapshotBuildError(
                    SnapshotBuildErrorCode.SOURCE_PRESENCE_MISMATCH,
                    "joint source is valid but no cached record exists",
                )

            if not all(
                math.isfinite(value)
                for value in joint.position
            ):
                raise SnapshotBuildError(
                    SnapshotBuildErrorCode.INVALID_VALID_SOURCE_VALUE,
                    "valid joint position contains a non-finite value",
                )

            if not all(
                math.isfinite(value)
                for value in joint.velocity
            ):
                raise SnapshotBuildError(
                    SnapshotBuildErrorCode.INVALID_VALID_SOURCE_VALUE,
                    "valid joint velocity contains a non-finite value",
                )

            message.position = list(joint.position)
            message.velocity = list(joint.velocity)

            if joint.effort_valid:
                message.effort = list(joint.effort)
                message.effort_valid = True
            else:
                message.effort = list(self._nan_joint_vector)
                message.effort_valid = False

            return

        message.position = list(self._nan_joint_vector)
        message.velocity = list(self._nan_joint_vector)
        message.effort = list(self._nan_joint_vector)
        message.effort_valid = False

    @staticmethod
    def _populate_imu_fields(
        message: HumanoidState,
        cache_snapshot: ValidatedSourceCacheSnapshot,
        decision: SynchronizationDecision,
    ) -> None:
        """Copy valid pelvis IMU values or apply an explicit NaN mask."""

        imu = cache_snapshot.pelvis_imu

        if decision.imu_valid:
            if imu is None:
                raise SnapshotBuildError(
                    SnapshotBuildErrorCode.SOURCE_PRESENCE_MISMATCH,
                    "IMU source is valid but no cached record exists",
                )

            source_values = (
                *imu.orientation_xyzw,
                *imu.angular_velocity_xyz,
                *imu.linear_acceleration_xyz,
            )

            if not all(
                math.isfinite(value)
                for value in source_values
            ):
                raise SnapshotBuildError(
                    SnapshotBuildErrorCode.INVALID_VALID_SOURCE_VALUE,
                    "valid IMU record contains a non-finite value",
                )

            (
                message.pelvis_orientation.x,
                message.pelvis_orientation.y,
                message.pelvis_orientation.z,
                message.pelvis_orientation.w,
            ) = imu.orientation_xyzw

            (
                message.pelvis_angular_velocity.x,
                message.pelvis_angular_velocity.y,
                message.pelvis_angular_velocity.z,
            ) = imu.angular_velocity_xyz

            (
                message.pelvis_linear_acceleration.x,
                message.pelvis_linear_acceleration.y,
                message.pelvis_linear_acceleration.z,
            ) = imu.linear_acceleration_xyz

            return

        message.pelvis_orientation.x = math.nan
        message.pelvis_orientation.y = math.nan
        message.pelvis_orientation.z = math.nan
        message.pelvis_orientation.w = math.nan

        message.pelvis_angular_velocity.x = math.nan
        message.pelvis_angular_velocity.y = math.nan
        message.pelvis_angular_velocity.z = math.nan

        message.pelvis_linear_acceleration.x = math.nan
        message.pelvis_linear_acceleration.y = math.nan
        message.pelvis_linear_acceleration.z = math.nan


__all__ = [
    "HumanoidStateSnapshotBuilder",
    "SnapshotBuildError",
    "SnapshotBuildErrorCode",
    "UINT64_MAX",
]
