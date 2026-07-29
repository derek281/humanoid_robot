#!/usr/bin/env python3

"""
Fail-safe joint-space impedance controller for ASIMOV v1.

Inputs
------
/joint_states
    sensor_msgs/JointState containing the 25 canonical logical joints.

/humanoid/control/joint_posture_reference
    Optional sensor_msgs/JointState reference containing exactly the
    23 actuated controller joints.

Services
--------
/nominal_posture_hold_controller/enable
    std_srvs/SetBool. Explicitly enables or disables effort output.

/nominal_posture_hold_controller/reset_reference
    std_srvs/Trigger. Restores the Section 05-06.17 nominal reference.

Outputs
-------
/safe_effort_controller/commands
    std_msgs/Float64MultiArray in safe_effort_controller joint order.

/humanoid/control/joint_posture_error
    std_msgs/Float64MultiArray in the same 23-joint order.

/humanoid/control/joint_posture_status
    std_msgs/String containing controller status.

Safety properties
-----------------
- Disabled at startup.
- Publishes exact zero while disabled.
- Rejects incomplete, stale, duplicated, non-finite, or excessive-error state.
- Rejects references that do not contain the exact 23-joint controller set.
- Rejects references outside model limits or too far from nominal.
- Soft-starts effort after enabling.
- Saturates every joint effort independently.
- Does not use F/T, contact, COM, support-polygon, or stability feedback.
"""

from __future__ import annotations

import math
from pathlib import Path
import time
from typing import Dict, Optional

from ament_index_python.packages import (
    get_package_share_directory,
)
import rclpy
from rclpy.node import Node
from sensor_msgs.msg import JointState
from std_msgs.msg import Float64MultiArray, String
from std_srvs.srv import SetBool, Trigger
import yaml


