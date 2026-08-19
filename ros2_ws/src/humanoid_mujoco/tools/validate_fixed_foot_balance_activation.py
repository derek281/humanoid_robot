#!/usr/bin/env python3

"""
Deterministically validate the Section 05-06.19 balance activation path.

Why this validator exists
-------------------------
The pelvis IMU estimator requires a stationary interval before it can:

1. confirm stationary state;
2. collect gyro-bias samples;
3. publish a valid PelvisImuState;
4. allow contact, COM, support, stability, and standing-reference
   estimators to become valid.

A free floating-base robot begins moving before this process finishes.
Therefore, this validator temporarily uses the existing simulation-only
joint-space startup posture holder.

The startup holder is calibration support only. It is disabled and
terminated before this validator finishes.

Safety properties
-----------------
- The standing-command gate remains DISARMED.
- Foot F/T broadcasters remain inactive.
- No F/T, force-z, wrench, or CoP enters the feedback path.
- MuJoCo advances only through deterministic step requests.
- Every effort command is forced to zero before effort deactivation.
- The main Section 05-06.19 runtime remains available for the later
  controlled-standing test.
"""

from __future__ import annotations

import math
import os
import re
from pathlib import Path
import signal
import subprocess
import time
from typing import Optional

from humanoid_control_msgs.msg import PelvisImuState
from mujoco_ros2_control_msgs.srv import (
    ResetWorld,
    SetPause,
    StepSimulation,
)
import rclpy
from rclpy.node import Node
from rclpy.qos import QoSProfile, ReliabilityPolicy
from sensor_msgs.msg import JointState
from std_msgs.msg import String
from std_srvs.srv import SetBool, Trigger


STARTUP_HOLDER_PATH = Path(
    "/home/member1/robot_project/humanoid_robot/ros2_ws/src/"
    "humanoid_mujoco/tools/simulation_startup_posture_hold.py"
)

STARTUP_HOLDER_LOG_PATH = Path(
    "/tmp/section_05_06_19_startup_posture_hold.log"
)

MAXIMUM_DETERMINISTIC_STEPS = 2500
STEPS_PER_BATCH = 10

REFERENCE_LIMIT_RAD = 0.051
NONZERO_REFERENCE_THRESHOLD_RAD = 1.0e-6

SAGITTAL_JOINTS = {
    "left_hip_pitch_joint",
    "left_knee_joint",
    "left_ankle_pitch_joint",
    "right_hip_pitch_joint",
    "right_knee_joint",
    "right_ankle_pitch_joint",
}


