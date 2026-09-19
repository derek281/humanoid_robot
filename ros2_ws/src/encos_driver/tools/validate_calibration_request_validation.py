#!/usr/bin/env python3

from pathlib import Path
import sys

import yaml


def main():
    if len(sys.argv) != 2:
        print(
            "Usage: "
            "validate_calibration_request_validation.py "
            "<calibration_request_validation.yaml>"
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
        config.get("layer") == "09-10.21",
        "layer identifier correct",
    )

    check(
        config.get("mode") == "software_only",
        "mode = software_only",
    )

    session = config.get(
        "session_id_policy",
        {},
    )

    check(
        session.get("min_length") == 1,
        "session ID minimum length = 1",
    )

    check(
        session.get("max_length") == 128,
        "session ID maximum length = 128",
    )

    start = config.get(
        "start_session_policy",
        {},
    )

    check(
        set(
            start.get(
                "allowed_modes",
                [],
            )
        )
        == {"VIRTUAL", "HARDWARE"},
        "session modes exactly VIRTUAL/HARDWARE",
    )

    joint = config.get(
        "joint_policy",
        {},
    )

    check(
        joint.get("command_joint_count") == 23,
        "command joint count = 23",
    )

    check(
        joint.get("name_based") is True,
        "joint validation is name-based",
    )

    check(
        joint.get(
            "state_only_target_allowed"
        ) is False,
        "state-only wrist targets rejected",
    )

    operations = config.get(
        "apply_step_operations",
        {},
    )

    expected_operations = {
        "MAP",
        "CALIBRATE_DIRECTION",
        "CALIBRATE_ZERO",
        "CAPTURE_MINIMUM_LIMIT",
        "CAPTURE_MAXIMUM_LIMIT",
        "GENERATE_OPERATING_LIMITS",
        "VALIDATE",
    }

    check(
        set(operations.keys())
        == expected_operations,
        "exact seven apply-step operations validated",
    )

    direction = operations.get(
        "CALIBRATE_DIRECTION",
        {},
    )

    check(
        direction.get(
            "minimum_sample_count"
        ) == 3,
        "direction minimum sample count = 3",
    )

    check(
        direction.get(
            "equal_sample_count_required"
        ) is True,
        "direction sample arrays require equal length",
    )

    check(
        direction.get(
            "all_samples_finite"
        ) is True,
        "direction samples must be finite",
    )

    margins = operations.get(
        "GENERATE_OPERATING_LIMITS",
        {},
    )

    check(
        margins.get(
            "margins_must_be_finite"
        ) is True,
        "operating margins must be finite",
    )

    check(
        margins.get(
            "margins_must_be_positive"
        ) is True,
        "operating margins must be positive",
    )

    known = config.get(
        "known_flag_policy",
        {},
    )

    check(
        known.get(
            "false_flag_requires_default_payload"
        ) is True,
        "false known flags require default payload",
    )

    label = config.get(
        "backup_label_policy",
        {},
    )

    check(
        label.get("empty_allowed")
        is True,
        "empty backup label allowed",
    )

    check(
        label.get("max_length") == 80,
        "backup label max length = 80",
    )

    restore = config.get(
        "restore_path_policy",
        {},
    )

    for key in (
        "required",
        "absolute_path_required",
        "yaml_extension_required",
        "parent_traversal_rejected",
        "nul_character_rejected",
        "create_rollback_point_required",
    ):
        check(
            restore.get(key) is True,
            f"restore policy {key}=true",
        )

    reset = config.get(
        "reset_policy",
        {},
    )

    check(
        reset.get(
            "explicit_confirmation_required"
        ) is True,
        "reset explicit confirmation required",
    )

    mutation = config.get(
        "mutation_policy",
        {},
    )

    for key in (
        "calibration_record_mutation",
        "persistence_mutation",
        "session_mutation",
        "driver_config_mutation",
    ):
        check(
            mutation.get(key) is False,
            f"{key}=false",
        )

    handoff = config.get(
        "handoff_policy",
        {},
    )

    check(
        handoff.get(
            "request_validation_success_does_not_execute_operation"
        ) is True,
        "validation success does not execute operation",
    )

    expected_layers = {
        "session_manager_layer":
            "09-10.22",

        "safety_layer":
            "09-10.23",

        "bumpless_initialization_layer":
            "09-10.24",

        "trajectory_builder_layer":
            "09-10.25",

        "jtc_integration_layer":
            "09-10.26",

        "runtime_node_layer":
            "09-10.27",
    }

    for key, value in expected_layers.items():
        check(
            handoff.get(key) == value,
            f"{key}={value}",
        )

    auth = config.get(
        "software_authorization_policy",
        {},
    )

    check(
        auth.get("policy") ==
        "JOINT_LIMIT_ONLY",
        "authorization policy remains JOINT_LIMIT_ONLY",
    )

    for key in (
        "estop_used_as_software_authorization",
        "fall_used_as_software_authorization",
        "thermal_used_as_software_authorization",
    ):
        check(
            auth.get(key) is False,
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
        real.get(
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
            " LAYER 09-10.21 REQUEST VALIDATION CONTRACT: FAIL"
        )
        print(
            "============================================================"
        )
        print(
            f"FAILURE_COUNT={len(failures)}"
        )
        return 1

    print(
        " LAYER 09-10.21 REQUEST VALIDATION CONTRACT: PASS"
    )
    print(
        "============================================================"
    )

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
