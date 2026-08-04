#!/usr/bin/env python3
"""Layer 03-04 conservative canonical contact-state builder.

The node consumes only ``/humanoid/state/synchronized``. It does not subscribe
to raw joint state, raw IMU, F/T, force-z, CoP, or simulator contact truth.

Contact decisions use:
- canonical six-joint leg speeds,
- pelvis angular speed,
- accelerometer magnitude,
- pelvis roll/pitch,
- persistence and hysteresis.

Missing, malformed, stale, or inconclusive input produces UNKNOWN rather than
FLIGHT. FLIGHT requires positive low-acceleration free-fall evidence.
"""

from __future__ import annotations

import math
from typing import Optional

import rclpy
from diagnostic_msgs.msg import DiagnosticStatus
from humanoid_control_msgs.msg import ContactState, HumanoidState
from rclpy.node import Node
from std_srvs.srv import Trigger

from .common import (
    GRAVITY_MPS2,
    LEFT_LEG_JOINTS,
    RIGHT_LEG_JOINTS,
    clamp,
    diagnostic_array,
    finite,
    message_joint_map,
    quaternion_from_message,
    quaternion_to_rpy,
    reliable_qos,
    safe_constant,
    safe_set,
    time_to_ns,
    spin_node,
)


class ContactStateBuilder(Node):
    """Build debounced support state from canonical state only."""

    def __init__(self) -> None:
        super().__init__("contact_state_builder_node")

        self.declare_parameter(
            "input_topic",
            "/humanoid/state/synchronized",
        )
        self.declare_parameter(
            "output_topic",
            "/humanoid/state/contact",
        )
        self.declare_parameter("diagnostics_topic", "/diagnostics")
        self.declare_parameter("maximum_source_age_sec", 0.15)
        self.declare_parameter("support_speed_max_radps", 0.03)
        self.declare_parameter("swing_speed_min_radps", 0.10)
        self.declare_parameter(
            "pelvis_stationary_angular_speed_max_radps",
            0.08,
        )
        self.declare_parameter(
            "stationary_accel_norm_tolerance_mps2",
            1.50,
        )
        self.declare_parameter("free_fall_accel_max_mps2", 3.0)
        self.declare_parameter("single_support_tilt_max_rad", 0.60)
        self.declare_parameter("entry_persistence_samples", 4)
        self.declare_parameter("release_persistence_samples", 3)

        self._sequence = 0
        self._candidate_mode: Optional[int] = None
        self._candidate_count = 0
        self._committed_mode = safe_constant(
            ContactState,
            "SUPPORT_UNKNOWN",
            0,
        )
        self._support_commit_ns = self.get_clock().now().nanoseconds
        self._published = 0
        self._rejected = 0
        self._last_status = "WAITING_FOR_INPUT"

        self._publisher = self.create_publisher(
            ContactState,
            str(self.get_parameter("output_topic").value),
            reliable_qos(10),
        )
        self._diagnostics_publisher = self.create_publisher(
            __import__(
                "diagnostic_msgs.msg",
                fromlist=["DiagnosticArray"],
            ).DiagnosticArray,
            str(self.get_parameter("diagnostics_topic").value),
            reliable_qos(10),
        )
        self.create_subscription(
            HumanoidState,
            str(self.get_parameter("input_topic").value),
            self._on_state,
            reliable_qos(10),
        )
        self.create_service(Trigger, "~/reset", self._on_reset)
        self.create_timer(1.0, self._publish_diagnostics)

        self.get_logger().info(
            "CONTACT_STATE_BUILDER STARTED: canonical-state-only input"
        )

    def _on_reset(
        self,
        request: Trigger.Request,
        response: Trigger.Response,
    ) -> Trigger.Response:
        """Clear persistence and require conservative reacquisition."""

        del request
        self._candidate_mode = None
        self._candidate_count = 0
        self._committed_mode = safe_constant(
            ContactState,
            "SUPPORT_UNKNOWN",
            0,
        )
        self._support_commit_ns = self.get_clock().now().nanoseconds
        self._last_status = "RESET_REACQUIRING"
        response.success = True
        response.message = (
            "Contact estimator reset complete; support reacquisition required"
        )
        return response

    def _candidate_from_evidence(
        self,
        *,
        left_speed: float,
        right_speed: float,
        pelvis_stationary: bool,
        acceleration_norm: float,
        roll: float,
        pitch: float,
    ) -> tuple[int, str]:
        """Classify one instantaneous support candidate."""

        unknown = safe_constant(ContactState, "SUPPORT_UNKNOWN", 0)
        left = safe_constant(ContactState, "SUPPORT_LEFT", 1)
        right = safe_constant(ContactState, "SUPPORT_RIGHT", 2)
        double = safe_constant(ContactState, "SUPPORT_DOUBLE", 3)
        flight = safe_constant(ContactState, "SUPPORT_FLIGHT", 4)

        support_speed = float(
            self.get_parameter("support_speed_max_radps").value
        )
        swing_speed = float(
            self.get_parameter("swing_speed_min_radps").value
        )
        free_fall_limit = float(
            self.get_parameter("free_fall_accel_max_mps2").value
        )
        tilt_limit = float(
            self.get_parameter("single_support_tilt_max_rad").value
        )

        if acceleration_norm <= free_fall_limit:
            return flight, "FREE_FALL_CONFIRMED"

        left_quiet = left_speed <= support_speed
        right_quiet = right_speed <= support_speed
        tilt_safe = abs(roll) <= tilt_limit and abs(pitch) <= tilt_limit

        if pelvis_stationary and left_quiet and right_quiet:
            return double, "STATIONARY_DOUBLE_SUPPORT"

        if tilt_safe and left_quiet and right_speed >= swing_speed:
            return left, "KINEMATIC_LEFT_SUPPORT"

        if tilt_safe and right_quiet and left_speed >= swing_speed:
            return right, "KINEMATIC_RIGHT_SUPPORT"

        return unknown, "INCONCLUSIVE_EVIDENCE"

    def _update_persistence(self, candidate: int) -> bool:
        """Update candidate history and return whether it is committed."""

        if candidate == self._candidate_mode:
            self._candidate_count += 1
        else:
            self._candidate_mode = candidate
            self._candidate_count = 1

        unknown = safe_constant(ContactState, "SUPPORT_UNKNOWN", 0)
        required = int(
            self.get_parameter(
                "release_persistence_samples"
                if candidate == unknown
                else "entry_persistence_samples"
            ).value
        )

        if self._candidate_count < required:
            return False

        if self._committed_mode != candidate:
            self._committed_mode = candidate
            self._support_commit_ns = self.get_clock().now().nanoseconds

        return True

    def _on_state(self, message: HumanoidState) -> None:
        """Validate evidence, update persistence, and publish ContactState."""

        try:
            if hasattr(message, "joint_state_valid"):
                if not message.joint_state_valid:
                    raise ValueError("joint_state_valid is false")

            if hasattr(message, "imu_valid") and not message.imu_valid:
                raise ValueError("imu_valid is false")

            if hasattr(message, "synchronized"):
                if not message.synchronized:
                    raise ValueError("synchronized is false")

            source_ns = time_to_ns(message.header.stamp)
            now_ns = self.get_clock().now().nanoseconds
            source_age = max(0.0, (now_ns - source_ns) / 1.0e9)

            if source_age > float(
                self.get_parameter("maximum_source_age_sec").value
            ):
                raise ValueError(
                    f"source is stale: {source_age:.6f}s"
                )

            mapping = message_joint_map(message)

            if len(message.velocity) != 25 or not finite(message.velocity):
                raise ValueError(
                    "velocity must contain 25 finite values"
                )

            left_speed = max(
                abs(float(message.velocity[mapping[name]]))
                for name in LEFT_LEG_JOINTS
            )
            right_speed = max(
                abs(float(message.velocity[mapping[name]]))
                for name in RIGHT_LEG_JOINTS
            )

            if not hasattr(message, "pelvis_orientation"):
                raise ValueError("pelvis_orientation is unavailable")

            roll, pitch, _ = quaternion_to_rpy(
                quaternion_from_message(message.pelvis_orientation)
            )

            angular = message.pelvis_angular_velocity
            acceleration = message.pelvis_linear_acceleration
            angular_norm = math.sqrt(
                angular.x ** 2 + angular.y ** 2 + angular.z ** 2
            )
            acceleration_norm = math.sqrt(
                acceleration.x ** 2
                + acceleration.y ** 2
                + acceleration.z ** 2
            )

            if not finite(
                (
                    angular_norm,
                    acceleration_norm,
                    roll,
                    pitch,
                )
            ):
                raise ValueError("pelvis evidence is nonfinite")

            pelvis_stationary = (
                angular_norm
                <= float(
                    self.get_parameter(
                        "pelvis_stationary_angular_speed_max_radps"
                    ).value
                )
                and abs(acceleration_norm - GRAVITY_MPS2)
                <= float(
                    self.get_parameter(
                        "stationary_accel_norm_tolerance_mps2"
                    ).value
                )
            )

            candidate, evidence_reason = (
                self._candidate_from_evidence(
                    left_speed=left_speed,
                    right_speed=right_speed,
                    pelvis_stationary=pelvis_stationary,
                    acceleration_norm=acceleration_norm,
                    roll=roll,
                    pitch=pitch,
                )
            )
            committed = self._update_persistence(candidate)

            output = ContactState()
            output.header = message.header
            safe_set(output, "sequence", int(self._sequence))
            safe_set(output, "source_stamp", message.header.stamp)
            safe_set(output, "source_age_sec", float(source_age))
            safe_set(
                output,
                "support_state_age_sec",
                max(
                    0.0,
                    (
                        now_ns - self._support_commit_ns
                    ) / 1.0e9,
                ),
            )

            support_mode = (
                self._committed_mode
                if committed
                else safe_constant(
                    ContactState,
                    "SUPPORT_UNKNOWN",
                    0,
                )
            )
            safe_set(output, "support_mode", int(support_mode))

            left_mode = safe_constant(
                ContactState,
                "SUPPORT_LEFT",
                1,
            )
            right_mode = safe_constant(
                ContactState,
                "SUPPORT_RIGHT",
                2,
            )
            double_mode = safe_constant(
                ContactState,
                "SUPPORT_DOUBLE",
                3,
            )
            flight_mode = safe_constant(
                ContactState,
                "SUPPORT_FLIGHT",
                4,
            )
            unknown_mode = safe_constant(
                ContactState,
                "SUPPORT_UNKNOWN",
                0,
            )

            left_contact = support_mode in {left_mode, double_mode}
            right_contact = support_mode in {right_mode, double_mode}
            estimate_valid = (
                committed and support_mode != unknown_mode
            )

            swing_speed = float(
                self.get_parameter("swing_speed_min_radps").value
            )
            left_confidence = clamp(
                1.0 - left_speed / max(swing_speed, 1.0e-6),
                0.0,
                1.0,
            )
            right_confidence = clamp(
                1.0 - right_speed / max(swing_speed, 1.0e-6),
                0.0,
                1.0,
            )

            if support_mode == flight_mode:
                left_confidence = 0.0
                right_confidence = 0.0

            safe_set(output, "left_contact", left_contact)
            safe_set(output, "right_contact", right_contact)
            safe_set(
                output,
                "left_contact_confidence",
                float(left_confidence),
            )
            safe_set(
                output,
                "right_contact_confidence",
                float(right_confidence),
            )
            safe_set(output, "left_leg_speed", float(left_speed))
            safe_set(output, "right_leg_speed", float(right_speed))
            safe_set(output, "pelvis_roll", float(roll))
            safe_set(output, "pelvis_pitch", float(pitch))
            safe_set(
                output,
                "pelvis_stationary",
                bool(pelvis_stationary),
            )
            safe_set(output, "synchronized_inputs", True)
            safe_set(output, "estimate_valid", bool(estimate_valid))
            safe_set(
                output,
                "candidate_sample_count",
                int(self._candidate_count),
            )

            evidence_none = safe_constant(
                ContactState,
                "EVIDENCE_NONE",
                0,
            )
            evidence_double = safe_constant(
                ContactState,
                "EVIDENCE_STATIONARY_DOUBLE_SUPPORT",
                1,
            )
            evidence_single = safe_constant(
                ContactState,
                "EVIDENCE_KINEMATIC_SINGLE_SUPPORT",
                2,
            )
            evidence_flight = safe_constant(
                ContactState,
                "EVIDENCE_FREE_FALL_OVERRIDE",
                3,
            )

            if candidate == double_mode:
                evidence_mode = evidence_double
            elif candidate in {left_mode, right_mode}:
                evidence_mode = evidence_single
            elif candidate == flight_mode:
                evidence_mode = evidence_flight
            else:
                evidence_mode = evidence_none

            safe_set(output, "evidence_mode", int(evidence_mode))

            status = (
                evidence_reason
                if committed
                else f"ACQUIRING_SUPPORT:{evidence_reason}"
            )
            safe_set(output, "status_message", status)
            safe_set(output, "status", status)

            # Later additive ContactState fields are populated only when the
            # currently installed message contains them.
            unknown_foot_state = safe_constant(
                ContactState,
                "CONTACT_STATE_UNKNOWN",
                0,
            )
            released_foot_state = safe_constant(
                ContactState,
                "CONTACT_STATE_RELEASED",
                1,
            )
            confirmed_foot_state = safe_constant(
                ContactState,
                "CONTACT_STATE_CONFIRMED",
                2,
            )

            safe_set(
                output,
                "left_foot_state",
                (
                    confirmed_foot_state
                    if left_contact
                    else (
                        released_foot_state
                        if support_mode == flight_mode
                        else unknown_foot_state
                    )
                ),
            )
            safe_set(
                output,
                "right_foot_state",
                (
                    confirmed_foot_state
                    if right_contact
                    else (
                        released_foot_state
                        if support_mode == flight_mode
                        else unknown_foot_state
                    )
                ),
            )
            safe_set(output, "left_contact_valid", estimate_valid)
            safe_set(output, "right_contact_valid", estimate_valid)
            safe_set(
                output,
                "support_confidence",
                float(min(left_confidence, right_confidence))
                if support_mode == double_mode
                else float(max(left_confidence, right_confidence)),
            )
            safe_set(output, "left_candidate_age_sec", 0.0)
            safe_set(output, "right_candidate_age_sec", 0.0)
            safe_set(output, "left_sole_height_m", 0.0)
            safe_set(output, "right_sole_height_m", 0.0)
            safe_set(output, "left_foot_linear_speed_mps", 0.0)
            safe_set(output, "right_foot_linear_speed_mps", 0.0)
            safe_set(output, "left_foot_angular_speed_radps", 0.0)
            safe_set(output, "right_foot_angular_speed_radps", 0.0)

        except (ValueError, AttributeError, IndexError) as error:
            self._rejected += 1
            self._last_status = f"INPUT_REJECTED: {error}"
            return

        self._publisher.publish(output)
        self._sequence = (self._sequence + 1) & 0xFFFFFFFFFFFFFFFF
        self._published += 1
        self._last_status = status

    def _publish_diagnostics(self) -> None:
        """Report current support-classification health."""

        level = (
            DiagnosticStatus.OK
            if self._published > 0
            else DiagnosticStatus.WARN
        )

        self._diagnostics_publisher.publish(
            diagnostic_array(
                stamp=self.get_clock().now().to_msg(),
                name="layer03/contact_state_builder",
                level=level,
                message=self._last_status,
                values={
                    "published": self._published,
                    "rejected": self._rejected,
                    "candidate_count": self._candidate_count,
                    "committed_mode": self._committed_mode,
                },
            )
        )


def main(args=None) -> None:
    """Run the canonical-only contact builder."""

    rclpy.init(args=args)
    spin_node(ContactStateBuilder())


if __name__ == "__main__":
    main()
