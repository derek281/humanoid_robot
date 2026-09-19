#!/usr/bin/env python3

from __future__ import annotations

import copy
from datetime import datetime, timezone
import os
from pathlib import Path
import re
import tempfile
from typing import Any, Dict, Iterable, List, Optional

import yaml

from calibration_persistence_manager import (
    CalibrationPersistenceError,
    CalibrationPersistenceManager,
)


class CalibrationBackupRestoreError(RuntimeError):
    pass


class CalibrationBackupRestoreManager:
    MANIFEST_SCHEMA_VERSION = 1

    def __init__(
        self,
        persistence: CalibrationPersistenceManager,
        active_database_path: Path,
        backup_directory: Path,
        rollback_directory: Path,
    ) -> None:
        self.persistence = persistence
        self.active_database_path = Path(
            active_database_path
        )
        self.backup_directory = Path(
            backup_directory
        )
        self.rollback_directory = Path(
            rollback_directory
        )

    @staticmethod
    def _utc_stamp() -> str:
        return datetime.now(
            timezone.utc
        ).strftime(
            "%Y%m%dT%H%M%S%fZ"
        )

    @staticmethod
    def _utc_iso() -> str:
        return datetime.now(
            timezone.utc
        ).isoformat().replace(
            "+00:00",
            "Z",
        )

    @staticmethod
    def _safe_label(
        label: str,
    ) -> str:
        cleaned = re.sub(
            r"[^A-Za-z0-9._-]+",
            "_",
            str(label),
        ).strip("._-")

        if not cleaned:
            return "snapshot"

        return cleaned[:80]

    @staticmethod
    def _manifest_path(
        database_path: Path,
    ) -> Path:
        database_path = Path(
            database_path
        )

        return database_path.with_name(
            database_path.name
            + ".manifest.yaml"
        )

    @staticmethod
    def _write_yaml_atomic(
        path: Path,
        data: Dict[str, Any],
    ) -> None:
        path = Path(path)
        path.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        payload = yaml.safe_dump(
            data,
            sort_keys=False,
            default_flow_style=False,
            allow_unicode=True,
        ).encode(
            "utf-8"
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

    def _make_manifest(
        self,
        kind: str,
        database_path: Path,
        source_file: Path,
    ) -> Dict[str, Any]:
        database_path = Path(
            database_path
        )

        return {
            "schema_version":
                self.MANIFEST_SCHEMA_VERSION,

            "kind":
                str(kind),

            "backup_file":
                database_path.name,

            "sha256":
                self.persistence.sha256_file(
                    database_path
                ),

            "created_at_utc":
                self._utc_iso(),

            "source_file":
                str(source_file),
        }

    def _validate_manifest(
        self,
        database_path: Path,
        expected_kind: Optional[str] = None,
    ) -> Dict[str, Any]:
        database_path = Path(
            database_path
        )

        manifest_path = self._manifest_path(
            database_path
        )

        if not database_path.is_file():
            raise CalibrationBackupRestoreError(
                f"database snapshot does not exist: {database_path}"
            )

        if not manifest_path.is_file():
            raise CalibrationBackupRestoreError(
                f"manifest does not exist: {manifest_path}"
            )

        try:
            manifest = yaml.safe_load(
                manifest_path.read_text(
                    encoding="utf-8"
                )
            )
        except Exception as exc:
            raise CalibrationBackupRestoreError(
                f"failed to parse manifest: {exc}"
            ) from exc

        if not isinstance(
            manifest,
            dict,
        ):
            raise CalibrationBackupRestoreError(
                "manifest root must be a mapping"
            )

        expected_fields = {
            "schema_version",
            "kind",
            "backup_file",
            "sha256",
            "created_at_utc",
            "source_file",
        }

        if set(
            manifest.keys()
        ) != expected_fields:
            raise CalibrationBackupRestoreError(
                "manifest field set is invalid"
            )

        if manifest.get(
            "schema_version"
        ) != self.MANIFEST_SCHEMA_VERSION:
            raise CalibrationBackupRestoreError(
                "manifest schema_version is invalid"
            )

        if (
            expected_kind is not None
            and manifest.get("kind")
            != expected_kind
        ):
            raise CalibrationBackupRestoreError(
                "manifest kind does not match expected kind"
            )

        if manifest.get(
            "backup_file"
        ) != database_path.name:
            raise CalibrationBackupRestoreError(
                "manifest backup_file does not match snapshot filename"
            )

        digest = manifest.get(
            "sha256"
        )

        if (
            not isinstance(digest, str)
            or len(digest) != 64
        ):
            raise CalibrationBackupRestoreError(
                "manifest SHA-256 is invalid"
            )

        actual = (
            self.persistence.sha256_file(
                database_path
            )
        )

        if actual != digest:
            raise CalibrationBackupRestoreError(
                "snapshot SHA-256 does not match manifest"
            )

        try:
            self.persistence.load(
                database_path
            )
        except CalibrationPersistenceError as exc:
            raise CalibrationBackupRestoreError(
                f"snapshot database validation failed: {exc}"
            ) from exc

        return copy.deepcopy(
            manifest
        )

    def create_backup(
        self,
        label: str = "manual",
    ) -> Path:
        if not self.active_database_path.is_file():
            raise CalibrationBackupRestoreError(
                "active calibration database does not exist"
            )

        try:
            database = self.persistence.load(
                self.active_database_path
            )
        except CalibrationPersistenceError as exc:
            raise CalibrationBackupRestoreError(
                f"active database is invalid: {exc}"
            ) from exc

        self.backup_directory.mkdir(
            parents=True,
            exist_ok=True,
        )

        safe_label = self._safe_label(
            label
        )

        backup_path = (
            self.backup_directory
            / (
                "calibration_"
                + self._utc_stamp()
                + "_"
                + safe_label
                + ".yaml"
            )
        )

        self.persistence.save_atomic(
            backup_path,
            database,
        )

        manifest = self._make_manifest(
            kind="backup",
            database_path=backup_path,
            source_file=self.active_database_path,
        )

        self._write_yaml_atomic(
            self._manifest_path(
                backup_path
            ),
            manifest,
        )

        self._validate_manifest(
            backup_path,
            expected_kind="backup",
        )

        return backup_path

    def _create_rollback_point(
        self,
    ) -> Optional[Path]:
        if not self.active_database_path.is_file():
            return None

        try:
            database = self.persistence.load(
                self.active_database_path
            )
        except CalibrationPersistenceError as exc:
            raise CalibrationBackupRestoreError(
                f"cannot create rollback point from invalid active database: {exc}"
            ) from exc

        self.rollback_directory.mkdir(
            parents=True,
            exist_ok=True,
        )

        rollback_path = (
            self.rollback_directory
            / (
                "rollback_"
                + self._utc_stamp()
                + ".yaml"
            )
        )

        self.persistence.save_atomic(
            rollback_path,
            database,
        )

        manifest = self._make_manifest(
            kind="rollback",
            database_path=rollback_path,
            source_file=self.active_database_path,
        )

        self._write_yaml_atomic(
            self._manifest_path(
                rollback_path
            ),
            manifest,
        )

        self._validate_manifest(
            rollback_path,
            expected_kind="rollback",
        )

        return rollback_path

    def restore_backup(
        self,
        backup_path: Path,
        create_rollback_point: bool = True,
    ) -> Optional[Path]:
        backup_path = Path(
            backup_path
        )

        self._validate_manifest(
            backup_path,
            expected_kind="backup",
        )

        backup_database = (
            self.persistence.load(
                backup_path
            )
        )

        rollback_path = None

        if (
            create_rollback_point
            and self.active_database_path.exists()
        ):
            rollback_path = (
                self._create_rollback_point()
            )

        original_bytes = None

        if self.active_database_path.is_file():
            original_bytes = (
                self.active_database_path.read_bytes()
            )

        try:
            self.persistence.save_atomic(
                self.active_database_path,
                backup_database,
            )
        except Exception as exc:
            if (
                original_bytes is not None
                and not self.active_database_path.exists()
            ):
                self.active_database_path.write_bytes(
                    original_bytes
                )

            raise CalibrationBackupRestoreError(
                f"restore failed: {exc}"
            ) from exc

        restored = self.persistence.load(
            self.active_database_path
        )

        if (
            self.persistence.canonical_bytes(
                restored
            )
            !=
            self.persistence.canonical_bytes(
                backup_database
            )
        ):
            raise CalibrationBackupRestoreError(
                "restored active database differs from backup"
            )

        return rollback_path

    def list_valid_rollback_points(
        self,
    ) -> List[Path]:
        if not self.rollback_directory.is_dir():
            return []

        valid = []

        for path in sorted(
            self.rollback_directory.glob(
                "rollback_*.yaml"
            ),
            reverse=True,
        ):
            try:
                self._validate_manifest(
                    path,
                    expected_kind="rollback",
                )
            except CalibrationBackupRestoreError:
                continue

            valid.append(
                path
            )

        return valid

    def rollback_latest(
        self,
    ) -> Path:
        candidates = (
            self.list_valid_rollback_points()
        )

        if not candidates:
            raise CalibrationBackupRestoreError(
                "no valid rollback points are available"
            )

        rollback_path = candidates[0]

        self._validate_manifest(
            rollback_path,
            expected_kind="rollback",
        )

        rollback_database = (
            self.persistence.load(
                rollback_path
            )
        )

        self.persistence.save_atomic(
            self.active_database_path,
            rollback_database,
        )

        active = self.persistence.load(
            self.active_database_path
        )

        if (
            self.persistence.canonical_bytes(
                active
            )
            !=
            self.persistence.canonical_bytes(
                rollback_database
            )
        ):
            raise CalibrationBackupRestoreError(
                "rollback verification failed"
            )

        return rollback_path
