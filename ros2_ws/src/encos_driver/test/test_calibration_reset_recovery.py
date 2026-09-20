#!/usr/bin/env python3

from __future__ import annotations

import copy
import hashlib
from pathlib import Path
import shutil
import sys

import yaml


ROOT = Path(
    __file__
).resolve().parents[1]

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

from calibration_reset_recovery_manager import (  # noqa: E402
    CalibrationResetRecoveryError,
    CalibrationResetRecoveryManager,
)


RUNTIME_ROOT = Path(
    "/tmp/humanoid_layer09_10_36"
)

ACTIVE = (
    RUNTIME_ROOT
    / "active"
    / "encos_calibration_active.yaml"
)

BACKUPS = (
    RUNTIME_ROOT
    / "backups"
)

ROLLBACKS = (
    RUNTIME_ROOT
    / "rollback"
)

VIRTUAL_DB = (
    CONFIG
    / "encos_calibration_virtual.yaml"
)


VIRTUAL_MAPPING = {
    "left_ankle_pitch_joint":
        ("virtual_can0", 1),

    "left_ankle_roll_joint":
        ("virtual_can0", 2),

    "left_elbow_joint":
        ("virtual_can0", 3),

    "left_hip_pitch_joint":
        ("virtual_can0", 4),

    "left_hip_roll_joint":
        ("virtual_can0", 5),

    "left_hip_yaw_joint":
        ("virtual_can0", 6),

    "left_knee_joint":
        ("virtual_can0", 7),

    "left_shoulder_pitch_joint":
        ("virtual_can0", 8),

    "left_shoulder_roll_joint":
        ("virtual_can0", 9),

    "left_shoulder_yaw_joint":
        ("virtual_can0", 10),

    "neck_pitch_joint":
        ("virtual_can0", 11),

    "neck_yaw_joint":
        ("virtual_can0", 12),

    "right_ankle_pitch_joint":
        ("virtual_can1", 1),

    "right_ankle_roll_joint":
        ("virtual_can1", 2),

    "right_elbow_joint":
        ("virtual_can1", 3),

    "right_hip_pitch_joint":
        ("virtual_can1", 4),

    "right_hip_roll_joint":
        ("virtual_can1", 5),

    "right_hip_yaw_joint":
        ("virtual_can1", 6),

    "right_knee_joint":
        ("virtual_can1", 7),

    "right_shoulder_pitch_joint":
        ("virtual_can1", 8),

    "right_shoulder_roll_joint":
        ("virtual_can1", 9),

    "right_shoulder_yaw_joint":
        ("virtual_can1", 10),

    "waist_yaw_joint":
        ("virtual_can1", 11),
}


def sha256_file(
    path: Path,
) -> str:
    return hashlib.sha256(
        path.read_bytes()
    ).hexdigest()


def check(
    condition: bool,
    message: str,
    failures,
) -> None:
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


def source_hashes():
    result = {}

    for path in sorted(
        CONFIG.glob(
            "encos_calibration*.yaml"
        )
    ):
        result[
            str(path.resolve())
        ] = sha256_file(
            path
        )

    return result


