#!/usr/bin/env python3

"""
Humanoid Layer 05-05.12 MuJoCo standing WBC computation validation.

Purpose
-------
Exercise the complete live mathematical path:

    canonical Layer-03 ROS state
        ->
    reduced Pinocchio q[32], v[31]
        ->
    live M(q), h(q,v)
        ->
    live contact Jc / velocity residual
        ->
    WbcRuntimeCycleInput
        ->
    WbcRuntimeSupervisor.supervise_cycle()
        ->
    generalized acceleration[31]
        ->
    05-05.08 command acceleration extraction
        ->
    05-05.09 bounded reference integration
        ->
    05-05.10 JointTrajectory construction
        ->
    05-05.11 transport authorization evaluation

This node is deliberately computation-only.

It creates:
- canonical state subscriptions;
- one diagnostics publisher.

It does NOT create:
- a JointTrajectory publisher;
- a trajectory action client;
- an effort publisher;
- a velocity command publisher;
- controller switching authority;
- Layer-04 reset authority;
- E-stop reset authority.

Physical/ENCOS use is forbidden in this validation runtime.
"""

from __future__ import annotations

from std_msgs.msg import String
from controller_manager_msgs.srv import ListControllers
from humanoid_control.humanoid_wbc_safety_authority import (
    HumanoidWbcSafetyAuthority,
)
from humanoid_control.humanoid_wbc_controller_readiness import (
    HumanoidWbcControllerReadiness,
)

import time

import math
from pathlib import Path
from typing import Optional, Sequence

from ament_index_python.packages import get_package_share_directory
from diagnostic_msgs.msg import (
    DiagnosticArray,
    DiagnosticStatus,
    KeyValue,
)
from humanoid_control_msgs.msg import (
    ContactState,
    FloatingBaseState,
    HumanoidState,
)
import numpy as np
import rclpy
from rclpy.node import Node
from rclpy.qos import (
    HistoryPolicy,
    QoSProfile,
    ReliabilityPolicy,
)
import yaml

from humanoid_control.wbc_contact_model import (
    WbcContactModel,
)
from humanoid_control.wbc_inequality_constraints import (
    ContactConstraintParameters,
)
from humanoid_control.wbc_pinocchio_backend import (
    WbcPinocchioBackend,
)
from humanoid_control.wbc_position_reference import (
    extract_command_joint_acceleration,
)
from humanoid_control.wbc_position_reference_integrator import (
    JointReferenceLimits,
    WbcPositionReferenceIntegrator,
)
from humanoid_control.wbc_position_trajectory_adapter import (
    WbcPositionTrajectoryAdapter,
)
from humanoid_control.wbc_position_transport_supervisor import (
    CommandSource,
    TransportHealth,
    WbcPositionTransportSupervisor,
)
from humanoid_control.wbc_runtime_dry_run import (
    WbcRuntimeCycleInput,
)
from humanoid_control.wbc_runtime_supervisor import (
    WbcRuntimeSupervisor,
)


GENERALIZED_VELOCITY_DIM = 31
LOGICAL_JOINT_COUNT = 25
COMMAND_JOINT_COUNT = 23


def _stamp_ns(stamp) -> int:
    """Convert a ROS Time message to integer nanoseconds."""

    return (
        int(stamp.sec) * 1_000_000_000
        + int(stamp.nanosec)
    )


def _diagnostic_level_bytes(level) -> bytes:
    """Normalize diagnostic level to the ROS Humble byte representation."""

    if isinstance(
        level,
        bytes,
    ):
        if len(level) != 1:
            raise ValueError(
                "diagnostic level bytes must have length 1"
            )

        return level

    if isinstance(
        level,
        bytearray,
    ):
        if len(level) != 1:
            raise ValueError(
                "diagnostic level bytearray must have length 1"
            )

        return bytes(
            level
        )

    value = int(
        level
    )

    if value < 0 or value > 255:
        raise ValueError(
            "diagnostic level integer outside uint8 range"
        )

    return bytes(
        [
            value
        ]
    )


def _finite(values: Sequence[float]) -> bool:
    """Return True only when every numeric element is finite."""

    try:
        vector = np.asarray(
            values,
            dtype=float,
        ).reshape(-1)
    except (TypeError, ValueError):
        return False

    return bool(
        np.all(
            np.isfinite(vector)
        )
    )


def _normalized_quaternion_xyzw(
    values: Sequence[float],
) -> np.ndarray:
    """Return one finite normalized xyzw quaternion."""

    quaternion = np.asarray(
        values,
        dtype=float,
    ).reshape(-1)

    if quaternion.shape != (4,):
        raise ValueError(
            "quaternion must contain four values"
        )

    if not np.all(
        np.isfinite(quaternion)
    ):
        raise ValueError(
            "quaternion contains NaN or Inf"
        )

    norm = float(
        np.linalg.norm(
            quaternion
        )
    )

    if norm <= 1.0e-12:
        raise ValueError(
            "zero-length quaternion"
        )

    return quaternion / norm


def _quaternion_multiply_xyzw(
    left: Sequence[float],
    right: Sequence[float],
) -> np.ndarray:
    """Hamilton product for normalized xyzw quaternions."""

    x1, y1, z1, w1 = (
        _normalized_quaternion_xyzw(
            left
        )
    )

    x2, y2, z2, w2 = (
        _normalized_quaternion_xyzw(
            right
        )
    )

    result = np.array(
        [
            w1 * x2
            + x1 * w2
            + y1 * z2
            - z1 * y2,

            w1 * y2
            - x1 * z2
            + y1 * w2
            + z1 * x2,

            w1 * z2
            + x1 * y2
            - y1 * x2
            + z1 * w2,

            w1 * w2
            - x1 * x2
            - y1 * y2
            - z1 * z2,
        ],
        dtype=float,
    )

    return (
        _normalized_quaternion_xyzw(
            result
        )
    )