class NominalPostureHoldController(Node):
    """Bounded 23-joint impedance controller."""

    def __init__(self) -> None:
        super().__init__(
            "nominal_posture_hold_controller"
        )

        default_contract_path = str(
            Path(
                get_package_share_directory(
                    "humanoid_control"
                )
            )
            / "config"
            / "nominal_standing_pose.yaml"
        )

        self.declare_parameter(
            "contract_path",
            default_contract_path,
        )

        self.declare_parameter(
            "joint_state_topic",
            "/joint_states",
        )

        self.declare_parameter(
            "reference_topic",
            "/humanoid/control/joint_posture_reference",
        )

        self.declare_parameter(
            "command_topic",
            "/safe_effort_controller/commands",
        )

        self.declare_parameter(
            "error_topic",
            "/humanoid/control/joint_posture_error",
        )

        self.declare_parameter(
            "status_topic",
            "/humanoid/control/joint_posture_status",
        )

        self.declare_parameter(
            "publish_rate_hz",
            250.0,
        )

        self.declare_parameter(
            "state_timeout_sec",
            0.50,
        )

        self.declare_parameter(
            "reference_timeout_sec",
            0.50,
        )

        self.declare_parameter(
            "soft_start_duration_sec",
            1.00,
        )

        self.declare_parameter(
            "enable_static_feedforward",
            False,
        )

        self.declare_parameter(
            "maximum_enable_error_rad",
            0.15,
        )

        self.declare_parameter(
            "maximum_runtime_error_rad",
            0.40,
        )

        self.declare_parameter(
            "maximum_reference_deviation_rad",
            0.10,
        )

        self.contract_path = Path(
            str(
                self.get_parameter(
                    "contract_path"
                ).value
            )
        )

        self.joint_state_topic = str(
            self.get_parameter(
                "joint_state_topic"
            ).value
        )

        self.reference_topic = str(
            self.get_parameter(
                "reference_topic"
            ).value
        )

        self.command_topic = str(
            self.get_parameter(
                "command_topic"
            ).value
        )

        self.error_topic = str(
            self.get_parameter(
                "error_topic"
            ).value
        )

        self.status_topic = str(
            self.get_parameter(
                "status_topic"
            ).value
        )

        self.publish_rate_hz = float(
            self.get_parameter(
                "publish_rate_hz"
            ).value
        )

        self.state_timeout_sec = float(
            self.get_parameter(
                "state_timeout_sec"
            ).value
        )

        self.reference_timeout_sec = float(
            self.get_parameter(
                "reference_timeout_sec"
            ).value
        )

        self.soft_start_duration_sec = float(
            self.get_parameter(
                "soft_start_duration_sec"
            ).value
        )

        self.enable_static_feedforward = bool(
            self.get_parameter(
                "enable_static_feedforward"
            ).value
        )

        self.maximum_enable_error_rad = float(
            self.get_parameter(
                "maximum_enable_error_rad"
            ).value
        )

        self.maximum_runtime_error_rad = float(
            self.get_parameter(
                "maximum_runtime_error_rad"
            ).value
        )

        self.maximum_reference_deviation_rad = float(
            self.get_parameter(
                "maximum_reference_deviation_rad"
            ).value
        )

        if self.publish_rate_hz <= 0.0:
            raise RuntimeError(
                "publish_rate_hz must be positive"
            )

        if self.state_timeout_sec <= 0.0:
            raise RuntimeError(
                "state_timeout_sec must be positive"
            )

        if self.soft_start_duration_sec <= 0.0:
            raise RuntimeError(
                "soft_start_duration_sec must be positive"
            )

        self._load_contract()
        self._load_joint_gains()

        self.enabled = False
        self.enable_wall_time = 0.0

        self.position_by_joint: Dict[str, float] = {}
        self.velocity_by_joint: Dict[str, float] = {}

        self.last_state_wall_time: Optional[float] = None

        self.reference_by_joint = dict(
            self.nominal_by_joint
        )

        self.last_reference_wall_time: Optional[
            float
        ] = None

        self.last_reference_source = "nominal"

        self.last_status_text = ""
        self.last_status_log_wall_time = 0.0

        self.command_publisher = self.create_publisher(
            Float64MultiArray,
            self.command_topic,
            10,
        )

        self.error_publisher = self.create_publisher(
            Float64MultiArray,
            self.error_topic,
            10,
        )

        self.status_publisher = self.create_publisher(
            String,
            self.status_topic,
            10,
        )

        self.joint_state_subscription = (
            self.create_subscription(
                JointState,
                self.joint_state_topic,
                self._joint_state_callback,
                50,
            )
        )

        self.reference_subscription = (
            self.create_subscription(
                JointState,
                self.reference_topic,
                self._reference_callback,
                10,
            )
        )

        self.enable_service = self.create_service(
            SetBool,
            "~/enable",
            self._enable_callback,
        )

        self.reset_reference_service = (
            self.create_service(
                Trigger,
                "~/reset_reference",
                self._reset_reference_callback,
            )
        )

        self.timer = self.create_timer(
            1.0 / self.publish_rate_hz,
            self._control_callback,
        )

        self._publish_zero_command(
            "DISABLED: startup zero command"
        )

        self.get_logger().info(
            "Started nominal posture-hold controller: "
            "23 actuated joints, Section 05-06.17 nominal vector, "
            "explicit enable, bounded PD effort, no F/T feedback."
        )

    def _load_contract(self) -> None:
        """Load and validate the Section 05-06.17 contract."""

        if not self.contract_path.is_file():
            raise RuntimeError(
                "Nominal standing contract is missing: "
                f"{self.contract_path}"
            )

        configuration = yaml.safe_load(
            self.contract_path.read_text(
                encoding="utf-8"
            )
        )

        if "section_05_06_17" not in configuration:
            raise RuntimeError(
                "Contract has no section_05_06_17 root"
            )

        section = configuration[
            "section_05_06_17"
        ]

        self.controller_joint_names = [
            str(value)
            for value in section[
                "controller_joint_names"
            ]
        ]

        nominal_positions = [
            float(value)
            for value in section[
                "nominal_controller_positions_rad"
            ]
        ]

        if len(self.controller_joint_names) != 23:
            raise RuntimeError(
                "Expected 23 controller joints, "
                f"found {len(self.controller_joint_names)}"
            )

        if len(nominal_positions) != 23:
            raise RuntimeError(
                "Expected 23 nominal controller positions, "
                f"found {len(nominal_positions)}"
            )

        if len(
            set(self.controller_joint_names)
        ) != 23:
            raise RuntimeError(
                "Controller joint list contains duplicates"
            )

        self.nominal_by_joint = dict(
            zip(
                self.controller_joint_names,
                nominal_positions,
                strict=True,
            )
        )

        self.lower_limit_by_joint: Dict[
            str,
            Optional[float],
        ] = {}

        self.upper_limit_by_joint: Dict[
            str,
            Optional[float],
        ] = {}

        joint_records = {
            str(record["name"]): record
            for record in section["joints"]
        }

        for joint_name in self.controller_joint_names:
            if joint_name not in joint_records:
                raise RuntimeError(
                    "Controller joint missing from joint records: "
                    f"{joint_name}"
                )

            record = joint_records[
                joint_name
            ]

            lower_value = record.get(
                "lower_limit_rad"
            )

            upper_value = record.get(
                "upper_limit_rad"
            )

            self.lower_limit_by_joint[
                joint_name
            ] = (
                None
                if lower_value is None
                else float(lower_value)
            )

            self.upper_limit_by_joint[
                joint_name
            ] = (
                None
                if upper_value is None
                else float(upper_value)
            )

    def _load_joint_gains(self) -> None:
        """Declare and load per-joint PD gains and effort limits."""

        self.kp_by_joint: Dict[str, float] = {}
        self.kd_by_joint: Dict[str, float] = {}
        self.effort_limit_by_joint: Dict[
            str,
            float,
        ] = {}

        self.feedforward_effort_by_joint: Dict[
            str,
            float,
        ] = {}

        for joint_name in self.controller_joint_names:
            kp_name = f"gains.{joint_name}.kp"
            kd_name = f"gains.{joint_name}.kd"
            limit_name = (
                f"gains.{joint_name}.effort_limit"
            )

            feedforward_name = (
                f"gains.{joint_name}.feedforward_effort"
            )

            self.declare_parameter(
                kp_name,
                0.0,
            )

            self.declare_parameter(
                kd_name,
                0.0,
            )

            self.declare_parameter(
                limit_name,
                0.0,
            )

            self.declare_parameter(
                feedforward_name,
                0.0,
            )

            kp = float(
                self.get_parameter(
                    kp_name
                ).value
            )

            kd = float(
                self.get_parameter(
                    kd_name
                ).value
            )

            effort_limit = float(
                self.get_parameter(
                    limit_name
                ).value
            )

            feedforward_effort = float(
                self.get_parameter(
                    feedforward_name
                ).value
            )

            if not math.isfinite(kp) or kp <= 0.0:
                raise RuntimeError(
                    f"Invalid Kp for {joint_name}: {kp}"
                )

            if not math.isfinite(kd) or kd < 0.0:
                raise RuntimeError(
                    f"Invalid Kd for {joint_name}: {kd}"
                )

            if (
                not math.isfinite(effort_limit)
                or effort_limit <= 0.0
            ):
                raise RuntimeError(
                    "Invalid effort limit for "
                    f"{joint_name}: {effort_limit}"
                )

            if not math.isfinite(
                feedforward_effort
            ):
                raise RuntimeError(
                    "Invalid feedforward effort for "
                    f"{joint_name}: {feedforward_effort}"
                )

            if abs(
                feedforward_effort
            ) > effort_limit:
                raise RuntimeError(
                    "Feedforward effort exceeds configured limit for "
                    f"{joint_name}: feedforward={feedforward_effort}, "
                    f"limit={effort_limit}"
                )

            self.kp_by_joint[
                joint_name
            ] = kp

            self.kd_by_joint[
                joint_name
            ] = kd

            self.effort_limit_by_joint[
                joint_name
            ] = effort_limit

            self.feedforward_effort_by_joint[
                joint_name
            ] = feedforward_effort

    def _control_time_sec(self) -> float:
        """Return the current ROS control time in seconds."""

        return (
            float(
                self.get_clock().now().nanoseconds
            )
            * 1.0e-9
        )

    def _joint_state_callback(
        self,
        message: JointState,
    ) -> None:
        """Store finite position and velocity feedback by joint name."""

        if len(message.name) != len(
            set(message.name)
        ):
            self._set_status(
                "INVALID_STATE: duplicate joint names"
            )
            return

        position_by_joint: Dict[str, float] = {}
        velocity_by_joint: Dict[str, float] = {}

        for index, joint_name in enumerate(
            message.name
        ):
            if joint_name not in self.nominal_by_joint:
                continue

            if index >= len(message.position):
                continue

            position = float(
                message.position[index]
            )

            if not math.isfinite(position):
                continue

            velocity = 0.0

            if index < len(message.velocity):
                velocity = float(
                    message.velocity[index]
                )

                if not math.isfinite(velocity):
                    continue

            position_by_joint[
                joint_name
            ] = position

            velocity_by_joint[
                joint_name
            ] = velocity

        if set(position_by_joint) != set(
            self.controller_joint_names
        ):
            self._set_status(
                "INVALID_STATE: incomplete 23-joint feedback"
            )
            return

        self.position_by_joint = position_by_joint
        self.velocity_by_joint = velocity_by_joint
        self.last_state_wall_time = self._control_time_sec()

    def _reference_callback(
        self,
        message: JointState,
    ) -> None:
        """Accept a bounded, exact 23-joint external reference."""

        if len(message.name) != 23:
            self._set_status(
                "REJECTED_REFERENCE: expected 23 names"
            )
            return

        if len(message.position) != 23:
            self._set_status(
                "REJECTED_REFERENCE: expected 23 positions"
            )
            return

        if len(set(message.name)) != 23:
            self._set_status(
                "REJECTED_REFERENCE: duplicate names"
            )
            return

        if set(message.name) != set(
            self.controller_joint_names
        ):
            self._set_status(
                "REJECTED_REFERENCE: joint set mismatch"
            )
            return

        candidate: Dict[str, float] = {}

        for joint_name, position_value in zip(
            message.name,
            message.position,
            strict=True,
        ):
            position = float(position_value)

            if not math.isfinite(position):
                self._set_status(
                    "REJECTED_REFERENCE: non-finite position"
                )
                return

            nominal = self.nominal_by_joint[
                joint_name
            ]

            if abs(
                position - nominal
            ) > self.maximum_reference_deviation_rad:
                self._set_status(
                    "REJECTED_REFERENCE: deviation exceeds limit"
                )
                return

            lower_limit = self.lower_limit_by_joint[
                joint_name
            ]

            upper_limit = self.upper_limit_by_joint[
                joint_name
            ]

            if (
                lower_limit is not None
                and position < lower_limit
            ):
                self._set_status(
                    "REJECTED_REFERENCE: below joint limit"
                )
                return

            if (
                upper_limit is not None
                and position > upper_limit
            ):
                self._set_status(
                    "REJECTED_REFERENCE: above joint limit"
                )
                return

            candidate[
                joint_name
            ] = position

        self.reference_by_joint = candidate
        self.last_reference_wall_time = (
            self._control_time_sec()
        )

        self.last_reference_source = "external"

        self._set_status(
            "REFERENCE_ACCEPTED: external 23-joint reference"
        )

    def _enable_callback(
        self,
        request: SetBool.Request,
        response: SetBool.Response,
    ) -> SetBool.Response:
        """Enable only with fresh and near-nominal feedback."""

        if not request.data:
            self.enabled = False

            self._publish_zero_command(
                "DISABLED: explicit disable request"
            )

            response.success = True
            response.message = (
                "Nominal posture hold disabled; "
                "effort command forced to zero"
            )

            return response

        state_error = self._state_error()

        if state_error is not None:
            response.success = False
            response.message = state_error
            return response

        maximum_nominal_error = max(
            abs(
                self.position_by_joint[joint_name]
                - self.nominal_by_joint[joint_name]
            )
            for joint_name
            in self.controller_joint_names
        )

        if (
            maximum_nominal_error
            > self.maximum_enable_error_rad
        ):
            response.success = False
            response.message = (
                "Enable rejected: maximum nominal error "
                f"{maximum_nominal_error:.6f} rad exceeds "
                f"{self.maximum_enable_error_rad:.6f} rad"
            )

            return response

        self.reference_by_joint = dict(
            self.nominal_by_joint
        )

        self.last_reference_wall_time = None
        self.last_reference_source = "nominal"

        self.enabled = True
        self.enable_wall_time = self._control_time_sec()

        response.success = True
        response.message = (
            "Nominal posture hold enabled with soft start"
        )

        self._set_status(
            "ENABLED: soft-starting nominal posture hold"
        )

        return response

    def _reset_reference_callback(
        self,
        request: Trigger.Request,
        response: Trigger.Response,
    ) -> Trigger.Response:
        """Restore the Section 05-06.17 nominal vector."""

        del request

        self.reference_by_joint = dict(
            self.nominal_by_joint
        )

        self.last_reference_wall_time = None
        self.last_reference_source = "nominal"

        response.success = True
        response.message = (
            "Posture reference reset to Section 05-06.17 nominal vector"
        )

        return response

    def _state_error(self) -> Optional[str]:
        """Return a safety error string or None for valid state."""

        if self.last_state_wall_time is None:
            return "Enable rejected: no complete joint state"

        age = (
            self._control_time_sec()
            - self.last_state_wall_time
        )

        if age < -1.0e-6:
            return (
                "Joint state belongs to a later simulation epoch; "
                "wait for fresh feedback after reset"
            )

        if age > self.state_timeout_sec:
            return (
                "Joint state is stale: "
                f"age={age:.3f} s"
            )

        if set(self.position_by_joint) != set(
            self.controller_joint_names
        ):
            return "Joint state is incomplete"

        if set(self.velocity_by_joint) != set(
            self.controller_joint_names
        ):
            return "Joint velocity state is incomplete"

        return None

    def _active_reference(
        self,
    ) -> tuple[Dict[str, float], str]:
        """Return an external fresh reference or the nominal fallback."""

        if self.last_reference_wall_time is None:
            return (
                self.nominal_by_joint,
                "nominal",
            )

        reference_age = (
            self._control_time_sec()
            - self.last_reference_wall_time
        )

        if (
            reference_age < 0.0
            or reference_age > self.reference_timeout_sec
        ):
            self.last_reference_wall_time = None
            self.reference_by_joint = dict(
                self.nominal_by_joint
            )

            self.last_reference_source = "nominal"

            return (
                self.nominal_by_joint,
                "nominal-timeout-fallback",
            )

        return (
            self.reference_by_joint,
            "external",
        )

    def _control_callback(self) -> None:
        """Compute and publish one bounded impedance command."""

        if not self.enabled:
            self._publish_zero_command(
                "DISABLED: zero output"
            )
            return

        state_error = self._state_error()

        if state_error is not None:
            self.enabled = False

            self._publish_zero_command(
                "FAULT: " + state_error
            )
            return

        reference, reference_source = (
            self._active_reference()
        )

        elapsed = (
            self._control_time_sec()
            - self.enable_wall_time
        )

        ramp = min(
            1.0,
            max(
                0.0,
                elapsed
                / self.soft_start_duration_sec,
            ),
        )

        command_values = []
        error_values = []

        maximum_error = 0.0
        saturated_joint_count = 0

        for joint_name in self.controller_joint_names:
            position = self.position_by_joint[
                joint_name
            ]

            velocity = self.velocity_by_joint[
                joint_name
            ]

            error = (
                reference[joint_name]
                - position
            )

            maximum_error = max(
                maximum_error,
                abs(error),
            )

            feedforward_effort = 0.0

            if self.enable_static_feedforward:
                feedforward_effort = (
                    self.feedforward_effort_by_joint[
                        joint_name
                    ]
                )

            raw_effort = (
                self.kp_by_joint[joint_name]
                * error
                - self.kd_by_joint[joint_name]
                * velocity
                + feedforward_effort
            )

            # The complete command, including feedforward, uses the
            # existing soft-start ramp.
            raw_effort *= ramp

            effort_limit = (
                self.effort_limit_by_joint[
                    joint_name
                ]
            )

            effort = max(
                -effort_limit,
                min(
                    effort_limit,
                    raw_effort,
                ),
            )

            if not math.isclose(
                effort,
                raw_effort,
                abs_tol=1.0e-12,
            ):
                saturated_joint_count += 1

            command_values.append(
                effort
            )

            error_values.append(
                error
            )

        if maximum_error > self.maximum_runtime_error_rad:
            self.enabled = False

            self._publish_zero_command(
                "FAULT: runtime posture error exceeded limit"
            )

            return

        if not all(
            math.isfinite(value)
            for value in command_values
        ):
            self.enabled = False

            self._publish_zero_command(
                "FAULT: non-finite effort command"
            )

            return

        command_message = Float64MultiArray()
        command_message.data = command_values

        self.command_publisher.publish(
            command_message
        )

        error_message = Float64MultiArray()
        error_message.data = error_values

        self.error_publisher.publish(
            error_message
        )

        self._set_status(
            "ACTIVE: "
            f"reference={reference_source}, "
            f"feedforward="
            f"{'on' if self.enable_static_feedforward else 'off'}, "
            f"ramp={ramp:.3f}, "
            f"max_error={maximum_error:.6f} rad, "
            f"saturated={saturated_joint_count}"
        )

    def _publish_zero_command(
        self,
        status_text: str,
    ) -> None:
        """Publish an exact 23-element zero command."""

        command_message = Float64MultiArray()
        command_message.data = [
            0.0
            for _ in self.controller_joint_names
        ]

        self.command_publisher.publish(
            command_message
        )

        self._set_status(
            status_text
        )

    def _set_status(
        self,
        status_text: str,
    ) -> None:
        """Publish status and throttle duplicate log lines."""

        status_message = String()
        status_message.data = status_text

        self.status_publisher.publish(
            status_message
        )

        now = time.monotonic()

        if (
            status_text != self.last_status_text
            or now
            - self.last_status_log_wall_time
            >= 1.0
        ):
            self.get_logger().info(
                status_text
            )

            self.last_status_text = status_text
            self.last_status_log_wall_time = now


def main(
    args=None,
) -> None:
    """Run the nominal posture-hold controller."""

    rclpy.init(
        args=args
    )

    node = NominalPostureHoldController()

    try:
        rclpy.spin(
            node
        )

    except KeyboardInterrupt:
        pass

    finally:
        node.enabled = False

        for _ in range(3):
            node._publish_zero_command(
                "SHUTDOWN: zero output"
            )

        node.destroy_node()

        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
