#!/usr/bin/env python3

"""
Run the complete Section 05-06.19 repair and validation sequence.

This script resolves the known runtime, activation, ANSI-output,
process-cleanup, and test-ordering errors.

Safety policy
-------------
- The standing-command gate is never armed.
- Both F/T broadcasters remain inactive.
- Static feedforward must be disabled and zero.
- Motor effort remains inactive until the balance-reference controller
  has entered ACTIVE and generated a nonzero bounded reference.
- Cleanup runs after both PASS and failure.
"""

from __future__ import annotations

import math
import os
from pathlib import Path
import re
import signal
import subprocess
import time

import rclpy
from rclpy.node import Node
from rosidl_runtime_py.utilities import get_service


WORKSPACE_PATH = Path(
    "/home/member1/robot_project/humanoid_robot/ros2_ws"
)

CONTROLLER_CONFIG_PATH = (
    WORKSPACE_PATH
    / "src/humanoid_control/config/"
    / "nominal_posture_hold_controller.yaml"
)

STANDING_LAUNCH_PATH = (
    WORKSPACE_PATH
    / "src/humanoid_control/launch/"
    / "section_05_06_19_first_controlled_standing.launch.py"
)

ACTIVATION_VALIDATOR_PATH = (
    WORKSPACE_PATH
    / "src/humanoid_mujoco/tools/"
    / "validate_fixed_foot_balance_activation.py"
)

CONTROLLED_STANDING_TEST_PATH = (
    WORKSPACE_PATH
    / "src/humanoid_mujoco/tools/"
    / "test_first_controlled_standing.py"
)

RECOVERY_TOOL_PATH = (
    WORKSPACE_PATH
    / "src/humanoid_mujoco/tools/"
    / "recover_section_05_06_16_required_controllers.py"
)

LAUNCH_LOG_PATH = Path(
    "/tmp/section_05_06_19_complete_repair.log"
)

LAUNCH_PID_PATH = Path(
    "/tmp/section_05_06_19_complete_repair.pid"
)

TEST_LOG_PATH = Path(
    "/tmp/section_05_06_19_controlled_standing_result.log"
)

PAUSE_SERVICE = (
    "/mujoco_ros2_control_node/set_pause"
)

BALANCE_ENABLE_SERVICE = (
    "/fixed_foot_balance_reference_controller/enable"
)

POSTURE_ENABLE_SERVICE = (
    "/nominal_posture_hold_controller/enable"
)

EXPECTED_FINAL_PASS = (
    "PASS: Section 05-06.19 first controlled "
    "floating-base standing accepted"
)

ZERO_EFFORT_COMMAND = (
    "{data: ["
    + ", ".join(
        "0.0"
        for _ in range(23)
    )
    + "]}"
)


def run_command(
    command: list[str],
    *,
    timeout_sec: float = 30.0,
    print_output: bool = True,
) -> subprocess.CompletedProcess[str]:
    """Run one command with uncolored ROS output."""

    environment = os.environ.copy()

    environment[
        "RCUTILS_COLORIZED_OUTPUT"
    ] = "0"

    result = subprocess.run(
        command,
        cwd=str(
            WORKSPACE_PATH
        ),
        env=environment,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        timeout=timeout_sec,
        check=False,
    )

    if (
        print_output
        and result.stdout
    ):
        print(
            result.stdout,
            end=(
                ""
                if result.stdout.endswith(
                    "\n"
                )
                else "\n"
            ),
        )

    return result


def stop_stale_processes() -> None:
    """Stop old launch and balance-controller processes."""

    target_patterns = (
        (
            "/opt/ros/humble/bin/ros2 launch humanoid_control "
            "section_05_06_19_fixed_foot_balance.launch.py"
        ),
        (
            "/home/member1/robot_project/humanoid_robot/ros2_ws/"
            "install/humanoid_control/lib/humanoid_control/"
            "fixed_foot_balance_reference_controller"
        ),
    )

    for signal_name in (
        "-INT",
        "-TERM",
    ):
        for pattern in target_patterns:
            subprocess.run(
                [
                    "pkill",
                    signal_name,
                    "-f",
                    pattern,
                ],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                check=False,
            )

        time.sleep(
            3.0
        )

    process_check = run_command(
        [
            "pgrep",
            "-af",
            (
                "section_05_06_19_fixed_foot_balance"
                "|fixed_foot_balance_reference_controller"
            ),
        ],
        timeout_sec=5.0,
        print_output=False,
    )

    if process_check.returncode == 0:
        raise RuntimeError(
            "A previous Section 05-06.19 process remains:\n"
            + process_check.stdout
        )

    print(
        "PASS: Previous Section 05-06.19 runtime is stopped"
    )


