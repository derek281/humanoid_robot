#!/usr/bin/env python3

from pathlib import Path
import sys

import yaml


EXPECTED_SERVICES = {
    "get_status":
        "/humanoid/calibration/get_status",
    "get_database":
        "/humanoid/calibration/get_database",
    "start_session":
        "/humanoid/calibration/session/start",
    "end_session":
        "/humanoid/calibration/session/end",
    "apply_step":
        "/humanoid/calibration/apply_step",
    "save":
        "/humanoid/calibration/save",
    "backup":
        "/humanoid/calibration/backup",
    "restore":
        "/humanoid/calibration/restore",
    "rollback":
        "/humanoid/calibration/rollback",
    "reset_joint":
        "/humanoid/calibration/reset_joint",
}


def main():
    if len(sys.argv) != 2:
        print(
            "Usage: "
            "validate_calibration_dashboard_api.py "
            "<calibration_dashboard_api.yaml>"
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
        data.get("layer") == "09-10.30",
        "layer identifier correct",
    )

    check(
        data.get("mode") == "software_only",
        "mode = software_only",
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
            "diagnostics_layer"
        ) == "09-10.29",
        "diagnostics dependency = 09-10.29",
    )

    architecture = data.get(
        "architecture",
        {},
    )

    check(
        architecture.get(
            "browser_to_fastapi"
        ) == "HTTP_JSON",
        "browser -> FastAPI transport correct",
    )

    check(
        architecture.get(
            "fastapi_to_ros_bridge"
        )
        ==
        "UNIX_DOMAIN_SOCKET_JSON",
        "FastAPI -> ROS bridge transport correct",
    )

    check(
        architecture.get(
            "ros_bridge_to_runtime"
        )
        ==
        "ROS2_SERVICES_AND_TOPICS",
        "bridge -> runtime transport correct",
    )

    socket_cfg = architecture.get(
        "unix_socket",
        {},
    )

    check(
        socket_cfg.get("path")
        ==
        "/tmp/humanoid_dashboard/calibration_bridge.sock",
        "Unix socket path correct",
    )

    check(
        socket_cfg.get(
            "local_only"
        ) is True,
        "Unix socket local only",
    )

    service_bridge = data.get(
        "ros_service_bridge",
        {},
    )

    check(
        service_bridge.get(
            "service_count"
        ) == 10,
        "ROS service bridge count = 10",
    )

    check(
        service_bridge.get(
            "services"
        ) == EXPECTED_SERVICES,
        "exact 10 calibration ROS service mappings correct",
    )

    observation = data.get(
        "observation_bridge",
        {},
    )

    check(
        len(
            observation.get(
                "streams",
                {},
            )
        ) == 6,
        "exact six observation streams cached",
    )

    fastapi = data.get(
        "fastapi",
        {},
    )

    check(
        fastapi.get(
            "prefix"
        ) == "/api/calibration",
        "FastAPI prefix correct",
    )

    check(
        len(
            fastapi.get(
                "routes",
                [],
            )
        ) == 15,
        "15 dashboard calibration API routes defined",
    )

    route_pairs = {
        tuple(item)
        for item in fastapi.get(
            "routes",
            [],
        )
    }

    check(
        (
            "GET",
            "/api/calibration/runtime/status",
        ) in route_pairs,
        "ROS runtime status route avoids legacy dashboard status collision",
    )

    frontend = data.get(
        "frontend",
        {},
    )

    for key in (
        "direct_ros_access",
        "direct_motor_access",
        "direct_encos_access",
        "direct_jtc_access",
    ):
        check(
            frontend.get(key) is False,
            f"frontend {key}=false",
        )

    bringup = data.get(
        "bringup",
        {},
    )

    check(
        bringup.get(
            "bridge_executable"
        ) ==
        "dashboard_calibration_bridge",
        "bridge executable correct",
    )

    check(
        bringup.get(
            "windevpc_dashboard_launch_integrated"
        ) is True,
        "dashboard launch integrated",
    )

    check(
        bringup.get(
            "windevpc_bringup_launch_integrated"
        ) is True,
        "bringup launch integrated",
    )

    joint = data.get(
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
            "state_joint_count"
        ) == 25,
        "state joint count = 25",
    )

    check(
        joint.get(
            "state_only_joint_calibration_allowed"
        ) is False,
        "state-only wrist calibration prohibited",
    )

    authorization = data.get(
        "authorization_policy",
        {},
    )

    check(
        authorization.get(
            "policy"
        ) == "JOINT_LIMIT_ONLY",
        "authorization remains JOINT_LIMIT_ONLY",
    )

    check(
        authorization.get(
            "dashboard_is_authorization_source"
        ) is False,
        "dashboard is not authorization source",
    )

    check(
        authorization.get(
            "dashboard_can_block_commands"
        ) is False,
        "dashboard cannot block commands",
    )

    check(
        authorization.get(
            "dashboard_can_enable_commands"
        ) is False,
        "dashboard cannot enable commands",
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
        "direct_FollowJointTrajectory_goal",
        "direct_JointTrajectory_publish",
        "direct_motor_command",
        "direct_encos_command",
        "motor_enable_request",
    ):
        check(
            commands.get(key) is False,
            f"{key}=false",
        )

    runtime = data.get(
        "runtime_boundary",
        {},
    )

    check(
        runtime.get(
            "calibration_engine_dispatch_enabled_by_dashboard"
        ) is False,
        "dashboard does not enable calibration-engine dispatch",
    )

    check(
        runtime.get(
            "next_workflow_layer"
        ) == "09-10.31",
        "workflow execution remains Layer 09-10.31",
    )

    next_layer = data.get(
        "next_layer",
        {},
    )

    check(
        next_layer.get("id") ==
        "09-10.31",
        "next layer = 09-10.31",
    )

    print()
    print(
        "============================================================"
    )

    if failures:
        print(
            " LAYER 09-10.30 DASHBOARD CALIBRATION API CONTRACT: FAIL"
        )
        print(
            "============================================================"
        )
        print(
            f"FAILURE_COUNT={len(failures)}"
        )
        return 1

    print(
        " LAYER 09-10.30 DASHBOARD CALIBRATION API CONTRACT: PASS"
    )
    print(
        "============================================================"
    )

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
