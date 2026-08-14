#!/usr/bin/env python3

"""Validate MuJoCo pause, reset and deterministic stepping services.

This is a simulator-control test, not a robot controller.

Safety
------
- No effort command publisher is created.
- No command controller is activated.
- Only simulator services are called.
- Joint states and simulation clock are observed read-only.
- The simulator is left running after the test.

Test sequence
-------------
1. Discover the actual private service paths.
2. Resume and verify that simulation time advances.
3. Verify that stepping is rejected while running.
4. Pause and verify that simulation time freezes.
5. Reset to startup state.
6. Step one time, then step 100 times.
7. Repeat the same sequence after another reset.
8. Compare both results for determinism.
9. Reset once more and resume normal execution.
"""

from __future__ import annotations

import json
import math
import time
from pathlib import Path
from typing import Any

import rclpy
from mujoco_ros2_control_msgs.srv import ResetWorld
from mujoco_ros2_control_msgs.srv import SetPause
from mujoco_ros2_control_msgs.srv import StepSimulation
from rclpy.node import Node
from rosgraph_msgs.msg import Clock
from sensor_msgs.msg import JointState


PHYSICS_TIMESTEP = 0.002
STEP_COUNT = 100

REPORT_PATH = Path(
    "/home/member1/robot_project/humanoid_robot/"
    "ros2_ws/logs/component_00_06/simulation_control/"
    "simulation_control_report.json"
)


class SimulationControlValidator(Node):
    """Observe simulation state and call MuJoCo control services."""

    def __init__(self) -> None:
        """Initialize subscriptions and test storage."""

        super().__init__(
            "simulation_control_validator"
        )

        self.latest_clock_ns: int | None = None
        self.clock_message_count = 0

        self.latest_joint_state: dict[str, dict[str, float]] = {}
        self.joint_message_count = 0

        self.create_subscription(
            Clock,
            "/clock",
            self.clock_callback,
            100,
        )

        self.create_subscription(
            JointState,
            "/joint_states",
            self.joint_state_callback,
            100,
        )

    def clock_callback(
        self,
        message: Clock,
    ) -> None:
        """Store the newest MuJoCo simulation timestamp."""

        self.latest_clock_ns = (
            int(message.clock.sec) * 1_000_000_000
            + int(message.clock.nanosec)
        )

        self.clock_message_count += 1

    def joint_state_callback(
        self,
        message: JointState,
    ) -> None:
        """Store joint state by name instead of array order."""

        position_by_name = {
            name: float(position)
            for name, position in zip(
                message.name,
                message.position,
            )
        }

        velocity_by_name = {
            name: float(velocity)
            for name, velocity in zip(
                message.name,
                message.velocity,
            )
        }

        state: dict[str, dict[str, float]] = {}

        for name in message.name:
            state[name] = {
                "position": position_by_name.get(
                    name,
                    float("nan"),
                ),
                "velocity": velocity_by_name.get(
                    name,
                    float("nan"),
                ),
            }

        self.latest_joint_state = state
        self.joint_message_count += 1

    def spin_for(
        self,
        duration_seconds: float,
    ) -> None:
        """Process ROS callbacks for a wall-clock duration."""

        deadline = (
            time.monotonic()
            + duration_seconds
        )

        while time.monotonic() < deadline:
            rclpy.spin_once(
                self,
                timeout_sec=0.02,
            )

    def discover_service(
        self,
        suffix: str,
        expected_type: str,
    ) -> str | None:
        """Find exactly one service ending in the requested suffix."""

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
            f"Service discovery for {suffix!r}: "
            f"found {matches}"
        )

        return None

    def call_service(
        self,
        client: Any,
        request: Any,
        timeout_seconds: float,
    ) -> Any | None:
        """Call one service while continuing to process subscriptions."""

        future = client.call_async(request)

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
                "Service call exception:",
                type(error).__name__,
                error,
            )

            return None

    def snapshot_joint_state(
        self,
    ) -> dict[str, dict[str, float]]:
        """Return an independent copy of the newest named joint state."""

        return {
            name: dict(values)
            for name, values
            in self.latest_joint_state.items()
        }


def response_success(
    response: Any | None,
) -> bool:
    """Read a conventional service success field safely."""

    if response is None:
        return False

    return bool(
        getattr(
            response,
            "success",
            False,
        )
    )


