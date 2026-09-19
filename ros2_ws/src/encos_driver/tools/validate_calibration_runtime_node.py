#!/usr/bin/env python3

from pathlib import Path
import sys

import yaml


EXPECTED_TOPICS = {
    "/humanoid/calibration/status",
    "/humanoid/calibration/database",
    "/humanoid/calibration/joint_record",
    "/humanoid/calibration/event",
}


EXPECTED_SERVICES = {
    "/humanoid/calibration/get_status",
    "/humanoid/calibration/get_database",
    "/humanoid/calibration/session/start",
    "/humanoid/calibration/session/end",
    "/humanoid/calibration/apply_step",
    "/humanoid/calibration/save",
    "/humanoid/calibration/backup",
    "/humanoid/calibration/restore",
    "/humanoid/calibration/rollback",
    "/humanoid/calibration/reset_joint",
}


def main():
    if len(sys.argv) != 2:
        print(
            "Usage: "
            "validate_calibration_runtime_node.py "
            "<calibration_runtime_node.yaml>"
        )
        return 2

    data = yaml.safe_load(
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
        data.get("schema_version") == 1,
        "schema_version == 1",
    )

    check(
        data.get("layer") == "09-10.27",
        "layer identifier correct",
    )

    check(
        data.get("mode") == "software_only",
        "mode = software_only",
    )

    node = data.get(
        "node",
        {},
    )

    check(
        node.get("name") ==
        "encos_calibration_runtime_node",
        "runtime node name correct",
    )

    check(
        node.get("package") ==
        "encos_calibration_runtime",
        "runtime package correct",
    )

    dependencies = data.get(
        "dependencies",
        {},
    )

    expected_dependencies = {
        "ros_topics_layer": "09-10.19",
        "ros_services_layer": "09-10.20",
        "request_validation_layer": "09-10.21",
        "session_manager_layer": "09-10.22",
        "safety_layer": "09-10.23",
        "bumpless_layer": "09-10.24",
        "trajectory_builder_layer": "09-10.25",
        "jtc_integration_layer": "09-10.26",
    }

    for key, value in expected_dependencies.items():
        check(
            dependencies.get(key) == value,
            f"{key}={value}",
        )

    check(
        set(
            data.get(
                "publishers",
                [],
            )
        ) == EXPECTED_TOPICS,
        "exact four calibration publishers defined",
    )

    check(
        set(
            data.get(
                "service_servers",
                [],
            )
        ) == EXPECTED_SERVICES,
        "exact ten calibration services defined",
    )

    subscriptions = data.get(
        "subscriptions",
        {},
    )

    check(
        subscriptions.get(
            "joint_states",
            {},
        ).get(
            "name"
        ) == "/joint_states",
        "joint-state subscription correct",
    )

    check(
        subscriptions.get(
            "trajectory_gate_status",
            {},
        ).get(
            "name"
        )
        ==
        "/humanoid/safety/position_trajectory_gate_status",
        "trajectory gate status subscription correct",
    )

    runtime = data.get(
        "runtime_state",
        {},
    )

    check(
        runtime.get(
            "command_joint_count"
        ) == 23,
        "command joint count = 23",
    )

    check(
        runtime.get(
            "state_joint_count"
        ) == 25,
        "state joint count = 25",
    )

    check(
        runtime.get(
            "default_joint_limit_ok"
        ) is True,
        "default joint_limit_ok = true",
    )

    bootstrap = runtime.get(
        "bootstrap_database_view",
        {},
    )

    check(
        bootstrap.get(
            "persisted"
        ) is False,
        "bootstrap DB view is not claimed persisted",
    )

    check(
        bootstrap.get(
            "record_count"
        ) == 23,
        "bootstrap DB record count = 23",
    )

    action = data.get(
        "action_client",
        {},
    )

    check(
        action.get(
            "configured"
        ) is True,
        "Layer 09-10.26 action client configured",
    )

    check(
        action.get(
            "action_name"
        )
        ==
        "/humanoid/control/follow_joint_trajectory",
        "action client uses public gated action",
    )

    check(
        action.get(
            "sends_goal_in_this_layer"
        ) is False,
        "runtime sends no action goal in Layer 09-10.27",
    )

    dispatch = data.get(
        "operation_dispatch",
        {},
    )

    check(
        dispatch.get(
            "calibration_record_dispatch_enabled"
        ) is False,
        "CalibrationRecord dispatch intentionally disabled",
    )

    check(
        dispatch.get(
            "deferred_layer"
        ) == "09-10.31",
        "operation dispatch deferred to Layer 09-10.31",
    )

    check(
        dispatch.get(
            "valid_request_response_accepted"
        ) is False,
        "deferred operation never reports accepted=true",
    )

    persistence = data.get(
        "persistence_runtime_bridge",
        {},
    )

    for key in (
        "save_execution_enabled",
        "backup_execution_enabled",
        "restore_execution_enabled",
        "rollback_execution_enabled",
    ):
        check(
            persistence.get(key) is False,
            f"{key}=false",
        )

    check(
        persistence.get(
            "deferred_layer"
        ) == "09-10.31",
        "persistence runtime bridge deferred to Layer 09-10.31",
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

    for key in (
        "estop_used_as_software_authorization",
        "fall_used_as_software_authorization",
        "thermal_used_as_software_authorization",
    ):
        check(
            authorization.get(key) is False,
            f"{key}=false",
        )

    qualification = data.get(
        "qualification",
        {},
    )

    check(
        qualification.get(
            "in_process_ros_graph_test"
        ) is True,
        "in-process ROS graph qualification enabled",
    )

    check(
        qualification.get(
            "live_public_action_goal_sent"
        ) is False,
        "no live public action goal during qualification",
    )

    check(
        qualification.get(
            "live_internal_jtc_goal_sent"
        ) is False,
        "no live internal JTC goal during qualification",
    )

    next_layer = data.get(
        "next_layer",
        {},
    )

    check(
        next_layer.get("id") ==
        "09-10.28",
        "next layer = 09-10.28",
    )

    real = data.get(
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
            " LAYER 09-10.27 CALIBRATION RUNTIME CONTRACT: FAIL"
        )
        print(
            "============================================================"
        )
        print(
            f"FAILURE_COUNT={len(failures)}"
        )
        return 1

    print(
        " LAYER 09-10.27 CALIBRATION RUNTIME CONTRACT: PASS"
    )
    print(
        "============================================================"
    )

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
