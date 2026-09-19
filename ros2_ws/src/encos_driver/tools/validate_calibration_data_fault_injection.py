#!/usr/bin/env python3

from pathlib import Path
import sys
import yaml


EXPECTED_RECORD_FAULTS = [
    "UNKNOWN_JOINT",
    "STATE_ONLY_WRIST_RECORD",
    "INVALID_SCHEMA_VERSION",
    "MAPPED_WITHOUT_BUS",
    "MAPPED_WITHOUT_MOTOR_ID",
    "INVALID_DIRECTION_SIGN",
    "NONFINITE_ENCODER_ZERO",
    "NONFINITE_ROS_ZERO",
    "NONFINITE_ZERO_OFFSET",
    "REVERSED_MECHANICAL_LIMITS",
    "OPERATING_MIN_OUTSIDE_MECHANICAL",
    "OPERATING_MAX_OUTSIDE_MECHANICAL",
    "REVERSED_OPERATING_LIMITS",
    "VALIDATED_WITHOUT_VALIDATION_VALID",
    "VERIFIED_WITHOUT_VERIFICATION_STATE",
    "VIRTUAL_VERIFIED_WITHOUT_VERIFIED_STATE",
    "HARDWARE_VERIFIED_IN_VIRTUAL_MODE",
    "MAPPING_STATE_INCONSISTENCY",
]


EXPECTED_DATABASE_FAULTS = [
    "DUPLICATE_JOINT_NAME",
    "MISSING_COMMAND_JOINT",
    "EXTRA_STATE_ONLY_WRIST",
    "DUPLICATE_MOTOR_ADDRESS",
    "MISSING_MAPPED_BUS",
    "MISSING_MAPPED_MOTOR_ID",
    "INVALID_DIRECTION_SIGN",
    "NONFINITE_NUMERIC_VALUE",
    "REVERSED_MECHANICAL_LIMITS",
    "INVALID_SCHEMA_VERSION",
    "INVALID_CALIBRATION_STATE",
    "HARDWARE_VERIFIED_CLAIM",
]


def main():
    if len(sys.argv) != 2:
        return 2

    data = yaml.safe_load(
        Path(
            sys.argv[1]
        ).read_text(
            encoding="utf-8"
        )
    )

    failures = []

    def check(
        condition,
        message,
    ):
        if condition:
            print(
                "PASS:",
                message,
            )
        else:
            print(
                "FAIL:",
                message,
            )
            failures.append(
                message
            )

    check(
        data.get(
            "schema_version"
        ) == 1,
        "schema_version == 1",
    )

    check(
        data.get(
            "layer"
        ) == "09-10.34",
        "layer identifier correct",
    )

    check(
        data.get(
            "mode"
        ) == "software_only",
        "mode=software_only",
    )

    scope = data.get(
        "scope",
        {},
    )

    check(
        scope.get(
            "calibration_data_faults"
        ) is True,
        "calibration-data faults enabled",
    )

    check(
        scope.get(
            "motor_faults"
        ) is False,
        "motor faults excluded",
    )

    check(
        scope.get(
            "can_faults"
        ) is False,
        "CAN faults excluded",
    )

    boundaries = data.get(
        "validation_boundaries",
        {},
    )

    check(
        boundaries.get(
            "in_memory_cpp_records"
        ) is True,
        "C++ in-memory boundary tested",
    )

    check(
        boundaries.get(
            "yaml_database_files"
        ) is True,
        "YAML database boundary tested",
    )

    check(
        boundaries.get(
            "persistence_restart_execution"
        ) is False,
        "restart execution deferred",
    )

    check(
        data.get(
            "record_fault_matrix"
        ) == EXPECTED_RECORD_FAULTS,
        "record fault matrix exact",
    )

    check(
        data.get(
            "database_fault_matrix"
        ) == EXPECTED_DATABASE_FAULTS,
        "database fault matrix exact",
    )

    rejection = data.get(
        "rejection_policy",
        {},
    )

    for field in (
        "reject_invalid_record",
        "reject_invalid_database",
    ):
        check(
            rejection.get(
                field
            ) is True,
            f"{field}=true",
        )

    for field in (
        "mutate_source_record",
        "mutate_source_database",
        "fabricate_replacement_value",
        "auto_clamp_invalid_limits",
        "auto_promote_validation_state",
        "auto_promote_verification_state",
        "auto_claim_hardware_verification",
    ):
        check(
            rejection.get(
                field
            ) is False,
            f"{field}=false",
        )

    joint = data.get(
        "joint_contract",
        {},
    )

    check(
        joint.get(
            "command_joint_count"
        ) == 23,
        "command_joint_count=23",
    )

    check(
        joint.get(
            "state_joint_count"
        ) == 25,
        "state_joint_count=25",
    )

    check(
        joint.get(
            "state_only_records_allowed"
        ) is False,
        "state-only records rejected",
    )

    numeric = data.get(
        "numeric_policy",
        {},
    )

    check(
        numeric.get(
            "finite_numeric_values_required"
        ) is True,
        "finite numeric values required",
    )

    check(
        numeric.get(
            "direction_sign_allowed"
        ) == [-1, 1],
        "direction signs exactly -1/+1",
    )

    verification = data.get(
        "verification_policy",
        {},
    )

    check(
        verification.get(
            "virtual_database_allows_hardware_verified"
        ) is False,
        "virtual database rejects HARDWARE_VERIFIED",
    )

    check(
        verification.get(
            "virtual_verified_is_not_hardware_verified"
        ) is True,
        "VIRTUAL_VERIFIED distinct from HARDWARE_VERIFIED",
    )

    auth = data.get(
        "authorization_policy",
        {},
    )

    check(
        auth.get(
            "policy"
        ) == "JOINT_LIMIT_ONLY",
        "authorization remains JOINT_LIMIT_ONLY",
    )

    check(
        auth.get(
            "only_authorization_input"
        ) == ["joint_limit_ok"],
        "joint_limit_ok remains only authorization input",
    )

    check(
        auth.get(
            "calibration_data_validity_used_as_authorization_input"
        ) is False,
        "data validity is not an authorization input",
    )

    for field in (
        "estop_used_as_software_authorization",
        "fall_used_as_software_authorization",
        "thermal_used_as_software_authorization",
    ):
        check(
            auth.get(
                field
            ) is False,
            f"{field}=false",
        )

    command = data.get(
        "command_policy",
        {},
    )

    for field in (
        "direct_motor_command",
        "direct_encos_command",
        "direct_joint_trajectory_publish",
        "live_public_action_goal_sent",
        "live_internal_jtc_goal_sent",
    ):
        check(
            command.get(
                field
            ) is False,
            f"{field}=false",
        )

    check(
        data.get(
            "persistence_boundary",
            {},
        ).get(
            "restart_qualification_layer"
        ) == "09-10.35",
        "persistence/restart remains Layer 09-10.35",
    )

    check(
        data.get(
            "next_layer",
            {},
        ).get(
            "id"
        ) == "09-10.35",
        "next layer=09-10.35",
    )

    print()
    print(
        "============================================================"
    )

    if failures:
        print(
            " LAYER 09-10.34 CALIBRATION DATA FAULT CONTRACT: FAIL"
        )
        print(
            "============================================================"
        )
        print(
            f"FAILURE_COUNT={len(failures)}"
        )
        return 1

    print(
        " LAYER 09-10.34 CALIBRATION DATA FAULT CONTRACT: PASS"
    )
    print(
        "============================================================"
    )

    return 0


if __name__ == "__main__":
    raise SystemExit(
        main()
    )
