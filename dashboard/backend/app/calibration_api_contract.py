from __future__ import annotations

from enum import Enum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


CALIBRATION_API_VERSION = "layer09-08.07-v1"
REQUIRED_COMMAND_JOINT_COUNT = 23

COMMAND_JOINTS = (
    "left_hip_pitch_joint",
    "left_hip_roll_joint",
    "left_hip_yaw_joint",
    "left_knee_joint",
    "left_ankle_pitch_joint",
    "left_ankle_roll_joint",
    "right_hip_pitch_joint",
    "right_hip_roll_joint",
    "right_hip_yaw_joint",
    "right_knee_joint",
    "right_ankle_pitch_joint",
    "right_ankle_roll_joint",
    "waist_yaw_joint",
    "neck_yaw_joint",
    "neck_pitch_joint",
    "right_shoulder_pitch_joint",
    "right_shoulder_roll_joint",
    "right_shoulder_yaw_joint",
    "right_elbow_joint",
    "left_shoulder_pitch_joint",
    "left_shoulder_roll_joint",
    "left_shoulder_yaw_joint",
    "left_elbow_joint",
)

STATE_ONLY_JOINTS = (
    "left_wrist_yaw_joint",
    "right_wrist_yaw_joint",
)

WORKFLOW_STEPS = (
    "Motor Mapping",
    "Direction",
    "Mechanical Zero",
    "Minimum Limit",
    "Maximum Limit",
    "Validation",
    "Verification",
)


class CalibrationPhase(str, Enum):
    NOT_STARTED = "NOT_STARTED"
    MOTOR_MAPPING = "MOTOR_MAPPING"
    DIRECTION = "DIRECTION"
    ZERO = "ZERO"
    MIN_LIMIT = "MIN_LIMIT"
    MAX_LIMIT = "MAX_LIMIT"
    VALIDATION = "VALIDATION"
    READY_TO_VERIFY = "READY_TO_VERIFY"
    VERIFIED = "VERIFIED"
    ERROR = "ERROR"


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class MotorMappingRecord(StrictModel):
    can_interface: Literal["can0", "can1"] | None = None
    motor_id: int | None = Field(default=None, ge=0)
    verified: bool = False


class DirectionRecord(StrictModel):
    observed_delta_rad: float | None = None
    sign: Literal[-1, 1] | None = None
    verified: bool = False


class ZeroRecord(StrictModel):
    raw_position_rad: float | None = None
    offset_rad: float | None = None
    verified: bool = False


class LimitRecord(StrictModel):
    mechanical_min_rad: float | None = None
    mechanical_max_rad: float | None = None
    operating_min_rad: float | None = None
    operating_max_rad: float | None = None
    min_verified: bool = False
    max_verified: bool = False

    @model_validator(mode="after")
    def validate_ranges(self) -> "LimitRecord":
        if (
            self.mechanical_min_rad is not None
            and self.mechanical_max_rad is not None
            and self.mechanical_min_rad >= self.mechanical_max_rad
        ):
            raise ValueError(
                "mechanical_min_rad must be less than mechanical_max_rad"
            )

        if (
            self.operating_min_rad is not None
            and self.operating_max_rad is not None
            and self.operating_min_rad >= self.operating_max_rad
        ):
            raise ValueError(
                "operating_min_rad must be less than operating_max_rad"
            )

        return self


class ValidationRecord(StrictModel):
    passed: bool = False
    max_error_rad: float | None = Field(default=None, ge=0.0)


