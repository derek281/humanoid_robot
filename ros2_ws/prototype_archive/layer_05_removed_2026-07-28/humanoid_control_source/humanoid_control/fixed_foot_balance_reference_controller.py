#!/usr/bin/env python3

"""
Fixed-foot DCM/IMU balance-reference controller for ASIMOV v1.

Purpose
-------
The accepted nominal_posture_hold_controller remains the low-level,
bounded joint-impedance executor.

This node supplies the missing high-level balance behavior by changing
the sagittal joint references according to:

- model-based COM position and velocity;
- divergent component of motion, DCM;
- a bounded virtual-ZMP command;
- pelvis pitch and pitch rate;
- the validated standing-reference target.

Mandatory inputs
----------------
/joint_states
    sensor_msgs/msg/JointState

/humanoid/state/pelvis_imu
    humanoid_control_msgs/msg/PelvisImuState

/humanoid/state/dynamic_stability
    humanoid_control_msgs/msg/StabilityState

/humanoid/reference/standing
    humanoid_control_msgs/msg/StandingReferenceState

Output
------
/humanoid/control/joint_posture_reference
    sensor_msgs/msg/JointState containing exactly the 23 actuated
    controller joints in canonical controller order.

Services
--------
/fixed_foot_balance_reference_controller/enable
    std_srvs/srv/SetBool

Safety properties
-----------------
- Disabled at startup.
- Does not publish actuator effort.
- Does not activate ros2_control controllers.
- Does not arm the standing-command gate.
- Uses bounded reference offsets.
- Uses slew-rate limiting.
- Returns gradually to the nominal posture when disabled or invalid.
- Requires validated double support.
- Rejects stale, incomplete, non-finite, or excessive-tilt inputs.
- Uses no foot force/torque, wrench, force-z, CoP, or simulator
  contact-force feedback.

Control outline
---------------
1. Compute LIPM natural frequency:

       omega = sqrt(g / h_com)

2. Compute sagittal DCM:

       xi = x_com + xdot_com / omega

3. Generate a bounded virtual ZMP that drives xi toward xi_ref:

       zmp_virtual = xi + lambda / omega * (xi - xi_ref)

4. Convert the resulting COM acceleration and pelvis-attitude error
   into desired COM-shift and pelvis-pitch changes.

5. Use a model-derived sagittal kinematic map to distribute those
   changes across bilateral hip, knee, and ankle pitch references.

The bilateral right-joint signs are identified from the canonical
MuJoCo model instead of being guessed.
"""

from __future__ import annotations

import math
from pathlib import Path
import time
from typing import Optional

from ament_index_python.packages import (
    get_package_share_directory,
)
from humanoid_control_msgs.msg import (
    PelvisImuState,
    StabilityState,
    StandingReferenceState,
)
import mujoco
import numpy as np
import rclpy
from rclpy.node import Node
from rclpy.qos import (
    QoSProfile,
    ReliabilityPolicy,
    qos_profile_sensor_data,
)
from sensor_msgs.msg import JointState
from std_msgs.msg import String
from std_srvs.srv import SetBool
import yaml


def clamp(
    value: float,
    lower: float,
    upper: float,
) -> float:
    """Clamp one scalar to an inclusive interval."""

    return max(
        lower,
        min(
            upper,
            value,
        ),
    )


def wrap_angle(
    angle: float,
) -> float:
    """Wrap one angle to [-pi, pi]."""

    return math.atan2(
        math.sin(angle),
        math.cos(angle),
    )


def quaternion_pitch_wxyz(
    quaternion,
) -> float:
    """Return pitch from a MuJoCo [w, x, y, z] quaternion."""

    w_value = float(
        quaternion[0]
    )

    x_value = float(
        quaternion[1]
    )

    y_value = float(
        quaternion[2]
    )

    z_value = float(
        quaternion[3]
    )

    sine_pitch = 2.0 * (
        w_value * y_value
        - z_value * x_value
    )

    return math.asin(
        clamp(
            sine_pitch,
            -1.0,
            1.0,
        )
    )


