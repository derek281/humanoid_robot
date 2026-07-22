#!/usr/bin/env python3

"""Validate safe rejection of invalid MuJoCo simulator requests.

Tested cases
------------
1. A step request while physics is running must fail.
2. A reset request using an unknown keyframe must fail.
3. A normal startup-state reset must still succeed afterward.
4. The simulator must resume and continue publishing /clock.

No actuator command is created or published.
"""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

import rclpy
from mujoco_ros2_control_msgs.srv import ResetWorld
from mujoco_ros2_control_msgs.srv import SetPause
from mujoco_ros2_control_msgs.srv import StepSimulation
from rclpy.node import Node
from rosgraph_msgs.msg import Clock


REPORT_PATH = Path(
    "/home/member1/robot_project/humanoid_robot/"
    "ros2_ws/logs/component_00_06/safety/"
    "invalid_request_report.json"
)


class InvalidRequestValidator(Node):
    """Call simulator services and observe /clock."""

    def __init__(self) -> None:
        super().__init__(
            "invalid_simulator_request_validator"
        )

        self.latest_clock_ns: int | None = None

        self.create_subscription(
            Clock,
            "/clock",
            self.clock_callback,
            100,
        )

    def clock_callback(
        self,
        message: Clock,
    ) -> None:
        self.latest_clock_ns = (
            int(message.clock.sec)
            * 1_000_000_000
            + int(message.clock.nanosec)
        )

    def spin_for(
        self,
        duration_seconds: float,
    ) -> None:
        deadline = (
            time.monotonic()
            + duration_seconds
        )

        while time.monotonic() < deadline:
            rclpy.spin_once(
                self,
                timeout_sec=0.02,
            )

    def discover(
        self,
        suffix: str,
        expected_type: str,
    ) -> str | None:
        matches: list[str] = []

        for service_name, service_types in (
            self.get_service_names_and_types()
        ):
            if (
                service_name.endswith(
                    "/" + suffix
                )
                and expected_type
                in service_types
            ):
                matches.append(service_name)

        if len(matches) == 1:
            return matches[0]

        print(
            f"Service discovery for {suffix}: "
            f"{matches}"
        )

        return None

    def call(
        self,
        client: Any,
        request: Any,
        timeout_seconds: float = 10.0,
    ) -> Any | None:
        future = client.call_async(
            request
        )

        deadline = (
            time.monotonic()
            + timeout_seconds
        )

        while (
            time.monotonic() < deadline
            and not future.done()
        ):
            rclpy.spin_once(
                self,
                timeout_sec=0.02,
            )

        if not future.done():
            return None

        try:
            return future.result()

        except Exception as error:
            print(
                "Service exception:",
                type(error).__name__,
                error,
            )

            return None


def succeeded(
    response: Any | None,
) -> bool:
    if response is None:
        return False

    return bool(
        getattr(
            response,
            "success",
            False,
        )
    )


rclpy.init()

validator = InvalidRequestValidator()

checks: dict[str, bool] = {}
details: dict[str, object] = {}

validator.spin_for(1.0)

pause_service = validator.discover(
    "set_pause",
    "mujoco_ros2_control_msgs/srv/SetPause",
)

reset_service = validator.discover(
    "reset_world",
    "mujoco_ros2_control_msgs/srv/ResetWorld",
)

step_service = validator.discover(
    "step_simulation",
    "mujoco_ros2_control_msgs/srv/StepSimulation",
)

checks["services_discovered"] = all(
    value is not None
    for value in (
        pause_service,
        reset_service,
        step_service,
    )
)

details["pause_service"] = pause_service
details["reset_service"] = reset_service
details["step_service"] = step_service

if checks["services_discovered"]:
    pause_client = validator.create_client(
        SetPause,
        pause_service,
    )

    reset_client = validator.create_client(
        ResetWorld,
        reset_service,
    )

    step_client = validator.create_client(
        StepSimulation,
        step_service,
    )

    checks["services_available"] = all(
        (
            pause_client.wait_for_service(
                timeout_sec=5.0
            ),
            reset_client.wait_for_service(
                timeout_sec=5.0
            ),
            step_client.wait_for_service(
                timeout_sec=5.0
            ),
        )
    )