def make_verified_database(
    template,
):
    database = copy.deepcopy(
        template
    )

    joints = database.get(
        "joints"
    )

    if not isinstance(
        joints,
        list,
    ):
        raise RuntimeError(
            "virtual database has no joints list"
        )

    if len(joints) != 23:
        raise RuntimeError(
            "virtual database must contain 23 records"
        )

    for record in joints:
        joint_name = record.get(
            "joint_name"
        )

        if joint_name not in VIRTUAL_MAPPING:
            raise RuntimeError(
                "unexpected virtual joint in template: "
                f"{joint_name}"
            )

        bus_name, motor_id = (
            VIRTUAL_MAPPING[
                joint_name
            ]
        )

        record[
            "bus_name"
        ] = bus_name

        record[
            "motor_id"
        ] = motor_id

        record[
            "mapping_status"
        ] = "MAPPED"

        record[
            "direction_sign"
        ] = 1

        record[
            "encoder_zero"
        ] = 0.0

        record[
            "ros_zero"
        ] = 0.0

        record[
            "zero_offset"
        ] = 0.0

        record[
            "mechanical_min"
        ] = -1.0

        record[
            "mechanical_max"
        ] = 1.0

        record[
            "operating_min"
        ] = -0.95

        record[
            "operating_max"
        ] = 0.95

        record[
            "calibration_state"
        ] = "VERIFIED"

        record[
            "validation_state"
        ] = "VALID"

        record[
            "verification_state"
        ] = "VIRTUAL_VERIFIED"

        record[
            "timestamp"
        ] = "2026-09-19T00:00:00Z"

        record[
            "schema_version"
        ] = 1

    database[
        "hardware_verified"
    ] = False

    return database


def record_by_name(
    database,
    joint_name,
):
    for record in database[
        "joints"
    ]:
        if (
            record[
                "joint_name"
            ]
            ==
            joint_name
        ):
            return record

    raise KeyError(
        joint_name
    )


def canonical_hash(
    persistence,
    database,
):
    payload = (
        persistence.canonical_bytes(
            database
        )
    )

    return (
        persistence.sha256_bytes(
            payload
        )
    )


