#!/usr/bin/env python3

from __future__ import annotations

import copy
import hashlib
import math
import os
from pathlib import Path
import tempfile
from typing import Any, Dict, Iterable, Tuple

import yaml


CANONICAL_RECORD_FIELDS = (
    "joint_name",
    "bus_name",
    "motor_id",
    "mapping_status",
    "direction_sign",
    "encoder_zero",
    "ros_zero",
    "zero_offset",
    "mechanical_min",
    "mechanical_max",
    "operating_min",
    "operating_max",
    "calibration_state",
    "validation_state",
    "verification_state",
    "timestamp",
    "schema_version",
)

CANONICAL_RECORD_FIELD_SET = set(
    CANONICAL_RECORD_FIELDS
)

STATE_ONLY_JOINTS = {
    "left_wrist_yaw_joint",
    "right_wrist_yaw_joint",
}

MAPPING_STATUS = {
    "UNMAPPED",
    "MAPPED",
}

CALIBRATION_STATES = {
    "UNINITIALIZED",
    "NOT_MAPPED",
    "MAPPED",
    "DIRECTION_CALIBRATED",
    "ZERO_CALIBRATED",
    "MIN_LIMIT_CALIBRATED",
    "MAX_LIMIT_CALIBRATED",
    "VALIDATED",
    "VERIFIED",
    "ERROR",
}

VALIDATION_STATES = {
    "NOT_VALIDATED",
    "VALID",
    "INVALID",
}

VERIFICATION_STATES = {
    "NOT_VERIFIED",
    "VIRTUAL_VERIFIED",
    "HARDWARE_VERIFIED",
    "FAILED",
}

NUMERIC_OPTIONAL_FIELDS = (
    "encoder_zero",
    "ros_zero",
    "zero_offset",
    "mechanical_min",
    "mechanical_max",
    "operating_min",
    "operating_max",
)


class CalibrationPersistenceError(RuntimeError):
    pass


