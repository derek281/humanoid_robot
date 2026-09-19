#!/usr/bin/env python3

from __future__ import annotations

import json
import shutil
import subprocess
import sys


EXPECTED_CONTROLLERS = {
    "joint_state_broadcaster": "active",
    "position_trajectory_controller": "active",
}


def run(command: list[str]) -> tuple[int, str]:
    completed = subprocess.run(
        command,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        check=False,
    )

    return completed.returncode, completed.stdout


def main() -> None:
    print("============================================================")
    print(" LAYER 09-08.10 — RUNTIME READINESS OBSERVATION")
    print(" READ-ONLY: this tool sends no trajectory or CAN command")
    print("============================================================")
    print()

    if shutil.which("ros2") is None:
        print("READY: false")
        print("reason: ros2 command not found")
        return

    checks: dict[str, object] = {
        "read_only": True,
        "physical_output": False,
        "can_write": False,
        "jtc_write": False,
        "encos_write": False,
    }

    rc, controller_output = run(
        [
            "ros2",
            "control",
            "list_controllers",
        ]
    )

    checks["controller_query_ok"] = rc == 0

    controller_states: dict[str, str] = {}

    if rc == 0:
        for line in controller_output.splitlines():
            parts = line.split()

            if len(parts) >= 3:
                controller_states[parts[0]] = parts[-1]

    checks["joint_state_broadcaster_active"] = (
        controller_states.get("joint_state_broadcaster")
        ==
        "active"
    )

    checks["position_trajectory_controller_active"] = (
        controller_states.get("position_trajectory_controller")
        ==
        "active"
    )

    rc, joint_state_info = run(
        [
            "ros2",
            "topic",
            "info",
            "/joint_states",
        ]
    )

    checks["joint_states_visible"] = (
        rc == 0
        and
        "Publisher count:" in joint_state_info
    )

    rc, limit_info = run(
        [
            "ros2",
            "topic",
            "info",
            "/humanoid/safety/joint_limit_status",
        ]
    )

    checks["joint_limit_status_visible"] = (
        rc == 0
        and
        "Publisher count:" in limit_info
    )

    rc, action_info = run(
        [
            "ros2",
            "action",
            "info",
            "/humanoid/control/follow_joint_trajectory",
        ]
    )

    checks["trajectory_action_visible"] = (
        rc == 0
        and
        "Action clients:" in action_info
    )

    readiness_keys = (
        "controller_query_ok",
        "joint_state_broadcaster_active",
        "position_trajectory_controller_active",
        "joint_states_visible",
        "joint_limit_status_visible",
        "trajectory_action_visible",
    )

    ready = all(
        checks.get(key) is True
        for key in readiness_keys
    )

    checks["ready_for_later_direction_test"] = ready

    print(
        json.dumps(
            checks,
            indent=2,
            sort_keys=True,
        )
    )

    print()
    print(
        "READY FOR LATER PHYSICAL DIRECTION TEST:"
        f" {'YES' if ready else 'NO'}"
    )
    print()
    print("No command was sent.")


if __name__ == "__main__":
    main()