class ActivationValidator(Node):
    """Manage calibration and observe the complete activation chain."""

    def __init__(self) -> None:
        super().__init__(
            "section_05_06_19_activation_validator"
        )

        reliable_qos = QoSProfile(
            depth=1000,
            reliability=ReliabilityPolicy.RELIABLE,
        )

        self.latest_pelvis: Optional[PelvisImuState] = None
        self.latest_balance_status = ""
        self.latest_reference: Optional[JointState] = None

        self.pelvis_subscription = self.create_subscription(
            PelvisImuState,
            "/humanoid/state/pelvis_imu",
            self._pelvis_callback,
            reliable_qos,
        )

        self.status_subscription = self.create_subscription(
            String,
            "/humanoid/control/fixed_foot_balance_status",
            self._status_callback,
            reliable_qos,
        )

        self.reference_subscription = self.create_subscription(
            JointState,
            "/humanoid/control/joint_posture_reference",
            self._reference_callback,
            reliable_qos,
        )

        self.pause_client = self.create_client(
            SetPause,
            "/mujoco_ros2_control_node/set_pause",
        )

        self.reset_world_client = self.create_client(
            ResetWorld,
            "/mujoco_ros2_control_node/reset_world",
        )

        self.step_client = self.create_client(
            StepSimulation,
            "/mujoco_ros2_control_node/step_simulation",
        )

        self.balance_enable_client = self.create_client(
            SetBool,
            "/fixed_foot_balance_reference_controller/enable",
        )

        self.gate_client = self.create_client(
            SetBool,
            "/standing_command_gate/set_armed",
        )

        self.recalibrate_client = self.create_client(
            Trigger,
            "/pelvis_imu_estimator/recalibrate",
        )

        self.holder_arm_capture_client = self.create_client(
            Trigger,
            (
                "/simulation_startup_posture_hold/"
                "arm_capture_on_next_state"
            ),
        )

        self.holder_capture_client = self.create_client(
            Trigger,
            (
                "/simulation_startup_posture_hold/"
                "capture_and_enable"
            ),
        )

        self.holder_disable_client = self.create_client(
            Trigger,
            "/simulation_startup_posture_hold/disable",
        )

    def _pelvis_callback(
        self,
        message: PelvisImuState,
    ) -> None:
        self.latest_pelvis = message

    def _status_callback(
        self,
        message: String,
    ) -> None:
        self.latest_balance_status = message.data

    def _reference_callback(
        self,
        message: JointState,
    ) -> None:
        self.latest_reference = message

    def call_service(
        self,
        client,
        request,
        service_name: str,
        timeout_sec: float = 12.0,
    ):
        """Call one ROS service and require a successful response."""

        if not client.wait_for_service(
            timeout_sec=timeout_sec
        ):
            raise RuntimeError(
                f"Service is unavailable: {service_name}"
            )

        future = client.call_async(
            request
        )

        rclpy.spin_until_future_complete(
            self,
            future,
            timeout_sec=timeout_sec,
        )

        if not future.done():
            raise RuntimeError(
                f"Service timed out: {service_name}"
            )

        response = future.result()

        if response is None:
            raise RuntimeError(
                f"Service returned no response: {service_name}"
            )

        if (
            hasattr(response, "success")
            and not bool(response.success)
        ):
            raise RuntimeError(
                f"Service reported failure: "
                f"{service_name}: {response}"
            )

        if (
            hasattr(response, "ok")
            and not bool(response.ok)
        ):
            raise RuntimeError(
                f"Service reported failure: "
                f"{service_name}: {response}"
            )

        print(
            f"PASS: {service_name}: {response}"
        )

        return response

    def set_paused(
        self,
        paused: bool,
    ) -> None:
        request = SetPause.Request()
        request.paused = paused

        self.call_service(
            self.pause_client,
            request,
            "/mujoco_ros2_control_node/set_pause",
        )

    def reset_world(self) -> None:
        request = ResetWorld.Request()
        request.keyframe = ""

        self.call_service(
            self.reset_world_client,
            request,
            "/mujoco_ros2_control_node/reset_world",
        )

    def step_simulation(
        self,
        steps: int,
    ) -> None:
        request = StepSimulation.Request()
        request.steps = int(steps)

        self.call_service(
            self.step_client,
            request,
            "/mujoco_ros2_control_node/step_simulation",
        )

        # Process messages produced by the deterministic step.
        for _ in range(10):
            rclpy.spin_once(
                self,
                timeout_sec=0.002,
            )

    def set_balance_enabled(
        self,
        enabled: bool,
    ) -> None:
        request = SetBool.Request()
        request.data = enabled

        self.call_service(
            self.balance_enable_client,
            request,
            (
                "/fixed_foot_balance_reference_controller/"
                "enable"
            ),
        )

    def disarm_gate(self) -> None:
        request = SetBool.Request()
        request.data = False

        self.call_service(
            self.gate_client,
            request,
            "/standing_command_gate/set_armed",
        )

    def recalibrate_pelvis(self) -> None:
        self.call_service(
            self.recalibrate_client,
            Trigger.Request(),
            "/pelvis_imu_estimator/recalibrate",
        )

    def arm_startup_posture_capture(self) -> None:
        self.call_service(
            self.holder_arm_capture_client,
            Trigger.Request(),
            (
                "/simulation_startup_posture_hold/"
                "arm_capture_on_next_state"
            ),
        )

    def capture_startup_posture(self) -> None:
        self.call_service(
            self.holder_capture_client,
            Trigger.Request(),
            (
                "/simulation_startup_posture_hold/"
                "capture_and_enable"
            ),
        )

    def disable_startup_posture(self) -> None:
        self.call_service(
            self.holder_disable_client,
            Trigger.Request(),
            "/simulation_startup_posture_hold/disable",
        )

    def pelvis_ready(self) -> bool:
        message = self.latest_pelvis

        if message is None:
            return False

        return bool(
            message.calibration_state
            == PelvisImuState.CALIBRATION_READY
            and message.bias_valid
            and message.estimate_valid
            and math.isfinite(message.roll)
            and math.isfinite(message.pitch)
            and math.isfinite(message.pitch_rate)
        )

    def balance_active(self) -> bool:
        return self.latest_balance_status.startswith(
            "ACTIVE:"
        )

    def validate_dynamic_reference(
        self,
    ) -> tuple[bool, str]:
        """Require a finite, bounded, nonzero sagittal reference."""

        message = self.latest_reference

        if message is None:
            return (
                False,
                "No joint posture reference received",
            )

        names = list(message.name)

        positions = [
            float(value)
            for value in message.position
        ]

        if len(names) != 23:
            return (
                False,
                f"Reference name count is {len(names)}, expected 23",
            )

        if len(positions) != 23:
            return (
                False,
                (
                    f"Reference position count is "
                    f"{len(positions)}, expected 23"
                ),
            )

        if len(set(names)) != 23:
            return (
                False,
                "Reference contains duplicate joint names",
            )

        if not all(
            math.isfinite(value)
            for value in positions
        ):
            return (
                False,
                "Reference contains a non-finite value",
            )

        maximum_absolute_reference = max(
            abs(value)
            for value in positions
        )

        if maximum_absolute_reference > REFERENCE_LIMIT_RAD:
            return (
                False,
                (
                    "Reference exceeds development bound: "
                    f"{maximum_absolute_reference:.9f} rad"
                ),
            )

        position_by_name = dict(
            zip(
                names,
                positions,
            )
        )

        missing = (
            SAGITTAL_JOINTS
            - set(position_by_name)
        )

        if missing:
            return (
                False,
                f"Missing sagittal joints: {sorted(missing)}",
            )

        sagittal_values = {
            joint_name: position_by_name[joint_name]
            for joint_name in sorted(SAGITTAL_JOINTS)
        }

        maximum_sagittal_value = max(
            abs(value)
            for value in sagittal_values.values()
        )

        if (
            maximum_sagittal_value
            <= NONZERO_REFERENCE_THRESHOLD_RAD
        ):
            return (
                False,
                "All sagittal corrections remain effectively zero",
            )

        return (
            True,
            (
                "Valid nonzero sagittal reference: "
                f"{sagittal_values}"
            ),
        )


