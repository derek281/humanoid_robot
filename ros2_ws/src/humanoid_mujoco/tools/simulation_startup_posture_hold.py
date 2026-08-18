#!/usr/bin/env python3

"""
Simulation-only startup joint-posture holder for Section 05-06.16.

Purpose
-------
The uncontrolled floating-base humanoid begins falling immediately after
reset_world. That motion prevents the conservative contact estimator from
committing a support mode during static-geometry validation.

This node captures the current actuated-joint positions and publishes bounded
joint-space PD effort commands through safe_effort_controller.

Mandatory input
---------------
/joint_states
    sensor_msgs/msg/JointState

Output
------
/safe_effort_controller/commands
    std_msgs/msg/Float64MultiArray

Services
--------
~/capture_and_enable
    Capture the current actuated-joint position vector and enable holding.

~/arm_capture_on_next_state
    Clear all cached pre-reset measurements and arm automatic capture of the
    first fresh complete joint state plus fresh pelvis IMU sample.

~/disable
    Disable holding and publish zero effort.

Safety and architectural constraints
------------------------------------
1. Simulation-only validation utility.
2. No foot F/T, force-z, wrench, CoP, contact sensor, or ground-truth input.
3. The desired posture is captured from measured joint positions.
4. Commands are clamped to the canonical ASIMOV/ENCOS rated torque limits.
5. Peak torque operation is disabled.
6. The holder may publish /safe_effort_controller/commands only while it is
   the sole publisher on that final-effort topic.
7. Fresh-state bootstrap capture explicitly discards all pre-arm joint and
   pelvis-IMU samples so a reset cannot accidentally capture stale fallen state.
8. The standing-command gate remains DISARMED.
9. This node is not the final humanoid standing controller.
"""

from __future__ import annotations

import math
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import mujoco
import yaml
from ament_index_python.packages import (
    get_package_share_directory,
)

import rclpy
from rclpy.node import Node
from rcl_interfaces.srv import GetParameters
from rclpy.qos import QoSProfile, ReliabilityPolicy
from sensor_msgs.msg import Imu, JointState
from std_msgs.msg import Float64MultiArray
from std_srvs.srv import Trigger


MJCF_MODEL_PATH = Path(
    "/home/member1/robot_project/humanoid_robot/ros2_ws/src/"
    "humanoid_mujoco/models/asimo/xmls/asimov_integration.xml"
)

COMMAND_TOPIC = "/safe_effort_controller/commands"
JOINT_STATE_TOPIC = "/joint_states"
IMU_TOPIC = "/pelvis_imu_broadcaster/imu"

EFFORT_CONTRACT_FILENAME = (
    "asimov_v1_effort_limit_contract.yaml"
)

TORQUE_LIMIT_POLICY = "RATED_ONLY"
PEAK_OPERATION_ALLOWED = False

# Simulation-only startup standing targets for joints whose canonical
# zero position lies on a physical joint limit.
#
# These targets are deliberately farther inside the legal range than the
# joint-limit checker's 0.05 rad warning margin. The startup holder moves
# toward them gradually rather than applying an instantaneous reference jump.
STARTUP_INTERIOR_REFERENCE_TARGET_RAD = {
    "left_knee_joint": 0.08,
    "right_knee_joint": -0.08,
    "right_shoulder_roll_joint": 0.08,
    "right_elbow_joint": -0.08,
    "left_shoulder_roll_joint": -0.08,
    "left_elbow_joint": 0.08,
}

STARTUP_INTERIOR_REFERENCE_RAMP_RATE_RAD_S = 0.02
STARTUP_HOLDER_PERIOD_SEC = 0.010

STARTUP_INTERIOR_REFERENCE_STEP_RAD = (
    STARTUP_INTERIOR_REFERENCE_RAMP_RATE_RAD_S
    * STARTUP_HOLDER_PERIOD_SEC
)