def _rotate_vector_by_quaternion(
    quaternion_xyzw: Sequence[float],
    vector_xyz: Sequence[float],
) -> np.ndarray:
    """Rotate one xyz vector by an xyzw quaternion."""

    quaternion = (
        _normalized_quaternion_xyzw(
            quaternion_xyzw
        )
    )

    vector = np.asarray(
        vector_xyz,
        dtype=float,
    ).reshape(-1)

    if vector.shape != (3,):
        raise ValueError(
            "vector must contain three values"
        )

    if not np.all(
        np.isfinite(vector)
    ):
        raise ValueError(
            "vector contains NaN or Inf"
        )

    q_vector = quaternion[0:3]
    q_scalar = float(
        quaternion[3]
    )

    return (
        2.0
        * float(
            np.dot(
                q_vector,
                vector,
            )
        )
        * q_vector
        +
        (
            q_scalar * q_scalar
            - float(
                np.dot(
                    q_vector,
                    q_vector,
                )
            )
        )
        * vector
        +
        2.0
        * q_scalar
        * np.cross(
            q_vector,
            vector,
        )
    )


def _compose_pose(
    base_position_xyz: Sequence[float],
    base_quaternion_xyzw: Sequence[float],
    relative_position_xyz: Sequence[float],
    relative_quaternion_xyzw: Sequence[float],
) -> tuple[np.ndarray, np.ndarray]:
    """Compose T_world_base * T_base_child."""

    base_position = np.asarray(
        base_position_xyz,
        dtype=float,
    ).reshape(-1)

    relative_position = np.asarray(
        relative_position_xyz,
        dtype=float,
    ).reshape(-1)

    if (
        base_position.shape != (3,)
        or relative_position.shape != (3,)
    ):
        raise ValueError(
            "pose positions must be 3-D"
        )

    if (
        not np.all(
            np.isfinite(
                base_position
            )
        )
        or not np.all(
            np.isfinite(
                relative_position
            )
        )
    ):
        raise ValueError(
            "pose position contains NaN or Inf"
        )

    base_quaternion = (
        _normalized_quaternion_xyzw(
            base_quaternion_xyzw
        )
    )

    relative_quaternion = (
        _normalized_quaternion_xyzw(
            relative_quaternion_xyzw
        )
    )

    child_position = (
        base_position
        +
        _rotate_vector_by_quaternion(
            base_quaternion,
            relative_position,
        )
    )

    child_quaternion = (
        _quaternion_multiply_xyzw(
            base_quaternion,
            relative_quaternion,
        )
    )

    return (
        child_position,
        child_quaternion,
    )


