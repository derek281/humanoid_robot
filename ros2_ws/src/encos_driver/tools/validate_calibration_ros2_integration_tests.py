#!/usr/bin/env python3

from pathlib import Path
import sys
import yaml


def main():
    if len(sys.argv) != 2:
        return 2

    data = yaml.safe_load(
        Path(sys.argv[1]).read_text(
            encoding="utf-8"
        )
    )

    failures = []

    def check(condition, message):
        if condition:
            print("PASS:", message)
        else:
            print("FAIL:", message)
            failures.append(message)

    check(
        data.get("schema_version") == 1,
        "schema_version == 1",
    )

    check(
        data.get("layer") == "09-10.38",
        "layer identifier correct",
    )

    check(
        data.get("mode") == "software_only",
        "mode = software_only",
    )

    deps = data.get(
        "dependencies",
        {},
    )

    check(
        deps.get("unit_test_layer") == "09-10.37",
        "unit-test dependency = 09-10.37",
    )

    runtime = data.get(
        "runtime_contract",
        {},
    )

    check(
        runtime.get("total_calibration_service_count") == 10,
        "runtime service count = 10",
    )

    check(
        runtime.get("command_joint_count") == 23,
        "command joint count = 23",
    )

    check(
        runtime.get("state_joint_count") == 25,
        "state joint count = 25",
    )

    check(
        set(runtime.get("state_only_joints", []))
        ==
        {
            "left_wrist_yaw_joint",
            "right_wrist_yaw_joint",
        },
        "state-only wrists exact",
    )

    workflow = data.get(
        "integration_workflow",
        {},
    )

    check(
        workflow.get("mode") == "VIRTUAL",
        "integration session mode = VIRTUAL",
    )

    check(
        workflow.get("joint_name") == "left_knee_joint",
        "integration joint = left_knee_joint",
    )

    check(
        workflow.get("bus_name") == "virtual_can0",
        "integration bus = virtual_can0",
    )

    check(
        workflow.get("motor_id") == 7,
        "integration motor ID = 7",
    )

    check(
        workflow.get("operations")
        ==
        [
            "MAP",
            "CALIBRATE_DIRECTION",
            "CALIBRATE_ZERO",
            "CAPTURE_MINIMUM_LIMIT",
            "CAPTURE_MAXIMUM_LIMIT",
            "GENERATE_OPERATING_LIMITS",
            "VALIDATE",
        ],
        "seven-operation order exact",
    )

    check(
        workflow.get("final_calibration_state") == "VERIFIED",
        "final calibration state = VERIFIED",
    )

    check(
        workflow.get("final_validation_state") == "VALID",
        "final validation state = VALID",
    )

    check(
        workflow.get("final_verification_state") == "VIRTUAL_VERIFIED",
        "final verification = VIRTUAL_VERIFIED",
    )

    check(
        workflow.get("hardware_verified") is False,
        "hardware_verified=false",
    )

    action = data.get(
        "action_policy",
        {},
    )

    check(
        action.get("public_gated_action")
        ==
        "/humanoid/control/follow_joint_trajectory",
        "public gated action path correct",
    )

    check(
        action.get("action_server_required_for_this_test") is False,
        "live action server not required",
    )

    check(
        action.get("live_public_action_goal_sent") is False,
        "no live public action goal",
    )

    check(
        action.get("live_internal_jtc_goal_sent") is False,
        "no live internal JTC goal",
    )

    auth = data.get(
        "authorization_policy",
        {},
    )

    check(
        auth.get("policy") == "JOINT_LIMIT_ONLY",
        "authorization remains JOINT_LIMIT_ONLY",
    )

    check(
        auth.get("only_authorization_input") == ["joint_limit_ok"],
        "joint_limit_ok only authorization input",
    )

    for key in (
        "supervisor_is_authorization_source",
        "diagnostics_is_authorization_source",
        "dashboard_is_authorization_source",
        "estop_used_as_software_authorization",
        "fall_used_as_software_authorization",
        "thermal_used_as_software_authorization",
    ):
        check(
            auth.get(key) is False,
            f"{key}=false",
        )

    process = data.get(
        "process_policy",
        {},
    )

    check(
        process.get("broad_process_kill") is False,
        "broad process kill prohibited",
    )

    check(
        process.get("pid_specific_cleanup") is True,
        "PID-specific cleanup required",
    )

    check(
        data.get("next_layer") == "09-10.39",
        "next layer = 09-10.39",
    )

    print()
    print("============================================================")

    if failures:
        print(
            " LAYER 09-10.38 ROS 2 INTEGRATION CONTRACT: FAIL"
        )
        print("============================================================")
        return 1

    print(
        " LAYER 09-10.38 ROS 2 INTEGRATION CONTRACT: PASS"
    )
    print("============================================================")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