def load_rated_torque_limits(
    controller_joints: List[str],
) -> Tuple[Dict[str, float], Path]:
    """Load canonical ENCOS rated torque limits for controller joints."""

    contract_path = (
        Path(
            get_package_share_directory(
                "humanoid_safety"
            )
        )
        / "config"
        / EFFORT_CONTRACT_FILENAME
    )

    if not contract_path.is_file():
        raise FileNotFoundError(
            "Effort-limit contract is missing: "
            f"{contract_path}"
        )

    with contract_path.open(
        "r",
        encoding="utf-8",
    ) as stream:
        contract = yaml.safe_load(stream)

    if not isinstance(contract, dict):
        raise RuntimeError(
            "Effort-limit contract root must be a mapping"
        )

    if contract.get("schema_version") != 2:
        raise RuntimeError(
            "Unsupported effort-limit contract schema"
        )

    if contract.get("robot_id") != "asimov_v1":
        raise RuntimeError(
            "Effort-limit contract is not for asimov_v1"
        )

    if contract.get("units") != "N*m":
        raise RuntimeError(
            "Effort-limit contract must use N*m"
        )

    qualification = contract.get(
        "qualification"
    )

    if not isinstance(
        qualification,
        dict,
    ):
        raise RuntimeError(
            "Effort-limit qualification section is missing"
        )

    if (
        qualification.get(
            "hardware_specification_complete"
        )
        is not True
    ):
        raise RuntimeError(
            "Hardware specification is incomplete"
        )

    if (
        qualification.get(
            "hardware_torque_limits_validated"
        )
        is not True
    ):
        raise RuntimeError(
            "Hardware rated torque limits are unvalidated"
        )

    joints = contract.get(
        "joints"
    )

    if not isinstance(joints, list):
        raise RuntimeError(
            "Effort-limit joint table is missing"
        )

    entries: Dict[str, dict] = {}

    for entry in joints:
        if not isinstance(entry, dict):
            raise RuntimeError(
                "Malformed effort-limit joint entry"
            )

        name = entry.get("name")

        if not isinstance(name, str) or not name:
            raise RuntimeError(
                "Effort-limit joint name is invalid"
            )

        if name in entries:
            raise RuntimeError(
                f"Duplicate effort-limit joint: {name}"
            )

        entries[name] = entry

    limits: Dict[str, float] = {}

    for joint_name in controller_joints:
        entry = entries.get(
            joint_name
        )

        if entry is None:
            raise RuntimeError(
                "No rated torque contract for controller joint: "
                f"{joint_name}"
            )

        if (
            entry.get(
                "real_hardware_actuated"
            )
            is not True
        ):
            raise RuntimeError(
                "Controller joint is not qualified as actuated: "
                f"{joint_name}"
            )

        rated = float(
            entry.get(
                "rated_torque_nm"
            )
        )

        if (
            not math.isfinite(rated)
            or rated <= 0.0
        ):
            raise RuntimeError(
                "Invalid rated torque for "
                f"{joint_name}: {rated}"
            )

        limits[joint_name] = rated

    if len(limits) != len(controller_joints):
        raise RuntimeError(
            "Rated torque map does not match controller joint count"
        )

    return limits, contract_path


# Simulation-only startup attitude stabilization.
#
# These gains intentionally start conservatively. They supplement the
# existing joint-space PD; they do not replace it.
ATTITUDE_PITCH_KP = 20.0
ATTITUDE_PITCH_KD = 4.0

ATTITUDE_ROLL_KP = 20.0
ATTITUDE_ROLL_KD = 4.0

# Hip contribution is deliberately smaller than ankle contribution.
HIP_ATTITUDE_SHARE = 0.25

# Additional correction limits, before the existing actuator clamp.
MAX_ANKLE_PITCH_CORRECTION_NM = 10.0
MAX_ANKLE_ROLL_CORRECTION_NM = 8.0
MAX_HIP_PITCH_CORRECTION_NM = 6.0
MAX_HIP_ROLL_CORRECTION_NM = 5.0

# Do not attempt aggressive recovery after the robot is already fallen.
MAX_ATTITUDE_CONTROL_ERROR_RAD = 0.40


def finite(value: float) -> bool:
    """Return True only for a finite numeric value."""

    return math.isfinite(float(value))


