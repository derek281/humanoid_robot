#!/usr/bin/env python3

"""Perform the final Layer 03-02 robot-state and TF acceptance audit.

The tool does not publish state and does not command the robot. It observes
the production runtime, invokes the accepted live validator, and creates an
acceptance marker only when every mandatory check passes.
"""

from __future__ import annotations

import datetime as dt
import json
import subprocess
from pathlib import Path
from typing import Sequence


WORKSPACE = Path(
    "/home/member1/robot_project/humanoid_robot/ros2_ws"
)

CONTRACT = (
    WORKSPACE
    / "install"
    / "humanoid_description"
    / "share"
    / "humanoid_description"
    / "config"
    / "asimov_urdf_joint_frame_contract.json"
)

EVIDENCE_DIRECTORY = (
    WORKSPACE
    / "src"
    / "humanoid_state_processing"
    / "evidence"
    / "layer_03_02"
)

REPORT_PATH = (
    EVIDENCE_DIRECTORY
    / "layer_03_02_tf_closure_report.json"
)

FAILED_REPORT_PATH = (
    EVIDENCE_DIRECTORY
    / "layer_03_02_tf_closure_failed.json"
)

MARKER_PATH = (
    EVIDENCE_DIRECTORY
    / "LAYER_03_02_TF_ACCEPTED"
)

REQUIRED_NODES = (
    "/humanoid_state_aggregator",
    "/humanoid_state_to_joint_state",
    "/asimov_robot_state_publisher",
)

FORBIDDEN_INTERFACE_TOKENS = (
    "wrench",
    "force_z",
    "/cop",
    "_ft",
)


def run(
    command: Sequence[str],
    timeout_sec: float = 20.0,
) -> tuple[int, str]:
    """Run one command and return its status and combined output."""

    try:
        result = subprocess.run(
            list(command),
            check=False,
            capture_output=True,
            text=True,
            timeout=timeout_sec,
        )
    except subprocess.TimeoutExpired as error:
        output = (
            (error.stdout or "")
            + (error.stderr or "")
            + "\nCOMMAND TIMED OUT"
        )
        return 124, output

    output = result.stdout

    if result.stderr:
        output += (
            "\n"
            if output and not output.endswith("\n")
            else ""
        )
        output += result.stderr

    return result.returncode, output.strip()


def add_check(
    checks: list[dict[str, object]],
    name: str,
    passed: bool,
    details: str,
) -> None:
    """Record and print one audit check."""

    checks.append(
        {
            "name": name,
            "passed": passed,
            "details": details,
        }
    )

    print(
        f"{'PASS' if passed else 'STOP'}: "
        f"{name}"
    )

    if details:
        print(f"  {details}")


def parameter_value(
    node_name: str,
    parameter_name: str,
) -> tuple[bool, str]:
    """Read one live ROS parameter."""

    status, output = run(
        (
            "ros2",
            "param",
            "get",
            node_name,
            parameter_name,
        )
    )

    return status == 0, output


def topic_publisher_count(
    topic_name: str,
) -> tuple[bool, int, str]:
    """Read one topic's publisher count."""

    status, output = run(
        (
            "ros2",
            "topic",
            "info",
            topic_name,
            "--verbose",
        )
    )

    if status != 0:
        return False, -1, output

    prefix = "Publisher count:"

    for line in output.splitlines():
        stripped = line.strip()

        if stripped.startswith(prefix):
            try:
                count = int(
                    stripped.split(":", 1)[1].strip()
                )
            except ValueError:
                return False, -1, output

            return True, count, output

    return False, -1, output