def compare_joint_states(
    first: dict[str, dict[str, float]],
    second: dict[str, dict[str, float]],
) -> dict[str, Any]:
    """Compare two named joint-state snapshots."""

    first_names = set(first)
    second_names = set(second)

    common_names = sorted(
        first_names & second_names
    )

    maximum_position_difference = 0.0
    maximum_velocity_difference = 0.0

    finite = True

    for name in common_names:
        first_position = first[name][
            "position"
        ]

        second_position = second[name][
            "position"
        ]

        first_velocity = first[name][
            "velocity"
        ]

        second_velocity = second[name][
            "velocity"
        ]

        values = [
            first_position,
            second_position,
            first_velocity,
            second_velocity,
        ]

        if not all(
            math.isfinite(value)
            for value in values
        ):
            finite = False
            continue

        maximum_position_difference = max(
            maximum_position_difference,
            abs(
                first_position
                - second_position
            ),
        )

        maximum_velocity_difference = max(
            maximum_velocity_difference,
            abs(
                first_velocity
                - second_velocity
            ),
        )

    return {
        "same_joint_names": (
            first_names == second_names
        ),
        "joint_count": len(common_names),
        "finite": finite,
        "maximum_position_difference": (
            maximum_position_difference
        ),
        "maximum_velocity_difference": (
            maximum_velocity_difference
        ),
    }


# --------------------------------------------------------------------
# ROS initialization
# --------------------------------------------------------------------

rclpy.init()

validator = SimulationControlValidator()

checks: dict[str, bool] = {}
details: dict[str, Any] = {}

# Allow ROS graph discovery and initial topic samples.
validator.spin_for(1.0)

checks["initial_clock_received"] = (
    validator.latest_clock_ns is not None
)

checks["initial_joint_state_received"] = (
    bool(validator.latest_joint_state)
)

# --------------------------------------------------------------------
# Discover actual service paths from the running installation.
# --------------------------------------------------------------------

set_pause_service = validator.discover_service(
    "set_pause",
    "mujoco_ros2_control_msgs/srv/SetPause",
)

reset_world_service = validator.discover_service(
    "reset_world",
    "mujoco_ros2_control_msgs/srv/ResetWorld",
)

step_simulation_service = validator.discover_service(
    "step_simulation",
    "mujoco_ros2_control_msgs/srv/StepSimulation",
)

details["set_pause_service"] = (
    set_pause_service
)

details["reset_world_service"] = (
    reset_world_service
)

details["step_simulation_service"] = (
    step_simulation_service
)

checks["all_services_discovered"] = all(
    service_name is not None
    for service_name in (
        set_pause_service,
        reset_world_service,
        step_simulation_service,
    )
)

if checks["all_services_discovered"]:
    set_pause_client = validator.create_client(
        SetPause,
        set_pause_service,
    )

    reset_world_client = validator.create_client(
        ResetWorld,
        reset_world_service,
    )

    step_simulation_client = validator.create_client(
        StepSimulation,
        step_simulation_service,
    )

    checks["set_pause_available"] = (
        set_pause_client.wait_for_service(
            timeout_sec=5.0
        )
    )

    checks["reset_world_available"] = (
        reset_world_client.wait_for_service(
            timeout_sec=5.0
        )
    )

    checks["step_simulation_available"] = (
        step_simulation_client.wait_for_service(
            timeout_sec=5.0
        )
    )

else:
    set_pause_client = None
    reset_world_client = None
    step_simulation_client = None

    checks["set_pause_available"] = False
    checks["reset_world_available"] = False
    checks["step_simulation_available"] = False


services_ready = all(
    checks[name]
    for name in (
        "set_pause_available",
        "reset_world_available",
        "step_simulation_available",
    )
)