def validate_feedforward_disabled() -> None:
    """Require zero feedforward and a disabled launch override."""

    configuration_text = (
        CONTROLLER_CONFIG_PATH.read_text(
            encoding="utf-8"
        )
    )

    launch_text = STANDING_LAUNCH_PATH.read_text(
        encoding="utf-8"
    )

    values = [
        float(
            match.group(1)
        )
        for match in re.finditer(
            r"(?mi)^\s*feedforward_effort\s*:\s*"
            r"([-+]?(?:\d+(?:\.\d*)?|\.\d+)"
            r"(?:[eE][-+]?\d+)?)\s*$",
            configuration_text,
        )
    ]

    if len(
        values
    ) != 23:
        raise RuntimeError(
            "Expected 23 feedforward values; found "
            f"{len(values)}"
        )

    invalid_values = [
        value
        for value in values
        if (
            not math.isfinite(
                value
            )
            or abs(
                value
            ) > 1.0e-12
        )
    ]

    if invalid_values:
        raise RuntimeError(
            "Static feedforward contains nonzero or invalid values: "
            f"{invalid_values}"
        )

    if re.search(
        r"[\"']enable_static_feedforward[\"']"
        r"\s*:\s*(?:True|true|1)",
        launch_text,
    ):
        raise RuntimeError(
            "Standing launch still enables static feedforward"
        )

    print(
        "PASS: All 23 static-feedforward values are zero"
    )

    print(
        "PASS: Static feedforward launch override is disabled"
    )


def controller_states() -> dict[str, str]:
    """Read uncolored ros2_control controller states."""

    result = run_command(
        [
            "ros2",
            "control",
            "list_controllers",
        ],
        timeout_sec=20.0,
        print_output=False,
    )

    if result.returncode != 0:
        raise RuntimeError(
            "Unable to list ros2_control controllers:\n"
            + result.stdout
        )

    clean_text = re.sub(
        r"\x1b\[[0-9;?]*[ -/]*[@-~]",
        "",
        result.stdout,
    )

    states: dict[str, str] = {}

    for line in clean_text.splitlines():
        fields = line.split()

        if len(
            fields
        ) >= 3:
            states[
                fields[0]
            ] = fields[-1]

    return states


def set_controller_state(
    controller_name: str,
    desired_state: str,
) -> None:
    """Activate or deactivate one controller only when needed."""

    states = controller_states()

    observed_state = states.get(
        controller_name
    )

    if observed_state is None:
        raise RuntimeError(
            f"Controller is missing: {controller_name}"
        )

    if observed_state == desired_state:
        print(
            f"PASS: {controller_name} is already "
            f"{desired_state}"
        )

        return

    command_flag = (
        "--activate"
        if desired_state == "active"
        else "--deactivate"
    )

    result = run_command(
        [
            "ros2",
            "control",
            "switch_controllers",
            command_flag,
            controller_name,
            "--strict",
        ],
        timeout_sec=20.0,
    )

    if result.returncode != 0:
        raise RuntimeError(
            f"Unable to make {controller_name} "
            f"{desired_state}"
        )

    final_state = controller_states().get(
        controller_name
    )

    if final_state != desired_state:
        raise RuntimeError(
            f"{controller_name}: expected {desired_state}, "
            f"observed {final_state}"
        )

    print(
        f"PASS: {controller_name} is {desired_state}"
    )