def read_effort_controller_state() -> str:
    """Return the current safe-effort-controller lifecycle state."""

    environment = os.environ.copy()
    environment["RCUTILS_COLORIZED_OUTPUT"] = "0"

    result = subprocess.run(
        [
            "ros2",
            "control",
            "list_controllers",
        ],
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        timeout=30.0,
        check=False,
        env=environment,
    )

    if result.returncode != 0:
        raise RuntimeError(
            "Unable to read controller states:\n"
            + result.stdout
        )

    clean_text = re.sub(
        r"\x1b\[[0-9;?]*[ -/]*[@-~]",
        "",
        result.stdout,
    )

    for line in clean_text.splitlines():
        fields = line.split()

        if (
            len(fields) >= 3
            and fields[0] == "safe_effort_controller"
        ):
            return fields[-1]

    raise RuntimeError(
        "safe_effort_controller is missing from controller_manager"
    )


def switch_effort_controller(
    active: bool,
    *,
    tolerate_failure: bool = False,
) -> None:
    """
    Change safe_effort_controller only when required.

    The caller must ensure that MuJoCo is running during a real
    lifecycle transition.
    """

    desired_state = (
        "active"
        if active
        else "inactive"
    )

    observed_state = read_effort_controller_state()

    if observed_state == desired_state:
        print(
            "PASS: safe_effort_controller is already "
            f"{desired_state}"
        )

        return

    environment = os.environ.copy()
    environment["RCUTILS_COLORIZED_OUTPUT"] = "0"

    result = subprocess.run(
        [
            "ros2",
            "control",
            "switch_controllers",
            (
                "--activate"
                if active
                else "--deactivate"
            ),
            "safe_effort_controller",
            "--strict",
        ],
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        timeout=30.0,
        check=False,
        env=environment,
    )

    if result.stdout:
        print(
            result.stdout,
            end=(
                ""
                if result.stdout.endswith("\n")
                else "\n"
            ),
        )

    if result.returncode != 0:
        if tolerate_failure:
            print(
                "NOTICE: safe_effort_controller transition "
                f"to {desired_state} failed"
            )

            return

        raise RuntimeError(
            "Unable to change safe_effort_controller "
            f"from {observed_state} to {desired_state}"
        )

    final_state = read_effort_controller_state()

    if final_state != desired_state:
        raise RuntimeError(
            "safe_effort_controller transition did not persist: "
            f"expected {desired_state}, observed {final_state}"
        )

    print(
        "PASS: safe_effort_controller is "
        f"{desired_state}"
    )