class JointCalibrationRecord(StrictModel):
    schema_version: Literal[1] = 1
    api_version: Literal["layer09-08.07-v1"] = CALIBRATION_API_VERSION
    joint_name: str
    phase: CalibrationPhase = CalibrationPhase.NOT_STARTED

    motor_mapping: MotorMappingRecord = Field(
        default_factory=MotorMappingRecord
    )
    direction: DirectionRecord = Field(
        default_factory=DirectionRecord
    )
    zero: ZeroRecord = Field(
        default_factory=ZeroRecord
    )
    limits: LimitRecord = Field(
        default_factory=LimitRecord
    )
    validation: ValidationRecord = Field(
        default_factory=ValidationRecord
    )

    verified: bool = False
    error: str | None = None

    @model_validator(mode="after")
    def validate_contract(self) -> "JointCalibrationRecord":
        if self.joint_name not in COMMAND_JOINTS:
            raise ValueError(
                f"{self.joint_name!r} is not one of the 23 command joints"
            )

        if self.verified and not self.validation.passed:
            raise ValueError(
                "joint verification requires validation.passed=true"
            )

        if self.validation.passed:
            prerequisites = (
                self.motor_mapping.verified,
                self.direction.verified,
                self.zero.verified,
                self.limits.min_verified,
                self.limits.max_verified,
            )

            if not all(prerequisites):
                raise ValueError(
                    "validation cannot pass before mapping, direction, "
                    "zero, minimum and maximum are verified"
                )

        return self


class CalibrationRecordValidationRequest(StrictModel):
    record: JointCalibrationRecord


class CalibrationRecordValidationResponse(StrictModel):
    valid: bool
    joint_name: str
    api_version: str
    physical_output: Literal[False] = False
    ros_output: Literal[False] = False
    motor_output: Literal[False] = False


class CalibrationContractResponse(StrictModel):
    schema_version: Literal[1] = 1
    api_version: str = CALIBRATION_API_VERSION
    mode: Literal["CONTRACT_ONLY"] = "CONTRACT_ONLY"

    command_joint_count: int = REQUIRED_COMMAND_JOINT_COUNT
    command_joints: tuple[str, ...] = COMMAND_JOINTS
    state_only_joints: tuple[str, ...] = STATE_ONLY_JOINTS
    workflow_steps: tuple[str, ...] = WORKFLOW_STEPS

    equations: dict[str, str] = Field(
        default_factory=lambda: {
            "ros_from_motor": "q_ROS = s_i * q_motor + b_i",
            "zero_offset_at_reference": (
                "b_i = q_ref - s_i * q_motor_ref"
            ),
            "motor_from_ros": (
                "q_motor_cmd = s_i * (q_ROS_cmd - b_i)"
            ),
        }
    )

    rules: dict[str, str] = Field(
        default_factory=lambda: {
            "unknown_values": (
                "Unknown values remain null and display as UNKNOWN or —."
            ),
            "capture_not_verification": (
                "Capturing or saving data does not verify a joint."
            ),
            "validation_not_verification": (
                "Validation passing does not automatically verify a joint."
            ),
            "explicit_verification": (
                "Joint verification requires an explicit operator action."
            ),
            "robot_completion": (
                "All 23 command joints must be verified."
            ),
            "state_only_wrists": (
                "Wrist yaw joints are state-only and never command targets."
            ),
            "physical_ankle_mapping": (
                "Physical ankle A/B-to-pitch/roll mapping remains unresolved "
                "until hardware commissioning."
            ),
        }
    )

    physical_output: Literal[False] = False
    ros_output: Literal[False] = False
    motor_output: Literal[False] = False


def assert_contract() -> None:
    if len(COMMAND_JOINTS) != REQUIRED_COMMAND_JOINT_COUNT:
        raise RuntimeError(
            "calibration API contract must contain exactly 23 command joints"
        )

    if len(set(COMMAND_JOINTS)) != len(COMMAND_JOINTS):
        raise RuntimeError(
            "calibration API contract contains duplicate command joints"
        )

    if set(COMMAND_JOINTS) & set(STATE_ONLY_JOINTS):
        raise RuntimeError(
            "state-only wrist joints must not be command joints"
        )

    if len(WORKFLOW_STEPS) != 7:
        raise RuntimeError(
            "calibration API contract must contain exactly seven steps"
        )


assert_contract()
