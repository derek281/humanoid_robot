#!/usr/bin/env python3

from pathlib import Path
import sys
import yaml

EXPECTED_OPERATIONS = [
    "MAP",
    "CALIBRATE_DIRECTION",
    "CALIBRATE_ZERO",
    "CAPTURE_MINIMUM_LIMIT",
    "CAPTURE_MAXIMUM_LIMIT",
    "GENERATE_OPERATING_LIMITS",
    "VALIDATE",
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
        data.get("schema_version") == 1,
        "schema_version == 1",
    )

    check(
        data.get("layer") == "09-10.31",
        "layer identifier correct",
    )

    check(
        data.get("mode") == "software_only",
        "mode = software_only",
    )

    scope = data.get(
        "scope",
        {},
    )

    check(
        scope.get(
            "qualification_joint_count"
        ) == 1,
        "qualification joint count = 1",
    )

    check(
        scope.get(
            "runtime_supported_command_joint_count"
        ) == 23,
        "runtime command joint count = 23",
    )

    check(
        scope.get(
            "full_23_joint_sweep_layer"
        ) == "09-10.32",
        "full sweep remains Layer 09-10.32",
    )

    joint = data.get(
        "qualification_joint",
        {},
    )

    check(
        joint.get("joint_name") ==
        "left_knee_joint",
        "qualification joint correct",
    )

    check(
        joint.get("bus_name") ==
        "virtual_can0",
        "qualification bus correct",
    )

    check(
        joint.get("motor_id") == 7,
        "qualification motor ID correct",
    )

    workflow = data.get(
        "workflow",
        {},
    )

    check(
        workflow.get(
            "operation_count"
        ) == 7,
        "operation count = 7",
    )

    check(
        workflow.get(
            "ordered_operations"
        ) == EXPECTED_OPERATIONS,
        "seven operations in canonical order",
    )

    check(
        workflow.get(
            "expected_states",
            {},
        ).get(
            "after_virtual_verification"
        ) == "VERIFIED",
        "final calibration state = VERIFIED",
    )

    verification = data.get(
        "verification",
        {},
    )

    check(
        verification.get(
            "final_validation_state"
        ) == "VALID",
        "final validation state = VALID",
    )

    check(
        verification.get(
            "final_verification_state"
        ) == "VIRTUAL_VERIFIED",
        "final verification state = VIRTUAL_VERIFIED",
    )

    check(
        verification.get(
            "hardware_verified"
        ) is False,
        "hardware_verified=false",
    )

    dispatch = data.get(
        "runtime_dispatch",
        {},
    )

    check(
        dispatch.get(
            "apply_step_execution_enabled"
        ) is True,
        "runtime apply-step dispatch enabled",
    )

    check(
        dispatch.get(
            "valid_operations"
        ) == EXPECTED_OPERATIONS,
        "runtime supports exact seven operations",
    )

    joint_contract = data.get(
        "joint_contract",
        {},
    )

    check(
        joint_contract.get(
            "command_joint_count"
        ) == 23,
        "command_joint_count=23",
    )

    check(
        joint_contract.get(
            "state_joint_count"
        ) == 25,
        "state_joint_count=25",
    )

    check(
        joint_contract.get(
            "state_only_calibration_allowed"
        ) is False,
        "state-only wrists rejected",
    )

    authorization = data.get(
        "authorization_policy",
        {},
    )

    check(
        authorization.get(
            "policy"
        ) == "JOINT_LIMIT_ONLY",
        "authorization = JOINT_LIMIT_ONLY",
    )

    check(
        authorization.get(
            "only_authorization_input"
        ) == ["joint_limit_ok"],
        "only authorization input = joint_limit_ok",
    )

    for field in (
        "estop_used_as_software_authorization",
        "fall_used_as_software_authorization",
        "thermal_used_as_software_authorization",
    ):
        check(
            authorization.get(field) is False,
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
    ):
        check(
            command.get(field) is False,
            f"{field}=false",
        )

    check(
        command.get(
            "public_gated_action_path_preserved"
        ) is True,
        "public gated trajectory path preserved",
    )

    qualification = data.get(
        "qualification",
        {},
    )

    check(
        qualification.get(
            "live_public_action_goal_sent"
        ) is False,
        "no live public action goal",
    )

    check(
        qualification.get(
            "live_internal_jtc_goal_sent"
        ) is False,
        "no live internal JTC goal",
    )

    check(
        data.get(
            "next_layer",
            {},
        ).get("id") ==
        "09-10.32",
        "next layer = 09-10.32",
    )

    print()
    print(
        "============================================================"
    )

    if failures:
        print(
            " LAYER 09-10.31 VIRTUAL JOINT WORKFLOW CONTRACT: FAIL"
        )
        print(
            "============================================================"
        )
        print(
            f"FAILURE_COUNT={len(failures)}"
        )
        return 1

    print(
        " LAYER 09-10.31 VIRTUAL JOINT WORKFLOW CONTRACT: PASS"
    )
    print(
        "============================================================"
    )

    return 0


if __name__ == "__main__":
    raise SystemExit(
        main()
    )
