#!/usr/bin/env python3

from pathlib import Path
import sys

import yaml


def main():
    if len(sys.argv) != 2:
        print(
            "Usage: "
            "validate_calibration_persistence_manager.py "
            "<calibration-persistence-manager.yaml>"
        )
        return 2

    config = yaml.safe_load(
        Path(sys.argv[1]).read_text(
            encoding="utf-8"
        )
    )

    failures = []

    def check(condition, message):
        if condition:
            print(f"PASS: {message}")
        else:
            print(f"FAIL: {message}")
            failures.append(message)

    check(
        config.get("schema_version") == 1,
        "schema_version == 1",
    )

    check(
        config.get("layer") == "09-10.17",
        "layer identifier correct",
    )

    check(
        config.get("mode") == "software_only",
        "mode = software_only",
    )

    db = config.get(
        "database_contract",
        {},
    )

    check(
        db.get("format") == "yaml",
        "database format = YAML",
    )

    check(
        db.get("schema_version") == 1,
        "database schema version = 1",
    )

    check(
        db.get("command_joint_count") == 23,
        "command joint count = 23",
    )

    check(
        db.get("canonical_record_field_count") == 17,
        "canonical record field count = 17",
    )

    check(
        db.get(
            "preserve_existing_top_level_metadata"
        ) is True,
        "top-level metadata preserved",
    )

    fields = config.get(
        "canonical_record_fields",
        [],
    )

    expected_fields = {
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
    }

    check(
        len(fields) == 17
        and set(fields) == expected_fields,
        "exact 17 canonical record fields preserved",
    )

    validation = config.get(
        "validation_before_commit",
        {},
    )

    for key in (
        "enabled",
        "reject_invalid_schema",
        "reject_wrong_joint_count",
        "reject_duplicate_joint",
        "reject_state_only_joint",
        "reject_duplicate_mapped_address",
        "reject_invalid_direction",
        "reject_invalid_limits",
        "reject_non_finite_numeric_values",
        "reject_invalid_state_combinations",
    ):
        check(
            validation.get(key) is True,
            f"{key} enabled",
        )

    atomic = config.get(
        "atomic_write",
        {},
    )

    check(
        atomic.get("enabled") is True,
        "atomic write enabled",
    )

    check(
        atomic.get(
            "temporary_file_same_directory"
        ) is True,
        "temporary file uses same directory",
    )

    check(
        atomic.get(
            "flush_before_replace"
        ) is True,
        "flush before replace enabled",
    )

    check(
        atomic.get(
            "fsync_file_before_replace"
        ) is True,
        "file fsync before replace enabled",
    )

    check(
        atomic.get("replace_operation") ==
        "os.replace",
        "atomic replacement uses os.replace",
    )

    check(
        atomic.get(
            "fsync_parent_directory_after_replace"
        ) is True,
        "parent directory fsync enabled",
    )

    check(
        atomic.get(
            "failed_validation_keeps_previous_file"
        ) is True,
        "failed validation preserves previous file",
    )

    integrity = config.get(
        "integrity",
        {},
    )

    check(
        integrity.get(
            "sha256_digest_supported"
        ) is True,
        "SHA-256 integrity supported",
    )

    check(
        integrity.get(
            "load_after_save_verification"
        ) is True,
        "load-after-save verification enabled",
    )

    check(
        integrity.get(
            "round_trip_equality_required"
        ) is True,
        "round-trip equality required",
    )

    backup = config.get(
        "backup_restore",
        {},
    )

    check(
        backup.get(
            "backup_creation_in_this_layer"
        ) is False,
        "backup creation deferred",
    )

    check(
        backup.get(
            "restore_in_this_layer"
        ) is False,
        "restore deferred",
    )

    check(
        backup.get(
            "rollback_in_this_layer"
        ) is False,
        "rollback deferred",
    )

    check(
        backup.get("planned_layer") ==
        "09-10.18",
        "backup/restore/rollback assigned to Layer 09-10.18",
    )

    control = config.get(
        "control_policy",
        {},
    )

    for key in (
        "direct_motor_command",
        "direct_encos_command",
        "motor_enable",
        "send_joint_trajectory",
        "modify_system_interface",
    ):
        check(
            control.get(key) is False,
            f"{key} = false",
        )

    production = config.get(
        "production_policy",
        {},
    )

    check(
        production.get(
            "production_database_modified_by_qualification"
        ) is False,
        "qualification cannot modify production database",
    )

    check(
        production.get(
            "fabricate_unknown_hardware_values"
        ) is False,
        "unknown hardware values are not fabricated",
    )

    check(
        production.get(
            "hardware_verification_claimed"
        ) is False,
        "hardware verification not claimed",
    )

    print()
    print(
        "============================================================"
    )

    if failures:
        print(
            " LAYER 09-10.17 CALIBRATION PERSISTENCE CONTRACT: FAIL"
        )
        print(
            "============================================================"
        )
        print(
            f"FAILURE_COUNT={len(failures)}"
        )
        return 1

    print(
        " LAYER 09-10.17 CALIBRATION PERSISTENCE CONTRACT: PASS"
    )
    print(
        "============================================================"
    )

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
