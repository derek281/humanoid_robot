#!/usr/bin/env python3

from __future__ import annotations

import json
import math
from typing import Optional

import rclpy
from humanoid_control_msgs.msg import (
    ContactState,
    HumanoidState,
    JointImpedanceCommand,
)
from rclpy.clock import Clock, ClockType
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from std_msgs.msg import String


def clamp(value: float, lower: float, upper: float) -> float:
    return max(lower, min(upper, value))


def quaternion_to_roll_pitch(
    x: float,
    y: float,
    z: float,
    w: float,
) -> tuple[float, float]:

    sinr_cosp = 2.0 * (
        w * x
        + y * z
    )

    cosr_cosp = 1.0 - 2.0 * (
        x * x
        + y * y
    )

    roll = math.atan2(
        sinr_cosp,
        cosr_cosp,
    )

    sinp = 2.0 * (
        w * y
        - z * x
    )

    pitch = math.asin(
        clamp(
            sinp,
            -1.0,
            1.0,
        )
    )

    return roll, pitch


class StandingAnkleBalanceNode(Node):

    JOINT_NAMES = [
        "left_hip_pitch_joint",
        "left_hip_roll_joint",
        "left_hip_yaw_joint",
        "left_knee_joint",
        "left_ankle_pitch_joint",
        "left_ankle_roll_joint",

        "right_hip_pitch_joint",
        "right_hip_roll_joint",
        "right_hip_yaw_joint",
        "right_knee_joint",
        "right_ankle_pitch_joint",
        "right_ankle_roll_joint",

        "waist_yaw_joint",

        "neck_yaw_joint",
        "neck_pitch_joint",

        "right_shoulder_pitch_joint",
        "right_shoulder_roll_joint",
        "right_shoulder_yaw_joint",
        "right_elbow_joint",

        "left_shoulder_pitch_joint",
        "left_shoulder_roll_joint",
        "left_shoulder_yaw_joint",
        "left_elbow_joint",
    ]

    KP = [
        400.0, 400.0, 400.0, 500.0, 400.0, 400.0,
        400.0, 400.0, 400.0, 500.0, 400.0, 400.0,
        140.0,
        35.0, 35.0,
        90.0, 90.0, 90.0, 70.0,
        90.0, 90.0, 90.0, 70.0,
    ]

    KD = [
        32.0, 32.0, 32.0, 40.0, 32.0, 32.0,
        32.0, 32.0, 32.0, 40.0, 32.0, 32.0,
        12.0,
        3.0, 3.0,
        8.0, 8.0, 8.0, 7.0,
        8.0, 8.0, 8.0, 7.0,
    ]

    LEFT_ANKLE_PITCH = 4
    LEFT_ANKLE_ROLL = 5

    RIGHT_ANKLE_PITCH = 10
    RIGHT_ANKLE_ROLL = 11

    def __init__(self) -> None:

        super().__init__(
            "standing_ankle_balance_node"
        )

        # ------------------------------------------------------
        # Parameters
        # ------------------------------------------------------

        self.declare_parameter(
            "state_topic",
            "/humanoid/state/synchronized",
        )

        self.declare_parameter(
            "contact_topic",
            "/humanoid/state/contact",
        )

        self.declare_parameter(
            "candidate_topic",
            "/humanoid/control/joint_impedance_candidate",
        )

        self.declare_parameter(
            "status_topic",
            "/humanoid/control/standing_ankle_balance_status",
        )

        self.declare_parameter(
            "control_rate_hz",
            20.0,
        )

        self.declare_parameter(
            "target_pelvis_roll_rad",
            0.0,
        )

        self.declare_parameter(
            "target_pelvis_pitch_rad",
            0.0,
        )

        self.declare_parameter(
            "pitch_angle_gain",
            0.25,
        )

        self.declare_parameter(
            "pitch_rate_gain",
            0.03,
        )

        self.declare_parameter(
            "roll_angle_gain",
            0.25,
        )

        self.declare_parameter(
            "roll_rate_gain",
            0.03,
        )

        self.declare_parameter(
            "maximum_pitch_correction_rad",
            0.05,
        )

        self.declare_parameter(
            "maximum_roll_correction_rad",
            0.05,
        )

        #
        # Internal protection.
        #
        # Above these values we remove the balance correction and
        # retain only the nominal joint posture. The external
        # validation script will immediately pause MuJoCo.
        #
        self.declare_parameter(
            "active_tilt_limit_rad",
            0.20,
        )

        self.declare_parameter(
            "active_rate_limit_rad_s",
            1.0,
        )

        #
        # False = shadow mode.
        # True  = sole JointImpedanceCommand candidate publisher.
        #
        self.declare_parameter(
            "publish_candidate",
            False,
        )

        self._state_topic = str(
            self.get_parameter(
                "state_topic"
            ).value
        )

        self._contact_topic = str(
            self.get_parameter(
                "contact_topic"
            ).value
        )

        self._candidate_topic = str(
            self.get_parameter(
                "candidate_topic"
            ).value
        )

        self._status_topic = str(
            self.get_parameter(
                "status_topic"
            ).value
        )

        self._rate_hz = float(
            self.get_parameter(
                "control_rate_hz"
            ).value
        )

        self._target_roll = float(
            self.get_parameter(
                "target_pelvis_roll_rad"
            ).value
        )

        self._target_pitch = float(
            self.get_parameter(
                "target_pelvis_pitch_rad"
            ).value
        )

        self._pitch_angle_gain = float(
            self.get_parameter(
                "pitch_angle_gain"
            ).value
        )

        self._pitch_rate_gain = float(
            self.get_parameter(
                "pitch_rate_gain"
            ).value
        )

        self._roll_angle_gain = float(
            self.get_parameter(
                "roll_angle_gain"
            ).value
        )

        self._roll_rate_gain = float(
            self.get_parameter(
                "roll_rate_gain"
            ).value
        )

        self._max_pitch = float(
            self.get_parameter(
                "maximum_pitch_correction_rad"
            ).value
        )

        self._max_roll = float(
            self.get_parameter(
                "maximum_roll_correction_rad"
            ).value
        )

        self._tilt_limit = float(
            self.get_parameter(
                "active_tilt_limit_rad"
            ).value
        )

        self._rate_limit = float(
            self.get_parameter(
                "active_rate_limit_rad_s"
            ).value
        )

        self._publish_candidate = bool(
            self.get_parameter(
                "publish_candidate"
            ).value
        )

        if self._rate_hz <= 0.0:
            raise RuntimeError(
                "control_rate_hz must be > 0"
            )

        self._state: Optional[
            HumanoidState
        ] = None

        self._contact: Optional[
            ContactState
        ] = None

        self._sequence = 0

        # ------------------------------------------------------
        # Subscribers
        # ------------------------------------------------------

        self.create_subscription(
            HumanoidState,
            self._state_topic,
            self._on_state,
            qos_profile_sensor_data,
        )

        self.create_subscription(
            ContactState,
            self._contact_topic,
            self._on_contact,
            10,
        )

        # ------------------------------------------------------
        # Status publisher
        # ------------------------------------------------------

        self._status_publisher = (
            self.create_publisher(
                String,
                self._status_topic,
                10,
            )
        )

        # ------------------------------------------------------
        # Candidate publisher exists ONLY in active mode.
        # ------------------------------------------------------

        self._candidate_publisher = None

        if self._publish_candidate:

            self._candidate_publisher = (
                self.create_publisher(
                    JointImpedanceCommand,
                    self._candidate_topic,
                    10,
                )
            )

        #
        # IMPORTANT:
        #
        # The command publisher must continue running while
        # MuJoCo /clock is paused.  This primes the complete
        # candidate-command path BEFORE physics resumes.
        #
        # Message header stamps still use ROS_TIME.
        #
        self._timer_clock = Clock(
            clock_type=ClockType.STEADY_TIME
        )

        self._timer = self.create_timer(
            1.0 / self._rate_hz,
            self._control_cycle,
            clock=self._timer_clock,
        )

        self.get_logger().info(
            "Standing ankle balance controller started: "
            f"rate={self._rate_hz:.1f} Hz, "
            f"publish_candidate={self._publish_candidate}, "
            f"max_pitch={self._max_pitch:.4f} rad, "
            f"max_roll={self._max_roll:.4f} rad."
        )

    def _on_state(
        self,
        message: HumanoidState,
    ) -> None:

        self._state = message

    def _on_contact(
        self,
        message: ContactState,
    ) -> None:

        self._contact = message

    def _publish_status(
        self,
        payload: dict,
    ) -> None:

        message = String()

        message.data = json.dumps(
            payload,
            sort_keys=True,
            separators=(",", ":"),
        )

        self._status_publisher.publish(
            message
        )

    def _publish_impedance(
        self,
        desired_position: list[float],
        enabled: bool,
    ) -> bool:

        if self._candidate_publisher is None:
            return False

        message = JointImpedanceCommand()

        message.header.stamp = (
            self.get_clock()
            .now()
            .to_msg()
        )

        message.sequence = (
            self._sequence
        )

        message.joint_names = list(
            self.JOINT_NAMES
        )

        count = len(
            self.JOINT_NAMES
        )

        if enabled:

            message.desired_position = list(
                desired_position
            )

            message.desired_velocity = [
                0.0
            ] * count

            message.feedforward_torque = [
                0.0
            ] * count

            message.kp = list(
                self.KP
            )

            message.kd = list(
                self.KD
            )

            message.enabled = [
                True
            ] * count

        else:

            message.desired_position = [
                0.0
            ] * count

            message.desired_velocity = [
                0.0
            ] * count

            message.feedforward_torque = [
                0.0
            ] * count

            message.kp = [
                0.0
            ] * count

            message.kd = [
                0.0
            ] * count

            message.enabled = [
                False
            ] * count

        self._candidate_publisher.publish(
            message
        )

        return True

    def _control_cycle(
        self,
    ) -> None:

        self._sequence += 1

        state = self._state
        contact = self._contact

        #
        # Nominal joint posture remains the baseline.
        #
        desired_position = [
            0.0
        ] * len(self.JOINT_NAMES)

        state_valid = False

        pelvis_roll = 0.0
        pelvis_pitch = 0.0

        roll_rate = 0.0
        pitch_rate = 0.0

        roll_error = 0.0
        pitch_error = 0.0

        roll_request = 0.0
        pitch_request = 0.0

        mode = "WAITING_FOR_STATE"

        #
        # ------------------------------------------------------
        # Valid state
        # ------------------------------------------------------
        #
        if state is not None:

            state_valid = (
                bool(
                    state.joint_state_valid
                )
                and bool(
                    state.imu_valid
                )
                and bool(
                    state.synchronized
                )
            )

        if state_valid:

            q = state.pelvis_orientation

            values = [
                q.x,
                q.y,
                q.z,
                q.w,
                state.pelvis_angular_velocity.x,
                state.pelvis_angular_velocity.y,
            ]

            finite = all(
                math.isfinite(
                    float(value)
                )
                for value in values
            )

            norm = math.sqrt(
                q.x * q.x
                + q.y * q.y
                + q.z * q.z
                + q.w * q.w
            )

            if finite and norm > 1.0e-9:

                (
                    pelvis_roll,
                    pelvis_pitch,
                ) = quaternion_to_roll_pitch(
                    q.x / norm,
                    q.y / norm,
                    q.z / norm,
                    q.w / norm,
                )

                roll_rate = float(
                    state.pelvis_angular_velocity.x
                )

                pitch_rate = float(
                    state.pelvis_angular_velocity.y
                )

                roll_error = (
                    self._target_roll
                    - pelvis_roll
                )

                pitch_error = (
                    self._target_pitch
                    - pelvis_pitch
                )

                roll_request = (
                    self._roll_angle_gain
                    * roll_error
                    - self._roll_rate_gain
                    * roll_rate
                )

                pitch_request = (
                    self._pitch_angle_gain
                    * pitch_error
                    - self._pitch_rate_gain
                    * pitch_rate
                )

                roll_request = clamp(
                    roll_request,
                    -self._max_roll,
                    self._max_roll,
                )

                pitch_request = clamp(
                    pitch_request,
                    -self._max_pitch,
                    self._max_pitch,
                )

                mode = (
                    "STARTUP_BALANCE_ACTIVE"
                    if self._publish_candidate
                    else "STARTUP_BALANCE_SHADOW"
                )

            else:

                state_valid = False
                mode = "INVALID_IMU"

        elif state is not None:

            mode = "INVALID_STATE"

        #
        # ------------------------------------------------------
        # Contact changes the logical mode only.
        # ------------------------------------------------------
        #
        contact_valid = False
        double_support = False

        left_contact = False
        right_contact = False

        support_mode = -1
        contact_status = "NO_CONTACT_MESSAGE"

        if contact is not None:

            contact_valid = (
                bool(
                    contact.estimate_valid
                )
                and bool(
                    contact.synchronized_inputs
                )
            )

            left_contact = bool(
                contact.left_contact
            )

            right_contact = bool(
                contact.right_contact
            )

            support_mode = int(
                contact.support_mode
            )

            contact_status = str(
                contact.status_message
            )

            double_support = (
                contact_valid
                and left_contact
                and right_contact
                and support_mode
                == int(
                    ContactState.SUPPORT_DOUBLE
                )
            )

        if state_valid:

            if double_support:

                mode = (
                    "NOMINAL_STANDING_ACTIVE"
                    if self._publish_candidate
                    else "NOMINAL_STANDING_SHADOW"
                )

            elif contact_valid:

                mode = (
                    "CONTACT_ACQUISITION_ACTIVE"
                    if self._publish_candidate
                    else "CONTACT_ACQUISITION_SHADOW"
                )

        #
        # ------------------------------------------------------
        # Internal active-mode safety guard.
        # ------------------------------------------------------
        #
        limit_hold = False

        if state_valid:

            if (
                abs(pelvis_roll)
                > self._tilt_limit
                or abs(pelvis_pitch)
                > self._tilt_limit
                or abs(roll_rate)
                > self._rate_limit
                or abs(pitch_rate)
                > self._rate_limit
            ):

                limit_hold = True

                #
                # Remove active balance offset.
                # Keep nominal standing impedance only.
                #
                roll_request = 0.0
                pitch_request = 0.0

                mode = (
                    "ACTIVE_LIMIT_HOLD"
                    if self._publish_candidate
                    else "SHADOW_LIMIT"
                )

        #
        # ------------------------------------------------------
        # Verified ASIMOV ankle mappings
        #
        # left ankle pitch  = - pitch_request
        # right ankle pitch = + pitch_request
        # left ankle roll   = + roll_request
        # right ankle roll  = + roll_request
        # ------------------------------------------------------
        #

        left_pitch_delta = (
            -pitch_request
        )

        right_pitch_delta = (
            +pitch_request
        )

        left_roll_delta = (
            +roll_request
        )

        right_roll_delta = (
            +roll_request
        )

        desired_position[
            self.LEFT_ANKLE_PITCH
        ] = left_pitch_delta

        desired_position[
            self.RIGHT_ANKLE_PITCH
        ] = right_pitch_delta

        desired_position[
            self.LEFT_ANKLE_ROLL
        ] = left_roll_delta

        desired_position[
            self.RIGHT_ANKLE_ROLL
        ] = right_roll_delta

        #
        # Even before fresh state arrives, active mode publishes
        # the nominal posture reference. This prevents an initial
        # no-command/free-fall gap.
        #
        candidate_published = (
            self._publish_impedance(
                desired_position,
                enabled=True,
            )
            if self._publish_candidate
            else False
        )

        self._publish_status(
            {
                "sequence":
                    self._sequence,

                "mode":
                    mode,

                "state_valid":
                    state_valid,

                "contact_valid":
                    contact_valid,

                "double_support":
                    double_support,

                "left_contact":
                    left_contact,

                "right_contact":
                    right_contact,

                "support_mode":
                    support_mode,

                "contact_status_message":
                    contact_status,

                "pelvis_roll_rad":
                    pelvis_roll,

                "pelvis_pitch_rad":
                    pelvis_pitch,

                "roll_rate_rad_s":
                    roll_rate,

                "pitch_rate_rad_s":
                    pitch_rate,

                "roll_error_rad":
                    roll_error,

                "pitch_error_rad":
                    pitch_error,

                "roll_request_rad":
                    roll_request,

                "pitch_request_rad":
                    pitch_request,

                "left_ankle_pitch_delta_rad":
                    left_pitch_delta,

                "right_ankle_pitch_delta_rad":
                    right_pitch_delta,

                "left_ankle_roll_delta_rad":
                    left_roll_delta,

                "right_ankle_roll_delta_rad":
                    right_roll_delta,

                "sign_mapping_validated":
                    True,

                "limit_hold":
                    limit_hold,

                "maximum_pitch_correction_rad":
                    self._max_pitch,

                "maximum_roll_correction_rad":
                    self._max_roll,

                "candidate_published":
                    candidate_published,

                "publish_candidate":
                    self._publish_candidate,
            }
        )

    def publish_final_disabled_command(
        self,
    ) -> None:

        if self._candidate_publisher is None:
            return

        self._sequence += 1

        self._publish_impedance(
            [0.0] * len(self.JOINT_NAMES),
            enabled=False,
        )


def main(args=None) -> None:

    rclpy.init(
        args=args
    )

    node = StandingAnkleBalanceNode()

    try:

        rclpy.spin(
            node
        )

    except KeyboardInterrupt:
        pass

    finally:

        try:
            node.publish_final_disabled_command()
        except Exception:
            pass

        node.destroy_node()

        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
