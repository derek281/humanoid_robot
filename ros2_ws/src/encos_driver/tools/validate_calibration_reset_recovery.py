#!/usr/bin/env python3

from pathlib import Path
import sys

import yaml


def main() -> int:
    if len(sys.argv) != 2:
        print(
            "Usage: "
            "validate_calibration_reset_recovery.py "
            "<calibration_reset_recovery.yaml>"
        )
        return 2

    path = Path(
        sys.argv[1]
    )

    data = yaml.safe_load(
        path.read_text(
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
                f"PASS: {message}"
            )
        else:
            print(
                f"FAIL: {message}"
            )
            failures.append(
                message
            )

    check(
        data.get(
            "schema_version"
        )
        ==
        1,
        "schema_version == 1",
    )

    check(
        data.get(
            "layer"
        )
        ==
        "09-10.36",
        "layer identifier correct",
    )

    check(
        data.get(
            "mode"
        )
        ==
        "software_only",
        "mode = software_only",
    )

    deps = data.get(
        "dependencies",
        {},
    )

    expected_dependencies = {
        "persistence_manager_layer":
            "09-10.17",

        "backup_restore_layer":
            "09-10.18",

        "service_contract_layer":
            "09-10.20",

        "request_validation_layer":
            "09-10.21",

        "session_manager_layer":
            "09-10.22",

        "safety_layer":
            "09-10.23",

        "virtual_joint_workflow_layer":
            "09-10.31",

        "full_virtual_calibration_layer":
            "09-10.32",

        "data_fault_layer":
            "09-10.34",

        "persistence_restart_layer":
            "09-10.35",
    }

    check(
        deps ==
        expected_dependencies,
        "dependency chain 09-10.17..35 correct",
    )

    joint = data.get(
        "joint_contract",
        {},
    )

    check(
        joint.get(
            "command_joint_count"
        )
        ==
        23,
        "command joint count = 23",
    )

    check(
        joint.get(
            "state_joint_count"
        )
        ==
        25,
        "state joint count = 25",
    )

    check(
        set(
            joint.get(
                "state_only_joints",
                [],
            )
        )
        ==
        {
            "left_wrist_yaw_joint",
            "right_wrist_yaw_joint",
        },
        "state-only wrists exact",
    )

    check(
        joint.get(
            "state_only_reset_allowed"
        )
        is False,
        "state-only wrist reset rejected",
    )

    check(
        joint.get(
            "unknown_joint_reset_allowed"
        )
        is False,
        "unknown joint reset rejected",
    )

    reset = data.get(
        "per_joint_reset",
        {},
    )

    check(
        reset.get(
            "explicit_confirmation_required_at_service_boundary"
        )
        is True,
        "explicit reset confirmation required",
    )

    check(
        reset.get(
            "target_calibration_state"
        )
        ==
        "NOT_MAPPED",
        "reset target state = NOT_MAPPED",
    )

    check(
        reset.get(
            "target_mapping_status"
        )
        ==
        "UNMAPPED",
        "reset target mapping = UNMAPPED",
    )

    check(
        reset.get(
            "target_validation_state"
        )
        ==
        "NOT_VALIDATED",
        "reset target validation = NOT_VALIDATED",
    )

    check(
        reset.get(
            "target_verification_state"
        )
        ==
        "NOT_VERIFIED",
        "reset target verification = NOT_VERIFIED",
    )

    check(
        set(
            reset.get(
                "preserve",
                [],
            )
        )
        ==
        {
            "joint_name",
            "schema_version",
        },
        "per-joint reset preserves only identity/schema",
    )

    expected_clear = {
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
    }

    check(
        set(
            reset.get(
                "clear",
                [],
            )
        )
        ==
        expected_clear,
        "per-joint reset clear-set exact",
    )

    check(
        reset.get(
            "non_selected_records_must_remain_identical"
        )
        is True,
        "non-selected records preserved",
    )

    full = data.get(
        "full_database_reset",
        {},
    )

    check(
        full.get(
            "reset_exactly_23_command_joints"
        )
        is True,
        "full reset exactly 23 command joints",
    )

    check(
        full.get(
            "state_only_joints_absent"
        )
        is True,
        "full reset excludes state-only wrists",
    )

    check(
        full.get(
            "hardware_verified_after_reset"
        )
        is False,
        "full reset hardware_verified=false",
    )

    failed = data.get(
        "failed_session_recovery",
        {},
    )

    for key in (
        "pre_session_snapshot_required",
        "candidate_mutation_isolated",
        "failed_candidate_never_committed",
        "rollback_must_be_canonical_exact",
        "rollback_must_restore_sha256_equivalence",
    ):
        check(
            failed.get(
                key
            )
            is True,
            f"{key}=true",
        )

    recovery = data.get(
        "corrupt_active_recovery",
        {},
    )

    check(
        recovery.get(
            "do_not_create_rollback_from_corrupt_active"
        )
        is True,
        "corrupt active does not create rollback point",
    )

    check(
        recovery.get(
            "restore_with_create_rollback_point_false"
        )
        is True,
        "corrupt recovery uses create_rollback_point=false",
    )

    check(
        recovery.get(
            "skip_invalid_or_tampered_backup"
        )
        is True,
        "invalid/tampered backup skipped",
    )

    auth = data.get(
        "authorization_policy",
        {},
    )

    check(
        auth.get(
            "policy"
        )
        ==
        "JOINT_LIMIT_ONLY",
        "authorization = JOINT_LIMIT_ONLY",
    )

    check(
        auth.get(
            "only_authorization_input"
        )
        ==
        [
            "joint_limit_ok"
        ],
        "joint_limit_ok only authorization input",
    )

    for key in (
        "reset_state_used_as_authorization_input",
        "recovery_state_used_as_authorization_input",
        "calibration_data_validity_used_as_authorization_input",
        "estop_used_as_software_authorization",
        "fall_used_as_software_authorization",
        "thermal_used_as_software_authorization",
    ):
        check(
            auth.get(
                key
            )
            is False,
            f"{key}=false",
        )

    control = data.get(
        "control_policy",
        {},
    )

    for key in (
        "direct_motor_command",
        "direct_encos_command",
        "motor_enable",
        "direct_joint_trajectory_publish",
        "live_public_action_goal_sent",
        "live_internal_jtc_goal_sent",
        "modify_ros2_control_system_interface",
    ):
        check(
            control.get(
                key
            )
            is False,
            f"{key}=false",
        )

    hardware = data.get(
        "hardware_policy",
        {},
    )

    check(
        hardware.get(
            "real_hardware_required"
        )
        is False,
        "real hardware not required",
    )

    check(
        hardware.get(
            "hardware_verification_claimed"
        )
        is False,
        "hardware verification not claimed",
    )

    check(
        data.get(
            "next_layer"
        )
        ==
        "09-10.37",
        "next layer = 09-10.37",
    )

    print()
    print(
        "============================================================"
    )

    if failures:
        print(
            " LAYER 09-10.36 RESET / RECOVERY CONTRACT: FAIL"
        )
        print(
            "============================================================"
        )
        return 1

    print(
        " LAYER 09-10.36 RESET / RECOVERY CONTRACT: PASS"
    )
    print(
        "============================================================"
    )

    return 0


if __name__ == "__main__":
    raise SystemExit(
        main()
    )
