#!/usr/bin/env python3

"""
MJCF-backed kinematic whole-body COM estimator for ASIMOV v1.

Inputs
------
/humanoid/state/synchronized
    humanoid_control_msgs/msg/HumanoidState

/humanoid/state/pelvis_imu
    humanoid_control_msgs/msg/PelvisImuState

Output
------
/humanoid/state/com
    humanoid_control_msgs/msg/ComState

Service
-------
~/reset
    std_srvs/srv/Trigger

Model source
------------
The estimator loads the canonical ASIMOV MJCF file with the MuJoCo Python
library. It uses the compiled body masses, inertial-frame positions, body
tree, joint axes, and joint transforms.

It does not consume MuJoCo runtime state, floating-base ground truth,
foot F/T, force-z, wrench, or center-of-pressure topics.
"""

import math
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

import mujoco
import numpy as np
import rclpy
from rclpy.executors import ExternalShutdownException
from diagnostic_msgs.msg import DiagnosticArray, DiagnosticStatus, KeyValue
from humanoid_control_msgs.msg import ComState, HumanoidState, PelvisImuState
from rclpy.node import Node
from rclpy.qos import (
    DurabilityPolicy,
    HistoryPolicy,
    QoSProfile,
    ReliabilityPolicy,
)
from std_srvs.srv import Trigger


def finite_sequence(values: Sequence[float]) -> bool:
    """Return True only when every supplied value is finite."""

    return all(math.isfinite(float(value)) for value in values)


def stamp_to_nanoseconds(stamp) -> int:
    """Convert a ROS Time-like message to integer nanoseconds."""

    return int(stamp.sec) * 1_000_000_000 + int(stamp.nanosec)


def copy_stamp(destination, source) -> None:
    """Copy sec and nanosec fields between ROS time messages."""

    destination.sec = int(source.sec)
    destination.nanosec = int(source.nanosec)


def rotation_x(angle: float) -> np.ndarray:
    """Return a rotation matrix around the x-axis."""

    cosine = math.cos(angle)
    sine = math.sin(angle)

    return np.asarray(
        [
            [1.0, 0.0, 0.0],
            [0.0, cosine, -sine],
            [0.0, sine, cosine],
        ],
        dtype=float,
    )


def rotation_y(angle: float) -> np.ndarray:
    """Return a rotation matrix around the y-axis."""

    cosine = math.cos(angle)
    sine = math.sin(angle)

    return np.asarray(
        [
            [cosine, 0.0, sine],
            [0.0, 1.0, 0.0],
            [-sine, 0.0, cosine],
        ],
        dtype=float,
    )


