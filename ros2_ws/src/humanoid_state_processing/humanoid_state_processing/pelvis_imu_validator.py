"""Validate raw pelvis IMU messages for Layer 03-01 synchronization.

This module validates message structure, source timestamp, frame identity,
orientation quaternion, angular velocity, and linear acceleration.

It intentionally performs no:
- ROS subscription or publication;
- attitude estimation or sensor fusion;
- gyroscope integration;
- gravity removal;
- bias estimation;
- TF transformation;
- contact, F/T, wrench, force-z, or CoP processing;
- actuator command generation.

Only successfully validated immutable records may enter the future
humanoid_state_aggregator source cache.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
import math
from typing import Any, Mapping

from sensor_msgs.msg import Imu


class PelvisImuErrorCode(str, Enum):
    """Stable diagnostic codes for rejected pelvis IMU messages."""

    WRONG_MESSAGE_TYPE = "wrong_message_type"
    INVALID_TIMESTAMP = "invalid_timestamp"
    ZERO_TIMESTAMP = "zero_timestamp"
    NEGATIVE_TIMESTAMP = "negative_timestamp"
    EMPTY_FRAME_ID = "empty_frame_id"
    UNEXPECTED_FRAME_ID = "unexpected_frame_id"
    NONFINITE_QUATERNION = "nonfinite_quaternion"
    ZERO_QUATERNION_NORM = "zero_quaternion_norm"
    QUATERNION_NORM_OUT_OF_RANGE = "quaternion_norm_out_of_range"
    NONFINITE_ANGULAR_VELOCITY = "nonfinite_angular_velocity"
    NONFINITE_LINEAR_ACCELERATION = "nonfinite_linear_acceleration"


class PelvisImuValidationError(ValueError):
    """Describe one deterministic reason that a pelvis IMU was rejected."""

    def __init__(
        self,
        code: PelvisImuErrorCode,
        detail: str,
    ) -> None:
        super().__init__(f"{code.value}: {detail}")
        self.code = code
        self.detail = detail


@dataclass(frozen=True)
class ValidatedPelvisImu:
    """Immutable pelvis IMU record accepted for synchronization.

    orientation_xyzw always contains a finite normalized quaternion.

    angular_velocity_xyz is expressed in radians per second.

    linear_acceleration_xyz is expressed in metres per second squared.
    """

    stamp_sec: int
    stamp_nanosec: int
    stamp_nanoseconds: int
    frame_id: str
    orientation_xyzw: tuple[float, float, float, float]
    source_quaternion_norm: float
    quaternion_was_normalized: bool
    angular_velocity_xyz: tuple[float, float, float]
    linear_acceleration_xyz: tuple[float, float, float]


class PelvisImuValidator:
    """Validate raw Imu messages without creating ROS runtime entities."""

    def __init__(self, parameters: Mapping[str, Any]) -> None:
        """Copy the already contract-validated IMU startup policy."""

        self._required_frame_id = self._require_nonempty_string(
            parameters.get("required_imu_frame_id"),
            "required_imu_frame_id",
        )

        self._output_frame_id = self._require_nonempty_string(
            parameters.get("output_frame_id"),
            "output_frame_id",
        )

        self._allow_empty_frame_id = self._require_bool(
            parameters.get("allow_empty_imu_frame_id"),
            "allow_empty_imu_frame_id",
        )

        self._transform_between_frames = self._require_bool(
            parameters.get("transform_imu_between_frames"),
            "transform_imu_between_frames",
        )

        self._require_nonzero_stamp = self._require_bool(
            parameters.get("require_nonzero_imu_stamp"),
            "require_nonzero_imu_stamp",
        )

        self._require_finite_quaternion = self._require_bool(
            parameters.get("require_finite_imu_quaternion"),
            "require_finite_imu_quaternion",
        )

        self._require_nonzero_quaternion_norm = self._require_bool(
            parameters.get("require_nonzero_imu_quaternion_norm"),
            "require_nonzero_imu_quaternion_norm",
        )

        self._normalize_accepted_quaternion = self._require_bool(
            parameters.get("normalize_accepted_quaternion"),
            "normalize_accepted_quaternion",
        )

        self._require_finite_angular_velocity = self._require_bool(
            parameters.get("require_finite_angular_velocity"),
            "require_finite_angular_velocity",
        )

        self._require_finite_linear_acceleration = self._require_bool(
            parameters.get("require_finite_linear_acceleration"),
            "require_finite_linear_acceleration",
        )

        tolerance = parameters.get("quaternion_norm_tolerance")

        if (
            isinstance(tolerance, bool)
            or not isinstance(tolerance, (int, float))
            or not math.isfinite(float(tolerance))
            or float(tolerance) <= 0.0
            or float(tolerance) >= 1.0
        ):
            raise ValueError(
                "quaternion_norm_tolerance must be a finite number "
                "greater than zero and less than one"
            )

        self._quaternion_norm_tolerance = float(tolerance)

        # Layer 03-01 performs no TF transformation, so the accepted input
        # frame and synchronized output frame must be identical.
        if self._transform_between_frames:
            raise ValueError(
                "Layer 03-01 does not support IMU frame transformation"
            )

        if self._required_frame_id != self._output_frame_id:
            raise ValueError(
                "required_imu_frame_id and output_frame_id must match "
                "when frame transformation is disabled"
            )

        # The frozen architecture requires normalization of accepted
        # quaternions so downstream modules receive a unit quaternion.
        if not self._normalize_accepted_quaternion:
            raise ValueError(
                "normalize_accepted_quaternion must be true"
            )

    @staticmethod
    def _require_bool(value: Any, name: str) -> bool:
        """Require an exact Boolean parameter value."""

        if not isinstance(value, bool):
            raise ValueError(
                f"{name} must be bool, received {value!r}"
            )

        return value

    @staticmethod
    def _require_nonempty_string(value: Any, name: str) -> str:
        """Require a nonempty string parameter value."""

        if not isinstance(value, str) or not value:
            raise ValueError(
                f"{name} must be a nonempty string, received {value!r}"
            )

        return value

    @property
    def required_frame_id(self) -> str:
        """Return the exact accepted source frame."""

        return self._required_frame_id

    @property
    def output_frame_id(self) -> str:
        """Return the frame used by the future synchronized output."""

        return self._output_frame_id

    @property
    def quaternion_norm_tolerance(self) -> float:
        """Return the maximum accepted absolute quaternion norm error."""

        return self._quaternion_norm_tolerance

    def validate(
        self,
        message: Imu,
    ) -> ValidatedPelvisImu:
        """Validate one Imu message and return an immutable normalized record."""

        if not isinstance(message, Imu):
            raise PelvisImuValidationError(
                PelvisImuErrorCode.WRONG_MESSAGE_TYPE,
                "expected sensor_msgs.msg.Imu, "
                f"received {type(message).__name__}",
            )

        stamp_sec, stamp_nanosec, stamp_nanoseconds = (
            self._validate_stamp(message)
        )

        frame_id = self._validate_frame(message.header.frame_id)

        (
            orientation_xyzw,
            source_quaternion_norm,
            quaternion_was_normalized,
        ) = self._validate_and_normalize_quaternion(message)

        angular_velocity_xyz = self._validate_vector3(
            x=message.angular_velocity.x,
            y=message.angular_velocity.y,
            z=message.angular_velocity.z,
            label="angular velocity",
            error_code=(
                PelvisImuErrorCode.NONFINITE_ANGULAR_VELOCITY
            ),
            require_finite=self._require_finite_angular_velocity,
        )

        linear_acceleration_xyz = self._validate_vector3(
            x=message.linear_acceleration.x,
            y=message.linear_acceleration.y,
            z=message.linear_acceleration.z,
            label="linear acceleration",
            error_code=(
                PelvisImuErrorCode.NONFINITE_LINEAR_ACCELERATION
            ),
            require_finite=self._require_finite_linear_acceleration,
        )

        return ValidatedPelvisImu(
            stamp_sec=stamp_sec,
            stamp_nanosec=stamp_nanosec,
            stamp_nanoseconds=stamp_nanoseconds,
            frame_id=frame_id,
            orientation_xyzw=orientation_xyzw,
            source_quaternion_norm=source_quaternion_norm,
            quaternion_was_normalized=quaternion_was_normalized,
            angular_velocity_xyz=angular_velocity_xyz,
            linear_acceleration_xyz=linear_acceleration_xyz,
        )

    def _validate_stamp(
        self,
        message: Imu,
    ) -> tuple[int, int, int]:
        """Validate the original source timestamp without testing freshness."""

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
            raise PelvisImuValidationError(
                PelvisImuErrorCode.INVALID_TIMESTAMP,
                f"received sec={sec!r}, nanosec={nanosec!r}",
            )

        if sec < 0:
            raise PelvisImuValidationError(
                PelvisImuErrorCode.NEGATIVE_TIMESTAMP,
                f"header.stamp.sec is {sec}",
            )

        if self._require_nonzero_stamp and sec == 0 and nanosec == 0:
            raise PelvisImuValidationError(
                PelvisImuErrorCode.ZERO_TIMESTAMP,
                "header.stamp is zero",
            )

        stamp_nanoseconds = (
            sec * 1_000_000_000
            + nanosec
        )

        return sec, nanosec, stamp_nanoseconds

    def _validate_frame(self, frame_id: str) -> str:
        """Require the exact pelvis IMU source frame."""

        if not isinstance(frame_id, str):
            raise PelvisImuValidationError(
                PelvisImuErrorCode.UNEXPECTED_FRAME_ID,
                f"frame_id is not a string: {frame_id!r}",
            )

        if not frame_id:
            if self._allow_empty_frame_id:
                return self._required_frame_id

            raise PelvisImuValidationError(
                PelvisImuErrorCode.EMPTY_FRAME_ID,
                "header.frame_id is empty",
            )

        if frame_id != self._required_frame_id:
            raise PelvisImuValidationError(
                PelvisImuErrorCode.UNEXPECTED_FRAME_ID,
                f"received {frame_id!r}, "
                f"expected {self._required_frame_id!r}",
            )

        return frame_id

    def _validate_and_normalize_quaternion(
        self,
        message: Imu,
    ) -> tuple[
        tuple[float, float, float, float],
        float,
        bool,
    ]:
        """Validate quaternion values, norm tolerance, and normalization."""

        source = (
            float(message.orientation.x),
            float(message.orientation.y),
            float(message.orientation.z),
            float(message.orientation.w),
        )

        if self._require_finite_quaternion and not all(
            math.isfinite(value)
            for value in source
        ):
            raise PelvisImuValidationError(
                PelvisImuErrorCode.NONFINITE_QUATERNION,
                f"received orientation_xyzw={source}",
            )

        norm_squared = sum(
            value * value
            for value in source
        )

        norm = math.sqrt(norm_squared)

        if self._require_nonzero_quaternion_norm and norm == 0.0:
            raise PelvisImuValidationError(
                PelvisImuErrorCode.ZERO_QUATERNION_NORM,
                "orientation quaternion norm is zero",
            )

        norm_error = abs(norm - 1.0)

        if norm_error > self._quaternion_norm_tolerance:
            raise PelvisImuValidationError(
                PelvisImuErrorCode.QUATERNION_NORM_OUT_OF_RANGE,
                f"norm is {norm:.17g}, "
                f"error is {norm_error:.17g}, "
                f"tolerance is {self._quaternion_norm_tolerance:.17g}",
            )

        normalized = tuple(
            value / norm
            for value in source
        )

        quaternion_was_normalized = any(
            normalized_value != source_value
            for normalized_value, source_value in zip(
                normalized,
                source,
            )
        )

        return (
            (
                normalized[0],
                normalized[1],
                normalized[2],
                normalized[3],
            ),
            norm,
            quaternion_was_normalized,
        )

    @staticmethod
    def _validate_vector3(
        *,
        x: float,
        y: float,
        z: float,
        label: str,
        error_code: PelvisImuErrorCode,
        require_finite: bool,
    ) -> tuple[float, float, float]:
        """Validate and copy one ROS Vector3 into an immutable tuple."""

        values = (
            float(x),
            float(y),
            float(z),
        )

        if require_finite and not all(
            math.isfinite(value)
            for value in values
        ):
            raise PelvisImuValidationError(
                error_code,
                f"{label} xyz={values}",
            )

        return values


__all__ = [
    "PelvisImuErrorCode",
    "PelvisImuValidationError",
    "PelvisImuValidator",
    "ValidatedPelvisImu",
]
