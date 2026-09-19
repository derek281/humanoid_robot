#!/usr/bin/env python3

from __future__ import annotations

import copy
import hashlib
import shutil
import sys
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / "tools"
CONFIG = ROOT / "config"

sys.path.insert(
    0,
    str(TOOLS),
)

from calibration_persistence_manager import (  # noqa: E402
    CalibrationPersistenceManager,
)
from calibration_backup_restore_manager import (  # noqa: E402
    CalibrationBackupRestoreError,
    CalibrationBackupRestoreManager,
)


failures = []


def check(condition, message):
    if condition:
        print(
            f"PASS: {message}"
        )
    else:
        print(
            f"FAIL: {message}"
        )
        failures.append(
            message
        )


def sha256(path):
    return hashlib.sha256(
        Path(path).read_bytes()
    ).hexdigest()


def command_joint_names():
    virtual_db = yaml.safe_load(
        (
            CONFIG
            / "encos_calibration_virtual.yaml"
        ).read_text(
            encoding="utf-8"
        )
    )

    names = tuple(
        record["joint_name"]
        for record in virtual_db["joints"]
    )

    if len(names) != 23:
        raise RuntimeError(
            "virtual database must contain 23 joints"
        )

    return names


def make_validated_database(
    source,
    revision,
):
    database = copy.deepcopy(
        source
    )

    database["database_type"] = (
        f"layer09_10_18_revision_{revision}"
    )

    database["hardware_verified"] = False

    for index, record in enumerate(
        database["joints"]
    ):
        direction = (
            1
            if index % 2 == 0
            else -1
        )

        zero_offset = (
            0.001 * revision
            + 0.01 * index
        )

        mechanical_min = (
            -1.2
            - 0.01 * index
        )

        mechanical_max = (
            1.2
            + 0.01 * index
        )

        record["mapping_status"] = "MAPPED"
        record["direction_sign"] = direction
        record["encoder_zero"] = 0.0
        record["ros_zero"] = zero_offset
        record["zero_offset"] = zero_offset
        record["mechanical_min"] = mechanical_min
        record["mechanical_max"] = mechanical_max
        record["operating_min"] = mechanical_min + 0.10
        record["operating_max"] = mechanical_max - 0.10
        record["calibration_state"] = "VALIDATED"
        record["validation_state"] = "VALID"
        record["verification_state"] = "NOT_VERIFIED"
        record["timestamp"] = (
            f"2026-09-19T00:00:{revision:02d}Z"
        )

    return database


def canonical(manager, database):
    return manager.canonical_bytes(
        database
    )