else:
    pause_client = None
    reset_client = None
    step_client = None

    checks["services_available"] = False


if checks["services_available"]:
    # Ensure the simulator is running.
    resume_request = SetPause.Request()
    resume_request.paused = False

    resume_response = validator.call(
        pause_client,
        resume_request,
    )

    checks["initial_resume_success"] = (
        succeeded(
            resume_response
        )
    )

    validator.spin_for(0.2)

    # Invalid operation 1: stepping while running.
    running_step_request = (
        StepSimulation.Request()
    )

    running_step_request.steps = 1

    running_step_response = validator.call(
        step_client,
        running_step_request,
    )

    checks["running_step_rejected"] = (
        running_step_response is not None
        and not succeeded(
            running_step_response
        )
    )

    details["running_step_message"] = (
        getattr(
            running_step_response,
            "message",
            "",
        )
    )

    # Pause before reset tests.
    pause_request = SetPause.Request()
    pause_request.paused = True

    pause_response = validator.call(
        pause_client,
        pause_request,
    )

    checks["pause_success"] = (
        succeeded(
            pause_response
        )
    )

    # Invalid operation 2: unknown keyframe.
    invalid_reset_request = (
        ResetWorld.Request()
    )

    invalid_reset_request.keyframe = (
        "__section_00_06_18_invalid_keyframe__"
    )

    invalid_reset_response = validator.call(
        reset_client,
        invalid_reset_request,
    )

    checks["invalid_keyframe_rejected"] = (
        invalid_reset_response is not None
        and not succeeded(
            invalid_reset_response
        )
    )

    details["invalid_keyframe_message"] = (
        getattr(
            invalid_reset_response,
            "message",
            "",
        )
    )

    # A normal reset must still work after invalid requests.
    valid_reset_request = ResetWorld.Request()
    valid_reset_request.keyframe = ""

    valid_reset_response = validator.call(
        reset_client,
        valid_reset_request,
    )

    checks["valid_reset_after_fault"] = (
        succeeded(
            valid_reset_response
        )
    )

    clock_before_resume = (
        validator.latest_clock_ns
    )

    final_resume_response = validator.call(
        pause_client,
        resume_request,
    )

    checks["final_resume_success"] = (
        succeeded(
            final_resume_response
        )
    )

    validator.spin_for(0.35)

    clock_after_resume = (
        validator.latest_clock_ns
    )

    checks["clock_advances_after_faults"] = (
        clock_before_resume is not None
        and clock_after_resume is not None
        and clock_after_resume
        > clock_before_resume
    )

else:
    for check_name in (
        "initial_resume_success",
        "running_step_rejected",
        "pause_success",
        "invalid_keyframe_rejected",
        "valid_reset_after_fault",
        "final_resume_success",
        "clock_advances_after_faults",
    ):
        checks[check_name] = False


passed = all(
    checks.values()
)

report = {
    "section": "00-06.18",
    "status": (
        "passed"
        if passed
        else "failed"
    ),
    "checks": checks,
    "details": details,
}

REPORT_PATH.parent.mkdir(
    parents=True,
    exist_ok=True,
)

REPORT_PATH.write_text(
    json.dumps(
        report,
        indent=2,
    ),
    encoding="utf-8",
)

print()
print("=" * 78)
print("SECTION 00-06.18 INVALID REQUEST AUDIT")
print("=" * 78)

for check_name, check_passed in (
    checks.items()
):
    print(
        f"{check_name:38s}: "
        f"{'PASS' if check_passed else 'FAIL'}"
    )

print()
print("Details:")

for name, value in details.items():
    print(
        f"  {name}: {value}"
    )

print()
print("Report:", REPORT_PATH)

if passed:
    print()
    print(
        "RESULT: Invalid request audit PASSED."
    )
else:
    print()
    print(
        "RESULT: Invalid request audit FAILED."
    )

validator.destroy_node()

if rclpy.ok():
    rclpy.shutdown()