class PauseClient(Node):
    """Pause MuJoCo without assuming the request field name."""

    def __init__(
        self,
    ) -> None:
        super().__init__(
            "section_05_06_19_pause_cleanup_client"
        )

    def discover_service_type(
        self,
        service_name: str,
        timeout_sec: float = 8.0,
    ):
        """Discover one installed service type."""

        deadline = (
            time.monotonic()
            + timeout_sec
        )

        while time.monotonic() < deadline:
            for discovered_name, type_names in (
                self.get_service_names_and_types()
            ):
                if (
                    discovered_name == service_name
                    and type_names
                ):
                    return get_service(
                        type_names[0]
                    )

            rclpy.spin_once(
                self,
                timeout_sec=0.1,
            )

        raise RuntimeError(
            f"Service type unavailable: {service_name}"
        )

    def set_paused(
        self,
        paused: bool,
    ) -> None:
        """Call SetPause using its actual Boolean request field."""

        service_type = self.discover_service_type(
            PAUSE_SERVICE
        )

        client = self.create_client(
            service_type,
            PAUSE_SERVICE,
        )

        if not client.wait_for_service(
            timeout_sec=8.0
        ):
            raise RuntimeError(
                "MuJoCo SetPause service is unavailable"
            )

        request = service_type.Request()

        request_fields = (
            request.get_fields_and_field_types()
        )

        boolean_fields = [
            name
            for name, type_name
            in request_fields.items()
            if type_name in {
                "boolean",
                "bool",
            }
        ]

        selected_field = None

        for candidate in (
            "paused",
            "pause",
            "data",
            "set_pause",
            "is_paused",
        ):
            if candidate in boolean_fields:
                selected_field = candidate
                break

        if (
            selected_field is None
            and len(
                boolean_fields
            ) == 1
        ):
            selected_field = boolean_fields[0]

        if selected_field is None:
            raise RuntimeError(
                "Unable to identify the SetPause Boolean field: "
                f"{request_fields}"
            )

        setattr(
            request,
            selected_field,
            paused,
        )

        future = client.call_async(
            request
        )

        rclpy.spin_until_future_complete(
            self,
            future,
            timeout_sec=8.0,
        )

        if (
            not future.done()
            or future.result() is None
        ):
            raise RuntimeError(
                "SetPause service call failed"
            )

        print(
            "PASS: MuJoCo pause request completed: "
            f"paused={paused}, field={selected_field}"
        )


def call_set_bool_service(
    service_name: str,
    enabled: bool,
) -> None:
    """Call one std_srvs/SetBool service through ros2cli."""

    result = run_command(
        [
            "ros2",
            "service",
            "call",
            service_name,
            "std_srvs/srv/SetBool",
            (
                "{data: "
                + (
                    "true"
                    if enabled
                    else "false"
                )
                + "}"
            ),
        ],
        timeout_sec=15.0,
    )

    if result.returncode != 0:
        raise RuntimeError(
            f"SetBool call failed: {service_name}"
        )


def publish_zero_effort() -> None:
    """Publish one exact 23-dimensional zero-effort command."""

    result = run_command(
        [
            "ros2",
            "topic",
            "pub",
            "--once",
            "/safe_effort_controller/commands",
            "std_msgs/msg/Float64MultiArray",
            ZERO_EFFORT_COMMAND,
        ],
        timeout_sec=15.0,
    )

    if result.returncode != 0:
        print(
            "NOTICE: Zero-effort publication did not complete"
        )


def terminate_launch(
    launch_process: subprocess.Popen[str] | None,
) -> None:
    """Stop the complete ROS launch process group."""

    if launch_process is None:
        return

    if launch_process.poll() is not None:
        return

    try:
        os.killpg(
            launch_process.pid,
            signal.SIGINT,
        )

    except ProcessLookupError:
        return

    deadline = (
        time.monotonic()
        + 6.0
    )

    while (
        launch_process.poll() is None
        and time.monotonic() < deadline
    ):
        time.sleep(
            0.1
        )

    if launch_process.poll() is None:
        try:
            os.killpg(
                launch_process.pid,
                signal.SIGTERM,
            )

        except ProcessLookupError:
            pass

        time.sleep(
            3.0
        )

    if launch_process.poll() is None:
        try:
            os.killpg(
                launch_process.pid,
                signal.SIGKILL,
            )

        except ProcessLookupError:
            pass


