#!/usr/bin/env python3

from pathlib import Path
import sys

import yaml


EXPECTED_STATES = {
    "INITIALIZING",
    "HEALTHY",
    "RUNTIME_STATUS_STALE",
    "DATABASE_STALE",
    "RUNTIME_INACTIVE",
    "CONTRACT_MISMATCH",
    "EVENT_SEQUENCE_ERROR",
}


def main():
    if len(sys.argv) != 2:
        print(
            "Usage: "
            "validate_calibration_supervisor_node.py "
            "<calibration_supervisor_node.yaml>"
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
        data.get("layer") == "09-10.28",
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
        "encos_calibration_supervisor",
        "supervisor node name correct",
    )

    check(
        node.get("package") ==
        "encos_calibration_supervisor",
        "supervisor package correct",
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
            "ros_topics_layer"
        ) == "09-10.19",
        "topic dependency = 09-10.19",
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
            "status",
            {},
        ).get("topic") ==
        "/humanoid/calibration/status",
        "status subscription correct",
    )

    check(
        subscriptions.get(
            "database",
            {},
        ).get("topic") ==
        "/humanoid/calibration/database",
        "database subscription correct",
    )

    check(
        subscriptions.get(
            "event",
            {},
        ).get("topic") ==
        "/humanoid/calibration/event",
        "event subscription correct",
    )

    publisher = data.get(
        "publisher",
        {},
    )

    check(
        publisher.get("topic") ==
        "/humanoid/calibration/supervisor_status",
        "supervisor status publisher correct",
    )

    check(
        publisher.get("type") ==
        "std_msgs/msg/String",
        "supervisor status type correct",
    )

    check(
        publisher.get("format") ==
        "json",
        "supervisor status format = json",
    )

    check(
        set(
            data.get(
                "supervision_states",
                [],
            )
        ) == EXPECTED_STATES,
        "exact supervisor state set defined",
    )

    health = data.get(
        "health_requirements",
        {},
    )

    for key in (
        "status_received",
        "database_received",
        "status_fresh",
        "database_fresh",
        "runtime_active",
        "database_joint_order_canonical",
        "state_only_wrists_absent_from_database",
        "event_sequence_monotonic_when_events_seen",
    ):
        check(
            health.get(key) is True,
            f"{key}=true",
        )

    check(
        health.get(
            "status_command_joint_count"
        ) == 23,
        "status joint count = 23",
    )

    check(
        health.get(
            "database_command_joint_count"
        ) == 23,
        "database joint count = 23",
    )

    check(
        health.get(
            "database_record_count"
        ) == 23,
        "database record count = 23",
    )

    event = data.get(
        "event_sequence_policy",
        {},
    )

    check(
        event.get(
            "subsequent_sequence_must_strictly_increase"
        ) is True,
        "event sequence must increase",
    )

    check(
        event.get(
            "gaps_are_not_faults"
        ) is True,
        "event gaps are not faults",
    )

    check(
        event.get(
            "sequence_error_latched_until_supervisor_restart"
        ) is True,
        "event sequence regression is latched",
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
            "supervisor_is_authorization_source"
        ) is False,
        "supervisor is not authorization source",
    )

    check(
        authorization.get(
            "supervisor_can_block_commands"
        ) is False,
        "supervisor cannot block commands",
    )

    check(
        authorization.get(
            "supervisor_can_enable_commands"
        ) is False,
        "supervisor cannot enable commands",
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

    diagnostics = data.get(
        "diagnostics",
        {},
    )

    check(
        diagnostics.get(
            "diagnostic_msgs_published_in_this_layer"
        ) is False,
        "diagnostic_msgs deferred",
    )

    check(
        diagnostics.get(
            "diagnostics_layer"
        ) == "09-10.29",
        "diagnostics layer = 09-10.29",
    )

    qualification = data.get(
        "qualification",
        {},
    )

    check(
        qualification.get(
            "isolated_fake_runtime_publishers"
        ) is True,
        "qualification uses fake runtime publishers",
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
        "09-10.29",
        "next layer = 09-10.29",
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
            " LAYER 09-10.28 CALIBRATION SUPERVISOR CONTRACT: FAIL"
        )
        print(
            "============================================================"
        )
        print(
            f"FAILURE_COUNT={len(failures)}"
        )
        return 1

    print(
        " LAYER 09-10.28 CALIBRATION SUPERVISOR CONTRACT: PASS"
    )
    print(
        "============================================================"
    )

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