if services_ready:
    # ----------------------------------------------------------------
    # Ensure the simulation is running.
    # ----------------------------------------------------------------

    resume_request = SetPause.Request()
    resume_request.paused = False

    resume_response = validator.call_service(
        set_pause_client,
        resume_request,
        5.0,
    )

    checks["initial_resume_success"] = (
        response_success(
            resume_response
        )
    )

    validator.spin_for(0.1)

    running_clock_before = (
        validator.latest_clock_ns
    )

    validator.spin_for(0.3)

    running_clock_after = (
        validator.latest_clock_ns
    )

    details["running_clock_before"] = (
        running_clock_before
    )

    details["running_clock_after"] = (
        running_clock_after
    )

    checks["clock_advances_while_running"] = (
        running_clock_before is not None
        and running_clock_after is not None
        and running_clock_after
        > running_clock_before
    )

    # ----------------------------------------------------------------
    # Stepping while running must be rejected.
    # ----------------------------------------------------------------

    running_step_request = (
        StepSimulation.Request()
    )

    running_step_request.steps = 1

    running_step_response = (
        validator.call_service(
            step_simulation_client,
            running_step_request,
            5.0,
        )
    )

    checks[
        "step_rejected_while_running"
    ] = (
        running_step_response is not None
        and not response_success(
            running_step_response
        )
    )

    details[
        "running_step_response_message"
    ] = getattr(
        running_step_response,
        "message",
        "",
    )

    # ----------------------------------------------------------------
    # Pause the simulation.
    # ----------------------------------------------------------------

    pause_request = SetPause.Request()
    pause_request.paused = True

    pause_response = validator.call_service(
        set_pause_client,
        pause_request,
        5.0,
    )

    checks["pause_success"] = (
        response_success(
            pause_response
        )
    )

    # Let any already-running callback finish, then establish a stable
    # paused clock sample.
    validator.spin_for(0.15)

    paused_clock_before = (
        validator.latest_clock_ns
    )

    validator.spin_for(0.35)

    paused_clock_after = (
        validator.latest_clock_ns
    )

    details["paused_clock_before"] = (
        paused_clock_before
    )

    details["paused_clock_after"] = (
        paused_clock_after
    )

    checks["clock_frozen_while_paused"] = (
        paused_clock_before is not None
        and paused_clock_after is not None
        and paused_clock_after
        == paused_clock_before
    )

    # Repeating the requested pause state should remain successful.
    repeated_pause_response = (
        validator.call_service(
            set_pause_client,
            pause_request,
            5.0,
        )
    )

    checks["repeated_pause_success"] = (
        response_success(
            repeated_pause_response
        )
    )

    # ----------------------------------------------------------------
    # First deterministic run.
    # ----------------------------------------------------------------

    first_reset_request = (
        ResetWorld.Request()
    )

    if hasattr(
        first_reset_request,
        "keyframe",
    ):
        first_reset_request.keyframe = ""

    first_reset_response = (
        validator.call_service(
            reset_world_client,
            first_reset_request,
            10.0,
        )
    )

    checks["first_reset_success"] = (
        response_success(
            first_reset_response
        )
    )

    # Step once so every active broadcaster publishes the reset state.
    first_single_step_request = (
        StepSimulation.Request()
    )

    first_single_step_request.steps = 1

    first_single_step_response = (
        validator.call_service(
            step_simulation_client,
            first_single_step_request,
            10.0,
        )
    )

    checks["first_single_step_success"] = (
        response_success(
            first_single_step_response
        )
    )

    clock_before_100_steps = (
        validator.latest_clock_ns
    )

    first_100_step_request = (
        StepSimulation.Request()
    )

    first_100_step_request.steps = (
        STEP_COUNT
    )

    first_100_step_response = (
        validator.call_service(
            step_simulation_client,
            first_100_step_request,
            35.0,
        )
    )

    checks["first_100_steps_success"] = (
        response_success(
            first_100_step_response
        )
    )

    clock_after_100_steps = (
        validator.latest_clock_ns
    )

    first_final_state = (
        validator.snapshot_joint_state()
    )

    expected_delta_ns = int(
        round(
            STEP_COUNT
            * PHYSICS_TIMESTEP
            * 1_000_000_000
        )
    )

    actual_delta_ns = None

    if (
        clock_before_100_steps is not None
        and clock_after_100_steps is not None
    ):
        actual_delta_ns = (
            clock_after_100_steps
            - clock_before_100_steps
        )

    details["expected_100_step_delta_ns"] = (
        expected_delta_ns
    )

    details["actual_100_step_delta_ns"] = (
        actual_delta_ns
    )

    # One-nanosecond tolerance protects against integer conversion only.
    checks["exact_100_step_clock_delta"] = (
        actual_delta_ns is not None
        and abs(
            actual_delta_ns
            - expected_delta_ns
        ) <= 1
    )

    # ----------------------------------------------------------------
    # Second deterministic run.
    # ----------------------------------------------------------------

    second_reset_request = (
        ResetWorld.Request()
    )

    if hasattr(
        second_reset_request,
        "keyframe",
    ):
        second_reset_request.keyframe = ""

    second_reset_response = (
        validator.call_service(
            reset_world_client,
            second_reset_request,
            10.0,
        )
    )

    checks["second_reset_success"] = (
        response_success(
            second_reset_response
        )
    )

    second_single_step_request = (
        StepSimulation.Request()
    )

    second_single_step_request.steps = 1

    second_single_step_response = (
        validator.call_service(
            step_simulation_client,
            second_single_step_request,
            10.0,
        )
    )

    checks["second_single_step_success"] = (
        response_success(
            second_single_step_response
        )
    )

    second_100_step_request = (
        StepSimulation.Request()
    )

    second_100_step_request.steps = (
        STEP_COUNT
    )

    second_100_step_response = (
        validator.call_service(
            step_simulation_client,
            second_100_step_request,
            35.0,
        )
    )

    checks["second_100_steps_success"] = (
        response_success(
            second_100_step_response
        )
    )

    second_final_state = (
        validator.snapshot_joint_state()
    )

    deterministic_comparison = (
        compare_joint_states(
            first_final_state,
            second_final_state,
        )
    )

    details[
        "deterministic_joint_comparison"
    ] = deterministic_comparison

    checks["deterministic_joint_names"] = (
        deterministic_comparison[
            "same_joint_names"
        ]
        and deterministic_comparison[
            "joint_count"
        ] == 23
    )

    checks["deterministic_values_finite"] = (
        deterministic_comparison[
            "finite"
        ]
    )

    checks[
        "deterministic_joint_positions"
    ] = (
        deterministic_comparison[
            "maximum_position_difference"
        ] <= 1.0e-7
    )

    checks[
        "deterministic_joint_velocities"
    ] = (
        deterministic_comparison[
            "maximum_velocity_difference"
        ] <= 1.0e-7
    )

    # ----------------------------------------------------------------
    # Restore startup state and resume normal simulation.
    # ----------------------------------------------------------------

    final_reset_request = (
        ResetWorld.Request()
    )

    if hasattr(
        final_reset_request,
        "keyframe",
    ):
        final_reset_request.keyframe = ""

    final_reset_response = (
        validator.call_service(
            reset_world_client,
            final_reset_request,
            10.0,
        )
    )

    checks["final_reset_success"] = (
        response_success(
            final_reset_response
        )
    )

    clock_before_final_resume = (
        validator.latest_clock_ns
    )

    final_resume_request = (
        SetPause.Request()
    )

    final_resume_request.paused = False

    final_resume_response = (
        validator.call_service(
            set_pause_client,
            final_resume_request,
            5.0,
        )
    )

    checks["final_resume_success"] = (
        response_success(
            final_resume_response
        )
    )

    validator.spin_for(0.35)

    clock_after_final_resume = (
        validator.latest_clock_ns
    )

    details[
        "clock_before_final_resume"
    ] = clock_before_final_resume

    details[
        "clock_after_final_resume"
    ] = clock_after_final_resume

    checks["clock_advances_after_resume"] = (
        clock_before_final_resume is not None
        and clock_after_final_resume is not None
        and clock_after_final_resume
        > clock_before_final_resume
    )

