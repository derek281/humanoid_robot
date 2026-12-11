#!/usr/bin/env python3

"""Perform the final Layer 03-02 robot-state and TF acceptance audit."""

from __future__ import annotations

import argparse
import datetime as dt
import json
import subprocess
from pathlib import Path
from typing import Sequence


WORKSPACE = Path(__file__).resolve().parents[3]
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
            (error.stdout or b"") + (error.stderr or b"")
        ).decode(errors="replace") + "\nCOMMAND TIMED OUT"
        return 124, output

    output = result.stdout

    if result.stderr:
        output += ("\n" if output and not output.endswith("\n") else "")
        output += result.stderr

    return result.returncode, output.strip()


def add_check(
    checks: list[dict[str, object]],
    name: str,
    passed: bool,
    details: str,
) -> None:
    checks.append(
        {
            "name": name,
            "passed": passed,
            "details": details,
        }
    )
    print(f"{'PASS' if passed else 'STOP'}: {name}")

    if details:
        print(f"  {details}")


def topic_publisher_count(
    topic_name: str,
) -> tuple[bool, int, str]:
    status, output = run(
        ("ros2", "topic", "info", topic_name, "--verbose")
    )

    if status != 0:
        return False, -1, output

    for line in output.splitlines():
        stripped = line.strip()

        if stripped.startswith("Publisher count:"):
            try:
                return True, int(stripped.split(":", 1)[1].strip()), output
            except ValueError:
                return False, -1, output

    return False, -1, output


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--evidence-dir", type=Path, default=EVIDENCE_DIRECTORY,
        help="directory for the report and acceptance marker",
    )
    evidence_dir = parser.parse_args().evidence_dir.expanduser()
    evidence_dir.mkdir(parents=True, exist_ok=True)
    report_path = evidence_dir / "layer_03_02_tf_closure_report.json"
    failed_report_path = evidence_dir / "layer_03_02_tf_closure_failed.json"
    marker_path = evidence_dir / "LAYER_03_02_TF_ACCEPTED"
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

    node_status, node_output = run(("ros2", "node", "list"))
    node_names = [
        line.strip()
        for line in node_output.splitlines()
        if line.strip()
    ]
    add_check(
        checks,
        "ROS node graph is readable",
        node_status == 0,
        "ros2 node list completed" if node_status == 0 else node_output,
    )

    for node_name in REQUIRED_NODES:
        count = node_names.count(node_name)
        add_check(
            checks,
            f"exactly one {node_name}",
            count == 1,
            f"observed count={count}",
        )

    for topic_name in (
        "/humanoid/state/synchronized",
        "/humanoid/state/joint_states_validated",
    ):
        readable, count, details = topic_publisher_count(topic_name)
        add_check(
            checks,
            f"exactly one publisher on {topic_name}",
            readable and count == 1,
            f"publisher count={count}" if readable else details,
        )

    for parameter_name, expected in (
        ("position_limit_tolerance_rad", "Double value is: 0.005"),
        ("future_tolerance_sec", "Double value is: 0.05"),
        ("use_sim_time", "Boolean value is: True"),
    ):
        status, output = run(
            (
                "ros2",
                "param",
                "get",
                "/humanoid_state_to_joint_state",
                parameter_name,
            )
        )
        add_check(
            checks,
            f"adapter parameter {parameter_name}",
            status == 0 and expected in output,
            output,
        )

    node_information: dict[str, str] = {}

    for node_name in REQUIRED_NODES:
        status, output = run(("ros2", "node", "info", node_name))
        node_information[node_name] = output
        add_check(
            checks,
            f"node information available for {node_name}",
            status == 0,
            "node information read successfully" if status == 0 else output,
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
        "/humanoid/state/synchronized:" in adapter_info,
        "/humanoid/state/synchronized",
    )
    add_check(
        checks,
        "adapter publishes validated JointState",
        "/humanoid/state/joint_states_validated:" in adapter_info,
        "/humanoid/state/joint_states_validated",
    )

    raw_subscription = any(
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
        not raw_subscription,
        "no raw subscription" if not raw_subscription else "raw subscription detected",
    )

    for node_name, information in node_information.items():
        lower = information.lower()
        matched = [
            token
            for token in FORBIDDEN_INTERFACE_TOKENS
            if token in lower
        ]
        add_check(
            checks,
            f"{node_name} has no mandatory F/T dependency",
            not matched,
            "no forbidden interface token" if not matched else "matched=" + ",".join(matched),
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
    print("\n===== LIVE PIPELINE VALIDATOR =====")
    validator_status, validator_output = run(
        validator_command,
        timeout_sec=30.0,
    )
    print(validator_output)

    required_lines = (
        "PASS: live synchronized HumanoidState is continuous",
        "PASS: canonical validated JointState is continuous",
        "PASS: adapter preserved source joint timestamps",
        "PASS: all 25 live articulated transforms were observed",
        "PASS: no world, floating-base, or toe frame appeared",
    )
    add_check(
        checks,
        "live MuJoCo-to-TF validator",
        validator_status == 0
        and all(line in validator_output for line in required_lines),
        f"process status={validator_status}",
    )

    accepted = all(bool(check["passed"]) for check in checks)
    result = {
        "schema_version": 1,
        "project": "ASIMOV v1 humanoid robot",
        "layer": "03-02",
        "final_section": "03-02.18",
        "evaluation_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "result": (
            "LAYER_03_02_TF_ACCEPTED"
            if accepted
            else "LAYER_03_02_TF_REJECTED"
        ),
        "continuation_allowed": accepted,
        "checks": checks,
        "validator_output": validator_output,
    }
    output_path = report_path if accepted else failed_report_path
    output_path.write_text(
        json.dumps(result, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )

    if accepted:
        marker_path.write_text(
            "LAYER_03_02_TF_ACCEPTED\n"
            "section: 03-02.18\n"
            "joint_count: 25\n"
            "root_link: pelvis_link\n"
            "continuation_allowed: true\n"
            "next: Layer 03-03.01\n",
            encoding="utf-8",
        )

        failed_report_path.unlink(missing_ok=True)

        print("\n============================================")
        print(" RESULT: PASS")
        print(" LAYER 03-02 TF ARCHITECTURE ACCEPTED")
        print("============================================")
        print(f"Report: {report_path}")
        print(f"Marker: {marker_path}")
        print("Next: Layer 03-03.01")
    else:
        marker_path.unlink(missing_ok=True)

        print("\n============================================")
        print(" RESULT: STOP")
        print(" LAYER 03-02 REMAINS OPEN")
        print("============================================")
        print(f"Failure report: {failed_report_path}")
        print("Do not start Layer 03-03 until every STOP is corrected.")

    return 0 if accepted else 1


if __name__ == "__main__":
    raise SystemExit(main())