def main() -> int:
    failures = []

    print(
        "============================================================"
    )
    print(
        " LAYER 09-10.36 — RESET / RECOVERY QUALIFICATION"
    )
    print(
        "============================================================"
    )

    before_sources = (
        source_hashes()
    )

    template = yaml.safe_load(
        VIRTUAL_DB.read_text(
            encoding="utf-8"
        )
    )

    expected_joint_names = tuple(
        record[
            "joint_name"
        ]
        for record
        in template[
            "joints"
        ]
    )

    check(
        len(
            expected_joint_names
        )
        ==
        23,
        "source virtual database contains 23 command joints",
        failures,
    )

    check(
        "left_wrist_yaw_joint"
        not in expected_joint_names,
        "left wrist yaw excluded",
        failures,
    )

    check(
        "right_wrist_yaw_joint"
        not in expected_joint_names,
        "right wrist yaw excluded",
        failures,
    )

    persistence = (
        CalibrationPersistenceManager(
            expected_joint_names
        )
    )

    baseline = (
        make_verified_database(
            template
        )
    )

    persistence.validate_database(
        baseline
    )

    check(
        all(
            record[
                "calibration_state"
            ]
            ==
            "VERIFIED"
            for record
            in baseline[
                "joints"
            ]
        ),
        "baseline has 23 VERIFIED joints",
        failures,
    )

    check(
        all(
            record[
                "verification_state"
            ]
            ==
            "VIRTUAL_VERIFIED"
            for record
            in baseline[
                "joints"
            ]
        ),
        "baseline verification is VIRTUAL_VERIFIED only",
        failures,
    )

    check(
        baseline[
            "hardware_verified"
        ]
        is False,
        "baseline hardware_verified=false",
        failures,
    )

    if RUNTIME_ROOT.exists():
        shutil.rmtree(
            RUNTIME_ROOT
        )

    ACTIVE.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    persistence.save_atomic(
        ACTIVE,
        baseline,
    )

    backup_restore = (
        CalibrationBackupRestoreManager(
            persistence=persistence,
            active_database_path=ACTIVE,
            backup_directory=BACKUPS,
            rollback_directory=ROLLBACKS,
        )
    )

    recovery = (
        CalibrationResetRecoveryManager(
            persistence=persistence,
            backup_restore=backup_restore,
        )
    )

    baseline_hash = (
        canonical_hash(
            persistence,
            baseline,
        )
    )

    # --------------------------------------------------------
    # 1. Per-joint reset.
    # --------------------------------------------------------

    reset_joint_name = (
        "left_knee_joint"
    )

    per_joint = (
        recovery.reset_joint(
            baseline,
            reset_joint_name,
        )
    )

    reset_record = (
        record_by_name(
            per_joint,
            reset_joint_name,
        )
    )

    check(
        reset_record[
            "calibration_state"
        ]
        ==
        "NOT_MAPPED",
        "per-joint reset state = NOT_MAPPED",
        failures,
    )

    check(
        reset_record[
            "mapping_status"
        ]
        ==
        "UNMAPPED",
        "per-joint reset mapping = UNMAPPED",
        failures,
    )

    check(
        reset_record[
            "validation_state"
        ]
        ==
        "NOT_VALIDATED",
        "per-joint reset validation = NOT_VALIDATED",
        failures,
    )

    check(
        reset_record[
            "verification_state"
        ]
        ==
        "NOT_VERIFIED",
        "per-joint reset verification = NOT_VERIFIED",
        failures,
    )

    clear_fields = (
        "bus_name",
        "motor_id",
        "direction_sign",
        "encoder_zero",
        "ros_zero",
        "zero_offset",
        "mechanical_min",
        "mechanical_max",
        "operating_min",
        "operating_max",
        "timestamp",
    )

    check(
        all(
            reset_record[
                field
            ]
            is None
            for field
            in clear_fields
        ),
        "per-joint reset clears calibration payload",
        failures,
    )

    unchanged = True

    for joint_name in (
        expected_joint_names
    ):
        if (
            joint_name
            ==
            reset_joint_name
        ):
            continue

        unchanged = (
            unchanged
            and
            record_by_name(
                baseline,
                joint_name,
            )
            ==
            record_by_name(
                per_joint,
                joint_name,
            )
        )

    check(
        unchanged,
        "other 22 joint records remain identical",
        failures,
    )

    persistence.validate_database(
        per_joint
    )

    check(
        True,
        "per-joint reset database validates",
        failures,
    )

    # --------------------------------------------------------
    # 2. Invalid reset targets.
    # --------------------------------------------------------

    for invalid_joint in (
        "left_wrist_yaw_joint",
        "right_wrist_yaw_joint",
        "unknown_joint",
    ):
        rejected = False

        try:
            recovery.reset_joint(
                baseline,
                invalid_joint,
            )
        except CalibrationResetRecoveryError:
            rejected = True

        check(
            rejected,
            f"invalid reset target rejected: {invalid_joint}",
            failures,
        )

    # --------------------------------------------------------
    # 3. Full 23-joint reset.
    # --------------------------------------------------------

    full_reset = (
        recovery.reset_all(
            baseline
        )
    )

    check(
        len(
            full_reset[
                "joints"
            ]
        )
        ==
        23,
        "full reset contains exactly 23 command joints",
        failures,
    )

    check(
        all(
            record[
                "calibration_state"
            ]
            ==
            "NOT_MAPPED"
            for record
            in full_reset[
                "joints"
            ]
        ),
        "full reset sets all 23 joints NOT_MAPPED",
        failures,
    )

    check(
        all(
            record[
                "mapping_status"
            ]
            ==
            "UNMAPPED"
            for record
            in full_reset[
                "joints"
            ]
        ),
        "full reset sets all mappings UNMAPPED",
        failures,
    )

    check(
        all(
            record[
                "verification_state"
            ]
            ==
            "NOT_VERIFIED"
            for record
            in full_reset[
                "joints"
            ]
        ),
        "full reset clears all verification states",
        failures,
    )

    check(
        full_reset[
            "hardware_verified"
        ]
        is False,
        "full reset hardware_verified=false",
        failures,
    )

    persistence.validate_database(
        full_reset
    )

    check(
        True,
        "full reset database validates",
        failures,
    )

    # --------------------------------------------------------
    # 4. Failed-session rollback.
    # --------------------------------------------------------

    pre_session = (
        recovery.snapshot(
            baseline
        )
    )

    candidate = (
        recovery.reset_joint(
            baseline,
            "right_knee_joint",
        )
    )

    check(
        canonical_hash(
            persistence,
            candidate,
        )
        !=
        baseline_hash,
        "failed-session candidate differs from baseline",
        failures,
    )

    rolled_back = (
        recovery.rollback_failed_session(
            pre_session
        )
    )

    check(
        canonical_hash(
            persistence,
            rolled_back,
        )
        ==
        baseline_hash,
        "failed-session rollback restores exact baseline SHA-256",
        failures,
    )

    check(
        persistence.canonical_bytes(
            rolled_back
        )
        ==
        persistence.canonical_bytes(
            baseline
        ),
        "failed-session rollback is canonical-byte exact",
        failures,
    )

    # --------------------------------------------------------
    # 5. Create valid backup of calibrated baseline.
    # --------------------------------------------------------

    persistence.save_atomic(
        ACTIVE,
        baseline,
    )

    verified_backup = (
        backup_restore.create_backup(
            "layer09_10_36_verified"
        )
    )

    check(
        verified_backup.is_file(),
        "verified calibration backup created",
        failures,
    )

    check(
        backup_restore._manifest_path(
            verified_backup
        ).is_file(),
        "verified backup manifest created",
        failures,
    )

    # --------------------------------------------------------
    # 6. Valid backup restore + rollback point.
    # --------------------------------------------------------

    persistence.save_atomic(
        ACTIVE,
        full_reset,
    )

    full_reset_hash = (
        canonical_hash(
            persistence,
            full_reset,
        )
    )

    rollback_path = (
        recovery.restore_backup(
            verified_backup,
            create_rollback_point=True,
        )
    )

    check(
        rollback_path
        is not None
        and rollback_path.is_file(),
        "pre-restore rollback point created",
        failures,
    )

    restored = (
        persistence.load(
            ACTIVE
        )
    )

    check(
        canonical_hash(
            persistence,
            restored,
        )
        ==
        baseline_hash,
        "backup restore returns exact VERIFIED baseline",
        failures,
    )

    rolled_to_pre_restore = (
        recovery.rollback_latest()
    )

    check(
        rolled_to_pre_restore.is_file(),
        "rollback_latest returns rollback file",
        failures,
    )

    active_after_rollback = (
        persistence.load(
            ACTIVE
        )
    )

    check(
        canonical_hash(
            persistence,
            active_after_rollback,
        )
        ==
        full_reset_hash,
        "rollback_latest restores pre-restore full-reset database",
        failures,
    )

    # Return active database to verified baseline.
    recovery.restore_backup(
        verified_backup,
        create_rollback_point=False,
    )

    # --------------------------------------------------------
    # 7. Tampered backup rejection.
    # --------------------------------------------------------

    tampered = (
        BACKUPS
        / "calibration_99999999T999999999999Z_tampered.yaml"
    )

    shutil.copy2(
        verified_backup,
        tampered,
    )

    valid_manifest_path = (
        backup_restore._manifest_path(
            verified_backup
        )
    )

    tampered_manifest_path = (
        backup_restore._manifest_path(
            tampered
        )
    )

    manifest = yaml.safe_load(
        valid_manifest_path.read_text(
            encoding="utf-8"
        )
    )

    manifest[
        "backup_file"
    ] = tampered.name

    tampered_manifest_path.write_text(
        yaml.safe_dump(
            manifest,
            sort_keys=False,
        ),
        encoding="utf-8",
    )

    # Change bytes without updating SHA-256.
    with tampered.open(
        "ab"
    ) as handle:
        handle.write(
            b"\n# tampered\n"
        )

    active_before_tampered = (
        ACTIVE.read_bytes()
    )

    tampered_rejected = False

    try:
        recovery.restore_backup(
            tampered,
            create_rollback_point=False,
        )
    except CalibrationBackupRestoreError:
        tampered_rejected = True

    check(
        tampered_rejected,
        "tampered backup rejected",
        failures,
    )

    check(
        ACTIVE.read_bytes()
        ==
        active_before_tampered,
        "tampered backup rejection preserves active database",
        failures,
    )

    # --------------------------------------------------------
    # 8. Corrupt active database recovery.
    #
    # The newest backup is deliberately tampered. Recovery must
    # skip it and use the newest valid backup. No rollback point
    # can be created from an invalid active database.
    # --------------------------------------------------------

    ACTIVE.write_text(
        "schema_version: 1\n"
        "joints: [corrupt\n",
        encoding="utf-8",
    )

    corrupt_load_rejected = False

    try:
        persistence.load(
            ACTIVE
        )
    except Exception:
        corrupt_load_rejected = True

    check(
        corrupt_load_rejected,
        "corrupt active database is rejected before recovery",
        failures,
    )

    recovery_result = (
        recovery.
        recover_corrupt_active_from_latest_backup()
    )

    recovered = (
        persistence.load(
            ACTIVE
        )
    )

    check(
        recovery_result.restored_backup
        ==
        verified_backup,
        "corrupt-active recovery skips tampered newest backup",
        failures,
    )

    check(
        canonical_hash(
            persistence,
            recovered,
        )
        ==
        baseline_hash,
        "corrupt-active recovery restores exact valid baseline",
        failures,
    )

    check(
        recovered[
            "hardware_verified"
        ]
        is False,
        "recovery does not claim hardware verification",
        failures,
    )

    check(
        all(
            record[
                "verification_state"
            ]
            ==
            "VIRTUAL_VERIFIED"
            for record
            in recovered[
                "joints"
            ]
        ),
        "recovered verification remains VIRTUAL_VERIFIED",
        failures,
    )

    # --------------------------------------------------------
    # 9. Source template immutability.
    # --------------------------------------------------------

    after_sources = (
        source_hashes()
    )

    check(
        after_sources
        ==
        before_sources,
        "all source encos_calibration*.yaml templates unchanged",
        failures,
    )

    # --------------------------------------------------------
    # 10. No output outside /tmp qualification root.
    # --------------------------------------------------------

    check(
        str(
            ACTIVE.resolve()
        ).startswith(
            str(
                RUNTIME_ROOT.resolve()
            )
        ),
        "active qualification database confined to /tmp",
        failures,
    )

    check(
        str(
            verified_backup.resolve()
        ).startswith(
            str(
                RUNTIME_ROOT.resolve()
            )
        ),
        "backup qualification files confined to /tmp",
        failures,
    )

    print()
    print(
        "============================================================"
    )

    if failures:
        print(
            " LAYER 09-10.36 RESET / RECOVERY TEST: FAIL"
        )
        print(
            "============================================================"
        )
        print(
            "FAILED_CHECKS="
            +
            ",".join(
                failures
            )
        )
        return 1

    print(
        " LAYER 09-10.36 RESET / RECOVERY TEST: PASS"
    )
    print(
        "============================================================"
    )

    print()
    print(
        "PER_JOINT_RESET                      = PASS"
    )
    print(
        "FULL_DATABASE_RESET                  = PASS"
    )
    print(
        "FAILED_SESSION_ROLLBACK              = PASS"
    )
    print(
        "BACKUP_RESTORATION                   = PASS"
    )
    print(
        "ROLLBACK_POINT_RESTORATION           = PASS"
    )
    print(
        "CORRUPT_ACTIVE_RECOVERY              = PASS"
    )
    print(
        "TAMPERED_BACKUP_REJECTION            = PASS"
    )
    print(
        "SOURCE_DATABASE_MUTATION             = FALSE"
    )
    print(
        "HARDWARE_VERIFICATION_CLAIMED        = FALSE"
    )

    return 0


if __name__ == "__main__":
    raise SystemExit(
        main()
    )
