#!/usr/bin/env python3

from pathlib import Path
import sys

import yaml


def main():
    if len(sys.argv) != 2:
        print(
            "Usage: "
            "validate_calibration_safety_interlocks.py "
            "<calibration_safety_interlocks.yaml>"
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
        config.get("layer") == "09-10.23",
        "layer identifier correct",
    )

    check(
        config.get("mode") == "software_only",
        "mode = software_only",
    )

    dependencies = config.get(
        "dependencies",
        {},
    )

    check(
        dependencies.get(
            "request_validation_layer"
        ) == "09-10.21",
        "request validation dependency = 09-10.21",
    )

    check(
        dependencies.get(
            "session_manager_layer"
        ) == "09-10.22",
        "session manager dependency = 09-10.22",
    )

    auth = config.get(
        "authorization",
        {},
    )

    check(
        auth.get("policy") ==
        "JOINT_LIMIT_ONLY",
        "authorization policy exactly JOINT_LIMIT_ONLY",
    )

    check(
        auth.get(
            "default_joint_limit_ok"
        ) is True,
        "default joint_limit_ok = true",
    )

    check(
        auth.get(
            "default_command_authorized"
        ) is True,
        "default command_authorized = true",
    )

    check(
        auth.get(
            "default_effective_authorization"
        ) is True,
        "default effective_authorization = true",
    )

    check(
        auth.get(
            "only_authorization_input"
        ) == ["joint_limit_ok"],
        "joint_limit_ok is the only authorization input",
    )

    equations = auth.get(
        "equation",
        {},
    )

    check(
        equations.get(
            "command_authorized"
        ) == "joint_limit_ok",
        "command_authorized = joint_limit_ok",
    )

    check(
        equations.get(
            "effective_authorization"
        ) == "joint_limit_ok",
        "effective_authorization = joint_limit_ok",
    )

    check(
        auth.get(
            "authorized_decision"
        ) == "AUTHORIZED_JOINT_LIMIT_OK",
        "authorized decision string correct",
    )

    check(
        auth.get(
            "rejected_decision"
        ) == "JOINT_LIMIT_NOT_OK",
        "rejected decision string correct",
    )

    latching = auth.get(
        "latching",
        {},
    )

    check(
        latching.get(
            "authorization_fault_latched"
        ) is False,
        "authorization faults do not latch",
    )

    check(
        latching.get(
            "temporary_joint_limit_fault_latched"
        ) is False,
        "temporary joint-limit fault does not latch",
    )

    check(
        latching.get(
            "automatic_recovery_when_joint_limit_ok_returns_true"
        ) is True,
        "authorization auto-recovers",
    )

    excluded = config.get(
        "excluded_from_software_authorization",
        {},
    )

    check(
        excluded.get(
            "estop",
            {},
        ).get(
            "used_to_authorize_or_block"
        ) is False,
        "E-stop excluded from software authorization",
    )

    check(
        excluded.get(
            "fall",
            {},
        ).get(
            "used_to_authorize_or_block"
        ) is False,
        "fall state excluded from software authorization",
    )

    check(
        excluded.get(
            "thermal",
            {},
        ).get(
            "used_to_authorize_or_block"
        ) is False,
        "thermal state excluded from software authorization",
    )

    workflow = config.get(
        "workflow_preconditions",
        {},
    )

    check(
        workflow.get(
            "separate_from_command_authorization"
        ) is True,
        "workflow preconditions separated from authorization",
    )

    check(
        set(
            workflow.get(
                "inputs",
                [],
            )
        )
        ==
        {
            "request_valid",
            "active_matching_session",
            "joint_target_valid",
        },
        "workflow precondition set complete",
    )

    check(
        workflow.get(
            "affects_authorization_policy"
        ) is False,
        "workflow readiness does not redefine authorization policy",
    )

    eligibility = config.get(
        "execution_eligibility",
        {},
    )

    check(
        eligibility.get(
            "equation"
        )
        ==
        "workflow_ready && effective_authorization",
        "execution eligibility equation correct",
    )

    check(
        eligibility.get(
            "authorization_component"
        )
        ==
        "joint_limit_ok_only",
        "eligibility authorization component is joint_limit_ok only",
    )

    joint = config.get(
        "joint_contract",
        {},
    )

    check(
        joint.get(
            "command_joint_count"
        ) == 23,
        "command joint count = 23",
    )

    check(
        joint.get(
            "state_only_target_valid"
        ) is False,
        "state-only wrist target invalid",
    )

    source = config.get(
        "joint_limit_source_contract",
        {},
    )

    check(
        source.get(
            "expected_state_joint_count"
        ) == 25,
        "joint-limit source state-joint count = 25",
    )

    check(
        source.get(
            "expected_command_joint_count"
        ) == 23,
        "joint-limit source command-joint count = 23",
    )

    check(
        source.get(
            "checker_status_value_for_authorization"
        ) == "joint_limit_ok",
        "joint_limit_ok is checker value used for authorization",
    )

    check(
        source.get(
            "missing_or_false_joint_limit_status_authorizes"
        ) is False,
        "missing/false joint-limit status does not authorize",
    )

    handoff = config.get(
        "motion_handoff",
        {},
    )

    expected_layers = {
        "bumpless_command_initialization_layer":
            "09-10.24",

        "selected_joint_trajectory_builder_layer":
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

    mutation = config.get(
        "mutation_policy",
        {},
    )

    for key in (
        "CalibrationRecord_mutation",
        "persistent_database_mutation",
        "session_state_mutation",
        "DriverConfig_mutation",
    ):
        check(
            mutation.get(key) is False,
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
            " LAYER 09-10.23 CALIBRATION SAFETY / INTERLOCK CONTRACT: FAIL"
        )
        print(
            "============================================================"
        )
        print(
            f"FAILURE_COUNT={len(failures)}"
        )
        return 1

    print(
        " LAYER 09-10.23 CALIBRATION SAFETY / INTERLOCK CONTRACT: PASS"
    )
    print(
        "============================================================"
    )

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
