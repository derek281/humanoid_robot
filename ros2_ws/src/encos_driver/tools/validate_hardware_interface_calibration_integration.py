#!/usr/bin/env python3

from pathlib import Path
import sys
import yaml


def main():
    if len(sys.argv) != 2:
        print(
            "Usage: "
            "validate_hardware_interface_calibration_integration.py "
            "<hardware-interface-calibration-integration.yaml>"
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
        config.get("layer") == "09-10.16",
        "layer identifier correct",
    )

    check(
        config.get("mode") == "software_only",
        "mode = software_only",
    )

    architecture = config.get(
        "architecture",
        {},
    )

    check(
        architecture.get("transform_owner") ==
        "DriverCore",
        "DriverCore remains transform owner",
    )

    check(
        architecture.get(
            "double_transform_allowed"
        ) is False,
        "double transform prohibited",
    )

    read_role = (
        architecture.get(
            "system_interface_role",
            {}
        ).get(
            "read",
            {}
        )
    )

    write_role = (
        architecture.get(
            "system_interface_role",
            {}
        ).get(
            "write",
            {}
        )
    )

    check(
        read_role.get(
            "additional_direction_transform"
        ) is False,
        "SystemInterface read adds no second direction transform",
    )

    check(
        read_role.get(
            "additional_zero_transform"
        ) is False,
        "SystemInterface read adds no second zero transform",
    )

    check(
        write_role.get(
            "additional_direction_transform"
        ) is False,
        "SystemInterface write adds no second direction transform",
    )

    check(
        write_role.get(
            "additional_zero_transform"
        ) is False,
        "SystemInterface write adds no second zero transform",
    )

    existing = architecture.get(
        "driver_core_existing_transform",
        {},
    )

    check(
        existing.get(
            "feedback",
            {}
        ).get(
            "equation"
        ) ==
        "q_ros = direction * q_motor + position_offset_rad",
        "existing DriverCore feedback transform correct",
    )

    check(
        existing.get(
            "command",
            {}
        ).get(
            "equation"
        ) ==
        "q_motor = direction * (q_ros - position_offset_rad)",
        "existing DriverCore command transform correct",
    )

    mapping = config.get(
        "calibration_to_driver_config",
        {},
    ).get(
        "mapping",
        {},
    )

    check(
        mapping.get("direction_sign") ==
        "direction",
        "direction_sign maps to JointConfig.direction",
    )

    check(
        mapping.get("zero_offset") ==
        "position_offset_rad",
        "zero_offset maps to JointConfig.position_offset_rad",
    )

    check(
        mapping.get("operating_min") ==
        "position_min_rad",
        "operating_min maps to JointConfig.position_min_rad",
    )

    check(
        mapping.get("operating_max") ==
        "position_max_rad",
        "operating_max maps to JointConfig.position_max_rad",
    )

    requirements = config.get(
        "record_requirements",
        {},
    )

    check(
        requirements.get("mapping_status") ==
        "MAPPED",
        "record mapping_status=MAPPED required",
    )

    check(
        set(
            requirements.get(
                "accepted_calibration_states",
                [],
            )
        ) ==
        {"VALIDATED", "VERIFIED"},
        "VALIDATED/VERIFIED runtime records accepted",
    )

    check(
        requirements.get("validation_state") ==
        "VALID",
        "validation_state=VALID required",
    )

    check(
        set(
            requirements.get(
                "direction_sign",
                {},
            ).get(
                "allowed",
                [],
            )
        ) == {-1, 1},
        "direction_sign exactly {-1,+1}",
    )

    identity = config.get(
        "identity_policy",
        {},
    )

    check(
        identity.get("mapping_key") ==
        "joint_name",
        "name-based integration required",
    )

    check(
        identity.get(
            "require_exact_joint_name_match"
        ) is True,
        "exact joint-name match required",
    )

    check(
        identity.get("require_bus_match")
        is True,
        "bus identity match required",
    )

    check(
        identity.get("require_motor_id_match")
        is True,
        "motor ID identity match required",
    )

    check(
        identity.get(
            "expected_command_joint_count"
        ) == 23,
        "command joint count = 23",
    )

    check(
        identity.get(
            "state_only_integration_allowed"
        ) is False,
        "state-only wrist integration prohibited",
    )

    batch = config.get(
        "batch_policy",
        {},
    )

    check(
        batch.get("atomic_apply")
        is True,
        "23-joint application is atomic",
    )

    check(
        batch.get(
            "partial_apply_on_failure"
        ) is False,
        "partial apply on failure prohibited",
    )

    check(
        batch.get("exact_record_count")
        == 23,
        "exact record count = 23",
    )

    hardware = config.get(
        "hardware_policy",
        {},
    )

    check(
        hardware.get(
            "software_only_default_require_hardware_verified"
        ) is False,
        "software-only tests do not require hardware verification",
    )

    check(
        hardware.get(
            "hardware_mode_can_require_hardware_verified"
        ) is True,
        "hardware policy can require HARDWARE_VERIFIED",
    )

    check(
        hardware.get(
            "no_hardware_verification_claim_in_this_layer"
        ) is True,
        "no hardware verification claim",
    )

    persistence = config.get(
        "persistence",
        {},
    )

    check(
        persistence.get(
            "load_records_in_this_layer"
        ) is False,
        "persistent record loading deferred",
    )

    check(
        persistence.get("planned_layer") ==
        "09-10.17",
        "persistent loading assigned to Layer 09-10.17",
    )

    mutation = config.get(
        "mutation_policy",
        {},
    )

    check(
        mutation.get(
            "calibration_record_mutation"
        ) is False,
        "CalibrationRecord mutation prohibited",
    )

    check(
        mutation.get(
            "driver_config_mutation_on_success"
        ) is True,
        "DriverConfig updated on successful integration",
    )

    check(
        mutation.get(
            "driver_config_mutation_on_failure"
        ) is False,
        "DriverConfig unchanged on failed integration",
    )

    control = config.get(
        "control_policy",
        {},
    )

    for key in [
        "direct_motor_command",
        "direct_encos_command",
        "send_joint_trajectory",
        "enable_motor",
        "modify_system_interface_read_write_transform",
    ]:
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
            "production_database_modified"
        ) is False,
        "production database not modified",
    )

    check(
        production.get(
            "unknown_production_values_preserved"
        ) is True,
        "unknown production values preserved",
    )

    real = config.get(
        "real_hardware",
        {},
    )

    check(
        real.get("required")
        is False,
        "real hardware not required",
    )

    check(
        real.get("hardware_verified")
        is False,
        "hardware_verified = false",
    )

    print()
    print(
        "============================================================"
    )

    if failures:
        print(
            " LAYER 09-10.16 HARDWARE INTERFACE CALIBRATION INTEGRATION CONTRACT: FAIL"
        )
        print(
            "============================================================"
        )
        print(
            f"FAILURE_COUNT={len(failures)}"
        )
        return 1

    print(
        " LAYER 09-10.16 HARDWARE INTERFACE CALIBRATION INTEGRATION CONTRACT: PASS"
    )
    print(
        "============================================================"
    )

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
