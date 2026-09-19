#!/usr/bin/env python3

from pathlib import Path
import sys

import yaml


def main():
    if len(sys.argv) != 2:
        print(
            "Usage: "
            "validate_calibration_backup_restore.py "
            "<calibration-backup-restore.yaml>"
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
        config.get("layer") == "09-10.18",
        "layer identifier correct",
    )

    check(
        config.get("mode") == "software_only",
        "mode = software_only",
    )

    dependency = config.get(
        "persistence_dependency",
        {},
    )

    check(
        dependency.get("layer") == "09-10.17",
        "Layer 09-10.17 persistence dependency declared",
    )

    check(
        dependency.get(
            "atomic_active_database_write_required"
        ) is True,
        "atomic active database write required",
    )

    backup = config.get(
        "backup",
        {},
    )

    for key in (
        "enabled",
        "source_must_validate",
        "versioned_filename",
        "canonical_yaml_snapshot",
        "sha256_manifest",
    ):
        check(
            backup.get(key) is True,
            f"backup {key}=true",
        )

    check(
        set(
            backup.get(
                "manifest_fields",
                [],
            )
        )
        ==
        {
            "schema_version",
            "kind",
            "backup_file",
            "sha256",
            "created_at_utc",
            "source_file",
        },
        "backup manifest field set complete",
    )

    restore = config.get(
        "restore",
        {},
    )

    for key in (
        "enabled",
        "backup_must_exist",
        "manifest_must_exist",
        "checksum_must_match",
        "backup_database_must_validate",
        "create_pre_restore_rollback_point",
        "atomic_replace_active_database",
        "load_after_restore_verify",
        "failed_restore_preserves_active_database",
    ):
        check(
            restore.get(key) is True,
            f"restore {key}=true",
        )

    rollback = config.get(
        "rollback",
        {},
    )

    for key in (
        "enabled",
        "rollback_point_created_before_restore",
        "rollback_point_sha256_manifest",
        "checksum_must_match",
        "database_must_validate",
        "atomic_replace_active_database",
        "failed_rollback_preserves_active_database",
    ):
        check(
            rollback.get(key) is True,
            f"rollback {key}=true",
        )

    check(
        rollback.get("default_selection") ==
        "latest_valid_rollback_point",
        "latest valid rollback point selected by default",
    )

    integrity = config.get(
        "integrity",
        {},
    )

    check(
        integrity.get("algorithm") ==
        "SHA-256",
        "integrity algorithm = SHA-256",
    )

    check(
        integrity.get(
            "checksum_scope"
        ) ==
        "backup_file_bytes",
        "checksum covers backup file bytes",
    )

    for key in (
        "malformed_manifest_rejected",
        "tampered_backup_rejected",
        "missing_backup_rejected",
    ):
        check(
            integrity.get(key) is True,
            f"integrity {key}=true",
        )

    qualification = config.get(
        "qualification",
        {},
    )

    check(
        qualification.get(
            "source_templates_read_only"
        ) is True,
        "source templates read-only",
    )

    check(
        qualification.get(
            "production_template_byte_identity_required"
        ) is True,
        "production template byte identity required",
    )

    check(
        qualification.get(
            "virtual_template_byte_identity_required"
        ) is True,
        "virtual template byte identity required",
    )

    scope = config.get(
        "scope",
        {},
    )

    check(
        scope.get("backup_database_only")
        is True,
        "backup scope limited to calibration database",
    )

    for key in (
        "backup_motor_firmware",
        "backup_can_configuration",
        "backup_dashboard_database",
    ):
        check(
            scope.get(key) is False,
            f"{key}=false",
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
            f"{key}=false",
        )

    real = config.get(
        "real_hardware",
        {},
    )

    check(
        real.get("required") is False,
        "real hardware not required",
    )

    check(
        real.get("hardware_verified") is False,
        "hardware_verified=false",
    )

    check(
        real.get(
            "hardware_verification_claimed"
        ) is False,
        "hardware verification not claimed",
    )

    next_layer = config.get(
        "next_layer",
        {},
    )

    check(
        next_layer.get("id") == "09-10.19",
        "next layer = 09-10.19",
    )

    print()
    print(
        "============================================================"
    )

    if failures:
        print(
            " LAYER 09-10.18 BACKUP / RESTORE CONTRACT: FAIL"
        )
        print(
            "============================================================"
        )
        print(
            f"FAILURE_COUNT={len(failures)}"
        )
        return 1

    print(
        " LAYER 09-10.18 BACKUP / RESTORE CONTRACT: PASS"
    )
    print(
        "============================================================"
    )

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