def quaternion_to_roll_pitch(
    x: float,
    y: float,
    z: float,
    w: float,
) -> Tuple[float, float]:
    """Convert a normalized quaternion to roll and pitch."""

    norm = math.sqrt(
        x * x
        + y * y
        + z * z
        + w * w
    )

    if (
        not finite(norm)
        or norm <= 1.0e-12
    ):
        raise ValueError(
            "invalid pelvis IMU quaternion"
        )

    x /= norm
    y /= norm
    z /= norm
    w /= norm

    sin_roll_cos_pitch = 2.0 * (
        w * x + y * z
    )

    cos_roll_cos_pitch = 1.0 - 2.0 * (
        x * x + y * y
    )

    roll = math.atan2(
        sin_roll_cos_pitch,
        cos_roll_cos_pitch,
    )

    sin_pitch = 2.0 * (
        w * y - z * x
    )

    sin_pitch = max(
        -1.0,
        min(
            1.0,
            sin_pitch,
        ),
    )

    pitch = math.asin(
        sin_pitch
    )

    return roll, pitch


def load_controller_joints_from_runtime(
    node: Node,
) -> List[str]:
    """
    Read the authoritative ros2_control joint order.

    ROS 2 Humble exposes node parameters through the standard
    rcl_interfaces/srv/GetParameters service. This avoids relying on
    unavailable rclpy parameter-client helper modules and avoids making
    assumptions about controller YAML nesting.
    """

    service_name = (
        "/safe_effort_controller/get_parameters"
    )

    client = node.create_client(
        GetParameters,
        service_name,
    )

    if not client.wait_for_service(
        timeout_sec=10.0,
    ):
        raise RuntimeError(
            "Controller parameter service is unavailable: "
            f"{service_name}"
        )

    request = GetParameters.Request()
    request.names = [
        "joints",
    ]

    future = client.call_async(
        request
    )

    rclpy.spin_until_future_complete(
        node,
        future,
        timeout_sec=10.0,
    )

    if not future.done():
        raise RuntimeError(
            "Timed out while reading the live controller "
            "joint parameter"
        )

    exception = future.exception()

    if exception is not None:
        raise RuntimeError(
            "Controller parameter request failed: "
            f"{type(exception).__name__}: {exception}"
        )

    response = future.result()

    if (
        response is None
        or len(response.values) != 1
    ):
        raise RuntimeError(
            "Controller parameter response did not contain "
            "exactly one value"
        )

    joints = [
        str(joint_name)
        for joint_name
        in response.values[0].string_array_value
    ]

    if not joints:
        raise RuntimeError(
            "The live safe_effort_controller joints "
            "parameter is empty"
        )

    if len(joints) != len(set(joints)):
        raise RuntimeError(
            "The live controller joint list contains duplicates"
        )

    return joints


def joint_gains(
    joint_name: str,
) -> Tuple[float, float]:
    """
    Return simulation-only proportional and derivative gains.

    Large leg gains are required because pure joint-space PD must create
    the static support torque through a small position error. Every command
    remains clamped to the canonical ASIMOV/ENCOS rated torque limit.
    """

    if "knee" in joint_name:
        return 500.0, 40.0

    if (
        "hip" in joint_name
        or "ankle" in joint_name
    ):
        return 400.0, 32.0

    if "waist" in joint_name:
        return 140.0, 12.0

    if "shoulder" in joint_name:
        return 90.0, 8.0

    if "elbow" in joint_name:
        return 70.0, 7.0

    if "neck" in joint_name:
        return 35.0, 3.0

    return 60.0, 6.0


