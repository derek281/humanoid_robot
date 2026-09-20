#!/usr/bin/env python3

from __future__ import annotations

import copy
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Iterable, Optional, Tuple

import yaml

from calibration_persistence_manager import (
    CalibrationPersistenceError,
    CalibrationPersistenceManager,
)

from calibration_backup_restore_manager import (
    CalibrationBackupRestoreError,
    CalibrationBackupRestoreManager,
)


STATE_ONLY_JOINTS = {
    "left_wrist_yaw_joint",
    "right_wrist_yaw_joint",
}


class CalibrationResetRecoveryError(
    RuntimeError
):
    pass


@dataclass(frozen=True)
class CalibrationSnapshot:
    payload: bytes
    sha256: str


@dataclass(frozen=True)
class RecoveryResult:
    restored_backup: Path
    restored_sha256: str


class CalibrationResetRecoveryManager:
    """
    Layer 09-10.36 data/persistence recovery manager.

    This class deliberately has no ROS, motor, CAN, JTC, or
    hardware-interface dependency.
    """

    def __init__(
        self,
        persistence:
            CalibrationPersistenceManager,
        backup_restore:
            CalibrationBackupRestoreManager,
    ) -> None:
        self.persistence = persistence
        self.backup_restore = backup_restore

        self._expected_joint_names = tuple(
            persistence.expected_joint_names
        )

        self._expected_joint_set = set(
            self._expected_joint_names
        )

        if len(
            self._expected_joint_names
        ) != 23:
            raise CalibrationResetRecoveryError(
                "reset/recovery requires exactly "
                "23 command joints"
            )

        if (
            self._expected_joint_set
            &
            STATE_ONLY_JOINTS
        ):
            raise CalibrationResetRecoveryError(
                "state-only wrists must not appear "
                "in command-joint contract"
            )

    @staticmethod
    def _reset_record(
        source: Dict[str, Any],
    ) -> Dict[str, Any]:
        joint_name = source.get(
            "joint_name"
        )

        schema_version = source.get(
            "schema_version",
            1,
        )

        return {
            "joint_name":
                joint_name,

            "bus_name":
                None,

            "motor_id":
                None,

            "mapping_status":
                "UNMAPPED",

            "direction_sign":
                None,

            "encoder_zero":
                None,

            "ros_zero":
                None,

            "zero_offset":
                None,

            "mechanical_min":
                None,

            "mechanical_max":
                None,

            "operating_min":
                None,

            "operating_max":
                None,

            "calibration_state":
                "NOT_MAPPED",

            "validation_state":
                "NOT_VALIDATED",

            "verification_state":
                "NOT_VERIFIED",

            "timestamp":
                None,

            "schema_version":
                schema_version,
        }

    def reset_joint(
        self,
        database: Dict[str, Any],
        joint_name: str,
    ) -> Dict[str, Any]:
        if joint_name in STATE_ONLY_JOINTS:
            raise CalibrationResetRecoveryError(
                "state-only wrist reset is forbidden"
            )

        if joint_name not in self._expected_joint_set:
            raise CalibrationResetRecoveryError(
                f"unknown command joint: {joint_name}"
            )

        self.persistence.validate_database(
            database
        )

        candidate = copy.deepcopy(
            database
        )

        found = False

        for index, record in enumerate(
            candidate["joints"]
        ):
            if (
                record.get(
                    "joint_name"
                )
                ==
                joint_name
            ):
                candidate[
                    "joints"
                ][index] = (
                    self._reset_record(
                        record
                    )
                )

                found = True
                break

        if not found:
            raise CalibrationResetRecoveryError(
                "selected command joint is absent "
                "from database"
            )

        candidate[
            "hardware_verified"
        ] = False

        self.persistence.validate_database(
            candidate
        )

        return candidate

    def reset_all(
        self,
        database: Dict[str, Any],
    ) -> Dict[str, Any]:
        self.persistence.validate_database(
            database
        )

        candidate = copy.deepcopy(
            database
        )

        reset_records = []

        for joint_name in (
            self._expected_joint_names
        ):
            source = next(
                (
                    record
                    for record
                    in candidate["joints"]
                    if record.get(
                        "joint_name"
                    )
                    ==
                    joint_name
                ),
                None,
            )

            if source is None:
                raise CalibrationResetRecoveryError(
                    "database missing command joint "
                    f"during full reset: {joint_name}"
                )

            reset_records.append(
                self._reset_record(
                    source
                )
            )

        candidate[
            "joints"
        ] = reset_records

        candidate[
            "hardware_verified"
        ] = False

        self.persistence.validate_database(
            candidate
        )

        return candidate

    def snapshot(
        self,
        database: Dict[str, Any],
    ) -> CalibrationSnapshot:
        self.persistence.validate_database(
            database
        )

        payload = (
            self.persistence.canonical_bytes(
                database
            )
        )

        return CalibrationSnapshot(
            payload=payload,
            sha256=(
                self.persistence.sha256_bytes(
                    payload
                )
            ),
        )

    def rollback_failed_session(
        self,
        snapshot: CalibrationSnapshot,
    ) -> Dict[str, Any]:
        try:
            restored = yaml.safe_load(
                snapshot.payload.decode(
                    "utf-8"
                )
            )
        except Exception as exc:
            raise CalibrationResetRecoveryError(
                "failed-session snapshot is "
                f"unreadable: {exc}"
            ) from exc

        self.persistence.validate_database(
            restored
        )

        payload = (
            self.persistence.canonical_bytes(
                restored
            )
        )

        digest = (
            self.persistence.sha256_bytes(
                payload
            )
        )

        if digest != snapshot.sha256:
            raise CalibrationResetRecoveryError(
                "failed-session snapshot SHA-256 "
                "does not match"
            )

        return copy.deepcopy(
            restored
        )

    def restore_backup(
        self,
        backup_path: Path,
        *,
        create_rollback_point: bool = True,
    ) -> Optional[Path]:
        return (
            self.backup_restore.restore_backup(
                backup_path,
                create_rollback_point=(
                    create_rollback_point
                ),
            )
        )

    def rollback_latest(
        self,
    ) -> Path:
        return (
            self.backup_restore.rollback_latest()
        )

    def recover_corrupt_active_from_latest_backup(
        self,
    ) -> RecoveryResult:
        backup_dir = (
            self.backup_restore.backup_directory
        )

        if not backup_dir.is_dir():
            raise CalibrationResetRecoveryError(
                "backup directory does not exist"
            )

        candidates = sorted(
            backup_dir.glob(
                "calibration_*.yaml"
            ),
            reverse=True,
        )

        if not candidates:
            raise CalibrationResetRecoveryError(
                "no calibration backups available"
            )

        failures = []

        for candidate in candidates:
            try:
                self.backup_restore.restore_backup(
                    candidate,
                    create_rollback_point=False,
                )

                restored = (
                    self.persistence.load(
                        self.backup_restore.
                        active_database_path
                    )
                )

                digest = (
                    self.persistence.sha256_file(
                        self.backup_restore.
                        active_database_path
                    )
                )

                self.persistence.validate_database(
                    restored
                )

                return RecoveryResult(
                    restored_backup=candidate,
                    restored_sha256=digest,
                )

            except (
                CalibrationBackupRestoreError,
                CalibrationPersistenceError,
                OSError,
                ValueError,
            ) as exc:
                failures.append(
                    f"{candidate.name}: {exc}"
                )

        raise CalibrationResetRecoveryError(
            "no valid backup could recover "
            "the active database; "
            + " | ".join(
                failures
            )
        )
