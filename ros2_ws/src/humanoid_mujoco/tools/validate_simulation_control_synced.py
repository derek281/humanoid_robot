#!/usr/bin/env python3

"""Validate MuJoCo pause, reset and deterministic stepping.

This corrected validator synchronizes state inspection with ROS message
timestamps.

Why synchronization is necessary
--------------------------------
The step_simulation service blocks until MuJoCo completes the requested
physics steps. However, the service response, /clock message and
/joint_states message are separate ROS communications.

The service response can therefore be processed before this validator has
processed the final topic messages from the completed step batch.

This validator solves that problem by:

1. draining old callbacks while the simulation is paused;
2. recording a synchronized clock baseline;
3. calling step_simulation;
4. calculating the exact expected final simulation timestamp;
5. waiting until /clock reaches that timestamp;
6. waiting until /joint_states reaches the same timestamp;
7. only then capturing the joint state.

Safety
------
- No command publisher is created.
- No effort controller is activated.
- No actuator interface is claimed.
- Only pause, reset and step services are called.
- The simulator is reset and resumed after validation.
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


# The canonical ASIMOV MJCF timestep was already compiled and verified.
PHYSICS_TIMESTEP_SECONDS = 0.002
PHYSICS_TIMESTEP_NS = 2_000_000

DETERMINISTIC_STEP_COUNT = 100

REPORT_PATH = Path(
    "/home/member1/robot_project/humanoid_robot/"
    "ros2_ws/logs/component_00_06/simulation_control/"
    "simulation_control_synced_report.json"
)


def ros_stamp_to_nanoseconds(stamp: Any) -> int:
    """Convert a builtin_interfaces/Time value to integer nanoseconds."""

    return (
        int(stamp.sec) * 1_000_000_000
        + int(stamp.nanosec)
    )


def service_succeeded(response: Any | None) -> bool:
    """Read the conventional success field from a service response."""

    if response is None:
        return False

    return bool(
        getattr(
            response,
            "success",
            False,
        )
    )


class SimulationControlValidator(Node):
    """Synchronize MuJoCo services with clock and joint-state messages."""

    def __init__(self) -> None:
        """Create subscribers and initialize state storage."""

        super().__init__(
            "simulation_control_synced_validator"
        )

        self.latest_clock_ns: int | None = None

        self.latest_joint_stamp_ns: int | None = None

        self.latest_joint_state: dict[
            str,
            dict[str, float],
        ] = {}

        # A depth larger than the 100-step test prevents the final sample
        # from being discarded while the service executes a complete batch.
        self.create_subscription(
            Clock,
            "/clock",
            self.clock_callback,
            1000,
        )

        self.create_subscription(
            JointState,
            "/joint_states",
            self.joint_state_callback,
            1000,
        )

    def clock_callback(
        self,
        message: Clock,
    ) -> None:
        """Store the newest simulation time."""

        self.latest_clock_ns = (
            ros_stamp_to_nanoseconds(
                message.clock
            )
        )

    def joint_state_callback(
        self,
        message: JointState,
    ) -> None:
        """Store one timestamped joint state by joint name."""

        self.latest_joint_stamp_ns = (
            ros_stamp_to_nanoseconds(
                message.header.stamp
            )
        )

        positions = {
            name: float(value)
            for name, value in zip(
                message.name,
                message.position,
            )
        }

        velocities = {
            name: float(value)
            for name, value in zip(
                message.name,
                message.velocity,
            )
        }

        self.latest_joint_state = {
            name: {
                "position": positions.get(
                    name,
                    float("nan"),
                ),
                "velocity": velocities.get(
                    name,
                    float("nan"),
                ),
            }
            for name in message.name
        }

    def spin_for(
        self,
        duration_seconds: float,
    ) -> None:
        """Process callbacks for a bounded wall-clock duration."""

        deadline = (
            time.monotonic()
            + duration_seconds
        )

        while time.monotonic() < deadline:
            rclpy.spin_once(
                self,
                timeout_sec=0.01,
            )

    def drain_paused_callbacks(self) -> None:
        """Process topic messages remaining from an earlier step batch.

        While MuJoCo is paused, no new physics messages should be generated.
        Processing callbacks for a short period therefore establishes a
        synchronized baseline.
        """

        self.spin_for(0.25)

    def discover_service(
        self,
        suffix: str,
        expected_type: str,
    ) -> str | None:
        """Find one service by suffix and exact ROS interface type."""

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
            f"Service discovery failed for {suffix}: "
            f"{matches}"
        )

        return None

    def call_service(
        self,
        client: Any,
        request: Any,
        timeout_seconds: float,
    ) -> Any | None:
        """Call one service while processing ROS callbacks."""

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
                timeout_sec=0.01,
            )

        if not future.done():
            print(
                "Service call timed out after "
                f"{timeout_seconds:.1f} seconds."
            )

            return None

        try:
            return future.result()

        except Exception as error:
            print(
                "Service call failed:",
                type(error).__name__,
                error,
            )

            return None

    def wait_for_clock(
        self,
        target_time_ns: int,
        timeout_seconds: float,
    ) -> bool:
        """Wait until /clock reaches the expected step-completion time."""

        deadline = (
            time.monotonic()
            + timeout_seconds
        )

        while time.monotonic() < deadline:
            if (
                self.latest_clock_ns is not None
                and self.latest_clock_ns
                >= target_time_ns
            ):
                return True

            rclpy.spin_once(
                self,
                timeout_sec=0.01,
            )

        return False

    def wait_for_joint_state(
        self,
        target_time_ns: int,
        timeout_seconds: float,
    ) -> bool:
        """Wait until /joint_states reaches the expected simulation time."""

        deadline = (
            time.monotonic()
            + timeout_seconds
        )

        while time.monotonic() < deadline:
            if (
                self.latest_joint_stamp_ns is not None
                and self.latest_joint_stamp_ns
                >= target_time_ns
            ):
                return True

            rclpy.spin_once(
                self,
                timeout_sec=0.01,
            )

        return False

    def copy_joint_state(
        self,
    ) -> dict[str, dict[str, float]]:
        """Create an independent copy of the newest synchronized state."""

        return {
            name: dict(values)
            for name, values
            in self.latest_joint_state.items()
        }


def compare_joint_states(
    first: dict[str, dict[str, float]],
    second: dict[str, dict[str, float]],
) -> dict[str, Any]:
    """Compare two named and timestamp-synchronized joint states."""

    first_names = set(first)
    second_names = set(second)

    common_names = sorted(
        first_names & second_names
    )

    maximum_position_difference = 0.0
    maximum_velocity_difference = 0.0
    all_values_finite = True

    for joint_name in common_names:
        values = [
            first[joint_name]["position"],
            second[joint_name]["position"],
            first[joint_name]["velocity"],
            second[joint_name]["velocity"],
        ]

        if not all(
            math.isfinite(value)
            for value in values
        ):
            all_values_finite = False
            continue

        maximum_position_difference = max(
            maximum_position_difference,
            abs(
                first[joint_name]["position"]
                - second[joint_name]["position"]
            ),
        )

        maximum_velocity_difference = max(
            maximum_velocity_difference,
            abs(
                first[joint_name]["velocity"]
                - second[joint_name]["velocity"]
            ),
        )

    return {
        "same_joint_names": (
            first_names == second_names
        ),
        "joint_count": len(common_names),
        "all_values_finite": (
            all_values_finite
        ),
        "maximum_position_difference": (
            maximum_position_difference
        ),
        "maximum_velocity_difference": (
            maximum_velocity_difference
        ),
    }


def create_reset_request() -> ResetWorld.Request:
    """Create a reset request for the captured startup state."""

    request = ResetWorld.Request()
    request.keyframe = ""

    return request


def execute_synchronized_step_batch(
    validator: SimulationControlValidator,
    step_client: Any,
    step_count: int,
    label: str,
) -> dict[str, Any]:
    """Execute a step batch and wait for matching state publications."""

    # Process all topic callbacks left from earlier operations.
    validator.drain_paused_callbacks()

    baseline_clock_ns = (
        validator.latest_clock_ns
    )

    if baseline_clock_ns is None:
        return {
            "label": label,
            "success": False,
            "reason": "No clock baseline was available.",
        }

    request = StepSimulation.Request()
    request.steps = int(step_count)

    response = validator.call_service(
        step_client,
        request,
        30.0,
    )

    expected_final_clock_ns = (
        baseline_clock_ns
        + int(step_count)
        * PHYSICS_TIMESTEP_NS
    )

    clock_synchronized = (
        validator.wait_for_clock(
            expected_final_clock_ns,
            10.0,
        )
    )

    joint_state_synchronized = (
        validator.wait_for_joint_state(
            expected_final_clock_ns,
            10.0,
        )
    )

    actual_final_clock_ns = (
        validator.latest_clock_ns
    )

    actual_joint_stamp_ns = (
        validator.latest_joint_stamp_ns
    )

    exact_clock_delta = (
        actual_final_clock_ns is not None
        and actual_final_clock_ns
        - baseline_clock_ns
        == step_count
        * PHYSICS_TIMESTEP_NS
    )

    return {
        "label": label,
        "success": (
            service_succeeded(response)
            and clock_synchronized
            and joint_state_synchronized
            and exact_clock_delta
        ),
        "service_success": (
            service_succeeded(response)
        ),
        "service_message": getattr(
            response,
            "message",
            "",
        ),
        "step_count": step_count,
        "baseline_clock_ns": (
            baseline_clock_ns
        ),
        "expected_final_clock_ns": (
            expected_final_clock_ns
        ),
        "actual_final_clock_ns": (
            actual_final_clock_ns
        ),
        "actual_clock_delta_ns": (
            None
            if actual_final_clock_ns is None
            else actual_final_clock_ns
            - baseline_clock_ns
        ),
        "expected_clock_delta_ns": (
            step_count
            * PHYSICS_TIMESTEP_NS
        ),
        "clock_synchronized": (
            clock_synchronized
        ),
        "joint_state_synchronized": (
            joint_state_synchronized
        ),
        "joint_state_stamp_ns": (
            actual_joint_stamp_ns
        ),
        "joint_state": (
            validator.copy_joint_state()
        ),
    }


# --------------------------------------------------------------------
# Start the validator node.
# --------------------------------------------------------------------

rclpy.init()

validator = SimulationControlValidator()

checks: dict[str, bool] = {}
details: dict[str, Any] = {}

# Process initial graph and topic discovery.
validator.spin_for(1.0)

checks["initial_clock_received"] = (
    validator.latest_clock_ns is not None
)

checks["initial_joint_state_received"] = (
    bool(validator.latest_joint_state)
)

# --------------------------------------------------------------------
# Discover the installed private service paths.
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
    # ---------------------------------------------------------------
    # Running-state validation
    # ---------------------------------------------------------------

    resume_request = SetPause.Request()
    resume_request.paused = False

    resume_response = validator.call_service(
        set_pause_client,
        resume_request,
        5.0,
    )

    checks["resume_success"] = (
        service_succeeded(
            resume_response
        )
    )

    validator.spin_for(0.10)

    running_clock_before = (
        validator.latest_clock_ns
    )

    validator.spin_for(0.30)

    running_clock_after = (
        validator.latest_clock_ns
    )

    checks["clock_advances_while_running"] = (
        running_clock_before is not None
        and running_clock_after is not None
        and running_clock_after
        > running_clock_before
    )

    # The step service must reject requests while physics is running.
    invalid_step_request = (
        StepSimulation.Request()
    )

    invalid_step_request.steps = 1

    invalid_step_response = (
        validator.call_service(
            step_simulation_client,
            invalid_step_request,
            5.0,
        )
    )

    checks["step_rejected_while_running"] = (
        invalid_step_response is not None
        and not service_succeeded(
            invalid_step_response
        )
    )

    details["running_step_message"] = (
        getattr(
            invalid_step_response,
            "message",
            "",
        )
    )

    # ---------------------------------------------------------------
    # Pause validation
    # ---------------------------------------------------------------

    pause_request = SetPause.Request()
    pause_request.paused = True

    pause_response = validator.call_service(
        set_pause_client,
        pause_request,
        5.0,
    )

    checks["pause_success"] = (
        service_succeeded(
            pause_response
        )
    )

    validator.drain_paused_callbacks()

    paused_clock_before = (
        validator.latest_clock_ns
    )

    validator.spin_for(0.30)

    paused_clock_after = (
        validator.latest_clock_ns
    )

    checks["clock_frozen_while_paused"] = (
        paused_clock_before is not None
        and paused_clock_after is not None
        and paused_clock_before
        == paused_clock_after
    )

    # ---------------------------------------------------------------
    # Exact one-step validation
    # ---------------------------------------------------------------

    one_step_reset_response = (
        validator.call_service(
            reset_world_client,
            create_reset_request(),
            10.0,
        )
    )

    checks["one_step_reset_success"] = (
        service_succeeded(
            one_step_reset_response
        )
    )

    one_step_result = (
        execute_synchronized_step_batch(
            validator,
            step_simulation_client,
            1,
            "one_step",
        )
    )

    details["one_step_result"] = {
        key: value
        for key, value in one_step_result.items()
        if key != "joint_state"
    }

    checks["one_step_service_success"] = bool(
        one_step_result.get(
            "service_success",
            False,
        )
    )

    checks["one_step_clock_exact"] = (
        one_step_result.get(
            "actual_clock_delta_ns"
        )
        == PHYSICS_TIMESTEP_NS
    )

    checks["one_step_state_synchronized"] = (
        bool(
            one_step_result.get(
                "clock_synchronized",
                False,
            )
        )
        and bool(
            one_step_result.get(
                "joint_state_synchronized",
                False,
            )
        )
    )

    # ---------------------------------------------------------------
    # First deterministic 100-step run
    # ---------------------------------------------------------------

    first_reset_response = (
        validator.call_service(
            reset_world_client,
            create_reset_request(),
            10.0,
        )
    )

    checks["first_reset_success"] = (
        service_succeeded(
            first_reset_response
        )
    )

    first_run = (
        execute_synchronized_step_batch(
            validator,
            step_simulation_client,
            DETERMINISTIC_STEP_COUNT,
            "first_100_step_run",
        )
    )

    details["first_run"] = {
        key: value
        for key, value in first_run.items()
        if key != "joint_state"
    }

    checks["first_100_steps_success"] = bool(
        first_run.get(
            "service_success",
            False,
        )
    )

    checks["first_100_step_clock_exact"] = (
        first_run.get(
            "actual_clock_delta_ns"
        )
        == (
            DETERMINISTIC_STEP_COUNT
            * PHYSICS_TIMESTEP_NS
        )
    )

    checks["first_state_synchronized"] = (
        bool(
            first_run.get(
                "clock_synchronized",
                False,
            )
        )
        and bool(
            first_run.get(
                "joint_state_synchronized",
                False,
            )
        )
    )

    # ---------------------------------------------------------------
    # Second deterministic 100-step run
    # ---------------------------------------------------------------

    second_reset_response = (
        validator.call_service(
            reset_world_client,
            create_reset_request(),
            10.0,
        )
    )

    checks["second_reset_success"] = (
        service_succeeded(
            second_reset_response
        )
    )

    second_run = (
        execute_synchronized_step_batch(
            validator,
            step_simulation_client,
            DETERMINISTIC_STEP_COUNT,
            "second_100_step_run",
        )
    )

    details["second_run"] = {
        key: value
        for key, value in second_run.items()
        if key != "joint_state"
    }

    checks["second_100_steps_success"] = bool(
        second_run.get(
            "service_success",
            False,
        )
    )

    checks["second_100_step_clock_exact"] = (
        second_run.get(
            "actual_clock_delta_ns"
        )
        == (
            DETERMINISTIC_STEP_COUNT
            * PHYSICS_TIMESTEP_NS
        )
    )

    checks["second_state_synchronized"] = (
        bool(
            second_run.get(
                "clock_synchronized",
                False,
            )
        )
        and bool(
            second_run.get(
                "joint_state_synchronized",
                False,
            )
        )
    )

    # ---------------------------------------------------------------
    # Deterministic-state comparison
    # ---------------------------------------------------------------

    comparison = compare_joint_states(
        first_run.get(
            "joint_state",
            {},
        ),
        second_run.get(
            "joint_state",
            {},
        ),
    )

    details["deterministic_comparison"] = (
        comparison
    )

    checks["deterministic_joint_names"] = (
        comparison["same_joint_names"]
        and comparison["joint_count"] == 23
    )

    checks["deterministic_values_finite"] = (
        comparison["all_values_finite"]
    )

    checks["deterministic_joint_positions"] = (
        comparison[
            "maximum_position_difference"
        ]
        <= 1.0e-9
    )

    checks["deterministic_joint_velocities"] = (
        comparison[
            "maximum_velocity_difference"
        ]
        <= 1.0e-8
    )

    # ---------------------------------------------------------------
    # Restore startup state and resume normal operation
    # ---------------------------------------------------------------

    final_reset_response = (
        validator.call_service(
            reset_world_client,
            create_reset_request(),
            10.0,
        )
    )

    checks["final_reset_success"] = (
        service_succeeded(
            final_reset_response
        )
    )

    validator.drain_paused_callbacks()

    final_clock_before_resume = (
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
        service_succeeded(
            final_resume_response
        )
    )

    validator.spin_for(0.35)

    final_clock_after_resume = (
        validator.latest_clock_ns
    )

    checks["clock_advances_after_resume"] = (
        final_clock_before_resume is not None
        and final_clock_after_resume is not None
        and final_clock_after_resume
        > final_clock_before_resume
    )

    details["final_clock_before_resume"] = (
        final_clock_before_resume
    )

    details["final_clock_after_resume"] = (
        final_clock_after_resume
    )

else:
    for check_name in (
        "resume_success",
        "clock_advances_while_running",
        "step_rejected_while_running",
        "pause_success",
        "clock_frozen_while_paused",
        "one_step_reset_success",
        "one_step_service_success",
        "one_step_clock_exact",
        "one_step_state_synchronized",
        "first_reset_success",
        "first_100_steps_success",
        "first_100_step_clock_exact",
        "first_state_synchronized",
        "second_reset_success",
        "second_100_steps_success",
        "second_100_step_clock_exact",
        "second_state_synchronized",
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
# Create the final report.
# --------------------------------------------------------------------

section_passed = all(
    checks.values()
)

report = {
    "section": "00-06.17",
    "validator": "timestamp_synchronized_v2",
    "status": (
        "passed"
        if section_passed
        else "failed"
    ),
    "physics_timestep_seconds": (
        PHYSICS_TIMESTEP_SECONDS
    ),
    "deterministic_step_count": (
        DETERMINISTIC_STEP_COUNT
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
print("SECTION 00-06.17 SYNCHRONIZED SIMULATION CONTROL AUDIT")
print("=" * 78)

for check_name, check_passed in (
    checks.items()
):
    print(
        f"{check_name:43s}: "
        f"{'PASS' if check_passed else 'FAIL'}"
    )

print()
print("Details:")

for detail_name, detail_value in (
    details.items()
):
    print(
        f"  {detail_name}: {detail_value}"
    )

print()
print("Report:", REPORT_PATH)

if section_passed:
    print()
    print(
        "RESULT: Section 00-06.17 synchronized audit PASSED."
    )

else:
    print()
    print(
        "RESULT: Section 00-06.17 synchronized audit FAILED."
    )

validator.destroy_node()

if rclpy.ok():
    rclpy.shutdown()