class WbcMujocoStandingValidationNode(Node):
    """Computation-only live MuJoCo WBC validation node."""

    def __init__(self) -> None:
        super().__init__(
            "wbc_mujoco_standing_validation_node"
        )

        # ------------------------------------------------------------
        # Parameters.
        # ------------------------------------------------------------

        self.declare_parameter(
            "simulation_only",
            True,
        )

        self.declare_parameter(
            "computation_only",
            True,
        )

        self.declare_parameter(
            "production_streaming_enabled",
            False,
        )

        self.declare_parameter(
            "joint_trajectory_publication_enabled",
            False,
        )

        self.declare_parameter(
            "evaluation_rate_hz",
            100.0,
        )

        self.declare_parameter(
            "synchronized_state_topic",
            "/humanoid/state/synchronized",
        )

        self.declare_parameter(
            "floating_base_state_topic",
            "/humanoid/state/floating_base",
        )

        self.declare_parameter(
            "contact_state_topic",
            "/humanoid/state/contact",
        )

        self.declare_parameter(
            "maximum_source_age_sec",
            0.10,
        )

        self.declare_parameter(
            "maximum_state_skew_sec",
            0.05,
        )

        self.declare_parameter(
            "validation_internal_torque_limit_nm",
            40.0,
        )

        self.declare_parameter(
            "validation_friction_coefficient",
            0.60,
        )

        self.declare_parameter(
            "validation_torsional_friction_coefficient",
            0.02,
        )

        self.declare_parameter(
            "validation_foot_half_length_m",
            0.10,
        )

        self.declare_parameter(
            "validation_foot_half_width_m",
            0.05,
        )

        self.declare_parameter(
            "validation_minimum_normal_force_n",
            0.0,
        )

        self.declare_parameter(
            "reference_position_window_rad",
            0.25,
        )

        self.declare_parameter(
            "reference_velocity_max_rad_s",
            2.0,
        )

        self.declare_parameter(
            "reference_acceleration_max_rad_s2",
            4.0,
        )

        self.declare_parameter(
            "maximum_integrator_dt_sec",
            0.05,
        )

        self.declare_parameter(
            "trajectory_horizon_sec",
            0.02,
        )

        self.declare_parameter(
            "live_safety_authority_enabled",
            True,
        )

        self.declare_parameter(
            "command_gate_status_topic",
            "/humanoid/safety/command_gate_status",
        )

        self.declare_parameter(
            "estop_status_topic",
            "/humanoid/safety/estop_status",
        )

        self.declare_parameter(
            "command_gate_status_timeout_sec",
            1.0,
        )

        self.declare_parameter(
            "estop_status_timeout_sec",
            1.0,
        )

        self.declare_parameter(
            "layer04_motion_permitted",
            False,
        )

        self.declare_parameter(
            "estop_clear",
            False,
        )

        self.declare_parameter(
            "live_controller_readiness_enabled",
            True,
        )

        self.declare_parameter(
            "controller_manager_list_service",
            "/controller_manager/list_controllers",
        )

        self.declare_parameter(
            "position_controller_name",
            "position_trajectory_controller",
        )

        self.declare_parameter(
            "controller_status_timeout_sec",
            1.0,
        )

        self.declare_parameter(
            "controller_poll_period_sec",
            0.20,
        )

        self.declare_parameter(
            "controller_ready",
            False,
        )

        self.declare_parameter(
            "pose_action_active",
            False,
        )

        self.simulation_only = bool(
            self.get_parameter(
                "simulation_only"
            ).value
        )

        self.computation_only = bool(
            self.get_parameter(
                "computation_only"
            ).value
        )

        self.production_streaming_enabled = bool(
            self.get_parameter(
                "production_streaming_enabled"
            ).value
        )

        self.joint_trajectory_publication_enabled = bool(
            self.get_parameter(
                "joint_trajectory_publication_enabled"
            ).value
        )

        if not self.simulation_only:
            raise RuntimeError(
                "05-05.12 validation requires simulation_only=true"
            )

        if not self.computation_only:
            raise RuntimeError(
                "05-05.12 first live validation requires "
                "computation_only=true"
            )

        if self.production_streaming_enabled:
            raise RuntimeError(
                "production WBC streaming is forbidden in 05-05.12 "
                "computation-only validation"
            )

        if self.joint_trajectory_publication_enabled:
            raise RuntimeError(
                "JointTrajectory publication must remain disabled "
                "in the computation-only phase"
            )

        self.live_safety_authority_enabled = bool(
            self.get_parameter(
                "live_safety_authority_enabled"
            ).value
        )

        self.command_gate_status_topic = str(
            self.get_parameter(
                "command_gate_status_topic"
            ).value
        )

        self.estop_status_topic = str(
            self.get_parameter(
                "estop_status_topic"
            ).value
        )

        self.command_gate_status_timeout_sec = float(
            self.get_parameter(
                "command_gate_status_timeout_sec"
            ).value
        )

        self.estop_status_timeout_sec = float(
            self.get_parameter(
                "estop_status_timeout_sec"
            ).value
        )

        if not self.live_safety_authority_enabled:
            raise ValueError(
                "Layer 05-05.12 requires live developed "
                "humanoid_safety authority"
            )

        self._safety_authority = (
            HumanoidWbcSafetyAuthority(
                command_gate_timeout_sec=(
                    self.command_gate_status_timeout_sec
                ),
                estop_status_timeout_sec=(
                    self.estop_status_timeout_sec
                ),
            )
        )

        self._last_safety_decision = (
            self._safety_authority.evaluate(
                now_sec=time.monotonic()
            )
        )

        self.layer04_motion_permitted = bool(
            self.get_parameter(
                "layer04_motion_permitted"
            ).value
        )

        self.estop_clear = bool(
            self.get_parameter(
                "estop_clear"
            ).value
        )

        self.live_controller_readiness_enabled = bool(
            self.get_parameter(
                "live_controller_readiness_enabled"
            ).value
        )

        self.controller_manager_list_service = str(
            self.get_parameter(
                "controller_manager_list_service"
            ).value
        )

        self.position_controller_name = str(
            self.get_parameter(
                "position_controller_name"
            ).value
        )

        self.controller_status_timeout_sec = float(
            self.get_parameter(
                "controller_status_timeout_sec"
            ).value
        )

        self.controller_poll_period_sec = float(
            self.get_parameter(
                "controller_poll_period_sec"
            ).value
        )

        if not self.live_controller_readiness_enabled:
            raise ValueError(
                "Layer 05-05.12 requires live "
                "controller_manager readiness"
            )

        self._controller_readiness = (
            HumanoidWbcControllerReadiness(
                controller_name=(
                    self.position_controller_name
                ),
                status_timeout_sec=(
                    self.controller_status_timeout_sec
                ),
            )
        )

        self._controller_list_future = None

        self.controller_ready = bool(
            self.get_parameter(
                "controller_ready"
            ).value
        )

        self.pose_action_active = bool(
            self.get_parameter(
                "pose_action_active"
            ).value
        )

        # These inputs are deliberately not wired to real safety sources yet.
        # Do not permit someone to manually set them true and accidentally
        # interpret the computation-only node as command-authorized.
        if (
            self.layer04_motion_permitted
            or self.estop_clear
            or self.controller_ready
        ):
            raise RuntimeError(
                "computation-only validation requires Layer04, E-stop, "
                "and controller transport gates to remain false"
            )

        self.evaluation_rate_hz = float(
            self.get_parameter(
                "evaluation_rate_hz"
            ).value
        )

        self.maximum_source_age_sec = float(
            self.get_parameter(
                "maximum_source_age_sec"
            ).value
        )

        self.maximum_state_skew_sec = float(
            self.get_parameter(
                "maximum_state_skew_sec"
            ).value
        )

        self.maximum_integrator_dt_sec = float(
            self.get_parameter(
                "maximum_integrator_dt_sec"
            ).value
        )

        self.trajectory_horizon_sec = float(
            self.get_parameter(
                "trajectory_horizon_sec"
            ).value
        )

        self.reference_position_window_rad = float(
            self.get_parameter(
                "reference_position_window_rad"
            ).value
        )

        self.reference_velocity_max_rad_s = float(
            self.get_parameter(
                "reference_velocity_max_rad_s"
            ).value
        )

        self.reference_acceleration_max_rad_s2 = float(
            self.get_parameter(
                "reference_acceleration_max_rad_s2"
            ).value
        )

        for name, value in (
            (
                "evaluation_rate_hz",
                self.evaluation_rate_hz,
            ),
            (
                "maximum_source_age_sec",
                self.maximum_source_age_sec,
            ),
            (
                "maximum_state_skew_sec",
                self.maximum_state_skew_sec,
            ),
            (
                "maximum_integrator_dt_sec",
                self.maximum_integrator_dt_sec,
            ),
            (
                "trajectory_horizon_sec",
                self.trajectory_horizon_sec,
            ),
            (
                "reference_position_window_rad",
                self.reference_position_window_rad,
            ),
            (
                "reference_velocity_max_rad_s",
                self.reference_velocity_max_rad_s,
            ),
            (
                "reference_acceleration_max_rad_s2",
                self.reference_acceleration_max_rad_s2,
            ),
        ):
            if (
                not math.isfinite(value)
                or value <= 0.0
            ):
                raise RuntimeError(
                    f"{name} must be finite and positive"
                )

        # ------------------------------------------------------------
        # Resolve already-existing model/contracts.
        # ------------------------------------------------------------

        humanoid_control_share = Path(
            get_package_share_directory(
                "humanoid_control"
            )
        )

        humanoid_mujoco_share = Path(
            get_package_share_directory(
                "humanoid_mujoco"
            )
        )

        self.mapping_path = (
            humanoid_control_share
            / "config"
            / "asimov_v1_wbc_model_mapping.yaml"
        )

        self.joint_contract_path = (
            humanoid_control_share
            / "config"
            / "asimov_v1_wbc_joint_contract.yaml"
        )

        self.joint_map_path = (
            humanoid_mujoco_share
            / "config"
            / "mujoco_ros_joint_map.json"
        )

        self.mjcf_path = (
            humanoid_mujoco_share
            / "models"
            / "asimo"
            / "xmls"
            / "asimov_integration.xml"
        )

        for path in (
            self.mapping_path,
            self.joint_contract_path,
            self.joint_map_path,
            self.mjcf_path,
        ):
            if not path.is_file():
                raise RuntimeError(
                    f"required validation file missing: {path}"
                )

        joint_contract = yaml.safe_load(
            self.joint_contract_path.read_text(
                encoding="utf-8"
            )
        )[
            "wbc_joint_contract"
        ]

        self.state_joint_order = [
            str(value)
            for value in joint_contract[
                "state_joint_order"
            ]
        ]

        self.command_joint_order = [
            str(value)
            for value in joint_contract[
                "command_joint_order"
            ]
        ]

        mapping = joint_contract[
            "mapping"
        ]

        self.command_to_state_index = [
            int(value)
            for value in mapping[
                "command_to_state_index"
            ]
        ]

        generalized = joint_contract[
            "generalized_coordinates"
        ]

        self.command_to_v_index = [
            int(value)
            for value in generalized[
                "command_to_v_index"
            ]
        ]

        if len(
            self.state_joint_order
        ) != LOGICAL_JOINT_COUNT:
            raise RuntimeError(
                "state joint contract is not 25-D"
            )

        if len(
            self.command_joint_order
        ) != COMMAND_JOINT_COUNT:
            raise RuntimeError(
                "command joint contract is not 23-D"
            )

        # ------------------------------------------------------------
        # Authoritative selection matrix S.
        # ------------------------------------------------------------

        self.selection_matrix = np.zeros(
            (
                COMMAND_JOINT_COUNT,
                GENERALIZED_VELOCITY_DIM,
            ),
            dtype=float,
        )

        for row, column in enumerate(
            self.command_to_v_index
        ):
            self.selection_matrix[
                row,
                column,
            ] = 1.0

        if not np.allclose(
            self.selection_matrix
            @ self.selection_matrix.T,
            np.eye(
                COMMAND_JOINT_COUNT
            ),
        ):
            raise RuntimeError(
                "authoritative selection matrix failed S*S^T=I23"
            )

        # ------------------------------------------------------------
        # Validation-only internal QP limits.
        # ------------------------------------------------------------

        validation_torque_limit = float(
            self.get_parameter(
                "validation_internal_torque_limit_nm"
            ).value
        )

        if (
            not math.isfinite(
                validation_torque_limit
            )
            or validation_torque_limit <= 0.0
        ):
            raise RuntimeError(
                "validation internal torque limit must be positive"
            )

        self.torque_limits = np.full(
            COMMAND_JOINT_COUNT,
            validation_torque_limit,
            dtype=float,
        )

        self.contact_parameters = (
            ContactConstraintParameters(
                friction_coefficient=float(
                    self.get_parameter(
                        "validation_friction_coefficient"
                    ).value
                ),
                torsional_friction_coefficient=float(
                    self.get_parameter(
                        "validation_torsional_friction_coefficient"
                    ).value
                ),
                foot_half_length=float(
                    self.get_parameter(
                        "validation_foot_half_length_m"
                    ).value
                ),
                foot_half_width=float(
                    self.get_parameter(
                        "validation_foot_half_width_m"
                    ).value
                ),
                minimum_normal_force=float(
                    self.get_parameter(
                        "validation_minimum_normal_force_n"
                    ).value
                ),
            )
        )

        # ------------------------------------------------------------
        # Existing WBC components.
        # ------------------------------------------------------------

        self.backend = WbcPinocchioBackend(
            mapping_path=str(
                self.mapping_path
            ),
            joint_map_path=str(
                self.joint_map_path
            ),
            mjcf_path=str(
                self.mjcf_path
            ),
        )

        self.contact_model = WbcContactModel(
            self.backend
        )

        self.wbc_supervisor = (
            WbcRuntimeSupervisor()
        )

        self.trajectory_adapter = (
            WbcPositionTrajectoryAdapter(
                authoritative_command_joint_order=(
                    self.command_joint_order
                )
            )
        )

        self.transport_supervisor = (
            WbcPositionTransportSupervisor()
        )

        self.integrator: Optional[
            WbcPositionReferenceIntegrator
        ] = None

        self._integrator_reset_this_cycle = False
        self._wbc_entry_reinitialization_pending = False

        # ------------------------------------------------------------
        # Canonical state caches.
        # ------------------------------------------------------------

        self.latest_humanoid: Optional[
            HumanoidState
        ] = None

        self.latest_floating: Optional[
            FloatingBaseState
        ] = None

        self.latest_contact: Optional[
            ContactState
        ] = None

        self._last_cycle_time_ns: Optional[
            int
        ] = None

        self.cycle_count = 0
        self.ready_cycle_count = 0
        self.qp_accepted_count = 0
        self.trajectory_built_count = 0

        self.last_status = "WAITING_FOR_INPUT"
        self.last_reason = "waiting for canonical state"
        self.last_contact_mode = "UNKNOWN"
        self.last_transport_status = "NONE"
        self.last_transport_allowed = False
        self._latest_validation_trajectory = None
        self._latest_validation_trajectory_valid = False
        self.last_solver_status = "NOT_RUN"

        # ------------------------------------------------------------
        # ROS interfaces.
        # ------------------------------------------------------------

        state_qos = QoSProfile(
            history=HistoryPolicy.KEEP_LAST,
            depth=10,
            reliability=ReliabilityPolicy.BEST_EFFORT,
        )

        self.create_subscription(
            HumanoidState,
            str(
                self.get_parameter(
                    "synchronized_state_topic"
                ).value
            ),
            self._humanoid_callback,
            state_qos,
        )

        self.create_subscription(
            FloatingBaseState,
            str(
                self.get_parameter(
                    "floating_base_state_topic"
                ).value
            ),
            self._floating_callback,
            state_qos,
        )

        self.create_subscription(
            ContactState,
            str(
                self.get_parameter(
                    "contact_state_topic"
                ).value
            ),
            self._contact_callback,
            state_qos,
        )

        # The ONLY publisher created by this node is diagnostic.
        self.diagnostic_publisher = (
            self.create_publisher(
                DiagnosticArray,
                "/diagnostics",
                10,
            )
        )

        self.timer = self.create_timer(
            1.0 / self.evaluation_rate_hz,
            self._evaluate,
        )

        self.get_logger().warning(
            "Layer 05-05.12 MuJoCo WBC validation started in "
            "COMPUTATION-ONLY mode. "
            "No JointTrajectory publisher exists. "
            "No effort publisher exists. "
            "Physical/ENCOS control is forbidden."
        )

        self._command_gate_status_subscription = (
            self.create_subscription(
                String,
                self.command_gate_status_topic,
                self._on_command_gate_status,
                10,
            )
        )

        self._estop_status_subscription = (
            self.create_subscription(
                String,
                self.estop_status_topic,
                self._on_estop_status,
                10,
            )
        )

        self._controller_manager_client = (
            self.create_client(
                ListControllers,
                self.controller_manager_list_service,
            )
        )

        self._controller_poll_timer = (
            self.create_timer(
                self.controller_poll_period_sec,
                self._poll_controller_manager,
            )
        )



    def _humanoid_callback(
        self,
        message: HumanoidState,
    ) -> None:
        self.latest_humanoid = message

    def _floating_callback(
        self,
        message: FloatingBaseState,
    ) -> None:
        self.latest_floating = message

    def _contact_callback(
        self,
        message: ContactState,
    ) -> None:
        self.latest_contact = message

    def _message_age_sec(
        self,
        *,
        now_ns: int,
        stamp,
    ) -> float:
        stamp_value = _stamp_ns(
            stamp
        )

        if stamp_value <= 0:
            return math.inf

        delta = (
            now_ns
            - stamp_value
        )

        if delta < 0:
            return math.inf

        return (
            float(delta)
            * 1.0e-9
        )

    def _contact_mode(
        self,
        message: ContactState,
    ) -> str:
        mode = int(
            message.support_mode
        )

        if (
            mode
            == int(
                ContactState.SUPPORT_LEFT
            )
        ):
            expected = (
                bool(message.left_contact),
                bool(message.right_contact),
            )

            if expected != (
                True,
                False,
            ):
                raise ValueError(
                    "LEFT support flags inconsistent"
                )

            return "LEFT"

        if (
            mode
            == int(
                ContactState.SUPPORT_RIGHT
            )
        ):
            expected = (
                bool(message.left_contact),
                bool(message.right_contact),
            )

            if expected != (
                False,
                True,
            ):
                raise ValueError(
                    "RIGHT support flags inconsistent"
                )

            return "RIGHT"

        if (
            mode
            == int(
                ContactState.SUPPORT_DOUBLE
            )
        ):
            expected = (
                bool(message.left_contact),
                bool(message.right_contact),
            )

            if expected != (
                True,
                True,
            ):
                raise ValueError(
                    "DOUBLE support flags inconsistent"
                )

            return "DOUBLE"

        if (
            mode
            == int(
                ContactState.SUPPORT_FLIGHT
            )
        ):
            expected = (
                bool(message.left_contact),
                bool(message.right_contact),
            )

            if expected != (
                False,
                False,
            ):
                raise ValueError(
                    "FLIGHT support flags inconsistent"
                )

            return "FLIGHT"

        raise ValueError(
            "ContactState support mode is UNKNOWN/unsupported"
        )

    def _validate_and_pack_state(
        self,
        now_ns: int,
    ) -> tuple[
        np.ndarray,
        np.ndarray,
        np.ndarray,
        np.ndarray,
        str,
    ]:
        humanoid = self.latest_humanoid
        floating = self.latest_floating
        contact = self.latest_contact

        if (
            humanoid is None
            or floating is None
            or contact is None
        ):
            raise ValueError(
                "canonical state streams not all received"
            )

        if not bool(
            humanoid.synchronized
        ):
            raise ValueError(
                "HumanoidState synchronized=false"
            )

        if not bool(
            humanoid.joint_state_valid
        ):
            raise ValueError(
                "HumanoidState joint_state_valid=false"
            )

        if list(
            humanoid.joint_names
        ) != self.state_joint_order:
            raise ValueError(
                "HumanoidState joint order does not match "
                "05-05.02 WBC state order"
            )

        joint_positions = np.asarray(
            humanoid.position,
            dtype=float,
        ).reshape(-1)

        joint_velocities = np.asarray(
            humanoid.velocity,
            dtype=float,
        ).reshape(-1)

        if joint_positions.shape != (
            LOGICAL_JOINT_COUNT,
        ):
            raise ValueError(
                "HumanoidState position is not 25-D"
            )

        if joint_velocities.shape != (
            LOGICAL_JOINT_COUNT,
        ):
            raise ValueError(
                "HumanoidState velocity is not 25-D"
            )

        if (
            not np.all(
                np.isfinite(
                    joint_positions
                )
            )
            or not np.all(
                np.isfinite(
                    joint_velocities
                )
            )
        ):
            raise ValueError(
                "HumanoidState joint data contains NaN/Inf"
            )

        required_floating_flags = (
            bool(
                floating.complete_state_valid
            ),
            bool(
                floating.orientation_valid
            ),
            bool(
                floating.angular_velocity_valid
            ),
            bool(
                floating.linear_velocity_valid
            ),
            bool(
                floating.position_valid
            ),
            bool(
                floating.timing_valid
            ),
        )

        if not all(
            required_floating_flags
        ):
            raise ValueError(
                "FloatingBaseState required validity flag false"
            )

        if not bool(
            contact.synchronized_inputs
        ):
            raise ValueError(
                "ContactState synchronized_inputs=false"
            )

        if not bool(
            contact.estimate_valid
        ):
            raise ValueError(
                "ContactState estimate_valid=false"
            )

        humanoid_stamp_ns = _stamp_ns(
            humanoid.header.stamp
        )

        floating_stamp_ns = _stamp_ns(
            floating.header.stamp
        )

        contact_stamp_ns = _stamp_ns(
            contact.header.stamp
        )

        ages = (
            self._message_age_sec(
                now_ns=now_ns,
                stamp=humanoid.header.stamp,
            ),
            self._message_age_sec(
                now_ns=now_ns,
                stamp=floating.header.stamp,
            ),
            self._message_age_sec(
                now_ns=now_ns,
                stamp=contact.header.stamp,
            ),
        )

        if max(
            ages
        ) > self.maximum_source_age_sec:
            raise ValueError(
                "canonical state source is stale"
            )

        state_skew_sec = (
            abs(
                humanoid_stamp_ns
                - floating_stamp_ns
            )
            * 1.0e-9
        )

        contact_skew_sec = (
            abs(
                humanoid_stamp_ns
                - contact_stamp_ns
            )
            * 1.0e-9
        )

        if (
            state_skew_sec
            > self.maximum_state_skew_sec
        ):
            raise ValueError(
                "HumanoidState/FloatingBaseState skew too large"
            )

        if (
            contact_skew_sec
            > self.maximum_state_skew_sec
        ):
            raise ValueError(
                "HumanoidState/ContactState skew too large"
            )

        base_pose = (
            floating
            .base_footprint_pose_in_odom
            .pose
        )

        pelvis_relative_pose = (
            floating
            .pelvis_pose_in_base_footprint
            .pose
        )

        pelvis_position, pelvis_orientation = (
            _compose_pose(
                [
                    base_pose.position.x,
                    base_pose.position.y,
                    base_pose.position.z,
                ],
                [
                    base_pose.orientation.x,
                    base_pose.orientation.y,
                    base_pose.orientation.z,
                    base_pose.orientation.w,
                ],
                [
                    pelvis_relative_pose.position.x,
                    pelvis_relative_pose.position.y,
                    pelvis_relative_pose.position.z,
                ],
                [
                    pelvis_relative_pose.orientation.x,
                    pelvis_relative_pose.orientation.y,
                    pelvis_relative_pose.orientation.z,
                    pelvis_relative_pose.orientation.w,
                ],
            )
        )

        twist = (
            floating
            .pelvis_twist_in_pelvis
            .twist
        )

        linear_velocity = np.array(
            [
                twist.linear.x,
                twist.linear.y,
                twist.linear.z,
            ],
            dtype=float,
        )

        angular_velocity = np.array(
            [
                twist.angular.x,
                twist.angular.y,
                twist.angular.z,
            ],
            dtype=float,
        )

        if (
            not _finite(
                linear_velocity
            )
            or not _finite(
                angular_velocity
            )
        ):
            raise ValueError(
                "FloatingBaseState twist contains NaN/Inf"
            )

        q, v = self.backend.pack_state(
            base_position_xyz=(
                pelvis_position
            ),
            base_quaternion_xyzw=(
                pelvis_orientation
            ),
            base_linear_velocity_xyz=(
                linear_velocity
            ),
            base_angular_velocity_xyz=(
                angular_velocity
            ),
            joint_positions=(
                joint_positions
            ),
            joint_velocities=(
                joint_velocities
            ),
        )

        command_positions = (
            joint_positions[
                self.command_to_state_index
            ]
        ).copy()

        command_velocities = (
            joint_velocities[
                self.command_to_state_index
            ]
        ).copy()

        contact_mode = (
            self._contact_mode(
                contact
            )
        )

        return (
            q,
            v,
            command_positions,
            command_velocities,
            contact_mode,
        )

    def _ensure_integrator(
        self,
        *,
        command_positions: np.ndarray,
        command_velocities: np.ndarray,
    ) -> None:
        self._integrator_reset_this_cycle = False

        if (
            self.integrator is not None
            and self.integrator.initialized
            and not self._wbc_entry_reinitialization_pending
        ):
            return

        position_window = (
            self.reference_position_window_rad
        )

        limits = JointReferenceLimits(
            position_lower=(
                command_positions
                - position_window
            ),
            position_upper=(
                command_positions
                + position_window
            ),
            velocity_max=np.full(
                COMMAND_JOINT_COUNT,
                self.reference_velocity_max_rad_s,
                dtype=float,
            ),
            acceleration_max=np.full(
                COMMAND_JOINT_COUNT,
                self.reference_acceleration_max_rad_s2,
                dtype=float,
            ),
        )

        self.integrator = (
            WbcPositionReferenceIntegrator(
                limits=limits,
                maximum_dt_sec=(
                    self.maximum_integrator_dt_sec
                ),
            )
        )

        self.integrator.reset(
            position=(
                command_positions
            ),
            velocity=(
                command_velocities
            ),
        )

        self._integrator_reset_this_cycle = True

    def _trajectory_valid(
        self,
        trajectory,
    ) -> bool:
        if list(
            trajectory.joint_names
        ) != self.command_joint_order:
            return False

        if len(
            trajectory.points
        ) != 1:
            return False

        point = trajectory.points[0]

        if len(
            point.positions
        ) != COMMAND_JOINT_COUNT:
            return False

        if len(
            point.velocities
        ) != COMMAND_JOINT_COUNT:
            return False

        if len(
            point.accelerations
        ) != COMMAND_JOINT_COUNT:
            return False

        if len(
            point.effort
        ) != 0:
            return False

        return (
            _finite(
                point.positions
            )
            and _finite(
                point.velocities
            )
            and _finite(
                point.accelerations
            )
        )

    def _publish_diagnostic(
        self,
        *,
        level: int,
        message: str,
    ) -> None:
        array = DiagnosticArray()
        array.header.stamp = (
            self.get_clock()
            .now()
            .to_msg()
        )

        status = DiagnosticStatus()
        status.level = (
            _diagnostic_level_bytes(
                level
            )
        )
        status.name = (
            "layer05-05/"
            "wbc_mujoco_standing_validation"
        )
        status.hardware_id = (
            "mujoco_computation_only"
        )
        status.message = str(
            message
        )

        values = {
            "simulation_only": str(
                self.simulation_only
            ).lower(),
            "computation_only": str(
                self.computation_only
            ).lower(),
            "production_streaming_enabled": str(
                self.production_streaming_enabled
            ).lower(),
            "joint_trajectory_publication_enabled": str(
                self.joint_trajectory_publication_enabled
            ).lower(),
            "cycle_count": str(
                self.cycle_count
            ),
            "ready_cycle_count": str(
                self.ready_cycle_count
            ),
            "qp_accepted_count": str(
                self.qp_accepted_count
            ),
            "trajectory_built_count": str(
                self.trajectory_built_count
            ),
            "computation_status": self.last_status,
            "contact_mode": str(
                self.last_contact_mode
            ),
            "solver_status": str(
                self.last_solver_status
            ),
            "transport_status": str(
                self.last_transport_status
            ),
            "transport_allowed": str(
                self.last_transport_allowed
            ).lower(),
            "actuator_publication": "none",
            "effort_publication": "none",
        }

        status.values = [
            KeyValue(
                key=str(key),
                value=str(value),
            )
            for key, value in values.items()
        ]

        array.status = [
            status
        ]

        self.diagnostic_publisher.publish(
            array
        )


    def _on_command_gate_status(
        self,
        message: String,
    ) -> None:

        self._safety_authority.update_command_gate_status(
            json_text=message.data,
            receive_time_sec=time.monotonic(),
        )


    def _on_estop_status(
        self,
        message: String,
    ) -> None:

        self._safety_authority.update_estop_status(
            json_text=message.data,
            receive_time_sec=time.monotonic(),
        )



    def _poll_controller_manager(
        self,
    ) -> None:

        if not self._controller_manager_client.service_is_ready():
            return

        if (
            self._controller_list_future is not None
            and not self._controller_list_future.done()
        ):
            return

        request = ListControllers.Request()

        self._controller_list_future = (
            self._controller_manager_client.call_async(
                request
            )
        )

        self._controller_list_future.add_done_callback(
            self._on_controller_list_response
        )


    def _on_controller_list_response(
        self,
        future,
    ) -> None:

        try:

            response = future.result()

            controllers = [
                (
                    item.name,
                    item.state,
                )
                for item in response.controller
            ]

            self._controller_readiness.update(
                controllers=controllers,
                receive_time_sec=time.monotonic(),
            )

        except Exception:

            # Fail closed by not refreshing the authority.
            # Existing status will naturally become stale.
            pass

        finally:

            self._controller_list_future = None


    def _evaluate(self) -> None:

        self._latest_validation_trajectory = None
        self._latest_validation_trajectory_valid = False
        self.last_contact_mode = "UNKNOWN"
        self.last_solver_status = "NOT_RUN"

        safety_decision = self._safety_authority.evaluate(
            now_sec=time.monotonic()
        )

        self._last_safety_decision = safety_decision


        controller_decision = (
            self._controller_readiness.evaluate(
                now_sec=time.monotonic()
            )
        )

        self._last_controller_decision = (
            controller_decision
        )

        self.cycle_count += 1

        now = self.get_clock().now()
        now_ns = int(
            now.nanoseconds
        )

        try:
            (
                q,
                v,
                command_positions,
                command_velocities,
                contact_mode,
            ) = self._validate_and_pack_state(
                now_ns
            )

            self.ready_cycle_count += 1
            self.last_contact_mode = (
                contact_mode
            )

            self._ensure_integrator(
                command_positions=(
                    command_positions
                ),
                command_velocities=(
                    command_velocities
                ),
            )

            dynamics = (
                self.backend.compute_dynamics(
                    q,
                    v,
                )
            )

            contact_result = (
                self.contact_model.compute(
                    q,
                    v,
                    contact_mode,
                    bool(
                        self.latest_contact
                        .left_contact
                    ),
                    bool(
                        self.latest_contact
                        .right_contact
                    ),
                )
            )

            cycle = WbcRuntimeCycleInput(
                input_ready=True,
                invalid_reason="",

                contact_mode=(
                    contact_mode
                ),

                mass_matrix=(
                    dynamics[
                        "M"
                    ]
                ),

                nonlinear_effects=(
                    dynamics[
                        "h"
                    ]
                ),

                selection_matrix=(
                    self.selection_matrix
                ),

                contact_jacobian=(
                    contact_result.jacobian
                ),

                contact_jdot_v=(
                    contact_result
                    .velocity_residual
                ),

                torque_limits=(
                    self.torque_limits
                ),

                contact_parameters=(
                    self.contact_parameters
                ),

                # Computation-only standing seed.
                #
                # No production walking/task reference is enabled here.
                desired_joint_acceleration=np.zeros(
                    LOGICAL_JOINT_COUNT,
                    dtype=float,
                ),

                additional_objectives=(),
            )

            result = (
                self.wbc_supervisor
                .supervise_cycle(
                    cycle
                )
            )

            self.last_solver_status = str(
                result.status
            )

            reference_valid = False
            trajectory_valid = False

            integrator = self.integrator

            if integrator is None:
                raise RuntimeError(
                    "integrator not initialized"
                )

            if result.accepted:
                self.qp_accepted_count += 1

                command_acceleration = (
                    extract_command_joint_acceleration(
                        result.generalized_acceleration,
                        self.command_to_v_index,
                    )
                )

                if (
                    self._last_cycle_time_ns
                    is None
                ):
                    step_result = (
                        integrator.hold(
                            status=(
                                "INITIAL_REFERENCE_HOLD"
                            )
                        )
                    )
                    reference_valid = True

                else:
                    dt_sec = (
                        (
                            now_ns
                            - self._last_cycle_time_ns
                        )
                        * 1.0e-9
                    )

                    if (
                        not math.isfinite(
                            dt_sec
                        )
                        or dt_sec <= 0.0
                        or dt_sec
                        > self.maximum_integrator_dt_sec
                    ):
                        step_result = (
                            integrator.hold(
                                status=(
                                    "INVALID_DT_HOLD"
                                )
                            )
                        )
                        reference_valid = False

                    else:
                        step_result = (
                            integrator.advance(
                                desired_acceleration=(
                                    command_acceleration
                                ),
                                dt_sec=dt_sec,
                                accepted_solution=True,
                            )
                        )
                        reference_valid = True

            else:
                step_result = (
                    integrator.hold(
                        status=str(
                            result.status
                        )
                    )
                )

                reference_valid = True

            trajectory = (
                self.trajectory_adapter
                .build_trajectory(
                    reference=(
                        step_result.reference
                    ),
                    time_from_start_sec=(
                        self.trajectory_horizon_sec
                    ),
                )
            )

            trajectory_valid = (
                self._trajectory_valid(
                    trajectory
                )
            )

            self._latest_validation_trajectory_valid = bool(
                trajectory_valid
            )

            if trajectory_valid:
                self._latest_validation_trajectory = trajectory

            if trajectory_valid:
                self.trajectory_built_count += 1

            transport_health = (
                TransportHealth(
                    layer04_motion_permitted=(
                        safety_decision.layer04_motion_permitted
                    ),
                    estop_clear=(
                        safety_decision.estop_clear
                    ),
                    controller_ready=(
                        controller_decision.controller_ready
                    ),
                    synchronized_state_ready=True,
                    wbc_supervisor_accepted=bool(
                        result.accepted
                    ),
                    wbc_fault_latched=bool(
                        result.fault_latched
                    ),
                    integrator_initialized=bool(
                        integrator.initialized
                    ),
                    reference_valid=bool(
                        reference_valid
                    ),
                    trajectory_valid=bool(
                        trajectory_valid
                    ),
                    pose_action_active=(
                        self.pose_action_active
                    ),
                )
            )

            decision = (
                self.transport_supervisor
                .evaluate(
                    requested_source=(
                        CommandSource.WBC
                    ),
                    health=(
                        transport_health
                    ),
                    wbc_entry_reinitialized=(
                        self._integrator_reset_this_cycle
                    ),
                )
            )

            if decision.status in (
                "WBC_ENTRY_HOLD",
                "WBC_REINITIALIZATION_REQUIRED",
            ):
                self._wbc_entry_reinitialization_pending = True

            self.last_transport_status = str(
                decision.status
            )

            self.last_transport_allowed = bool(
                decision.wbc_transport_allowed
            )

            if self.last_transport_allowed:
                self._wbc_entry_reinitialization_pending = False

            # Internal WBC transport authorization is permitted during
            # computation-only validation. Actuator publication remains
            # independently disabled and is validated at the ROS graph.

            self._last_cycle_time_ns = (
                now_ns
            )

            if result.accepted and trajectory_valid:
                self.last_status = (
                    "COMPUTATION_ONLY_OK"
                )

                self.last_reason = (
                    "live WBC cycle solved and JointTrajectory "
                    "constructed for computation-only validation"
                )

                self._publish_diagnostic(
                    level=(
                        DiagnosticStatus.OK
                    ),
                    message=(
                        self.last_reason
                    ),
                )

            else:
                self.last_status = str(
                    result.status
                )

                self.last_reason = str(
                    result.reason
                )

                self._publish_diagnostic(
                    level=(
                        DiagnosticStatus.WARN
                    ),
                    message=(
                        self.last_reason
                    ),
                )

        except Exception as error:
            self.last_status = (
                "COMPUTATION_BLOCKED"
            )

            self.last_reason = (
                f"{type(error).__name__}: "
                f"{error}"
            )

            self.last_transport_status = "COMPUTATION_BLOCKED"
            self.last_transport_allowed = False

            self._publish_diagnostic(
                level=(
                    DiagnosticStatus.ERROR
                ),
                message=(
                    self.last_reason
                ),
            )


def main(args=None) -> None:
    rclpy.init(
        args=args
    )

    node = None

    try:
        node = (
            WbcMujocoStandingValidationNode()
        )

        rclpy.spin(
            node
        )

    finally:
        if node is not None:
            node.destroy_node()

        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
