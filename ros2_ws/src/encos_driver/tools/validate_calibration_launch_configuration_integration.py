#!/usr/bin/env python3

from __future__ import annotations

from pathlib import Path
import re
import sys
import xml.etree.ElementTree as ET

import yaml


def check(condition: bool, message: str, failures: list[str]) -> None:
    if condition:
        print("PASS:", message)
    else:
        print("FAIL:", message)
        failures.append(message)


def main() -> int:
    if len(sys.argv) != 6:
        print(
            "usage: validate_calibration_launch_configuration_integration.py "
            "<contract> <top_launch> <common_launch> <bringup_package_xml> "
            "<runtime_cpp>"
        )
        return 2

    contract_path = Path(sys.argv[1])
    top_path = Path(sys.argv[2])
    common_path = Path(sys.argv[3])
    package_path = Path(sys.argv[4])
    runtime_cpp_path = Path(sys.argv[5])

    contract = yaml.safe_load(
        contract_path.read_text(encoding="utf-8")
    )

    top = top_path.read_text(encoding="utf-8")
    common = common_path.read_text(encoding="utf-8")
    runtime_cpp = runtime_cpp_path.read_text(encoding="utf-8")

    root = ET.parse(package_path).getroot()

    exec_depends = [
        (node.text or "").strip()
        for node in root.findall("exec_depend")
    ]

    failures: list[str] = []

    check(
        contract["schema_version"] == 1,
        "schema_version == 1",
        failures,
    )

    check(
        contract["layer"] == "09-10.39",
        "layer identifier correct",
        failures,
    )

    check(
        contract["ownership"]["compute"] == "NanoPC T6",
        "NanoPC T6 is calibration infrastructure owner",
        failures,
    )

    check(
        contract["ownership"]["persistent"] is True,
        "calibration infrastructure is persistent",
        failures,
    )

    check(
        contract["ownership"]["single_instance_required"] is True,
        "single-instance ownership required",
        failures,
    )

    for mode in ("mujoco", "actual"):
        check(
            contract["supported_modes"][mode][
                "calibration_infrastructure_enabled"
            ] is True,
            f"calibration enabled in {mode} mode",
            failures,
        )

    nodes = contract["persistent_nodes"]

    check(
        len(nodes) == 3,
        "exactly three persistent calibration nodes defined",
        failures,
    )

    expected = {
        (
            "encos_calibration_runtime",
            "encos_calibration_runtime_node",
            "/encos_calibration_runtime_node",
        ),
        (
            "encos_calibration_supervisor",
            "encos_calibration_supervisor_node",
            "/encos_calibration_supervisor",
        ),
        (
            "encos_calibration_diagnostics",
            "encos_calibration_diagnostics_node",
            "/encos_calibration_diagnostics",
        ),
    }

    actual = {
        (
            item["package"],
            item["executable"],
            item["node_name"],
        )
        for item in nodes
    }

    check(
        actual == expected,
        "persistent node identity set exact",
        failures,
    )

    for item in nodes:
        check(
            item["respawn"] is True,
            f'{item["node_name"]} respawn=true',
            failures,
        )

        check(
            float(item["respawn_delay_sec"]) == 2.0,
            f'{item["node_name"]} respawn delay = 2.0 sec',
            failures,
        )

    # Existing NanoPC common launch must contain each node exactly once.
    launch_tokens = {
        "runtime package":
            'package="encos_calibration_runtime"',
        "runtime executable":
            'executable="encos_calibration_runtime_node"',
        "runtime name":
            'name="encos_calibration_runtime_node"',
        "supervisor package":
            'package="encos_calibration_supervisor"',
        "supervisor executable":
            'executable="encos_calibration_supervisor_node"',
        "supervisor name":
            'name="encos_calibration_supervisor"',
        "diagnostics package":
            'package="encos_calibration_diagnostics"',
        "diagnostics executable":
            'executable="encos_calibration_diagnostics_node"',
        "diagnostics name":
            'name="encos_calibration_diagnostics"',
    }

    for label, token in launch_tokens.items():
        check(
            common.count(token) == 1,
            f"{label} occurs exactly once in common launch",
            failures,
        )

    check(
        common.count("calibration_infrastructure_group = GroupAction(") == 1,
        "one calibration infrastructure group defined",
        failures,
    )

    check(
        common.count("calibration_infrastructure_group,") == 1,
        "calibration infrastructure group returned exactly once",
        failures,
    )

    # Calibration infrastructure is unconditional.
    marker = common.find(
        "NANOPC_T6_CALIBRATION_INFRASTRUCTURE"
    )

    return_pos = common.find(
        "return LaunchDescription(",
        marker,
    )

    calibration_block = (
        common[marker:return_pos]
        if marker >= 0 and return_pos > marker
        else ""
    )

    check(
        bool(calibration_block),
        "calibration infrastructure block located",
        failures,
    )

    check(
        "condition=" not in calibration_block,
        "calibration infrastructure has no mode condition",
        failures,
    )

    respawn_true_code_lines = re.findall(
        r'(?m)^[ \t]*respawn\s*=\s*True\s*,?[ \t]*$',
        calibration_block,
    )

    check(
        len(respawn_true_code_lines) == 3,
        "all three launch nodes have respawn=True",
        failures,
    )

    check(
        calibration_block.count("respawn_delay=2.0") == 3,
        "all three launch nodes use 2.0 sec respawn delay",
        failures,
    )

    # Top-level launch must route to common bringup, not duplicate nodes.
    check(
        "nanopc_t6_common.launch.py" in top,
        "top-level NanoPC launch includes common launch",
        failures,
    )

    for token in (
        'package="encos_calibration_runtime"',
        'package="encos_calibration_supervisor"',
        'package="encos_calibration_diagnostics"',
    ):
        check(
            token not in top,
            f"top-level launch does not duplicate {token}",
            failures,
        )

    # Bringup package dependencies.
    for dep in (
        "encos_calibration_runtime",
        "encos_calibration_supervisor",
        "encos_calibration_diagnostics",
    ):
        check(
            dep in exec_depends,
            f"humanoid_bringup exec_depend: {dep}",
            failures,
        )

    # Contract YAML interpretation: these are layer contracts, not
    # ordinary ROS parameter files.
    contract_files = contract["contract_files"]

    check(
        contract_files["interpretation"] == "layer_contract",
        "calibration YAML interpretation = layer_contract",
        failures,
    )

    check(
        contract_files["pass_directly_as_ros_parameters"] is False,
        "layer contracts are not passed directly as ROS parameters",
        failures,
    )

    check(
        "parameters=[" not in calibration_block,
        "calibration launch does not misuse contract YAML as ros__parameters",
        failures,
    )

    # Heartbeat must be present after 09-10.38.
    heartbeat = contract["database_heartbeat"]

    check(
        heartbeat["required"] is True,
        "database heartbeat required",
        failures,
    )

    check(
        int(heartbeat["expected_period_ms"]) == 500,
        "database heartbeat period = 500 ms",
        failures,
    )

    heartbeat_markers = (
        "LAYER_09_10_38_DATABASE_HEARTBEAT_FIX2",
        "LAYER_09_10_38_DATABASE_HEARTBEAT",
        "database_heartbeat_timer_",
    )

    check(
        any(marker in runtime_cpp for marker in heartbeat_markers),
        "runtime database heartbeat implementation present",
        failures,
    )

    # Joint contract.
    joint = contract["joint_contract"]

    check(
        joint["state_joint_count"] == 25,
        "state joint count = 25",
        failures,
    )

    check(
        joint["command_joint_count"] == 23,
        "command joint count = 23",
        failures,
    )

    check(
        joint["state_only_joints"]
        ==
        [
            "left_wrist_yaw_joint",
            "right_wrist_yaw_joint",
        ],
        "two wrist-yaw joints remain state-only",
        failures,
    )

    # Command path and authorization.
    command = contract["command_path"]

    check(
        command["public_action"]
        ==
        "/humanoid/control/follow_joint_trajectory",
        "public trajectory action correct",
        failures,
    )

    check(
        command["public_action_server_node"]
        ==
        "/position_trajectory_safety_gate_node",
        "public action server is safety gate",
        failures,
    )

    check(
        command["internal_jtc_action"]
        ==
        "/position_trajectory_controller/follow_joint_trajectory",
        "internal JTC action correct",
        failures,
    )

    for key in (
        "direct_internal_jtc_goal_allowed",
        "direct_joint_trajectory_publish_allowed",
        "direct_motor_command_allowed",
        "direct_encos_command_allowed",
    ):
        check(
            command[key] is False,
            f"{key}=false",
            failures,
        )

    auth = contract["authorization"]

    check(
        auth["policy"] == "JOINT_LIMIT_ONLY",
        "authorization policy = JOINT_LIMIT_ONLY",
        failures,
    )

    check(
        auth["only_authorization_input"] == ["joint_limit_ok"],
        "joint_limit_ok is only authorization input",
        failures,
    )

    for key in (
        "calibration_runtime_is_authorization_source",
        "calibration_supervisor_is_authorization_source",
        "calibration_diagnostics_is_authorization_source",
        "estop_used_as_software_authorization",
        "fall_used_as_software_authorization",
        "thermal_used_as_software_authorization",
    ):
        check(
            auth[key] is False,
            f"{key}=false",
            failures,
        )

    live = contract["live_qualification"]

    check(
        live["read_only"] is True,
        "live qualification is read-only",
        failures,
    )

    for key in (
        "starts_nanopc_bringup",
        "stops_nanopc_bringup",
        "starts_calibration_nodes",
        "stops_calibration_nodes",
        "mutates_calibration_database",
        "sends_action_goal",
    ):
        check(
            live[key] is False,
            f"live qualification {key}=false",
            failures,
        )

    check(
        contract["next_layer"] == "09-10.40",
        "next layer = 09-10.40",
        failures,
    )

    check(
        contract["real_hardware_required"] is False,
        "real hardware not required",
        failures,
    )

    check(
        contract["hardware_verification_claimed"] is False,
        "hardware verification not claimed",
        failures,
    )

    print()
    print("============================================================")

    if failures:
        print(
            " LAYER 09-10.39 LAUNCH/CONFIG CONTRACT: FAIL"
        )
        print("============================================================")
        print("FAILURE_COUNT=", len(failures))
        return 1

    print(
        " LAYER 09-10.39 LAUNCH/CONFIG CONTRACT: PASS"
    )
    print("============================================================")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
