#!/usr/bin/env python3

from pathlib import Path
import sys

import yaml


EXPECTED_ENTRIES = {
    "Layer 09-10 / Calibration / Summary",
    "Layer 09-10 / Calibration / Supervisor",
    "Layer 09-10 / Calibration / Runtime",
    "Layer 09-10 / Calibration / Database",
    "Layer 09-10 / Calibration / Authorization Policy",
}


EXPECTED_LEVELS = {
    "OK": 0,
    "WARN": 1,
    "ERROR": 2,
    "STALE": 3,
}


EXPECTED_STATE_MAPPING = {
    "HEALTHY": "OK",
    "INITIALIZING": "WARN",
    "RUNTIME_STATUS_STALE": "STALE",
    "DATABASE_STALE": "STALE",
    "RUNTIME_INACTIVE": "ERROR",
    "CONTRACT_MISMATCH": "ERROR",
    "EVENT_SEQUENCE_ERROR": "ERROR",
    "UNKNOWN": "ERROR",
}


def main():
    if len(sys.argv) != 2:
        print(
            "Usage: "
            "validate_calibration_diagnostics.py "
            "<calibration_diagnostics.yaml>"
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
        data.get("layer") == "09-10.29",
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
        "encos_calibration_diagnostics",
        "diagnostics node name correct",
    )

    check(
        node.get("package") ==
        "encos_calibration_diagnostics",
        "diagnostics package correct",
    )

    dependencies = data.get(
        "dependencies",
        {},
    )

    check(
        dependencies.get(
            "runtime_layer"
        ) == "09-10.27",
        "runtime dependency = 09-10.27",
    )

    check(
        dependencies.get(
            "supervisor_layer"
        ) == "09-10.28",
        "supervisor dependency = 09-10.28",
    )

    check(
        dependencies.get(
            "safety_layer"
        ) == "09-10.23",
        "safety dependency = 09-10.23",
    )

    subscriptions = data.get(
        "subscriptions",
        {},
    )

    check(
        subscriptions.get(
            "supervisor_status",
            {},
        ).get("topic") ==
        "/humanoid/calibration/supervisor_status",
        "supervisor-status subscription correct",
    )

    check(
        subscriptions.get(
            "calibration_status",
            {},
        ).get("topic") ==
        "/humanoid/calibration/status",
        "runtime-status subscription correct",
    )

    check(
        subscriptions.get(
            "calibration_database",
            {},
        ).get("topic") ==
        "/humanoid/calibration/database",
        "database subscription correct",
    )

    publisher = data.get(
        "publisher",
        {},
    )

    check(
        publisher.get("topic") ==
        "/diagnostics",
        "diagnostics topic correct",
    )

    check(
        publisher.get("type") ==
        "diagnostic_msgs/msg/DiagnosticArray",
        "diagnostics message type correct",
    )

    entries = {
        item.get("name")
        for item in data.get(
            "diagnostic_entries",
            [],
        )
    }

    check(
        entries == EXPECTED_ENTRIES,
        "exact five diagnostic entries defined",
    )

    check(
        data.get(
            "diagnostic_levels"
        ) == EXPECTED_LEVELS,
        "ROS diagnostic level mapping correct",
    )

    check(
        data.get(
            "supervisor_state_mapping"
        ) == EXPECTED_STATE_MAPPING,
        "supervisor-state severity mapping correct",
    )

    runtime = data.get(
        "runtime_checks",
        {},
    )

    check(
        runtime.get(
            "runtime_active_required"
        ) is True,
        "runtime_active required",
    )

    check(
        runtime.get(
            "command_joint_count"
        ) == 23,
        "runtime command joint count = 23",
    )

    check(
        runtime.get(
            "hardware_verified_required"
        ) is False,
        "hardware_verified not required for software diagnostics",
    )

    database = data.get(
        "database_checks",
        {},
    )

    check(
        database.get(
            "command_joint_count"
        ) == 23,
        "database command joint count = 23",
    )

    check(
        database.get(
            "record_count"
        ) == 23,
        "database record count = 23",
    )

    check(
        database.get(
            "canonical_joint_order_required"
        ) is True,
        "canonical database joint order required",
    )

    check(
        database.get(
            "state_only_wrists_absent"
        ) is True,
        "state-only wrists excluded",
    )

    summary = data.get(
        "summary_policy",
        {},
    )

    check(
        summary.get(
            "aggregate_worst_level"
        ) is True,
        "summary aggregates worst diagnostic level",
    )

    authorization = data.get(
        "authorization_policy",
        {},
    )

    check(
        authorization.get("policy") ==
        "JOINT_LIMIT_ONLY",
        "authorization remains JOINT_LIMIT_ONLY",
    )

    check(
        authorization.get(
            "diagnostics_is_authorization_source"
        ) is False,
        "diagnostics is not authorization source",
    )

    check(
        authorization.get(
            "diagnostics_can_block_commands"
        ) is False,
        "diagnostics cannot block commands",
    )

    check(
        authorization.get(
            "diagnostics_can_enable_commands"
        ) is False,
        "diagnostics cannot enable commands",
    )

    check(
        authorization.get(
            "only_authorization_input_remains"
        ) == ["joint_limit_ok"],
        "joint_limit_ok remains only authorization input",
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

    commands = data.get(
        "command_policy",
        {},
    )

    for key in (
        "FollowJointTrajectory_goal_sent",
        "direct_joint_trajectory_publish",
        "direct_motor_command",
        "direct_encos_command",
        "motor_enable_request",
    ):
        check(
            commands.get(key) is False,
            f"{key}=false",
        )

    mutation = data.get(
        "mutation_policy",
        {},
    )

    for key in (
        "CalibrationRecord_mutation",
        "persistent_database_mutation",
        "runtime_session_mutation",
        "DriverConfig_mutation",
        "SystemInterface_mutation",
    ):
        check(
            mutation.get(key) is False,
            f"{key}=false",
        )

    qualification = data.get(
        "qualification",
        {},
    )

    check(
        qualification.get(
            "isolated_fake_input_publishers"
        ) is True,
        "qualification uses isolated fake inputs",
    )

    check(
        qualification.get(
            "live_runtime_required"
        ) is False,
        "live runtime not required",
    )

    check(
        qualification.get(
            "live_controller_required"
        ) is False,
        "live controller not required",
    )

    next_layer = data.get(
        "next_layer",
        {},
    )

    check(
        next_layer.get("id") ==
        "09-10.30",
        "next layer = 09-10.30",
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
            " LAYER 09-10.29 CALIBRATION DIAGNOSTICS CONTRACT: FAIL"
        )
        print(
            "============================================================"
        )
        print(
            f"FAILURE_COUNT={len(failures)}"
        )
        return 1

    print(
        " LAYER 09-10.29 CALIBRATION DIAGNOSTICS CONTRACT: PASS"
    )
    print(
        "============================================================"
    )

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
