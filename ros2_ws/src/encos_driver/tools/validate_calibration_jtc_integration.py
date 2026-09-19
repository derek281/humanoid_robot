#!/usr/bin/env python3

from pathlib import Path
import sys

import yaml


def main():
    if len(sys.argv) != 2:
        print(
            "Usage: "
            "validate_calibration_jtc_integration.py "
            "<calibration_jtc_integration.yaml>"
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
        config.get("layer") == "09-10.26",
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
            "safety_layer"
        ) == "09-10.23",
        "safety dependency = 09-10.23",
    )

    check(
        dependencies.get(
            "bumpless_initialization_layer"
        ) == "09-10.24",
        "bumpless dependency = 09-10.24",
    )

    check(
        dependencies.get(
            "trajectory_builder_layer"
        ) == "09-10.25",
        "trajectory builder dependency = 09-10.25",
    )

    check(
        dependencies.get(
            "software_authorization_policy"
        ) == "JOINT_LIMIT_ONLY",
        "software authorization = JOINT_LIMIT_ONLY",
    )

    route = config.get(
        "command_route",
        {},
    )

    client = route.get(
        "calibration_action_client",
        {},
    )

    check(
        client.get(
            "action_name"
        )
        ==
        "/humanoid/control/follow_joint_trajectory",
        "calibration client targets public gated action",
    )

    check(
        client.get(
            "action_type"
        )
        ==
        "control_msgs/action/FollowJointTrajectory",
        "calibration action type correct",
    )

    gate = route.get(
        "safety_gate",
        {},
    )

    check(
        gate.get(
            "public_action_name"
        )
        ==
        "/humanoid/control/follow_joint_trajectory",
        "safety gate public action matches calibration client",
    )

    check(
        gate.get(
            "authorization_policy"
        ) == "JOINT_LIMIT_ONLY",
        "safety gate authorization = JOINT_LIMIT_ONLY",
    )

    controller = route.get(
        "controller",
        {},
    )

    check(
        controller.get("name") ==
        "position_trajectory_controller",
        "controller name correct",
    )

    check(
        controller.get(
            "internal_action_name"
        )
        ==
        "/position_trajectory_controller/follow_joint_trajectory",
        "internal JTC action name correct",
    )

    check(
        route.get(
            "direct_internal_jtc_bypass_allowed"
        ) is False,
        "direct internal JTC bypass prohibited",
    )

    mapping = config.get(
        "goal_mapping",
        {},
    )

    check(
        mapping.get("source") ==
        "SelectedJointTrajectory",
        "goal source = SelectedJointTrajectory",
    )

    check(
        mapping.get(
            "command_joint_count"
        ) == 23,
        "goal command joint count = 23",
    )

    check(
        mapping.get(
            "trajectory_point_count"
        ) == 2,
        "goal trajectory point count = 2",
    )

    for key in (
        "joint_names_copied",
        "positions_copied",
        "velocities_copied",
        "accelerations_copied",
    ):
        check(
            mapping.get(key) is True,
            f"{key}=true",
        )

    validation = config.get(
        "validation",
        {},
    )

    check(
        validation.get(
            "exact_command_joint_count"
        ) == 23,
        "validation requires exactly 23 joints",
    )

    check(
        validation.get(
            "exact_point_count"
        ) == 2,
        "validation requires exactly two points",
    )

    for key in (
        "selected_trajectory_must_be_accepted",
        "canonical_joint_order_required",
        "state_only_wrist_rejected",
        "finite_positions_required",
        "finite_velocities_required",
        "finite_accelerations_required",
        "point_0_time_zero_required",
        "point_1_time_positive_required",
        "point_times_monotonic",
    ):
        check(
            validation.get(key) is True,
            f"{key}=true",
        )

    action_client = config.get(
        "action_client",
        {},
    )

    for key in (
        "wait_for_server_required",
        "goal_response_timeout_is_failure",
        "rejected_goal_is_failure",
        "result_timeout_is_failure",
        "canceled_result_is_failure",
        "aborted_result_is_failure",
        "action_result_code_success_required",
        "FollowJointTrajectory_error_code_success_required",
    ):
        check(
            action_client.get(key) is True,
            f"{key}=true",
        )

    qualification = config.get(
        "qualification",
        {},
    )

    check(
        qualification.get(
            "live_controller_goal_sent"
        ) is False,
        "qualification sends no live controller goal",
    )

    check(
        qualification.get(
            "live_public_gate_goal_sent"
        ) is False,
        "qualification sends no live public-gate goal",
    )

    check(
        qualification.get(
            "fake_action_server_used"
        ) is True,
        "qualification uses fake action server",
    )

    check(
        qualification.get(
            "fake_action_name"
        )
        ==
        "/layer09_10_26_test/follow_joint_trajectory",
        "fake action name isolated",
    )

    transport = config.get(
        "transport_policy",
        {},
    )

    check(
        transport.get(
            "calibration_uses_action_transport"
        ) is True,
        "calibration uses action transport",
    )

    check(
        transport.get(
            "direct_joint_trajectory_topic_publish"
        ) is False,
        "direct JointTrajectory topic publishing prohibited",
    )

    for key in (
        "direct_motor_command",
        "direct_encos_command",
        "motor_enable_request",
    ):
        check(
            transport.get(key) is False,
            f"{key}=false",
        )

    authorization = config.get(
        "authorization_policy",
        {},
    )

    check(
        authorization.get("policy") ==
        "JOINT_LIMIT_ONLY",
        "authorization policy remains JOINT_LIMIT_ONLY",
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

    handoff = config.get(
        "runtime_handoff",
        {},
    )

    check(
        handoff.get(
            "runtime_node_layer"
        ) == "09-10.27",
        "runtime node layer = 09-10.27",
    )

    check(
        handoff.get(
            "action_client_reused_by_runtime_node"
        ) is True,
        "runtime node reuses action client",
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
        "SystemInterface_mutation",
    ):
        check(
            mutation.get(key) is False,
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
            " LAYER 09-10.26 CALIBRATION JTC INTEGRATION CONTRACT: FAIL"
        )
        print(
            "============================================================"
        )
        print(
            f"FAILURE_COUNT={len(failures)}"
        )
        return 1

    print(
        " LAYER 09-10.26 CALIBRATION JTC INTEGRATION CONTRACT: PASS"
    )
    print(
        "============================================================"
    )

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