class SimulationStartupPostureHold(Node):
    """Bounded joint-space PD hold for static MuJoCo validation."""

    def __init__(self) -> None:
        super().__init__(
            "simulation_startup_posture_hold"
        )

        self.controller_joints = (
            load_controller_joints_from_runtime(
                self
            )
        )
        (
            self.rated_torque_limits_nm,
            self.rated_torque_contract_path,
        ) = load_rated_torque_limits(
            self.controller_joints
        )

        if not MJCF_MODEL_PATH.is_file():
            raise FileNotFoundError(
                f"Canonical MJCF model is missing: "
                f"{MJCF_MODEL_PATH}"
            )

        self.model = mujoco.MjModel.from_xml_path(
            str(MJCF_MODEL_PATH)
        )

        self.command_limits: Dict[str, float] = {}
        self.actuator_id_by_joint: Dict[str, int] = {}

        # Resolve MJCF actuators through their transmission target.
        #
        # An MJCF actuator object does not have to share the name of the
        # joint it drives. The authoritative relationship is:
        #
        #     actuator_trnid[actuator_id, 0] == joint_id
        #
        # Restrict the search to joint transmission types so a tendon or
        # site actuator with an equal numeric target ID cannot be selected.
        joint_transmission_types = {
            int(mujoco.mjtTrn.mjTRN_JOINT),
        }

        if hasattr(
            mujoco.mjtTrn,
            "mjTRN_JOINTINPARENT",
        ):
            joint_transmission_types.add(
                int(
                    mujoco.mjtTrn.mjTRN_JOINTINPARENT
                )
            )

        for joint_name in self.controller_joints:
            joint_id = mujoco.mj_name2id(
                self.model,
                mujoco.mjtObj.mjOBJ_JOINT,
                joint_name,
            )

            if joint_id < 0:
                raise RuntimeError(
                    "Controller joint is missing from the "
                    f"canonical MJCF: {joint_name}"
                )

            matching_actuator_ids = []

            for actuator_id in range(
                int(self.model.nu)
            ):
                transmission_type = int(
                    self.model.actuator_trntype[
                        actuator_id
                    ]
                )

                transmission_target_id = int(
                    self.model.actuator_trnid[
                        actuator_id,
                        0,
                    ]
                )

                if (
                    transmission_type
                    in joint_transmission_types
                    and transmission_target_id
                    == int(joint_id)
                ):
                    matching_actuator_ids.append(
                        actuator_id
                    )

            if len(matching_actuator_ids) != 1:
                raise RuntimeError(
                    "Expected exactly one MJCF actuator "
                    f"targeting joint {joint_name}, found "
                    f"{len(matching_actuator_ids)}: "
                    f"{matching_actuator_ids}"
                )

            actuator_id = int(
                matching_actuator_ids[0]
            )

            self.actuator_id_by_joint[
                joint_name
            ] = actuator_id

            actuator_name = mujoco.mj_id2name(
                self.model,
                mujoco.mjtObj.mjOBJ_ACTUATOR,
                actuator_id,
            )

            if not actuator_name:
                actuator_name = (
                    f"<unnamed-actuator-{actuator_id}>"
                )

            # MJCF is used only to validate the one-to-one
            # controller-joint -> MuJoCo-actuator mapping.
            #
            # The authoritative effort clamp comes exclusively from the
            # canonical ASIMOV/ENCOS rated-torque contract. MJCF ctrlrange
            # is intentionally not used as a safety torque limit.
            command_limit = float(
                self.rated_torque_limits_nm[
                    joint_name
                ]
            )

            if (
                not finite(command_limit)
                or command_limit <= 0.0
            ):
                raise RuntimeError(
                    "Invalid ENCOS rated torque limit for "
                    f"{joint_name}: {command_limit}"
                )

            self.command_limits[
                joint_name
            ] = command_limit

            self.get_logger().info(
                "Mapped controller joint "
                f"'{joint_name}' to MJCF actuator "
                f"'{actuator_name}' "
                f"(id={actuator_id}, "
                f"rated_limit_nm={command_limit:.6f}, "
                f"torque_policy={TORQUE_LIMIT_POLICY}, "
                f"peak_allowed={PEAK_OPERATION_ALLOWED})"
            )

        qos = QoSProfile(
            depth=100,
            reliability=ReliabilityPolicy.RELIABLE,
        )

        self.joint_subscription = (
            self.create_subscription(
                JointState,
                JOINT_STATE_TOPIC,
                self.joint_state_callback,
                qos,
            )
        )

        self.imu_subscription = (
            self.create_subscription(
                Imu,
                IMU_TOPIC,
                self.imu_callback,
                10,
            )
        )

        self.command_publisher = (
            self.create_publisher(
                Float64MultiArray,
                COMMAND_TOPIC,
                qos,
            )
        )

        self.capture_service = self.create_service(
            Trigger,
            "~/capture_and_enable",
            self.capture_and_enable_callback,
        )

        self.arm_capture_service = self.create_service(
            Trigger,
            "~/arm_capture_on_next_state",
            self.arm_capture_on_next_state_callback,
        )

        self.disable_service = self.create_service(
            Trigger,
            "~/disable",
            self.disable_callback,
        )

        # Use a wall-time node. It must continue refreshing the last
        # command while MuJoCo simulation time is paused.
        self.command_timer = self.create_timer(
            STARTUP_HOLDER_PERIOD_SEC,
            self.publish_command,
        )

        self.latest_position: Dict[str, float] = {}
        self.latest_velocity: Dict[str, float] = {}

        self.latest_pelvis_roll: Optional[float] = None
        self.latest_pelvis_pitch: Optional[float] = None
        self.latest_pelvis_roll_rate: float = 0.0
        self.latest_pelvis_pitch_rate: float = 0.0

        self.reference_position: Optional[
            Dict[str, float]
        ] = None

        self.reference_pelvis_roll: Optional[
            float
        ] = None

        self.reference_pelvis_pitch: Optional[
            float
        ] = None

        self.enabled = False

        # Fresh-state bootstrap arm state. These flags ensure a post-reset
        # capture can never reuse measurements received before arming.
        self.capture_on_next_state = False
        self.fresh_joint_state_after_arm = False
        self.fresh_imu_after_arm = False

        self.command_count = 0
        self.saturation_count = 0
        self.latest_max_position_error = math.nan
        self.latest_max_speed = math.nan

        self.get_logger().info(
            "Started simulation-only startup posture hold: "
            f"{len(self.controller_joints)} actuated joints, "
            "joint-state PD + pelvis-IMU attitude stabilization, "
            "no F/T feedback; "
            f"torque_policy={TORQUE_LIMIT_POLICY}; "
            f"peak_allowed={PEAK_OPERATION_ALLOWED}; "
            f"rated_torque_contract={self.rated_torque_contract_path}."
        )

    def joint_state_callback(
        self,
        message: JointState,
    ) -> None:
        """Store measured positions and velocities by joint name."""

        position_by_name = {
            str(name): float(position)
            for name, position in zip(
                message.name,
                message.position,
            )
            if finite(position)
        }

        velocity_by_name = {
            str(name): float(velocity)
            for name, velocity in zip(
                message.name,
                message.velocity,
            )
            if finite(velocity)
        }

        for joint_name in self.controller_joints:
            if joint_name in position_by_name:
                self.latest_position[joint_name] = (
                    position_by_name[joint_name]
                )

            self.latest_velocity[joint_name] = (
                velocity_by_name.get(
                    joint_name,
                    0.0,
                )
            )

        if self.capture_on_next_state:
            self.fresh_joint_state_after_arm = all(
                joint_name in self.latest_position
                for joint_name in self.controller_joints
            )

            self.try_complete_fresh_state_capture()

    def imu_callback(
        self,
        message: Imu,
    ) -> None:
        """Store pelvis roll, pitch, and body angular velocity."""

        orientation = message.orientation

        values = (
            float(orientation.x),
            float(orientation.y),
            float(orientation.z),
            float(orientation.w),
            float(message.angular_velocity.x),
            float(message.angular_velocity.y),
        )

        if not all(
            finite(value)
            for value in values
        ):
            return

        try:
            roll, pitch = quaternion_to_roll_pitch(
                float(orientation.x),
                float(orientation.y),
                float(orientation.z),
                float(orientation.w),
            )
        except ValueError:
            return

        self.latest_pelvis_roll = roll
        self.latest_pelvis_pitch = pitch

        # Near the captured upright posture, pelvis-frame X/Y gyro
        # components provide roll-rate/pitch-rate feedback.
        self.latest_pelvis_roll_rate = float(
            message.angular_velocity.x
        )

        self.latest_pelvis_pitch_rate = float(
            message.angular_velocity.y
        )

        if self.capture_on_next_state:
            self.fresh_imu_after_arm = True

            self.try_complete_fresh_state_capture()

    def final_effort_topic_owned_exclusively(
        self,
    ) -> bool:
        """True only when this holder is the sole final-effort publisher."""

        return (
            self.count_publishers(
                COMMAND_TOPIC
            )
            == 1
        )

    def arm_capture_on_next_state_callback(
        self,
        request: Trigger.Request,
        response: Trigger.Response,
    ) -> Trigger.Response:
        """Discard cached state and arm capture of the next fresh state."""

        del request

        publisher_count = self.count_publishers(
            COMMAND_TOPIC
        )

        if publisher_count != 1:
            self.enabled = False
            self.capture_on_next_state = False
            self.fresh_joint_state_after_arm = False
            self.fresh_imu_after_arm = False

            response.success = False
            response.message = (
                "Fresh-state capture rejected: "
                "/safe_effort_controller/commands must have "
                "exactly one publisher (this holder only); "
                f"found {publisher_count}."
            )
            return response

        self.enabled = False
        self.capture_on_next_state = True
        self.fresh_joint_state_after_arm = False
        self.fresh_imu_after_arm = False

        # Critical safety boundary: discard all pre-arm measurements so a
        # reset cannot accidentally capture the old fallen configuration.
        self.latest_position.clear()
        self.latest_velocity.clear()

        self.latest_pelvis_roll = None
        self.latest_pelvis_pitch = None
        self.latest_pelvis_roll_rate = 0.0
        self.latest_pelvis_pitch_rate = 0.0

        self.reference_position = None
        self.reference_pelvis_roll = None
        self.reference_pelvis_pitch = None

        self.saturation_count = 0

        # Hold remains fail-safe while waiting for fresh post-arm samples.
        self.publish_zero_command()

        response.success = True
        response.message = (
            "Armed fresh-state capture. Holder remains zero-effort until "
            "one new complete joint state and one new pelvis IMU sample arrive."
        )

        return response

    def try_complete_fresh_state_capture(
        self,
    ) -> None:
        """Enable hold only after fresh post-arm joint and IMU data exist."""

        if not self.capture_on_next_state:
            return

        if not self.fresh_joint_state_after_arm:
            return

        if not self.fresh_imu_after_arm:
            return

        if not self.final_effort_topic_owned_exclusively():
            self.capture_on_next_state = False
            self.fresh_joint_state_after_arm = False
            self.fresh_imu_after_arm = False
            self.enabled = False

            self.get_logger().error(
                "Fresh-state capture cancelled because exclusive "
                "final-effort ownership was lost."
            )
            return

        if (
            self.latest_pelvis_roll is None
            or self.latest_pelvis_pitch is None
        ):
            return

        missing_joints = [
            joint_name
            for joint_name in self.controller_joints
            if joint_name not in self.latest_position
        ]

        if missing_joints:
            return

        self.reference_position = {
            joint_name: float(
                self.latest_position[joint_name]
            )
            for joint_name in self.controller_joints
        }

        self.reference_pelvis_roll = float(
            self.latest_pelvis_roll
        )

        self.reference_pelvis_pitch = float(
            self.latest_pelvis_pitch
        )

        self.capture_on_next_state = False
        self.fresh_joint_state_after_arm = False
        self.fresh_imu_after_arm = False
        self.enabled = True
        self.saturation_count = 0

        self.get_logger().warning(
            "Captured first fresh post-arm state and enabled "
            "simulation startup posture hold."
        )

        # Do not wait for the next 10 ms timer tick.
        self.publish_command()

    def capture_and_enable_callback(
        self,
        request: Trigger.Request,
        response: Trigger.Response,
    ) -> Trigger.Response:
        """Capture the current complete actuator posture."""

        publisher_count = (
            self.count_publishers(
                COMMAND_TOPIC
            )
        )

        if publisher_count != 1:
            self.enabled = False

            response.success = False
            response.message = (
                "Startup posture hold rejected: "
                "/safe_effort_controller/commands must have "
                "exactly one publisher (this holder only); "
                f"found {publisher_count}."
            )

            return response
        
        del request

        if (
            self.latest_pelvis_roll is None
            or self.latest_pelvis_pitch is None
        ):
            response.success = False
            response.message = (
                "Cannot capture startup posture; "
                "pelvis IMU attitude is unavailable"
            )
            return response

        missing_joints = [
            joint_name
            for joint_name in self.controller_joints
            if joint_name not in self.latest_position
        ]

        if missing_joints:
            response.success = False
            response.message = (
                "Cannot capture startup posture; missing joints: "
                + ", ".join(missing_joints)
            )

            return response

        self.capture_on_next_state = False
        self.fresh_joint_state_after_arm = False
        self.fresh_imu_after_arm = False

        self.reference_position = {
            joint_name: float(
                self.latest_position[joint_name]
            )
            for joint_name in self.controller_joints
        }

        self.reference_pelvis_roll = float(
            self.latest_pelvis_roll
        )

        self.reference_pelvis_pitch = float(
            self.latest_pelvis_pitch
        )

        self.enabled = True
        self.saturation_count = 0

        self.publish_command()

        response.success = True
        response.message = (
            "Captured and enabled simulation startup posture hold "
            f"for {len(self.controller_joints)} actuated joints"
        )

        return response

    def disable_callback(
        self,
        request: Trigger.Request,
        response: Trigger.Response,
    ) -> Trigger.Response:
        """Disable the posture hold and force a zero command."""

        del request

        self.enabled = False
        self.capture_on_next_state = False
        self.fresh_joint_state_after_arm = False
        self.fresh_imu_after_arm = False

        self.reference_position = None
        self.reference_pelvis_roll = None
        self.reference_pelvis_pitch = None

        self.publish_zero_command()

        response.success = True
        response.message = (
            "Simulation startup posture hold disabled; "
            "effort command forced to zero"
        )

        return response

    def publish_zero_command(self) -> None:
        """Publish one controller-order zero-effort vector."""
        if not self.final_effort_topic_owned_exclusively():
            return
        message = Float64MultiArray()
        message.data = [
            0.0
            for _ in self.controller_joints
        ]

        self.command_publisher.publish(
            message
        )

    def attitude_effort_correction(
        self,
        joint_name: str,
    ) -> float:
        """Return bounded pelvis-attitude correction for one joint."""

        if (
            self.reference_pelvis_roll is None
            or self.reference_pelvis_pitch is None
            or self.latest_pelvis_roll is None
            or self.latest_pelvis_pitch is None
        ):
            return 0.0

        roll_error = (
            self.latest_pelvis_roll
            - self.reference_pelvis_roll
        )

        pitch_error = (
            self.latest_pelvis_pitch
            - self.reference_pelvis_pitch
        )

        if (
            abs(roll_error)
            > MAX_ATTITUDE_CONTROL_ERROR_RAD
            or abs(pitch_error)
            > MAX_ATTITUDE_CONTROL_ERROR_RAD
        ):
            return 0.0

        physical_pitch_correction = (
            ATTITUDE_PITCH_KP
            * pitch_error
            + ATTITUDE_PITCH_KD
            * self.latest_pelvis_pitch_rate
        )

        physical_roll_correction = (
            ATTITUDE_ROLL_KP
            * roll_error
            + ATTITUDE_ROLL_KD
            * self.latest_pelvis_roll_rate
        )

        if joint_name == "left_ankle_pitch_joint":
            return max(
                -MAX_ANKLE_PITCH_CORRECTION_NM,
                min(
                    MAX_ANKLE_PITCH_CORRECTION_NM,
                    physical_pitch_correction,
                ),
            )

        if joint_name == "right_ankle_pitch_joint":
            return max(
                -MAX_ANKLE_PITCH_CORRECTION_NM,
                min(
                    MAX_ANKLE_PITCH_CORRECTION_NM,
                    -physical_pitch_correction,
                ),
            )

        if joint_name == "left_ankle_roll_joint":
            return max(
                -MAX_ANKLE_ROLL_CORRECTION_NM,
                min(
                    MAX_ANKLE_ROLL_CORRECTION_NM,
                    -physical_roll_correction,
                ),
            )

        if joint_name == "right_ankle_roll_joint":
            return max(
                -MAX_ANKLE_ROLL_CORRECTION_NM,
                min(
                    MAX_ANKLE_ROLL_CORRECTION_NM,
                    -physical_roll_correction,
                ),
            )

        if joint_name == "left_hip_pitch_joint":
            correction = (
                HIP_ATTITUDE_SHARE
                * physical_pitch_correction
            )

            return max(
                -MAX_HIP_PITCH_CORRECTION_NM,
                min(
                    MAX_HIP_PITCH_CORRECTION_NM,
                    correction,
                ),
            )

        if joint_name == "right_hip_pitch_joint":
            correction = (
                -HIP_ATTITUDE_SHARE
                * physical_pitch_correction
            )

            return max(
                -MAX_HIP_PITCH_CORRECTION_NM,
                min(
                    MAX_HIP_PITCH_CORRECTION_NM,
                    correction,
                ),
            )

        if joint_name == "left_hip_roll_joint":
            correction = (
                HIP_ATTITUDE_SHARE
                * physical_roll_correction
            )

            return max(
                -MAX_HIP_ROLL_CORRECTION_NM,
                min(
                    MAX_HIP_ROLL_CORRECTION_NM,
                    correction,
                ),
            )

        if joint_name == "right_hip_roll_joint":
            correction = (
                HIP_ATTITUDE_SHARE
                * physical_roll_correction
            )

            return max(
                -MAX_HIP_ROLL_CORRECTION_NM,
                min(
                    MAX_HIP_ROLL_CORRECTION_NM,
                    correction,
                ),
            )

        return 0.0

    def publish_command(self) -> None:
        """Publish one bounded controller-order effort vector."""

        if not self.final_effort_topic_owned_exclusively():
            if self.enabled:
                self.get_logger().error(
                    "Lost exclusive ownership of "
                    "/safe_effort_controller/commands; "
                    "startup posture hold disabled."
                )

            self.enabled = False
            self.capture_on_next_state = False
            self.fresh_joint_state_after_arm = False
            self.fresh_imu_after_arm = False
            return

        if (
            not self.enabled
            or self.reference_position is None
        ):
            self.publish_zero_command()
            return

        if any(
            joint_name not in self.latest_position
            for joint_name in self.controller_joints
        ):
            self.publish_zero_command()
            return
        
                # Gradually move only the six zero-boundary joints toward a small
        # interior standing reference. This preserves the captured startup
        # posture for every other joint and prevents a large instantaneous
        # PD effort transient.
        for (
            joint_name,
            target_position,
        ) in STARTUP_INTERIOR_REFERENCE_TARGET_RAD.items():
            if joint_name not in self.reference_position:
                continue

            current_reference = float(
                self.reference_position[joint_name]
            )

            reference_delta = (
                float(target_position)
                - current_reference
            )

            if (
                abs(reference_delta)
                <= STARTUP_INTERIOR_REFERENCE_STEP_RAD
            ):
                updated_reference = float(
                    target_position
                )
            else:
                updated_reference = (
                    current_reference
                    + math.copysign(
                        STARTUP_INTERIOR_REFERENCE_STEP_RAD,
                        reference_delta,
                    )
                )

            self.reference_position[joint_name] = (
                updated_reference
            )

        command: List[float] = []
        maximum_error = 0.0
        maximum_speed = 0.0

        for joint_name in self.controller_joints:
            measured_position = float(
                self.latest_position[joint_name]
            )

            measured_velocity = float(
                self.latest_velocity.get(
                    joint_name,
                    0.0,
                )
            )

            desired_position = float(
                self.reference_position[joint_name]
            )

            position_error = (
                desired_position
                - measured_position
            )

            proportional_gain, derivative_gain = (
                joint_gains(joint_name)
            )

            joint_pd_effort = (
                proportional_gain * position_error
                - derivative_gain * measured_velocity
            )

            attitude_correction = (
                self.attitude_effort_correction(
                    joint_name
                )
            )

            requested_effort = (
                joint_pd_effort
                + attitude_correction
            )

            command_limit = self.command_limits[
                joint_name
            ]

            bounded_effort = max(
                -command_limit,
                min(
                    command_limit,
                    requested_effort,
                ),
            )

            if abs(bounded_effort - requested_effort) > 1.0e-9:
                self.saturation_count += 1

            command.append(
                float(bounded_effort)
            )

            maximum_error = max(
                maximum_error,
                abs(position_error),
            )

            maximum_speed = max(
                maximum_speed,
                abs(measured_velocity),
            )

        message = Float64MultiArray()
        message.data = command

        self.command_publisher.publish(
            message
        )

        self.command_count += 1
        self.latest_max_position_error = maximum_error
        self.latest_max_speed = maximum_speed


def main(args=None) -> None:
    """Run the simulation-only posture holder."""

    rclpy.init(args=args)

    node = SimulationStartupPostureHold()

    try:
        rclpy.spin(node)

    except KeyboardInterrupt:
        pass

    finally:
        node.enabled = False
        node.capture_on_next_state = False
        node.fresh_joint_state_after_arm = False
        node.fresh_imu_after_arm = False

        # Publish several zero vectors before shutdown so an active
        # JointGroupEffortController cannot retain a previous effort.
        for _ in range(10):
            node.publish_zero_command()

        node.destroy_node()

        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