class MjcfComModel:
    """Compiled MuJoCo model used only for kinematics and COM calculation."""

    def __init__(
        self,
        model_path: str,
        pelvis_body_name: str,
        zero_assumed_joints: Sequence[str],
    ) -> None:
        self.model_path = Path(model_path).expanduser().resolve()
        self.pelvis_body_name = str(pelvis_body_name)
        self.zero_assumed_joints = set(
            str(value) for value in zero_assumed_joints
        )

        if not self.model_path.is_file():
            raise FileNotFoundError(self.model_path)

        self.model = mujoco.MjModel.from_xml_path(
            str(self.model_path)
        )
        self.data = mujoco.MjData(self.model)

        self.pelvis_body_id = mujoco.mj_name2id(
            self.model,
            mujoco.mjtObj.mjOBJ_BODY,
            self.pelvis_body_name,
        )

        if self.pelvis_body_id < 0:
            raise ValueError(
                f"Required MJCF body is missing: "
                f"{self.pelvis_body_name}"
            )

        self.joint_name_to_id: Dict[str, int] = {}

        for joint_id in range(self.model.njnt):
            joint_name = mujoco.mj_id2name(
                self.model,
                mujoco.mjtObj.mjOBJ_JOINT,
                joint_id,
            )

            if joint_name:
                self.joint_name_to_id[str(joint_name)] = joint_id

        self.model_link_count = max(int(self.model.nbody) - 1, 0)

        self.inertial_body_ids = [
            body_id
            for body_id in range(1, self.model.nbody)
            if float(self.model.body_mass[body_id]) > 0.0
        ]

        self.total_mass_kg = float(
            sum(
                float(self.model.body_mass[body_id])
                for body_id in self.inertial_body_ids
            )
        )

        if self.total_mass_kg <= 0.0:
            raise ValueError(
                "Compiled MJCF model has no positive body mass"
            )

        self.free_joint_count = sum(
            int(self.model.jnt_type[joint_id])
            == int(mujoco.mjtJoint.mjJNT_FREE)
            for joint_id in range(self.model.njnt)
        )

    def compute(
        self,
        joint_positions: Dict[str, float],
    ) -> Tuple[np.ndarray, int, int, List[str]]:
        """
        Apply ROS joint positions and calculate COM relative to pelvis_link.

        Returns:
            pelvis-relative COM,
            resolved joint count,
            zero-assumed joint count,
            unresolved joint descriptions.
        """

        self.data.qpos[:] = self.model.qpos0

        resolved_joint_names = set()
        zero_assumed_joint_names = set()
        unresolved: List[str] = []

        hinge_type = int(mujoco.mjtJoint.mjJNT_HINGE)
        slide_type = int(mujoco.mjtJoint.mjJNT_SLIDE)
        ball_type = int(mujoco.mjtJoint.mjJNT_BALL)
        free_type = int(mujoco.mjtJoint.mjJNT_FREE)

        for joint_name, joint_id in self.joint_name_to_id.items():
            joint_type = int(self.model.jnt_type[joint_id])
            qpos_address = int(self.model.jnt_qposadr[joint_id])

            if joint_type == free_type:
                # The result is relative to pelvis_link, so the simulated
                # floating-base world pose is deliberately not required.
                self.data.qpos[qpos_address:qpos_address + 3] = (
                    0.0,
                    0.0,
                    0.0,
                )

                # MuJoCo free-joint quaternion order is w, x, y, z.
                self.data.qpos[
                    qpos_address + 3:qpos_address + 7
                ] = (
                    1.0,
                    0.0,
                    0.0,
                    0.0,
                )
                continue

            if joint_type in (hinge_type, slide_type):
                if joint_name in joint_positions:
                    self.data.qpos[qpos_address] = float(
                        joint_positions[joint_name]
                    )
                    resolved_joint_names.add(joint_name)
                elif joint_name in self.zero_assumed_joints:
                    self.data.qpos[qpos_address] = 0.0
                    zero_assumed_joint_names.add(joint_name)
                else:
                    unresolved.append(joint_name)

                continue

            if joint_type == ball_type:
                unresolved.append(
                    f"{joint_name}(unsupported_ball_joint)"
                )

        # Fail closed when the synchronized state contains a joint that the
        # canonical MJCF model does not contain.
        for joint_name in joint_positions:
            if joint_name not in self.joint_name_to_id:
                unresolved.append(
                    f"{joint_name}(missing_from_mjcf)"
                )

        if unresolved:
            return (
                np.zeros(3, dtype=float),
                len(resolved_joint_names),
                len(zero_assumed_joint_names),
                sorted(set(unresolved)),
            )

        mujoco.mj_forward(self.model, self.data)

        weighted_position = np.zeros(3, dtype=float)

        for body_id in self.inertial_body_ids:
            body_mass = float(self.model.body_mass[body_id])
            body_inertial_position = np.asarray(
                self.data.xipos[body_id],
                dtype=float,
            )

            weighted_position += (
                body_mass * body_inertial_position
            )

        com_world = weighted_position / self.total_mass_kg

        pelvis_position_world = np.asarray(
            self.data.xpos[self.pelvis_body_id],
            dtype=float,
        )

        pelvis_rotation_world = np.asarray(
            self.data.xmat[self.pelvis_body_id],
            dtype=float,
        ).reshape(3, 3)

        com_pelvis = (
            pelvis_rotation_world.T
            @ (com_world - pelvis_position_world)
        )

        if not np.all(np.isfinite(com_pelvis)):
            raise ValueError(
                "Calculated pelvis-relative COM is non-finite"
            )

        return (
            com_pelvis,
            len(resolved_joint_names),
            len(zero_assumed_joint_names),
            [],
        )