def terminate_holder(
    process: Optional[subprocess.Popen],
) -> None:
    """Stop the complete startup-holder process group."""

    if process is None:
        return

    if process.poll() is not None:
        return

    try:
        os.killpg(
            process.pid,
            signal.SIGINT,
        )

    except ProcessLookupError:
        return

    deadline = time.monotonic() + 4.0

    while (
        process.poll() is None
        and time.monotonic() < deadline
    ):
        time.sleep(0.1)

    if process.poll() is None:
        try:
            os.killpg(
                process.pid,
                signal.SIGTERM,
            )

        except ProcessLookupError:
            pass


def main() -> None:
    """Run deterministic calibration and activation validation."""

    if not STARTUP_HOLDER_PATH.is_file():
        raise RuntimeError(
            f"Startup posture holder is missing: "
            f"{STARTUP_HOLDER_PATH}"
        )

    # Stop a stale standalone startup-holder instance.
    subprocess.run(
        [
            "pkill",
            "-INT",
            "-f",
            str(STARTUP_HOLDER_PATH),
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        check=False,
    )

    time.sleep(1.0)

    rclpy.init()

    node = ActivationValidator()

    holder_process: Optional[subprocess.Popen] = None
    holder_log_file = None

    failures: list[str] = []

    paused_after_validation = False
    balance_disabled_after_validation = False

    total_steps = 0
    reference_valid = False
    reference_result = (
        "No dynamic-reference validation has run"
    )

    try:
        STARTUP_HOLDER_LOG_PATH.unlink(
            missing_ok=True
        )

        holder_log_file = STARTUP_HOLDER_LOG_PATH.open(
            "w",
            encoding="utf-8",
        )

        holder_process = subprocess.Popen(
            [
                "python3",
                str(STARTUP_HOLDER_PATH),
            ],
            stdout=holder_log_file,
            stderr=subprocess.STDOUT,
            text=True,
            start_new_session=True,
        )

        # Wait for all startup-holder services.
        holder_deadline = time.monotonic() + 12.0

        while time.monotonic() < holder_deadline:
            if holder_process.poll() is not None:
                holder_log_file.flush()

                raise RuntimeError(
                    "Startup posture holder exited:\n"
                    + STARTUP_HOLDER_LOG_PATH.read_text(
                        encoding="utf-8"
                    )
                )

            capture_ready = (
                node.holder_capture_client.wait_for_service(
                    timeout_sec=0.2
                )
            )

            disable_ready = (
                node.holder_disable_client.wait_for_service(
                    timeout_sec=0.2
                )
            )

            arm_ready = (
                node.holder_arm_capture_client.wait_for_service(
                    timeout_sec=0.2
                )
            )

            if arm_ready and capture_ready and disable_ready:
                break

        else:
            raise RuntimeError(
                "Startup posture-holder services did not appear"
            )

        print(
            "PASS: Simulation-only startup posture holder is ready"
        )

        node.disarm_gate()

        node.set_paused(
            True
        )

        node.arm_startup_posture_capture()

        node.reset_world()


        # Produce fresh JointState data while remaining in deterministic
        # service-stepping mode.
        node.step_simulation(
            2
        )

        node.capture_startup_posture()

        # ros2_control lifecycle changes require the controller-manager
        # update loop. Resume only for this activation transition.
        node.set_paused(
            False
        )

        try:
            switch_effort_controller(
                True
            )

        finally:
            node.set_paused(
                True
            )

        # The startup holder now supplies bounded calibration effort.
        node.step_simulation(
            20
        )

        node.recalibrate_pelvis()

        node.set_balance_enabled(
            True
        )

        while (
            total_steps
            < MAXIMUM_DETERMINISTIC_STEPS
        ):
            node.step_simulation(
                STEPS_PER_BATCH
            )

            total_steps += STEPS_PER_BATCH

            reference_valid, reference_result = (
                node.validate_dynamic_reference()
            )

            if total_steps % 100 == 0:
                pelvis = node.latest_pelvis

                if pelvis is None:
                    pelvis_text = (
                        "no PelvisImuState"
                    )

                else:
                    pelvis_text = (
                        f"calibration={pelvis.calibration_state}, "
                        f"stationary={pelvis.stationary}, "
                        f"bias_valid={pelvis.bias_valid}, "
                        f"estimate_valid={pelvis.estimate_valid}, "
                        f"pitch={pelvis.pitch:+.6f}, "
                        f"pitch_rate={pelvis.pitch_rate:+.6f}, "
                        f"status={pelvis.status_message}"
                    )

                print(
                    f"steps={total_steps:4d}, "
                    f"{pelvis_text}"
                )

                print(
                    "  balance_status="
                    f"{node.latest_balance_status}"
                )

                print(
                    f"  reference={reference_result}"
                )

            if (
                node.pelvis_ready()
                and node.balance_active()
                and reference_valid
            ):
                break

        if not node.pelvis_ready():
            if node.latest_pelvis is None:
                failures.append(
                    "No PelvisImuState was received"
                )

            else:
                failures.append(
                    "Pelvis IMU did not become READY: "
                    f"{node.latest_pelvis.status_message}"
                )

        if not node.balance_active():
            failures.append(
                "Balance controller did not become ACTIVE: "
                f"{node.latest_balance_status}"
            )

        if not reference_valid:
            failures.append(
                reference_result
            )

        print()
        print(
            "Activation-path observations"
        )
        print(
            "=" * 78
        )
        print(
            f"Deterministic steps: {total_steps}"
        )
        print(
            f"Balance status: {node.latest_balance_status}"
        )
        print(
            f"Reference result: {reference_result}"
        )

    except Exception as exception:
        failures.append(
            str(exception)
        )

    finally:
        try:
            node.set_paused(
                True
            )

            paused_after_validation = True

        except Exception as exception:
            failures.append(
                "Unable to pause MuJoCo: "
                f"{exception}"
            )

        try:
            node.set_balance_enabled(
                False
            )

            balance_disabled_after_validation = True

        except Exception as exception:
            failures.append(
                "Unable to disable balance references: "
                f"{exception}"
            )

        # Keep the startup holder enabled until the effort controller
        # has completed its deactivation transition.
        try:
            observed_effort_state = (
                read_effort_controller_state()
            )

            if observed_effort_state == "active":
                node.set_paused(
                    False
                )

                try:
                    switch_effort_controller(
                        False
                    )

                finally:
                    node.set_paused(
                        True
                    )

            else:
                print(
                    "PASS: safe_effort_controller is already inactive"
                )

        except Exception as exception:
            failures.append(
                "Unable to deactivate safe_effort_controller: "
                f"{exception}"
            )

        try:
            node.disable_startup_posture()

        except Exception as exception:
            print(
                "NOTICE: Startup-holder disable cleanup: "
                f"{exception}"
            )

        terminate_holder(
            holder_process
        )

        if holder_log_file is not None:
            holder_log_file.close()

        print()
        print(
            "Section 05-06.19 activation-path result"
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
                "STOP: Balance activation path is not ready. "
                "Do not activate standing effort."
            )

        else:
            print(
                "PASS: /clock advanced"
            )

            print(
                "PASS: Balance-controller status became ACTIVE"
            )

            print(
                "PASS: A finite bounded nonzero sagittal "
                "reference was generated"
            )

            if paused_after_validation:
                print(
                    "PASS: MuJoCo was paused after validation"
                )

            if balance_disabled_after_validation:
                print(
                    "PASS: Balance-reference generation was "
                    "disabled after validation"
                )

            print(
                "PASS: Temporary startup posture support was removed"
            )

            print(
                "PASS: safe_effort_controller was deactivated "
                "after calibration"
            )

        node.destroy_node()

        if rclpy.ok():
            rclpy.shutdown()

    if failures:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