def main():
    print(
        "============================================================"
    )
    print(
        " LAYER 09-10.18 — CALIBRATION BACKUP / RESTORE / ROLLBACK TEST"
    )
    print(
        "============================================================"
    )

    production_template = (
        CONFIG
        / "encos_calibration_production_uncommissioned.yaml"
    )

    virtual_template = (
        CONFIG
        / "encos_calibration_virtual.yaml"
    )

    production_hash_before = sha256(
        production_template
    )

    virtual_hash_before = sha256(
        virtual_template
    )

    runtime_root = Path(
        "/tmp/humanoid_layer09_10_18"
    )

    if runtime_root.exists():
        shutil.rmtree(
            runtime_root
        )

    active_dir = (
        runtime_root
        / "active"
    )

    backup_dir = (
        runtime_root
        / "backups"
    )

    rollback_dir = (
        runtime_root
        / "rollback"
    )

    active_path = (
        active_dir
        / "encos_calibration_runtime.yaml"
    )

    persistence = (
        CalibrationPersistenceManager(
            command_joint_names()
        )
    )

    source = persistence.load(
        virtual_template
    )

    revision_1 = (
        make_validated_database(
            source,
            1,
        )
    )

    revision_2 = (
        make_validated_database(
            source,
            2,
        )
    )

    revision_3 = (
        make_validated_database(
            source,
            3,
        )
    )

    persistence.save_atomic(
        active_path,
        revision_1,
    )

    manager = (
        CalibrationBackupRestoreManager(
            persistence=persistence,
            active_database_path=active_path,
            backup_directory=backup_dir,
            rollback_directory=rollback_dir,
        )
    )

    backup_1 = manager.create_backup(
        "revision_1"
    )

    check(
        backup_1.is_file(),
        "versioned backup file created",
    )

    manifest_1 = manager._manifest_path(
        backup_1
    )

    check(
        manifest_1.is_file(),
        "backup SHA-256 manifest created",
    )

    validated_manifest = (
        manager._validate_manifest(
            backup_1,
            expected_kind="backup",
        )
    )

    check(
        validated_manifest["sha256"]
        == sha256(backup_1),
        "backup manifest checksum verified",
    )

    backup_loaded = persistence.load(
        backup_1
    )

    check(
        canonical(
            persistence,
            backup_loaded,
        )
        ==
        canonical(
            persistence,
            revision_1,
        ),
        "backup snapshot equals active revision 1",
    )

    persistence.save_atomic(
        active_path,
        revision_2,
    )

    check(
        canonical(
            persistence,
            persistence.load(
                active_path
            ),
        )
        ==
        canonical(
            persistence,
            revision_2,
        ),
        "active database advanced to revision 2",
    )

    rollback_point = (
        manager.restore_backup(
            backup_1
        )
    )

    check(
        rollback_point is not None
        and rollback_point.is_file(),
        "restore creates pre-restore rollback point",
    )

    if rollback_point is not None:
        check(
            manager._manifest_path(
                rollback_point
            ).is_file(),
            "rollback point manifest created",
        )

    active_after_restore = (
        persistence.load(
            active_path
        )
    )

    check(
        canonical(
            persistence,
            active_after_restore,
        )
        ==
        canonical(
            persistence,
            revision_1,
        ),
        "restore atomically returns active database to revision 1",
    )

    valid_rollbacks = (
        manager.list_valid_rollback_points()
    )

    check(
        len(valid_rollbacks) >= 1,
        "valid rollback point discoverable",
    )

    rolled_back_from = (
        manager.rollback_latest()
    )

    check(
        rolled_back_from.is_file(),
        "rollback_latest selects a valid rollback point",
    )

    active_after_rollback = (
        persistence.load(
            active_path
        )
    )

    check(
        canonical(
            persistence,
            active_after_rollback,
        )
        ==
        canonical(
            persistence,
            revision_2,
        ),
        "rollback restores pre-restore revision 2",
    )

    persistence.save_atomic(
        active_path,
        revision_3,
    )

    active_revision_3_bytes = (
        active_path.read_bytes()
    )

    tampered_backup = manager.create_backup(
        "tamper_test"
    )

    tampered_backup.write_bytes(
        tampered_backup.read_bytes()
        + b"\n# tampered\n"
    )

    tamper_rejected = False

    try:
        manager.restore_backup(
            tampered_backup
        )
    except CalibrationBackupRestoreError:
        tamper_rejected = True

    check(
        tamper_rejected,
        "tampered backup rejected by checksum",
    )

    check(
        active_path.read_bytes()
        == active_revision_3_bytes,
        "failed tampered restore leaves active DB unchanged",
    )

    missing_manifest_backup = (
        manager.create_backup(
            "missing_manifest_test"
        )
    )

    missing_manifest = (
        manager._manifest_path(
            missing_manifest_backup
        )
    )

    missing_manifest.unlink()

    missing_manifest_rejected = False

    try:
        manager.restore_backup(
            missing_manifest_backup
        )
    except CalibrationBackupRestoreError:
        missing_manifest_rejected = True

    check(
        missing_manifest_rejected,
        "backup with missing manifest rejected",
    )

    check(
        active_path.read_bytes()
        == active_revision_3_bytes,
        "missing-manifest restore leaves active DB unchanged",
    )

    corrupt_backup = (
        backup_dir
        / "corrupt_database.yaml"
    )

    corrupt_backup.write_text(
        "schema_version: 1\njoints: [broken\n",
        encoding="utf-8",
    )

    corrupt_manifest = {
        "schema_version": 1,
        "kind": "backup",
        "backup_file": corrupt_backup.name,
        "sha256": sha256(corrupt_backup),
        "created_at_utc": "2026-09-19T00:00:00Z",
        "source_file": str(active_path),
    }

    manager._write_yaml_atomic(
        manager._manifest_path(
            corrupt_backup
        ),
        corrupt_manifest,
    )

    corrupt_rejected = False

    try:
        manager.restore_backup(
            corrupt_backup
        )
    except CalibrationBackupRestoreError:
        corrupt_rejected = True

    check(
        corrupt_rejected,
        "checksum-correct but malformed database backup rejected",
    )

    check(
        active_path.read_bytes()
        == active_revision_3_bytes,
        "malformed-backup restore leaves active DB unchanged",
    )

    check(
        sha256(
            production_template
        )
        == production_hash_before,
        "production template remains byte-identical",
    )

    check(
        sha256(
            virtual_template
        )
        == virtual_hash_before,
        "virtual template remains byte-identical",
    )

    temp_files = list(
        runtime_root.rglob(
            ".*.tmp"
        )
    )

    check(
        len(temp_files) == 0,
        "no stale temporary files remain",
    )

    print(
        "============================================================"
    )

    if failures:
        print(
            " LAYER 09-10.18 CALIBRATION BACKUP / RESTORE / ROLLBACK: FAIL"
        )
        print(
            f" FAILURE_COUNT={len(failures)}"
        )
        print(
            "============================================================"
        )
        return 1

    print(
        " LAYER 09-10.18 CALIBRATION BACKUP / RESTORE / ROLLBACK: PASS"
    )
    print(
        "============================================================"
    )

    return 0


if __name__ == "__main__":
    raise SystemExit(
        main()
    )
