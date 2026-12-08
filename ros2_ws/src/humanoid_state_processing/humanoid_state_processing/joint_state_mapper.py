"""Validate JointState messages and map them into canonical ASIMOV v1 order.

This module is independent of the ROS node lifecycle. It does not create
subscriptions, publishers, timers, services, or actuator commands.

The future humanoid_state_aggregator will pass each received JointState message
to JointStateMapper. Only successfully validated immutable records may enter
the aggregator's source cache.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
import math
from typing import Any, Mapping, Sequence

from sensor_msgs.msg import JointState


class JointStateErrorCode(str, Enum):
    """Stable diagnostic codes for rejected JointState messages."""

    WRONG_MESSAGE_TYPE = "wrong_message_type"
    INVALID_TIMESTAMP = "invalid_timestamp"
    ZERO_TIMESTAMP = "zero_timestamp"
    JOINT_COUNT_MISMATCH = "joint_count_mismatch"
    EMPTY_JOINT_NAME = "empty_joint_name"
    DUPLICATE_JOINT_NAME = "duplicate_joint_name"
    UNKNOWN_JOINT_NAME = "unknown_joint_name"
    MISSING_CANONICAL_JOINT = "missing_canonical_joint"
    POSITION_LENGTH_MISMATCH = "position_length_mismatch"
    VELOCITY_LENGTH_MISMATCH = "velocity_length_mismatch"
    EFFORT_LENGTH_MISMATCH = "effort_length_mismatch"
    NONFINITE_POSITION = "nonfinite_position"
    NONFINITE_VELOCITY = "nonfinite_velocity"
    NONFINITE_EFFORT = "nonfinite_effort"


class JointStateValidationError(ValueError):
    """Describe one deterministic reason that a JointState was rejected."""

    def __init__(
        self,
        code: JointStateErrorCode,
        detail: str,
    ) -> None:
        super().__init__(f"{code.value}: {detail}")
        self.code = code
        self.detail = detail


@dataclass(frozen=True)
class CanonicalJointState:
    """Immutable canonical joint record accepted by the state aggregator.

    All parallel output tuples use canonical_joint_names order.

    effort_valid is true only when all 25 incoming effort values were present
    and finite. Unavailable effort can contain NaNs or mixed values in the
    cache. The snapshot builder publishes a full NaN vector in either case.
    """

    stamp_sec: int
    stamp_nanosec: int
    stamp_nanoseconds: int
    canonical_joint_names: tuple[str, ...]
    position: tuple[float, ...]
    velocity: tuple[float, ...]
    effort: tuple[float, ...]
    effort_valid: bool
    source_joint_names: tuple[str, ...]


class JointStateMapper:
    """Validate and reorder JointState messages by name.

    The mapper is initialized once with the frozen canonical joint order and
    the validated runtime parameter mapping. The future ROS callback can then
    call validate_and_map() for every incoming JointState message.
    """

    def __init__(
        self,
        canonical_joint_order: Sequence[str],
        parameters: Mapping[str, Any],
    ) -> None:
        """Freeze the canonical order and required validation parameters."""

        canonical = tuple(canonical_joint_order)

        if not canonical:
            raise ValueError("canonical_joint_order must not be empty")

        if not all(
            isinstance(name, str) and name
            for name in canonical
        ):
            raise ValueError(
                "every canonical joint name must be a nonempty string"
            )

        if len(set(canonical)) != len(canonical):
            raise ValueError(
                "canonical_joint_order must not contain duplicate names"
            )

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
                "canonical joint count differs from expected_joint_count: "
                f"{len(canonical)} != {expected_joint_count}"
            )

        self._canonical_joint_order = canonical
        self._canonical_joint_set = frozenset(canonical)
        self._expected_joint_count = expected_joint_count

        # These policies are copied from already validated startup parameters.
        # The mapper still reads them explicitly so its behavior is visible
        # and unit-testable without depending on global constants.
        self._require_nonzero_joint_stamp = bool(
            parameters["require_nonzero_joint_stamp"]
        )
        self._reject_duplicate_names = bool(
            parameters["reject_duplicate_joint_names"]
        )
        self._reject_missing_names = bool(
            parameters["reject_missing_canonical_joint_names"]
        )
        self._reject_unknown_names = bool(
            parameters["reject_unknown_joint_names"]
        )
        self._reject_empty_names = bool(
            parameters["reject_empty_joint_names"]
        )
        self._require_positions = bool(
            parameters["require_position_for_every_joint"]
        )
        self._require_velocities = bool(
            parameters["require_velocity_for_every_joint"]
        )
        self._require_finite_positions = bool(
            parameters["require_finite_positions"]
        )
        self._require_finite_velocities = bool(
            parameters["require_finite_velocities"]
        )
        self._allow_empty_effort = bool(
            parameters["allow_empty_effort_input"]
        )
        self._require_exact_effort_count = bool(
            parameters["require_exact_effort_count_when_present"]
        )
        self._require_finite_effort = bool(
            parameters["require_finite_effort_when_present"]
        )

        effort_policy = parameters["effort_input_policy"]
        invalid_effort_policy = parameters[
            "invalid_effort_output_policy"
        ]

        if effort_policy != "all_valid_or_unavailable":
            raise ValueError(
                f"unsupported effort_input_policy: {effort_policy!r}"
            )

        if invalid_effort_policy != "nan":
            raise ValueError(
                "invalid_effort_output_policy must be 'nan'"
            )

    @property
    def canonical_joint_order(self) -> tuple[str, ...]:
        """Return the immutable canonical order owned by this mapper."""

        return self._canonical_joint_order

    @property
    def expected_joint_count(self) -> int:
        """Return the required logical joint count."""

        return self._expected_joint_count

    def validate_and_map(
        self,
        message: JointState,
    ) -> CanonicalJointState:
        """Validate one JointState and return an immutable canonical record."""

        if not isinstance(message, JointState):
            raise JointStateValidationError(
                JointStateErrorCode.WRONG_MESSAGE_TYPE,
                "expected sensor_msgs.msg.JointState, "
                f"received {type(message).__name__}",
            )

        stamp_sec, stamp_nanosec, stamp_nanoseconds = (
            self._validate_stamp(message)
        )

        source_names = tuple(message.name)

        self._validate_names(source_names)
        self._validate_required_arrays(message, source_names)

        source_index_by_name = {
            name: index
            for index, name in enumerate(source_names)
        }

        canonical_position = self._map_required_numeric_array(
            values=message.position,
            source_index_by_name=source_index_by_name,
            field_name="position",
            nonfinite_code=JointStateErrorCode.NONFINITE_POSITION,
            require_finite=self._require_finite_positions,
        )

        canonical_velocity = self._map_required_numeric_array(
            values=message.velocity,
            source_index_by_name=source_index_by_name,
            field_name="velocity",
            nonfinite_code=JointStateErrorCode.NONFINITE_VELOCITY,
            require_finite=self._require_finite_velocities,
        )

        canonical_effort, effort_valid = self._map_effort(
            message.effort,
            source_index_by_name,
        )

        return CanonicalJointState(
            stamp_sec=stamp_sec,
            stamp_nanosec=stamp_nanosec,
            stamp_nanoseconds=stamp_nanoseconds,
            canonical_joint_names=self._canonical_joint_order,
            position=canonical_position,
            velocity=canonical_velocity,
            effort=canonical_effort,
            effort_valid=effort_valid,
            source_joint_names=source_names,
        )

    def _validate_stamp(
        self,
        message: JointState,
    ) -> tuple[int, int, int]:
        """Validate the source timestamp structure without checking its age."""

        sec = message.header.stamp.sec
        nanosec = message.header.stamp.nanosec

        if (
            isinstance(sec, bool)
            or not isinstance(sec, int)
            or isinstance(nanosec, bool)
            or not isinstance(nanosec, int)
            or nanosec < 0
            or nanosec >= 1_000_000_000
        ):
            raise JointStateValidationError(
                JointStateErrorCode.INVALID_TIMESTAMP,
                f"received sec={sec!r}, nanosec={nanosec!r}",
            )

        if self._require_nonzero_joint_stamp and sec == 0 and nanosec == 0:
            raise JointStateValidationError(
                JointStateErrorCode.ZERO_TIMESTAMP,
                "header.stamp is zero",
            )

        stamp_nanoseconds = (
            sec * 1_000_000_000
            + nanosec
        )

        return sec, nanosec, stamp_nanoseconds

    def _validate_names(
        self,
        source_names: tuple[str, ...],
    ) -> None:
        """Validate count, emptiness, uniqueness, and canonical membership."""

        if len(source_names) != self._expected_joint_count:
            raise JointStateValidationError(
                JointStateErrorCode.JOINT_COUNT_MISMATCH,
                f"received {len(source_names)} names, "
                f"expected {self._expected_joint_count}",
            )

        if self._reject_empty_names:
            empty_indices = [
                index
                for index, name in enumerate(source_names)
                if not isinstance(name, str) or not name
            ]

            if empty_indices:
                raise JointStateValidationError(
                    JointStateErrorCode.EMPTY_JOINT_NAME,
                    f"empty or invalid names at indices {empty_indices}",
                )

        if self._reject_duplicate_names:
            duplicate_names = sorted(
                {
                    name
                    for name in source_names
                    if source_names.count(name) > 1
                }
            )

            if duplicate_names:
                raise JointStateValidationError(
                    JointStateErrorCode.DUPLICATE_JOINT_NAME,
                    f"duplicate names: {duplicate_names}",
                )

        source_name_set = set(source_names)

        if self._reject_unknown_names:
            unknown_names = sorted(
                source_name_set - self._canonical_joint_set
            )

            if unknown_names:
                raise JointStateValidationError(
                    JointStateErrorCode.UNKNOWN_JOINT_NAME,
                    f"unknown names: {unknown_names}",
                )

        if self._reject_missing_names:
            missing_names = sorted(
                self._canonical_joint_set - source_name_set
            )

            if missing_names:
                raise JointStateValidationError(
                    JointStateErrorCode.MISSING_CANONICAL_JOINT,
                    f"missing names: {missing_names}",
                )

    def _validate_required_arrays(
        self,
        message: JointState,
        source_names: tuple[str, ...],
    ) -> None:
        """Require complete position and velocity arrays."""

        source_count = len(source_names)

        if self._require_positions and len(message.position) != source_count:
            raise JointStateValidationError(
                JointStateErrorCode.POSITION_LENGTH_MISMATCH,
                f"position length is {len(message.position)}, "
                f"name length is {source_count}",
            )

        if self._require_velocities and len(message.velocity) != source_count:
            raise JointStateValidationError(
                JointStateErrorCode.VELOCITY_LENGTH_MISMATCH,
                f"velocity length is {len(message.velocity)}, "
                f"name length is {source_count}",
            )

    def _map_required_numeric_array(
        self,
        values: Sequence[float],
        source_index_by_name: Mapping[str, int],
        field_name: str,
        nonfinite_code: JointStateErrorCode,
        require_finite: bool,
    ) -> tuple[float, ...]:
        """Map one complete numeric source array into canonical name order."""

        canonical_values = []

        for joint_name in self._canonical_joint_order:
            source_index = source_index_by_name[joint_name]
            value = float(values[source_index])

            if require_finite and not math.isfinite(value):
                raise JointStateValidationError(
                    nonfinite_code,
                    f"{field_name} for {joint_name} is {value!r}",
                )

            canonical_values.append(value)

        return tuple(canonical_values)

    def _map_effort(
        self,
        source_effort: Sequence[float],
        source_index_by_name: Mapping[str, int],
    ) -> tuple[tuple[float, ...], bool]:
        """Apply the all-valid-or-unavailable effort policy."""

        if len(source_effort) == 0:
            if not self._allow_empty_effort:
                raise JointStateValidationError(
                    JointStateErrorCode.EFFORT_LENGTH_MISMATCH,
                    "empty effort input is not allowed",
                )

            return (
                tuple(
                    math.nan
                    for _ in range(self._expected_joint_count)
                ),
                False,
            )

        if (
            self._require_exact_effort_count
            and len(source_effort) != self._expected_joint_count
        ):
            raise JointStateValidationError(
                JointStateErrorCode.EFFORT_LENGTH_MISMATCH,
                f"effort length is {len(source_effort)}, "
                f"expected {self._expected_joint_count} or zero",
            )

        # ------------------------------------------------------------
        # ros2_control JointStateBroadcaster compatibility
        # ------------------------------------------------------------
        #
        # Some ros2_control backends expose only position/velocity state
        # interfaces. JointStateBroadcaster may represent the unavailable
        # effort channel as a full-length vector of NaN values rather than
        # an empty vector.
        #
        # Under the configured policy:
        #
        #     effort_input_policy = all_valid_or_unavailable
        #
        # an all-NaN effort vector means "effort unavailable", not
        # "25 invalid effort measurements".
        #
        # Strict profiles reject mixed finite/non-finite effort below.
        # Position-control profiles preserve it as unavailable feedback.
        #
        if (
            source_effort
            and self._allow_empty_effort
            and all(
                not math.isfinite(float(value))
                for value in source_effort
            )
        ):
            return (
                tuple(
                    math.nan
                    for _ in range(self._expected_joint_count)
                ),
                False,
            )

        canonical_effort = []

        for joint_name in self._canonical_joint_order:
            source_index = source_index_by_name[joint_name]

            if source_index >= len(source_effort):
                raise JointStateValidationError(
                    JointStateErrorCode.EFFORT_LENGTH_MISMATCH,
                    f"effort has no value for {joint_name}",
                )

            value = float(source_effort[source_index])

            if self._require_finite_effort and not math.isfinite(value):
                raise JointStateValidationError(
                    JointStateErrorCode.NONFINITE_EFFORT,
                    f"effort for {joint_name} is {value!r}",
                )

            canonical_effort.append(value)

        # Effort availability is independent of articulated
        # position/velocity validity.
        #
        # Position-control operation permits non-finite effort
        # telemetry because ENCOS torque/current is observational
        # only.  Preserve those NaN values, but never advertise
        # them as valid effort.
        effort_valid = all(
            math.isfinite(value)
            for value in canonical_effort
        )

        return tuple(canonical_effort), effort_valid


__all__ = [
    "CanonicalJointState",
    "JointStateErrorCode",
    "JointStateMapper",
    "JointStateValidationError",
]