else:
    # Add the remaining checks with a clear false status when services
    # were unavailable, allowing the report to remain structurally complete.
    for check_name in (
        "initial_resume_success",
        "clock_advances_while_running",
        "step_rejected_while_running",
        "pause_success",
        "clock_frozen_while_paused",
        "repeated_pause_success",
        "first_reset_success",
        "first_single_step_success",
        "first_100_steps_success",
        "exact_100_step_clock_delta",
        "second_reset_success",
        "second_single_step_success",
        "second_100_steps_success",
        "deterministic_joint_names",
        "deterministic_values_finite",
        "deterministic_joint_positions",
        "deterministic_joint_velocities",
        "final_reset_success",
        "final_resume_success",
        "clock_advances_after_resume",
    ):
        checks[check_name] = False


# --------------------------------------------------------------------
# Report
# --------------------------------------------------------------------

passed = all(
    checks.values()
)

report = {
    "section": "00-06.17",
    "status": (
        "passed"
        if passed
        else "failed"
    ),
    "physics_timestep": (
        PHYSICS_TIMESTEP
    ),
    "step_count": STEP_COUNT,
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
print("=" * 76)
print("SECTION 00-06.17 SIMULATION CONTROL AUDIT")
print("=" * 76)

for check_name, check_passed in (
    checks.items()
):
    print(
        f"{check_name:42s}: "
        f"{'PASS' if check_passed else 'FAIL'}"
    )

print()
print("Details:")

for detail_name, detail_value in (
    details.items()
):
    print(
        f"  {detail_name}: "
        f"{detail_value}"
    )

print()
print("Report:", REPORT_PATH)

if passed:
    print()
    print(
        "RESULT: Section 00-06.17 simulation control audit PASSED."
    )

else:
    print()
    print(
        "RESULT: Section 00-06.17 simulation control audit FAILED."
    )


validator.destroy_node()

if rclpy.ok():
    rclpy.shutdown()
