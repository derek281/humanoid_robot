#!/usr/bin/env python3

import math
from typing import Dict, Optional

import numpy as np
import pinocchio as pin
import rclpy
from rclpy.node import Node
from std_srvs.srv import Trigger

from humanoid_control_msgs.msg import HumanoidState, ComState


CANONICAL_JOINTS = (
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
    "left_shoulder_pitch_joint",
    "left_shoulder_roll_joint",
    "left_shoulder_yaw_joint",
    "left_elbow_joint",
    "left_wrist_yaw_joint",
    "right_shoulder_pitch_joint",
    "right_shoulder_roll_joint",
    "right_shoulder_yaw_joint",
    "right_elbow_joint",
    "right_wrist_yaw_joint",
    "waist_yaw_joint",
    "neck_yaw_joint",
    "neck_pitch_joint",
)


class KinematicComEstimatorNode(Node):

    def __init__(self) -> None:
        super().__init__("kinematic_com_estimator")

        self.declare_parameter(
            "state_topic",
            "/humanoid/state/synchronized",
        )
        self.declare_parameter(
            "output_topic",
            "/humanoid/state/com",
        )
        self.declare_parameter(
            "model_file",
            "",
        )
        self.declare_parameter(
            "publish_rate_hz",
            100.0,
        )
        self.declare_parameter(
            "level_frame_id",
            "pelvis_level",
        )

        self.state_topic = str(
            self.get_parameter("state_topic").value
        )

        self.output_topic = str(
            self.get_parameter("output_topic").value
        )

        self.model_file = str(
            self.get_parameter("model_file").value
        )

        self.publish_rate_hz = float(
            self.get_parameter("publish_rate_hz").value
        )

        self.level_frame_id = str(
            self.get_parameter("level_frame_id").value
        )

        self.latest_state: Optional[HumanoidState] = None
        self.sequence = 0
        self.last_source_stamp_ns = None

        self.model_valid = False
        self.model = None
        self.data = None

        self._load_model()

        self.publisher = self.create_publisher(
            ComState,
            self.output_topic,
            10,
        )

        self.subscription = self.create_subscription(
            HumanoidState,
            self.state_topic,
            self._state_callback,
            10,
        )

        self.reset_service = self.create_service(
            Trigger,
            "/kinematic_com_estimator/reset",
            self._reset_callback,
        )

        period = 1.0 / max(self.publish_rate_hz, 1.0)

        self.timer = self.create_timer(
            period,
            self._publish,
        )

        self.get_logger().info(
            "KINEMATIC COM ESTIMATOR STARTED: "
            f"input={self.state_topic} "
            f"output={self.output_topic} "
            f"rate={self.publish_rate_hz:.1f} Hz "
            f"model_valid={self.model_valid}"
        )

    def _load_model(self) -> None:
        try:
            if not self.model_file:
                raise RuntimeError(
                    "model_file parameter is empty"
                )

            self.model = pin.buildModelFromMJCF(
                self.model_file
            )

            self.data = self.model.createData()

            self.model_valid = (
                self.model.nq > 0
                and self.model.nv > 0
            )

        except Exception as exc:
            self.model_valid = False

            self.get_logger().error(
                "Failed to load Pinocchio model: "
                f"{type(exc).__name__}: {exc}"
            )

    def _state_callback(
        self,
        msg: HumanoidState,
    ) -> None:
        self.latest_state = msg

    def _reset_callback(
        self,
        _request: Trigger.Request,
        response: Trigger.Response,
    ) -> Trigger.Response:

        self.sequence = 0
        self.latest_state = None

        response.success = True
        response.message = (
            "Kinematic CoM estimator reset"
        )

        return response

    @staticmethod
    def _finite(values) -> bool:
        return all(
            math.isfinite(float(value))
            for value in values
        )

    def _build_pinocchio_state(
        self,
        msg: HumanoidState,
    ):
        q = pin.neutral(self.model)
        v = np.zeros(self.model.nv)

        name_to_index: Dict[str, int] = {
            name: index
            for index, name in enumerate(msg.joint_names)
        }

        for expected_name in CANONICAL_JOINTS:
            if expected_name not in name_to_index:
                raise RuntimeError(
                    f"missing joint: {expected_name}"
                )

            source_index = name_to_index[expected_name]

            position = float(
                msg.position[source_index]
            )

            velocity = float(
                msg.velocity[source_index]
            )

            if not math.isfinite(position):
                raise RuntimeError(
                    f"non-finite position: {expected_name}"
                )

            if not math.isfinite(velocity):
                raise RuntimeError(
                    f"non-finite velocity: {expected_name}"
                )

            joint_id = self.model.getJointId(
                expected_name
            )

            if joint_id == 0:
                raise RuntimeError(
                    "Pinocchio joint not found: "
                    f"{expected_name}"
                )

            joint = self.model.joints[joint_id]

            idx_q = joint.idx_q
            idx_v = joint.idx_v

            if joint.nq != 1 or joint.nv != 1:
                raise RuntimeError(
                    "Unexpected joint dimension: "
                    f"{expected_name} "
                    f"nq={joint.nq} nv={joint.nv}"
                )

            q[idx_q] = position
            v[idx_v] = velocity

        return q, v

    @staticmethod
    def _quaternion_roll_pitch(
        x: float,
        y: float,
        z: float,
        w: float,
    ):
        norm = math.sqrt(
            x * x + y * y + z * z + w * w
        )

        if not math.isfinite(norm) or norm < 1.0e-9:
            raise RuntimeError(
                "invalid pelvis quaternion"
            )

        x /= norm
        y /= norm
        z /= norm
        w /= norm

        sinr_cosp = 2.0 * (
            w * x + y * z
        )

        cosr_cosp = 1.0 - 2.0 * (
            x * x + y * y
        )

        roll = math.atan2(
            sinr_cosp,
            cosr_cosp,
        )

        sinp = 2.0 * (
            w * y - z * x
        )

        sinp = max(
            -1.0,
            min(1.0, sinp),
        )

        pitch = math.asin(sinp)

        return roll, pitch

    @staticmethod
    def _level_rotation(
        roll: float,
        pitch: float,
    ) -> np.ndarray:

        cr = math.cos(roll)
        sr = math.sin(roll)

        cp = math.cos(pitch)
        sp = math.sin(pitch)

        rx = np.array(
            [
                [1.0, 0.0, 0.0],
                [0.0, cr, -sr],
                [0.0, sr, cr],
            ],
            dtype=float,
        )

        ry = np.array(
            [
                [cp, 0.0, sp],
                [0.0, 1.0, 0.0],
                [-sp, 0.0, cp],
            ],
            dtype=float,
        )

        return ry @ rx

    def _publish_invalid(
        self,
        reason: str,
    ) -> None:

        output = ComState()

        output.header.stamp = (
            self.get_clock().now().to_msg()
        )

        output.header.frame_id = "pelvis_link"

        output.sequence = self.sequence
        self.sequence += 1

        output.robot_model_valid = (
            bool(self.model_valid)
        )

        output.synchronized_inputs = False
        output.pelvis_attitude_valid = False
        output.velocity_valid = False
        output.estimate_valid = False

        output.level_frame_id = (
            self.level_frame_id
        )

        output.status_message = reason

        self.publisher.publish(output)

    def _publish(self) -> None:

        if not self.model_valid:
            self._publish_invalid(
                "Pinocchio model invalid"
            )
            return

        msg = self.latest_state

        if msg is None:
            self._publish_invalid(
                "waiting for synchronized HumanoidState"
            )
            return

        if (
            not msg.joint_state_valid
            or not msg.imu_valid
            or not msg.synchronized
        ):
            self._publish_invalid(
                "HumanoidState validity contract failed"
            )
            return

        try:
            q, v = self._build_pinocchio_state(
                msg
            )

            pin.forwardKinematics(
                self.model,
                self.data,
                q,
                v,
            )

            com_position = pin.centerOfMass(
                self.model,
                self.data,
                q,
                v,
            )

            com_velocity = np.array(
                self.data.vcom[0],
                dtype=float,
            )

            com_position = np.array(
                com_position,
                dtype=float,
            )

            if (
                com_position.shape[0] != 3
                or com_velocity.shape[0] != 3
            ):
                raise RuntimeError(
                    "unexpected CoM vector dimension"
                )

            if not self._finite(
                com_position
            ):
                raise RuntimeError(
                    "non-finite CoM position"
                )

            if not self._finite(
                com_velocity
            ):
                raise RuntimeError(
                    "non-finite CoM velocity"
                )

            orientation = (
                msg.pelvis_orientation
            )

            roll, pitch = (
                self._quaternion_roll_pitch(
                    orientation.x,
                    orientation.y,
                    orientation.z,
                    orientation.w,
                )
            )

            level_rotation = (
                self._level_rotation(
                    roll,
                    pitch,
                )
            )

            level_position = (
                level_rotation @ com_position
            )

            level_velocity = (
                level_rotation @ com_velocity
            )

            output = ComState()

            output.header.stamp = (
                msg.header.stamp
            )

            output.header.frame_id = (
                "pelvis_link"
            )

            output.sequence = self.sequence
            self.sequence += 1

            output.source_stamp = (
                msg.header.stamp
            )

            now = self.get_clock().now()

            source_ns = (
                int(msg.header.stamp.sec)
                * 1_000_000_000
                + int(msg.header.stamp.nanosec)
            )

            now_ns = int(
                now.nanoseconds
            )

            age_sec = max(
                0.0,
                (now_ns - source_ns)
                * 1.0e-9,
            )

            if (
                self.last_source_stamp_ns is None
                or source_ns <= self.last_source_stamp_ns
            ):
                dt_sec = 0.0
            else:
                dt_sec = (
                    source_ns
                    - self.last_source_stamp_ns
                ) * 1.0e-9

            self.last_source_stamp_ns = source_ns

            output.source_age_sec = age_sec
            output.dt_sec = float(dt_sec)

            output.position_pelvis.x = float(
                com_position[0]
            )
            output.position_pelvis.y = float(
                com_position[1]
            )
            output.position_pelvis.z = float(
                com_position[2]
            )

            output.velocity_pelvis.x = float(
                com_velocity[0]
            )
            output.velocity_pelvis.y = float(
                com_velocity[1]
            )
            output.velocity_pelvis.z = float(
                com_velocity[2]
            )

            output.position_level.x = float(
                level_position[0]
            )
            output.position_level.y = float(
                level_position[1]
            )
            output.position_level.z = float(
                level_position[2]
            )

            output.velocity_level.x = float(
                level_velocity[0]
            )
            output.velocity_level.y = float(
                level_velocity[1]
            )
            output.velocity_level.z = float(
                level_velocity[2]
            )

            output.level_frame_id = (
                self.level_frame_id
            )

            total_mass = sum(
                float(inertia.mass)
                for inertia in self.model.inertias
                if float(inertia.mass) > 0.0
            )

            output.total_mass_kg = (
                total_mass
            )

            output.model_link_count = int(
                self.model.njoints - 1
            )

            output.inertial_link_count = int(
                sum(
                    1
                    for inertia in self.model.inertias
                    if float(inertia.mass) > 0.0
                )
            )

            output.resolved_joint_count = int(
                len(CANONICAL_JOINTS)
            )

            output.zero_assumed_joint_count = 0

            output.robot_model_valid = True
            output.synchronized_inputs = True
            output.pelvis_attitude_valid = True
            output.velocity_valid = True
            output.estimate_valid = True

            output.status_message = (
                "kinematic CoM valid"
            )

            self.publisher.publish(output)

        except Exception as exc:

            self._publish_invalid(
                "CoM computation failed: "
                f"{type(exc).__name__}: {exc}"
            )


def main(args=None) -> None:

    rclpy.init(args=args)

    node = KinematicComEstimatorNode()

    try:
        rclpy.spin(node)
    finally:
        node.destroy_node()

        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