class FixedFootBalanceReferenceController(Node):
    """Generate bounded DCM/IMU-based sagittal posture references."""

    SAGITTAL_PAIRS = (
        (
            "hip",
            "left_hip_pitch_joint",
            "right_hip_pitch_joint",
        ),
        (
            "knee",
            "left_knee_joint",
            "right_knee_joint",
        ),
        (
            "ankle",
            "left_ankle_pitch_joint",
            "right_ankle_pitch_joint",
        ),
    )

    def __init__(
        self,
    ) -> None:
        super().__init__(
            "fixed_foot_balance_reference_controller"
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

        # ----------------------------------------------------------
        # Files and ROS interfaces.
        # ----------------------------------------------------------
        self.declare_parameter(
            "model_path",
            (
                "/home/member1/robot_project/humanoid_robot/"
                "ros2_ws/src/humanoid_mujoco/models/asimo/"
                "xmls/asimov_integration.xml"
            ),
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
            "pelvis_imu_topic",
            "/humanoid/state/pelvis_imu",
        )

        self.declare_parameter(
            "stability_topic",
            "/humanoid/state/dynamic_stability",
        )

        self.declare_parameter(
            "standing_reference_topic",
            "/humanoid/reference/standing",
        )

        self.declare_parameter(
            "output_topic",
            "/humanoid/control/joint_posture_reference",
        )

        self.declare_parameter(
            "status_topic",
            "/humanoid/control/fixed_foot_balance_status",
        )

        self.declare_parameter(
            "required_frame_id",
            "pelvis_level",
        )

        # ----------------------------------------------------------
        # Timing and validation.
        # ----------------------------------------------------------
        self.declare_parameter(
            "control_rate_hz",
            100.0,
        )

        self.declare_parameter(
            "input_timeout_sec",
            0.20,
        )

        self.declare_parameter(
            "maximum_source_age_sec",
            0.20,
        )

        self.declare_parameter(
            "maximum_input_tilt_rad",
            0.35,
        )

        # ----------------------------------------------------------
        # LIPM and DCM parameters.
        # ----------------------------------------------------------
        self.declare_parameter(
            "gravity_mps2",
            9.80665,
        )

        self.declare_parameter(
            "nominal_com_height_m",
            0.6407,
        )

        self.declare_parameter(
            "dcm_convergence_rate_per_sec",
            2.0,
        )

        self.declare_parameter(
            "maximum_virtual_zmp_offset_m",
            0.040,
        )

        # Convert requested COM acceleration into a small, bounded
        # internal posture shift.
        self.declare_parameter(
            "com_acceleration_to_shift_gain_sec2",
            0.012,
        )

        self.declare_parameter(
            "maximum_com_shift_m",
            0.015,
        )

        # ----------------------------------------------------------
        # Pelvis attitude feedback.
        # ----------------------------------------------------------
        self.declare_parameter(
            "pelvis_pitch_gain",
            0.85,
        )

        self.declare_parameter(
            "pelvis_pitch_rate_gain_sec",
            0.12,
        )

        self.declare_parameter(
            "maximum_pitch_change_rad",
            0.040,
        )

        # ----------------------------------------------------------
        # Joint-reference limits.
        # ----------------------------------------------------------
        self.declare_parameter(
            "maximum_hip_offset_rad",
            0.050,
        )

        self.declare_parameter(
            "maximum_knee_offset_rad",
            0.030,
        )

        self.declare_parameter(
            "maximum_ankle_offset_rad",
            0.050,
        )

        self.declare_parameter(
            "maximum_reference_slew_radps",
            0.25,
        )

        # The regularization values prioritize ankle strategy first,
        # hip strategy second, and knee movement last.
        self.declare_parameter(
            "hip_regularization",
            0.60,
        )

        self.declare_parameter(
            "knee_regularization",
            1.20,
        )

        self.declare_parameter(
            "ankle_regularization",
            0.20,
        )

        # Numeric finite-difference size used only while deriving the
        # model-based sagittal map at node startup.
        self.declare_parameter(
            "kinematic_difference_rad",
            1.0e-4,
        )

        # ----------------------------------------------------------
        # Read all parameters.
        # ----------------------------------------------------------
        self.model_path = Path(
            str(
                self.get_parameter(
                    "model_path"
                ).value
            )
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

        self.pelvis_imu_topic = str(
            self.get_parameter(
                "pelvis_imu_topic"
            ).value
        )

        self.stability_topic = str(
            self.get_parameter(
                "stability_topic"
            ).value
        )

        self.standing_reference_topic = str(
            self.get_parameter(
                "standing_reference_topic"
            ).value
        )

        self.output_topic = str(
            self.get_parameter(
                "output_topic"
            ).value
        )

        self.status_topic = str(
            self.get_parameter(
                "status_topic"
            ).value
        )

        self.required_frame_id = str(
            self.get_parameter(
                "required_frame_id"
            ).value
        )

        self.control_rate_hz = float(
            self.get_parameter(
                "control_rate_hz"
            ).value
        )

        self.input_timeout_sec = float(
            self.get_parameter(
                "input_timeout_sec"
            ).value
        )

        self.maximum_source_age_sec = float(
            self.get_parameter(
                "maximum_source_age_sec"
            ).value
        )

        self.maximum_input_tilt_rad = float(
            self.get_parameter(
                "maximum_input_tilt_rad"
            ).value
        )

        self.gravity_mps2 = float(
            self.get_parameter(
                "gravity_mps2"
            ).value
        )

        self.nominal_com_height_m = float(
            self.get_parameter(
                "nominal_com_height_m"
            ).value
        )

        self.dcm_convergence_rate_per_sec = float(
            self.get_parameter(
                "dcm_convergence_rate_per_sec"
            ).value
        )

        self.maximum_virtual_zmp_offset_m = float(
            self.get_parameter(
                "maximum_virtual_zmp_offset_m"
            ).value
        )

        self.com_acceleration_to_shift_gain_sec2 = float(
            self.get_parameter(
                "com_acceleration_to_shift_gain_sec2"
            ).value
        )

        self.maximum_com_shift_m = float(
            self.get_parameter(
                "maximum_com_shift_m"
            ).value
        )

        self.pelvis_pitch_gain = float(
            self.get_parameter(
                "pelvis_pitch_gain"
            ).value
        )

        self.pelvis_pitch_rate_gain_sec = float(
            self.get_parameter(
                "pelvis_pitch_rate_gain_sec"
            ).value
        )

        self.maximum_pitch_change_rad = float(
            self.get_parameter(
                "maximum_pitch_change_rad"
            ).value
        )

        self.maximum_offsets_rad = np.asarray(
            [
                float(
                    self.get_parameter(
                        "maximum_hip_offset_rad"
                    ).value
                ),
                float(
                    self.get_parameter(
                        "maximum_knee_offset_rad"
                    ).value
                ),
                float(
                    self.get_parameter(
                        "maximum_ankle_offset_rad"
                    ).value
                ),
            ],
            dtype=float,
        )

        self.maximum_reference_slew_radps = float(
            self.get_parameter(
                "maximum_reference_slew_radps"
            ).value
        )

        self.regularization = np.asarray(
            [
                float(
                    self.get_parameter(
                        "hip_regularization"
                    ).value
                ),
                float(
                    self.get_parameter(
                        "knee_regularization"
                    ).value
                ),
                float(
                    self.get_parameter(
                        "ankle_regularization"
                    ).value
                ),
            ],
            dtype=float,
        )

        self.kinematic_difference_rad = float(
            self.get_parameter(
                "kinematic_difference_rad"
            ).value
        )

        self._validate_configuration()

        # ----------------------------------------------------------
        # Load the accepted Section 05-06.17 contract.
        # ----------------------------------------------------------
        (
            self.controller_joint_names,
            nominal_positions,
        ) = self._load_nominal_contract()

        self.nominal_position_by_joint = {
            joint_name: float(
                position
            )
            for joint_name, position
            in zip(
                self.controller_joint_names,
                nominal_positions,
            )
        }

        self.controller_index_by_joint = {
            joint_name: index
            for index, joint_name
            in enumerate(
                self.controller_joint_names
            )
        }

        # ----------------------------------------------------------
        # Load MuJoCo and derive the bilateral sagittal map.
        # ----------------------------------------------------------
        if not self.model_path.is_file():
            raise RuntimeError(
                f"MuJoCo model is missing: {self.model_path}"
            )

        self.model = mujoco.MjModel.from_xml_path(
            str(
                self.model_path
            )
        )

        # ----------------------------------------------------------
        # Validate the canonical or explicitly authorized diagnostic model.
        #
        # This is a startup-only capability gate:
        #
        # - false: only the canonical unconstrained neq=0 model is accepted;
        # - true:  the exact active Section 05-06.16 neq=1 fixture may also
        #          be accepted for simulation-only diagnostics.
        #
        # Merely finding a valid fixture is not sufficient. The diagnostic
        # model must also be explicitly authorized by configuration.
        # ----------------------------------------------------------
        self.allow_diagnostic_fixture = bool(
            self.declare_parameter(
                "allow_diagnostic_fixture",
                False,
            ).value
        )

        self.get_logger().info(
            "Model policy: allow_diagnostic_fixture="
            f"{self.allow_diagnostic_fixture}"
        )

        diagnostic_fixture_name = (
            "section_05_06_16_world_to_floating_base_fixture"
        )

        diagnostic_fixture_id = int(
            mujoco.mj_name2id(
                self.model,
                mujoco.mjtObj.mjOBJ_EQUALITY,
                diagnostic_fixture_name,
            )
        )

        diagnostic_fixture_active = bool(
            int(
                self.model.neq
            ) == 1
            and diagnostic_fixture_id >= 0
            and int(
                self.model.eq_active0[
                    diagnostic_fixture_id
                ]
            ) == 1
        )

        diagnostic_fixture_authorized = bool(
            self.allow_diagnostic_fixture
            and diagnostic_fixture_active
        )

        canonical_dimensions_valid = bool(
            int(
                self.model.nq
            ) == 34
            and int(
                self.model.nv
            ) == 33
            and int(
                self.model.nu
            ) == 23
        )

        if not canonical_dimensions_valid:
            raise RuntimeError(
                "Expected ASIMOV dimensions nq=34, nv=33, nu=23; "
                "found "
                f"nq={self.model.nq}, "
                f"nv={self.model.nv}, "
                f"nu={self.model.nu}, "
                f"neq={self.model.neq}"
            )

        if int(
            self.model.neq
        ) == 0:
            # Canonical floating-base production model.
            pass

        elif (
            diagnostic_fixture_active
            and not self.allow_diagnostic_fixture
        ):
            raise RuntimeError(
                "The exact Section 05-06.16 diagnostic fixture is active, "
                "but allow_diagnostic_fixture=false. "
                "The fixture model is rejected by the default-deny "
                "production policy."
            )

        elif not diagnostic_fixture_authorized:
            raise RuntimeError(
                "Expected either the canonical unconstrained ASIMOV model "
                "with neq=0 or the explicitly authorized exact active "
                "Section 05-06.16 diagnostic fixture with neq=1; found "
                f"nq={self.model.nq}, "
                f"nv={self.model.nv}, "
                f"nu={self.model.nu}, "
                f"neq={self.model.neq}, "
                f"allow_diagnostic_fixture="
                f"{self.allow_diagnostic_fixture}, "
                f"diagnostic_fixture_id={diagnostic_fixture_id}, "
                f"diagnostic_fixture_active="
                f"{diagnostic_fixture_active}"
            )

        if diagnostic_fixture_authorized:
            self.get_logger().warning(
                "DIAGNOSTIC ONLY: allow_diagnostic_fixture=true and "
                "the exact active Section 05-06.16 world-to-floating-base "
                "fixture was accepted. This runtime cannot establish "
                "floating-base standing."
            )

        self.pelvis_body_id = self._required_body_id(
            "pelvis_link"
        )

        self.left_foot_body_id = self._required_body_id(
            "left_ankle_roll_link"
        )

        self.right_foot_body_id = self._required_body_id(
            "right_ankle_roll_link"
        )

        (
            self.right_sign_by_pair,
            self.balance_kinematic_map,
        ) = self._derive_sagittal_kinematic_map()

        # ----------------------------------------------------------
        # Runtime state.
        # ----------------------------------------------------------
        self.requested_enabled = False

        self.current_pair_offsets = np.zeros(
            3,
            dtype=float,
        )

        self.latest_joint_state: Optional[
            JointState
        ] = None

        self.latest_pelvis_imu: Optional[
            PelvisImuState
        ] = None

        self.latest_stability: Optional[
            StabilityState
        ] = None

        self.latest_reference: Optional[
            StandingReferenceState
        ] = None

        self.joint_receipt_sec: Optional[
            float
        ] = None

        self.imu_receipt_sec: Optional[
            float
        ] = None

        self.stability_receipt_sec: Optional[
            float
        ] = None

        self.reference_receipt_sec: Optional[
            float
        ] = None

        self.last_control_time_sec: Optional[
            float
        ] = None

        self.last_status_text = ""

        self.last_status_log_wall_time = 0.0

        self.last_control_summary = (
            "No valid balance cycle has run"
        )

        # ----------------------------------------------------------
        # ROS interfaces.
        # ----------------------------------------------------------
        reliable_qos = QoSProfile(
            depth=50,
            reliability=ReliabilityPolicy.RELIABLE,
        )

        self.reference_publisher = self.create_publisher(
            JointState,
            self.output_topic,
            reliable_qos,
        )

        self.status_publisher = self.create_publisher(
            String,
            self.status_topic,
            reliable_qos,
        )

        self.joint_subscription = self.create_subscription(
            JointState,
            self.joint_state_topic,
            self._joint_state_callback,
            qos_profile_sensor_data,
        )

        self.imu_subscription = self.create_subscription(
            PelvisImuState,
            self.pelvis_imu_topic,
            self._pelvis_imu_callback,
            reliable_qos,
        )

        self.stability_subscription = self.create_subscription(
            StabilityState,
            self.stability_topic,
            self._stability_callback,
            reliable_qos,
        )

        self.reference_subscription = self.create_subscription(
            StandingReferenceState,
            self.standing_reference_topic,
            self._standing_reference_callback,
            reliable_qos,
        )

        self.enable_service = self.create_service(
            SetBool,
            (
                "/fixed_foot_balance_reference_controller/"
                "enable"
            ),
            self._enable_callback,
        )

        self.control_timer = self.create_timer(
            1.0 / self.control_rate_hz,
            self._control_callback,
        )

        sign_text = ", ".join(
            (
                f"{pair_name}:right_sign="
                f"{self.right_sign_by_pair[pair_name]:+d}"
            )
            for pair_name, _, _
            in self.SAGITTAL_PAIRS
        )

        matrix_text = np.array2string(
            self.balance_kinematic_map,
            precision=6,
            suppress_small=False,
        )

        self.get_logger().info(
            "READY: Fixed-foot DCM/IMU balance-reference "
            "controller initialized; disabled at startup"
        )

        self.get_logger().info(
            f"Identified bilateral signs: {sign_text}"
        )

        self.get_logger().info(
            "Sagittal kinematic map rows are "
            "[COM-x change, induced pelvis-pitch change]: "
            f"{matrix_text}"
        )

    def _validate_configuration(
        self,
    ) -> None:
        """Reject unsafe or nonsensical configuration."""

        failures = []

        positive_values = {
            "control_rate_hz": self.control_rate_hz,
            "input_timeout_sec": self.input_timeout_sec,
            (
                "maximum_source_age_sec"
            ): self.maximum_source_age_sec,
            (
                "maximum_input_tilt_rad"
            ): self.maximum_input_tilt_rad,
            "gravity_mps2": self.gravity_mps2,
            (
                "nominal_com_height_m"
            ): self.nominal_com_height_m,
            (
                "dcm_convergence_rate_per_sec"
            ): self.dcm_convergence_rate_per_sec,
            (
                "maximum_virtual_zmp_offset_m"
            ): self.maximum_virtual_zmp_offset_m,
            (
                "maximum_com_shift_m"
            ): self.maximum_com_shift_m,
            (
                "maximum_pitch_change_rad"
            ): self.maximum_pitch_change_rad,
            (
                "maximum_reference_slew_radps"
            ): self.maximum_reference_slew_radps,
            (
                "kinematic_difference_rad"
            ): self.kinematic_difference_rad,
        }

        for name, value in positive_values.items():
            if (
                not math.isfinite(
                    value
                )
                or value <= 0.0
            ):
                failures.append(
                    f"{name} must be finite and positive"
                )

        if not np.all(
            np.isfinite(
                self.maximum_offsets_rad
            )
        ):
            failures.append(
                "Joint offset limits contain non-finite values"
            )

        if np.any(
            self.maximum_offsets_rad <= 0.0
        ):
            failures.append(
                "Every joint offset limit must be positive"
            )

        if np.any(
            self.maximum_offsets_rad > 0.08
        ):
            failures.append(
                "A joint offset limit exceeds the "
                "0.08-rad development safety bound"
            )

        if not np.all(
            np.isfinite(
                self.regularization
            )
        ):
            failures.append(
                "Regularization contains non-finite values"
            )

        if np.any(
            self.regularization < 0.0
        ):
            failures.append(
                "Regularization cannot be negative"
            )

        if failures:
            raise RuntimeError(
                "; ".join(
                    failures
                )
            )

    def _load_nominal_contract(
        self,
    ) -> tuple[list[str], list[float]]:
        """Load controller order and zero-relative nominal positions."""

        if not self.contract_path.is_file():
            raise RuntimeError(
                f"Standing contract is missing: {self.contract_path}"
            )

        document = yaml.safe_load(
            self.contract_path.read_text(
                encoding="utf-8"
            )
        )

        if not isinstance(
            document,
            dict,
        ):
            raise RuntimeError(
                "Standing contract root is not a mapping"
            )

        section = document.get(
            "section_05_06_17"
        )

        if not isinstance(
            section,
            dict,
        ):
            raise RuntimeError(
                "section_05_06_17 is missing from the "
                "standing contract"
            )

        controller_joint_names = [
            str(
                value
            )
            for value in section.get(
                "controller_joint_names",
                [],
            )
        ]

        if len(
            controller_joint_names
        ) != 23:
            raise RuntimeError(
                "Expected exactly 23 controller joints; found "
                f"{len(controller_joint_names)}"
            )

        if len(
            set(
                controller_joint_names
            )
        ) != 23:
            raise RuntimeError(
                "Controller joint list contains duplicate names"
            )

        for required_joint in (
            "left_hip_pitch_joint",
            "left_knee_joint",
            "left_ankle_pitch_joint",
            "right_hip_pitch_joint",
            "right_knee_joint",
            "right_ankle_pitch_joint",
        ):
            if required_joint not in controller_joint_names:
                raise RuntimeError(
                    f"Required sagittal joint is missing: "
                    f"{required_joint}"
                )

        nominal_positions = None

        for key in (
            "nominal_controller_positions_rad",
            "controller_nominal_positions_rad",
            "nominal_positions_rad",
        ):
            candidate = section.get(
                key
            )

            if (
                isinstance(
                    candidate,
                    list,
                )
                and len(
                    candidate
                ) == 23
            ):
                nominal_positions = [
                    float(
                        value
                    )
                    for value in candidate
                ]

                break

        if nominal_positions is None:
            records = section.get(
                "joints",
                [],
            )

            record_by_name = {
                str(
                    record.get(
                        "name"
                    )
                ): record
                for record in records
                if isinstance(
                    record,
                    dict,
                )
            }

            candidate_positions = []

            for joint_name in controller_joint_names:
                record = record_by_name.get(
                    joint_name
                )

                value = None

                if isinstance(
                    record,
                    dict,
                ):
                    for key in (
                        "nominal_position_rad",
                        "nominal_controller_position_rad",
                        "nominal_relative_position_rad",
                    ):
                        if key in record:
                            value = float(
                                record[
                                    key
                                ]
                            )

                            break

                if value is None:
                    candidate_positions = []

                    break

                candidate_positions.append(
                    value
                )

            if len(
                candidate_positions
            ) == 23:
                nominal_positions = (
                    candidate_positions
                )

        # Section 05-06.17 schema 2 defines controller references
        # relative to model qpos0. Therefore a zero vector is the
        # correct compatibility fallback if an older contract omits
        # the explicit zero-relative array.
        if nominal_positions is None:
            nominal_positions = [
                0.0
                for _ in controller_joint_names
            ]

            self.get_logger().warning(
                "The contract has no recognized explicit nominal "
                "controller-position array; using the accepted "
                "schema-2 zero-relative 23-joint vector"
            )

        if not all(
            math.isfinite(
                value
            )
            for value in nominal_positions
        ):
            raise RuntimeError(
                "Nominal controller positions contain "
                "non-finite values"
            )

        return (
            controller_joint_names,
            nominal_positions,
        )

    def _required_body_id(
        self,
        body_name: str,
    ) -> int:
        """Resolve one required MuJoCo body."""

        body_id = int(
            mujoco.mj_name2id(
                self.model,
                mujoco.mjtObj.mjOBJ_BODY,
                body_name,
            )
        )

        if body_id < 0:
            raise RuntimeError(
                f"Required MuJoCo body is missing: {body_name}"
            )

        return body_id

    def _required_joint_qpos_address(
        self,
        joint_name: str,
    ) -> int:
        """Resolve the qpos address of one required scalar joint."""

        joint_id = int(
            mujoco.mj_name2id(
                self.model,
                mujoco.mjtObj.mjOBJ_JOINT,
                joint_name,
            )
        )

        if joint_id < 0:
            raise RuntimeError(
                f"Required MuJoCo joint is missing: {joint_name}"
            )

        joint_type = int(
            self.model.jnt_type[
                joint_id
            ]
        )

        if joint_type != int(
            mujoco.mjtJoint.mjJNT_HINGE
        ):
            raise RuntimeError(
                f"Expected hinge joint for {joint_name}; "
                f"found MuJoCo type {joint_type}"
            )

        return int(
            self.model.jnt_qposadr[
                joint_id
            ]
        )

    def _sample_nominal_kinematics(
        self,
        qpos: np.ndarray,
    ) -> dict[str, float]:
        """Evaluate COM and foot geometry for one model configuration."""

        data = mujoco.MjData(
            self.model
        )

        data.qpos[:] = qpos
        data.qvel[:] = 0.0

        mujoco.mj_forward(
            self.model,
            data,
        )

        pelvis_x = float(
            data.xpos[
                self.pelvis_body_id,
                0,
            ]
        )

        pelvis_pitch = quaternion_pitch_wxyz(
            data.xquat[
                self.pelvis_body_id
            ]
        )

        left_foot_x = float(
            data.xpos[
                self.left_foot_body_id,
                0,
            ]
            - pelvis_x
        )

        right_foot_x = float(
            data.xpos[
                self.right_foot_body_id,
                0,
            ]
            - pelvis_x
        )

        left_foot_pitch = wrap_angle(
            quaternion_pitch_wxyz(
                data.xquat[
                    self.left_foot_body_id
                ]
            )
            - pelvis_pitch
        )

        right_foot_pitch = wrap_angle(
            quaternion_pitch_wxyz(
                data.xquat[
                    self.right_foot_body_id
                ]
            )
            - pelvis_pitch
        )

        whole_body_com_x = float(
            data.subtree_com[
                self.pelvis_body_id,
                0,
            ]
            - pelvis_x
        )

        return {
            "com_x": whole_body_com_x,
            "left_foot_x": left_foot_x,
            "right_foot_x": right_foot_x,
            "left_foot_pitch": left_foot_pitch,
            "right_foot_pitch": right_foot_pitch,
        }

    def _derive_sagittal_kinematic_map(
        self,
    ) -> tuple[dict[str, int], np.ndarray]:
        """
        Derive physical bilateral signs and a 2-by-3 balance map.

        Map rows
        --------
        row 0:
            Whole-body COM-x change relative to pelvis.

        row 1:
            Approximate pelvis-pitch change when both feet remain
            fixed. It is the negative average foot-pitch change
            relative to the pelvis.

        Map columns
        -----------
        hip pair, knee pair, ankle pair.
        """

        epsilon = self.kinematic_difference_rad

        nominal_qpos = np.asarray(
            self.model.qpos0,
            dtype=float,
        ).copy()

        nominal_sample = self._sample_nominal_kinematics(
            nominal_qpos
        )

        right_sign_by_pair: dict[
            str,
            int,
        ] = {}

        columns = []

        for (
            pair_name,
            left_joint_name,
            right_joint_name,
        ) in self.SAGITTAL_PAIRS:
            left_address = (
                self._required_joint_qpos_address(
                    left_joint_name
                )
            )

            right_address = (
                self._required_joint_qpos_address(
                    right_joint_name
                )
            )

            candidate_results = []

            # Test both possible raw right-joint signs. Select the
            # sign that causes the two feet to move most similarly
            # in the sagittal plane.
            for right_sign in (
                1,
                -1,
            ):
                candidate_qpos = (
                    nominal_qpos.copy()
                )

                candidate_qpos[
                    left_address
                ] += epsilon

                candidate_qpos[
                    right_address
                ] += (
                    right_sign
                    * epsilon
                )

                candidate_sample = (
                    self._sample_nominal_kinematics(
                        candidate_qpos
                    )
                )

                left_x_derivative = (
                    candidate_sample[
                        "left_foot_x"
                    ]
                    - nominal_sample[
                        "left_foot_x"
                    ]
                ) / epsilon

                right_x_derivative = (
                    candidate_sample[
                        "right_foot_x"
                    ]
                    - nominal_sample[
                        "right_foot_x"
                    ]
                ) / epsilon

                left_pitch_derivative = (
                    wrap_angle(
                        candidate_sample[
                            "left_foot_pitch"
                        ]
                        - nominal_sample[
                            "left_foot_pitch"
                        ]
                    )
                    / epsilon
                )

                right_pitch_derivative = (
                    wrap_angle(
                        candidate_sample[
                            "right_foot_pitch"
                        ]
                        - nominal_sample[
                            "right_foot_pitch"
                        ]
                    )
                    / epsilon
                )

                # Normalize the displacement terms so position and
                # angle differences both influence sign selection.
                symmetry_cost = (
                    (
                        (
                            left_x_derivative
                            - right_x_derivative
                        )
                        / 0.10
                    )
                    ** 2
                    + (
                        left_pitch_derivative
                        - right_pitch_derivative
                    )
                    ** 2
                )

                candidate_results.append(
                    (
                        symmetry_cost,
                        right_sign,
                        candidate_sample,
                    )
                )

            candidate_results.sort(
                key=lambda item: item[0]
            )

            (
                _,
                selected_right_sign,
                selected_sample,
            ) = candidate_results[0]

            right_sign_by_pair[
                pair_name
            ] = int(
                selected_right_sign
            )

            com_x_derivative = (
                selected_sample[
                    "com_x"
                ]
                - nominal_sample[
                    "com_x"
                ]
            ) / epsilon

            average_foot_pitch_derivative = 0.5 * (
                wrap_angle(
                    selected_sample[
                        "left_foot_pitch"
                    ]
                    - nominal_sample[
                        "left_foot_pitch"
                    ]
                )
                + wrap_angle(
                    selected_sample[
                        "right_foot_pitch"
                    ]
                    - nominal_sample[
                        "right_foot_pitch"
                    ]
                )
            ) / epsilon

            induced_pelvis_pitch_derivative = (
                -average_foot_pitch_derivative
            )

            columns.append(
                np.asarray(
                    [
                        com_x_derivative,
                        (
                            induced_pelvis_pitch_derivative
                        ),
                    ],
                    dtype=float,
                )
            )

        balance_map = np.column_stack(
            columns
        )

        if not np.all(
            np.isfinite(
                balance_map
            )
        ):
            raise RuntimeError(
                "Derived sagittal kinematic map contains "
                "non-finite values"
            )

        matrix_rank = int(
            np.linalg.matrix_rank(
                balance_map,
                tol=1.0e-7,
            )
        )

        if matrix_rank < 2:
            raise RuntimeError(
                "Derived sagittal kinematic map has rank "
                f"{matrix_rank}; expected rank 2"
            )

        gram_condition = float(
            np.linalg.cond(
                balance_map
                @ balance_map.T
            )
        )

        if (
            not math.isfinite(
                gram_condition
            )
            or gram_condition > 1.0e8
        ):
            raise RuntimeError(
                "Derived sagittal map is numerically unsafe: "
                f"condition={gram_condition}"
            )

        return (
            right_sign_by_pair,
            balance_map,
        )

    def _control_time_sec(
        self,
    ) -> float:
        """Return current ROS control time in seconds."""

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
        """Store the latest measured joint state."""

        self.latest_joint_state = message

        self.joint_receipt_sec = (
            self._control_time_sec()
        )

    def _pelvis_imu_callback(
        self,
        message: PelvisImuState,
    ) -> None:
        """Store the latest processed pelvis IMU state."""

        self.latest_pelvis_imu = message

        self.imu_receipt_sec = (
            self._control_time_sec()
        )

    def _stability_callback(
        self,
        message: StabilityState,
    ) -> None:
        """Store the latest COM/support stability state."""

        self.latest_stability = message

        self.stability_receipt_sec = (
            self._control_time_sec()
        )

    def _standing_reference_callback(
        self,
        message: StandingReferenceState,
    ) -> None:
        """Store the latest validated standing reference."""

        self.latest_reference = message

        self.reference_receipt_sec = (
            self._control_time_sec()
        )

    def _input_fault(
        self,
        now_sec: float,
    ) -> Optional[str]:
        """Return a reason when mandatory balance input is invalid."""

        required_objects = (
            (
                "joint state",
                self.latest_joint_state,
                self.joint_receipt_sec,
            ),
            (
                "pelvis IMU",
                self.latest_pelvis_imu,
                self.imu_receipt_sec,
            ),
            (
                "stability state",
                self.latest_stability,
                self.stability_receipt_sec,
            ),
            (
                "standing reference",
                self.latest_reference,
                self.reference_receipt_sec,
            ),
        )

        for (
            label,
            message,
            receipt_sec,
        ) in required_objects:
            if (
                message is None
                or receipt_sec is None
            ):
                return (
                    f"{label} has not been received"
                )

            age_sec = (
                now_sec
                - receipt_sec
            )

            if age_sec < -1.0e-6:
                return (
                    f"{label} belongs to a later simulation epoch"
                )

            if age_sec > self.input_timeout_sec:
                return (
                    f"{label} is stale: "
                    f"{age_sec:.6f} s"
                )

        joint_state = self.latest_joint_state
        pelvis_imu = self.latest_pelvis_imu
        stability = self.latest_stability
        reference = self.latest_reference

        assert joint_state is not None
        assert pelvis_imu is not None
        assert stability is not None
        assert reference is not None

        if len(
            joint_state.name
        ) != len(
            set(
                joint_state.name
            )
        ):
            return (
                "JointState contains duplicate names"
            )

        if len(
            joint_state.position
        ) != len(
            joint_state.name
        ):
            return (
                "JointState position length does not match name length"
            )

        measured_by_name = {
            name: float(
                value
            )
            for name, value
            in zip(
                joint_state.name,
                joint_state.position,
            )
        }

        for joint_name in self.controller_joint_names:
            if joint_name not in measured_by_name:
                return (
                    f"JointState is missing {joint_name}"
                )

            if not math.isfinite(
                measured_by_name[
                    joint_name
                ]
            ):
                return (
                    f"JointState has non-finite position for "
                    f"{joint_name}"
                )

        if not pelvis_imu.estimate_valid:
            return (
                "Pelvis IMU estimate is invalid"
            )

        if not stability.estimate_valid:
            return (
                "Stability estimate is invalid"
            )

        if not reference.reference_valid:
            return (
                "Standing reference is invalid"
            )

        if (
            stability.header.frame_id
            != self.required_frame_id
        ):
            return (
                "Stability frame is not "
                f"{self.required_frame_id}"
            )

        if (
            reference.header.frame_id
            != self.required_frame_id
        ):
            return (
                "Standing-reference frame is not "
                f"{self.required_frame_id}"
            )

        if not (
            stability.left_contact
            and stability.right_contact
            and reference.double_support
        ):
            return (
                "Validated double support is unavailable"
            )

        if not reference.target_inside_support:
            return (
                "Standing target is outside the support polygon"
            )

        source_ages = (
            float(
                pelvis_imu.source_age_sec
            ),
            float(
                stability.source_age_sec
            ),
            float(
                reference.source_age_sec
            ),
        )

        if not all(
            math.isfinite(
                value
            )
            for value in source_ages
        ):
            return (
                "A mandatory source age is non-finite"
            )

        if max(
            source_ages
        ) > self.maximum_source_age_sec:
            return (
                "A mandatory source is stale: "
                f"{max(source_ages):.6f} s"
            )

        numeric_values = (
            float(
                pelvis_imu.pitch
            ),
            float(
                pelvis_imu.pitch_rate
            ),
            float(
                stability.com_projection.x
            ),
            float(
                stability.com_planar_velocity.x
            ),
            float(
                stability.static_margin_m
            ),
            float(
                stability.predicted_margin_m
            ),
            float(
                reference.target_com_projection.x
            ),
        )

        if not all(
            math.isfinite(
                value
            )
            for value in numeric_values
        ):
            return (
                "A mandatory balance value is non-finite"
            )

        if abs(
            float(
                pelvis_imu.pitch
            )
        ) > self.maximum_input_tilt_rad:
            return (
                "Pelvis pitch exceeds balance-reference limit: "
                f"{float(pelvis_imu.pitch):+.6f} rad"
            )

        return None

    def _compute_target_offsets(
        self,
    ) -> tuple[np.ndarray, str]:
        """Compute bounded hip, knee, and ankle reference offsets."""

        pelvis_imu = self.latest_pelvis_imu
        stability = self.latest_stability
        reference = self.latest_reference

        assert pelvis_imu is not None
        assert stability is not None
        assert reference is not None

        com_x = float(
            stability.com_projection.x
        )

        com_velocity_x = float(
            stability.com_planar_velocity.x
        )

        target_x = float(
            reference.target_com_projection.x
        )

        pitch = float(
            pelvis_imu.pitch
        )

        pitch_rate = float(
            pelvis_imu.pitch_rate
        )

        omega = math.sqrt(
            self.gravity_mps2
            / self.nominal_com_height_m
        )

        dcm_x = (
            com_x
            + com_velocity_x
            / omega
        )

        dcm_error_x = (
            dcm_x
            - target_x
        )

        # For a stable first-order DCM response:
        #
        # xi_dot = -lambda * (xi - xi_reference)
        #
        # and xi_dot = omega * (xi - zmp), therefore:
        #
        # zmp = xi + lambda / omega * (xi - xi_reference)
        virtual_zmp_x = (
            dcm_x
            + (
                self.dcm_convergence_rate_per_sec
                / omega
            )
            * dcm_error_x
        )

        virtual_zmp_x = (
            target_x
            + clamp(
                virtual_zmp_x
                - target_x,
                (
                    -self.maximum_virtual_zmp_offset_m
                ),
                self.maximum_virtual_zmp_offset_m,
            )
        )

        commanded_com_acceleration_x = (
            omega
            * omega
            * (
                com_x
                - virtual_zmp_x
            )
        )

        desired_com_shift_x = clamp(
            (
                self.com_acceleration_to_shift_gain_sec2
                * commanded_com_acceleration_x
            ),
            -self.maximum_com_shift_m,
            self.maximum_com_shift_m,
        )

        desired_pitch_change = clamp(
            (
                -self.pelvis_pitch_gain
                * pitch
                - self.pelvis_pitch_rate_gain_sec
                * pitch_rate
            ),
            -self.maximum_pitch_change_rad,
            self.maximum_pitch_change_rad,
        )

        desired_task = np.asarray(
            [
                desired_com_shift_x,
                desired_pitch_change,
            ],
            dtype=float,
        )

        # Normalize the two task rows before solving so a metre-valued
        # COM task and radian-valued attitude task have comparable
        # influence.
        task_scales = np.asarray(
            [
                self.maximum_com_shift_m,
                self.maximum_pitch_change_rad,
            ],
            dtype=float,
        )

        weighted_map = (
            self.balance_kinematic_map
            / task_scales[
                :,
                np.newaxis,
            ]
        )

        weighted_task = (
            desired_task
            / task_scales
        )

        regularization_matrix = np.diag(
            self.regularization
        )

        augmented_matrix = np.vstack(
            (
                weighted_map,
                regularization_matrix,
            )
        )

        augmented_target = np.concatenate(
            (
                weighted_task,
                np.zeros(
                    3,
                    dtype=float,
                ),
            )
        )

        raw_offsets = np.linalg.lstsq(
            augmented_matrix,
            augmented_target,
            rcond=None,
        )[0]

        bounded_offsets = np.clip(
            raw_offsets,
            -self.maximum_offsets_rad,
            self.maximum_offsets_rad,
        )

        if not np.all(
            np.isfinite(
                bounded_offsets
            )
        ):
            raise RuntimeError(
                "Balance solver produced non-finite offsets"
            )

        summary = (
            f"dcm_x={dcm_x:+.5f} m, "
            f"dcm_error={dcm_error_x:+.5f} m, "
            f"virtual_zmp={virtual_zmp_x:+.5f} m, "
            f"com_accel={commanded_com_acceleration_x:+.5f} m/s2, "
            f"pitch={pitch:+.5f} rad, "
            f"pitch_rate={pitch_rate:+.5f} rad/s, "
            f"offsets=["
            f"{bounded_offsets[0]:+.5f}, "
            f"{bounded_offsets[1]:+.5f}, "
            f"{bounded_offsets[2]:+.5f}] rad"
        )

        return (
            bounded_offsets,
            summary,
        )

    def _slew_offsets(
        self,
        target_offsets: np.ndarray,
        dt_sec: float,
    ) -> None:
        """Apply one bounded slew-rate step."""

        maximum_step = (
            self.maximum_reference_slew_radps
            * max(
                0.0,
                dt_sec,
            )
        )

        for index in range(
            3
        ):
            difference = (
                float(
                    target_offsets[
                        index
                    ]
                )
                - float(
                    self.current_pair_offsets[
                        index
                    ]
                )
            )

            self.current_pair_offsets[
                index
            ] += clamp(
                difference,
                -maximum_step,
                maximum_step,
            )

            self.current_pair_offsets[
                index
            ] = clamp(
                float(
                    self.current_pair_offsets[
                        index
                    ]
                ),
                -float(
                    self.maximum_offsets_rad[
                        index
                    ]
                ),
                float(
                    self.maximum_offsets_rad[
                        index
                    ]
                ),
            )

    def _publish_reference(
        self,
    ) -> None:
        """Publish exactly one bounded 23-joint reference."""

        reference_by_joint = dict(
            self.nominal_position_by_joint
        )

        for pair_index, (
            pair_name,
            left_joint_name,
            right_joint_name,
        ) in enumerate(
            self.SAGITTAL_PAIRS
        ):
            pair_offset = float(
                self.current_pair_offsets[
                    pair_index
                ]
            )

            reference_by_joint[
                left_joint_name
            ] += pair_offset

            reference_by_joint[
                right_joint_name
            ] += (
                float(
                    self.right_sign_by_pair[
                        pair_name
                    ]
                )
                * pair_offset
            )

        message = JointState()

        message.header.stamp = (
            self.get_clock().now().to_msg()
        )

        message.name = list(
            self.controller_joint_names
        )

        message.position = [
            float(
                reference_by_joint[
                    joint_name
                ]
            )
            for joint_name
            in self.controller_joint_names
        ]

        message.velocity = [
            0.0
            for _ in self.controller_joint_names
        ]

        self.reference_publisher.publish(
            message
        )

    def _set_status(
        self,
        text: str,
    ) -> None:
        """Publish status and throttle duplicate console output."""

        message = String()

        message.data = text

        self.status_publisher.publish(
            message
        )

        now_wall = time.monotonic()

        if (
            text != self.last_status_text
            or (
                now_wall
                - self.last_status_log_wall_time
            ) >= 1.0
        ):
            self.get_logger().info(
                text
            )

            self.last_status_text = text

            self.last_status_log_wall_time = (
                now_wall
            )

    def _control_callback(
        self,
    ) -> None:
        """Run one balance-reference control cycle."""

        now_sec = self._control_time_sec()

        nominal_dt_sec = (
            1.0
            / self.control_rate_hz
        )

        if self.last_control_time_sec is None:
            dt_sec = nominal_dt_sec

        elif now_sec < (
            self.last_control_time_sec
            - 1.0e-6
        ):
            # Reset internal offsets after a simulation-time reset.
            self.current_pair_offsets[:] = 0.0

            dt_sec = nominal_dt_sec

        else:
            dt_sec = clamp(
                (
                    now_sec
                    - self.last_control_time_sec
                ),
                0.0,
                0.05,
            )

        self.last_control_time_sec = (
            now_sec
        )

        fault_reason = self._input_fault(
            now_sec
        )

        if (
            self.requested_enabled
            and fault_reason is None
        ):
            try:
                (
                    target_offsets,
                    self.last_control_summary,
                ) = self._compute_target_offsets()

            except Exception as exception:
                target_offsets = np.zeros(
                    3,
                    dtype=float,
                )

                status_prefix = (
                    "FAULT"
                )

                status_reason = (
                    "balance calculation failed: "
                    f"{exception}"
                )

            else:
                status_prefix = (
                    "ACTIVE"
                )

                status_reason = (
                    self.last_control_summary
                )

        else:
            target_offsets = np.zeros(
                3,
                dtype=float,
            )

            if self.requested_enabled:
                status_prefix = (
                    "WAIT"
                )

                status_reason = (
                    fault_reason
                    or "waiting for valid inputs"
                )

            else:
                status_prefix = (
                    "DISABLED"
                )

                status_reason = (
                    "returning to nominal reference"
                )

        self._slew_offsets(
            target_offsets,
            dt_sec,
        )

        self._publish_reference()

        self._set_status(
            f"{status_prefix}: {status_reason}; "
            f"applied_offsets=["
            f"{self.current_pair_offsets[0]:+.5f}, "
            f"{self.current_pair_offsets[1]:+.5f}, "
            f"{self.current_pair_offsets[2]:+.5f}] rad"
        )

    def _enable_callback(
        self,
        request: SetBool.Request,
        response: SetBool.Response,
    ) -> SetBool.Response:
        """Enable or disable dynamic balance-reference generation."""

        self.requested_enabled = bool(
            request.data
        )

        if self.requested_enabled:
            response.success = True

            response.message = (
                "Dynamic balance requested; the controller will "
                "remain at nominal until all mandatory inputs are "
                "fresh, finite, valid, and double-support"
            )

        else:
            response.success = True

            response.message = (
                "Dynamic balance disabled; references are returning "
                "to the nominal standing vector"
            )

        return response

    def publish_nominal_shutdown_reference(
        self,
    ) -> None:
        """Publish an exact nominal reference during shutdown."""

        self.requested_enabled = False

        self.current_pair_offsets[:] = 0.0

        self._publish_reference()

        self._set_status(
            "SHUTDOWN: exact nominal reference"
        )


def main(args=None) -> None:
    """
    Run the controller with context-safe shutdown handling.

    A final nominal reference is published only while the node's ROS context
    remains valid. SIGINT can invalidate that context before rclpy.spin()
    returns, so shutdown publication must be conditional.
    """

    rclpy.init(args=args)

    node = None

    try:
        node = FixedFootBalanceReferenceController()
        rclpy.spin(node)

    except KeyboardInterrupt:
        # Normal operator or test-harness interruption.
        pass

    except Exception as exception:
        # ROS may terminate spin with ExternalShutdownException after its
        # context has already been invalidated. Other exceptions, including
        # deliberate model-policy RuntimeError, must remain visible.
        if type(exception).__name__ != "ExternalShutdownException":
            raise

    finally:
        if node is not None:
            context_is_valid = False

            try:
                context_is_valid = bool(
                    rclpy.ok(context=node.context)
                )

            except Exception:
                context_is_valid = False

            if context_is_valid:
                try:
                    node.publish_nominal_shutdown_reference()

                except Exception as exception:
                    # Cleanup must not generate an unhandled traceback.
                    print(
                        "WARNING: nominal shutdown reference was not "
                        "published: "
                        f"{type(exception).__name__}: {exception}"
                    )

            else:
                print(
                    "INFO: ROS context is already invalid; "
                    "nominal shutdown reference publication skipped"
                )

            try:
                node.destroy_node()

            except Exception as exception:
                print(
                    "WARNING: node destruction reported an error: "
                    f"{type(exception).__name__}: {exception}"
                )

        try:
            if rclpy.ok():
                rclpy.shutdown()

        except Exception as exception:
            print(
                "WARNING: ROS shutdown reported an error: "
                f"{type(exception).__name__}: {exception}"
            )


if __name__ == "__main__":
    main()
