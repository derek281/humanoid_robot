"""Layer 05-06 Humanoid position-reference coordinator.

Current mode:
    SHADOW ONLY.

This node does NOT publish to the JointTrajectoryController.

Shadow composition:

    q_final = q_nominal_shadow + delta_q_balance

For the current validation stage:

    q_nominal_shadow

is observed from:

    /position_trajectory_controller/controller_state
        .reference.positions

The controller-state reference is only a validation source.
It must not become the future production upstream nominal source
once this coordinator owns the final controller command path.
"""

from __future__ import annotations

from collections import deque

import json
import math

import rclpy

from control_msgs.action import FollowJointTrajectory
from control_msgs.msg import JointTrajectoryControllerState

from humanoid_control_msgs.msg import JointPositionCorrection

from rclpy.action import ActionClient
from rclpy.duration import Duration
from rclpy.node import Node

from std_msgs.msg import String

from trajectory_msgs.msg import JointTrajectory
from trajectory_msgs.msg import JointTrajectoryPoint


COMMAND_JOINTS = [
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


class PositionReferenceCoordinator(Node):

    def __init__(self):

        super().__init__(
            "humanoid_position_reference_coordinator"
        )

        self.declare_parameter(
            "enabled",
            True,
        )

        # 05-06.03.17:
        # Explicit command-ownership mode gate.
        #
        # No active JTC interface is created in 05-06.03.17.3.
        # SHADOW remains the safe/default implementation.
        self.declare_parameter(
            "command_mode",
            "shadow",
        )

        self.declare_parameter(
            "active_command_output_enabled",
            False,
        )

        self.declare_parameter(
            "jtc_action_name",
            (
                "/position_trajectory_controller/"
                "follow_joint_trajectory"
            ),
        )

        # -----------------------------------------------------
        # 05-06.03.17.6E:
        # Startup-exclusive ACTIVE transport.
        #
        # action_once:
        #   one FollowJointTrajectory goal per Dashboard nominal
        #
        # continuous_topic:
        #   receding short-horizon JointTrajectory publication
        #   for continuously refreshed balance correction
        # -----------------------------------------------------

        self.declare_parameter(
            "active_transport",
            "action_once",
        )

        self.declare_parameter(
            "jtc_topic_name",
            (
                "/position_trajectory_controller/"
                "joint_trajectory"
            ),
        )

        self.declare_parameter(
            "control_rate_hz",
            20.0,
        )

        self.declare_parameter(
            "input_timeout_sec",
            0.25,
        )

        self.declare_parameter(
            "candidate_horizon_sec",
            0.10,
        )

        self.declare_parameter(
            "max_abs_correction_rad",
            0.02,
        )

        self.declare_parameter(
            "nominal_state_topic",
            (
                "/position_trajectory_controller/"
                "controller_state"
            ),
        )

        self.declare_parameter(
            "dashboard_nominal_topic",
            (
                "/humanoid/control/"
                "dashboard_position_nominal_candidate"
            ),
        )

        self.declare_parameter(
            "dashboard_shadow_topic",
            (
                "/humanoid/control/"
                "dashboard_position_nominal_interpolated_shadow"
            ),
        )

        self.declare_parameter(
            "dashboard_equivalence_tolerance_rad",
            0.025,
        )

        self.declare_parameter(
            "correction_topic",
            (
                "/humanoid/control/"
                "standing_position_correction"
            ),
        )

        self.declare_parameter(
            "candidate_topic",
            (
                "/humanoid/control/"
                "position_reference_coordinator_candidate"
            ),
        )

        self.declare_parameter(
            "status_topic",
            (
                "/humanoid/control/"
                "position_reference_coordinator_status"
            ),
        )

        self._nominal_msg = None
        self._nominal_receive_time = None

        # Timestamped JTC reference history used only for
        # Dashboard nominal shadow validation.
        #
        # Each element:
        #
        #     (controller_state_header_stamp_sec, q_reference[23])
        #
        # This is deliberately downstream validation data.
        # It is NOT a future production nominal-command source.
        self._nominal_history = deque(
            maxlen=2048
        )

        self._dashboard_nominal_received = False
        self._dashboard_nominal_valid = False

        self._dashboard_nominal_reason = (
            "Dashboard nominal not received"
        )

        self._dashboard_nominal_receive_time = None

        self._dashboard_nominal_start = None
        self._dashboard_nominal_target = None

        self._dashboard_nominal_t0_sec = None
        self._dashboard_nominal_duration_sec = None

        self._correction_msg = None
        self._correction_receive_time = None

        self._sequence = 0

        self.create_subscription(
            JointTrajectoryControllerState,
            str(
                self.get_parameter(
                    "nominal_state_topic"
                ).value
            ),
            self._nominal_callback,
            10,
        )

        self.create_subscription(
            JointTrajectory,
            str(
                self.get_parameter(
                    "dashboard_nominal_topic"
                ).value
            ),
            self._dashboard_nominal_callback,
            10,
        )

        self.create_subscription(
            JointPositionCorrection,
            str(
                self.get_parameter(
                    "correction_topic"
                ).value
            ),
            self._correction_callback,
            10,
        )

        self._candidate_pub = self.create_publisher(
            JointTrajectory,
            str(
                self.get_parameter(
                    "candidate_topic"
                ).value
            ),
            10,
        )

        self._dashboard_shadow_pub = self.create_publisher(
            JointTrajectory,
            str(
                self.get_parameter(
                    "dashboard_shadow_topic"
                ).value
            ),
            10,
        )

        self._status_pub = self.create_publisher(
            String,
            str(
                self.get_parameter(
                    "status_topic"
                ).value
            ),
            10,
        )

        # -----------------------------------------------------
        # 05-06.03.17.5:
        # Startup-exclusive JTC ownership topology.
        #
        # The ActionClient exists ONLY when this coordinator was
        # started in:
        #
        #   command_mode == active
        #   active_command_output_enabled == True
        #
        # No FollowJointTrajectory goal is sent in .17.5.
        # Actual active command transmission starts in .17.6.
        # -----------------------------------------------------

        self._startup_command_mode = str(
            self.get_parameter(
                "command_mode"
            ).value
        ).strip().lower()

        self._startup_active_command_output_enabled = bool(
            self.get_parameter(
                "active_command_output_enabled"
            ).value
        )

        self._startup_jtc_action_name = str(
            self.get_parameter(
                "jtc_action_name"
            ).value
        )

        self._startup_active_transport = str(
            self.get_parameter(
                "active_transport"
            ).value
        ).strip().lower()

        self._startup_jtc_topic_name = str(
            self.get_parameter(
                "jtc_topic_name"
            ).value
        )

        # -----------------------------------------------------
        # Exactly one coordinator JTC transport may exist.
        #
        # action_once:
        #   ActionClient YES
        #   topic publisher NO
        #
        # continuous_topic:
        #   ActionClient NO
        #   topic publisher YES
        # -----------------------------------------------------

        self._jtc_action_client = None
        self._jtc_topic_pub = None

        self._jtc_topic_publish_count = 0
        self._jtc_topic_last_publish_time = None

        if (
            self._startup_command_mode == "active"
            and
            self._startup_active_command_output_enabled
        ):

            if (
                self._startup_active_transport
                ==
                "action_once"
            ):

                self._jtc_action_client = ActionClient(
                    self,
                    FollowJointTrajectory,
                    self._startup_jtc_action_name,
                )

            elif (
                self._startup_active_transport
                ==
                "continuous_topic"
            ):

                self._jtc_topic_pub = self.create_publisher(
                    JointTrajectory,
                    self._startup_jtc_topic_name,
                    10,
                )


        # -----------------------------------------------------
        # 05-06.03.17.6:
        # One-goal-per-Dashboard-nominal active JTC lifecycle.
        #
        # This state is intentionally separate from the 20 Hz
        # composition timer. The timer may calculate/publish
        # candidates continuously, but it must NOT transmit a
        # new FollowJointTrajectory goal on every timer tick.
        # -----------------------------------------------------

        self._jtc_goal_send_future = None
        self._jtc_goal_handle = None
        self._jtc_result_future = None

        self._jtc_goal_in_flight = False
        self._jtc_goal_sent = False
        self._jtc_goal_accepted = False
        self._jtc_goal_result_received = False

        self._jtc_goal_result_status = None
        self._jtc_goal_error_code = None
        self._jtc_goal_error_string = ""

        self._jtc_last_nominal_t0_sec = None
        self._jtc_active_goal_duration_sec = None


        rate = float(
            self.get_parameter(
                "control_rate_hz"
            ).value
        )

        if (
            not math.isfinite(rate)
            or rate <= 0.0
        ):
            raise ValueError(
                "control_rate_hz must be finite and > 0"
            )

        self.create_timer(
            1.0 / rate,
            self._on_timer,
        )

        if self._jtc_action_client is not None:

            self.get_logger().info(
                "Humanoid position-reference coordinator "
                "ACTIVE transport=action_once."
            )

            self.get_logger().info(
                "jtc_action="
                + self._startup_jtc_action_name
            )

            self.get_logger().info(
                "One FollowJointTrajectory goal may be "
                "transmitted for each new validated "
                "Dashboard nominal."
            )

        elif self._jtc_topic_pub is not None:

            self.get_logger().info(
                "Humanoid position-reference coordinator "
                "ACTIVE transport=continuous_topic."
            )

            self.get_logger().info(
                "jtc_topic="
                + self._startup_jtc_topic_name
            )

            self.get_logger().info(
                "Continuous short-horizon position-reference "
                "refresh is armed."
            )

        else:

            self.get_logger().info(
                "Humanoid position-reference coordinator "
                "started without JTC command ownership."
            )

            self.get_logger().info(
                "startup_command_mode="
                + self._startup_command_mode
            )

            self.get_logger().info(
                "startup_active_transport="
                + self._startup_active_transport
            )


    def _nominal_callback(
        self,
        msg: JointTrajectoryControllerState,
    ):

        self._nominal_msg = msg

        self._nominal_receive_time = (
            self.get_clock().now()
        )


        # -----------------------------------------------------
        # Timestamp-aligned validation history
        # -----------------------------------------------------

        if list(msg.joint_names) != COMMAND_JOINTS:

            return


        positions = [
            float(value)
            for value in msg.reference.positions
        ]


        if len(positions) != len(COMMAND_JOINTS):

            return


        if not all(
            math.isfinite(value)
            for value in positions
        ):

            return


        stamp_sec = (
            float(msg.header.stamp.sec)
            +
            float(msg.header.stamp.nanosec)
            / 1_000_000_000.0
        )


        if (
            not math.isfinite(stamp_sec)
            or stamp_sec <= 0.0
        ):

            return


        self._nominal_history.append(
            (
                stamp_sec,
                positions,
            )
        )


        # Three seconds is comfortably longer than the
        # Dashboard/JTC acceptance delay while keeping this
        # validation history small.
        cutoff_sec = (
            stamp_sec
            -
            3.0
        )


        while (
            self._nominal_history
            and
            self._nominal_history[0][0]
            < cutoff_sec
        ):

            self._nominal_history.popleft()


    def _reference_at_trajectory_start(
        self,
        t0_sec,
    ):

        # 05-06.03.14 established that the current
        # position-only one-point Dashboard/JTC trajectory
        # reference is linear.
        #
        # Therefore two timestamped JTC reference samples
        # immediately AFTER t0 can be linearly extrapolated
        # backward to obtain q_start(t0).
        #
        # This avoids mixing:
        #
        #     stale q_current
        #
        # with:
        #
        #     callback-time now()
        #
        # which caused the 05-06.03.15 timing error.

        samples_after = []


        for stamp_sec, positions in self._nominal_history:

            if stamp_sec >= t0_sec:

                samples_after.append(
                    (
                        stamp_sec,
                        positions,
                    )
                )


                if len(samples_after) >= 2:

                    break


        if len(samples_after) < 2:

            return (
                False,
                None,
                (
                    "waiting for two timestamped JTC "
                    "reference samples after nominal t0"
                ),
            )


        t1, q1 = samples_after[0]
        t2, q2 = samples_after[1]


        # Reject a history gap large enough to make
        # extrapolation questionable.
        max_start_sample_delay_sec = 0.050


        if (
            (t1 - t0_sec)
            > max_start_sample_delay_sec
            or
            (t2 - t0_sec)
            > max_start_sample_delay_sec
        ):

            return (
                False,
                None,
                (
                    "timestamped JTC samples are too far "
                    "after nominal t0"
                ),
            )


        dt = (
            t2
            -
            t1
        )


        if (
            not math.isfinite(dt)
            or dt <= 1.0e-9
        ):

            return (
                False,
                None,
                "timestamped JTC history interval invalid",
            )


        extrapolation = (
            (t0_sec - t1)
            /
            dt
        )


        start = [
            q1_value
            +
            extrapolation
            *
            (
                q2_value
                -
                q1_value
            )
            for q1_value, q2_value
            in zip(
                q1,
                q2,
            )
        ]


        if not all(
            math.isfinite(value)
            for value in start
        ):

            return (
                False,
                None,
                (
                    "timestamp-aligned reconstructed "
                    "start contains non-finite value"
                ),
            )


        return (
            True,
            start,
            "OK",
        )


    def _dashboard_nominal_callback(
        self,
        msg: JointTrajectory,
    ):

        self._dashboard_nominal_received = True

        self._dashboard_nominal_receive_time = (
            self.get_clock().now()
        )

        self._dashboard_nominal_valid = False

        self._dashboard_nominal_reason = (
            "Dashboard nominal validation pending"
        )


        if list(msg.joint_names) != COMMAND_JOINTS:

            self._dashboard_nominal_reason = (
                "Dashboard nominal joint order mismatch"
            )

            return


        if len(msg.points) != 1:

            self._dashboard_nominal_reason = (
                "Dashboard nominal must contain exactly "
                "one trajectory point"
            )

            return


        point = msg.points[0]

        target = [
            float(value)
            for value in point.positions
        ]


        if len(target) != len(COMMAND_JOINTS):

            self._dashboard_nominal_reason = (
                "Dashboard nominal must contain exactly "
                "23 positions"
            )

            return


        if not all(
            math.isfinite(value)
            for value in target
        ):

            self._dashboard_nominal_reason = (
                "Dashboard nominal contains non-finite "
                "position"
            )

            return


        # 05-06.03.14 validated the current Dashboard/JTC
        # contract as position-only linear interpolation.
        if (
            len(point.velocities) != 0
            or
            len(point.accelerations) != 0
            or
            len(point.effort) != 0
        ):

            self._dashboard_nominal_reason = (
                "Dashboard nominal must be position-only"
            )

            return


        duration = (
            float(
                point.time_from_start.sec
            )
            +
            float(
                point.time_from_start.nanosec
            )
            / 1_000_000_000.0
        )


        if (
            not math.isfinite(duration)
            or duration <= 0.0
        ):

            self._dashboard_nominal_reason = (
                "Dashboard nominal duration must be "
                "finite and > 0"
            )

            return


        t0_sec = (
            float(msg.header.stamp.sec)
            +
            float(msg.header.stamp.nanosec)
            / 1_000_000_000.0
        )


        if (
            not math.isfinite(t0_sec)
            or t0_sec <= 0.0
        ):

            self._dashboard_nominal_reason = (
                "Dashboard nominal timestamp invalid"
            )

            return


        # -----------------------------------------------------
        # Dashboard nominal start-reference ownership semantics.
        #
        # SHADOW:
        # Dashboard already sent the JTC trajectory directly.
        # Keep the validated timestamp-aligned reconstruction
        # from JTC history.
        #
        # ACTIVE:
        # Dashboard is nominal_only. There is no new JTC motion
        # until this coordinator sends the trajectory.
        # Therefore capture the current fresh JTC holding
        # reference as q_start and avoid a circular wait.
        # -----------------------------------------------------

        self._dashboard_nominal_start = None

        self._dashboard_nominal_target = target

        self._dashboard_nominal_t0_sec = (
            t0_sec
        )

        self._dashboard_nominal_duration_sec = (
            duration
        )


        if self._startup_command_mode == "active":

            (
                start_valid,
                start_reference,
                start_reason,
            ) = self._validate_nominal()


            if not start_valid:

                self._dashboard_nominal_valid = False

                self._dashboard_nominal_reason = (
                    "Cannot capture active Dashboard "
                    "nominal start: "
                    + start_reason
                )

                return


            if (
                start_reference is None
                or
                len(start_reference)
                != len(COMMAND_JOINTS)
            ):

                self._dashboard_nominal_valid = False

                self._dashboard_nominal_reason = (
                    "Active Dashboard nominal start "
                    "reference size invalid"
                )

                return


            start_reference = [
                float(value)
                for value in start_reference
            ]


            if not all(
                math.isfinite(value)
                for value in start_reference
            ):

                self._dashboard_nominal_valid = False

                self._dashboard_nominal_reason = (
                    "Active Dashboard nominal start "
                    "reference contains non-finite value"
                )

                return


            self._dashboard_nominal_start = (
                start_reference
            )

            self._dashboard_nominal_valid = True

            self._dashboard_nominal_reason = "OK"


        else:

            self._dashboard_nominal_valid = True

            self._dashboard_nominal_reason = (
                "Waiting for timestamp-aligned "
                "JTC start reference"
            )


    def _evaluate_dashboard_nominal(
        self,
    ):

        if not self._dashboard_nominal_received:

            return (
                False,
                None,
                0.0,
                False,
                "Dashboard nominal not received",
            )


        if not self._dashboard_nominal_valid:

            return (
                False,
                None,
                0.0,
                False,
                self._dashboard_nominal_reason,
            )


        if (
            self._dashboard_nominal_target is None
            or
            self._dashboard_nominal_t0_sec is None
            or
            self._dashboard_nominal_duration_sec is None
        ):

            return (
                False,
                None,
                0.0,
                False,
                "Dashboard nominal internal state incomplete",
            )


        if self._dashboard_nominal_start is None:

            (
                start_valid,
                start_reference,
                start_reason,
            ) = self._reference_at_trajectory_start(
                self._dashboard_nominal_t0_sec
            )


            if not start_valid:

                return (
                    False,
                    None,
                    0.0,
                    False,
                    start_reason,
                )


            self._dashboard_nominal_start = (
                start_reference
            )

            self._dashboard_nominal_reason = "OK"


        now_sec = (
            self.get_clock().now().nanoseconds
            / 1_000_000_000.0
        )


        progress = (
            (
                now_sec
                -
                self._dashboard_nominal_t0_sec
            )
            /
            self._dashboard_nominal_duration_sec
        )


        progress = max(
            0.0,
            min(
                1.0,
                progress,
            ),
        )


        positions = [
            start_value
            +
            progress
            *
            (
                target_value
                -
                start_value
            )
            for start_value, target_value
            in zip(
                self._dashboard_nominal_start,
                self._dashboard_nominal_target,
            )
        ]


        if not all(
            math.isfinite(value)
            for value in positions
        ):

            return (
                False,
                None,
                progress,
                False,
                (
                    "Dashboard interpolated nominal "
                    "contains non-finite value"
                ),
            )


        active = (
            progress < 1.0
        )


        return (
            True,
            positions,
            progress,
            active,
            "OK",
        )


    def _publish_dashboard_shadow(
        self,
        positions,
    ):

        msg = JointTrajectory()

        msg.header.stamp = (
            self.get_clock().now().to_msg()
        )

        msg.joint_names = list(
            COMMAND_JOINTS
        )


        point = JointTrajectoryPoint()

        point.positions = [
            float(value)
            for value in positions
        ]

        msg.points = [
            point
        ]


        self._dashboard_shadow_pub.publish(
            msg
        )


    def _correction_callback(
        self,
        msg: JointPositionCorrection,
    ):

        self._correction_msg = msg

        self._correction_receive_time = (
            self.get_clock().now()
        )


    def _age_sec(
        self,
        receive_time,
    ):

        if receive_time is None:
            return None

        age = (
            self.get_clock().now()
            - receive_time
        )

        return (
            age.nanoseconds
            / 1_000_000_000.0
        )


    def _validate_nominal(self):

        msg = self._nominal_msg

        if msg is None:
            return (
                False,
                None,
                "nominal state not received",
            )

        if list(msg.joint_names) != COMMAND_JOINTS:
            return (
                False,
                None,
                "nominal joint order mismatch",
            )

        positions = list(
            msg.reference.positions
        )

        if len(positions) != len(COMMAND_JOINTS):
            return (
                False,
                None,
                (
                    "controller_state.reference.positions "
                    "must contain exactly 23 values"
                ),
            )

        if not all(
            math.isfinite(float(value))
            for value in positions
        ):
            return (
                False,
                None,
                "nominal reference contains non-finite value",
            )

        timeout = float(
            self.get_parameter(
                "input_timeout_sec"
            ).value
        )

        age = self._age_sec(
            self._nominal_receive_time
        )

        if (
            age is None
            or age > timeout
        ):
            return (
                False,
                None,
                "nominal reference is stale",
            )

        return (
            True,
            [
                float(value)
                for value in positions
            ],
            "OK",
        )


    def _validate_correction(self):

        msg = self._correction_msg

        if msg is None:
            return (
                False,
                None,
                "balance correction not received",
            )

        if not bool(msg.valid):
            return (
                False,
                None,
                (
                    "balance correction explicitly "
                    "invalid"
                ),
            )

        if list(msg.joint_names) != COMMAND_JOINTS:
            return (
                False,
                None,
                "correction joint order mismatch",
            )

        values = list(
            msg.position_delta
        )

        if len(values) != len(COMMAND_JOINTS):
            return (
                False,
                None,
                "correction must contain 23 values",
            )

        if not all(
            math.isfinite(float(value))
            for value in values
        ):
            return (
                False,
                None,
                "correction contains non-finite value",
            )

        maximum = float(
            self.get_parameter(
                "max_abs_correction_rad"
            ).value
        )

        if any(
            abs(float(value)) > maximum
            for value in values
        ):
            return (
                False,
                None,
                (
                    "correction exceeds coordinator "
                    "maximum bound"
                ),
            )

        timeout = float(
            self.get_parameter(
                "input_timeout_sec"
            ).value
        )

        age = self._age_sec(
            self._correction_receive_time
        )

        if (
            age is None
            or age > timeout
        ):
            return (
                False,
                None,
                "balance correction is stale",
            )

        return (
            True,
            [
                float(value)
                for value in values
            ],
            "OK",
        )


    def _publish_candidate(
        self,
        positions,
    ):

        msg = JointTrajectory()

        msg.header.stamp = (
            self.get_clock().now().to_msg()
        )

        msg.joint_names = list(
            COMMAND_JOINTS
        )

        point = JointTrajectoryPoint()

        point.positions = [
            float(value)
            for value in positions
        ]

        horizon = float(
            self.get_parameter(
                "candidate_horizon_sec"
            ).value
        )

        point.time_from_start = Duration(
            seconds=horizon
        ).to_msg()

        msg.points = [
            point
        ]

        self._candidate_pub.publish(
            msg
        )


    def _publish_active_topic(
        self,
        positions,
    ):

        # -----------------------------------------------------
        # 05-06.03.17.6E:
        # Publish exactly one short-horizon 23-joint position
        # trajectory for this control cycle.
        #
        # The caller supplies the already validated/composed:
        #
        #   q_final(t)
        #       =
        #   q_nominal(t)
        #       +
        #   delta_q_balance(t)
        #
        # This helper does NOT recompute the composition.
        # -----------------------------------------------------

        if self._jtc_topic_pub is None:

            return (
                False,
                (
                    "Continuous JTC topic publisher "
                    "does not exist."
                ),
            )


        if len(positions) != len(COMMAND_JOINTS):

            return (
                False,
                (
                    "Continuous JTC topic command does not "
                    "contain 23 positions."
                ),
            )


        if not all(
            math.isfinite(
                float(value)
            )
            for value in positions
        ):

            return (
                False,
                (
                    "Continuous JTC topic command contains "
                    "non-finite position."
                ),
            )


        horizon = float(
            self.get_parameter(
                "candidate_horizon_sec"
            ).value
        )


        if (
            not math.isfinite(horizon)
            or
            horizon <= 0.0
        ):

            return (
                False,
                (
                    "candidate_horizon_sec must be finite "
                    "and greater than zero."
                ),
            )


        subscription_count = int(
            self._jtc_topic_pub.get_subscription_count()
        )


        if subscription_count < 1:

            return (
                False,
                (
                    "JTC joint_trajectory topic has no "
                    "controller subscriber."
                ),
            )


        msg = JointTrajectory()

        msg.header.stamp = (
            self.get_clock().now().to_msg()
        )

        msg.joint_names = list(
            COMMAND_JOINTS
        )


        point = JointTrajectoryPoint()

        point.positions = [
            float(value)
            for value in positions
        ]

        point.time_from_start = Duration(
            seconds=horizon
        ).to_msg()


        msg.points = [
            point
        ]


        self._jtc_topic_pub.publish(
            msg
        )

        self._jtc_topic_publish_count += 1

        self._jtc_topic_last_publish_time = (
            self.get_clock().now()
        )


        return (
            True,
            (
                "Continuous composed JointTrajectory "
                "published to JTC."
            ),
        )


    def _publish_status(
        self,
        payload,
    ):

        msg = String()

        msg.data = json.dumps(
            payload,
            separators=(
                ",",
                ":",
            ),
            sort_keys=True,
        )

        self._status_pub.publish(
            msg
        )


    def _active_goal_response_callback(
        self,
        future,
    ):

        try:

            goal_handle = future.result()

        except Exception as exc:

            self._jtc_goal_in_flight = False
            self._jtc_goal_accepted = False
            self._jtc_goal_result_received = True

            self._jtc_goal_error_code = -1

            self._jtc_goal_error_string = (
                "goal response exception: "
                + str(exc)
            )

            return


        self._jtc_goal_handle = goal_handle


        if (
            goal_handle is None
            or not goal_handle.accepted
        ):

            self._jtc_goal_in_flight = False
            self._jtc_goal_accepted = False
            self._jtc_goal_result_received = True

            self._jtc_goal_error_code = -1

            self._jtc_goal_error_string = (
                "FollowJointTrajectory goal rejected"
            )

            return


        self._jtc_goal_accepted = True


        try:

            result_future = (
                goal_handle.get_result_async()
            )

        except Exception as exc:

            self._jtc_goal_in_flight = False
            self._jtc_goal_result_received = True

            self._jtc_goal_error_code = -1

            self._jtc_goal_error_string = (
                "result request exception: "
                + str(exc)
            )

            return


        self._jtc_result_future = (
            result_future
        )

        result_future.add_done_callback(
            self._active_goal_result_callback
        )


    def _active_goal_result_callback(
        self,
        future,
    ):

        self._jtc_goal_in_flight = False
        self._jtc_goal_result_received = True


        try:

            wrapped_result = future.result()

        except Exception as exc:

            self._jtc_goal_result_status = None
            self._jtc_goal_error_code = -1

            self._jtc_goal_error_string = (
                "goal result exception: "
                + str(exc)
            )

            return


        self._jtc_goal_result_status = int(
            wrapped_result.status
        )


        result = wrapped_result.result


        if result is None:

            self._jtc_goal_error_code = -1

            self._jtc_goal_error_string = (
                "FollowJointTrajectory result missing"
            )

            return


        self._jtc_goal_error_code = int(
            result.error_code
        )

        self._jtc_goal_error_string = str(
            result.error_string
        )


    def _maybe_send_active_goal(
        self,
        correction,
        dashboard_nominal_progress,
    ):

        # -----------------------------------------------------
        # Startup ownership interface must exist.
        # -----------------------------------------------------

        if self._jtc_action_client is None:

            return (
                "ACTIVE_INTERFACE_UNAVAILABLE",
                (
                    "Active coordinator has no startup "
                    "JTC ActionClient."
                ),
            )


        if not self._jtc_action_client.server_is_ready():

            return (
                "ACTIVE_JTC_SERVER_UNAVAILABLE",
                (
                    "FollowJointTrajectory server is not ready."
                ),
            )


        # -----------------------------------------------------
        # Never replace an in-flight goal from the 20 Hz timer.
        # -----------------------------------------------------

        if self._jtc_goal_in_flight:

            return (
                "ACTIVE_GOAL_IN_FLIGHT",
                (
                    "One coordinator JTC goal is already "
                    "in flight."
                ),
            )


        t0_sec = (
            self._dashboard_nominal_t0_sec
        )

        duration_sec = (
            self._dashboard_nominal_duration_sec
        )

        target = (
            self._dashboard_nominal_target
        )


        if (
            t0_sec is None
            or duration_sec is None
            or target is None
        ):

            return (
                "ACTIVE_NOMINAL_STATE_INCOMPLETE",
                (
                    "Dashboard nominal execution state "
                    "is incomplete."
                ),
            )


        if (
            not math.isfinite(float(t0_sec))
            or
            not math.isfinite(float(duration_sec))
            or
            float(duration_sec) <= 0.0
        ):

            return (
                "ACTIVE_NOMINAL_STATE_INVALID",
                (
                    "Dashboard nominal timing is invalid."
                ),
            )


        # -----------------------------------------------------
        # Exactly one goal for a given Dashboard nominal t0.
        # -----------------------------------------------------

        if (
            self._jtc_last_nominal_t0_sec is not None
            and
            abs(
                float(self._jtc_last_nominal_t0_sec)
                -
                float(t0_sec)
            )
            <= 1.0e-9
        ):

            if self._jtc_goal_result_received:

                if self._jtc_goal_error_code == 0:

                    return (
                        "ACTIVE_GOAL_SUCCEEDED",
                        (
                            "Coordinator JTC goal completed "
                            "successfully."
                        ),
                    )

                return (
                    "ACTIVE_GOAL_FAILED",
                    (
                        "Coordinator JTC goal reached a "
                        "terminal failure state."
                    ),
                )


            if self._jtc_goal_accepted:

                return (
                    "ACTIVE_GOAL_ACCEPTED",
                    (
                        "Coordinator JTC goal accepted; "
                        "waiting for result."
                    ),
                )


            if self._jtc_goal_sent:

                return (
                    "ACTIVE_GOAL_SENT",
                    (
                        "Coordinator JTC goal sent; "
                        "waiting for acceptance."
                    ),
                )


            return (
                "ACTIVE_GOAL_NOT_RETRIED",
                (
                    "This Dashboard nominal was already "
                    "processed; automatic retry disabled."
                ),
            )


        # -----------------------------------------------------
        # ACTIVE ownership freshness semantics.
        #
        # In Dashboard nominal_only mode, the nominal timestamp
        # does NOT mean a downstream JTC trajectory has already
        # started. It is the timestamp of a newly published
        # execution request.
        #
        # Therefore dashboard interpolation progress must NOT
        # expire an unsent active goal.
        #
        # Safety is instead determined from how recently this
        # coordinator actually received the nominal.
        # -----------------------------------------------------

        progress = float(
            dashboard_nominal_progress
        )


        if not math.isfinite(progress):

            return (
                "ACTIVE_NOMINAL_PROGRESS_INVALID",
                (
                    "Dashboard nominal progress is non-finite."
                ),
            )


        nominal_receive_age_sec = self._age_sec(
            self._dashboard_nominal_receive_time
        )


        input_timeout_sec = float(
            self.get_parameter(
                "input_timeout_sec"
            ).value
        )


        if (
            not math.isfinite(input_timeout_sec)
            or
            input_timeout_sec <= 0.0
        ):

            return (
                "ACTIVE_INPUT_TIMEOUT_INVALID",
                (
                    "input_timeout_sec must be finite "
                    "and greater than zero."
                ),
            )


        if (
            nominal_receive_age_sec is None
            or
            not math.isfinite(
                nominal_receive_age_sec
            )
            or
            nominal_receive_age_sec
            > input_timeout_sec
        ):

            return (
                "ACTIVE_NOMINAL_STALE_UNSENT",
                (
                    "Dashboard nominal became stale before "
                    "the active JTC goal could be sent."
                ),
            )


        # -----------------------------------------------------
        # For 05-06.03.17.6 zero-correction handoff:
        #
        #     target_final
        #         =
        #     dashboard_target
        #         +
        #     current validated balance correction
        #
        # The correction is sampled once for this JTC goal.
        # Continuous in-flight correction refresh is a later
        # validation step and is intentionally NOT implemented
        # by flooding goals from the control timer.
        # -----------------------------------------------------

        target_final = [
            float(q_target) + float(delta)
            for q_target, delta
            in zip(
                target,
                correction,
            )
        ]


        if len(target_final) != len(COMMAND_JOINTS):

            return (
                "ACTIVE_TARGET_SIZE_INVALID",
                (
                    "Active composed target does not contain "
                    "23 joint positions."
                ),
            )


        if not all(
            math.isfinite(value)
            for value in target_final
        ):

            return (
                "ACTIVE_TARGET_NONFINITE",
                (
                    "Active composed target contains "
                    "non-finite values."
                ),
            )


        # -----------------------------------------------------
        # The active JTC trajectory begins only when the
        # coordinator sends this goal.
        #
        # Preserve the complete Dashboard transition duration.
        # Do not subtract nominal-message transport or callback
        # latency from a trajectory that has not started yet.
        # -----------------------------------------------------

        remaining_duration_sec = float(
            duration_sec
        )


        remaining_duration_sec = max(
            0.05,
            remaining_duration_sec,
        )


        goal = FollowJointTrajectory.Goal()

        goal.trajectory.joint_names = list(
            COMMAND_JOINTS
        )


        point = JointTrajectoryPoint()

        point.positions = list(
            target_final
        )

        point.time_from_start = Duration(
            seconds=remaining_duration_sec
        ).to_msg()

        goal.trajectory.points = [
            point
        ]


        # Mark this nominal before the asynchronous send so the
        # 20 Hz timer can never transmit it twice.
        self._jtc_last_nominal_t0_sec = float(
            t0_sec
        )

        self._jtc_goal_sent = False
        self._jtc_goal_accepted = False
        self._jtc_goal_result_received = False

        self._jtc_goal_result_status = None
        self._jtc_goal_error_code = None
        self._jtc_goal_error_string = ""

        self._jtc_active_goal_duration_sec = (
            remaining_duration_sec
        )


        try:

            send_future = (
                self._jtc_action_client.send_goal_async(
                    goal
                )
            )

        except Exception as exc:

            self._jtc_goal_in_flight = False

            self._jtc_goal_error_code = -1

            self._jtc_goal_error_string = (
                "send_goal_async exception: "
                + str(exc)
            )

            return (
                "ACTIVE_GOAL_SEND_FAILED",
                self._jtc_goal_error_string,
            )


        self._jtc_goal_send_future = (
            send_future
        )

        self._jtc_goal_in_flight = True
        self._jtc_goal_sent = True


        send_future.add_done_callback(
            self._active_goal_response_callback
        )


        return (
            "ACTIVE_GOAL_SENDING",
            (
                "One composed FollowJointTrajectory goal "
                "sent for the new Dashboard nominal."
            ),
        )


    def _on_timer(self):

        self._sequence += 1

        enabled = bool(
            self.get_parameter(
                "enabled"
            ).value
        )

        command_mode = str(
            self.get_parameter(
                "command_mode"
            ).value
        ).strip().lower()

        active_command_output_enabled = bool(
            self.get_parameter(
                "active_command_output_enabled"
            ).value
        )

        jtc_action_name = str(
            self.get_parameter(
                "jtc_action_name"
            ).value
        )

        active_transport = str(
            self.get_parameter(
                "active_transport"
            ).value
        ).strip().lower()

        jtc_topic_name = str(
            self.get_parameter(
                "jtc_topic_name"
            ).value
        )

        command_mode_valid = (
            command_mode in (
                "shadow",
                "active",
            )
        )

        active_transport_valid = (
            active_transport in (
                "action_once",
                "continuous_topic",
            )
        )

        ownership_restart_required = (
            command_mode
            !=
            self._startup_command_mode
            or
            active_command_output_enabled
            !=
            self._startup_active_command_output_enabled
            or
            jtc_action_name
            !=
            self._startup_jtc_action_name
            or
            active_transport
            !=
            self._startup_active_transport
            or
            jtc_topic_name
            !=
            self._startup_jtc_topic_name
        )

        jtc_action_client_created = (
            self._jtc_action_client is not None
        )

        jtc_topic_publisher_created = (
            self._jtc_topic_pub is not None
        )

        jtc_transport_mutually_exclusive = not (
            jtc_action_client_created
            and
            jtc_topic_publisher_created
        )

        jtc_command_interface_created = (
            jtc_action_client_created
            or
            jtc_topic_publisher_created
        )

        jtc_topic_subscription_count = 0

        if self._jtc_topic_pub is not None:

            jtc_topic_subscription_count = int(
                self._jtc_topic_pub.get_subscription_count()
            )

        jtc_action_server_ready = False

        if self._jtc_action_client is not None:

            jtc_action_server_ready = bool(
                self._jtc_action_client.server_is_ready()
            )

        nominal_valid, nominal, nominal_reason = (
            self._validate_nominal()
        )

        correction_valid, correction, correction_reason = (
            self._validate_correction()
        )

        (
            dashboard_nominal_valid,
            dashboard_nominal,
            dashboard_nominal_progress,
            dashboard_nominal_active,
            dashboard_nominal_reason,
        ) = self._evaluate_dashboard_nominal()


        dashboard_shadow_published = False

        dashboard_vs_jtc_max_error_rad = None

        dashboard_vs_jtc_equivalent = False


        dashboard_tolerance = float(
            self.get_parameter(
                "dashboard_equivalence_tolerance_rad"
            ).value
        )


        if (
            not math.isfinite(
                dashboard_tolerance
            )
            or dashboard_tolerance < 0.0
        ):

            dashboard_tolerance = 0.025


        if dashboard_nominal_valid:

            self._publish_dashboard_shadow(
                dashboard_nominal
            )

            dashboard_shadow_published = True


            if nominal_valid:

                dashboard_vs_jtc_max_error_rad = max(
                    abs(
                        dashboard_value
                        -
                        jtc_value
                    )
                    for dashboard_value, jtc_value
                    in zip(
                        dashboard_nominal,
                        nominal,
                    )
                )


                dashboard_vs_jtc_equivalent = (
                    dashboard_vs_jtc_max_error_rad
                    <= dashboard_tolerance
                )


        candidate_published = False
        max_abs_delta = 0.0

        if not enabled:

            mode = "DISABLED"

            reason = (
                "Coordinator disabled."
            )

        elif not command_mode_valid:

            mode = "INVALID_COMMAND_MODE"

            reason = (
                "command_mode must be shadow or active; "
                "failing closed."
            )

        elif ownership_restart_required:

            mode = "OWNERSHIP_RESTART_REQUIRED"

            reason = (
                "Coordinator JTC ownership is startup-exclusive; "
                "restart the node to change command_mode, "
                "active_command_output_enabled, or "
                "jtc_action_name."
            )

        elif (
            command_mode == "active"
            and not active_command_output_enabled
        ):

            mode = "ACTIVE_OUTPUT_DISABLED"

            reason = (
                "Active mode requested but active command "
                "output is not armed; failing closed."
            )

        elif (
            command_mode == "active"
            and not active_transport_valid
        ):

            mode = "INVALID_ACTIVE_TRANSPORT"

            reason = (
                "active_transport must be action_once or "
                "continuous_topic; failing closed."
            )

        elif (
            command_mode == "active"
            and not jtc_transport_mutually_exclusive
        ):

            mode = "ACTIVE_TRANSPORT_CONFLICT"

            reason = (
                "Action and topic JTC command interfaces "
                "exist simultaneously; failing closed."
            )

        elif (
            command_mode == "active"
            and
            active_transport == "action_once"
            and
            self._jtc_action_client is None
        ):

            mode = "ACTIVE_INTERFACE_UNAVAILABLE"

            reason = (
                "action_once ACTIVE transport requested "
                "but no startup JTC ActionClient exists; "
                "failing closed."
            )

        elif (
            command_mode == "active"
            and
            active_transport == "action_once"
            and
            not jtc_action_server_ready
        ):

            mode = "ACTIVE_JTC_SERVER_UNAVAILABLE"

            reason = (
                "action_once coordinator owns the JTC "
                "ActionClient but the FollowJointTrajectory "
                "server is not ready; failing closed."
            )

        elif (
            command_mode == "active"
            and
            active_transport == "continuous_topic"
            and
            self._jtc_topic_pub is None
        ):

            mode = "ACTIVE_INTERFACE_UNAVAILABLE"

            reason = (
                "continuous_topic ACTIVE transport requested "
                "but no startup JTC topic publisher exists; "
                "failing closed."
            )

        elif (
            command_mode == "active"
            and
            active_transport == "continuous_topic"
            and
            jtc_topic_subscription_count < 1
        ):

            mode = "ACTIVE_JTC_TOPIC_UNAVAILABLE"

            reason = (
                "continuous_topic publisher has no JTC "
                "controller subscriber; failing closed."
            )

        elif not dashboard_nominal_valid:

            mode = (
                "WAITING_FOR_VALID_DASHBOARD_NOMINAL"
            )

            reason = dashboard_nominal_reason

        elif not correction_valid:

            mode = "WAITING_FOR_VALID_CORRECTION"

            reason = correction_reason

        else:

            # 05-06.03.16:
            #
            # The coordinator shadow candidate must use the
            # reconstructed Dashboard nominal as its upstream
            # nominal source.
            #
            # The downstream JTC reference remains only a
            # validation source.
            #
            #     q_final_shadow
            #         =
            #     q_dashboard_nominal
            #         +
            #     delta_q_balance
            #
            final_positions = [
                nominal_value + delta_value
                for nominal_value, delta_value
                in zip(
                    dashboard_nominal,
                    correction,
                )
            ]

            if not all(
                math.isfinite(value)
                for value in final_positions
            ):

                mode = "INVALID_COMPOSITION"

                reason = (
                    "composed reference contains "
                    "non-finite value"
                )

            else:

                max_abs_delta = max(
                    abs(value)
                    for value in correction
                )

                self._publish_candidate(
                    final_positions
                )

                candidate_published = True

                if command_mode == "active":

                    if (
                        active_transport
                        ==
                        "action_once"
                    ):

                        (
                            mode,
                            reason,
                        ) = self._maybe_send_active_goal(
                            correction,
                            dashboard_nominal_progress,
                        )

                    elif (
                        active_transport
                        ==
                        "continuous_topic"
                    ):

                        (
                            published,
                            topic_reason,
                        ) = self._publish_active_topic(
                            final_positions
                        )

                        if published:

                            mode = (
                                "ACTIVE_CONTINUOUS_TOPIC"
                            )

                            reason = (
                                "Continuous q_nominal + "
                                "delta_q_balance reference "
                                "published to JTC."
                            )

                        else:

                            mode = (
                                "ACTIVE_CONTINUOUS_TOPIC_"
                                "OUTPUT_FAILED"
                            )

                            reason = topic_reason

                    else:

                        mode = "INVALID_ACTIVE_TRANSPORT"

                        reason = (
                            "Unknown ACTIVE transport; "
                            "no JTC command issued."
                        )

                else:

                    mode = "SHADOW_COMPOSITION"

                    reason = (
                        "Dashboard nominal + balance correction "
                        "shadow composition valid."
                    )

        payload = {
            "schema_version":
                "humanoid.position-reference-coordinator-status.v1",

            "sequence":
                self._sequence,

            "mode":
                mode,

            "enabled":
                enabled,

            "command_mode":
                command_mode,

            "command_mode_valid":
                command_mode_valid,

            "active_command_output_enabled":
                active_command_output_enabled,

            "jtc_action_name":
                jtc_action_name,

            "jtc_topic_name":
                jtc_topic_name,

            "active_transport":
                active_transport,

            "active_transport_valid":
                active_transport_valid,

            "startup_active_transport":
                self._startup_active_transport,

            "startup_jtc_topic_name":
                self._startup_jtc_topic_name,

            # 05-06.03.17.5/.17.6E ownership topology.
            "shadow_only":
                not jtc_command_interface_created,

            "startup_command_mode":
                self._startup_command_mode,

            "startup_active_command_output_enabled":
                self._startup_active_command_output_enabled,

            "ownership_restart_required":
                ownership_restart_required,

            "jtc_action_client_created":
                jtc_action_client_created,

            "jtc_action_server_ready":
                jtc_action_server_ready,

            "jtc_topic_publisher_created":
                jtc_topic_publisher_created,

            "jtc_topic_subscription_count":
                jtc_topic_subscription_count,

            "jtc_transport_mutually_exclusive":
                jtc_transport_mutually_exclusive,

            "jtc_topic_publish_count":
                self._jtc_topic_publish_count,

            "jtc_topic_command_published":
                self._jtc_topic_publish_count > 0,

            "jtc_topic_last_publish_age_sec":
                self._age_sec(
                    self._jtc_topic_last_publish_time
                ),

            # 05-06.03.17.6 active JTC lifecycle.
            "jtc_goal_sent":
                self._jtc_goal_sent,

            "jtc_goal_in_flight":
                self._jtc_goal_in_flight,

            "jtc_goal_accepted":
                self._jtc_goal_accepted,

            "jtc_goal_result_received":
                self._jtc_goal_result_received,

            "jtc_goal_result_status":
                self._jtc_goal_result_status,

            "jtc_goal_error_code":
                self._jtc_goal_error_code,

            "jtc_goal_error_string":
                self._jtc_goal_error_string,

            "jtc_active_goal_duration_sec":
                self._jtc_active_goal_duration_sec,

            "jtc_command_output_created":
                (
                    self._jtc_goal_sent
                    or
                    self._jtc_topic_publish_count > 0
                ),

            "command_joint_count":
                len(COMMAND_JOINTS),

            "nominal_source":
                (
                    "/humanoid/control/"
                    "dashboard_position_nominal_candidate "
                    "(coordinator-interpolated)"
                ),

            "nominal_valid":
                dashboard_nominal_valid,

            "jtc_validation_source":
                (
                    "/position_trajectory_controller/"
                    "controller_state.reference.positions"
                ),

            "jtc_validation_valid":
                nominal_valid,

            "dashboard_nominal_source":
                (
                    "/humanoid/control/"
                    "dashboard_position_nominal_candidate"
                ),

            "dashboard_shadow_topic":
                (
                    "/humanoid/control/"
                    "dashboard_position_nominal_interpolated_shadow"
                ),

            "dashboard_nominal_received":
                self._dashboard_nominal_received,

            "dashboard_nominal_valid":
                dashboard_nominal_valid,

            "dashboard_nominal_active":
                dashboard_nominal_active,

            "dashboard_nominal_progress":
                dashboard_nominal_progress,

            "dashboard_nominal_duration_sec":
                self._dashboard_nominal_duration_sec,

            "dashboard_nominal_age_sec":
                self._age_sec(
                    self._dashboard_nominal_receive_time
                ),

            "dashboard_shadow_published":
                dashboard_shadow_published,

            "dashboard_vs_jtc_max_error_rad":
                dashboard_vs_jtc_max_error_rad,

            "dashboard_equivalence_tolerance_rad":
                dashboard_tolerance,

            "dashboard_vs_jtc_equivalent":
                dashboard_vs_jtc_equivalent,

            "dashboard_nominal_reason":
                dashboard_nominal_reason,

            "correction_valid":
                correction_valid,

            "candidate_published":
                candidate_published,

            "nominal_age_sec":
                self._age_sec(
                    self._dashboard_nominal_receive_time
                ),

            "jtc_validation_age_sec":
                self._age_sec(
                    self._nominal_receive_time
                ),

            "correction_age_sec":
                self._age_sec(
                    self._correction_receive_time
                ),

            "max_abs_correction_rad":
                max_abs_delta,

            "reason":
                reason,
        }

        self._publish_status(
            payload
        )


def main(args=None):

    rclpy.init(
        args=args
    )

    node = PositionReferenceCoordinator()

    try:

        rclpy.spin(
            node
        )

    except KeyboardInterrupt:
        pass

    finally:

        node.destroy_node()

        if rclpy.ok():

            rclpy.shutdown()


if __name__ == "__main__":
    main()