class CalibrationPersistenceManager:
    """Strict YAML persistence manager for the Layer 09-10 database."""

    def __init__(
        self,
        expected_joint_names: Iterable[str],
    ) -> None:
        names = tuple(expected_joint_names)

        if len(names) != 23:
            raise CalibrationPersistenceError(
                "expected joint contract must contain exactly 23 joints"
            )

        if len(set(names)) != 23:
            raise CalibrationPersistenceError(
                "expected joint contract contains duplicate joint names"
            )

        if set(names) & STATE_ONLY_JOINTS:
            raise CalibrationPersistenceError(
                "state-only wrists are forbidden in persistence contract"
            )

        self._expected_joint_names = names
        self._expected_joint_set = set(names)

    @property
    def expected_joint_names(self) -> Tuple[str, ...]:
        return self._expected_joint_names

    @staticmethod
    def _is_finite_optional(value: Any) -> bool:
        if value is None:
            return True

        if isinstance(value, bool):
            return False

        if not isinstance(value, (int, float)):
            return False

        return math.isfinite(float(value))

    @staticmethod
    def _valid_timestamp(value: Any) -> bool:
        return (
            value is None
            or (
                isinstance(value, str)
                and len(value.strip()) > 0
            )
        )

    def validate_database(
        self,
        database: Dict[str, Any],
    ) -> None:
        if not isinstance(database, dict):
            raise CalibrationPersistenceError(
                "database root must be a mapping"
            )

        if database.get("schema_version") != 1:
            raise CalibrationPersistenceError(
                "database schema_version must be 1"
            )

        joints = database.get("joints")

        if not isinstance(joints, list):
            raise CalibrationPersistenceError(
                "database joints must be a list"
            )

        if len(joints) != 23:
            raise CalibrationPersistenceError(
                "database must contain exactly 23 command-joint records"
            )

        seen_names = set()
        seen_addresses = set()

        for index, record in enumerate(joints):
            if not isinstance(record, dict):
                raise CalibrationPersistenceError(
                    f"record {index} must be a mapping"
                )

            actual_fields = set(record.keys())

            if actual_fields != CANONICAL_RECORD_FIELD_SET:
                missing = sorted(
                    CANONICAL_RECORD_FIELD_SET
                    - actual_fields
                )
                extra = sorted(
                    actual_fields
                    - CANONICAL_RECORD_FIELD_SET
                )

                raise CalibrationPersistenceError(
                    "record field mismatch for "
                    f"index {index}: "
                    f"missing={missing}, extra={extra}"
                )

            if record.get("schema_version") != 1:
                raise CalibrationPersistenceError(
                    f"record {index} schema_version must be 1"
                )

            joint_name = record.get("joint_name")

            if not isinstance(joint_name, str):
                raise CalibrationPersistenceError(
                    f"record {index} joint_name must be a string"
                )

            if joint_name not in self._expected_joint_set:
                raise CalibrationPersistenceError(
                    f"unexpected joint_name: {joint_name}"
                )

            if joint_name in STATE_ONLY_JOINTS:
                raise CalibrationPersistenceError(
                    f"state-only joint persisted: {joint_name}"
                )

            if joint_name in seen_names:
                raise CalibrationPersistenceError(
                    f"duplicate joint_name: {joint_name}"
                )

            seen_names.add(joint_name)

            mapping_status = record.get(
                "mapping_status"
            )

            if mapping_status not in MAPPING_STATUS:
                raise CalibrationPersistenceError(
                    f"invalid mapping_status for {joint_name}"
                )

            calibration_state = record.get(
                "calibration_state"
            )

            validation_state = record.get(
                "validation_state"
            )

            verification_state = record.get(
                "verification_state"
            )

            if calibration_state not in CALIBRATION_STATES:
                raise CalibrationPersistenceError(
                    f"invalid calibration_state for {joint_name}"
                )

            if validation_state not in VALIDATION_STATES:
                raise CalibrationPersistenceError(
                    f"invalid validation_state for {joint_name}"
                )

            if verification_state not in VERIFICATION_STATES:
                raise CalibrationPersistenceError(
                    f"invalid verification_state for {joint_name}"
                )

            direction_sign = record.get(
                "direction_sign"
            )

            if (
                direction_sign is not None
                and direction_sign not in (-1, 1)
            ):
                raise CalibrationPersistenceError(
                    f"invalid direction_sign for {joint_name}"
                )

            for field in NUMERIC_OPTIONAL_FIELDS:
                if not self._is_finite_optional(
                    record.get(field)
                ):
                    raise CalibrationPersistenceError(
                        f"non-finite/invalid {field} for {joint_name}"
                    )

            if not self._valid_timestamp(
                record.get("timestamp")
            ):
                raise CalibrationPersistenceError(
                    f"invalid timestamp for {joint_name}"
                )

            bus_name = record.get("bus_name")
            motor_id = record.get("motor_id")

            if mapping_status == "UNMAPPED":
                if bus_name is not None:
                    raise CalibrationPersistenceError(
                        f"UNMAPPED record has bus_name: {joint_name}"
                    )

                if motor_id is not None:
                    raise CalibrationPersistenceError(
                        f"UNMAPPED record has motor_id: {joint_name}"
                    )

            else:
                if (
                    not isinstance(bus_name, str)
                    or len(bus_name.strip()) == 0
                ):
                    raise CalibrationPersistenceError(
                        f"MAPPED record missing bus_name: {joint_name}"
                    )

                if (
                    isinstance(motor_id, bool)
                    or not isinstance(motor_id, int)
                    or motor_id < 0
                    or motor_id > 65535
                ):
                    raise CalibrationPersistenceError(
                        f"MAPPED record has invalid motor_id: {joint_name}"
                    )

                address = (
                    bus_name,
                    motor_id,
                )

                if address in seen_addresses:
                    raise CalibrationPersistenceError(
                        "duplicate mapped motor address: "
                        f"{bus_name}:{motor_id}"
                    )

                seen_addresses.add(address)

            self._validate_state_field_dependencies(
                record
            )

        if seen_names != self._expected_joint_set:
            missing = sorted(
                self._expected_joint_set
                - seen_names
            )
            extra = sorted(
                seen_names
                - self._expected_joint_set
            )

            raise CalibrationPersistenceError(
                "persisted joint set mismatch: "
                f"missing={missing}, extra={extra}"
            )

        hardware_verified = database.get(
            "hardware_verified"
        )

        if hardware_verified is not None:
            if not isinstance(
                hardware_verified,
                bool,
            ):
                raise CalibrationPersistenceError(
                    "hardware_verified must be boolean when present"
                )

            any_hardware_verified = any(
                record.get("verification_state")
                == "HARDWARE_VERIFIED"
                for record in joints
            )

            if hardware_verified and not any_hardware_verified:
                raise CalibrationPersistenceError(
                    "database claims hardware_verified without "
                    "HARDWARE_VERIFIED records"
                )

    def _validate_state_field_dependencies(
        self,
        record: Dict[str, Any],
    ) -> None:
        joint_name = record["joint_name"]
        state = record["calibration_state"]

        rank = {
            "UNINITIALIZED": 0,
            "NOT_MAPPED": 1,
            "MAPPED": 2,
            "DIRECTION_CALIBRATED": 3,
            "ZERO_CALIBRATED": 4,
            "MIN_LIMIT_CALIBRATED": 5,
            "MAX_LIMIT_CALIBRATED": 6,
            "VALIDATED": 7,
            "VERIFIED": 8,
        }

        if state == "ERROR":
            return

        state_rank = rank[state]

        if state_rank >= 2:
            if record["mapping_status"] != "MAPPED":
                raise CalibrationPersistenceError(
                    f"{state} requires MAPPED for {joint_name}"
                )

        if state_rank >= 3:
            if record["direction_sign"] not in (-1, 1):
                raise CalibrationPersistenceError(
                    f"{state} requires direction_sign for {joint_name}"
                )

        if state_rank >= 4:
            for field in (
                "encoder_zero",
                "ros_zero",
                "zero_offset",
            ):
                if record[field] is None:
                    raise CalibrationPersistenceError(
                        f"{state} requires {field} for {joint_name}"
                    )

        if state_rank >= 5:
            if record["mechanical_min"] is None:
                raise CalibrationPersistenceError(
                    f"{state} requires mechanical_min for {joint_name}"
                )

        if state_rank >= 6:
            if record["mechanical_max"] is None:
                raise CalibrationPersistenceError(
                    f"{state} requires mechanical_max for {joint_name}"
                )

            if not (
                record["mechanical_min"]
                < record["mechanical_max"]
            ):
                raise CalibrationPersistenceError(
                    f"invalid mechanical limits for {joint_name}"
                )

        if state_rank >= 7:
            if (
                record["operating_min"] is None
                or record["operating_max"] is None
            ):
                raise CalibrationPersistenceError(
                    f"{state} requires operating limits for {joint_name}"
                )

            if not (
                record["mechanical_min"]
                < record["operating_min"]
                < record["operating_max"]
                < record["mechanical_max"]
            ):
                raise CalibrationPersistenceError(
                    f"invalid operating limits for {joint_name}"
                )

            if record["validation_state"] != "VALID":
                raise CalibrationPersistenceError(
                    f"{state} requires validation_state=VALID "
                    f"for {joint_name}"
                )

        if state_rank >= 8:
            if record["verification_state"] not in {
                "VIRTUAL_VERIFIED",
                "HARDWARE_VERIFIED",
            }:
                raise CalibrationPersistenceError(
                    f"VERIFIED requires a verified verification_state "
                    f"for {joint_name}"
                )

    @staticmethod
    def canonical_bytes(
        database: Dict[str, Any],
    ) -> bytes:
        text = yaml.safe_dump(
            database,
            sort_keys=False,
            default_flow_style=False,
            allow_unicode=True,
        )

        return text.encode("utf-8")

    @staticmethod
    def sha256_bytes(data: bytes) -> str:
        return hashlib.sha256(
            data
        ).hexdigest()

    @classmethod
    def sha256_file(
        cls,
        path: Path,
    ) -> str:
        return cls.sha256_bytes(
            Path(path).read_bytes()
        )

    def load(
        self,
        path: Path,
    ) -> Dict[str, Any]:
        path = Path(path)

        if not path.is_file():
            raise CalibrationPersistenceError(
                f"database file does not exist: {path}"
            )

        try:
            database = yaml.safe_load(
                path.read_text(
                    encoding="utf-8"
                )
            )
        except Exception as exc:
            raise CalibrationPersistenceError(
                f"failed to parse YAML: {exc}"
            ) from exc

        self.validate_database(
            database
        )

        return copy.deepcopy(
            database
        )

    def save_atomic(
        self,
        path: Path,
        database: Dict[str, Any],
    ) -> str:
        path = Path(path)
        path.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        candidate = copy.deepcopy(
            database
        )

        self.validate_database(
            candidate
        )

        payload = self.canonical_bytes(
            candidate
        )

        temp_path = None

        try:
            with tempfile.NamedTemporaryFile(
                mode="wb",
                prefix=f".{path.name}.",
                suffix=".tmp",
                dir=str(path.parent),
                delete=False,
            ) as handle:
                temp_path = Path(
                    handle.name
                )

                handle.write(
                    payload
                )

                handle.flush()

                os.fsync(
                    handle.fileno()
                )

            staged = self.load(
                temp_path
            )

            staged_payload = self.canonical_bytes(
                staged
            )

            if staged_payload != payload:
                raise CalibrationPersistenceError(
                    "staged load-after-save verification failed"
                )

            os.replace(
                temp_path,
                path,
            )

            temp_path = None

            directory_fd = os.open(
                str(path.parent),
                os.O_RDONLY,
            )

            try:
                os.fsync(
                    directory_fd
                )
            finally:
                os.close(
                    directory_fd
                )

            committed = self.load(
                path
            )

            committed_payload = self.canonical_bytes(
                committed
            )

            if committed_payload != payload:
                raise CalibrationPersistenceError(
                    "committed load-after-save verification failed"
                )

            return self.sha256_file(
                path
            )

        except Exception:
            if (
                temp_path is not None
                and temp_path.exists()
            ):
                try:
                    temp_path.unlink()
                except OSError:
                    pass

            raise

    def round_trip_equal(
        self,
        path: Path,
        database: Dict[str, Any],
    ) -> bool:
        self.save_atomic(
            path,
            database,
        )

        loaded = self.load(
            path
        )

        return (
            self.canonical_bytes(loaded)
            ==
            self.canonical_bytes(database)
        )