class KinematicComEstimator(Node):
    """Whole-body COM estimator using the canonical compiled MJCF model."""

    def __init__(self) -> None:
        super().__init__("kinematic_com_estimator")

        # ------------------------------------------------------------------
        # Model configuration
        # ------------------------------------------------------------------
        self.declare_parameter(
            "mujoco_model_path",
            (
                "/home/member1/robot_project/humanoid_robot/ros2_ws/src/"
                "humanoid_mujoco/models/asimo/xmls/"
                "asimov_integration.xml"
            ),
        )
        self.declare_parameter("pelvis_body_name", "pelvis_link")
        self.declare_parameter(
            "zero_assumed_joints",
            ["left_toe_joint", "right_toe_joint"],
        )

        # ------------------------------------------------------------------
        # ROS interfaces
        # ------------------------------------------------------------------
        self.declare_parameter(
            "humanoid_state_topic",
            "/humanoid/state/synchronized",
        )
        self.declare_parameter(
            "pelvis_imu_topic",
            "/humanoid/state/pelvis_imu",
        )
        self.declare_parameter(
            "output_topic",
            "/humanoid/state/com",
        )
        self.declare_parameter("output_frame_id", "pelvis_link")
        self.declare_parameter("level_frame_id", "pelvis_level")

        # ------------------------------------------------------------------
        # Timing and filtering
        # ------------------------------------------------------------------
        self.declare_parameter("max_input_skew_sec", 0.020)
        self.declare_parameter("max_source_age_sec", 0.150)
        self.declare_parameter("future_tolerance_sec", 0.010)
        self.declare_parameter("min_dt_sec", 0.0005)
        self.declare_parameter("max_dt_sec", 0.0500)
        self.declare_parameter("velocity_lpf_tau_sec", 0.050)
        self.declare_parameter("diagnostic_rate_hz", 10.0)

        self.model_path = str(
            self.get_parameter("mujoco_model_path").value
        )
        self.pelvis_body_name = str(
            self.get_parameter("pelvis_body_name").value
        )
        self.zero_assumed_joints = [
            str(value)
            for value in self.get_parameter(
                "zero_assumed_joints"
            ).value
        ]

        self.humanoid_state_topic = str(
            self.get_parameter("humanoid_state_topic").value
        )
        self.pelvis_imu_topic = str(
            self.get_parameter("pelvis_imu_topic").value
        )
        self.output_topic = str(
            self.get_parameter("output_topic").value
        )
        self.output_frame_id = str(
            self.get_parameter("output_frame_id").value
        )
        self.level_frame_id = str(
            self.get_parameter("level_frame_id").value
        )

        self.max_input_skew_sec = float(
            self.get_parameter("max_input_skew_sec").value
        )
        self.max_source_age_sec = float(
            self.get_parameter("max_source_age_sec").value
        )
        self.future_tolerance_sec = float(
            self.get_parameter("future_tolerance_sec").value
        )
        self.min_dt_sec = float(
            self.get_parameter("min_dt_sec").value
        )
        self.max_dt_sec = float(
            self.get_parameter("max_dt_sec").value
        )
        self.velocity_lpf_tau_sec = float(
            self.get_parameter("velocity_lpf_tau_sec").value
        )
        self.diagnostic_rate_hz = float(
            self.get_parameter("diagnostic_rate_hz").value
        )

        # ------------------------------------------------------------------
        # Load and compile the canonical model once.
        # ------------------------------------------------------------------
        self.model: Optional[MjcfComModel] = None
        self.model_fault = ""

        try:
            self.model = MjcfComModel(
                model_path=self.model_path,
                pelvis_body_name=self.pelvis_body_name,
                zero_assumed_joints=self.zero_assumed_joints,
            )
        except Exception as exception:
            self.model_fault = (
                "Failed to load canonical MJCF model: "
                f"{type(exception).__name__}: {exception}"
            )
            self.get_logger().error(self.model_fault)

        # ------------------------------------------------------------------
        # ROS interfaces
        # ------------------------------------------------------------------
        state_qos = QoSProfile(
            history=HistoryPolicy.KEEP_LAST,
            depth=20,
            reliability=ReliabilityPolicy.RELIABLE,
            durability=DurabilityPolicy.VOLATILE,
        )

        diagnostic_qos = QoSProfile(
            history=HistoryPolicy.KEEP_LAST,
            depth=10,
            reliability=ReliabilityPolicy.RELIABLE,
            durability=DurabilityPolicy.VOLATILE,
        )

        self.humanoid_subscription = self.create_subscription(
            HumanoidState,
            self.humanoid_state_topic,
            self.humanoid_state_callback,
            state_qos,
        )

        self.pelvis_subscription = self.create_subscription(
            PelvisImuState,
            self.pelvis_imu_topic,
            self.pelvis_imu_callback,
            state_qos,
        )

        self.com_publisher = self.create_publisher(
            ComState,
            self.output_topic,
            state_qos,
        )

        self.diagnostic_publisher = self.create_publisher(
            DiagnosticArray,
            "/diagnostics",
            diagnostic_qos,
        )

        self.reset_service = self.create_service(
            Trigger,
            "~/reset",
            self.reset_callback,
        )

        self.diagnostic_timer = self.create_timer(
            1.0 / max(self.diagnostic_rate_hz, 1.0e-6),
            self.publish_diagnostics,
        )

        # ------------------------------------------------------------------
        # Runtime state
        # ------------------------------------------------------------------
        self.latest_humanoid_state: Optional[HumanoidState] = None

        self.sequence = 0
        self.previous_source_nanoseconds: Optional[int] = None
        self.previous_position_pelvis: Optional[np.ndarray] = None
        self.previous_position_level: Optional[np.ndarray] = None

        self.filtered_velocity_pelvis = np.zeros(3, dtype=float)
        self.filtered_velocity_level = np.zeros(3, dtype=float)

        self.velocity_valid = False

        self.last_source_age_sec = math.nan
        self.last_input_skew_sec = math.nan
        self.last_dt_sec = 0.0
        self.last_estimate_valid = False
        self.last_status_message = (
            "MJCF model loaded; waiting for synchronized state"
            if self.model is not None
            else self.model_fault
        )

        self.last_position_pelvis = np.zeros(3, dtype=float)
        self.last_position_level = np.zeros(3, dtype=float)
        self.last_velocity_pelvis = np.zeros(3, dtype=float)
        self.last_velocity_level = np.zeros(3, dtype=float)

        self.last_resolved_joint_count = 0
        self.last_zero_assumed_joint_count = 0

        if self.model is not None:
            self.get_logger().info(
                "Loaded canonical MJCF COM model: "
                f"{self.model.model_link_count} bodies, "
                f"{len(self.model.inertial_body_ids)} positive-mass bodies, "
                f"{self.model.total_mass_kg:.6f} kg."
            )

            self.get_logger().info(
                "Started MJCF-backed kinematic COM estimator with no "
                "F/T, CoP, wrench, or floating-base topic dependency."
            )

    def clear_velocity_history(self) -> None:
        """Reset finite-difference and low-pass-filter state."""

        self.previous_source_nanoseconds = None
        self.previous_position_pelvis = None
        self.previous_position_level = None

        self.filtered_velocity_pelvis = np.zeros(3, dtype=float)
        self.filtered_velocity_level = np.zeros(3, dtype=float)

        self.velocity_valid = False
        self.last_dt_sec = 0.0

    def reset_callback(
        self,
        request: Trigger.Request,
        response: Trigger.Response,
    ) -> Trigger.Response:
        """Reset only COM velocity history."""

        del request

        self.clear_velocity_history()

        response.success = self.model is not None

        if self.model is None:
            response.message = self.model_fault
        else:
            response.message = (
                "COM estimator reset; velocity history will be rebuilt"
            )

        return response

    def humanoid_state_callback(
        self,
        message: HumanoidState,
    ) -> None:
        """Store the latest synchronized robot state."""

        self.latest_humanoid_state = message

    def validate_humanoid_state(
        self,
        message: HumanoidState,
    ) -> Tuple[bool, str, Dict[str, float]]:
        """Validate flags and build a joint-position dictionary."""

        if not message.synchronized:
            return False, "HumanoidState synchronized flag is false", {}

        if not message.joint_state_valid:
            return False, "HumanoidState joint state is invalid", {}

        if not message.imu_valid:
            return False, "HumanoidState IMU state is invalid", {}

        if len(message.joint_names) != len(message.position):
            return (
                False,
                "Joint name and position array lengths differ",
                {},
            )

        if not finite_sequence(message.position):
            return False, "Joint positions contain a non-finite value", {}

        return (
            True,
            "HumanoidState valid",
            {
                str(name): float(position)
                for name, position in zip(
                    message.joint_names,
                    message.position,
                )
            },
        )

    def validate_pelvis_state(
        self,
        message: PelvisImuState,
    ) -> Tuple[bool, str]:
        """Validate calibrated Section 05-06.08 output."""

        if (
            message.calibration_state
            != PelvisImuState.CALIBRATION_READY
        ):
            return False, "Pelvis IMU calibration is not READY"

        if not message.bias_valid:
            return False, "Pelvis IMU gyro bias is invalid"

        if not message.estimate_valid:
            return False, "Pelvis IMU estimate is invalid"

        if not finite_sequence(
            [
                message.roll,
                message.pitch,
                message.source_age_sec,
            ]
        ):
            return False, "Pelvis IMU state contains non-finite data"

        return True, "PelvisImuState valid"

    def humanoid_source_stamp(self, message: HumanoidState):
        """Prefer the synchronized IMU timestamp."""

        if stamp_to_nanoseconds(message.imu_stamp) > 0:
            return message.imu_stamp

        return message.header.stamp

    def level_rotation(
        self,
        roll: float,
        pitch: float,
    ) -> np.ndarray:
        """Map pelvis-frame vectors into the gravity-leveled frame."""

        return rotation_y(pitch) @ rotation_x(roll)

    def update_velocity(
        self,
        source_nanoseconds: int,
        position_pelvis: np.ndarray,
        position_level: np.ndarray,
    ) -> Tuple[float, bool]:
        """Calculate and low-pass filter finite-difference COM velocity."""

        if self.previous_source_nanoseconds is None:
            self.previous_source_nanoseconds = source_nanoseconds
            self.previous_position_pelvis = position_pelvis.copy()
            self.previous_position_level = position_level.copy()
            self.velocity_valid = False
            return 0.0, False

        dt_sec = (
            source_nanoseconds
            - self.previous_source_nanoseconds
        ) * 1.0e-9

        if (
            dt_sec < self.min_dt_sec
            or dt_sec > self.max_dt_sec
        ):
            self.previous_source_nanoseconds = source_nanoseconds
            self.previous_position_pelvis = position_pelvis.copy()
            self.previous_position_level = position_level.copy()
            self.filtered_velocity_pelvis[:] = 0.0
            self.filtered_velocity_level[:] = 0.0
            self.velocity_valid = False
            return dt_sec, False

        raw_velocity_pelvis = (
            position_pelvis - self.previous_position_pelvis
        ) / dt_sec

        raw_velocity_level = (
            position_level - self.previous_position_level
        ) / dt_sec

        coefficient = (
            0.0
            if self.velocity_lpf_tau_sec <= 0.0
            else self.velocity_lpf_tau_sec
            / (self.velocity_lpf_tau_sec + dt_sec)
        )

        if not self.velocity_valid:
            self.filtered_velocity_pelvis = (
                raw_velocity_pelvis.copy()
            )
            self.filtered_velocity_level = (
                raw_velocity_level.copy()
            )
        else:
            self.filtered_velocity_pelvis = (
                coefficient * self.filtered_velocity_pelvis
                + (1.0 - coefficient) * raw_velocity_pelvis
            )
            self.filtered_velocity_level = (
                coefficient * self.filtered_velocity_level
                + (1.0 - coefficient) * raw_velocity_level
            )

        self.previous_source_nanoseconds = source_nanoseconds
        self.previous_position_pelvis = position_pelvis.copy()
        self.previous_position_level = position_level.copy()

        self.velocity_valid = bool(
            np.all(np.isfinite(self.filtered_velocity_pelvis))
            and np.all(np.isfinite(self.filtered_velocity_level))
        )

        return dt_sec, self.velocity_valid

    def publish_state(
        self,
        pelvis_message: PelvisImuState,
        source_age_sec: float,
        dt_sec: float,
        position_pelvis: np.ndarray,
        position_level: np.ndarray,
        resolved_joint_count: int,
        zero_assumed_joint_count: int,
        synchronized_inputs: bool,
        pelvis_attitude_valid: bool,
        velocity_valid: bool,
        estimate_valid: bool,
        status_message: str,
    ) -> None:
        """Publish one ComState."""

        output = ComState()

        output.header.stamp = self.get_clock().now().to_msg()
        output.header.frame_id = self.output_frame_id
        output.sequence = self.sequence
        self.sequence += 1

        copy_stamp(output.source_stamp, pelvis_message.source_stamp)

        output.source_age_sec = float(source_age_sec)
        output.dt_sec = float(dt_sec)

        output.position_pelvis.x = float(position_pelvis[0])
        output.position_pelvis.y = float(position_pelvis[1])
        output.position_pelvis.z = float(position_pelvis[2])

        output.velocity_pelvis.x = float(
            self.filtered_velocity_pelvis[0]
        )
        output.velocity_pelvis.y = float(
            self.filtered_velocity_pelvis[1]
        )
        output.velocity_pelvis.z = float(
            self.filtered_velocity_pelvis[2]
        )

        output.position_level.x = float(position_level[0])
        output.position_level.y = float(position_level[1])
        output.position_level.z = float(position_level[2])

        output.velocity_level.x = float(
            self.filtered_velocity_level[0]
        )
        output.velocity_level.y = float(
            self.filtered_velocity_level[1]
        )
        output.velocity_level.z = float(
            self.filtered_velocity_level[2]
        )

        output.level_frame_id = self.level_frame_id

        if self.model is None:
            output.total_mass_kg = 0.0
            output.model_link_count = 0
            output.inertial_link_count = 0
        else:
            output.total_mass_kg = float(
                self.model.total_mass_kg
            )
            output.model_link_count = int(
                self.model.model_link_count
            )
            output.inertial_link_count = int(
                len(self.model.inertial_body_ids)
            )

        output.resolved_joint_count = int(resolved_joint_count)
        output.zero_assumed_joint_count = int(
            zero_assumed_joint_count
        )

        output.robot_model_valid = self.model is not None
        output.synchronized_inputs = bool(synchronized_inputs)
        output.pelvis_attitude_valid = bool(
            pelvis_attitude_valid
        )
        output.velocity_valid = bool(velocity_valid)
        output.estimate_valid = bool(estimate_valid)
        output.status_message = str(status_message)

        self.com_publisher.publish(output)

        self.last_source_age_sec = float(source_age_sec)
        self.last_dt_sec = float(dt_sec)
        self.last_position_pelvis = position_pelvis.copy()
        self.last_position_level = position_level.copy()
        self.last_velocity_pelvis = (
            self.filtered_velocity_pelvis.copy()
        )
        self.last_velocity_level = (
            self.filtered_velocity_level.copy()
        )
        self.last_resolved_joint_count = int(
            resolved_joint_count
        )
        self.last_zero_assumed_joint_count = int(
            zero_assumed_joint_count
        )
        self.last_estimate_valid = bool(estimate_valid)
        self.last_status_message = str(status_message)

    def publish_invalid(
        self,
        pelvis_message: PelvisImuState,
        reason: str,
    ) -> None:
        """Publish an explicit invalid COM state."""

        zeros = np.zeros(3, dtype=float)

        self.publish_state(
            pelvis_message=pelvis_message,
            source_age_sec=0.0,
            dt_sec=0.0,
            position_pelvis=zeros,
            position_level=zeros,
            resolved_joint_count=0,
            zero_assumed_joint_count=0,
            synchronized_inputs=False,
            pelvis_attitude_valid=False,
            velocity_valid=False,
            estimate_valid=False,
            status_message=reason,
        )

    def pelvis_imu_callback(
        self,
        pelvis_message: PelvisImuState,
    ) -> None:
        """Calculate one whole-body COM state."""

        try:
            if self.model is None:
                self.publish_invalid(
                    pelvis_message,
                    self.model_fault,
                )
                return

            if self.latest_humanoid_state is None:
                self.publish_invalid(
                    pelvis_message,
                    "Waiting for HumanoidState input",
                )
                return

            humanoid_message = self.latest_humanoid_state

            (
                humanoid_valid,
                humanoid_reason,
                joint_positions,
            ) = self.validate_humanoid_state(humanoid_message)

            if not humanoid_valid:
                self.publish_invalid(
                    pelvis_message,
                    humanoid_reason,
                )
                return

            pelvis_valid, pelvis_reason = (
                self.validate_pelvis_state(pelvis_message)
            )

            if not pelvis_valid:
                self.publish_invalid(
                    pelvis_message,
                    pelvis_reason,
                )
                return

            humanoid_stamp = self.humanoid_source_stamp(
                humanoid_message
            )

            humanoid_nanoseconds = stamp_to_nanoseconds(
                humanoid_stamp
            )
            pelvis_nanoseconds = stamp_to_nanoseconds(
                pelvis_message.source_stamp
            )

            if (
                humanoid_nanoseconds <= 0
                or pelvis_nanoseconds <= 0
            ):
                self.publish_invalid(
                    pelvis_message,
                    "Input source timestamp is invalid",
                )
                return

            input_skew_sec = abs(
                humanoid_nanoseconds - pelvis_nanoseconds
            ) * 1.0e-9

            self.last_input_skew_sec = input_skew_sec

            if input_skew_sec > self.max_input_skew_sec:
                self.publish_invalid(
                    pelvis_message,
                    (
                        "HumanoidState and PelvisImuState skew "
                        f"exceeds limit: {input_skew_sec:.6f} s"
                    ),
                )
                return

            current_nanoseconds = self.get_clock().now().nanoseconds

            source_age_sec = (
                0.0
                if current_nanoseconds <= 0
                else (
                    current_nanoseconds - pelvis_nanoseconds
                ) * 1.0e-9
            )

            if source_age_sec > self.max_source_age_sec:
                self.publish_invalid(
                    pelvis_message,
                    (
                        "COM source state is stale: "
                        f"{source_age_sec:.6f} s"
                    ),
                )
                return

            if source_age_sec < -self.future_tolerance_sec:
                self.publish_invalid(
                    pelvis_message,
                    (
                        "COM source timestamp is in the future: "
                        f"{source_age_sec:.6f} s"
                    ),
                )
                return

            (
                position_pelvis,
                resolved_joint_count,
                zero_assumed_joint_count,
                unresolved_joints,
            ) = self.model.compute(joint_positions)

            if unresolved_joints:
                self.clear_velocity_history()

                self.publish_state(
                    pelvis_message=pelvis_message,
                    source_age_sec=source_age_sec,
                    dt_sec=0.0,
                    position_pelvis=np.zeros(3, dtype=float),
                    position_level=np.zeros(3, dtype=float),
                    resolved_joint_count=resolved_joint_count,
                    zero_assumed_joint_count=(
                        zero_assumed_joint_count
                    ),
                    synchronized_inputs=True,
                    pelvis_attitude_valid=True,
                    velocity_valid=False,
                    estimate_valid=False,
                    status_message=(
                        "Unresolved MJCF joints: "
                        + ", ".join(unresolved_joints)
                    ),
                )
                return

            position_level = (
                self.level_rotation(
                    float(pelvis_message.roll),
                    float(pelvis_message.pitch),
                )
                @ position_pelvis
            )

            dt_sec, velocity_valid = self.update_velocity(
                pelvis_nanoseconds,
                position_pelvis,
                position_level,
            )

            estimate_valid = bool(
                velocity_valid
                and self.model.total_mass_kg > 0.0
                and len(self.model.inertial_body_ids) > 0
            )

            status_message = (
                "MJCF kinematic whole-body COM estimate valid"
                if estimate_valid
                else "COM position valid; building velocity history"
            )

            self.publish_state(
                pelvis_message=pelvis_message,
                source_age_sec=source_age_sec,
                dt_sec=dt_sec,
                position_pelvis=position_pelvis,
                position_level=position_level,
                resolved_joint_count=resolved_joint_count,
                zero_assumed_joint_count=zero_assumed_joint_count,
                synchronized_inputs=True,
                pelvis_attitude_valid=True,
                velocity_valid=velocity_valid,
                estimate_valid=estimate_valid,
                status_message=status_message,
            )

        except Exception as exception:
            self.clear_velocity_history()

            error_text = (
                "Unhandled MJCF COM estimator exception: "
                f"{type(exception).__name__}: {exception}"
            )

            self.get_logger().error(error_text)
            self.publish_invalid(pelvis_message, error_text)

    def publish_diagnostics(self) -> None:
        """Publish COM-model and estimator diagnostics."""

        diagnostic_array = DiagnosticArray()
        diagnostic_array.header.stamp = self.get_clock().now().to_msg()

        status = DiagnosticStatus()
        status.name = "kinematic_com_estimator"
        status.hardware_id = "canonical_mjcf_mass_model"

        if self.model is None:
            status.level = DiagnosticStatus.ERROR
        elif self.last_estimate_valid:
            status.level = DiagnosticStatus.OK
        else:
            status.level = DiagnosticStatus.WARN

        status.message = self.last_status_message

        values = {
            "model_source": "canonical_mjcf",
            "model_path": self.model_path,
            "model_valid": self.model is not None,
            "estimate_valid": self.last_estimate_valid,
            "source_age_sec": self.last_source_age_sec,
            "input_skew_sec": self.last_input_skew_sec,
            "dt_sec": self.last_dt_sec,
            "resolved_joint_count": (
                self.last_resolved_joint_count
            ),
            "zero_assumed_joint_count": (
                self.last_zero_assumed_joint_count
            ),
            "com_pelvis_x": self.last_position_pelvis[0],
            "com_pelvis_y": self.last_position_pelvis[1],
            "com_pelvis_z": self.last_position_pelvis[2],
            "velocity_pelvis_x": self.last_velocity_pelvis[0],
            "velocity_pelvis_y": self.last_velocity_pelvis[1],
            "velocity_pelvis_z": self.last_velocity_pelvis[2],
            "total_mass_kg": (
                self.model.total_mass_kg
                if self.model is not None
                else 0.0
            ),
            "model_link_count": (
                self.model.model_link_count
                if self.model is not None
                else 0
            ),
            "inertial_link_count": (
                len(self.model.inertial_body_ids)
                if self.model is not None
                else 0
            ),
            "robot_description_dependency": "none",
            "floating_base_topic_dependency": "none",
            "foot_ft_dependency": "none",
            "force_z_dependency": "none",
            "cop_dependency": "none",
        }

        status.values = [
            KeyValue(key=str(key), value=str(value))
            for key, value in values.items()
        ]

        diagnostic_array.status.append(status)
        self.diagnostic_publisher.publish(diagnostic_array)


def main(args=None) -> None:
    """
    Run the kinematic COM estimator with guarded ROS shutdown handling.

    The exact rclpy subscription take-message conversion RuntimeError is
    ignored only after the ROS context has entered shutdown. The same
    exception is re-raised during normal operation.
    """

    rclpy.init(args=args)

    node = KinematicComEstimator()

    try:
        rclpy.spin(node)

    except KeyboardInterrupt:
        # Normal terminal or ros2 launch SIGINT shutdown.
        pass

    except ExternalShutdownException:
        # The executor detected that its ROS context was shut down.
        pass

    except RuntimeError as exception:
        shutdown_take_message_error = bool(
            not rclpy.ok()
            and (
                "Unable to convert call argument to Python object"
                in str(exception)
            )
        )

        if not shutdown_take_message_error:
            raise

    finally:
        try:
            node.destroy_node()

        except KeyboardInterrupt:
            # A second SIGINT may arrive while ROS entities are destroyed.
            pass

        except RuntimeError:
            # Ignore handle cleanup errors only after ROS shutdown begins.
            if rclpy.ok():
                raise

        finally:
            if rclpy.ok():
                rclpy.shutdown()


if __name__ == "__main__":
    main()