def main() -> None:
    """Run the complete final acceptance audit."""

    EVIDENCE_DIRECTORY.mkdir(
        parents=True,
        exist_ok=True,
    )

    checks: list[dict[str, object]] = []

    print("============================================")
    print(" LAYER 03-02 FINAL TF ACCEPTANCE AUDIT")
    print("============================================")

    add_check(
        checks,
        "installed joint-frame contract exists",
        CONTRACT.is_file() and CONTRACT.stat().st_size > 0,
        str(CONTRACT),
    )

    node_status, node_output = run(
        (
            "ros2",
            "node",
            "list",
        )
    )

    node_names = [
        line.strip()
        for line in node_output.splitlines()
        if line.strip()
    ]

    add_check(
        checks,
        "ROS node graph is readable",
        node_status == 0,
        (
            "ros2 node list completed"
            if node_status == 0
            else node_output
        ),
    )

    for node_name in REQUIRED_NODES:
        count = node_names.count(node_name)

        add_check(
            checks,
            f"exactly one {node_name}",
            count == 1,
            f"observed count={count}",
        )

    required_topics = (
        "/humanoid/state/synchronized",
        "/humanoid/state/joint_states_validated",
    )

    for topic_name in required_topics:
        readable, count, details = topic_publisher_count(
            topic_name
        )

        add_check(
            checks,
            f"exactly one publisher on {topic_name}",
            readable and count == 1,
            (
                f"publisher count={count}"
                if readable
                else details
            ),
        )

    parameter_checks = (
        (
            "position_limit_tolerance_rad",
            "Double value is: 0.005",
        ),
        (
            "future_tolerance_sec",
            "Double value is: 0.05",
        ),
        (
            "use_sim_time",
            "Boolean value is: True",
        ),
    )

    for parameter_name, expected_text in parameter_checks:
        readable, output = parameter_value(
            "/humanoid_state_to_joint_state",
            parameter_name,
        )

        add_check(
            checks,
            f"adapter parameter {parameter_name}",
            readable and expected_text in output,
            output,
        )

    node_information: dict[str, str] = {}

    for node_name in REQUIRED_NODES:
        status, output = run(
            (
                "ros2",
                "node",
                "info",
                node_name,
            )
        )

        node_information[node_name] = output

        add_check(
            checks,
            f"node information available for {node_name}",
            status == 0,
            (
                "node information read successfully"
                if status == 0
                else output
            ),
        )

    adapter_info = node_information.get(
        "/humanoid_state_to_joint_state",
        "",
    )

    rsp_info = node_information.get(
        "/asimov_robot_state_publisher",
        "",
    )

    add_check(
        checks,
        "adapter consumes synchronized HumanoidState",
        (
            "/humanoid/state/synchronized:"
            in adapter_info
        ),
        "/humanoid/state/synchronized",
    )

    add_check(
        checks,
        "adapter publishes validated JointState",
        (
            "/humanoid/state/joint_states_validated:"
            in adapter_info
        ),
        "/humanoid/state/joint_states_validated",
    )

    raw_joint_state_subscription = any(
        line.strip().startswith("/joint_states:")
        for line in rsp_info.splitlines()
    )

    validated_subscription = any(
        line.strip().startswith(
            "/humanoid/state/joint_states_validated:"
        )
        for line in rsp_info.splitlines()
    )

    add_check(
        checks,
        "robot_state_publisher consumes validated JointState",
        validated_subscription,
        "/humanoid/state/joint_states_validated",
    )

    add_check(
        checks,
        "raw /joint_states bypass is absent",
        not raw_joint_state_subscription,
        (
            "no raw subscription"
            if not raw_joint_state_subscription
            else "raw /joint_states subscription detected"
        ),
    )

    for node_name, information in node_information.items():
        lower_information = information.lower()

        matched = [
            token
            for token in FORBIDDEN_INTERFACE_TOKENS
            if token in lower_information
        ]

        add_check(
            checks,
            f"{node_name} has no mandatory F/T dependency",
            not matched,
            (
                "no forbidden interface token"
                if not matched
                else "matched=" + ",".join(matched)
            ),
        )

    validator_command = (
        "ros2",
        "run",
        "humanoid_state_processing",
        "validate_asimov_live_tf_pipeline",
        "--contract",
        str(CONTRACT),
        "--state-topic",
        "/humanoid/state/synchronized",
        "--joint-state-topic",
        "/humanoid/state/joint_states_validated",
        "--tf-topic",
        "/tf",
        "--duration",
        "10.0",
        "--minimum-samples",
        "50",
        "--minimum-rate-hz",
        "5.0",
        "--future-tolerance-sec",
        "0.050",
        "--use-sim-time",
    )

    print()
    print("===== LIVE PIPELINE VALIDATOR =====")

    validator_status, validator_output = run(
        validator_command,
        timeout_sec=30.0,
    )

    print(validator_output)

    required_validator_lines = (
        "PASS: live synchronized HumanoidState is continuous",
        "PASS: canonical validated JointState is continuous",
        "PASS: adapter preserved source joint timestamps",
        "PASS: all 25 live articulated transforms were observed",
        "PASS: no world, floating-base, or toe frame appeared",
    )

    validator_lines_present = all(
        line in validator_output
        for line in required_validator_lines
    )

    add_check(
        checks,
        "live MuJoCo-to-TF validator",
        (
            validator_status == 0
            and validator_lines_present
        ),
        f"process status={validator_status}",
    )

    accepted = all(
        bool(check["passed"])
        for check in checks
    )

    result = {
        "schema_version": 1,
        "project": "ASIMOV v1 humanoid robot",
        "layer": "03-02",
        "final_section": "03-02.18",
        "evaluation_utc": (
            dt.datetime.now(
                dt.timezone.utc
            ).isoformat()
        ),
        "result": (
            "LAYER_03_02_TF_ACCEPTED"
            if accepted
            else "LAYER_03_02_TF_REJECTED"
        ),
        "continuation_allowed": accepted,
        "canonical_state": {
            "joint_count": 25,
            "root_link": "pelvis_link",
            "input_topic":
                "/humanoid/state/synchronized",
            "validated_joint_state_topic":
                "/humanoid/state/joint_states_validated",
            "tf_topic": "/tf",
        },
        "tf_ownership": {
            "accepted_here":
                "pelvis_link to articulated body links",
            "deferred_to_layer_03_03":
                "odom to base_footprint to pelvis_link",
            "external_slam_ownership":
                "map to odom",
        },
        "safety_policy": {
            "raw_joint_state_bypass_allowed": False,
            "mandatory_force_torque_dependency": False,
            "commands_or_actuation_created": False,
        },
        "checks": checks,
        "validator_output": validator_output,
    }

    output_path = (
        REPORT_PATH
        if accepted
        else FAILED_REPORT_PATH
    )

    output_path.write_text(
        json.dumps(
            result,
            indent=2,
            sort_keys=True,
        )
        + "\n",
        encoding="utf-8",
    )

    if accepted:
        MARKER_PATH.write_text(
            "\n".join(
                (
                    "LAYER_03_02_TF_ACCEPTED",
                    "section: 03-02.18",
                    "joint_count: 25",
                    "root_link: pelvis_link",
                    "continuation_allowed: true",
                    "next: Layer 03-03.01",
                )
            )
            + "\n",
            encoding="utf-8",
        )

        if FAILED_REPORT_PATH.exists():
            FAILED_REPORT_PATH.unlink()

        print()
        print("============================================")
        print(" RESULT: PASS")
        print(" LAYER 03-02 TF ARCHITECTURE ACCEPTED")
        print("============================================")
        print(f"Report: {REPORT_PATH}")
        print(f"Marker: {MARKER_PATH}")
        print("Next: Layer 03-03.01")
    else:
        if MARKER_PATH.exists():
            MARKER_PATH.unlink()

        print()
        print("============================================")
        print(" RESULT: STOP")
        print(" LAYER 03-02 REMAINS OPEN")
        print("============================================")
        print(f"Failure report: {FAILED_REPORT_PATH}")
        print(
            "Do not start Layer 03-03 until every "
            "STOP result is corrected."
        )


if __name__ == "__main__":
    main()
