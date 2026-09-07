#!/usr/bin/env python3

import json
import math

import rclpy
from rclpy.node import Node

from std_msgs.msg import String
from trajectory_msgs.msg import JointTrajectory
from trajectory_msgs.msg import JointTrajectoryPoint

from humanoid_control_msgs.msg import ContactState
from humanoid_control_msgs.msg import FallState
from humanoid_control_msgs.msg import FloatingBaseState
from humanoid_control_msgs.msg import HumanoidState
from humanoid_control_msgs.msg import JointPositionCorrection
from humanoid_control_msgs.msg import PowerState


class StandingPositionBalanceNode(Node):

    JOINT_NAMES = [
        # Left leg
        "left_hip_pitch_joint",
        "left_hip_roll_joint",
        "left_hip_yaw_joint",
        "left_knee_joint",
        "left_ankle_pitch_joint",
        "left_ankle_roll_joint",

        # Right leg
        "right_hip_pitch_joint",
        "right_hip_roll_joint",
        "right_hip_yaw_joint",
        "right_knee_joint",
        "right_ankle_pitch_joint",
        "right_ankle_roll_joint",

        # Waist / neck
        "waist_yaw_joint",
        "neck_yaw_joint",
        "neck_pitch_joint",

        # Right arm
        "right_shoulder_pitch_joint",
        "right_shoulder_roll_joint",
        "right_shoulder_yaw_joint",
        "right_elbow_joint",

        # Left arm
        "left_shoulder_pitch_joint",
        "left_shoulder_roll_joint",
        "left_shoulder_yaw_joint",
        "left_elbow_joint",
    ]

    LEFT_ANKLE_PITCH = 4
    LEFT_ANKLE_ROLL = 5

    RIGHT_ANKLE_PITCH = 10
    RIGHT_ANKLE_ROLL = 11

    POWER_HEALTH_NORMAL = 1

    def __init__(self):
        super().__init__("standing_position_balance_node")

        # ----------------------------------------------------------
        # Parameters
        # ----------------------------------------------------------

        self.declare_parameter("enabled", False)

        self.declare_parameter("control_rate_hz", 20.0)
        self.declare_parameter("input_timeout_sec", 0.75)
        self.declare_parameter("candidate_horizon_sec", 0.10)

        self.declare_parameter(
            "synchronized_state_topic",
            "/humanoid/state/synchronized",
        )
        self.declare_parameter(
            "floating_base_topic",
            "/humanoid/state/floating_base",
        )
        self.declare_parameter(
            "contact_topic",
            "/humanoid/state/contact",
        )
        self.declare_parameter(
            "fall_topic",
            "/humanoid/state/fall",
        )
        self.declare_parameter(
            "power_topic",
            "/humanoid/state/power",
        )
        self.declare_parameter(
            "joint_limit_topic",
            "/humanoid/safety/joint_limit_status",
        )
        self.declare_parameter(
            "thermal_topic",
            "/humanoid/safety/thermal_status",
        )
        self.declare_parameter(
            "estop_topic",
            "/humanoid/safety/estop_status",
        )

        self.declare_parameter(
            "candidate_topic",
            "/humanoid/control/standing_position_reference_candidate",
        )
        self.declare_parameter(
            "correction_topic",
            "/humanoid/control/standing_position_correction",
        )

        self.declare_parameter(
            "status_topic",
            "/humanoid/control/standing_position_balance_status",
        )

        self.declare_parameter("target_pelvis_roll_rad", 0.0)
        self.declare_parameter("target_pelvis_pitch_rad", 0.0)

        self.declare_parameter("pitch_angle_gain", 0.0)
        self.declare_parameter("pitch_rate_gain", 0.0)

        self.declare_parameter("roll_angle_gain", 0.0)
        self.declare_parameter("roll_rate_gain", 0.0)

        self.declare_parameter(
            "maximum_pitch_correction_rad",
            0.01,
        )
        self.declare_parameter(
            "maximum_roll_correction_rad",
            0.01,
        )

        self._control_rate_hz = float(
            self.get_parameter("control_rate_hz").value
        )

        self._input_timeout_sec = float(
            self.get_parameter("input_timeout_sec").value
        )

        self._candidate_horizon_sec = float(
            self.get_parameter("candidate_horizon_sec").value
        )

        # ----------------------------------------------------------
        # Runtime state
        # ----------------------------------------------------------

        self._state = None
        self._floating_base = None
        self._contact = None
        self._fall = None
        self._power = None

        self._joint_limit = None
        self._thermal = None
        self._estop = None

        self._rx_time = {}

        self._nominal = None

        self._sequence = 0

        # ----------------------------------------------------------
        # Publishers
        # ----------------------------------------------------------

        self._candidate_pub = self.create_publisher(
            JointTrajectory,
            str(self.get_parameter("candidate_topic").value),
            10,
        )

        self._correction_pub = self.create_publisher(
            JointPositionCorrection,
            str(self.get_parameter("correction_topic").value),
            10,
        )

        self._status_pub = self.create_publisher(
            String,
            str(self.get_parameter("status_topic").value),
            10,
        )

        # ----------------------------------------------------------
        # Subscribers
        # ----------------------------------------------------------

        self.create_subscription(
            HumanoidState,
            str(
                self.get_parameter(
                    "synchronized_state_topic"
                ).value
            ),
            self._state_cb,
            10,
        )

        self.create_subscription(
            FloatingBaseState,
            str(
                self.get_parameter(
                    "floating_base_topic"
                ).value
            ),
            self._floating_base_cb,
            10,
        )

        self.create_subscription(
            ContactState,
            str(self.get_parameter("contact_topic").value),
            self._contact_cb,
            10,
        )

        self.create_subscription(
            FallState,
            str(self.get_parameter("fall_topic").value),
            self._fall_cb,
            10,
        )

        self.create_subscription(
            PowerState,
            str(self.get_parameter("power_topic").value),
            self._power_cb,
            10,
        )

        self.create_subscription(
            String,
            str(self.get_parameter("joint_limit_topic").value),
            self._joint_limit_cb,
            10,
        )

        self.create_subscription(
            String,
            str(self.get_parameter("thermal_topic").value),
            self._thermal_cb,
            10,
        )

        self.create_subscription(
            String,
            str(self.get_parameter("estop_topic").value),
            self._estop_cb,
            10,
        )

        self._timer = self.create_timer(
            1.0 / self._control_rate_hz,
            self._control_cycle,
        )

        self.get_logger().info(
            "Standing position balance node started in "
            "shadow-candidate architecture."
        )

    # --------------------------------------------------------------
    # Time helpers
    # --------------------------------------------------------------

    def _now_sec(self):
        return self.get_clock().now().nanoseconds * 1.0e-9

    def _mark_rx(self, key):
        self._rx_time[key] = self._now_sec()

    def _fresh(self, key):
        stamp = self._rx_time.get(key)

        if stamp is None:
            return False

        age = self._now_sec() - stamp

        return (
            math.isfinite(age)
            and age >= 0.0
            and age <= self._input_timeout_sec
        )

    # --------------------------------------------------------------
    # Callbacks
    # --------------------------------------------------------------

    def _state_cb(self, msg):
        self._state = msg
        self._mark_rx("state")

    def _floating_base_cb(self, msg):
        self._floating_base = msg
        self._mark_rx("floating_base")

    def _contact_cb(self, msg):
        self._contact = msg
        self._mark_rx("contact")

    def _fall_cb(self, msg):
        self._fall = msg
        self._mark_rx("fall")

    def _power_cb(self, msg):
        self._power = msg
        self._mark_rx("power")

    @staticmethod
    def _parse_json_message(msg):
        try:
            value = json.loads(msg.data)
            if isinstance(value, dict):
                return value
        except Exception:
            pass

        return None

    def _joint_limit_cb(self, msg):
        self._joint_limit = self._parse_json_message(msg)
        self._mark_rx("joint_limit")

    def _thermal_cb(self, msg):
        self._thermal = self._parse_json_message(msg)
        self._mark_rx("thermal")

    def _estop_cb(self, msg):
        self._estop = self._parse_json_message(msg)
        self._mark_rx("estop")

    # --------------------------------------------------------------
    # Utilities
    # --------------------------------------------------------------

    @staticmethod
    def _clamp(value, maximum):
        maximum = abs(float(maximum))

        return max(
            -maximum,
            min(maximum, float(value)),
        )

    @staticmethod
    def _quaternion_roll_pitch(q):
        x = float(q.x)
        y = float(q.y)
        z = float(q.z)
        w = float(q.w)

        sinr_cosp = 2.0 * (w * x + y * z)
        cosr_cosp = 1.0 - 2.0 * (x * x + y * y)

        roll = math.atan2(
            sinr_cosp,
            cosr_cosp,
        )

        sinp = 2.0 * (w * y - z * x)

        if abs(sinp) >= 1.0:
            pitch = math.copysign(
                math.pi / 2.0,
                sinp,
            )
        else:
            pitch = math.asin(sinp)

        return roll, pitch

    def _extract_command_positions(self):
        if self._state is None:
            return None

        names = list(self._state.joint_names)
        positions = list(self._state.position)

        if len(names) != len(positions):
            return None

        table = {}

        for name, position in zip(names, positions):
            value = float(position)

            if not math.isfinite(value):
                return None

            table[name] = value

        try:
            return [
                table[name]
                for name in self.JOINT_NAMES
            ]
        except KeyError:
            return None

    # --------------------------------------------------------------
    # Validity
    # --------------------------------------------------------------

    def _evaluate_inputs(self):

        state_valid = (
            self._fresh("state")
            and self._state is not None
            and bool(self._state.joint_state_valid)
            and bool(self._state.imu_valid)
            and bool(self._state.synchronized)
        )

        floating_base_valid = (
            self._fresh("floating_base")
            and self._floating_base is not None
            and bool(
                self._floating_base.complete_state_valid
            )
        )

        contact_valid = (
            self._fresh("contact")
            and self._contact is not None
            and bool(self._contact.synchronized_inputs)
            and bool(self._contact.estimate_valid)
            and bool(self._contact.left_contact)
            and bool(self._contact.right_contact)
        )

        upright_value = getattr(
            FallState,
            "STATE_UPRIGHT",
            1,
        )

        fall_valid = (
            self._fresh("fall")
            and self._fall is not None
            and bool(self._fall.inputs_synchronized)
            and bool(self._fall.estimate_valid)
            and int(self._fall.state) == int(upright_value)
        )

        power_valid = (
            self._fresh("power")
            and self._power is not None
            and bool(self._power.input_fresh)
            and bool(self._power.state_valid)
            and int(self._power.health_state)
            == self.POWER_HEALTH_NORMAL
        )

        joint_limit_valid = (
            self._fresh("joint_limit")
            and isinstance(self._joint_limit, dict)
            and bool(
                self._joint_limit.get(
                    "contract_valid",
                    False,
                )
            )
            and bool(
                self._joint_limit.get(
                    "joint_state_valid",
                    False,
                )
            )
            and bool(
                self._joint_limit.get(
                    "state_synchronized",
                    False,
                )
            )
            and self._joint_limit.get(
                "limit_status_name"
            ) == "OK"
        )

        thermal_valid = (
            self._fresh("thermal")
            and isinstance(self._thermal, dict)
            and bool(
                self._thermal.get(
                    "contract_valid",
                    False,
                )
            )
            and self._thermal.get(
                "thermal_status_name"
            ) == "OK"
        )

        estop_valid = (
            self._fresh("estop")
            and isinstance(self._estop, dict)
            and bool(
                self._estop.get(
                    "contract_valid",
                    False,
                )
            )
            and self._estop.get(
                "estop_status_name"
            ) == "CLEAR"
            and bool(
                self._estop.get(
                    "passes_estop_gate",
                    False,
                )
            )
        )

        checks = {
            "state_valid": state_valid,
            "floating_base_valid": floating_base_valid,
            "contact_valid": contact_valid,
            "fall_valid": fall_valid,
            "power_valid": power_valid,
            "joint_limit_valid": joint_limit_valid,
            "thermal_valid": thermal_valid,
            "estop_valid": estop_valid,
        }

        return checks

    # --------------------------------------------------------------
    # Publishers
    # --------------------------------------------------------------

    def _publish_candidate(self, positions):

        msg = JointTrajectory()

        msg.header.stamp = (
            self.get_clock().now().to_msg()
        )

        msg.joint_names = list(
            self.JOINT_NAMES
        )

        point = JointTrajectoryPoint()

        point.positions = [
            float(value)
            for value in positions
        ]

        total_ns = int(
            self._candidate_horizon_sec
            * 1_000_000_000
        )

        point.time_from_start.sec = (
            total_ns // 1_000_000_000
        )

        point.time_from_start.nanosec = (
            total_ns % 1_000_000_000
        )

        msg.points = [point]

        self._candidate_pub.publish(msg)

    def _publish_correction(
        self,
        position_delta,
        valid,
        status_message,
    ):

        msg = JointPositionCorrection()

        msg.header.stamp = (
            self.get_clock().now().to_msg()
        )

        msg.sequence = int(
            self._sequence
        )

        msg.joint_names = list(
            self.JOINT_NAMES
        )

        if valid:

            values = [
                float(value)
                for value in position_delta
            ]

        else:

            # Fail closed:
            # an invalid correction is always explicitly zero.
            values = [
                0.0
            ] * len(self.JOINT_NAMES)

        msg.position_delta = values

        msg.valid = bool(valid)

        msg.source = (
            "standing_position_balance"
        )

        msg.status_message = str(
            status_message
        )

        self._correction_pub.publish(
            msg
        )

    def _publish_status(self, payload):

        msg = String()

        msg.data = json.dumps(
            payload,
            sort_keys=True,
            separators=(",", ":"),
        )

        self._status_pub.publish(msg)

    # --------------------------------------------------------------
    # Main control cycle
    # --------------------------------------------------------------

    def _control_cycle(self):

        self._sequence += 1

        enabled = bool(
            self.get_parameter("enabled").value
        )

        checks = self._evaluate_inputs()

        all_valid = all(
            checks.values()
        )

        pelvis_roll = 0.0
        pelvis_pitch = 0.0

        roll_rate = 0.0
        pitch_rate = 0.0

        pitch_request = 0.0
        roll_request = 0.0

        left_pitch_delta = 0.0
        right_pitch_delta = 0.0

        left_roll_delta = 0.0
        right_roll_delta = 0.0

        candidate_published = False
        captured_this_cycle = False

        if not enabled:

            self._nominal = None
            mode = "DISABLED"
            reason = "Balance enable parameter is false."

        elif not all_valid:

            # Fail closed.
            #
            # Discard the old nominal pose so that after recovery
            # the node captures the CURRENT measured configuration.
            self._nominal = None

            mode = "WAITING_FOR_VALID_STATE"

            failed = [
                name
                for name, valid in checks.items()
                if not valid
            ]

            reason = (
                "Waiting for valid inputs: "
                + ",".join(failed)
            )

        else:

            current_positions = (
                self._extract_command_positions()
            )

            if current_positions is None:

                self._nominal = None

                mode = "WAITING_FOR_VALID_STATE"
                reason = (
                    "Could not extract all 23 command "
                    "joint positions."
                )

            else:

                if self._nominal is None:

                    self._nominal = list(
                        current_positions
                    )

                    captured_this_cycle = True

                reference = list(
                    self._nominal
                )

                q = self._state.pelvis_orientation

                pelvis_roll, pelvis_pitch = (
                    self._quaternion_roll_pitch(q)
                )

                roll_rate = float(
                    self._state
                    .pelvis_angular_velocity
                    .x
                )

                pitch_rate = float(
                    self._state
                    .pelvis_angular_velocity
                    .y
                )

                target_roll = float(
                    self.get_parameter(
                        "target_pelvis_roll_rad"
                    ).value
                )

                target_pitch = float(
                    self.get_parameter(
                        "target_pelvis_pitch_rad"
                    ).value
                )

                roll_error = (
                    target_roll
                    - pelvis_roll
                )

                pitch_error = (
                    target_pitch
                    - pelvis_pitch
                )

                # --------------------------------------------------
                # First healthy cycle must be exactly bumpless.
                # --------------------------------------------------

                if not captured_this_cycle:

                    pitch_request = (
                        float(
                            self.get_parameter(
                                "pitch_angle_gain"
                            ).value
                        )
                        * pitch_error
                        -
                        float(
                            self.get_parameter(
                                "pitch_rate_gain"
                            ).value
                        )
                        * pitch_rate
                    )

                    roll_request = (
                        float(
                            self.get_parameter(
                                "roll_angle_gain"
                            ).value
                        )
                        * roll_error
                        -
                        float(
                            self.get_parameter(
                                "roll_rate_gain"
                            ).value
                        )
                        * roll_rate
                    )

                    pitch_request = self._clamp(
                        pitch_request,
                        self.get_parameter(
                            "maximum_pitch_correction_rad"
                        ).value,
                    )

                    roll_request = self._clamp(
                        roll_request,
                        self.get_parameter(
                            "maximum_roll_correction_rad"
                        ).value,
                    )

                # --------------------------------------------------
                # Historical sign mapping retained only as a
                # SHADOW position-reference candidate.
                #
                # This mapping will be experimentally verified
                # before any JTC connection.
                # --------------------------------------------------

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

                reference[
                    self.LEFT_ANKLE_PITCH
                ] += left_pitch_delta

                reference[
                    self.RIGHT_ANKLE_PITCH
                ] += right_pitch_delta

                reference[
                    self.LEFT_ANKLE_ROLL
                ] += left_roll_delta

                reference[
                    self.RIGHT_ANKLE_ROLL
                ] += right_roll_delta

                if all(
                    math.isfinite(float(v))
                    for v in reference
                ):

                    self._publish_candidate(
                        reference
                    )

                    candidate_published = True

                    mode = "SHADOW_BALANCE"

                    if captured_this_cycle:
                        reason = (
                            "Nominal pose captured; "
                            "first candidate is bumpless."
                        )
                    else:
                        reason = (
                            "Shadow position-reference "
                            "candidate valid."
                        )

                else:

                    self._nominal = None

                    mode = "WAITING_FOR_VALID_STATE"

                    reason = (
                        "Non-finite candidate reference."
                    )

        correction = [
            0.0
        ] * len(self.JOINT_NAMES)

        correction[
            self.LEFT_ANKLE_PITCH
        ] = left_pitch_delta

        correction[
            self.LEFT_ANKLE_ROLL
        ] = left_roll_delta

        correction[
            self.RIGHT_ANKLE_PITCH
        ] = right_pitch_delta

        correction[
            self.RIGHT_ANKLE_ROLL
        ] = right_roll_delta

        correction_valid = bool(
            candidate_published
        )

        self._publish_correction(
            correction,
            valid=correction_valid,
            status_message=reason,
        )

        status = {
            "schema_version": 1,
            "sequence": self._sequence,

            "mode": mode,
            "enabled": enabled,

            "shadow_only": True,

            "nominal_captured":
                self._nominal is not None,

            "nominal_captured_this_cycle":
                captured_this_cycle,

            "candidate_published":
                candidate_published,

            "correction_published":
                True,

            "correction_valid":
                correction_valid,

            "correction_joint_count":
                len(self.JOINT_NAMES),

            "command_joint_count":
                len(self.JOINT_NAMES),

            "pelvis_roll_rad":
                pelvis_roll,

            "pelvis_pitch_rad":
                pelvis_pitch,

            "roll_rate_rad_s":
                roll_rate,

            "pitch_rate_rad_s":
                pitch_rate,

            "pitch_request_rad":
                pitch_request,

            "roll_request_rad":
                roll_request,

            "left_ankle_pitch_delta_rad":
                left_pitch_delta,

            "right_ankle_pitch_delta_rad":
                right_pitch_delta,

            "left_ankle_roll_delta_rad":
                left_roll_delta,

            "right_ankle_roll_delta_rad":
                right_roll_delta,

            **checks,

            "all_required_inputs_valid":
                all_valid,

            "reason": reason,
        }

        self._publish_status(status)


def main(args=None):

    rclpy.init(args=args)

    node = StandingPositionBalanceNode()

    try:
        rclpy.spin(node)

    except KeyboardInterrupt:
        pass

    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == "__main__":
    main()