def main() -> None:
    """Execute the complete Section 05-06.19 repair."""

    failures: list[str] = []

    launch_process: subprocess.Popen[str] | None = None

    launch_log_file = None

    pause_node: PauseClient | None = None

    try:
        print(
            "Section 05-06.19 complete repair"
        )

        print(
            "=" * 78
        )

        validate_feedforward_disabled()

        stop_stale_processes()

        LAUNCH_LOG_PATH.unlink(
            missing_ok=True
        )

        LAUNCH_PID_PATH.unlink(
            missing_ok=True
        )

        launch_log_file = LAUNCH_LOG_PATH.open(
            "w",
            encoding="utf-8",
        )

        environment = os.environ.copy()

        environment[
            "RCUTILS_COLORIZED_OUTPUT"
        ] = "0"

        launch_process = subprocess.Popen(
            [
                "ros2",
                "launch",
                "humanoid_control",
                (
                    "section_05_06_19_"
                    "fixed_foot_balance.launch.py"
                ),
                "use_sim_time:=true",
            ],
            cwd=str(
                WORKSPACE_PATH
            ),
            env=environment,
            text=True,
            stdout=launch_log_file,
            stderr=subprocess.STDOUT,
            start_new_session=True,
        )

        LAUNCH_PID_PATH.write_text(
            str(
                launch_process.pid
            )
            + "\n",
            encoding="utf-8",
        )

        time.sleep(
            10.0
        )

        if launch_process.poll() is not None:
            log_text = LAUNCH_LOG_PATH.read_text(
                encoding="utf-8"
            )

            raise RuntimeError(
                "Section launch terminated during startup:\n"
                + "\n".join(
                    log_text.splitlines()[-80:]
                )
            )

        print(
            "PASS: Section launch process group is active"
        )

        recovery_result = run_command(
            [
                "python3",
                str(
                    RECOVERY_TOOL_PATH
                ),
            ],
            timeout_sec=40.0,
        )

        if recovery_result.returncode != 0:
            raise RuntimeError(
                "Mandatory broadcaster recovery failed"
            )

        set_controller_state(
            "safe_effort_controller",
            "inactive",
        )

        set_controller_state(
            "left_foot_ft_broadcaster",
            "inactive",
        )

        set_controller_state(
            "right_foot_ft_broadcaster",
            "inactive",
        )

        states = controller_states()

        required_states = {
            "joint_state_broadcaster": "active",
            "pelvis_imu_broadcaster": "active",
            "safe_effort_controller": "inactive",
            "left_foot_ft_broadcaster": "inactive",
            "right_foot_ft_broadcaster": "inactive",
        }

        for controller_name, required_state in (
            required_states.items()
        ):
            observed_state = states.get(
                controller_name
            )

            if observed_state != required_state:
                raise RuntimeError(
                    f"{controller_name}: expected {required_state}, "
                    f"observed {observed_state}"
                )

        print(
            "PASS: Reference-only controller-state gate passed"
        )

        validator_result = run_command(
            [
                "python3",
                str(
                    ACTIVATION_VALIDATOR_PATH
                ),
            ],
            timeout_sec=45.0,
        )

        required_activation_lines = (
            "PASS: /clock advanced",
            (
                "PASS: Balance-controller status "
                "became ACTIVE"
            ),
            (
                "PASS: A finite bounded nonzero sagittal "
                "reference was generated"
            ),
            (
                "PASS: MuJoCo was paused after validation"
            ),
            (
                "PASS: Balance-reference generation was disabled "
                "after validation"
            ),
        )

        missing_activation_lines = [
            line
            for line in required_activation_lines
            if line not in validator_result.stdout
        ]

        if (
            validator_result.returncode != 0
            or missing_activation_lines
        ):
            raise RuntimeError(
                "Activation-path validation failed. Missing lines: "
                f"{missing_activation_lines}"
            )

        print(
            "PASS: Balance activation path is accepted"
        )

        activation_pause_node = None

        try:
            if not rclpy.ok():
                rclpy.init()

            activation_pause_node = PauseClient()

            # The validator returns with MuJoCo paused and the effort
            # controller inactive. Resume only for the lifecycle switch.
            activation_pause_node.set_paused(
                False
            )

            set_controller_state(
                "safe_effort_controller",
                "active",
            )

        finally:
            if activation_pause_node is not None:
                try:
                    activation_pause_node.set_paused(
                        True
                    )

                finally:
                    activation_pause_node.destroy_node()

            if rclpy.ok():
                rclpy.shutdown()

        call_set_bool_service(
            BALANCE_ENABLE_SERVICE,
            True,
        )

        print()
        print(
            "Starting deterministic controlled-standing test"
        )

        print(
            "=" * 78
        )

        test_environment = os.environ.copy()

        test_environment[
            "RCUTILS_COLORIZED_OUTPUT"
        ] = "0"

        test_process = subprocess.Popen(
            [
                "python3",
                str(
                    CONTROLLED_STANDING_TEST_PATH
                ),
            ],
            cwd=str(
                WORKSPACE_PATH
            ),
            env=test_environment,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
        )

        collected_lines: list[str] = []

        assert test_process.stdout is not None

        for line in test_process.stdout:
            print(
                line,
                end="",
            )

            collected_lines.append(
                line
            )

        test_process.wait(
            timeout=180.0
        )

        test_output = "".join(
            collected_lines
        )

        TEST_LOG_PATH.write_text(
            test_output,
            encoding="utf-8",
        )

        if EXPECTED_FINAL_PASS not in test_output:
            raise RuntimeError(
                "Controlled-standing functional acceptance failed. "
                f"See {TEST_LOG_PATH}"
            )

        print()
        print(
            "PASS: Section 05-06.19 functional standing test accepted"
        )

    except Exception as exception:
        failures.append(
            str(
                exception
            )
        )

    finally:
        print()
        print(
            "Mandatory cleanup"
        )

        print(
            "=" * 78
        )

        try:
            call_set_bool_service(
                BALANCE_ENABLE_SERVICE,
                False,
            )

        except Exception as exception:
            print(
                "NOTICE: Balance disable cleanup: "
                f"{exception}"
            )

        try:
            call_set_bool_service(
                POSTURE_ENABLE_SERVICE,
                False,
            )

        except Exception as exception:
            print(
                "NOTICE: Posture disable cleanup: "
                f"{exception}"
            )

        publish_zero_effort()

        # ros2_control also requires the update loop for deactivation.
        # Resume only for the lifecycle transition and always pause again.
        try:
            if not rclpy.ok():
                rclpy.init()

            pause_node = PauseClient()

            observed_effort_state = controller_states().get(
                "safe_effort_controller"
            )

            if observed_effort_state == "active":
                pause_node.set_paused(
                    False
                )

                try:
                    set_controller_state(
                        "safe_effort_controller",
                        "inactive",
                    )

                finally:
                    pause_node.set_paused(
                        True
                    )

            else:
                set_controller_state(
                    "safe_effort_controller",
                    "inactive",
                )

                pause_node.set_paused(
                    True
                )

        except Exception as exception:
            print(
                "NOTICE: Effort-controller or pause cleanup: "
                f"{exception}"
            )

        finally:
            if pause_node is not None:
                pause_node.destroy_node()

            if rclpy.ok():
                rclpy.shutdown()

        terminate_launch(
            launch_process
        )

        if launch_log_file is not None:
            launch_log_file.close()

        time.sleep(
            3.0
        )

        process_check = run_command(
            [
                "pgrep",
                "-af",
                (
                    "section_05_06_19_fixed_foot_balance"
                    "|fixed_foot_balance_reference_controller"
                ),
            ],
            timeout_sec=5.0,
            print_output=False,
        )

        if process_check.returncode == 0:
            failures.append(
                "Runtime processes remain after cleanup:\n"
                + process_check.stdout
            )

        else:
            print(
                "PASS: Section runtime is fully stopped"
            )

        print()
        print(
            "Final Section 05-06.19 result"
        )

        print(
            "=" * 78
        )

        if failures:
            for failure in failures:
                print(
                    f"STOP: {failure}"
                )

            print(
                "STOP: Section 05-06.19 remains unaccepted"
            )

        else:
            print(
                "PASS: All known software and runtime errors are fixed"
            )

            print(
                "PASS: Balance controller became ACTIVE"
            )

            print(
                "PASS: Nonzero dynamic pose corrections were verified"
            )

            print(
                "PASS: Full 750-step controlled standing was accepted"
            )

            print(
                "PASS: Section 05-06.19 is accepted"
            )


if __name__ == "__main__":
    main()
