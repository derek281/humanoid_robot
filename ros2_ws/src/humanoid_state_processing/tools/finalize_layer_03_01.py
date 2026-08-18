#!/usr/bin/env python3
"""Final acceptance gate for Layer 03-01."""

from pathlib import Path
import re
import subprocess


WORKSPACE = Path(
    "/home/member1/robot_project/humanoid_robot/ros2_ws"
)

LOG_ROOT = (
    WORKSPACE
    / "logs/layer_03_01"
)

OUTPUT_DIRECTORY = (
    LOG_ROOT
    / "section_03_01_24"
)

SUMMARY_PATH = (
    OUTPUT_DIRECTORY
    / "layer_03_01_final_summary.txt"
)

MARKER_PATH = (
    OUTPUT_DIRECTORY
    / "LAYER_03_01_ACCEPTED"
)


def run_command(
    command: list[str],
    timeout: float = 15.0,
) -> tuple[bool, str]:
    try:
        completed = subprocess.run(
            command,
            check=False,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            timeout=timeout,
        )
    except subprocess.TimeoutExpired:
        return False, "command timed out"

    output = re.sub(
        r"\x1B\[[0-?]*[ -/]*[@-~]",
        "",
        completed.stdout.replace("\r", ""),
    ).strip()

    return completed.returncode == 0, output


def file_contains(
    path: Path,
    marker: str,
) -> bool:
    if not path.is_file():
        return False

    return marker in path.read_text(
        encoding="utf-8",
        errors="replace",
    )


def controller_states() -> dict[str, str]:
    passed, output = run_command(
        [
            "ros2",
            "control",
            "list_controllers",
        ]
    )

    if not passed:
        return {}

    states: dict[str, str] = {}

    for line in output.splitlines():
        fields = line.split()

        if len(fields) >= 3:
            state = fields[-1].lower()

            if state in {
                "active",
                "inactive",
                "unconfigured",
                "finalized",
            }:
                states[fields[0]] = state

    return states


def main() -> int:
    OUTPUT_DIRECTORY.mkdir(
        parents=True,
        exist_ok=True,
    )

    if MARKER_PATH.exists():
        MARKER_PATH.unlink()

    checks: list[tuple[str, bool, str]] = []

    evidence = [
        (
            "runtime_resilience",
            LOG_ROOT
            / "section_03_01_21/resilience_re_fixed.log",
            (
                "SECTION 03-01.21 "
                "RUNTIME RESILIENCE CHECK: PASS"
            ),
        ),
        (
            "clock_restart",
            LOG_ROOT
            / "section_03_01_21/clock_restart_final.log",
            (
                "SECTION 03-01.21 "
                "CLOCK RESTART CHECK: PASS"
            ),
        ),
        (
            "joint_fault_injection",
            LOG_ROOT
            / (
                "section_03_01_22/"
                "joint_fault_verifier_sim_time.log"
            ),
            (
                "SECTION 03-01.22 JOINTSTATE "
                "FAULT-INJECTION CHECK: PASS"
            ),
        ),
        (
            "imu_fault_injection",
            LOG_ROOT
            / (
                "section_03_01_23/"
                "imu_fault_verifier.log"
            ),
            (
                "SECTION 03-01.23 PELVIS IMU "
                "FAULT-INJECTION CHECK: PASS"
            ),
        ),
    ]

    for name, path, marker in evidence:
        checks.append(
            (
                name,
                file_contains(path, marker),
                str(path),
            )
        )

    states = controller_states()

    checks.extend(
        [
            (
                "joint_state_broadcaster_active",
                states.get(
                    "joint_state_broadcaster"
                )
                == "active",
                str(states),
            ),
            (
                "pelvis_imu_broadcaster_active",
                states.get(
                    "pelvis_imu_broadcaster"
                )
                == "active",
                str(states),
            ),
            (
                "safe_effort_controller_inactive",
                states.get(
                    "safe_effort_controller"
                )
                == "inactive",
                str(states),
            ),
        ]
    )

    node_passed, node_output = run_command(
        [
            "ros2",
            "node",
            "list",
        ]
    )

    aggregator_count = (
        node_output.splitlines().count(
            "/humanoid_state_aggregator"
        )
        if node_passed
        else 0
    )

    checks.append(
        (
            "exactly_one_aggregator",
            aggregator_count == 1,
            f"count={aggregator_count}",
        )
    )

    joint_passed, joint_output = run_command(
        [
            "ros2",
            "topic",
            "echo",
            "/joint_states",
            "--once",
        ],
        timeout=10.0,
    )

    checks.append(
        (
            "joint_states_available",
            joint_passed
            and "name:" in joint_output,
            "received" if joint_passed else joint_output,
        )
    )

    imu_passed, imu_output = run_command(
        [
            "ros2",
            "topic",
            "echo",
            "/pelvis_imu_broadcaster/imu",
            "--once",
        ],
        timeout=10.0,
    )

    checks.append(
        (
            "pelvis_imu_available",
            imu_passed
            and "orientation:" in imu_output,
            "received" if imu_passed else imu_output,
        )
    )

    state_passed, state_output = run_command(
        [
            "ros2",
            "topic",
            "echo",
            "/humanoid/state/synchronized",
            "--once",
        ],
        timeout=10.0,
    )

    checks.append(
        (
            "synchronized_state_valid",
            state_passed
            and "joint_state_valid: true" in state_output
            and "imu_valid: true" in state_output
            and "synchronized: true" in state_output,
            "received" if state_passed else state_output,
        )
    )

    failed = [
        check
        for check in checks
        if not check[1]
    ]

    lines = [
        "Layer 03-01 Final Acceptance",
        "",
    ]

    for name, passed, detail in checks:
        result = "PASS" if passed else "STOP"

        print(
            f"{result}: {name}",
            flush=True,
        )

        lines.append(
            f"{result}: {name}: {detail}"
        )

    lines.append("")

    if not failed:
        final_result = "LAYER 03-01 RESULT: PASS"

        MARKER_PATH.write_text(
            (
                "layer: 03-01\n"
                "result: PASS\n"
                "aggregator: accepted\n"
                "joint_count: 25\n"
                "mandatory_sources: joint_states,pelvis_imu\n"
                "safe_effort_controller: inactive\n"
                "next_layer: 03-02\n"
            ),
            encoding="utf-8",
        )

        result_code = 0
    else:
        final_result = (
            "LAYER 03-01 RESULT: STOP "
            f"({len(failed)} failed checks)"
        )

        result_code = 1

    print(final_result, flush=True)

    lines.append(final_result)

    SUMMARY_PATH.write_text(
        "\n".join(lines) + "\n",
        encoding="utf-8",
    )

    print(
        f"INFO: Summary: {SUMMARY_PATH}",
        flush=True,
    )

    if result_code == 0:
        print(
            f"INFO: Marker: {MARKER_PATH}",
            flush=True,
        )

    return result_code


if __name__ == "__main__":
    raise SystemExit(main())
