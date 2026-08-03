#!/usr/bin/env python3
"""ROS 2 configuration skeleton for the humanoid floating-base estimator.

Layer 03-03.23 adds temporal joint-state consistency validation. Consecutive
position changes are checked against elapsed sensor time and reported velocity
so encoder resets, mapping discontinuities and implausible joint jumps cannot
enter initialization or future floating-base kinematic reconstruction.

Why configuration is validated before interfaces are created
-------------------------------------------------------------
Frame IDs, topic names and timing limits define the meaning of every future
state estimate. If configuration is invalid, starting subscriptions or
publishing partial state would make the fault harder to isolate and could
produce an incorrect TF tree.

The constructor therefore follows this order:

1. Register the ROS node.
2. Declare startup-only parameters.
3. Load parameter overrides.
4. Validate the complete configuration.
5. Initialize estimator bookkeeping.
6. Create the synchronized-state subscription.
7. Log the accepted contract.

Safety boundary
---------------
This node estimates state only. It has no joint, actuator, effort, velocity,
position or torque command interface.
"""

from math import atan2, cos, isfinite, pi, sin, sqrt
from typing import Any, Dict, Final, List, Optional, Tuple

import rclpy
from rcl_interfaces.msg import ParameterDescriptor
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.qos import (
    QoSDurabilityPolicy,
    QoSHistoryPolicy,
    QoSProfile,
    QoSReliabilityPolicy,
)

from humanoid_state_estimation.floating_base_output import (
    OutputCovariancePolicy,
    build_floating_base_state,
)

from humanoid_state_estimation.kinematics import (
    Matrix4,
    forward_kinematics_for_joint_path,
    rigid_transform_quaternion_xyzw,
    rigid_transform_translation,
    invert_rigid_transform,
    maximum_matrix4_error,
    multiply_matrix4,
    validate_rigid_transform,
)

from humanoid_state_estimation.pose_fusion import (
    fuse_support_translation_and_orientation,
)

from humanoid_state_estimation.flight_mode_boundary import (
    evaluate_flight_boundary,
    evaluate_flight_landing_recovery,
)

from humanoid_state_estimation.contact_stream_recovery import (
    evaluate_contact_liveness,
    evaluate_contact_recovery,
    should_reset_support_anchors,
)

from humanoid_state_estimation.support_anchor_handover import (
    plan_support_transition,
    transform_translation_distance,
)

from humanoid_state_estimation.support_mode_qualification import (
    SUPPORT_DOUBLE,
    QualifiedSupportMode,
    qualify_contact_state,
    SUPPORT_FLIGHT,
    SUPPORT_LEFT,
    SUPPORT_RIGHT,
)

from humanoid_state_estimation.support_quality import (
    evaluate_fixed_double_support_quality,
)

from humanoid_state_estimation.velocity_estimation import (
    estimate_filtered_linear_velocity,
)

from humanoid_state_estimation.robot_model_contract import (
    RobotModelContract,
    load_robot_model_contract,
)

from humanoid_control_msgs.msg import ContactState, FloatingBaseState, HumanoidState


NODE_NAME: Final[str] = "humanoid_floating_base_estimator"

# The synchronized state is a high-rate, measurement-driven stream. A bounded
# queue handles short executor scheduling delays without allowing old state to
# accumulate indefinitely.
SYNCHRONIZED_STATE_QOS_DEPTH: Final[int] = 10
CONTACT_STATE_QOS_DEPTH: Final[int] = 10

# ASIMO v1 exposes 25 logical joints to the estimator. Every synchronized state
# must preserve that complete logical-joint contract.
EXPECTED_JOINT_COUNT: Final[int] = 25

# Repeated malformed input must be visible without flooding /rosout at the full
# sensor rate.
STRUCTURE_REJECTION_LOG_INTERVAL: Final[int] = 100

# ROS timestamps use integer seconds and nanoseconds.
NANOSECONDS_PER_SECOND: Final[int] = 1_000_000_000

# The message age fields are floating-point values, while source timestamps use
# integer nanoseconds. This tolerance permits only representation-level error.
TIMING_SELF_CONSISTENCY_TOLERANCE_SEC: Final[float] = 0.000001

# Each distinct timing rejection reason is logged on its first occurrence and
# then every 100 repetitions.
TIMING_REJECTION_LOG_INTERVAL: Final[int] = 100

# Internal initialization phases. These are deliberately separate from the
# public FloatingBaseState estimator-mode constants.
INITIALIZATION_PHASE_WAITING_FOR_VALID_INPUT: Final[int] = 0
INITIALIZATION_PHASE_COLLECTING_SAMPLES: Final[int] = 1
INITIALIZATION_PHASE_ODOM_ORIGIN_ESTABLISHED: Final[int] = 2
INITIALIZATION_PHASE_RESETTING: Final[int] = 3

# Canonical project-wide IMU contract. Hardware-specific drivers must normalize
# raw sensor output before it reaches the synchronized HumanoidState interface.
SUPPORTED_IMU_AXIS_CONVENTION: Final[str] = (
    "x_forward_y_left_z_up"
)

SUPPORTED_IMU_ORIENTATION_SEMANTICS: Final[str] = (
    "imu_to_reference"
)

IMU_CONTRACT_REJECTION_LOG_INTERVAL: Final[int] = 100

# Quaternion rejections are logged on the first occurrence of each distinct
# reason and then every 100 repetitions of that same reason.
QUATERNION_REJECTION_LOG_INTERVAL: Final[int] = 100

# A much smaller threshold than the configured correction tolerance is used
# only to count whether a normalization correction was numerically necessary.
QUATERNION_CORRECTION_REPORT_EPSILON: Final[float] = 1.0e-12

GYROSCOPE_REJECTION_LOG_INTERVAL: Final[int] = 100

# Rates below this magnitude produce an identity incremental quaternion.
GYROSCOPE_SMALL_RATE_EPSILON_RADPS: Final[float] = 1.0e-12

ACCELEROMETER_REJECTION_LOG_INTERVAL: Final[int] = 100

JOINT_NUMERICAL_REJECTION_LOG_INTERVAL: Final[int] = 100
JOINT_EFFORT_REJECTION_LOG_INTERVAL: Final[int] = 100
JOINT_CONTINUITY_REJECTION_LOG_INTERVAL: Final[int] = 100

EFFORT_FEEDBACK_QUALITY_UNAVAILABLE: Final[float] = 0.0
EFFORT_FEEDBACK_QUALITY_COMPLETE: Final[float] = 1.0

# Values below this threshold are stored and logged as positive zero. This
# prevents IEEE-754 signed zero from creating misleading diagnostic failures.
VECTOR_ZERO_EPSILON: Final[float] = 1.0e-12


# Each entry contains:
#
#   parameter name
#   default value
#   human-readable parameter purpose
#
# Parameters are declared read-only because changing frame ownership, timing
# limits or estimator gates midway through one filter epoch could make the
# internal state inconsistent with its published interface.
PARAMETER_DEFINITIONS: Final[Tuple[Tuple[str, Any, str], ...]] = (
    (
        "odom_frame_id",
        "odom",
        "Continuous local-motion reference frame.",
    ),
    (
        "base_footprint_frame_id",
        "base_footprint",
        "Gravity-aligned planar humanoid base frame.",
    ),
    (
        "pelvis_frame_id",
        "pelvis_link",
        "Physical floating root of the articulated URDF.",
    ),
    (
        "imu_frame_id",
        "pelvis_imu_link",
        "Rigid pelvis IMU frame used by the estimator.",
    ),
    (
        "imu_axis_convention",
        SUPPORTED_IMU_AXIS_CONVENTION,
        "Canonical body-axis convention of synchronized IMU values.",
    ),
    (
        "imu_orientation_semantics",
        SUPPORTED_IMU_ORIENTATION_SEMANTICS,
        "Direction represented by pelvis_orientation.",
    ),
    (
        "left_foot_frame_id",
        "left_ankle_roll_link",
        "Canonical left support-link endpoint.",
    ),
    (
        "right_foot_frame_id",
        "right_ankle_roll_link",
        "Canonical right support-link endpoint.",
    ),
    (
        "robot_model_package",
        "humanoid_description",
        "ROS package containing the canonical kinematic Xacro.",
    ),
    (
        "robot_model_xacro_relative_path",
        "urdf/asimov/asimov.urdf.xacro",
        "Canonical Xacro path relative to the package share.",
    ),
    (
        "robot_model_expected_root_link",
        "pelvis_link",
        "Required root link of the canonical robot tree.",
    ),
    (
        "robot_model_minimum_link_count",
        26,
        "Minimum accepted number of model links.",
    ),
    (
        "robot_model_minimum_movable_joint_count",
        25,
        "Minimum accepted number of movable model joints.",
    ),
    (
        "require_all_state_joints_in_model",
        True,
        "Require every state joint to exist as a movable model joint.",
    ),
    (
        "imu_mount_contract_mode",
        "simulation_identity",
        "Rigid pelvis-to-IMU mounting-contract mode.",
    ),
    (
        "imu_mount_parent_frame_id",
        "pelvis_link",
        "Parent frame of the rigid pelvis IMU mount.",
    ),
    (
        "imu_mount_translation_xyz_m",
        [0.0, 0.0, 0.0],
        "Pelvis-to-IMU translation in metres.",
    ),
    (
        "imu_mount_rotation_rpy_rad",
        [0.0, 0.0, 0.0],
        "Pelvis-to-IMU fixed roll, pitch and yaw.",
    ),
    (
        "contact_state_max_age_sec",
        0.150,
        "Maximum accepted ContactState source age.",
    ),
    (
        "contact_state_max_source_skew_sec",
        0.020,
        "Maximum ContactState/HumanoidState source skew.",
    ),
    (
        "contact_state_min_confidence",
        0.60,
        "Minimum confidence for a declared support contact.",
    ),
    (
        "contact_state_required_candidate_samples",
        5,
        "Minimum upstream support candidate persistence.",
    ),
    (
        "support_mode_policy",
        "dynamic_support_with_handover",
        "Operational policy for qualified support modes.",
    ),
    (
        "support_handover_maximum_pelvis_jump_m",
        0.010,
        "Maximum pelvis-position jump during support handover.",
    ),
    (
        "support_handover_require_double_support_transition",
        True,
        "Require double support between opposite single-support modes.",
    ),
    (
        "contact_state_max_receipt_age_sec",
        0.150,
        "Maximum local receipt age of the cached ContactState.",
    ),
    (
        "contact_recovery_required_consecutive_samples",
        5,
        "Fresh consecutive ContactState samples required after dropout.",
    ),
    (
        "contact_recovery_require_double_support",
        True,
        "Require qualified double support for dropout recovery.",
    ),
    (
        "contact_dropout_anchor_reset_sec",
        0.500,
        "Dropout duration that invalidates persistent foot anchors.",
    ),
    (
        "flight_mode_policy",
        "orientation_only_hold_translation",
        "Flight-mode inertial-propagation policy.",
    ),
    (
        "flight_landing_required_consecutive_samples",
        5,
        "Fresh landing samples required after flight.",
    ),
    (
        "flight_landing_require_double_support",
        True,
        "Require double support before leaving flight suspension.",
    ),
    (
        "flight_invalidate_support_anchors",
        True,
        "Invalidate persistent foot anchors when flight begins.",
    ),
    (
        "pose_fusion_mode",
        "support_translation_propagated_orientation",
        "Ownership policy for complete pelvis pose fusion.",
    ),
    (
        "pose_fusion_orientation_source",
        "propagated_imu_local_odom",
        "Orientation source used by the pelvis pose fusion.",
    ),
    (
        "pose_fusion_maximum_orientation_step_rad",
        0.350,
        "Maximum consecutive fused orientation angular step.",
    ),
    (
        "pose_fusion_require_gyro_bias_valid",
        True,
        "Require calibrated gyroscope bias before pose fusion.",
    ),
    (
        "pose_discontinuity_maximum_translation_step_m",
        0.080,
        "Maximum consecutive fused pelvis translation step.",
    ),
    (
        "support_quality_mode",
        "initial_double_support",
        "Support-constraint quality-monitoring policy.",
    ),
    (
        "maximum_support_anchor_matrix_error",
        1.0e-8,
        "Maximum support-anchor closure matrix error.",
    ),
    (
        "maximum_bilateral_pelvis_disagreement_m",
        0.020,
        "Maximum left/right pelvis reconstruction disagreement.",
    ),
    (
        "pelvis_velocity_minimum_dt_sec",
        0.001,
        "Minimum support-position derivative interval.",
    ),
    (
        "pelvis_velocity_maximum_dt_sec",
        0.100,
        "Maximum support-position derivative interval.",
    ),
    (
        "pelvis_velocity_filter_alpha",
        0.25,
        "Support-constrained pelvis-velocity filter alpha.",
    ),
    (
        "maximum_pelvis_linear_speed_mps",
        3.0,
        "Maximum accepted raw pelvis linear speed.",
    ),
    (
        "maximum_pelvis_linear_acceleration_mps2",
        10.0,
        "Maximum accepted pelvis linear acceleration.",
    ),
    (
        "support_anchor_mode",
        "dynamic_contact_handover",
        "Support-foot anchoring policy.",
    ),
    (
        "initial_support_foot",
        "left",
        "Initial fixed support foot: left or right.",
    ),
    (
        "synchronized_state_topic",
        "/humanoid/state/synchronized",
        "Validated joint and pelvis-IMU input from Layer 03-01.",
    ),
    (
        "floating_base_state_topic",
        "/humanoid/state/floating_base",
        "Canonical Layer 03-03 state output topic.",
    ),
    (
        "odom_topic",
        "/odom",
        "Standard local odometry output topic.",
    ),
    (
        "contact_state_topic",
        "/humanoid/state/contact",
        "Future Layer 03-04 contact-state input topic.",
    ),
    (
        "external_odom_topic",
        "/humanoid/state/external_odom",
        "Optional external local-motion observation topic.",
    ),
    (
        "diagnostics_topic",
        "/diagnostics",
        "Estimator health and diagnostics output topic.",
    ),
    (
        "nominal_update_rate_hz",
        100.0,
        "Expected measurement-driven estimator update rate.",
    ),
    (
        "max_joint_state_age_sec",
        0.05,
        "Maximum accepted joint-state age.",
    ),
    (
        "max_imu_age_sec",
        0.03,
        "Maximum accepted pelvis-IMU age.",
    ),
    (
        "max_contact_state_age_sec",
        0.10,
        "Maximum accepted contact-state age.",
    ),
    (
        "max_external_odom_age_sec",
        0.20,
        "Maximum accepted external-odometry age.",
    ),
    (
        "max_joint_imu_skew_sec",
        0.02,
        "Maximum accepted joint-to-IMU timestamp skew.",
    ),
    (
        "max_propagation_dt_sec",
        0.05,
        "Maximum accepted one-step propagation interval.",
    ),
    (
        "max_unaided_velocity_sec",
        0.50,
        "Maximum unaided propagation time for valid velocity.",
    ),
    (
        "max_unaided_position_sec",
        2.00,
        "Maximum unaided propagation time for valid position.",
    ),
    (
        "backward_time_tolerance_sec",
        0.000001,
        "Negative time tolerance before a new epoch is required.",
    ),
    (
        "initialization_timeout_sec",
        5.0,
        "Maximum allowed initialization duration.",
    ),
    (
        "initialization_sample_count",
        20,
        "Number of accepted samples required for initialization.",
    ),
    (
        "joint_position_max_abs_rad",
        6.5,
        "Global absolute joint-position corruption guard.",
    ),
    (
        "joint_velocity_max_abs_radps",
        50.0,
        "Global absolute joint-velocity plausibility guard.",
    ),
    (
        "joint_effort_max_abs_nm",
        1000.0,
        "Global absolute declared-valid joint-effort guard.",
    ),
    (
        "joint_continuity_max_dt_sec",
        0.05,
        "Maximum interval over which joint continuity is verified.",
    ),
    (
        "joint_position_step_margin_rad",
        0.05,
        "Margin added to the velocity-derived position-step limit.",
    ),
    (
        "joint_velocity_consistency_abs_tolerance_rad",
        0.05,
        "Absolute joint position-versus-velocity residual tolerance.",
    ),
    (
        "joint_velocity_consistency_relative_tolerance",
        0.25,
        "Relative joint position-versus-velocity residual tolerance.",
    ),
    (
        "gyro_bias_sample_count",
        400,
        "Stationary gyroscope samples required for bias calibration.",
    ),
    (
        "gyro_bias_max_joint_speed_radps",
        0.05,
        "Maximum joint speed admitted during gyroscope calibration.",
    ),
    (
        "gyro_bias_max_angular_speed_radps",
        0.05,
        "Maximum gyro-vector magnitude admitted during calibration.",
    ),
    (
        "gyro_bias_max_stddev_radps",
        0.005,
        "Maximum accepted per-axis gyroscope bias standard deviation.",
    ),
    (
        "gyro_max_abs_rate_radps",
        20.0,
        "Maximum physically accepted raw gyroscope component.",
    ),
    (
        "gravity_mps2",
        9.80665,
        "Gravity magnitude used by local inertial processing.",
    ),
    (
        "accelerometer_max_abs_component_mps2",
        100.0,
        "Maximum physically accepted accelerometer component.",
    ),
    (
        "accelerometer_stationary_norm_tolerance_mps2",
        0.75,
        "Specific-force magnitude tolerance for gravity correction.",
    ),
    (
        "accelerometer_roll_pitch_correction_gain",
        0.02,
        "Complementary correction gain for roll and pitch.",
    ),
    (
        "accelerometer_correction_max_angular_speed_radps",
        0.50,
        "Maximum angular speed admitted for gravity correction.",
    ),
    (
        "accelerometer_correction_max_joint_speed_radps",
        0.50,
        "Maximum joint speed admitted for gravity correction.",
    ),
    (
        "quaternion_min_norm",
        0.000001,
        "Minimum norm accepted before quaternion normalization.",
    ),
    (
        "quaternion_normalization_tolerance",
        0.001,
        "Maximum unit-norm error accepted for normal correction.",
    ),
    (
        "root_reconstruction_position_tolerance_m",
        0.000001,
        "Maximum root-transform translation reconstruction error.",
    ),
    (
        "root_reconstruction_angle_tolerance_rad",
        0.000001,
        "Maximum root-transform orientation reconstruction error.",
    ),
    (
        "covariance_symmetry_tolerance",
        0.000000001,
        "Maximum accepted covariance asymmetry.",
    ),
    (
        "covariance_negative_eigenvalue_tolerance",
        0.000000001,
        "Magnitude of accepted negative covariance roundoff.",
    ),
    (
        "position_covariance_limit_m2",
        1.0,
        "Position variance ceiling for valid local position.",
    ),
    (
        "velocity_covariance_limit_m2ps2",
        1.0,
        "Linear-velocity variance ceiling for valid velocity.",
    ),
    (
        "heading_covariance_limit_rad2",
        0.25,
        "Heading variance ceiling for valid heading.",
    ),
    (
        "enable_contact_aiding",
        True,
        "Enable future stationary-support corrections.",
    ),
    (
        "contact_confidence_threshold",
        0.70,
        "Minimum contact confidence considered for support.",
    ),
    (
        "support_velocity_residual_limit_mps",
        0.08,
        "Maximum stationary-foot velocity residual.",
    ),
    (
        "support_position_residual_limit_m",
        0.04,
        "Maximum stationary-foot anchor-position residual.",
    ),
    (
        "double_support_consistency_limit_m",
        0.04,
        "Maximum accepted left/right support inconsistency.",
    ),
    (
        "anchor_switch_debounce_sec",
        0.05,
        "Minimum stable duration before support-anchor switching.",
    ),
    (
        "enable_external_odom",
        False,
        "Enable future visual, LiDAR or other external odometry.",
    ),
    (
        "external_odom_position_gate_m",
        0.50,
        "Maximum external position innovation accepted.",
    ),
    (
        "external_odom_yaw_gate_rad",
        0.50,
        "Maximum external heading innovation accepted.",
    ),
    (
        "publish_floating_base_state",
        True,
        "Enable the future canonical state publisher.",
    ),
    (
        "publish_odom",
        True,
        "Enable the future standard odometry publisher.",
    ),
    (
        "publish_tf",
        True,
        "Enable the future Layer 03-03 root TF broadcaster.",
    ),
    (
        "publish_diagnostics",
        True,
        "Enable the future estimator diagnostic publisher.",
    ),
    (
        "ground_truth_bypass_enabled",
        False,
        "Use simulator truth only for explicit interface testing.",
    ),
    (
        "reset_odom_origin_on_epoch",
        True,
        "Select a new local odom origin after a full epoch reset.",
    ),
    (
        "floating_base_pose_position_stddev_m",
        0.02,
        "Initial FloatingBaseState pose position standard deviation.",
    ),
    (
        "floating_base_pose_orientation_stddev_rad",
        0.03,
        "Initial FloatingBaseState pose orientation standard deviation.",
    ),
    (
        "floating_base_linear_velocity_stddev_mps",
        0.05,
        "Initial FloatingBaseState linear velocity standard deviation.",
    ),
    (
        "floating_base_angular_velocity_stddev_radps",
        0.02,
        "Initial FloatingBaseState angular velocity standard deviation.",
    ),
)


class HumanoidFloatingBaseEstimator(Node):
    """Configuration-aware shell for the floating-base estimator."""

    def __init__(self) -> None:
        """Construct the node and validate all startup configuration."""

        super().__init__(NODE_NAME)

        self._declare_estimator_parameters()
        self._config: Dict[str, Any] = self._load_configuration()
        self._validate_configuration()
        self._load_robot_model_contract()

        # Epoch zero is the first continuous estimator history.
        self._epoch: int = 0

        # Sequence advances only after a complete future canonical state passes
        # validation. Startup does not itself create an accepted state.
        self._next_sequence: int = 0

        self._estimator_mode: int = FloatingBaseState.MODE_UNINITIALIZED
        self._status_code: int = FloatingBaseState.STATUS_WAITING_FOR_INPUT
        self._status_reason: str = (
            "configuration accepted; waiting for structurally valid "
            "synchronized state"
        )

        # These counters describe input-interface activity only. They are not
        # accepted floating-base state sequence numbers. `_next_sequence` must
        # remain unchanged until every required estimator gate passes.
        self._received_state_count: int = 0
        self._structurally_valid_state_count: int = 0
        self._structurally_rejected_state_count: int = 0

        self._last_received_state: Optional[HumanoidState] = None
        self._last_structurally_valid_state: Optional[HumanoidState] = None
        self._last_structure_rejection_reason: str = ""

        # Count each deterministic rejection reason independently.
        #
        # This allows the first occurrence of every new fault type to be
        # reported immediately while repeated identical faults remain
        # rate-limited.
        self._structure_rejection_reason_counts: Dict[str, int] = {}

        # The first structurally valid message establishes the array order
        # expected for the remainder of this process. The exact names will be
        # checked against the URDF when the kinematic model is loaded later.
        self._canonical_joint_names: Optional[Tuple[str, ...]] = None

        # Timing counters remain separate from structural counters and from the
        # future accepted floating-base sequence.
        self._timing_valid_state_count: int = 0
        self._timing_rejected_state_count: int = 0

        self._last_timing_valid_state: Optional[HumanoidState] = None
        self._last_timing_rejection_reason: str = ""
        self._timing_rejection_reason_counts: Dict[str, int] = {}

        # These values are updated only after a message passes every timing
        # check. Rejected messages must never advance the timing baseline.
        self._last_timing_valid_header_ns: Optional[int] = None
        self._last_timing_valid_joint_ns: Optional[int] = None
        self._last_timing_valid_imu_ns: Optional[int] = None
        self._last_timing_valid_source_sequence: Optional[int] = None

        # Sequence gaps are permitted with BEST_EFFORT transport but recorded.
        self._source_sequence_gap_count: int = 0
        self._source_sequence_gap_event_count: int = 0

        # This latch is true only while an epoch transition is being handled.
        # Normal callbacks must not advance the old history during that window.
        self._time_reset_pending: bool = False

        # Lifetime number of successfully completed epoch transitions.
        self._epoch_reset_count: int = 0

        # Counts timing-valid inputs admitted during the current epoch only.
        self._epoch_timing_valid_state_count: int = 0

        # Missing source messages recorded during the current epoch.
        self._epoch_source_sequence_gap_count: int = 0

        # Diagnostic record of the most recently completed epoch transition.
        self._last_epoch_reset_reason: str = ""
        self._last_epoch_reset_previous_header_ns: Optional[int] = None
        self._last_epoch_reset_trigger_header_ns: Optional[int] = None

        # The future odometry implementation consumes this flag before
        # publishing any pose in the new epoch.
        self._odom_origin_reset_required: bool = False

        #######################################################################
        # IMU FRAME AND AXIS CONTRACT
        #######################################################################

        self._imu_contract_valid_state_count: int = 0
        self._imu_contract_rejected_state_count: int = 0

        self._last_imu_contract_valid_state: Optional[
            HumanoidState
        ] = None

        self._last_imu_contract_rejection_reason: str = ""

        self._imu_contract_rejection_reason_counts: Dict[
            str,
            int,
        ] = {}

        #######################################################################
        # JOINT POSITION AND VELOCITY NUMERICAL VALIDATION
        #######################################################################

        self._joint_numerically_valid_state_count: int = 0
        self._joint_numerically_rejected_state_count: int = 0

        self._last_joint_numerical_rejection_reason: str = ""

        self._joint_numerical_rejection_reason_counts: Dict[
            str,
            int,
        ] = {}

        self._latest_valid_joint_positions_rad: Optional[
            Tuple[float, ...]
        ] = None

        self._latest_valid_joint_velocities_radps: Optional[
            Tuple[float, ...]
        ] = None

        self._latest_valid_joint_names: Optional[
            Tuple[str, ...]
        ] = None

        #######################################################################
        # JOINT TEMPORAL CONTINUITY AND VELOCITY CONSISTENCY
        #######################################################################

        self._joint_continuity_verified_state_count: int = 0
        self._joint_continuity_rebaseline_count: int = 0
        self._joint_discontinuity_rejected_state_count: int = 0

        self._last_joint_discontinuity_rejection_reason: str = ""

        self._joint_discontinuity_rejection_reason_counts: Dict[
            str,
            int,
        ] = {}

        self._joint_continuity_baseline_positions_rad: Optional[
            Tuple[float, ...]
        ] = None

        self._joint_continuity_baseline_velocities_radps: Optional[
            Tuple[float, ...]
        ] = None

        self._joint_continuity_baseline_header_ns: Optional[
            int
        ] = None

        self._joint_continuity_baseline_source_sequence: Optional[
            int
        ] = None

        self._last_joint_continuity_max_step_rad: float = 0.0
        self._last_joint_continuity_max_residual_rad: float = 0.0

        #######################################################################
        # PELVIS-TO-FOOT FORWARD KINEMATICS
        #######################################################################

        self._forward_kinematics_valid_state_count: int = 0
        self._forward_kinematics_rejected_state_count: int = 0

        self._last_forward_kinematics_rejection_reason: str = ""

        self._current_forward_kinematics_valid: bool = False
        self._current_forward_kinematics_header_ns: Optional[int] = None

        self._current_pelvis_to_left_foot_transform: Optional[
            Matrix4
        ] = None

        self._current_pelvis_to_right_foot_transform: Optional[
            Matrix4
        ] = None

        self._current_left_foot_translation_pelvis_m: Optional[
            Tuple[float, float, float]
        ] = None

        self._current_right_foot_translation_pelvis_m: Optional[
            Tuple[float, float, float]
        ] = None

        self._current_left_foot_quaternion_pelvis_xyzw: Optional[
            Tuple[float, float, float, float]
        ] = None

        self._current_right_foot_quaternion_pelvis_xyzw: Optional[
            Tuple[float, float, float, float]
        ] = None

        #######################################################################
        # INITIAL FIXED SUPPORT-FOOT ANCHOR
        #######################################################################

        self._support_anchor_mode: str = str(
            self._config["support_anchor_mode"]
        )

        self._initial_support_foot: str = str(
            self._config["initial_support_foot"]
        )

        self._support_anchor_initialized: bool = False
        self._support_anchor_foot: Optional[str] = None

        self._odom_to_support_anchor_transform: Optional[
            Matrix4
        ] = None

        self._support_anchor_initialized_header_ns: Optional[
            int
        ] = None

        self._current_support_translation_valid: bool = False

        self._current_support_to_pelvis_transform: Optional[
            Matrix4
        ] = None

        self._current_odom_to_pelvis_kinematic_transform: Optional[
            Matrix4
        ] = None

        self._current_pelvis_position_odom_m: Optional[
            Tuple[float, float, float]
        ] = None

        self._support_translation_valid_state_count: int = 0
        self._support_translation_rejected_state_count: int = 0

        self._last_support_translation_rejection_reason: str = ""

        #######################################################################
        # SUPPORT-CONSTRAINED PELVIS LINEAR VELOCITY
        #######################################################################

        self._pelvis_velocity_minimum_dt_sec: float = float(
            self._config[
                "pelvis_velocity_minimum_dt_sec"
            ]
        )

        self._pelvis_velocity_maximum_dt_sec: float = float(
            self._config[
                "pelvis_velocity_maximum_dt_sec"
            ]
        )

        self._pelvis_velocity_filter_alpha: float = float(
            self._config[
                "pelvis_velocity_filter_alpha"
            ]
        )

        self._maximum_pelvis_linear_speed_mps: float = float(
            self._config[
                "maximum_pelvis_linear_speed_mps"
            ]
        )

        self._maximum_pelvis_linear_acceleration_mps2: float = float(
            self._config[
                "maximum_pelvis_linear_acceleration_mps2"
            ]
        )

        self._pelvis_velocity_baseline_initialized: bool = False

        self._previous_pelvis_position_odom_m: Optional[
            Tuple[float, float, float]
        ] = None

        self._previous_pelvis_position_header_ns: Optional[
            int
        ] = None

        self._previous_filtered_pelvis_velocity_odom_mps: Optional[
            Tuple[float, float, float]
        ] = None

        self._current_pelvis_velocity_valid: bool = False

        self._current_pelvis_linear_velocity_raw_odom_mps: Optional[
            Tuple[float, float, float]
        ] = None

        self._current_pelvis_linear_velocity_odom_mps: Optional[
            Tuple[float, float, float]
        ] = None

        self._current_pelvis_velocity_dt_sec: Optional[float] = None
        self._current_pelvis_linear_speed_mps: Optional[float] = None

        self._pelvis_velocity_baseline_state_count: int = 0
        self._pelvis_velocity_valid_state_count: int = 0
        self._pelvis_velocity_rejected_state_count: int = 0

        self._last_pelvis_velocity_rejection_reason: str = ""

        #######################################################################
        # FIXED DOUBLE-SUPPORT QUALITY
        #######################################################################

        self._support_quality_mode: str = str(
            self._config[
                "support_quality_mode"
            ]
        )

        self._maximum_support_anchor_matrix_error: float = float(
            self._config[
                "maximum_support_anchor_matrix_error"
            ]
        )

        self._maximum_bilateral_pelvis_disagreement_m: float = float(
            self._config[
                "maximum_bilateral_pelvis_disagreement_m"
            ]
        )

        self._opposite_anchor_foot: Optional[str] = None

        self._odom_to_opposite_foot_anchor_transform: Optional[
            Matrix4
        ] = None

        self._current_support_quality_valid: bool = False

        self._current_support_anchor_matrix_error: Optional[
            float
        ] = None

        self._current_bilateral_pelvis_disagreement_m: Optional[
            float
        ] = None

        self._current_support_quality_score: Optional[
            float
        ] = None

        self._current_opposite_anchor_pelvis_position_odom_m: Optional[
            Tuple[float, float, float]
        ] = None

        self._support_quality_valid_state_count: int = 0
        self._support_quality_rejected_state_count: int = 0

        self._last_support_quality_rejection_reason: str = ""

        #######################################################################
        # CONTACT-STATE CACHE AND SUPPORT-MODE QUALIFICATION
        #######################################################################

        self._contact_state_max_age_sec: float = float(
            self._config[
                "contact_state_max_age_sec"
            ]
        )

        self._contact_state_max_source_skew_sec: float = float(
            self._config[
                "contact_state_max_source_skew_sec"
            ]
        )

        self._contact_state_min_confidence: float = float(
            self._config[
                "contact_state_min_confidence"
            ]
        )

        self._contact_state_required_candidate_samples: int = int(
            self._config[
                "contact_state_required_candidate_samples"
            ]
        )

        self._support_mode_policy: str = str(
            self._config[
                "support_mode_policy"
            ]
        )

        self._latest_contact_state: Optional[
            ContactState
        ] = None

        self._latest_contact_state_sequence: Optional[int] = None
        self._latest_contact_state_receipt_ns: Optional[int] = None

        self._contact_state_received_count: int = 0
        self._contact_state_cached_count: int = 0
        self._contact_state_rejected_count: int = 0
        self._contact_state_out_of_order_count: int = 0

        self._current_support_mode_qualified: bool = False

        self._current_qualified_support_mode: Optional[
            QualifiedSupportMode
        ] = None

        self._current_support_mode: Optional[int] = None
        self._current_support_mode_name: Optional[str] = None

        self._current_support_mode_operational: bool = False

        self._support_mode_valid_state_count: int = 0
        self._support_mode_rejected_state_count: int = 0
        self._support_mode_held_state_count: int = 0

        self._last_support_mode_rejection_reason: str = ""
        self._last_support_mode_hold_reason: str = ""

        #######################################################################
        # CONTINUITY-SAFE DYNAMIC SUPPORT-ANCHOR HANDOVER
        #######################################################################

        self._support_handover_maximum_pelvis_jump_m: float = float(
            self._config[
                "support_handover_maximum_pelvis_jump_m"
            ]
        )

        self._support_handover_require_double_support_transition: bool = bool(
            self._config[
                "support_handover_require_double_support_transition"
            ]
        )

        self._active_support_mode: Optional[int] = None
        self._active_support_foot: Optional[str] = None

        self._last_accepted_odom_to_pelvis_transform: Optional[
            Matrix4
        ] = None

        self._current_support_transition_name: str = ""
        self._current_support_handover_performed: bool = False

        self._current_support_handover_pelvis_jump_m: Optional[
            float
        ] = None

        self._support_mode_transition_count: int = 0
        self._support_anchor_handover_count: int = 0
        self._support_anchor_handover_rejected_count: int = 0

        self._single_support_reconstruction_count: int = 0
        self._double_support_reconstruction_count: int = 0
        self._single_support_quality_bypass_count: int = 0

        self._last_support_handover_rejection_reason: str = ""

        #######################################################################
        # CONTACT-STREAM LIVENESS, DROPOUT AND RECOVERY
        #######################################################################

        self._contact_state_max_receipt_age_sec: float = float(
            self._config[
                "contact_state_max_receipt_age_sec"
            ]
        )

        self._contact_recovery_required_consecutive_samples: int = int(
            self._config[
                "contact_recovery_required_consecutive_samples"
            ]
        )

        self._contact_recovery_require_double_support: bool = bool(
            self._config[
                "contact_recovery_require_double_support"
            ]
        )

        self._contact_dropout_anchor_reset_sec: float = float(
            self._config[
                "contact_dropout_anchor_reset_sec"
            ]
        )

        self._contact_stream_in_dropout: bool = False
        self._contact_dropout_start_ns: Optional[int] = None

        self._contact_recovery_sample_count: int = 0

        self._last_contact_recovery_sequence: Optional[
            int
        ] = None

        self._contact_dropout_anchor_reset_performed: bool = False

        self._current_contact_stream_live: bool = False

        self._current_contact_receipt_age_sec: Optional[
            float
        ] = None

        self._current_contact_source_skew_sec: Optional[
            float
        ] = None

        self._current_contact_recovery_pending: bool = False

        self._contact_dropout_count: int = 0
        self._contact_recovery_count: int = 0
        self._contact_recovery_hold_count: int = 0

        self._contact_dropout_anchor_reset_count: int = 0

        self._last_contact_dropout_reason: str = ""
        self._last_contact_recovery_reason: str = ""

        #######################################################################
        # FLIGHT-MODE SUSPENSION AND LANDING RECOVERY
        #######################################################################

        self._flight_mode_policy: str = str(
            self._config[
                "flight_mode_policy"
            ]
        )

        self._flight_landing_required_consecutive_samples: int = int(
            self._config[
                "flight_landing_required_consecutive_samples"
            ]
        )

        self._flight_landing_require_double_support: bool = bool(
            self._config[
                "flight_landing_require_double_support"
            ]
        )

        self._flight_invalidate_support_anchors: bool = bool(
            self._config[
                "flight_invalidate_support_anchors"
            ]
        )

        self._flight_mode_active: bool = False
        self._flight_entry_ns: Optional[int] = None

        self._flight_hold_odom_to_pelvis_transform: Optional[
            Matrix4
        ] = None

        self._flight_hold_pelvis_position_odom_m: Optional[
            Vector3
        ] = None

        self._flight_landing_sample_count: int = 0

        self._last_flight_landing_sequence: Optional[
            int
        ] = None

        self._flight_anchor_invalidation_performed: bool = False

        self._current_flight_boundary_active: bool = False
        self._current_flight_orientation_allowed: bool = False
        self._current_flight_translation_suspended: bool = False
        self._current_flight_linear_velocity_suspended: bool = False

        self._flight_entry_count: int = 0
        self._flight_hold_state_count: int = 0
        self._flight_recovery_count: int = 0
        self._flight_recovery_hold_count: int = 0
        self._flight_anchor_invalidation_count: int = 0

        self._last_flight_reason: str = ""
        self._last_flight_recovery_reason: str = ""

        #######################################################################
        # PELVIS ORIENTATION AND SUPPORT-TRANSLATION FUSION
        #######################################################################

        self._pose_fusion_mode: str = str(
            self._config[
                "pose_fusion_mode"
            ]
        )

        self._pose_fusion_orientation_source: str = str(
            self._config[
                "pose_fusion_orientation_source"
            ]
        )

        self._pose_fusion_maximum_orientation_step_rad: float = float(
            self._config[
                "pose_fusion_maximum_orientation_step_rad"
            ]
        )

        self._pose_fusion_require_gyro_bias_valid: bool = bool(
            self._config[
                "pose_fusion_require_gyro_bias_valid"
            ]
        )

        self._pose_discontinuity_maximum_translation_step_m: float = float(
            self._config[
                "pose_discontinuity_maximum_translation_step_m"
            ]
        )

        self._current_pose_fusion_valid: bool = False

        self._current_odom_to_pelvis_fused_transform: Optional[
            Matrix4
        ] = None

        self._current_fused_pelvis_position_odom_m: Optional[
            Vector3
        ] = None

        self._current_fused_pelvis_orientation_odom_xyzw: Optional[
            Tuple[float, float, float, float]
        ] = None

        self._current_pose_fusion_orientation_step_rad: Optional[
            float
        ] = None

        self._current_pose_fusion_quaternion_input_norm: Optional[
            float
        ] = None

        self._current_pose_fusion_quaternion_correction: Optional[
            float
        ] = None

        self._previous_fused_pelvis_orientation_odom_xyzw: Optional[
            Tuple[float, float, float, float]
        ] = None

        self._previous_pose_fusion_header_ns: Optional[int] = None

        self._previous_fused_pelvis_position_odom_m: Optional[
            Vector3
        ] = None

        self._current_pose_discontinuity_translation_step_m: Optional[
            float
        ] = None

        self._pose_fusion_valid_state_count: int = 0
        self._pose_fusion_wait_state_count: int = 0
        self._pose_fusion_rejected_state_count: int = 0
        self._pose_fusion_baseline_reset_count: int = 0
        self._pose_discontinuity_reset_count: int = 0

        self._last_pose_fusion_rejection_reason: str = ""

        #######################################################################
        # OPTIONAL JOINT EFFORT AND ACTUATOR-FEEDBACK QUALITY
        #######################################################################

        self._joint_effort_available_state_count: int = 0
        self._joint_effort_unavailable_state_count: int = 0
        self._joint_effort_rejected_state_count: int = 0

        self._last_joint_effort_rejection_reason: str = ""

        self._joint_effort_rejection_reason_counts: Dict[
            str,
            int,
        ] = {}

        self._latest_valid_joint_efforts_nm: Optional[
            Tuple[float, ...]
        ] = None

        self._actuator_effort_feedback_quality: float = (
            EFFORT_FEEDBACK_QUALITY_UNAVAILABLE
        )

        self._effort_unavailable_contract_logged: bool = False

        #######################################################################
        # GYROSCOPE VALIDATION, BIAS AND ORIENTATION PROPAGATION
        #######################################################################

        self._gyroscope_valid_state_count: int = 0
        self._gyroscope_rejected_state_count: int = 0

        self._last_gyroscope_rejection_reason: str = ""

        self._gyroscope_rejection_reason_counts: Dict[
            str,
            int,
        ] = {}

        self._latest_valid_angular_velocity_imu_radps: Optional[
            Tuple[float, float, float]
        ] = None

        self._latest_bias_corrected_angular_velocity_imu_radps: Optional[
            Tuple[float, float, float]
        ] = None

        self._gyro_bias_samples: List[
            Tuple[float, float, float]
        ] = []

        self._gyro_bias_valid: bool = False

        self._gyro_bias_radps: Tuple[float, float, float] = (
            0.0,
            0.0,
            0.0,
        )

        self._gyro_bias_stddev_radps: Tuple[
            float,
            float,
            float,
        ] = (
            float("inf"),
            float("inf"),
            float("inf"),
        )

        self._gyro_bias_collection_restart_count: int = 0

        self._orientation_propagation_active: bool = False

        self._propagated_imu_orientation_odom_xyzw: Optional[
            Tuple[float, float, float, float]
        ] = None

        self._last_orientation_propagation_header_ns: Optional[
            int
        ] = None

        self._orientation_propagation_count: int = 0
        self._orientation_propagation_restart_count: int = 0

        #######################################################################
        # ACCELEROMETER, GRAVITY AND ROLL/PITCH CORRECTION
        #######################################################################

        self._accelerometer_valid_state_count: int = 0
        self._accelerometer_rejected_state_count: int = 0

        self._last_accelerometer_rejection_reason: str = ""

        self._accelerometer_rejection_reason_counts: Dict[
            str,
            int,
        ] = {}

        self._latest_valid_specific_force_imu_mps2: Optional[
            Tuple[float, float, float]
        ] = None

        self._latest_specific_force_odom_mps2: Optional[
            Tuple[float, float, float]
        ] = None

        self._latest_linear_acceleration_odom_mps2: Optional[
            Tuple[float, float, float]
        ] = None

        self._accelerometer_gravity_initialized: bool = False
        self._gravity_removal_active: bool = False

        self._accelerometer_processing_count: int = 0
        self._accelerometer_correction_count: int = 0
        self._accelerometer_correction_skipped_count: int = 0

        self._last_accelerometer_correction_reason: str = ""

        #######################################################################
        # ORIENTATION QUATERNION VALIDATION
        #######################################################################

        self._quaternion_valid_state_count: int = 0
        self._quaternion_rejected_state_count: int = 0
        self._quaternion_normalization_count: int = 0

        self._last_quaternion_rejection_reason: str = ""

        self._quaternion_rejection_reason_counts: Dict[
            str,
            int,
        ] = {}

        # Most recent quaternion that passed component, norm and correction
        # limits. Ordering is always (x, y, z, w).
        self._latest_normalized_imu_orientation_xyzw: Optional[
            Tuple[float, float, float, float]
        ] = None

        #######################################################################
        # INITIALIZATION STATE MACHINE
        #######################################################################

        self._initialization_phase: int = (
            INITIALIZATION_PHASE_WAITING_FOR_VALID_INPUT
        )

        # Number of consecutive timing-valid samples collected in the current
        # initialization attempt.
        self._initialization_sample_count: int = 0

        # Lifetime number of initialization attempts started by this process.
        self._initialization_attempt_count: int = 0

        # Lifetime number of initialization progress resets, excluding full
        # ROS-time epoch resets.
        self._initialization_restart_count: int = 0

        # Timestamp of the first sample in the active initialization window.
        self._initialization_start_header_ns: Optional[int] = None

        # Most recent timing-valid timestamp included in the active window.
        self._initialization_last_header_ns: Optional[int] = None

        # Human-readable reason for the most recent progress reset.
        self._last_initialization_restart_reason: str = ""

        # Initialization quaternions are hemisphere aligned before summation so
        # equivalent q and -q samples cannot cancel.
        self._initialization_quaternion_reference_xyzw: Optional[
            Tuple[float, float, float, float]
        ] = None

        self._initialization_quaternion_sum_xyzw: List[float] = [
            0.0,
            0.0,
            0.0,
            0.0,
        ]

        #######################################################################
        # LOCAL ODOM ORIGIN
        #######################################################################

        self._odom_origin_initialized: bool = False
        self._odom_origin_epoch: Optional[int] = None
        self._odom_origin_header_ns: Optional[int] = None
        self._odom_origin_source_sequence: Optional[int] = None

        # The current base_footprint is defined as the zero pose of the local
        # odom frame when initialization completes.
        self._odom_origin_position_m: Tuple[float, float, float] = (
            0.0,
            0.0,
            0.0,
        )
        self._odom_origin_yaw_rad: float = 0.0

        # Mean normalized IMU orientation in the original inertial reference
        # frame at the end of initialization.
        self._initial_imu_orientation_reference_xyzw: Optional[
            Tuple[float, float, float, float]
        ] = None

        # The same initial IMU orientation after removing its reference yaw.
        self._initial_imu_orientation_odom_xyzw: Optional[
            Tuple[float, float, float, float]
        ] = None

        self._initial_reference_yaw_rad: Optional[float] = None
        self._initial_yaw_zeroed_yaw_rad: Optional[float] = None

        # Retain the subscription object for the complete node lifetime.
        # Dropping the reference could allow the Python object to be destroyed
        # and remove the input from the ROS graph.
        self._synchronized_state_subscription = (
            self._create_synchronized_state_subscription()
        )

        self._contact_state_subscription = (
            self._create_contact_state_subscription()
        )

        #######################################################################
        # CANONICAL FLOATING-BASE OUTPUT
        #######################################################################

        self._published_floating_base_state_count: int = 0
        self._floating_base_output_rejected_count: int = 0

        self._last_published_floating_base_sequence = None

        self._floating_base_state_publisher = (
            self._create_floating_base_state_publisher()
        )

        self._log_startup_contract()

    def _declare_estimator_parameters(self) -> None:
        """Declare the complete startup-only estimator parameter contract."""

        for name, default, description in PARAMETER_DEFINITIONS:
            descriptor = ParameterDescriptor(
                description=description,
                read_only=True,
            )

            # YAML and command-line overrides are applied while each parameter
            # is declared. The read-only descriptor prevents later mutation
            # after the estimator has accepted its configuration.
            self.declare_parameter(
                name,
                default,
                descriptor,
            )

    def _load_configuration(self) -> Dict[str, Any]:
        """Copy declared ROS parameters into one immutable-use configuration.

        The dictionary is treated as startup configuration. Runtime estimator
        code will read from this accepted snapshot rather than repeatedly
        querying parameters during every high-rate callback.
        """

        return {
            name: self.get_parameter(name).value
            for name, _, _ in PARAMETER_DEFINITIONS
        }

    def _validate_configuration(self) -> None:
        """Reject configuration that violates the frame or estimator contract."""

        frame_parameters = (
            "odom_frame_id",
            "base_footprint_frame_id",
            "pelvis_frame_id",
            "imu_frame_id",
        )

        for name in frame_parameters:
            value = self._config[name]

            if not isinstance(value, str) or not value.strip():
                raise ValueError(
                    f"Parameter '{name}' must be a nonempty frame name."
                )

            if value.startswith("/"):
                raise ValueError(
                    f"Parameter '{name}' must not start with '/': {value!r}"
                )

            if any(character.isspace() for character in value):
                raise ValueError(
                    f"Parameter '{name}' must not contain whitespace: "
                    f"{value!r}"
                )

        root_frames = (
            self._config["odom_frame_id"],
            self._config["base_footprint_frame_id"],
            self._config["pelvis_frame_id"],
        )

        if len(set(root_frames)) != len(root_frames):
            raise ValueError(
                "odom_frame_id, base_footprint_frame_id and pelvis_frame_id "
                "must be unique."
            )

        imu_axis_convention = self._config[
            "imu_axis_convention"
        ]

        if (
            not isinstance(imu_axis_convention, str)
            or imu_axis_convention
            != SUPPORTED_IMU_AXIS_CONVENTION
        ):
            raise ValueError(
                "Parameter 'imu_axis_convention' must be exactly "
                f"{SUPPORTED_IMU_AXIS_CONVENTION!r}; "
                f"received {imu_axis_convention!r}."
            )

        imu_orientation_semantics = self._config[
            "imu_orientation_semantics"
        ]

        if (
            not isinstance(imu_orientation_semantics, str)
            or imu_orientation_semantics
            != SUPPORTED_IMU_ORIENTATION_SEMANTICS
        ):
            raise ValueError(
                "Parameter 'imu_orientation_semantics' must be exactly "
                f"{SUPPORTED_IMU_ORIENTATION_SEMANTICS!r}; "
                f"received {imu_orientation_semantics!r}."
            )

        for parameter_name in (
            "joint_position_max_abs_rad",
            "joint_velocity_max_abs_radps",
        ):
            value = self._config[parameter_name]

            if (
                isinstance(value, bool)
                or not isinstance(value, (int, float))
                or not isfinite(float(value))
                or float(value) <= 0.0
            ):
                raise ValueError(
                    f"Parameter {parameter_name!r} must be a finite "
                    "positive number."
                )

        joint_effort_max_abs_nm = self._config[
            "joint_effort_max_abs_nm"
        ]

        if (
            isinstance(joint_effort_max_abs_nm, bool)
            or not isinstance(
                joint_effort_max_abs_nm,
                (int, float),
            )
            or not isfinite(float(joint_effort_max_abs_nm))
            or float(joint_effort_max_abs_nm) <= 0.0
        ):
            raise ValueError(
                "Parameter 'joint_effort_max_abs_nm' must be a "
                "finite positive number."
            )

        for parameter_name in (
            "joint_continuity_max_dt_sec",
            "joint_position_step_margin_rad",
            "joint_velocity_consistency_abs_tolerance_rad",
        ):
            value = self._config[parameter_name]

            if (
                isinstance(value, bool)
                or not isinstance(value, (int, float))
                or not isfinite(float(value))
                or float(value) <= 0.0
            ):
                raise ValueError(
                    f"Parameter {parameter_name!r} must be a finite "
                    "positive number."
                )

        relative_tolerance = self._config[
            "joint_velocity_consistency_relative_tolerance"
        ]

        if (
            isinstance(relative_tolerance, bool)
            or not isinstance(relative_tolerance, (int, float))
            or not isfinite(float(relative_tolerance))
            or not 0.0 <= float(relative_tolerance) <= 1.0
        ):
            raise ValueError(
                "joint_velocity_consistency_relative_tolerance must "
                "be in the interval [0, 1]."
            )

        gyro_bias_sample_count = self._config[
            "gyro_bias_sample_count"
        ]

        if (
            isinstance(gyro_bias_sample_count, bool)
            or not isinstance(gyro_bias_sample_count, int)
            or gyro_bias_sample_count < 2
        ):
            raise ValueError(
                "Parameter 'gyro_bias_sample_count' must be an integer "
                "greater than or equal to 2."
            )

        for parameter_name in (
            "gyro_bias_max_joint_speed_radps",
            "gyro_bias_max_angular_speed_radps",
            "gyro_bias_max_stddev_radps",
            "gyro_max_abs_rate_radps",
        ):
            value = self._config[parameter_name]

            if (
                isinstance(value, bool)
                or not isinstance(value, (int, float))
                or not isfinite(float(value))
                or float(value) <= 0.0
            ):
                raise ValueError(
                    f"Parameter {parameter_name!r} must be a finite "
                    "positive number."
                )

        if (
            float(
                self._config[
                    "gyro_bias_max_angular_speed_radps"
                ]
            )
            >= float(self._config["gyro_max_abs_rate_radps"])
        ):
            raise ValueError(
                "gyro_bias_max_angular_speed_radps must be smaller than "
                "gyro_max_abs_rate_radps."
            )

        for parameter_name in (
            "gravity_mps2",
            "accelerometer_max_abs_component_mps2",
            "accelerometer_stationary_norm_tolerance_mps2",
            "accelerometer_correction_max_angular_speed_radps",
            "accelerometer_correction_max_joint_speed_radps",
        ):
            value = self._config[parameter_name]

            if (
                isinstance(value, bool)
                or not isinstance(value, (int, float))
                or not isfinite(float(value))
                or float(value) <= 0.0
            ):
                raise ValueError(
                    f"Parameter {parameter_name!r} must be a finite "
                    "positive number."
                )

        correction_gain = self._config[
            "accelerometer_roll_pitch_correction_gain"
        ]

        if (
            isinstance(correction_gain, bool)
            or not isinstance(correction_gain, (int, float))
            or not isfinite(float(correction_gain))
            or not 0.0 < float(correction_gain) <= 1.0
        ):
            raise ValueError(
                "accelerometer_roll_pitch_correction_gain must be in "
                "the interval (0, 1]."
            )

        if (
            float(
                self._config[
                    "accelerometer_stationary_norm_tolerance_mps2"
                ]
            )
            >= float(self._config["gravity_mps2"])
        ):
            raise ValueError(
                "accelerometer_stationary_norm_tolerance_mps2 must be "
                "smaller than gravity_mps2."
            )

        if (
            float(
                self._config[
                    "accelerometer_max_abs_component_mps2"
                ]
            )
            <= float(self._config["gravity_mps2"])
        ):
            raise ValueError(
                "accelerometer_max_abs_component_mps2 must be larger "
                "than gravity_mps2."
            )

        for parameter_name in (
            "left_foot_frame_id",
            "right_foot_frame_id",
            "robot_model_package",
            "robot_model_xacro_relative_path",
            "robot_model_expected_root_link",
        ):
            value = self._config[parameter_name]

            if (
                not isinstance(value, str)
                or not value.strip()
            ):
                raise ValueError(
                    f"Parameter {parameter_name!r} must be "
                    "a non-empty string."
                )

        if (
            self._config["left_foot_frame_id"]
            == self._config["right_foot_frame_id"]
        ):
            raise ValueError(
                "Left and right support-link IDs must differ."
            )

        if (
            self._config["robot_model_expected_root_link"]
            != self._config["pelvis_frame_id"]
        ):
            raise ValueError(
                "robot_model_expected_root_link must match "
                "pelvis_frame_id in Layer 03-03.24."
            )

        relative_path = str(
            self._config[
                "robot_model_xacro_relative_path"
            ]
        )

        if (
            relative_path.startswith("/")
            or ".." in relative_path.split("/")
        ):
            raise ValueError(
                "robot_model_xacro_relative_path must be a "
                "safe relative path."
            )

        minimum_link_count = self._config[
            "robot_model_minimum_link_count"
        ]

        if (
            isinstance(minimum_link_count, bool)
            or not isinstance(minimum_link_count, int)
            or minimum_link_count < 3
        ):
            raise ValueError(
                "robot_model_minimum_link_count must be "
                "an integer greater than or equal to 3."
            )

        minimum_movable_joint_count = self._config[
            "robot_model_minimum_movable_joint_count"
        ]

        if (
            isinstance(
                minimum_movable_joint_count,
                bool,
            )
            or not isinstance(
                minimum_movable_joint_count,
                int,
            )
            or minimum_movable_joint_count
            < EXPECTED_JOINT_COUNT
        ):
            raise ValueError(
                "robot_model_minimum_movable_joint_count must "
                f"be at least {EXPECTED_JOINT_COUNT}."
            )

        if not isinstance(
            self._config[
                "require_all_state_joints_in_model"
            ],
            bool,
        ):
            raise ValueError(
                "require_all_state_joints_in_model must "
                "be Boolean."
            )

        support_anchor_mode = self._config[
            "support_anchor_mode"
        ]

        if support_anchor_mode != "dynamic_contact_handover":
            raise ValueError(
                "Unsupported support_anchor_mode="
                f"{support_anchor_mode!r}; Layer 03-03.27 "
                "requires 'dynamic_contact_handover'."
            )

        initial_support_foot = self._config[
            "initial_support_foot"
        ]

        if initial_support_foot not in {
            "left",
            "right",
        }:
            raise ValueError(
                "initial_support_foot must be 'left' "
                "or 'right'."
            )

        pelvis_velocity_minimum_dt_sec = float(
            self._config[
                "pelvis_velocity_minimum_dt_sec"
            ]
        )

        pelvis_velocity_maximum_dt_sec = float(
            self._config[
                "pelvis_velocity_maximum_dt_sec"
            ]
        )

        if (
            pelvis_velocity_minimum_dt_sec <= 0.0
            or pelvis_velocity_maximum_dt_sec
            <= pelvis_velocity_minimum_dt_sec
        ):
            raise ValueError(
                "Invalid pelvis-velocity derivative interval: "
                f"minimum={pelvis_velocity_minimum_dt_sec} "
                f"maximum={pelvis_velocity_maximum_dt_sec}."
            )

        pelvis_velocity_filter_alpha = float(
            self._config[
                "pelvis_velocity_filter_alpha"
            ]
        )

        if not (
            0.0
            < pelvis_velocity_filter_alpha
            <= 1.0
        ):
            raise ValueError(
                "pelvis_velocity_filter_alpha must lie "
                "in the interval (0, 1]."
            )

        maximum_pelvis_linear_speed_mps = float(
            self._config[
                "maximum_pelvis_linear_speed_mps"
            ]
        )

        if maximum_pelvis_linear_speed_mps <= 0.0:
            raise ValueError(
                "maximum_pelvis_linear_speed_mps "
                "must be positive."
            )

        support_quality_mode = self._config[
            "support_quality_mode"
        ]

        if support_quality_mode != "initial_double_support":
            raise ValueError(
                "Unsupported support_quality_mode="
                f"{support_quality_mode!r}; Layer 03-03.29 "
                "requires 'initial_double_support'."
            )

        maximum_support_anchor_matrix_error = float(
            self._config[
                "maximum_support_anchor_matrix_error"
            ]
        )

        if maximum_support_anchor_matrix_error <= 0.0:
            raise ValueError(
                "maximum_support_anchor_matrix_error "
                "must be positive."
            )

        maximum_bilateral_pelvis_disagreement_m = float(
            self._config[
                "maximum_bilateral_pelvis_disagreement_m"
            ]
        )

        if maximum_bilateral_pelvis_disagreement_m <= 0.0:
            raise ValueError(
                "maximum_bilateral_pelvis_disagreement_m "
                "must be positive."
            )

        contact_state_topic = self._config[
            "contact_state_topic"
        ]

        if (
            not isinstance(contact_state_topic, str)
            or not contact_state_topic
            or not contact_state_topic.startswith("/")
        ):
            raise ValueError(
                "contact_state_topic must be a nonempty "
                "absolute ROS topic."
            )

        if (
            contact_state_topic
            == self._config["synchronized_state_topic"]
        ):
            raise ValueError(
                "contact_state_topic and "
                "synchronized_state_topic must differ."
            )

        contact_state_max_age_sec = float(
            self._config[
                "contact_state_max_age_sec"
            ]
        )

        if contact_state_max_age_sec <= 0.0:
            raise ValueError(
                "contact_state_max_age_sec must be positive."
            )

        contact_state_max_source_skew_sec = float(
            self._config[
                "contact_state_max_source_skew_sec"
            ]
        )

        if contact_state_max_source_skew_sec < 0.0:
            raise ValueError(
                "contact_state_max_source_skew_sec "
                "must be nonnegative."
            )

        contact_state_min_confidence = float(
            self._config[
                "contact_state_min_confidence"
            ]
        )

        if not (
            0.0
            <= contact_state_min_confidence
            <= 1.0
        ):
            raise ValueError(
                "contact_state_min_confidence must lie "
                "in [0, 1]."
            )

        contact_state_required_candidate_samples = int(
            self._config[
                "contact_state_required_candidate_samples"
            ]
        )

        if contact_state_required_candidate_samples < 1:
            raise ValueError(
                "contact_state_required_candidate_samples "
                "must be at least one."
            )

        support_mode_policy = self._config[
            "support_mode_policy"
        ]

        if (
            support_mode_policy
            != "dynamic_support_with_handover"
        ):
            raise ValueError(
                "Unsupported support_mode_policy="
                f"{support_mode_policy!r}; Layer 03-03.30 "
                "requires "
                "'dynamic_support_with_handover'."
            )

        support_handover_maximum_pelvis_jump_m = float(
            self._config[
                "support_handover_maximum_pelvis_jump_m"
            ]
        )

        if support_handover_maximum_pelvis_jump_m <= 0.0:
            raise ValueError(
                "Invalid support-handover maximum pelvis jump: "
                f"{support_handover_maximum_pelvis_jump_m}."
            )

        require_double_transition = self._config[
            "support_handover_require_double_support_transition"
        ]

        if not isinstance(require_double_transition, bool):
            raise ValueError(
                "support_handover_require_double_support_transition "
                "must be boolean."
            )

        contact_state_max_receipt_age_sec = float(
            self._config[
                "contact_state_max_receipt_age_sec"
            ]
        )

        if contact_state_max_receipt_age_sec <= 0.0:
            raise ValueError(
                "contact_state_max_receipt_age_sec must be positive."
            )

        contact_recovery_required_consecutive_samples = int(
            self._config[
                "contact_recovery_required_consecutive_samples"
            ]
        )

        if contact_recovery_required_consecutive_samples < 1:
            raise ValueError(
                "contact_recovery_required_consecutive_samples "
                "must be at least one."
            )

        contact_recovery_require_double_support = self._config[
            "contact_recovery_require_double_support"
        ]

        if not isinstance(
            contact_recovery_require_double_support,
            bool,
        ):
            raise ValueError(
                "contact_recovery_require_double_support "
                "must be boolean."
            )

        contact_dropout_anchor_reset_sec = float(
            self._config[
                "contact_dropout_anchor_reset_sec"
            ]
        )

        if contact_dropout_anchor_reset_sec <= 0.0:
            raise ValueError(
                "contact_dropout_anchor_reset_sec must be positive."
            )

        if (
            contact_dropout_anchor_reset_sec
            <= contact_state_max_receipt_age_sec
        ):
            raise ValueError(
                "contact_dropout_anchor_reset_sec must exceed "
                "contact_state_max_receipt_age_sec."
            )

        flight_mode_policy = self._config[
            "flight_mode_policy"
        ]

        if (
            flight_mode_policy
            != "orientation_only_hold_translation"
        ):
            raise ValueError(
                "Unsupported flight_mode_policy="
                f"{flight_mode_policy!r}; Layer 03-03.33 "
                "requires "
                "'orientation_only_hold_translation'."
            )

        flight_landing_required_consecutive_samples = int(
            self._config[
                "flight_landing_required_consecutive_samples"
            ]
        )

        if flight_landing_required_consecutive_samples < 1:
            raise ValueError(
                "flight_landing_required_consecutive_samples "
                "must be at least one."
            )

        flight_landing_require_double_support = self._config[
            "flight_landing_require_double_support"
        ]

        if not isinstance(
            flight_landing_require_double_support,
            bool,
        ):
            raise ValueError(
                "flight_landing_require_double_support "
                "must be boolean."
            )

        flight_invalidate_support_anchors = self._config[
            "flight_invalidate_support_anchors"
        ]

        if flight_invalidate_support_anchors is not True:
            raise ValueError(
                "Layer 03-03.33 requires "
                "flight_invalidate_support_anchors=true."
            )

        maximum_pelvis_linear_acceleration_mps2 = float(
            self._config[
                "maximum_pelvis_linear_acceleration_mps2"
            ]
        )

        if maximum_pelvis_linear_acceleration_mps2 <= 0.0:
            raise ValueError(
                "maximum_pelvis_linear_acceleration_mps2 "
                "must be positive."
            )

        # floating_base_pose_position_stddev_m output covariance validation
        for parameter_name in (
            "floating_base_pose_position_stddev_m",
            "floating_base_pose_orientation_stddev_rad",
            "floating_base_linear_velocity_stddev_mps",
            "floating_base_angular_velocity_stddev_radps",
        ):
            self._require_positive_finite(
                parameter_name
            )

        topic_parameters = (
            "synchronized_state_topic",
            "floating_base_state_topic",
            "odom_topic",
            "contact_state_topic",
            "external_odom_topic",
            "diagnostics_topic",
        )

        for name in topic_parameters:
            value = self._config[name]

            if (
                not isinstance(value, str)
                or not value.strip()
                or not value.startswith("/")
            ):
                raise ValueError(
                    f"Parameter '{name}' must be a nonempty absolute topic "
                    f"name beginning with '/': {value!r}"
                )

        positive_numeric_parameters = (
            "nominal_update_rate_hz",
            "max_joint_state_age_sec",
            "max_imu_age_sec",
            "max_contact_state_age_sec",
            "max_external_odom_age_sec",
            "max_joint_imu_skew_sec",
            "max_propagation_dt_sec",
            "max_unaided_velocity_sec",
            "max_unaided_position_sec",
            "initialization_timeout_sec",
            "quaternion_min_norm",
            "quaternion_normalization_tolerance",
            "root_reconstruction_position_tolerance_m",
            "root_reconstruction_angle_tolerance_rad",
            "covariance_symmetry_tolerance",
            "covariance_negative_eigenvalue_tolerance",
            "position_covariance_limit_m2",
            "velocity_covariance_limit_m2ps2",
            "heading_covariance_limit_rad2",
            "support_velocity_residual_limit_mps",
            "support_position_residual_limit_m",
            "double_support_consistency_limit_m",
            "anchor_switch_debounce_sec",
            "external_odom_position_gate_m",
            "external_odom_yaw_gate_rad",
        )

        for name in positive_numeric_parameters:
            self._require_positive_finite(name)

        self._require_positive_finite(
            "pose_discontinuity_maximum_translation_step_m"
        )

        self._require_nonnegative_finite(
            "backward_time_tolerance_sec"
        )

        sample_count = self._config["initialization_sample_count"]

        if (
            isinstance(sample_count, bool)
            or not isinstance(sample_count, int)
            or sample_count < 1
        ):
            raise ValueError(
                "Parameter 'initialization_sample_count' must be an integer "
                "greater than or equal to one."
            )

        contact_confidence = self._config[
            "contact_confidence_threshold"
        ]

        if (
            isinstance(contact_confidence, bool)
            or not isinstance(contact_confidence, (int, float))
            or not isfinite(float(contact_confidence))
            or not 0.0 <= float(contact_confidence) <= 1.0
        ):
            raise ValueError(
                "Parameter 'contact_confidence_threshold' must be in [0, 1]."
            )

        if (
            self._config["max_unaided_velocity_sec"]
            > self._config["max_unaided_position_sec"]
        ):
            raise ValueError(
                "max_unaided_velocity_sec must not exceed "
                "max_unaided_position_sec."
            )

        if self._config["quaternion_min_norm"] >= 1.0:
            raise ValueError(
                "quaternion_min_norm must be less than one."
            )

        if self._config["quaternion_normalization_tolerance"] >= 0.1:
            raise ValueError(
                "quaternion_normalization_tolerance must be less than 0.1."
            )

    def _require_positive_finite(self, name: str) -> None:
        """Require one numeric parameter to be finite and greater than zero."""

        value = self._config[name]

        if (
            isinstance(value, bool)
            or not isinstance(value, (int, float))
            or not isfinite(float(value))
            or float(value) <= 0.0
        ):
            raise ValueError(
                f"Parameter '{name}' must be finite and greater than zero."
            )

    def _require_nonnegative_finite(self, name: str) -> None:
        """Require one numeric parameter to be finite and nonnegative."""

        value = self._config[name]

        if (
            isinstance(value, bool)
            or not isinstance(value, (int, float))
            or not isfinite(float(value))
            or float(value) < 0.0
        ):
            raise ValueError(
                f"Parameter '{name}' must be finite and nonnegative."
            )

    def _create_synchronized_state_subscription(self):
        """Create the canonical Layer 03-01 input subscription.

        BEST_EFFORT is intentionally requested because it is compatible with
        both reliable and best-effort state publishers. The estimator prefers
        current state over blocking for retransmission of an old sample.

        VOLATILE prevents a retained historical state from being delivered as
        though it were a current initialization sample.
        """

        qos_profile = QoSProfile(
            history=QoSHistoryPolicy.KEEP_LAST,
            depth=SYNCHRONIZED_STATE_QOS_DEPTH,
            reliability=QoSReliabilityPolicy.BEST_EFFORT,
            durability=QoSDurabilityPolicy.VOLATILE,
        )

        return self.create_subscription(
            HumanoidState,
            self._config["synchronized_state_topic"],
            self._synchronized_state_callback,
            qos_profile,
        )

    def _create_contact_state_subscription(
        self,
    ):
        """Create the qualified external ContactState subscription."""

        qos_profile = QoSProfile(
            history=QoSHistoryPolicy.KEEP_LAST,
            depth=CONTACT_STATE_QOS_DEPTH,
            reliability=QoSReliabilityPolicy.RELIABLE,
            durability=QoSDurabilityPolicy.VOLATILE,
        )

        return self.create_subscription(
            ContactState,
            self._config["contact_state_topic"],
            self._contact_state_callback,
            qos_profile,
        )

    def _clear_current_support_mode_state(
        self,
    ) -> None:
        """Clear support qualification belonging to one state callback."""

        self._current_support_mode_qualified = False
        self._current_qualified_support_mode = None

        self._current_support_mode = None
        self._current_support_mode_name = None

        self._current_support_mode_operational = False

    def _reset_contact_state_cache(
        self,
    ) -> None:
        """Clear asynchronous contact input and current qualification."""

        self._latest_contact_state = None
        self._latest_contact_state_sequence = None
        self._latest_contact_state_receipt_ns = None

        self._clear_current_support_mode_state()

    def _contact_state_callback(
        self,
        message: ContactState,
    ) -> None:
        """Cache one structurally valid, monotonic ContactState sample."""

        self._contact_state_received_count += 1

        sequence = int(message.sequence)

        if (
            self._latest_contact_state_sequence is not None
            and sequence
            <= self._latest_contact_state_sequence
        ):
            self._contact_state_out_of_order_count += 1

            if self._contact_state_out_of_order_count == 1:
                self.get_logger().warning(
                    "Rejected out-of-order ContactState: "
                    f"sequence={sequence} "
                    f"latest_sequence="
                    f"{self._latest_contact_state_sequence}."
                )

            return

        source_sec = int(message.source_stamp.sec)
        source_nanosec = int(message.source_stamp.nanosec)

        if (
            source_sec < 0
            or source_nanosec < 0
            or source_nanosec >= 1_000_000_000
        ):
            self._contact_state_rejected_count += 1

            self.get_logger().warning(
                "Rejected structurally invalid ContactState "
                "source timestamp."
            )

            return

        self._latest_contact_state = message
        self._latest_contact_state_sequence = sequence

        self._latest_contact_state_receipt_ns = (
            self.get_clock().now().nanoseconds
        )

        self._contact_state_cached_count += 1

        if self._contact_state_cached_count == 1:
            self.get_logger().info(
                "Accepted first ContactState cache sample: "
                f"topic={self._config['contact_state_topic']!r} "
                f"sequence={sequence} "
                f"support_mode={int(message.support_mode)} "
                f"candidate_sample_count="
                f"{int(message.candidate_sample_count)}."
            )

    def _qualify_latest_contact_state(
        self,
        *,
        header_ns: int,
    ) -> Tuple[bool, bool, int, str]:
        """Synchronize and qualify the latest external contact state."""

        message = self._latest_contact_state

        if message is None:
            return (
                False,
                False,
                FloatingBaseState.STATUS_WAITING_FOR_INPUT,
                "no ContactState sample has been received",
            )

        source_stamp_ns = (
            int(message.source_stamp.sec)
            * 1_000_000_000
            + int(message.source_stamp.nanosec)
        )

        source_skew_sec = (
            header_ns - source_stamp_ns
        ) * 1.0e-9

        try:
            qualified = qualify_contact_state(
                support_mode=int(message.support_mode),
                left_contact=bool(message.left_contact),
                right_contact=bool(message.right_contact),
                left_confidence=float(
                    message.left_contact_confidence
                ),
                right_confidence=float(
                    message.right_contact_confidence
                ),
                synchronized_inputs=bool(
                    message.synchronized_inputs
                ),
                estimate_valid=bool(message.estimate_valid),
                evidence_mode=int(message.evidence_mode),
                candidate_sample_count=int(
                    message.candidate_sample_count
                ),
                source_age_sec=float(
                    message.source_age_sec
                ),
                source_skew_sec=source_skew_sec,
                maximum_source_age_sec=(
                    self._contact_state_max_age_sec
                ),
                maximum_source_skew_sec=(
                    self._contact_state_max_source_skew_sec
                ),
                minimum_contact_confidence=(
                    self._contact_state_min_confidence
                ),
                required_candidate_samples=(
                    self._contact_state_required_candidate_samples
                ),
            )

        except ValueError as exception:
            return (
                False,
                False,
                FloatingBaseState.STATUS_WAITING_FOR_INPUT,
                "ContactState qualification failed: "
                f"{exception}",
            )

        self._current_support_mode_qualified = True
        self._current_qualified_support_mode = qualified

        self._current_support_mode = qualified.mode
        self._current_support_mode_name = qualified.name

        operational = (
            qualified.mode
            in {
                SUPPORT_LEFT,
                SUPPORT_RIGHT,
                SUPPORT_DOUBLE,
            }
        )

        self._current_support_mode_operational = (
            operational
        )

        self._support_mode_valid_state_count += 1

        if self._support_mode_valid_state_count == 1:
            self.get_logger().info(
                "Accepted first qualified contact support mode: "
                f"mode={qualified.name!r} "
                f"left_contact={qualified.left_contact} "
                f"right_contact={qualified.right_contact} "
                f"left_confidence="
                f"{qualified.left_confidence:.6f} "
                f"right_confidence="
                f"{qualified.right_confidence:.6f} "
                f"source_skew_sec="
                f"{qualified.source_skew_sec:.9f} "
                f"candidate_sample_count="
                f"{qualified.candidate_sample_count}; "
                "dynamic support modes are recognized and "
                "continuity-safe anchor handover is enabled."
            )

        if not operational:
            return (
                True,
                False,
                FloatingBaseState.STATUS_WAITING_FOR_INPUT,
                "qualified support mode "
                f"{qualified.name!r} is held because "
                "flight propagation is not implemented",
            )

        return (
            True,
            True,
            FloatingBaseState.STATUS_INITIALIZING_STATE,
            "qualified double support accepted",
        )

    def _handle_support_mode_rejection(
        self,
        rejection_status: int,
        validation_reason: str,
    ) -> None:
        """Reject an invalid, stale or ambiguous contact state."""

        self._support_mode_rejected_state_count += 1

        self._last_support_mode_rejection_reason = (
            validation_reason
        )

        self._clear_current_support_mode_state()
        self._clear_current_support_translation_state()
        self._clear_current_support_quality_state()
        self._reset_pelvis_velocity_baseline()

        self._estimator_mode = FloatingBaseState.MODE_INITIALIZING
        self._status_code = rejection_status
        self._status_reason = validation_reason

        self._restart_initialization_progress(
            reason=(
                "support-mode rejection: "
                f"{validation_reason}"
            )
        )

        if (
            self._support_mode_rejected_state_count == 1
            or self._support_mode_rejected_state_count % 100 == 0
        ):
            self.get_logger().warning(
                "Rejected synchronized HumanoidState "
                "support-mode qualification: "
                f"{validation_reason}; "
                f"qualified="
                f"{self._support_mode_valid_state_count} "
                f"rejected="
                f"{self._support_mode_rejected_state_count}."
            )

    def _handle_support_mode_hold(
        self,
        hold_status: int,
        hold_reason: str,
    ) -> None:
        """Hold a valid mode that lacks an implemented anchor policy."""

        self._support_mode_held_state_count += 1
        self._last_support_mode_hold_reason = hold_reason

        self._clear_current_support_translation_state()
        self._clear_current_support_quality_state()
        self._reset_pelvis_velocity_baseline()

        self._estimator_mode = FloatingBaseState.MODE_INITIALIZING
        self._status_code = hold_status
        self._status_reason = hold_reason

        self._restart_initialization_progress(
            reason=(
                "qualified support-mode hold: "
                f"{hold_reason}"
            )
        )

        if (
            self._support_mode_held_state_count == 1
            or self._support_mode_held_state_count % 100 == 0
        ):
            self.get_logger().info(
                "Holding qualified dynamic support mode: "
                f"mode={self._current_support_mode_name!r} "
                f"reason={hold_reason}; "
                "no obsolete foot anchor will be used."
            )

    def _clear_current_contact_stream_state(
        self,
    ) -> None:
        """Clear contact-stream diagnostics for one state callback."""

        self._current_contact_stream_live = False
        self._current_contact_receipt_age_sec = None
        self._current_contact_source_skew_sec = None
        self._current_contact_recovery_pending = False

    def _reset_contact_stream_recovery_state(
        self,
    ) -> None:
        """Clear persistent dropout and recovery state."""

        self._contact_stream_in_dropout = False
        self._contact_dropout_start_ns = None

        self._contact_recovery_sample_count = 0
        self._last_contact_recovery_sequence = None

        self._contact_dropout_anchor_reset_performed = False

        self._clear_current_contact_stream_state()

    def _invalidate_support_anchors_after_contact_dropout(
        self,
    ) -> None:
        """Invalidate persistent foot anchors after a long dropout."""

        self._support_anchor_initialized = False

        self._odom_to_support_anchor_transform = None
        self._odom_to_opposite_foot_anchor_transform = None

        self._clear_current_support_translation_state()
        self._clear_current_support_quality_state()

        self._reset_dynamic_support_anchor_state()
        self._reset_pelvis_velocity_baseline()

        self._contact_dropout_anchor_reset_count += 1
        self._contact_dropout_anchor_reset_performed = True

        self.get_logger().warning(
            "Support anchors invalidated after prolonged "
            "contact dropout: "
            f"reset_count="
            f"{self._contact_dropout_anchor_reset_count}; "
            "fresh qualified double support is required."
        )

    def _evaluate_contact_stream_liveness(
        self,
        *,
        header_ns: int,
    ) -> Tuple[bool, bool, int, str]:
        """Evaluate whether the cached ContactState is still live."""

        message = self._latest_contact_state
        receipt_ns = self._latest_contact_state_receipt_ns

        if message is None or receipt_ns is None:
            return (
                False,
                False,
                FloatingBaseState.STATUS_WAITING_FOR_INPUT,
                "waiting for the first ContactState sample",
            )

        contact_source_ns = (
            int(message.source_stamp.sec)
            * 1_000_000_000
            + int(message.source_stamp.nanosec)
        )

        now_ns = self.get_clock().now().nanoseconds

        try:
            liveness = evaluate_contact_liveness(
                now_ns=now_ns,
                receipt_ns=receipt_ns,
                humanoid_state_header_ns=header_ns,
                contact_source_ns=contact_source_ns,
                maximum_receipt_age_sec=(
                    self._contact_state_max_receipt_age_sec
                ),
                maximum_source_skew_sec=(
                    self._contact_state_max_source_skew_sec
                ),
            )

        except ValueError as exception:
            return (
                False,
                True,
                FloatingBaseState.STATUS_WAITING_FOR_INPUT,
                "contact-stream liveness validation failed: "
                f"{exception}",
            )

        self._current_contact_receipt_age_sec = (
            liveness.receipt_age_sec
        )

        self._current_contact_source_skew_sec = (
            liveness.source_skew_sec
        )

        self._current_contact_stream_live = liveness.live

        if not liveness.live:
            return (
                False,
                True,
                FloatingBaseState.STATUS_WAITING_FOR_INPUT,
                "contact stream is stale: "
                f"{liveness.reason}; "
                f"receipt_age_sec="
                f"{liveness.receipt_age_sec:.9f} "
                f"source_skew_sec="
                f"{liveness.source_skew_sec:.9f}",
            )

        return (
            True,
            False,
            FloatingBaseState.STATUS_INITIALIZING_STATE,
            "contact stream is live",
        )

    def _handle_contact_stream_unavailable(
        self,
        *,
        dropout_condition: bool,
        status: int,
        reason: str,
    ) -> None:
        """Hold the estimator for missing or stale contact input."""

        now_ns = self.get_clock().now().nanoseconds

        if dropout_condition:
            if not self._contact_stream_in_dropout:
                self._contact_stream_in_dropout = True
                self._contact_dropout_start_ns = now_ns

                self._contact_recovery_sample_count = 0
                self._last_contact_recovery_sequence = None

                self._contact_dropout_anchor_reset_performed = False

                self._contact_dropout_count += 1
                self._last_contact_dropout_reason = reason

                self.get_logger().warning(
                    "Contact stream dropout detected: "
                    f"dropout_count={self._contact_dropout_count} "
                    f"reason={reason}; "
                    "support reconstruction is suspended."
                )

                self.get_logger().info(
                    "Preserving existing support anchors during "
                    "short contact dropout."
                )

            dropout_start_ns = self._contact_dropout_start_ns

            if dropout_start_ns is not None:
                dropout_duration_sec = (
                    now_ns - dropout_start_ns
                ) * 1.0e-9

                if should_reset_support_anchors(
                    dropout_duration_sec=dropout_duration_sec,
                    anchor_reset_sec=(
                        self._contact_dropout_anchor_reset_sec
                    ),
                    already_reset=(
                        self._contact_dropout_anchor_reset_performed
                    ),
                ):
                    self._invalidate_support_anchors_after_contact_dropout()

        self._clear_current_support_mode_state()
        self._clear_current_support_translation_state()
        self._clear_current_support_quality_state()
        self._reset_pelvis_velocity_baseline()

        self._estimator_mode = FloatingBaseState.MODE_INITIALIZING
        self._status_code = status
        self._status_reason = reason

        self._restart_initialization_progress(
            reason=(
                "contact-stream unavailable: "
                f"{reason}"
            )
        )

    def _evaluate_contact_stream_recovery(
        self,
    ) -> Tuple[bool, int, str]:
        """Require consecutive fresh samples after a dropout."""

        if not self._contact_stream_in_dropout:
            return (
                True,
                FloatingBaseState.STATUS_INITIALIZING_STATE,
                "contact stream does not require recovery",
            )

        message = self._latest_contact_state

        if message is None or self._current_support_mode is None:
            return (
                False,
                FloatingBaseState.STATUS_WAITING_FOR_INPUT,
                "contact-stream recovery lacks a qualified sample",
            )

        try:
            decision = evaluate_contact_recovery(
                in_dropout=self._contact_stream_in_dropout,
                contact_sequence=int(message.sequence),
                last_counted_sequence=(
                    self._last_contact_recovery_sequence
                ),
                current_sample_count=(
                    self._contact_recovery_sample_count
                ),
                support_mode=self._current_support_mode,
                required_consecutive_samples=(
                    self._contact_recovery_required_consecutive_samples
                ),
                require_double_support=(
                    self._contact_recovery_require_double_support
                ),
            )

        except ValueError as exception:
            return (
                False,
                FloatingBaseState.STATUS_WAITING_FOR_INPUT,
                "contact-stream recovery validation failed: "
                f"{exception}",
            )

        self._contact_recovery_sample_count = (
            decision.next_sample_count
        )

        if decision.counted_new_sample:
            self._last_contact_recovery_sequence = int(
                message.sequence
            )

            if self._contact_recovery_sample_count == 1:
                self.get_logger().info(
                    "Contact stream recovery started: "
                    f"required_samples="
                    f"{self._contact_recovery_required_consecutive_samples} "
                    f"support_mode="
                    f"{self._current_support_mode_name!r}."
                )

        if not decision.recovered:
            self._current_contact_recovery_pending = True
            self._last_contact_recovery_reason = decision.reason

            return (
                False,
                FloatingBaseState.STATUS_WAITING_FOR_INPUT,
                "contact-stream recovery pending: "
                f"{decision.reason}; "
                f"samples="
                f"{self._contact_recovery_sample_count}/"
                f"{self._contact_recovery_required_consecutive_samples}",
            )

        anchor_reset_performed = (
            self._contact_dropout_anchor_reset_performed
        )

        self._contact_stream_in_dropout = False
        self._contact_dropout_start_ns = None

        self._current_contact_recovery_pending = False

        self._contact_recovery_count += 1

        recovered_sample_count = (
            self._contact_recovery_sample_count
        )

        self._contact_recovery_sample_count = 0
        self._last_contact_recovery_sequence = None

        self._contact_dropout_anchor_reset_performed = False

        self._reset_pelvis_velocity_baseline()

        self.get_logger().info(
            "Contact stream recovery completed: "
            f"recovery_count={self._contact_recovery_count} "
            f"accepted_samples={recovered_sample_count} "
            f"anchor_reset={anchor_reset_performed}; "
            "pelvis-velocity baseline reset."
        )

        return (
            True,
            FloatingBaseState.STATUS_INITIALIZING_STATE,
            "contact-stream recovery accepted",
        )

    def _handle_contact_stream_recovery_hold(
        self,
        *,
        status: int,
        reason: str,
    ) -> None:
        """Hold processing while fresh recovery samples accumulate."""

        self._contact_recovery_hold_count += 1

        self._clear_current_support_translation_state()
        self._clear_current_support_quality_state()
        self._reset_pelvis_velocity_baseline()

        self._estimator_mode = FloatingBaseState.MODE_INITIALIZING
        self._status_code = status
        self._status_reason = reason

        self._restart_initialization_progress(
            reason=(
                "contact-stream recovery hold: "
                f"{reason}"
            )
        )

        if (
            self._contact_recovery_hold_count == 1
            or self._contact_recovery_hold_count % 100 == 0
        ):
            self.get_logger().info(
                "Holding estimator during contact-stream recovery: "
                f"{reason}."
            )

    def _clear_current_flight_boundary_state(
        self,
    ) -> None:
        """Clear flight diagnostics belonging to one state callback."""

        self._current_flight_boundary_active = False
        self._current_flight_orientation_allowed = False
        self._current_flight_translation_suspended = False
        self._current_flight_linear_velocity_suspended = False

    def _reset_flight_mode_state(
        self,
    ) -> None:
        """Clear persistent flight and landing-recovery state."""

        self._flight_mode_active = False
        self._flight_entry_ns = None

        self._flight_hold_odom_to_pelvis_transform = None
        self._flight_hold_pelvis_position_odom_m = None

        self._flight_landing_sample_count = 0
        self._last_flight_landing_sequence = None

        self._flight_anchor_invalidation_performed = False

        self._clear_current_flight_boundary_state()

    def _invalidate_support_anchors_for_flight(
        self,
    ) -> None:
        """Invalidate ground-contact anchors at flight entry."""

        self._support_anchor_initialized = False

        self._odom_to_support_anchor_transform = None
        self._odom_to_opposite_foot_anchor_transform = None

        self._clear_current_support_translation_state()
        self._clear_current_support_quality_state()

        self._reset_dynamic_support_anchor_state()
        self._reset_pelvis_velocity_baseline()

        self._flight_anchor_invalidation_performed = True
        self._flight_anchor_invalidation_count += 1

        self.get_logger().warning(
            "Support anchors invalidated for flight: "
            f"count={self._flight_anchor_invalidation_count}; "
            "no ground-contact transform remains authoritative."
        )

    def _evaluate_flight_mode_boundary(
        self,
    ) -> Tuple[bool, int, str]:
        """Evaluate the propagation permissions for the current mode."""

        if self._current_support_mode is None:
            return (
                False,
                FloatingBaseState.STATUS_WAITING_FOR_INPUT,
                "support mode is unavailable for flight evaluation",
            )

        try:
            decision = evaluate_flight_boundary(
                support_mode=self._current_support_mode,
                policy=self._flight_mode_policy,
                invalidate_support_anchors=(
                    self._flight_invalidate_support_anchors
                ),
            )

        except ValueError as exception:
            return (
                False,
                FloatingBaseState.STATUS_WAITING_FOR_INPUT,
                "flight-boundary validation failed: "
                f"{exception}",
            )

        self._current_flight_boundary_active = (
            decision.flight_active
        )

        self._current_flight_orientation_allowed = (
            decision.propagate_orientation
        )

        self._current_flight_translation_suspended = (
            decision.suspend_support_translation
        )

        self._current_flight_linear_velocity_suspended = (
            not decision.propagate_linear_velocity
        )

        return (
            decision.flight_active,
            FloatingBaseState.STATUS_WAITING_FOR_INPUT,
            decision.reason,
        )

    def _handle_flight_mode_suspension(
        self,
        *,
        status: int,
        reason: str,
    ) -> None:
        """Suspend translation and linear propagation during flight."""

        now_ns = self.get_clock().now().nanoseconds

        if not self._flight_mode_active:
            self._flight_mode_active = True
            self._flight_entry_ns = now_ns

            self._flight_landing_sample_count = 0
            self._last_flight_landing_sequence = None

            self._flight_hold_odom_to_pelvis_transform = (
                self._last_accepted_odom_to_pelvis_transform
            )

            if (
                self._flight_hold_odom_to_pelvis_transform
                is not None
            ):
                self._flight_hold_pelvis_position_odom_m = tuple(
                    self._clean_near_zero(value)
                    for value in rigid_transform_translation(
                        self._flight_hold_odom_to_pelvis_transform
                    )
                )

            else:
                self._flight_hold_pelvis_position_odom_m = None

            self._flight_entry_count += 1
            self._last_flight_reason = reason

            if (
                self._flight_invalidate_support_anchors
                and not self._flight_anchor_invalidation_performed
            ):
                self._invalidate_support_anchors_for_flight()

            self.get_logger().warning(
                "Flight mode entered: "
                f"entry_count={self._flight_entry_count} "
                f"held_pelvis_position_odom_m="
                f"{self._flight_hold_pelvis_position_odom_m}; "
                "orientation propagation remains enabled, "
                "support translation is suspended, "
                "and accelerometer-based linear propagation "
                "is forbidden."
            )

        self._flight_hold_state_count += 1

        self._clear_current_support_translation_state()
        self._clear_current_support_quality_state()
        self._clear_current_pelvis_velocity_state()
        self._reset_pelvis_velocity_baseline()

        self._estimator_mode = FloatingBaseState.MODE_INITIALIZING
        self._status_code = status
        self._status_reason = reason

        self._restart_initialization_progress(
            reason=(
                "flight-mode suspension: "
                f"{reason}"
            )
        )

        if self._flight_hold_state_count == 1:
            self.get_logger().info(
                "Flight translation suspension active: "
                "orientation_allowed=True "
                "linear_acceleration_integration=False "
                "linear_velocity_propagation=False "
                "position_propagation=False."
            )

    def _reinitialize_support_anchors_after_flight(
        self,
        *,
        header_ns: int,
    ) -> Tuple[bool, int, str]:
        """Rebuild landing anchors without moving the held odom pelvis pose."""

        initialization_result = (
            self._reconstruct_pelvis_translation_from_initial_support_anchor(
                header_ns=header_ns,
            )
        )

        if not initialization_result[0]:
            return initialization_result

        held_transform = (
            self._flight_hold_odom_to_pelvis_transform
        )

        if held_transform is not None:
            if (
                self._current_pelvis_to_left_foot_transform
                is None
                or self._current_pelvis_to_right_foot_transform
                is None
            ):
                return (
                    False,
                    FloatingBaseState.STATUS_JOINT_STATE_INVALID,
                    "landing forward kinematics is unavailable",
                )

            left_anchor = multiply_matrix4(
                held_transform,
                self._current_pelvis_to_left_foot_transform,
            )

            right_anchor = multiply_matrix4(
                held_transform,
                self._current_pelvis_to_right_foot_transform,
            )

            self._set_odom_anchor_for_named_foot(
                foot="left",
                anchor=left_anchor,
            )

            self._set_odom_anchor_for_named_foot(
                foot="right",
                anchor=right_anchor,
            )

            self._current_odom_to_pelvis_kinematic_transform = (
                held_transform
            )

            self._current_pelvis_position_odom_m = tuple(
                self._clean_near_zero(value)
                for value in rigid_transform_translation(
                    held_transform
                )
            )

            self._current_support_translation_valid = True

            self.get_logger().info(
                "Flight landing anchors reinitialized from "
                "the held odom pelvis pose: "
                f"pelvis_position_odom_m="
                f"{self._current_pelvis_position_odom_m}; "
                "the odom frame remained unchanged."
            )

        self._support_anchor_initialized = True
        self._active_support_mode = SUPPORT_DOUBLE
        self._active_support_foot = (
            self._initial_support_foot
        )

        self._last_accepted_odom_to_pelvis_transform = (
            held_transform
            if held_transform is not None
            else self._current_odom_to_pelvis_kinematic_transform
        )

        return (
            True,
            FloatingBaseState.STATUS_INITIALIZING_STATE,
            "landing anchors reinitialized after flight",
        )

    def _evaluate_flight_landing_recovery(
        self,
        *,
        header_ns: int,
    ) -> Tuple[bool, int, str]:
        """Require stable landing samples after flight."""

        if not self._flight_mode_active:
            return (
                True,
                FloatingBaseState.STATUS_INITIALIZING_STATE,
                "flight landing recovery is not active",
            )

        message = self._latest_contact_state

        if message is None or self._current_support_mode is None:
            return (
                False,
                FloatingBaseState.STATUS_WAITING_FOR_INPUT,
                "flight landing recovery lacks a qualified contact sample",
            )

        try:
            decision = evaluate_flight_landing_recovery(
                flight_active=self._flight_mode_active,
                support_mode=self._current_support_mode,
                contact_sequence=int(message.sequence),
                last_counted_sequence=(
                    self._last_flight_landing_sequence
                ),
                current_sample_count=(
                    self._flight_landing_sample_count
                ),
                required_consecutive_samples=(
                    self._flight_landing_required_consecutive_samples
                ),
                require_double_support=(
                    self._flight_landing_require_double_support
                ),
            )

        except ValueError as exception:
            return (
                False,
                FloatingBaseState.STATUS_WAITING_FOR_INPUT,
                "flight landing recovery failed: "
                f"{exception}",
            )

        self._flight_landing_sample_count = (
            decision.next_sample_count
        )

        if decision.counted_new_sample:
            self._last_flight_landing_sequence = int(
                message.sequence
            )

            if self._flight_landing_sample_count == 1:
                self.get_logger().info(
                    "Flight landing recovery started: "
                    f"required_samples="
                    f"{self._flight_landing_required_consecutive_samples} "
                    f"support_mode="
                    f"{self._current_support_mode_name!r}."
                )

        if not decision.recovered:
            self._last_flight_recovery_reason = (
                decision.reason
            )

            return (
                False,
                FloatingBaseState.STATUS_WAITING_FOR_INPUT,
                "flight landing recovery pending: "
                f"{decision.reason}; "
                f"samples={self._flight_landing_sample_count}/"
                f"{self._flight_landing_required_consecutive_samples}",
            )

        anchor_result = (
            self._reinitialize_support_anchors_after_flight(
                header_ns=header_ns,
            )
        )

        if not anchor_result[0]:
            return anchor_result

        recovered_samples = (
            self._flight_landing_sample_count
        )

        self._flight_mode_active = False
        self._flight_entry_ns = None

        self._flight_landing_sample_count = 0
        self._last_flight_landing_sequence = None

        self._flight_anchor_invalidation_performed = False

        self._flight_recovery_count += 1

        self._reset_pelvis_velocity_baseline()

        self.get_logger().info(
            "Flight landing recovery completed: "
            f"recovery_count={self._flight_recovery_count} "
            f"accepted_samples={recovered_samples}; "
            "support anchors were rebuilt and the "
            "pelvis-velocity baseline was reset."
        )

        return (
            True,
            FloatingBaseState.STATUS_INITIALIZING_STATE,
            "flight landing recovery accepted",
        )

    def _handle_flight_landing_recovery_hold(
        self,
        *,
        status: int,
        reason: str,
    ) -> None:
        """Hold support reconstruction while landing is qualified."""

        self._flight_recovery_hold_count += 1

        self._clear_current_support_translation_state()
        self._clear_current_support_quality_state()
        self._clear_current_pelvis_velocity_state()
        self._reset_pelvis_velocity_baseline()

        self._estimator_mode = FloatingBaseState.MODE_INITIALIZING
        self._status_code = status
        self._status_reason = reason

        self._restart_initialization_progress(
            reason=(
                "flight landing recovery hold: "
                f"{reason}"
            )
        )

        if (
            self._flight_recovery_hold_count == 1
            or self._flight_recovery_hold_count % 100 == 0
        ):
            self.get_logger().info(
                "Holding estimator during flight landing recovery: "
                f"{reason}."
            )

    def _clear_current_pose_fusion_state(
        self,
    ) -> None:
        """Clear fused pose belonging only to the current callback."""

        self._current_pose_fusion_valid = False

        self._current_odom_to_pelvis_fused_transform = None
        self._current_fused_pelvis_position_odom_m = None

        self._current_fused_pelvis_orientation_odom_xyzw = (
            None
        )

        self._current_pose_fusion_orientation_step_rad = None
        self._current_pose_discontinuity_translation_step_m = None

        self._current_pose_fusion_quaternion_input_norm = (
            None
        )

        self._current_pose_fusion_quaternion_correction = (
            None
        )

    def _reset_pose_fusion_state(
        self,
    ) -> None:
        """Clear current and persistent pose-fusion continuity state."""

        self._clear_current_pose_fusion_state()

        self._previous_fused_pelvis_orientation_odom_xyzw = (
            None
        )

        self._previous_pose_fusion_header_ns = None

        self._previous_fused_pelvis_position_odom_m = None

    def _fuse_pelvis_orientation_and_support_translation(
        self,
        *,
        header_ns: int,
    ) -> Tuple[bool, int, str]:
        """Compose the complete internal odom-to-pelvis pose."""

        if not self._current_support_translation_valid:
            return (
                False,
                FloatingBaseState.STATUS_WAITING_FOR_INPUT,
                "support-derived pelvis translation is unavailable",
            )

        if not self._current_support_quality_valid:
            return (
                False,
                FloatingBaseState.STATUS_WAITING_FOR_INPUT,
                "support quality has not authorized pose fusion",
            )

        if self._current_pelvis_position_odom_m is None:
            return (
                False,
                FloatingBaseState.STATUS_WAITING_FOR_INPUT,
                "support-derived pelvis position is unavailable",
            )

        if (
            self._pose_fusion_require_gyro_bias_valid
            and not self._gyro_bias_valid
        ):
            return (
                False,
                FloatingBaseState.STATUS_WAITING_FOR_INPUT,
                "gyroscope bias is not yet valid for pose fusion",
            )

        if (
            not self._orientation_propagation_active
            or self._propagated_imu_orientation_odom_xyzw
            is None
        ):
            return (
                False,
                FloatingBaseState.STATUS_WAITING_FOR_INPUT,
                "propagated pelvis orientation is unavailable",
            )

        previous_orientation = (
            self._previous_fused_pelvis_orientation_odom_xyzw
        )

        previous_header_ns = (
            self._previous_pose_fusion_header_ns
        )

        previous_position = (
            self._previous_fused_pelvis_position_odom_m
        )

        translation_step_m = 0.0

        if previous_position is not None:
            delta_x = (
                self._current_pelvis_position_odom_m[0]
                - previous_position[0]
            )

            delta_y = (
                self._current_pelvis_position_odom_m[1]
                - previous_position[1]
            )

            delta_z = (
                self._current_pelvis_position_odom_m[2]
                - previous_position[2]
            )

            translation_step_m = sqrt(
                delta_x * delta_x
                + delta_y * delta_y
                + delta_z * delta_z
            )

            translation_limit_m = (
                self._pose_discontinuity_maximum_translation_step_m
            )

            if (
                not isfinite(translation_step_m)
                or translation_step_m
                > translation_limit_m
            ):
                self._current_pose_discontinuity_translation_step_m = (
                    translation_step_m
                )

                return (
                    False,
                    FloatingBaseState.STATUS_INITIALIZING_STATE,
                    "pose discontinuity: translation "
                    f"detected_step_m={translation_step_m:.9f} "
                    f"limit_m={translation_limit_m:.9f}",
                )

        if previous_header_ns is not None:
            fusion_dt_sec = (
                header_ns - previous_header_ns
            ) * 1.0e-9

            maximum_gap_sec = float(
                self._config[
                    "max_propagation_dt_sec"
                ]
            )

            if (
                not isfinite(fusion_dt_sec)
                or fusion_dt_sec <= 0.0
                or fusion_dt_sec > maximum_gap_sec
            ):
                previous_orientation = None

                self._previous_fused_pelvis_orientation_odom_xyzw = (
                    None
                )

                self._previous_pose_fusion_header_ns = None

                self._pose_fusion_baseline_reset_count += 1

                self.get_logger().warning(
                    "Pelvis pose-fusion continuity baseline reset: "
                    f"dt_sec={fusion_dt_sec:.9f} "
                    f"maximum_gap_sec={maximum_gap_sec:.9f} "
                    f"reset_count="
                    f"{self._pose_fusion_baseline_reset_count}."
                )

        try:
            result = (
                fuse_support_translation_and_orientation(
                    support_position_odom_m=(
                        self._current_pelvis_position_odom_m
                    ),
                    propagated_orientation_odom_xyzw=(
                        self._propagated_imu_orientation_odom_xyzw
                    ),
                    previous_orientation_odom_xyzw=(
                        previous_orientation
                    ),
                    maximum_orientation_step_rad=(
                        self._pose_fusion_maximum_orientation_step_rad
                    ),
                )
            )

            validate_rigid_transform(
                result.transform
            )

        except ValueError as exception:
            exception_text = str(exception)

            if (
                "orientation step exceeds limit"
                in exception_text.lower()
            ):
                return (
                    False,
                    FloatingBaseState.STATUS_INITIALIZING_STATE,
                    "pose discontinuity: orientation "
                    f"{exception_text}",
                )

            return (
                False,
                FloatingBaseState.STATUS_IMU_INVALID,
                "pelvis pose fusion failed: "
                f"{exception}",
            )

        self._current_odom_to_pelvis_fused_transform = (
            result.transform
        )

        self._current_fused_pelvis_position_odom_m = (
            result.position_odom_m
        )

        self._current_fused_pelvis_orientation_odom_xyzw = (
            result.orientation_odom_xyzw
        )

        self._current_pose_fusion_orientation_step_rad = (
            result.orientation_step_rad
        )

        self._current_pose_discontinuity_translation_step_m = (
            translation_step_m
        )

        self._current_pose_fusion_quaternion_input_norm = (
            result.quaternion_input_norm
        )

        self._current_pose_fusion_quaternion_correction = (
            result.quaternion_normalization_correction
        )

        self._current_pose_fusion_valid = True
        self._pose_fusion_valid_state_count += 1

        self._previous_fused_pelvis_position_odom_m = (
            result.position_odom_m
        )

        self._previous_fused_pelvis_orientation_odom_xyzw = (
            result.orientation_odom_xyzw
        )

        self._previous_pose_fusion_header_ns = header_ns

        fused_yaw_rad = self._yaw_from_quaternion_xyzw(
            result.orientation_odom_xyzw
        )

        if self._pose_fusion_valid_state_count == 1:
            self.get_logger().info(
                "Accepted first fused pelvis pose: "
                f"translation_source='support_anchor' "
                f"orientation_source="
                f"{self._pose_fusion_orientation_source!r} "
                f"position_odom_m="
                f"{result.position_odom_m} "
                f"orientation_odom_xyzw="
                f"{result.orientation_odom_xyzw} "
                f"fused_yaw_rad={fused_yaw_rad:.9f}."
            )

        elif (
            self._pose_fusion_valid_state_count % 100
            == 0
        ):
            self.get_logger().info(
                "Pelvis pose fusion progress: "
                f"count={self._pose_fusion_valid_state_count} "
                f"position_odom_m="
                f"{result.position_odom_m} "
                f"fused_yaw_rad={fused_yaw_rad:.9f} "
                f"orientation_step_rad="
                f"{result.orientation_step_rad:.9f} "
                f"quaternion_input_norm="
                f"{result.quaternion_input_norm:.9f}."
            )

        return (
            True,
            FloatingBaseState.STATUS_INITIALIZING_STATE,
            "pelvis orientation and support translation fused",
        )

    def _handle_pose_fusion_rejection(
        self,
        *,
        status: int,
        reason: str,
    ) -> None:
        """Wait for prerequisites or reject a malformed fused pose."""

        if (
            status
            == FloatingBaseState.STATUS_WAITING_FOR_INPUT
        ):
            self._pose_fusion_wait_state_count += 1

            self._clear_current_pose_fusion_state()
            self._reset_pelvis_velocity_baseline()

            self._estimator_mode = (
                FloatingBaseState.MODE_INITIALIZING
            )

            self._status_code = status
            self._status_reason = reason

            # This is deliberately not a call to
            # _restart_initialization_progress().
            #
            # Gyroscope-bias collection and orientation
            # initialization must continue while pose fusion
            # waits for their completion.
            if (
                self._pose_fusion_wait_state_count == 1
                or self._pose_fusion_wait_state_count % 100
                == 0
            ):
                self.get_logger().info(
                    "Waiting for pelvis pose fusion prerequisite: "
                    f"{reason}; "
                    f"wait_count="
                    f"{self._pose_fusion_wait_state_count} "
                    f"valid="
                    f"{self._pose_fusion_valid_state_count}."
                )

            return

        self._pose_fusion_rejected_state_count += 1
        self._last_pose_fusion_rejection_reason = reason

        self._clear_current_pose_fusion_state()
        self._reset_pelvis_velocity_baseline()

        self._estimator_mode = FloatingBaseState.MODE_INITIALIZING
        self._status_code = status
        self._status_reason = reason

        self._restart_initialization_progress(
            reason=(
                "pelvis pose-fusion rejection: "
                f"{reason}"
            )
        )

        if (
            self._pose_fusion_rejected_state_count == 1
            or self._pose_fusion_rejected_state_count % 100
            == 0
        ):
            self.get_logger().warning(
                "Rejected pelvis pose fusion: "
                f"{reason}; "
                f"valid="
                f"{self._pose_fusion_valid_state_count} "
                f"rejected="
                f"{self._pose_fusion_rejected_state_count}."
            )

    def _create_floating_base_state_publisher(self):
        """Create the canonical control-facing state publisher."""

        qos_profile = QoSProfile(
            history=QoSHistoryPolicy.KEEP_LAST,
            depth=10,
            reliability=QoSReliabilityPolicy.RELIABLE,
            durability=QoSDurabilityPolicy.VOLATILE,
        )

        return self.create_publisher(
            FloatingBaseState,
            self._config["floating_base_state_topic"],
            qos_profile,
        )

    def _publish_current_floating_base_state(
        self,
        *,
        message: HumanoidState,
        header_ns: int,
    ) -> None:
        """Publish one complete valid estimator state."""

        prerequisites = (
            self._odom_origin_initialized,
            self._gyro_bias_valid,
            self._orientation_propagation_active,
            self._accelerometer_gravity_initialized,
            self._current_support_mode_operational,
            self._current_pose_fusion_valid,
            self._current_pelvis_velocity_valid,
        )

        if not all(prerequisites):
            return

        if (
            self._current_support_mode is None
            or self._current_fused_pelvis_position_odom_m
            is None
            or self._current_fused_pelvis_orientation_odom_xyzw
            is None
            or self._current_pelvis_linear_velocity_odom_mps
            is None
            or self._latest_bias_corrected_angular_velocity_imu_radps
            is None
        ):
            return

        published_sequence = int(
            self._next_sequence
        )

        status_reason = (
            "complete floating-base state ready"
        )

        covariance_policy = OutputCovariancePolicy(
            pose_position_stddev_m=float(
                self._config[
                    "floating_base_pose_position_stddev_m"
                ]
            ),
            pose_orientation_stddev_rad=float(
                self._config[
                    "floating_base_pose_orientation_stddev_rad"
                ]
            ),
            linear_velocity_stddev_mps=float(
                self._config[
                    "floating_base_linear_velocity_stddev_mps"
                ]
            ),
            angular_velocity_stddev_radps=float(
                self._config[
                    "floating_base_angular_velocity_stddev_radps"
                ]
            ),
        )

        try:
            output = build_floating_base_state(
                header_ns=header_ns,
                odom_frame_id=str(
                    self._config["odom_frame_id"]
                ),
                sequence=published_sequence,
                epoch=int(self._epoch),
                estimator_mode=(
                    FloatingBaseState.MODE_READY
                ),
                contact_support_mode=int(
                    self._current_support_mode
                ),
                status_code=(
                    FloatingBaseState.STATUS_OK
                ),
                status_reason=status_reason,
                pelvis_position_odom_m=(
                    self._current_fused_pelvis_position_odom_m
                ),
                pelvis_orientation_odom_xyzw=(
                    self._current_fused_pelvis_orientation_odom_xyzw
                ),
                pelvis_linear_velocity_odom_mps=(
                    self._current_pelvis_linear_velocity_odom_mps
                ),
                pelvis_angular_velocity_pelvis_radps=(
                    self._latest_bias_corrected_angular_velocity_imu_radps
                ),
                covariance_policy=covariance_policy,
            )

        except ValueError as exception:
            self._floating_base_output_rejected_count += 1

            self._estimator_mode = getattr(
                FloatingBaseState,
                "MODE_DEGRADED",
                FloatingBaseState.MODE_INITIALIZING,
            )

            self._status_code = getattr(
                FloatingBaseState,
                "STATUS_OUTPUT_INVALID",
                FloatingBaseState.STATUS_INITIALIZING_STATE,
            )

            self._status_reason = (
                "FloatingBaseState assembly failed: "
                f"{exception}"
            )

            self.get_logger().error(
                self._status_reason
            )

            return

        #######################################################################
        # SOURCE TIMING AND CONTACT METADATA
        #######################################################################

        output.joint_state_stamp.sec = int(
            message.joint_stamp.sec
        )

        output.joint_state_stamp.nanosec = int(
            message.joint_stamp.nanosec
        )

        output.imu_stamp.sec = int(
            message.imu_stamp.sec
        )

        output.imu_stamp.nanosec = int(
            message.imu_stamp.nanosec
        )

        output.joint_state_age_sec = float(
            message.joint_age_sec
        )

        output.imu_age_sec = float(
            message.imu_age_sec
        )

        output.joint_imu_skew_sec = float(
            message.source_skew_sec
        )

        output.propagation_age_sec = 0.0
        output.translation_correction_age_sec = 0.0

        output.external_odom_present = False
        output.external_odom_age_sec = 0.0
        output.external_aiding_active = False

        contact_message = self._latest_contact_state

        if contact_message is not None:
            output.contact_state_present = True

            output.contact_state_stamp.sec = int(
                contact_message.source_stamp.sec
            )

            output.contact_state_stamp.nanosec = int(
                contact_message.source_stamp.nanosec
            )

            contact_stamp_ns = (
                int(contact_message.source_stamp.sec)
                * 1_000_000_000
                + int(contact_message.source_stamp.nanosec)
            )

            output.contact_state_age_sec = max(
                0.0,
                (
                    header_ns
                    - contact_stamp_ns
                )
                / 1_000_000_000.0,
            )

            output.left_contact_confidence = float(
                contact_message.left_contact_confidence
            )

            output.right_contact_confidence = float(
                contact_message.right_contact_confidence
            )

        else:
            output.contact_state_present = False
            output.contact_state_age_sec = 0.0
            output.left_contact_confidence = 0.0
            output.right_contact_confidence = 0.0

        self._floating_base_state_publisher.publish(
            output
        )

        self._published_floating_base_state_count += 1

        self._last_published_floating_base_sequence = (
            published_sequence
        )

        self._next_sequence = (
            published_sequence + 1
        ) & 0xFFFFFFFFFFFFFFFF

        self._estimator_mode = (
            FloatingBaseState.MODE_READY
        )

        self._status_code = (
            FloatingBaseState.STATUS_OK
        )

        self._status_reason = status_reason

        if (
            self._published_floating_base_state_count
            == 1
        ):
            self.get_logger().info(
                "Published first FloatingBaseState: "
                f"topic="
                f"{self._config['floating_base_state_topic']!r} "
                f"sequence={published_sequence} "
                f"epoch={self._epoch} "
                f"support_mode="
                f"{self._current_support_mode} "
                f"position_odom_m="
                f"{self._current_fused_pelvis_position_odom_m} "
                f"mode={self._estimator_mode} "
                f"status={self._status_code}."
            )

        elif (
            self._published_floating_base_state_count
            % 100
            == 0
        ):
            self.get_logger().info(
                "FloatingBaseState publication progress: "
                f"count="
                f"{self._published_floating_base_state_count} "
                f"sequence={published_sequence} "
                f"epoch={self._epoch} "
                f"support_mode="
                f"{self._current_support_mode}."
            )

    def _synchronized_state_callback(
        self,
        message: HumanoidState,
    ) -> None:
        """Apply structural, timing and epoch-transition gates.

        A backward header timestamp is handled before source-sequence
        monotonicity. This permits a simulator restart to reset both ROS time
        and the Layer 03-01 source sequence.
        """
        self._clear_current_forward_kinematics_state()
        self._clear_current_support_translation_state()
        self._clear_current_support_quality_state()
        self._clear_current_support_mode_state()
        self._clear_current_support_handover_state()
        self._clear_current_contact_stream_state()
        self._clear_current_flight_boundary_state()
        self._clear_current_pose_fusion_state()
        self._clear_current_pelvis_velocity_state()


        self._received_state_count += 1
        self._last_received_state = message

        (
            structure_valid,
            rejection_status,
            validation_reason,
        ) = self._validate_synchronized_state_structure(message)

        if structure_valid:
            received_joint_names = tuple(message.joint_names)

            if self._canonical_joint_names is None:
                self._canonical_joint_names = received_joint_names

            elif received_joint_names != self._canonical_joint_names:
                structure_valid = False
                rejection_status = (
                    FloatingBaseState.STATUS_JOINT_STATE_INVALID
                )
                validation_reason = (
                    "joint_names order changed after the canonical order "
                    "was latched"
                )

        if not structure_valid:
            self._handle_structural_rejection(
                rejection_status,
                validation_reason,
            )
            return

        self._structurally_valid_state_count += 1
        self._last_structurally_valid_state = message

        timing_result = self._validate_synchronized_state_timing(
            message
        )

        (
            timing_valid,
            timing_status,
            timing_reason,
            header_ns,
            joint_ns,
            imu_ns,
            source_sequence,
            sequence_gap,
        ) = timing_result

        reset_triggered = False

        if (
            not timing_valid
            and timing_status == FloatingBaseState.STATUS_TIME_RESET
        ):
            reset_triggered = True

            self._begin_new_epoch(
                reset_reason=timing_reason,
                triggering_message=message,
            )

            # The old timing and sequence baselines have been cleared.
            # Revalidate the same message as the first candidate of the
            # newly established epoch.
            (
                timing_valid,
                timing_status,
                timing_reason,
                header_ns,
                joint_ns,
                imu_ns,
                source_sequence,
                sequence_gap,
            ) = self._validate_synchronized_state_timing(message)

        if not timing_valid:
            self._handle_timing_rejection(
                timing_status,
                timing_reason,
            )
            return

        assert header_ns is not None
        assert joint_ns is not None
        assert imu_ns is not None
        assert source_sequence is not None

        self._timing_valid_state_count += 1
        self._epoch_timing_valid_state_count += 1
        self._last_timing_valid_state = message

        # Baselines advance only after the complete timing gate passes.
        self._last_timing_valid_header_ns = header_ns
        self._last_timing_valid_joint_ns = joint_ns
        self._last_timing_valid_imu_ns = imu_ns
        self._last_timing_valid_source_sequence = source_sequence

        if sequence_gap > 0:
            self._source_sequence_gap_count += sequence_gap
            self._epoch_source_sequence_gap_count += sequence_gap
            self._source_sequence_gap_event_count += 1

            if (
                self._source_sequence_gap_event_count == 1
                or self._source_sequence_gap_event_count % 100 == 0
            ):
                self.get_logger().warning(
                    "Accepted synchronized state after source-sequence gap: "
                    f"epoch={self._epoch} "
                    f"missing_messages={sequence_gap} "
                    f"epoch_missing_messages="
                    f"{self._epoch_source_sequence_gap_count} "
                    f"total_missing_messages="
                    f"{self._source_sequence_gap_count} "
                    f"gap_events="
                    f"{self._source_sequence_gap_event_count}."
                )

        (
            model_joint_contract_valid,
            model_joint_contract_status,
            model_joint_contract_reason,
            state_joint_to_model_indices,
        ) = self._validate_state_joint_model_contract(
            message
        )

        if not model_joint_contract_valid:
            self._handle_model_joint_contract_rejection(
                model_joint_contract_status,
                model_joint_contract_reason,
            )
            return

        assert state_joint_to_model_indices is not None

        self._model_joint_contract_valid_state_count += 1

        self._state_joint_to_model_indices = (
            state_joint_to_model_indices
        )

        self._state_joint_model_contract_valid = True

        if self._model_joint_contract_valid_state_count == 1:
            self.get_logger().info(
                "Accepted first state joint/model contract: "
                f"state_joints={len(message.joint_names)} "
                f"model_movable_joints="
                f"{len(self._robot_model_contract.movable_joint_names)} "
                "all_state_joints_movable=True; "
                "forward kinematics remain pending."
            )

        (
            joint_numerically_valid,
            joint_numerical_status,
            joint_numerical_reason,
            validated_joint_positions_rad,
            validated_joint_velocities_radps,
        ) = self._validate_joint_state_numerics(message)

        if not joint_numerically_valid:
            self._handle_joint_numerical_rejection(
                joint_numerical_status,
                joint_numerical_reason,
            )
            return

        assert validated_joint_positions_rad is not None
        assert validated_joint_velocities_radps is not None

        self._joint_numerically_valid_state_count += 1

        current_joint_names = tuple(
            message.joint_names
        )

        (
            continuity_valid,
            continuity_status,
            continuity_reason,
            continuity_checked,
        ) = self._evaluate_joint_continuity(
            joint_names=current_joint_names,
            positions_rad=validated_joint_positions_rad,
            velocities_radps=validated_joint_velocities_radps,
            header_ns=header_ns,
            source_sequence=source_sequence,
        )

        if not continuity_valid:
            self._handle_joint_discontinuity_rejection(
                continuity_status,
                continuity_reason,
            )
            return

        if continuity_checked:
            self._joint_continuity_verified_state_count += 1

            if self._joint_continuity_verified_state_count == 1:
                self.get_logger().info(
                    "Accepted first joint-continuity transition: "
                    f"maximum_step_rad="
                    f"{self._last_joint_continuity_max_step_rad:.6f} "
                    f"maximum_velocity_residual_rad="
                    f"{self._last_joint_continuity_max_residual_rad:.6f}."
                )

        else:
            self._joint_continuity_rebaseline_count += 1

            self.get_logger().info(
                "Joint continuity baseline established: "
                f"source_sequence={source_sequence} "
                f"header_ns={header_ns} "
                f"rebaseline_count="
                f"{self._joint_continuity_rebaseline_count}; "
                f"reason={continuity_reason}."
            )

        self._commit_joint_continuity_baseline(
            positions_rad=validated_joint_positions_rad,
            velocities_radps=validated_joint_velocities_radps,
            header_ns=header_ns,
            source_sequence=source_sequence,
        )

        self._latest_valid_joint_names = current_joint_names

        self._latest_valid_joint_positions_rad = (
            validated_joint_positions_rad
        )

        self._latest_valid_joint_velocities_radps = (
            validated_joint_velocities_radps
        )

        if self._joint_numerically_valid_state_count == 1:
            maximum_abs_position = max(
                abs(value)
                for value in validated_joint_positions_rad
            )

            maximum_abs_velocity = max(
                abs(value)
                for value in validated_joint_velocities_radps
            )

            self.get_logger().info(
                "Accepted first numerically valid joint state: "
                f"joints={len(validated_joint_positions_rad)} "
                f"maximum_abs_position_rad="
                f"{maximum_abs_position:.6f} "
                f"maximum_abs_velocity_radps="
                f"{maximum_abs_velocity:.6f}; "
                "per-joint URDF limits remain pending."
            )

        (
            effort_contract_valid,
            effort_contract_status,
            effort_contract_reason,
            effort_available,
            validated_joint_efforts_nm,
        ) = self._validate_joint_effort_contract(message)

        if not effort_contract_valid:
            self._handle_joint_effort_rejection(
                effort_contract_status,
                effort_contract_reason,
            )
            return

        if effort_available:
            assert validated_joint_efforts_nm is not None

            self._joint_effort_available_state_count += 1
            self._latest_valid_joint_efforts_nm = (
                validated_joint_efforts_nm
            )

            self._actuator_effort_feedback_quality = (
                EFFORT_FEEDBACK_QUALITY_COMPLETE
            )

            if self._joint_effort_available_state_count == 1:
                maximum_abs_effort = max(
                    abs(value)
                    for value in validated_joint_efforts_nm
                )

                self.get_logger().info(
                    "Accepted first complete joint effort vector: "
                    f"joints={len(validated_joint_efforts_nm)} "
                    f"maximum_abs_effort_nm="
                    f"{maximum_abs_effort:.6f} "
                    f"feedback_quality="
                    f"{self._actuator_effort_feedback_quality:.1f}; "
                    "effort remains optional supporting evidence."
                )

        else:
            self._joint_effort_unavailable_state_count += 1

            # Explicitly clear any earlier vector. Carrying it forward would
            # incorrectly convert stale effort into current feedback.
            self._latest_valid_joint_efforts_nm = None

            self._actuator_effort_feedback_quality = (
                EFFORT_FEEDBACK_QUALITY_UNAVAILABLE
            )

            if not self._effort_unavailable_contract_logged:
                self._effort_unavailable_contract_logged = True

                self.get_logger().info(
                    "Joint effort feedback unavailable: "
                    "effort_valid=False; all effort array contents are "
                    "ignored, no earlier effort vector is reused, "
                    "and estimator initialization remains admissible; "
                    "feedback_quality=0.0."
                )

        (
            imu_contract_valid,
            imu_contract_status,
            imu_contract_reason,
        ) = self._validate_imu_interface_contract(message)

        if not imu_contract_valid:
            self._handle_imu_contract_rejection(
                imu_contract_status,
                imu_contract_reason,
            )
            return

        self._imu_contract_valid_state_count += 1
        self._last_imu_contract_valid_state = message

        if self._imu_contract_valid_state_count == 1:
            self.get_logger().info(
                "Accepted first IMU interface contract: "
                f"frame_id={message.header.frame_id!r} "
                f"axis_convention="
                f"{self._config['imu_axis_convention']!r} "
                f"orientation_semantics="
                f"{self._config['imu_orientation_semantics']!r}; "
                "quaternion and numerical validation pending."
            )

        (
            quaternion_valid,
            quaternion_status,
            quaternion_reason,
            normalized_imu_orientation_xyzw,
            quaternion_norm_error,
        ) = self._validate_and_normalize_orientation_quaternion(
            message
        )

        if not quaternion_valid:
            self._handle_quaternion_rejection(
                quaternion_status,
                quaternion_reason,
            )
            return

        assert normalized_imu_orientation_xyzw is not None

        self._quaternion_valid_state_count += 1
        self._latest_normalized_imu_orientation_xyzw = (
            normalized_imu_orientation_xyzw
        )

        if (
            quaternion_norm_error
            > QUATERNION_CORRECTION_REPORT_EPSILON
        ):
            self._quaternion_normalization_count += 1

        if self._quaternion_valid_state_count == 1:
            self.get_logger().info(
                "Accepted first orientation quaternion: "
                f"raw_norm_error={quaternion_norm_error:.12f} "
                f"normalized_xyzw="
                f"{normalized_imu_orientation_xyzw}; "
                "initial orientation averaging active."
            )

        (
            gyroscope_valid,
            gyroscope_status,
            gyroscope_reason,
            angular_velocity_imu_radps,
        ) = self._validate_gyroscope_vector(message)

        if not gyroscope_valid:
            self._handle_gyroscope_rejection(
                gyroscope_status,
                gyroscope_reason,
            )
            return

        assert angular_velocity_imu_radps is not None

        self._gyroscope_valid_state_count += 1

        self._latest_valid_angular_velocity_imu_radps = (
            angular_velocity_imu_radps
        )

        if self._gyroscope_valid_state_count == 1:
            self.get_logger().info(
                "Accepted first gyroscope vector: "
                f"angular_velocity_imu_radps="
                f"{angular_velocity_imu_radps}; "
                "startup bias calibration remains pending."
            )

        (
            accelerometer_valid,
            accelerometer_status,
            accelerometer_reason,
            specific_force_imu_mps2,
        ) = self._validate_accelerometer_vector(message)

        if not accelerometer_valid:
            self._handle_accelerometer_rejection(
                accelerometer_status,
                accelerometer_reason,
            )
            return

        assert specific_force_imu_mps2 is not None

        self._accelerometer_valid_state_count += 1

        self._latest_valid_specific_force_imu_mps2 = (
            specific_force_imu_mps2
        )

        if self._accelerometer_valid_state_count == 1:
            self.get_logger().info(
                "Accepted first accelerometer vector: "
                f"specific_force_imu_mps2="
                f"{specific_force_imu_mps2}; "
                "gravity removal waits for valid gyro bias "
                "and propagated orientation."
            )


        (
            forward_kinematics_valid,
            forward_kinematics_status,
            forward_kinematics_reason,
        ) = self._evaluate_pelvis_to_foot_forward_kinematics(
            joint_names=current_joint_names,
            positions_rad=validated_joint_positions_rad,
            header_ns=header_ns,
        )

        if not forward_kinematics_valid:
            self._handle_forward_kinematics_rejection(
                forward_kinematics_status,
                forward_kinematics_reason,
            )
            return

        (
            contact_stream_live,
            contact_stream_dropout_condition,
            contact_stream_status,
            contact_stream_reason,
        ) = self._evaluate_contact_stream_liveness(
            header_ns=header_ns,
        )

        if not contact_stream_live:
            self._handle_contact_stream_unavailable(
                dropout_condition=(
                    contact_stream_dropout_condition
                ),
                status=contact_stream_status,
                reason=contact_stream_reason,
            )
            return

        (
            support_mode_valid,
            support_mode_operational,
            support_mode_status,
            support_mode_reason,
        ) = self._qualify_latest_contact_state(
            header_ns=header_ns,
        )

        if not support_mode_valid:
            self._handle_support_mode_rejection(
                support_mode_status,
                support_mode_reason,
            )
            return

        self._advance_initialization_state(
            message=message,
            header_ns=header_ns,
            source_sequence=source_sequence,
            normalized_imu_orientation_xyzw=(
                normalized_imu_orientation_xyzw
            ),
        )

        self._update_gyro_bias_and_orientation(
            message=message,
            header_ns=header_ns,
            angular_velocity_radps=(
                angular_velocity_imu_radps
            ),
            normalized_reference_orientation_xyzw=(
                normalized_imu_orientation_xyzw
            ),
        )

        (
            flight_boundary_active,
            flight_boundary_status,
            flight_boundary_reason,
        ) = self._evaluate_flight_mode_boundary()

        if flight_boundary_active:
            self._handle_flight_mode_suspension(
                status=flight_boundary_status,
                reason=flight_boundary_reason,
            )
            return

        if not support_mode_operational:
            self._handle_support_mode_hold(
                support_mode_status,
                support_mode_reason,
            )
            return

        (
            contact_recovery_valid,
            contact_recovery_status,
            contact_recovery_reason,
        ) = self._evaluate_contact_stream_recovery()

        if not contact_recovery_valid:
            self._handle_contact_stream_recovery_hold(
                status=contact_recovery_status,
                reason=contact_recovery_reason,
            )
            return

        (
            flight_landing_recovery_valid,
            flight_landing_recovery_status,
            flight_landing_recovery_reason,
        ) = self._evaluate_flight_landing_recovery(
            header_ns=header_ns,
        )

        if not flight_landing_recovery_valid:
            self._handle_flight_landing_recovery_hold(
                status=flight_landing_recovery_status,
                reason=flight_landing_recovery_reason,
            )
            return

        (
            support_translation_valid,
            support_translation_status,
            support_translation_reason,
        ) = self._reconstruct_pelvis_translation_from_support_anchor(
            header_ns=header_ns,
        )

        if not support_translation_valid:
            self._handle_support_translation_rejection(
                support_translation_status,
                support_translation_reason,
            )
            return

        (
            support_quality_valid,
            support_quality_status,
            support_quality_reason,
        ) = self._evaluate_support_constraint_quality()

        if not support_quality_valid:
            self._handle_support_quality_rejection(
                support_quality_status,
                support_quality_reason,
            )
            return

        (
            pose_fusion_valid,
            pose_fusion_status,
            pose_fusion_reason,
        ) = self._fuse_pelvis_orientation_and_support_translation(
            header_ns=header_ns,
        )

        if not pose_fusion_valid:
            if pose_fusion_reason.startswith(
                "pose discontinuity:"
            ):
                self._begin_new_epoch(
                    reset_reason=pose_fusion_reason,
                    triggering_message=message,
                )
                return

            self._handle_pose_fusion_rejection(
                status=pose_fusion_status,
                reason=pose_fusion_reason,
            )
            return

        (
            pelvis_velocity_valid,
            pelvis_velocity_status,
            pelvis_velocity_reason,
        ) = self._estimate_pelvis_linear_velocity_from_support_translation(
            header_ns=header_ns,
        )

        if not pelvis_velocity_valid:
            self._handle_pelvis_velocity_rejection(
                pelvis_velocity_status,
                pelvis_velocity_reason,
            )
            return



        self._update_accelerometer_and_gravity(
            message=message,
            specific_force_imu_mps2=(
                specific_force_imu_mps2
            ),
            angular_velocity_imu_radps=(
                angular_velocity_imu_radps
            ),
        )

        self._estimator_mode = FloatingBaseState.MODE_INITIALIZING
        self._status_code = FloatingBaseState.STATUS_INITIALIZING_STATE

        if (
            self._accelerometer_gravity_initialized
            and self._gravity_removal_active
        ):
            self._status_reason = (
                f"epoch {self._epoch} roll/pitch correction and "
                "gravity removal active; "
                "linear velocity and position initialization pending"
            )

        elif self._gyro_bias_valid:
            self._status_reason = (
                f"epoch {self._epoch} gyroscope bias valid and "
                "orientation propagation active; "
                "waiting for valid accelerometer gravity processing"
            )

        elif self._odom_origin_initialized:
            self._status_reason = (
                f"epoch {self._epoch} collecting gyroscope bias: "
                f"{len(self._gyro_bias_samples)}/"
                f"{int(self._config['gyro_bias_sample_count'])}"
            )

        else:
            self._status_reason = (
                f"epoch {self._epoch} collecting initialization samples: "
                f"{self._initialization_sample_count}/"
                f"{int(self._config['initialization_sample_count'])}"
            )

        if reset_triggered:
            self.get_logger().info(
                "Accepted reset-triggering HumanoidState as the first "
                f"timing-valid input of epoch={self._epoch}: "
                f"source_sequence={source_sequence}; "
                f"header_ns={header_ns}; "
                "numerical validation pending; "
                f"accepted estimator sequence remains "
                f"{self._next_sequence}."
            )

        elif self._epoch_timing_valid_state_count == 1:
            self.get_logger().info(
                "Accepted first timing-valid HumanoidState: "
                f"epoch={self._epoch} "
                f"source_sequence={source_sequence} "
                f"joint_age={float(message.joint_age_sec):.6f}s "
                f"imu_age={float(message.imu_age_sec):.6f}s "
                f"source_skew={float(message.source_skew_sec):.6f}s; "
                "numerical validation pending; "
                f"accepted estimator sequence remains "
                f"{self._next_sequence}."
            )

        elif self._received_state_count % 500 == 0:
            self.get_logger().info(
                "Synchronized-state timing progress: "
                f"epoch={self._epoch} "
                f"received={self._received_state_count} "
                f"structurally_valid="
                f"{self._structurally_valid_state_count} "
                f"timing_valid={self._timing_valid_state_count} "
                f"epoch_timing_valid="
                f"{self._epoch_timing_valid_state_count} "
                f"timing_rejected={self._timing_rejected_state_count} "
                f"accepted_estimator_sequence="
                f"{self._next_sequence}"
            )

        self._publish_current_floating_base_state(
            message=message,
            header_ns=header_ns,
        )

    def _load_robot_model_contract(
        self,
    ) -> None:
        """Load and freeze the canonical ASIMOV kinematic tree."""

        contract = load_robot_model_contract(
            package_name=str(
                self._config["robot_model_package"]
            ),
            xacro_relative_path=str(
                self._config[
                    "robot_model_xacro_relative_path"
                ]
            ),
            expected_root_link=str(
                self._config[
                    "robot_model_expected_root_link"
                ]
            ),
            left_foot_link=str(
                self._config["left_foot_frame_id"]
            ),
            right_foot_link=str(
                self._config["right_foot_frame_id"]
            ),
            minimum_link_count=int(
                self._config[
                    "robot_model_minimum_link_count"
                ]
            ),
            minimum_movable_joint_count=int(
                self._config[
                    "robot_model_minimum_movable_joint_count"
                ]
            ),
        )

        self._robot_model_contract: RobotModelContract = (
            contract
        )

        self._imu_mount_contract_mode = str(
            self._config["imu_mount_contract_mode"]
        )

        self._pelvis_imu_mount_parent_frame_id = str(
            self._config["imu_mount_parent_frame_id"]
        )

        self._pelvis_imu_mount_child_frame_id = str(
            self._config["imu_frame_id"]
        )

        self._pelvis_imu_mount_translation_xyz_m = tuple(
            float(value)
            for value in self._config[
                "imu_mount_translation_xyz_m"
            ]
        )

        self._pelvis_imu_mount_rotation_rpy_rad = tuple(
            float(value)
            for value in self._config[
                "imu_mount_rotation_rpy_rad"
            ]
        )

        (
            imu_mount_roll,
            imu_mount_pitch,
            imu_mount_yaw,
        ) = self._pelvis_imu_mount_rotation_rpy_rad

        self._pelvis_imu_mount_quaternion_xyzw = (
            self._quaternion_from_roll_pitch_yaw_xyzw(
                imu_mount_roll,
                imu_mount_pitch,
                imu_mount_yaw,
            )
        )

        self._state_joint_model_contract_valid = False

        self._state_joint_to_model_indices: Optional[
            Tuple[int, ...]
        ] = None

        self._model_joint_contract_valid_state_count = 0
        self._model_joint_contract_rejected_state_count = 0

        self._last_model_joint_contract_rejection_reason = ""

        self.get_logger().info(
            "Robot model loaded and validated: "
            f"package={contract.package_name!r} "
            f"path={contract.xacro_relative_path!r} "
            f"robot={contract.robot_name!r} "
            f"root={contract.root_link!r} "
            f"links={len(contract.link_names)} "
            f"joints={len(contract.joint_names)} "
            f"movable_joints="
            f"{len(contract.movable_joint_names)}."
        )

        self.get_logger().info(
            "Kinematic support paths accepted: "
            f"pelvis_to_left_support_joints="
            f"{contract.left_foot_joint_path} "
            f"pelvis_to_right_support_joints="
            f"{contract.right_foot_joint_path}."
        )

        self.get_logger().info(
            "URDF joint geometry extracted: "
            f"origins_xyz="
            f"{len(contract.joint_origin_xyz_by_name)} "
            f"origins_rpy="
            f"{len(contract.joint_origin_rpy_by_name)} "
            f"axes="
            f"{len(contract.joint_axis_xyz_by_name)} "
            f"movable_axes_normalized="
            f"{len(contract.movable_joint_names)}; "
            "forward-transform evaluation remains pending."
        )

        self.get_logger().info(
            "Fixed pelvis IMU mount accepted: "
            f"mode={self._imu_mount_contract_mode!r} "
            f"parent="
            f"{self._pelvis_imu_mount_parent_frame_id!r} "
            f"child="
            f"{self._pelvis_imu_mount_child_frame_id!r} "
            f"translation_xyz_m="
            f"{self._pelvis_imu_mount_translation_xyz_m} "
            f"rotation_rpy_rad="
            f"{self._pelvis_imu_mount_rotation_rpy_rad} "
            f"quaternion_xyzw="
            f"{self._pelvis_imu_mount_quaternion_xyzw}; "
            "no TF is broadcast in this section."
        )

    def _validate_state_joint_model_contract(
        self,
        message: HumanoidState,
    ) -> Tuple[
        bool,
        int,
        str,
        Optional[Tuple[int, ...]],
    ]:
        """Bind incoming state-joint order to model-joint order."""

        if not bool(
            self._config[
                "require_all_state_joints_in_model"
            ]
        ):
            return (
                True,
                FloatingBaseState.STATUS_INITIALIZING_STATE,
                "state/model joint validation disabled",
                tuple(),
            )

        try:
            model_indices = (
                self._robot_model_contract.state_joint_indices(
                    tuple(message.joint_names)
                )
            )

        except ValueError as exception:
            return (
                False,
                FloatingBaseState.STATUS_JOINT_STATE_INVALID,
                str(exception),
                None,
            )

        return (
            True,
            FloatingBaseState.STATUS_INITIALIZING_STATE,
            "all state joints exist as movable model joints",
            model_indices,
        )

    def _handle_model_joint_contract_rejection(
        self,
        rejection_status: int,
        validation_reason: str,
    ) -> None:
        """Reject one state/model joint-contract mismatch."""

        self._model_joint_contract_rejected_state_count += 1

        self._last_model_joint_contract_rejection_reason = (
            validation_reason
        )

        self._state_joint_model_contract_valid = False
        self._state_joint_to_model_indices = None

        self._latest_valid_joint_names = None
        self._latest_valid_joint_positions_rad = None
        self._latest_valid_joint_velocities_radps = None

        self._estimator_mode = FloatingBaseState.MODE_INITIALIZING
        self._status_code = rejection_status
        self._status_reason = validation_reason

        self._restart_initialization_progress(
            reason=(
                "state/model joint-contract rejection: "
                f"{validation_reason}"
            )
        )

        self._reset_gyro_pipeline_after_rejection(
            reason=validation_reason
        )

        self._reset_accelerometer_pipeline_after_rejection(
            reason=validation_reason
        )

        self._reset_joint_continuity_baseline(
            reason=validation_reason
        )

        self.get_logger().warning(
            "Rejected synchronized HumanoidState model "
            "joint contract: "
            f"{validation_reason}; "
            f"model_contract_valid="
            f"{self._model_joint_contract_valid_state_count} "
            f"model_contract_rejected="
            f"{self._model_joint_contract_rejected_state_count} "
            f"accepted_estimator_sequence="
            f"{self._next_sequence}."
        )

    def _clear_current_forward_kinematics_state(
        self,
    ) -> None:
        """Clear all geometry belonging to the current callback."""

        self._current_forward_kinematics_valid = False
        self._current_forward_kinematics_header_ns = None

        self._current_pelvis_to_left_foot_transform = None
        self._current_pelvis_to_right_foot_transform = None

        self._current_left_foot_translation_pelvis_m = None
        self._current_right_foot_translation_pelvis_m = None

        self._current_left_foot_quaternion_pelvis_xyzw = None
        self._current_right_foot_quaternion_pelvis_xyzw = None

    def _evaluate_pelvis_to_foot_forward_kinematics(
        self,
        *,
        joint_names: Tuple[str, ...],
        positions_rad: Tuple[float, ...],
        header_ns: int,
    ) -> Tuple[bool, int, str]:
        """Evaluate both pelvis-to-support-endpoint transforms."""

        if not self._state_joint_model_contract_valid:
            return (
                False,
                FloatingBaseState.STATUS_JOINT_STATE_INVALID,
                "state/model joint contract is unavailable for "
                "forward kinematics",
            )

        if len(joint_names) != len(positions_rad):
            return (
                False,
                FloatingBaseState.STATUS_JOINT_STATE_INVALID,
                "joint-name and joint-position lengths differ "
                "during forward kinematics",
            )

        joint_position_by_name = {
            joint_name: float(position)
            for joint_name, position
            in zip(joint_names, positions_rad)
        }

        try:
            left_transform = (
                forward_kinematics_for_joint_path(
                    contract=self._robot_model_contract,
                    joint_path=(
                        self._robot_model_contract
                        .left_foot_joint_path
                    ),
                    joint_position_by_name=(
                        joint_position_by_name
                    ),
                )
            )

            right_transform = (
                forward_kinematics_for_joint_path(
                    contract=self._robot_model_contract,
                    joint_path=(
                        self._robot_model_contract
                        .right_foot_joint_path
                    ),
                    joint_position_by_name=(
                        joint_position_by_name
                    ),
                )
            )

            left_translation = (
                rigid_transform_translation(
                    left_transform
                )
            )

            right_translation = (
                rigid_transform_translation(
                    right_transform
                )
            )

            left_quaternion = (
                rigid_transform_quaternion_xyzw(
                    left_transform
                )
            )

            right_quaternion = (
                rigid_transform_quaternion_xyzw(
                    right_transform
                )
            )

        except ValueError as exception:
            return (
                False,
                FloatingBaseState.STATUS_JOINT_STATE_INVALID,
                "pelvis-to-foot forward kinematics failed: "
                f"{exception}",
            )

        left_translation = tuple(
            self._clean_near_zero(value)
            for value in left_translation
        )

        right_translation = tuple(
            self._clean_near_zero(value)
            for value in right_translation
        )

        left_quaternion = tuple(
            self._clean_near_zero(value)
            for value in left_quaternion
        )

        right_quaternion = tuple(
            self._clean_near_zero(value)
            for value in right_quaternion
        )

        self._current_pelvis_to_left_foot_transform = (
            left_transform
        )

        self._current_pelvis_to_right_foot_transform = (
            right_transform
        )

        self._current_left_foot_translation_pelvis_m = (
            left_translation
        )

        self._current_right_foot_translation_pelvis_m = (
            right_translation
        )

        self._current_left_foot_quaternion_pelvis_xyzw = (
            left_quaternion
        )

        self._current_right_foot_quaternion_pelvis_xyzw = (
            right_quaternion
        )

        self._current_forward_kinematics_header_ns = (
            header_ns
        )

        self._current_forward_kinematics_valid = True

        self._forward_kinematics_valid_state_count += 1

        if self._forward_kinematics_valid_state_count == 1:
            self.get_logger().info(
                "Accepted first pelvis-to-foot forward "
                "kinematics: "
                f"left_translation_pelvis_m="
                f"{left_translation} "
                f"right_translation_pelvis_m="
                f"{right_translation} "
                f"left_quaternion_pelvis_xyzw="
                f"{left_quaternion} "
                f"right_quaternion_pelvis_xyzw="
                f"{right_quaternion} "
                f"left_path_joints="
                f"{len(self._robot_model_contract.left_foot_joint_path)} "
                f"right_path_joints="
                f"{len(self._robot_model_contract.right_foot_joint_path)}; "
                "support-foot anchoring remains pending."
            )

        return (
            True,
            FloatingBaseState.STATUS_INITIALIZING_STATE,
            "pelvis-to-foot forward kinematics passed",
        )

    def _handle_forward_kinematics_rejection(
        self,
        rejection_status: int,
        validation_reason: str,
    ) -> None:
        """Reject one state whose leg transforms cannot be evaluated."""

        self._forward_kinematics_rejected_state_count += 1

        self._last_forward_kinematics_rejection_reason = (
            validation_reason
        )

        self._clear_current_forward_kinematics_state()

        self._estimator_mode = FloatingBaseState.MODE_INITIALIZING
        self._status_code = rejection_status
        self._status_reason = validation_reason

        self._restart_initialization_progress(
            reason=(
                "forward-kinematics rejection during "
                f"initialization: {validation_reason}"
            )
        )

        self._reset_gyro_pipeline_after_rejection(
            reason=validation_reason
        )

        self._reset_accelerometer_pipeline_after_rejection(
            reason=validation_reason
        )

        self._reset_joint_continuity_baseline(
            reason=validation_reason
        )

        self.get_logger().warning(
            "Rejected synchronized HumanoidState forward "
            "kinematics: "
            f"{validation_reason}; "
            f"kinematics_valid="
            f"{self._forward_kinematics_valid_state_count} "
            f"kinematics_rejected="
            f"{self._forward_kinematics_rejected_state_count} "
            f"accepted_estimator_sequence="
            f"{self._next_sequence}."
        )

    def _clear_current_support_translation_state(
        self,
    ) -> None:
        """Clear current-message support reconstruction only."""

        self._current_support_translation_valid = False

        self._current_support_to_pelvis_transform = None

        self._current_odom_to_pelvis_kinematic_transform = None

        self._current_pelvis_position_odom_m = None

    def _selected_pelvis_to_support_transform(
        self,
    ) -> Matrix4:
        """Return the configured support endpoint transform."""

        if self._initial_support_foot == "left":
            transform = (
                self._current_pelvis_to_left_foot_transform
            )

        elif self._initial_support_foot == "right":
            transform = (
                self._current_pelvis_to_right_foot_transform
            )

        else:
            raise ValueError(
                "Unsupported initial support foot "
                f"{self._initial_support_foot!r}."
            )

        if transform is None:
            raise ValueError(
                "Selected pelvis-to-support transform "
                "is unavailable."
            )

        return transform

    def _selected_pelvis_to_opposite_foot_transform(
        self,
    ) -> Matrix4:
        """Return the foot transform opposite the configured anchor."""

        if self._initial_support_foot == "left":
            transform = (
                self._current_pelvis_to_right_foot_transform
            )

        elif self._initial_support_foot == "right":
            transform = (
                self._current_pelvis_to_left_foot_transform
            )

        else:
            raise ValueError(
                "Unsupported initial support foot "
                f"{self._initial_support_foot!r}."
            )

        if transform is None:
            raise ValueError(
                "Opposite pelvis-to-foot transform "
                "is unavailable."
            )

        return transform

    def _clear_current_support_handover_state(
        self,
    ) -> None:
        """Clear transition diagnostics belonging to one state callback."""

        self._current_support_transition_name = ""
        self._current_support_handover_performed = False
        self._current_support_handover_pelvis_jump_m = None

    def _reset_dynamic_support_anchor_state(
        self,
    ) -> None:
        """Clear persistent support-transition state for a new epoch."""

        self._active_support_mode = None
        self._active_support_foot = None

        self._last_accepted_odom_to_pelvis_transform = None

        self._clear_current_support_handover_state()

    def _pelvis_to_named_foot_transform(
        self,
        foot: str,
    ) -> Matrix4:
        """Return the current pelvis-to-left/right-foot transform."""

        if foot == "left":
            transform = (
                self._current_pelvis_to_left_foot_transform
            )

        elif foot == "right":
            transform = (
                self._current_pelvis_to_right_foot_transform
            )

        else:
            raise ValueError(
                f"Unsupported foot name {foot!r}."
            )

        if transform is None:
            raise ValueError(
                f"Pelvis-to-{foot}-foot transform is unavailable."
            )

        return transform

    def _odom_anchor_for_named_foot(
        self,
        foot: str,
    ) -> Matrix4:
        """Return the persistent odom anchor for one foot."""

        if foot == self._support_anchor_foot:
            anchor = (
                self._odom_to_support_anchor_transform
            )

        elif foot == self._opposite_anchor_foot:
            anchor = (
                self._odom_to_opposite_foot_anchor_transform
            )

        else:
            raise ValueError(
                "Requested foot has no registered anchor: "
                f"foot={foot!r} "
                f"support_anchor_foot={self._support_anchor_foot!r} "
                f"opposite_anchor_foot={self._opposite_anchor_foot!r}."
            )

        if anchor is None:
            raise ValueError(
                f"Odometry anchor for {foot!r} is unavailable."
            )

        return anchor

    def _set_odom_anchor_for_named_foot(
        self,
        *,
        foot: str,
        anchor: Matrix4,
    ) -> None:
        """Update exactly one existing foot-anchor slot."""

        if foot == self._support_anchor_foot:
            self._odom_to_support_anchor_transform = anchor

        elif foot == self._opposite_anchor_foot:
            self._odom_to_opposite_foot_anchor_transform = anchor

        else:
            raise ValueError(
                "Cannot update unregistered foot anchor: "
                f"{foot!r}."
            )

    def _reconstruct_pelvis_translation_from_support_anchor(
        self,
        *,
        header_ns: int,
    ) -> Tuple[bool, int, str]:
        """Reconstruct continuous pelvis translation for dynamic support."""

        if not self._current_forward_kinematics_valid:
            return (
                False,
                FloatingBaseState.STATUS_JOINT_STATE_INVALID,
                "forward kinematics is unavailable for "
                "dynamic support-foot reconstruction",
            )

        if self._current_support_mode not in {
            SUPPORT_LEFT,
            SUPPORT_RIGHT,
            SUPPORT_DOUBLE,
        }:
            return (
                False,
                FloatingBaseState.STATUS_WAITING_FOR_INPUT,
                "current support mode is not operational for "
                "support-anchor reconstruction",
            )

        if not self._support_anchor_initialized:
            if self._current_support_mode != SUPPORT_DOUBLE:
                return (
                    False,
                    FloatingBaseState.STATUS_WAITING_FOR_INPUT,
                    "initial support-anchor establishment requires "
                    "qualified double support",
                )

            result = (
                self._reconstruct_pelvis_translation_from_initial_support_anchor(
                    header_ns=header_ns,
                )
            )

            if not result[0]:
                return result

            self._active_support_mode = SUPPORT_DOUBLE
            self._active_support_foot = (
                self._initial_support_foot
            )

            self._last_accepted_odom_to_pelvis_transform = (
                self._current_odom_to_pelvis_kinematic_transform
            )

            self._current_support_transition_name = (
                "uninitialized->double"
            )

            self._support_mode_transition_count += 1
            self._double_support_reconstruction_count += 1

            self._reset_pelvis_velocity_baseline()

            self.get_logger().info(
                "Dynamic support-anchor state initialized: "
                f"transition='uninitialized->double' "
                f"reference_foot={self._active_support_foot!r}; "
                "left and right odometry anchors are available."
            )

            return result

        try:
            plan = plan_support_transition(
                previous_mode=self._active_support_mode,
                current_mode=self._current_support_mode,
                initial_support_foot=self._initial_support_foot,
                active_support_foot=self._active_support_foot,
                require_double_support_transition=(
                    self._support_handover_require_double_support_transition
                ),
            )

            pelvis_to_reference = (
                self._pelvis_to_named_foot_transform(
                    plan.reference_foot
                )
            )

            reference_to_pelvis = invert_rigid_transform(
                pelvis_to_reference
            )

            reference_anchor = (
                self._odom_anchor_for_named_foot(
                    plan.reference_foot
                )
            )

            odom_to_pelvis = multiply_matrix4(
                reference_anchor,
                reference_to_pelvis,
            )

            pelvis_position_odom = tuple(
                self._clean_near_zero(value)
                for value in rigid_transform_translation(
                    odom_to_pelvis
                )
            )

            handover_jump_m = 0.0

            if (
                plan.mode_changed
                and self._last_accepted_odom_to_pelvis_transform
                is not None
            ):
                handover_jump_m = (
                    transform_translation_distance(
                        self._last_accepted_odom_to_pelvis_transform,
                        odom_to_pelvis,
                    )
                )

                if (
                    handover_jump_m
                    > self._support_handover_maximum_pelvis_jump_m
                ):
                    raise ValueError(
                        "support transition would create an "
                        "excessive pelvis-position jump: "
                        f"transition={plan.transition_name!r} "
                        f"jump={handover_jump_m:.9f} m "
                        f"limit="
                        f"{self._support_handover_maximum_pelvis_jump_m:.9f} m"
                    )

            if plan.rebase_entering_anchor:
                if plan.entering_foot is None:
                    raise ValueError(
                        "Transition requested an entering-anchor "
                        "rebase without an entering foot."
                    )

                pelvis_to_entering = (
                    self._pelvis_to_named_foot_transform(
                        plan.entering_foot
                    )
                )

                entering_anchor = multiply_matrix4(
                    odom_to_pelvis,
                    pelvis_to_entering,
                )

                self._set_odom_anchor_for_named_foot(
                    foot=plan.entering_foot,
                    anchor=entering_anchor,
                )

                self._support_anchor_handover_count += 1
                self._current_support_handover_performed = True

                self.get_logger().info(
                    "Continuity-safe support-anchor handover accepted: "
                    f"transition={plan.transition_name!r} "
                    f"reference_foot={plan.reference_foot!r} "
                    f"entering_foot={plan.entering_foot!r} "
                    f"pelvis_jump_m={handover_jump_m:.9f}; "
                    "the odom frame remained unchanged."
                )

        except ValueError as exception:
            self._support_anchor_handover_rejected_count += 1

            self._last_support_handover_rejection_reason = str(
                exception
            )

            return (
                False,
                FloatingBaseState.STATUS_WAITING_FOR_INPUT,
                "dynamic support-anchor reconstruction failed: "
                f"{exception}",
            )

        self._current_support_to_pelvis_transform = (
            reference_to_pelvis
        )

        self._current_odom_to_pelvis_kinematic_transform = (
            odom_to_pelvis
        )

        self._current_pelvis_position_odom_m = (
            pelvis_position_odom
        )

        self._current_support_translation_valid = True
        self._support_translation_valid_state_count += 1

        self._current_support_transition_name = (
            plan.transition_name
        )

        self._current_support_handover_pelvis_jump_m = (
            handover_jump_m
        )

        if plan.mode_changed:
            self._support_mode_transition_count += 1

            if plan.reset_velocity_baseline:
                self._reset_pelvis_velocity_baseline()

            self.get_logger().info(
                "Operational support-mode transition accepted: "
                f"transition={plan.transition_name!r} "
                f"reference_foot={plan.reference_foot!r} "
                f"pelvis_jump_m={handover_jump_m:.9f}; "
                "pelvis-velocity baseline reset."
            )

        self._active_support_mode = (
            self._current_support_mode
        )

        self._active_support_foot = (
            plan.reference_foot
        )

        self._last_accepted_odom_to_pelvis_transform = (
            odom_to_pelvis
        )

        if self._current_support_mode == SUPPORT_DOUBLE:
            self._double_support_reconstruction_count += 1

        else:
            self._single_support_reconstruction_count += 1

            if self._single_support_reconstruction_count == 1:
                self.get_logger().info(
                    "Accepted first single-support pelvis "
                    "translation reconstruction: "
                    f"support_mode="
                    f"{self._current_support_mode_name!r} "
                    f"support_foot={plan.reference_foot!r} "
                    f"pelvis_position_odom_m="
                    f"{pelvis_position_odom}."
                )

        return (
            True,
            FloatingBaseState.STATUS_INITIALIZING_STATE,
            "dynamic support-anchor pelvis translation accepted",
        )

    def _reconstruct_pelvis_translation_from_initial_support_anchor(
        self,
        *,
        header_ns: int,
    ) -> Tuple[bool, int, str]:
        """Anchor one support endpoint and reconstruct pelvis translation."""

        if not self._current_forward_kinematics_valid:
            return (
                False,
                FloatingBaseState.STATUS_JOINT_STATE_INVALID,
                "forward kinematics is unavailable for "
                "support-foot reconstruction",
            )

        try:
            pelvis_to_support = (
                self._selected_pelvis_to_support_transform()
            )

            support_to_pelvis = invert_rigid_transform(
                pelvis_to_support
            )

            inverse_identity_error = maximum_matrix4_error(
                multiply_matrix4(
                    pelvis_to_support,
                    support_to_pelvis,
                ),
                (
                    (1.0, 0.0, 0.0, 0.0),
                    (0.0, 1.0, 0.0, 0.0),
                    (0.0, 0.0, 1.0, 0.0),
                    (0.0, 0.0, 0.0, 1.0),
                ),
            )

            if inverse_identity_error > 1.0e-9:
                raise ValueError(
                    "support-transform inversion identity "
                    f"error={inverse_identity_error:.3e}"
                )

            if not self._support_anchor_initialized:
                # The local odom frame is defined at the initial
                # pelvis pose, so odom->pelvis is identity here.
                self._odom_to_support_anchor_transform = (
                    pelvis_to_support
                )

                opposite_transform = (
                    self._selected_pelvis_to_opposite_foot_transform()
                )

                self._odom_to_opposite_foot_anchor_transform = (
                    opposite_transform
                )

                self._opposite_anchor_foot = (
                    "right"
                    if self._initial_support_foot == "left"
                    else "left"
                )

                self._support_anchor_initialized = True

                self._support_anchor_foot = (
                    self._initial_support_foot
                )

                self._support_anchor_initialized_header_ns = (
                    header_ns
                )

                self.get_logger().info(
                    "Initial fixed support-foot anchor accepted: "
                    f"support_foot="
                    f"{self._support_anchor_foot!r} "
                    f"support_frame="
                    f"{self._config[self._support_anchor_foot + '_foot_frame_id']!r} "
                    f"anchor_translation_odom_m="
                    f"{rigid_transform_translation(pelvis_to_support)} "
                    "initial_pelvis_translation_odom_m="
                    "(0.0, 0.0, 0.0); "
                    "dynamic support switching is enabled after "
                    "initial double-support establishment."
                )

            anchor = self._odom_to_support_anchor_transform

            if anchor is None:
                raise ValueError(
                    "Support anchor is marked initialized "
                    "but its transform is unavailable."
                )

            odom_to_pelvis = multiply_matrix4(
                anchor,
                support_to_pelvis,
            )

            pelvis_position_odom = tuple(
                self._clean_near_zero(value)
                for value in rigid_transform_translation(
                    odom_to_pelvis
                )
            )

        except ValueError as exception:
            return (
                False,
                FloatingBaseState.STATUS_JOINT_STATE_INVALID,
                "support-foot pelvis reconstruction failed: "
                f"{exception}",
            )

        self._current_support_to_pelvis_transform = (
            support_to_pelvis
        )

        self._current_odom_to_pelvis_kinematic_transform = (
            odom_to_pelvis
        )

        self._current_pelvis_position_odom_m = (
            pelvis_position_odom
        )

        self._current_support_translation_valid = True

        self._support_translation_valid_state_count += 1

        if self._support_translation_valid_state_count == 1:
            self.get_logger().info(
                "Accepted first support-foot pelvis "
                "translation reconstruction: "
                f"support_foot="
                f"{self._support_anchor_foot!r} "
                f"pelvis_position_odom_m="
                f"{pelvis_position_odom} "
                f"inverse_identity_error="
                f"{inverse_identity_error:.3e}; "
                "kinematic orientation remains diagnostic and "
                "IMU orientation remains authoritative."
            )

        return (
            True,
            FloatingBaseState.STATUS_INITIALIZING_STATE,
            "support-foot pelvis translation reconstruction passed",
        )

    def _handle_support_translation_rejection(
        self,
        rejection_status: int,
        validation_reason: str,
    ) -> None:
        """Reject one support-foot reconstruction failure."""

        self._support_translation_rejected_state_count += 1

        self._last_support_translation_rejection_reason = (
            validation_reason
        )

        self._clear_current_support_translation_state()

        self._clear_current_support_quality_state()

        self._reset_pelvis_velocity_baseline()

        self._estimator_mode = FloatingBaseState.MODE_INITIALIZING
        self._status_code = rejection_status
        self._status_reason = validation_reason

        self._restart_initialization_progress(
            reason=(
                "support-foot translation rejection: "
                f"{validation_reason}"
            )
        )

        self._reset_gyro_pipeline_after_rejection(
            reason=validation_reason
        )

        self._reset_accelerometer_pipeline_after_rejection(
            reason=validation_reason
        )

        self._reset_joint_continuity_baseline(
            reason=validation_reason
        )

        self.get_logger().warning(
            "Rejected synchronized HumanoidState support-foot "
            "translation reconstruction: "
            f"{validation_reason}; "
            f"translation_valid="
            f"{self._support_translation_valid_state_count} "
            f"translation_rejected="
            f"{self._support_translation_rejected_state_count} "
            f"accepted_estimator_sequence="
            f"{self._next_sequence}."
        )

    def _clear_current_pelvis_velocity_state(
        self,
    ) -> None:
        """Clear velocity belonging only to the current callback."""

        self._current_pelvis_velocity_valid = False

        self._current_pelvis_linear_velocity_raw_odom_mps = None
        self._current_pelvis_linear_velocity_odom_mps = None

        self._current_pelvis_velocity_dt_sec = None
        self._current_pelvis_linear_speed_mps = None

    def _reset_pelvis_velocity_baseline(
        self,
    ) -> None:
        """Discard the previous accepted position derivative baseline."""

        self._pelvis_velocity_baseline_initialized = False

        self._previous_pelvis_position_odom_m = None
        self._previous_pelvis_position_header_ns = None

        self._previous_filtered_pelvis_velocity_odom_mps = None

        self._clear_current_pelvis_velocity_state()

    def _estimate_pelvis_linear_velocity_from_support_translation(
        self,
        *,
        header_ns: int,
    ) -> Tuple[bool, int, str]:
        """Differentiate support-constrained pelvis translation."""

        if not self._current_support_translation_valid:
            return (
                False,
                FloatingBaseState.STATUS_JOINT_STATE_INVALID,
                "support-constrained pelvis translation is "
                "unavailable for velocity estimation",
            )

        current_position = (
            self._current_pelvis_position_odom_m
        )

        if current_position is None:
            return (
                False,
                FloatingBaseState.STATUS_JOINT_STATE_INVALID,
                "current pelvis position is unavailable for "
                "velocity estimation",
            )

        if not self._pelvis_velocity_baseline_initialized:
            self._previous_pelvis_position_odom_m = (
                current_position
            )

            self._previous_pelvis_position_header_ns = (
                header_ns
            )

            self._previous_filtered_pelvis_velocity_odom_mps = (
                0.0,
                0.0,
                0.0,
            )

            self._pelvis_velocity_baseline_initialized = True
            self._pelvis_velocity_baseline_state_count += 1

            self.get_logger().info(
                "Initialized support-constrained pelvis "
                "velocity baseline: "
                f"header_ns={header_ns} "
                f"pelvis_position_odom_m={current_position}; "
                "one later accepted position is required "
                "before the velocity becomes valid."
            )

            return (
                True,
                FloatingBaseState.STATUS_INITIALIZING_STATE,
                "pelvis velocity baseline initialized",
            )

        previous_position = (
            self._previous_pelvis_position_odom_m
        )

        previous_header_ns = (
            self._previous_pelvis_position_header_ns
        )

        previous_filtered_velocity = (
            self._previous_filtered_pelvis_velocity_odom_mps
        )

        if (
            previous_position is None
            or previous_header_ns is None
            or previous_filtered_velocity is None
        ):
            return (
                False,
                FloatingBaseState.STATUS_JOINT_STATE_INVALID,
                "pelvis velocity baseline is internally "
                "incomplete",
            )

        dt_sec = (
            header_ns
            - previous_header_ns
        ) * 1.0e-9

        if (
            dt_sec < self._pelvis_velocity_minimum_dt_sec
            or dt_sec > self._pelvis_velocity_maximum_dt_sec
        ):
            return (
                False,
                FloatingBaseState.STATUS_JOINT_STATE_INVALID,
                "pelvis velocity derivative interval is "
                "outside the configured range: "
                f"dt={dt_sec:.9f} sec "
                f"minimum="
                f"{self._pelvis_velocity_minimum_dt_sec:.9f} sec "
                f"maximum="
                f"{self._pelvis_velocity_maximum_dt_sec:.9f} sec",
            )

        try:
            (
                raw_velocity,
                filtered_velocity,
                raw_speed,
            ) = estimate_filtered_linear_velocity(
                previous_position_m=previous_position,
                current_position_m=current_position,
                dt_sec=dt_sec,
                previous_filtered_velocity_mps=(
                    previous_filtered_velocity
                ),
                filter_alpha=(
                    self._pelvis_velocity_filter_alpha
                ),
                maximum_raw_speed_mps=(
                    self._maximum_pelvis_linear_speed_mps
                ),
                maximum_acceleration_mps2=(
                    self._maximum_pelvis_linear_acceleration_mps2
                ),
            )

        except ValueError as exception:
            return (
                False,
                FloatingBaseState.STATUS_JOINT_STATE_INVALID,
                "support-constrained pelvis velocity failed: "
                f"{exception}",
            )

        raw_velocity = tuple(
            self._clean_near_zero(value)
            for value in raw_velocity
        )

        filtered_velocity = tuple(
            self._clean_near_zero(value)
            for value in filtered_velocity
        )

        raw_speed = self._clean_near_zero(
            raw_speed
        )

        self._current_pelvis_linear_velocity_raw_odom_mps = (
            raw_velocity
        )

        self._current_pelvis_linear_velocity_odom_mps = (
            filtered_velocity
        )

        self._current_pelvis_velocity_dt_sec = dt_sec
        self._current_pelvis_linear_speed_mps = raw_speed

        self._current_pelvis_velocity_valid = True

        self._previous_pelvis_position_odom_m = (
            current_position
        )

        self._previous_pelvis_position_header_ns = (
            header_ns
        )

        self._previous_filtered_pelvis_velocity_odom_mps = (
            filtered_velocity
        )

        self._pelvis_velocity_valid_state_count += 1

        if self._pelvis_velocity_valid_state_count == 1:
            self.get_logger().info(
                "Accepted first support-constrained pelvis "
                "linear velocity: "
                f"dt_sec={dt_sec:.9f} "
                f"raw_velocity_odom_mps={raw_velocity} "
                f"filtered_velocity_odom_mps="
                f"{filtered_velocity} "
                f"raw_speed_mps={raw_speed:.9f} "
                f"filter_alpha="
                f"{self._pelvis_velocity_filter_alpha:.6f}; "
                "accelerometer velocity fusion remains pending."
            )

        return (
            True,
            FloatingBaseState.STATUS_INITIALIZING_STATE,
            "support-constrained pelvis velocity passed",
        )

    def _handle_pelvis_velocity_rejection(
        self,
        rejection_status: int,
        validation_reason: str,
    ) -> None:
        """Reject one invalid support-constrained velocity update."""

        self._pelvis_velocity_rejected_state_count += 1

        self._last_pelvis_velocity_rejection_reason = (
            validation_reason
        )

        self._reset_pelvis_velocity_baseline()

        self._estimator_mode = FloatingBaseState.MODE_INITIALIZING
        self._status_code = rejection_status
        self._status_reason = validation_reason

        self._restart_initialization_progress(
            reason=(
                "pelvis velocity rejection: "
                f"{validation_reason}"
            )
        )

        self._reset_gyro_pipeline_after_rejection(
            reason=validation_reason
        )

        self._reset_accelerometer_pipeline_after_rejection(
            reason=validation_reason
        )

        self._reset_joint_continuity_baseline(
            reason=validation_reason
        )

        self.get_logger().warning(
            "Rejected synchronized HumanoidState "
            "support-constrained pelvis velocity: "
            f"{validation_reason}; "
            f"velocity_valid="
            f"{self._pelvis_velocity_valid_state_count} "
            f"velocity_rejected="
            f"{self._pelvis_velocity_rejected_state_count} "
            f"accepted_estimator_sequence="
            f"{self._next_sequence}."
        )

    def _clear_current_support_quality_state(
        self,
    ) -> None:
        """Clear quality metrics belonging to the current callback."""

        self._current_support_quality_valid = False

        self._current_support_anchor_matrix_error = None

        self._current_bilateral_pelvis_disagreement_m = None

        self._current_support_quality_score = None

        self._current_opposite_anchor_pelvis_position_odom_m = None

    def _evaluate_support_constraint_quality(
        self,
    ) -> Tuple[bool, int, str]:
        """Evaluate quality appropriate to the qualified support mode."""

        if self._current_support_mode == SUPPORT_DOUBLE:
            return (
                self._evaluate_double_support_constraint_quality()
            )

        if self._current_support_mode in {
            SUPPORT_LEFT,
            SUPPORT_RIGHT,
        }:
            if not self._current_support_translation_valid:
                return (
                    False,
                    FloatingBaseState.STATUS_JOINT_STATE_INVALID,
                    "single-support translation is unavailable "
                    "for support-quality acceptance",
                )

            self._current_support_quality_valid = True

            self._current_support_anchor_matrix_error = 0.0
            self._current_bilateral_pelvis_disagreement_m = 0.0
            self._current_support_quality_score = 1.0

            self._current_opposite_anchor_pelvis_position_odom_m = (
                None
            )

            self._support_quality_valid_state_count += 1
            self._single_support_quality_bypass_count += 1

            if self._single_support_quality_bypass_count == 1:
                self.get_logger().info(
                    "Accepted first single-support anchor quality: "
                    f"support_mode="
                    f"{self._current_support_mode_name!r}; "
                    "bilateral disagreement is intentionally "
                    "not evaluated while one foot is swinging."
                )

            return (
                True,
                FloatingBaseState.STATUS_INITIALIZING_STATE,
                "single-support anchor quality accepted",
            )

        return (
            False,
            FloatingBaseState.STATUS_WAITING_FOR_INPUT,
            "support quality cannot be evaluated for the "
            "current support mode",
        )

    def _evaluate_double_support_constraint_quality(
        self,
    ) -> Tuple[bool, int, str]:
        """Evaluate fixed-double-support kinematic consistency."""

        if not self._current_support_translation_valid:
            return (
                False,
                FloatingBaseState.STATUS_JOINT_STATE_INVALID,
                "support-constrained pelvis translation is "
                "unavailable for support-quality evaluation",
            )

        selected_anchor = (
            self._odom_to_support_anchor_transform
        )

        opposite_anchor = (
            self._odom_to_opposite_foot_anchor_transform
        )

        odom_to_pelvis = (
            self._current_odom_to_pelvis_kinematic_transform
        )

        if selected_anchor is None:
            return (
                False,
                FloatingBaseState.STATUS_JOINT_STATE_INVALID,
                "selected support anchor is unavailable",
            )

        if opposite_anchor is None:
            return (
                False,
                FloatingBaseState.STATUS_JOINT_STATE_INVALID,
                "opposite-foot anchor is unavailable",
            )

        if odom_to_pelvis is None:
            return (
                False,
                FloatingBaseState.STATUS_JOINT_STATE_INVALID,
                "current odom-to-pelvis transform is unavailable",
            )

        try:
            selected_transform = (
                self._selected_pelvis_to_support_transform()
            )

            opposite_transform = (
                self._selected_pelvis_to_opposite_foot_transform()
            )

            (
                anchor_matrix_error,
                bilateral_disagreement_m,
                quality_score,
                opposite_pelvis_position,
            ) = evaluate_fixed_double_support_quality(
                odom_to_selected_support_anchor=selected_anchor,
                odom_to_opposite_support_anchor=opposite_anchor,
                odom_to_pelvis_selected=odom_to_pelvis,
                pelvis_to_selected_support=selected_transform,
                pelvis_to_opposite_support=opposite_transform,
                maximum_anchor_matrix_error=(
                    self._maximum_support_anchor_matrix_error
                ),
                maximum_bilateral_disagreement_m=(
                    self._maximum_bilateral_pelvis_disagreement_m
                ),
            )

        except ValueError as exception:
            return (
                False,
                FloatingBaseState.STATUS_JOINT_STATE_INVALID,
                "support-quality calculation failed: "
                f"{exception}",
            )

        if (
            anchor_matrix_error
            > self._maximum_support_anchor_matrix_error
        ):
            return (
                False,
                FloatingBaseState.STATUS_JOINT_STATE_INVALID,
                "selected support-anchor closure exceeds "
                "the configured limit: "
                f"error={anchor_matrix_error:.9e} "
                f"limit="
                f"{self._maximum_support_anchor_matrix_error:.9e}",
            )

        if (
            bilateral_disagreement_m
            > self._maximum_bilateral_pelvis_disagreement_m
        ):
            return (
                False,
                FloatingBaseState.STATUS_JOINT_STATE_INVALID,
                "bilateral pelvis reconstruction disagreement "
                "exceeds the configured limit: "
                f"error={bilateral_disagreement_m:.9f} m "
                f"limit="
                f"{self._maximum_bilateral_pelvis_disagreement_m:.9f} m; "
                "the fixed double-support assumption is no "
                "longer trustworthy",
            )

        self._current_support_anchor_matrix_error = (
            anchor_matrix_error
        )

        self._current_bilateral_pelvis_disagreement_m = (
            bilateral_disagreement_m
        )

        self._current_support_quality_score = quality_score

        self._current_opposite_anchor_pelvis_position_odom_m = (
            opposite_pelvis_position
        )

        self._current_support_quality_valid = True

        self._support_quality_valid_state_count += 1

        if self._support_quality_valid_state_count == 1:
            self.get_logger().info(
                "Accepted first fixed-double-support quality "
                "sample: "
                f"support_foot="
                f"{self._support_anchor_foot!r} "
                f"opposite_foot="
                f"{self._opposite_anchor_foot!r} "
                f"support_anchor_matrix_error="
                f"{anchor_matrix_error:.9e} "
                f"bilateral_pelvis_disagreement_m="
                f"{bilateral_disagreement_m:.9f} "
                f"support_quality_score="
                f"{quality_score:.9f}; "
                "this is a constraint-consistency monitor, "
                "not an absolute physical-slip sensor."
            )

        return (
            True,
            FloatingBaseState.STATUS_INITIALIZING_STATE,
            "support-constraint quality passed",
        )

    def _handle_support_quality_rejection(
        self,
        rejection_status: int,
        validation_reason: str,
    ) -> None:
        """Reject one state that violates fixed support quality."""

        self._support_quality_rejected_state_count += 1

        self._last_support_quality_rejection_reason = (
            validation_reason
        )

        self._clear_current_support_quality_state()

        self._reset_pelvis_velocity_baseline()

        self._estimator_mode = FloatingBaseState.MODE_INITIALIZING
        self._status_code = rejection_status
        self._status_reason = validation_reason

        self._restart_initialization_progress(
            reason=(
                "support-quality rejection: "
                f"{validation_reason}"
            )
        )

        self._reset_gyro_pipeline_after_rejection(
            reason=validation_reason
        )

        self._reset_accelerometer_pipeline_after_rejection(
            reason=validation_reason
        )

        self._reset_joint_continuity_baseline(
            reason=validation_reason
        )

        self.get_logger().warning(
            "Rejected synchronized HumanoidState "
            "support-constraint quality: "
            f"{validation_reason}; "
            f"quality_valid="
            f"{self._support_quality_valid_state_count} "
            f"quality_rejected="
            f"{self._support_quality_rejected_state_count} "
            f"accepted_estimator_sequence="
            f"{self._next_sequence}."
        )

    def _validate_joint_state_numerics(
        self,
        message: HumanoidState,
    ) -> Tuple[
        bool,
        int,
        str,
        Optional[Tuple[float, ...]],
        Optional[Tuple[float, ...]],
    ]:
        """Validate canonical joint positions and velocities numerically."""

        position_limit = float(
            self._config["joint_position_max_abs_rad"]
        )

        velocity_limit = float(
            self._config["joint_velocity_max_abs_radps"]
        )

        validated_positions: List[float] = []
        validated_velocities: List[float] = []

        for index, joint_name in enumerate(message.joint_names):
            position = float(message.position[index])
            velocity = float(message.velocity[index])

            if not isfinite(position):
                return (
                    False,
                    FloatingBaseState.STATUS_JOINT_STATE_INVALID,
                    f"position for joint {joint_name!r} at index "
                    f"{index} is not finite",
                    None,
                    None,
                )

            if abs(position) > position_limit:
                return (
                    False,
                    FloatingBaseState.STATUS_JOINT_STATE_INVALID,
                    f"position for joint {joint_name!r} at index "
                    f"{index} is {position:.6f} rad and exceeds "
                    f"joint_position_max_abs_rad="
                    f"{position_limit:.6f}",
                    None,
                    None,
                )

            if not isfinite(velocity):
                return (
                    False,
                    FloatingBaseState.STATUS_JOINT_STATE_INVALID,
                    f"velocity for joint {joint_name!r} at index "
                    f"{index} is not finite",
                    None,
                    None,
                )

            if abs(velocity) > velocity_limit:
                return (
                    False,
                    FloatingBaseState.STATUS_JOINT_STATE_INVALID,
                    f"velocity for joint {joint_name!r} at index "
                    f"{index} is {velocity:.6f} rad/s and exceeds "
                    f"joint_velocity_max_abs_radps="
                    f"{velocity_limit:.6f}",
                    None,
                    None,
                )

            validated_positions.append(position)
            validated_velocities.append(velocity)

        return (
            True,
            FloatingBaseState.STATUS_INITIALIZING_STATE,
            "joint position and velocity numerical validation passed",
            tuple(validated_positions),
            tuple(validated_velocities),
        )

    def _handle_joint_numerical_rejection(
        self,
        rejection_status: int,
        validation_reason: str,
    ) -> None:
        """Record one joint numerical rejection."""

        self._joint_numerically_rejected_state_count += 1

        self._last_joint_numerical_rejection_reason = (
            validation_reason
        )

        reason_count = (
            self._joint_numerical_rejection_reason_counts.get(
                validation_reason,
                0,
            )
            + 1
        )

        self._joint_numerical_rejection_reason_counts[
            validation_reason
        ] = reason_count

        self._estimator_mode = FloatingBaseState.MODE_INITIALIZING
        self._status_code = rejection_status
        self._status_reason = validation_reason

        self._restart_initialization_progress(
            reason=(
                "joint numerical rejection during initialization: "
                f"{validation_reason}"
            )
        )

        self._reset_gyro_pipeline_after_rejection(
            reason=validation_reason
        )

        self._reset_accelerometer_pipeline_after_rejection(
            reason=validation_reason
        )

        self._reset_joint_continuity_baseline(
            reason=validation_reason
        )

        if (
            reason_count == 1
            or reason_count
            % JOINT_NUMERICAL_REJECTION_LOG_INTERVAL
            == 0
        ):
            self.get_logger().warning(
                "Rejected synchronized HumanoidState joint numerics: "
                f"{validation_reason}; "
                f"reason_occurrence={reason_count} "
                f"joint_numerically_valid="
                f"{self._joint_numerically_valid_state_count} "
                f"joint_numerically_rejected="
                f"{self._joint_numerically_rejected_state_count} "
                f"accepted_estimator_sequence="
                f"{self._next_sequence}"
            )

    def _evaluate_joint_continuity(
        self,
        *,
        joint_names: Tuple[str, ...],
        positions_rad: Tuple[float, ...],
        velocities_radps: Tuple[float, ...],
        header_ns: int,
        source_sequence: int,
    ) -> Tuple[bool, int, str, bool]:
        """Validate one transition against the previous accepted baseline.

        The final Boolean indicates whether a continuity comparison was
        performed. False means that the current sample should become a new
        baseline without being rejected.
        """

        if (
            self._joint_continuity_baseline_positions_rad is None
            or self._joint_continuity_baseline_velocities_radps is None
            or self._joint_continuity_baseline_header_ns is None
            or self._joint_continuity_baseline_source_sequence is None
        ):
            return (
                True,
                FloatingBaseState.STATUS_INITIALIZING_STATE,
                "joint continuity baseline is not yet available",
                False,
            )

        expected_sequence = (
            self._joint_continuity_baseline_source_sequence
            + 1
        )

        if source_sequence != expected_sequence:
            return (
                True,
                FloatingBaseState.STATUS_INITIALIZING_STATE,
                "joint continuity rebaseline required because source "
                f"sequence changed from "
                f"{self._joint_continuity_baseline_source_sequence} "
                f"to {source_sequence}",
                False,
            )

        delta_ns = (
            header_ns
            - self._joint_continuity_baseline_header_ns
        )

        dt_sec = delta_ns / NANOSECONDS_PER_SECOND

        maximum_dt = float(
            self._config["joint_continuity_max_dt_sec"]
        )

        if (
            not isfinite(dt_sec)
            or dt_sec <= 0.0
            or dt_sec > maximum_dt
        ):
            return (
                True,
                FloatingBaseState.STATUS_INITIALIZING_STATE,
                "joint continuity rebaseline required because "
                f"dt_sec={dt_sec:.6f} is outside "
                f"(0, {maximum_dt:.6f}]",
                False,
            )

        global_velocity_limit = float(
            self._config["joint_velocity_max_abs_radps"]
        )

        position_step_margin = float(
            self._config["joint_position_step_margin_rad"]
        )

        absolute_residual_tolerance = float(
            self._config[
                "joint_velocity_consistency_abs_tolerance_rad"
            ]
        )

        relative_residual_tolerance = float(
            self._config[
                "joint_velocity_consistency_relative_tolerance"
            ]
        )

        hard_step_limit = (
            global_velocity_limit * dt_sec
            + position_step_margin
        )

        maximum_step = 0.0
        maximum_residual = 0.0

        for index, joint_name in enumerate(joint_names):
            previous_position = (
                self._joint_continuity_baseline_positions_rad[
                    index
                ]
            )

            previous_velocity = (
                self._joint_continuity_baseline_velocities_radps[
                    index
                ]
            )

            current_position = positions_rad[index]
            current_velocity = velocities_radps[index]

            measured_step = (
                current_position
                - previous_position
            )

            absolute_step = abs(measured_step)

            maximum_step = max(
                maximum_step,
                absolute_step,
            )

            if absolute_step > hard_step_limit:
                return (
                    False,
                    FloatingBaseState.STATUS_JOINT_STATE_INVALID,
                    f"position step for joint {joint_name!r} at "
                    f"index {index} is {measured_step:.6f} rad "
                    f"over dt={dt_sec:.6f} s and exceeds "
                    f"hard_step_limit={hard_step_limit:.6f} rad",
                    True,
                )

            predicted_step = (
                0.5
                * (
                    previous_velocity
                    + current_velocity
                )
                * dt_sec
            )

            residual = (
                measured_step
                - predicted_step
            )

            absolute_residual = abs(residual)

            maximum_residual = max(
                maximum_residual,
                absolute_residual,
            )

            residual_limit = (
                absolute_residual_tolerance
                + relative_residual_tolerance
                * max(
                    absolute_step,
                    abs(predicted_step),
                )
            )

            if absolute_residual > residual_limit:
                return (
                    False,
                    FloatingBaseState.STATUS_JOINT_STATE_INVALID,
                    f"velocity-consistency residual for joint "
                    f"{joint_name!r} at index {index} is "
                    f"{residual:.6f} rad; measured_step="
                    f"{measured_step:.6f} rad predicted_step="
                    f"{predicted_step:.6f} rad dt="
                    f"{dt_sec:.6f} s residual_limit="
                    f"{residual_limit:.6f} rad",
                    True,
                )

        self._last_joint_continuity_max_step_rad = (
            maximum_step
        )

        self._last_joint_continuity_max_residual_rad = (
            maximum_residual
        )

        return (
            True,
            FloatingBaseState.STATUS_INITIALIZING_STATE,
            "joint continuity and velocity consistency passed",
            True,
        )

    def _commit_joint_continuity_baseline(
        self,
        *,
        positions_rad: Tuple[float, ...],
        velocities_radps: Tuple[float, ...],
        header_ns: int,
        source_sequence: int,
    ) -> None:
        """Commit one complete accepted joint state as the next baseline."""

        self._joint_continuity_baseline_positions_rad = (
            positions_rad
        )

        self._joint_continuity_baseline_velocities_radps = (
            velocities_radps
        )

        self._joint_continuity_baseline_header_ns = header_ns

        self._joint_continuity_baseline_source_sequence = (
            source_sequence
        )

    def _reset_joint_continuity_baseline(
        self,
        *,
        reason: str,
    ) -> None:
        """Clear temporal joint history to prevent cascading rejections."""

        had_baseline = (
            self._joint_continuity_baseline_positions_rad
            is not None
        )

        self._joint_continuity_baseline_positions_rad = None
        self._joint_continuity_baseline_velocities_radps = None
        self._joint_continuity_baseline_header_ns = None
        self._joint_continuity_baseline_source_sequence = None

        self._last_joint_continuity_max_step_rad = 0.0
        self._last_joint_continuity_max_residual_rad = 0.0

        if had_baseline:
            self.get_logger().warning(
                "Joint continuity baseline cleared: "
                f"reason={reason}."
            )

    def _handle_joint_discontinuity_rejection(
        self,
        rejection_status: int,
        validation_reason: str,
    ) -> None:
        """Reject one temporally inconsistent joint transition."""

        self._joint_discontinuity_rejected_state_count += 1

        self._last_joint_discontinuity_rejection_reason = (
            validation_reason
        )

        reason_count = (
            self._joint_discontinuity_rejection_reason_counts.get(
                validation_reason,
                0,
            )
            + 1
        )

        self._joint_discontinuity_rejection_reason_counts[
            validation_reason
        ] = reason_count

        self._latest_valid_joint_names = None
        self._latest_valid_joint_positions_rad = None
        self._latest_valid_joint_velocities_radps = None

        self._estimator_mode = FloatingBaseState.MODE_INITIALIZING
        self._status_code = rejection_status
        self._status_reason = validation_reason

        self._restart_initialization_progress(
            reason=(
                "joint discontinuity during initialization: "
                f"{validation_reason}"
            )
        )

        self._reset_gyro_pipeline_after_rejection(
            reason=validation_reason
        )

        self._reset_accelerometer_pipeline_after_rejection(
            reason=validation_reason
        )

        self._reset_joint_continuity_baseline(
            reason=validation_reason
        )

        if (
            reason_count == 1
            or reason_count
            % JOINT_CONTINUITY_REJECTION_LOG_INTERVAL
            == 0
        ):
            self.get_logger().warning(
                "Rejected synchronized HumanoidState joint "
                "discontinuity: "
                f"{validation_reason}; "
                f"reason_occurrence={reason_count} "
                f"continuity_verified="
                f"{self._joint_continuity_verified_state_count} "
                f"continuity_rebaselines="
                f"{self._joint_continuity_rebaseline_count} "
                f"discontinuity_rejected="
                f"{self._joint_discontinuity_rejected_state_count} "
                f"accepted_estimator_sequence="
                f"{self._next_sequence}"
            )

    def _validate_joint_effort_contract(
        self,
        message: HumanoidState,
    ) -> Tuple[
        bool,
        int,
        str,
        bool,
        Optional[Tuple[float, ...]],
    ]:
        """Validate optional complete-vector joint effort.

        The effort array always has 25 structural entries. Its contents are
        ignored unless effort_valid is true.
        """

        if not bool(message.effort_valid):
            return (
                True,
                FloatingBaseState.STATUS_INITIALIZING_STATE,
                "joint effort unavailable by message contract",
                False,
                None,
            )

        effort_limit = float(
            self._config["joint_effort_max_abs_nm"]
        )

        validated_efforts: List[float] = []

        for index, joint_name in enumerate(message.joint_names):
            effort = float(message.effort[index])

            if not isfinite(effort):
                return (
                    False,
                    FloatingBaseState.STATUS_JOINT_STATE_INVALID,
                    f"effort for joint {joint_name!r} at index "
                    f"{index} is declared valid but is not finite",
                    True,
                    None,
                )

            if abs(effort) > effort_limit:
                return (
                    False,
                    FloatingBaseState.STATUS_JOINT_STATE_INVALID,
                    f"effort for joint {joint_name!r} at index "
                    f"{index} is {effort:.6f} N*m and exceeds "
                    f"joint_effort_max_abs_nm="
                    f"{effort_limit:.6f}",
                    True,
                    None,
                )

            validated_efforts.append(
                self._clean_near_zero(effort)
            )

        return (
            True,
            FloatingBaseState.STATUS_INITIALIZING_STATE,
            "complete joint effort vector validation passed",
            True,
            tuple(validated_efforts),
        )

    def _handle_joint_effort_rejection(
        self,
        rejection_status: int,
        validation_reason: str,
    ) -> None:
        """Record one corrupt declared-valid effort vector."""

        self._joint_effort_rejected_state_count += 1
        self._last_joint_effort_rejection_reason = (
            validation_reason
        )

        reason_count = (
            self._joint_effort_rejection_reason_counts.get(
                validation_reason,
                0,
            )
            + 1
        )

        self._joint_effort_rejection_reason_counts[
            validation_reason
        ] = reason_count

        # Never preserve the previous effort vector after the current message
        # has failed its declared-valid effort contract.
        self._latest_valid_joint_efforts_nm = None

        self._actuator_effort_feedback_quality = (
            EFFORT_FEEDBACK_QUALITY_UNAVAILABLE
        )

        self._estimator_mode = FloatingBaseState.MODE_INITIALIZING
        self._status_code = rejection_status
        self._status_reason = validation_reason

        self._restart_initialization_progress(
            reason=(
                "joint effort rejection during initialization: "
                f"{validation_reason}"
            )
        )

        self._reset_gyro_pipeline_after_rejection(
            reason=validation_reason
        )

        self._reset_accelerometer_pipeline_after_rejection(
            reason=validation_reason
        )

        self._reset_joint_continuity_baseline(
            reason=validation_reason
        )

        if (
            reason_count == 1
            or reason_count
            % JOINT_EFFORT_REJECTION_LOG_INTERVAL
            == 0
        ):
            self.get_logger().warning(
                "Rejected synchronized HumanoidState joint effort: "
                f"{validation_reason}; "
                f"reason_occurrence={reason_count} "
                f"effort_available="
                f"{self._joint_effort_available_state_count} "
                f"effort_unavailable="
                f"{self._joint_effort_unavailable_state_count} "
                f"effort_rejected="
                f"{self._joint_effort_rejected_state_count} "
                f"feedback_quality="
                f"{self._actuator_effort_feedback_quality:.1f} "
                f"accepted_estimator_sequence="
                f"{self._next_sequence}"
            )

    def _validate_imu_interface_contract(
        self,
        message: HumanoidState,
    ) -> Tuple[bool, int, str]:
        """Validate the declared IMU measurement frame.

        Numerical quaternion and vector validation deliberately remain outside
        this section. This gate verifies only the semantic frame contract.
        """

        frame_id = message.header.frame_id

        if not isinstance(frame_id, str):
            return (
                False,
                FloatingBaseState.STATUS_IMU_INVALID,
                "header.frame_id is not a string",
            )

        if not frame_id:
            return (
                False,
                FloatingBaseState.STATUS_IMU_INVALID,
                "header.frame_id is empty; the synchronized IMU frame "
                "must be declared",
            )

        if frame_id != frame_id.strip():
            return (
                False,
                FloatingBaseState.STATUS_IMU_INVALID,
                "header.frame_id contains leading or trailing whitespace",
            )

        if frame_id.startswith("/"):
            return (
                False,
                FloatingBaseState.STATUS_IMU_INVALID,
                "header.frame_id must not begin with '/'",
            )

        if any(character.isspace() for character in frame_id):
            return (
                False,
                FloatingBaseState.STATUS_IMU_INVALID,
                "header.frame_id contains whitespace",
            )

        expected_frame_id = self._config["imu_frame_id"]

        if frame_id != expected_frame_id:
            return (
                False,
                FloatingBaseState.STATUS_IMU_INVALID,
                f"header.frame_id={frame_id!r} does not match configured "
                f"imu_frame_id={expected_frame_id!r}",
            )

        return (
            True,
            FloatingBaseState.STATUS_INITIALIZING_STATE,
            "IMU mounting-frame and axis contract passed",
        )

    def _handle_imu_contract_rejection(
        self,
        rejection_status: int,
        validation_reason: str,
    ) -> None:
        """Record and rate-limit one IMU-interface rejection."""

        self._imu_contract_rejected_state_count += 1
        self._last_imu_contract_rejection_reason = validation_reason

        reason_count = (
            self._imu_contract_rejection_reason_counts.get(
                validation_reason,
                0,
            )
            + 1
        )

        self._imu_contract_rejection_reason_counts[
            validation_reason
        ] = reason_count

        self._estimator_mode = FloatingBaseState.MODE_INITIALIZING
        self._status_code = rejection_status
        self._status_reason = validation_reason

        self._restart_initialization_progress(
            reason=(
                "IMU interface rejection during initialization: "
                f"{validation_reason}"
            )
        )

        self._reset_gyro_pipeline_after_rejection(
            reason=validation_reason
        )

        self._reset_accelerometer_pipeline_after_rejection(
            reason=validation_reason
        )

        self._reset_joint_continuity_baseline(
            reason=validation_reason
        )

        if (
            reason_count == 1
            or reason_count
            % IMU_CONTRACT_REJECTION_LOG_INTERVAL
            == 0
        ):
            self.get_logger().warning(
                "Rejected synchronized HumanoidState IMU contract: "
                f"{validation_reason}; "
                f"reason_occurrence={reason_count} "
                f"received={self._received_state_count} "
                f"timing_valid={self._timing_valid_state_count} "
                f"imu_contract_valid="
                f"{self._imu_contract_valid_state_count} "
                f"imu_contract_rejected="
                f"{self._imu_contract_rejected_state_count} "
                f"accepted_estimator_sequence="
                f"{self._next_sequence}"
            )

    def _validate_and_normalize_orientation_quaternion(
        self,
        message: HumanoidState,
    ) -> Tuple[
        bool,
        int,
        str,
        Optional[Tuple[float, float, float, float]],
        float,
    ]:
        """Validate and normalize pelvis_orientation.

        Returns:
            Validation result, status code, reason, normalized quaternion in
            (x, y, z, w) order, and absolute unit-norm error.
        """

        quaternion = message.pelvis_orientation

        components = (
            ("x", float(quaternion.x)),
            ("y", float(quaternion.y)),
            ("z", float(quaternion.z)),
            ("w", float(quaternion.w)),
        )

        for component_name, value in components:
            if not isfinite(value):
                return (
                    False,
                    FloatingBaseState.STATUS_IMU_INVALID,
                    f"pelvis_orientation.{component_name} is not finite",
                    None,
                    float("inf"),
                )

        x = components[0][1]
        y = components[1][1]
        z = components[2][1]
        w = components[3][1]

        norm = sqrt(
            x * x
            + y * y
            + z * z
            + w * w
        )

        minimum_norm = float(
            self._config["quaternion_min_norm"]
        )

        if norm < minimum_norm:
            return (
                False,
                FloatingBaseState.STATUS_IMU_INVALID,
                f"pelvis_orientation norm={norm:.12f} is below "
                f"quaternion_min_norm={minimum_norm:.12f}",
                None,
                abs(norm - 1.0),
            )

        norm_error = abs(norm - 1.0)

        correction_tolerance = float(
            self._config[
                "quaternion_normalization_tolerance"
            ]
        )

        if norm_error > correction_tolerance:
            return (
                False,
                FloatingBaseState.STATUS_IMU_INVALID,
                f"pelvis_orientation unit-norm error="
                f"{norm_error:.12f} exceeds "
                f"quaternion_normalization_tolerance="
                f"{correction_tolerance:.12f}",
                None,
                norm_error,
            )

        inverse_norm = 1.0 / norm

        normalized = (
            x * inverse_norm,
            y * inverse_norm,
            z * inverse_norm,
            w * inverse_norm,
        )

        return (
            True,
            FloatingBaseState.STATUS_INITIALIZING_STATE,
            "orientation quaternion validation passed",
            normalized,
            norm_error,
        )

    def _handle_quaternion_rejection(
        self,
        rejection_status: int,
        validation_reason: str,
    ) -> None:
        """Record and rate-limit one quaternion rejection."""

        self._quaternion_rejected_state_count += 1
        self._last_quaternion_rejection_reason = validation_reason

        reason_count = (
            self._quaternion_rejection_reason_counts.get(
                validation_reason,
                0,
            )
            + 1
        )

        self._quaternion_rejection_reason_counts[
            validation_reason
        ] = reason_count

        self._estimator_mode = FloatingBaseState.MODE_INITIALIZING
        self._status_code = rejection_status
        self._status_reason = validation_reason

        self._restart_initialization_progress(
            reason=(
                "orientation quaternion rejection during initialization: "
                f"{validation_reason}"
            )
        )

        self._reset_gyro_pipeline_after_rejection(
            reason=validation_reason
        )

        self._reset_accelerometer_pipeline_after_rejection(
            reason=validation_reason
        )

        self._reset_joint_continuity_baseline(
            reason=validation_reason
        )

        if (
            reason_count == 1
            or reason_count % QUATERNION_REJECTION_LOG_INTERVAL == 0
        ):
            self.get_logger().warning(
                "Rejected synchronized HumanoidState orientation quaternion: "
                f"{validation_reason}; "
                f"reason_occurrence={reason_count} "
                f"received={self._received_state_count} "
                f"imu_contract_valid="
                f"{self._imu_contract_valid_state_count} "
                f"quaternion_valid="
                f"{self._quaternion_valid_state_count} "
                f"quaternion_rejected="
                f"{self._quaternion_rejected_state_count} "
                f"accepted_estimator_sequence="
                f"{self._next_sequence}"
            )

    def _validate_gyroscope_vector(
        self,
        message: HumanoidState,
    ) -> Tuple[
        bool,
        int,
        str,
        Optional[Tuple[float, float, float]],
    ]:
        """Validate pelvis angular velocity in the declared IMU frame."""

        vector = message.pelvis_angular_velocity

        components = (
            ("x", float(vector.x)),
            ("y", float(vector.y)),
            ("z", float(vector.z)),
        )

        maximum_abs_rate = float(
            self._config["gyro_max_abs_rate_radps"]
        )

        for component_name, value in components:
            if not isfinite(value):
                return (
                    False,
                    FloatingBaseState.STATUS_IMU_INVALID,
                    f"pelvis_angular_velocity.{component_name} "
                    "is not finite",
                    None,
                )

            if abs(value) > maximum_abs_rate:
                return (
                    False,
                    FloatingBaseState.STATUS_IMU_INVALID,
                    f"pelvis_angular_velocity.{component_name}="
                    f"{value:.6f} rad/s exceeds "
                    f"gyro_max_abs_rate_radps="
                    f"{maximum_abs_rate:.6f}",
                    None,
                )

        return (
            True,
            FloatingBaseState.STATUS_INITIALIZING_STATE,
            "gyroscope vector validation passed",
            (
                components[0][1],
                components[1][1],
                components[2][1],
            ),
        )

    def _handle_gyroscope_rejection(
        self,
        rejection_status: int,
        validation_reason: str,
    ) -> None:
        """Record one gyroscope rejection and interrupt dependent state."""

        self._gyroscope_rejected_state_count += 1
        self._last_gyroscope_rejection_reason = validation_reason

        reason_count = (
            self._gyroscope_rejection_reason_counts.get(
                validation_reason,
                0,
            )
            + 1
        )

        self._gyroscope_rejection_reason_counts[
            validation_reason
        ] = reason_count

        self._estimator_mode = FloatingBaseState.MODE_INITIALIZING
        self._status_code = rejection_status
        self._status_reason = validation_reason

        self._restart_initialization_progress(
            reason=(
                "gyroscope rejection during initialization: "
                f"{validation_reason}"
            )
        )

        self._reset_gyro_pipeline_after_rejection(
            reason=validation_reason
        )

        self._reset_accelerometer_pipeline_after_rejection(
            reason=validation_reason
        )

        self._reset_joint_continuity_baseline(
            reason=validation_reason
        )

        if (
            reason_count == 1
            or reason_count % GYROSCOPE_REJECTION_LOG_INTERVAL == 0
        ):
            self.get_logger().warning(
                "Rejected synchronized HumanoidState gyroscope: "
                f"{validation_reason}; "
                f"reason_occurrence={reason_count} "
                f"gyroscope_valid="
                f"{self._gyroscope_valid_state_count} "
                f"gyroscope_rejected="
                f"{self._gyroscope_rejected_state_count} "
                f"gyro_bias_valid={self._gyro_bias_valid} "
                f"accepted_estimator_sequence="
                f"{self._next_sequence}"
            )

    def _reset_gyro_pipeline_after_rejection(
        self,
        *,
        reason: str,
    ) -> None:
        """Reset incomplete bias collection or open-loop propagation."""

        if not self._gyro_bias_valid:
            if self._gyro_bias_samples:
                collected_samples = len(
                    self._gyro_bias_samples
                )

                self._gyro_bias_samples = []
                self._gyro_bias_collection_restart_count += 1

                self.get_logger().warning(
                    "Gyroscope bias collection reset: "
                    f"collected_samples={collected_samples} "
                    f"restart_count="
                    f"{self._gyro_bias_collection_restart_count} "
                    f"reason={reason}."
                )

            return

        if (
            self._orientation_propagation_active
            or self._last_orientation_propagation_header_ns
            is not None
        ):
            self._orientation_propagation_restart_count += 1

        self._orientation_propagation_active = False
        self._last_orientation_propagation_header_ns = None

    def _gyroscope_bias_stationary_gate(
        self,
        message: HumanoidState,
        angular_velocity_radps: Tuple[float, float, float],
    ) -> Tuple[bool, str]:
        """Check joint and gyroscope motion before bias collection."""

        if self._latest_valid_joint_velocities_radps is None:
            return (
                False,
                "numerically validated joint velocities are unavailable",
            )

        maximum_joint_speed = max(
            abs(value)
            for value in self._latest_valid_joint_velocities_radps
        )

        joint_speed_limit = float(
            self._config[
                "gyro_bias_max_joint_speed_radps"
            ]
        )

        if maximum_joint_speed > joint_speed_limit:
            return (
                False,
                f"maximum joint speed={maximum_joint_speed:.6f} "
                f"rad/s exceeds calibration limit="
                f"{joint_speed_limit:.6f}",
            )

        wx, wy, wz = angular_velocity_radps

        angular_speed = sqrt(
            wx * wx
            + wy * wy
            + wz * wz
        )

        angular_speed_limit = float(
            self._config[
                "gyro_bias_max_angular_speed_radps"
            ]
        )

        if angular_speed > angular_speed_limit:
            return (
                False,
                f"gyroscope magnitude={angular_speed:.6f} rad/s "
                f"exceeds calibration limit="
                f"{angular_speed_limit:.6f}",
            )

        return (
            True,
            "joint and gyroscope stationary gates passed",
        )

    @staticmethod
    def _vector_mean_and_sample_stddev(
        samples: List[Tuple[float, float, float]],
    ) -> Tuple[
        Tuple[float, float, float],
        Tuple[float, float, float],
    ]:
        """Calculate three-axis means and sample standard deviations."""

        if len(samples) < 2:
            raise ValueError(
                "At least two samples are required for standard deviation."
            )

        sample_count = len(samples)

        means = tuple(
            sum(sample[axis] for sample in samples)
            / sample_count
            for axis in range(3)
        )

        standard_deviations = tuple(
            sqrt(
                sum(
                    (
                        sample[axis]
                        - means[axis]
                    )
                    ** 2
                    for sample in samples
                )
                / (sample_count - 1)
            )
            for axis in range(3)
        )

        return (
            means,
            standard_deviations,
        )

    def _orientation_in_local_odom_xyzw(
        self,
        normalized_reference_orientation_xyzw: Tuple[
            float,
            float,
            float,
            float,
        ],
    ) -> Tuple[float, float, float, float]:
        """Remove the frozen initial reference yaw from one measurement."""

        if self._initial_reference_yaw_rad is None:
            raise RuntimeError(
                "Initial reference yaw is unavailable."
            )

        remove_initial_yaw = self._yaw_quaternion_xyzw(
            -self._initial_reference_yaw_rad
        )

        local_orientation = self._quaternion_multiply_xyzw(
            remove_initial_yaw,
            normalized_reference_orientation_xyzw,
        )

        return self._normalize_quaternion_xyzw(
            local_orientation
        )

    @classmethod
    def _integrate_body_rate_quaternion(
        cls,
        orientation_xyzw: Tuple[float, float, float, float],
        body_rate_radps: Tuple[float, float, float],
        dt_sec: float,
    ) -> Tuple[float, float, float, float]:
        """Integrate one body-frame angular-rate sample."""

        if not isfinite(dt_sec) or dt_sec <= 0.0:
            raise ValueError(
                "Quaternion propagation dt must be finite and positive."
            )

        wx, wy, wz = body_rate_radps

        rate_norm = sqrt(
            wx * wx
            + wy * wy
            + wz * wz
        )

        if rate_norm <= GYROSCOPE_SMALL_RATE_EPSILON_RADPS:
            delta_quaternion = (
                0.0,
                0.0,
                0.0,
                1.0,
            )
        else:
            half_angle = 0.5 * rate_norm * dt_sec
            scale = sin(half_angle) / rate_norm

            delta_quaternion = (
                wx * scale,
                wy * scale,
                wz * scale,
                cos(half_angle),
            )

        propagated = cls._quaternion_multiply_xyzw(
            orientation_xyzw,
            delta_quaternion,
        )

        return cls._normalize_quaternion_xyzw(
            propagated
        )

    def _update_gyro_bias_and_orientation(
        self,
        *,
        message: HumanoidState,
        header_ns: int,
        angular_velocity_radps: Tuple[float, float, float],
        normalized_reference_orientation_xyzw: Tuple[
            float,
            float,
            float,
            float,
        ],
    ) -> None:
        """Collect startup bias or propagate orientation after calibration."""

        if not self._odom_origin_initialized:
            return

        measured_local_orientation = (
            self._orientation_in_local_odom_xyzw(
                normalized_reference_orientation_xyzw
            )
        )

        if not self._gyro_bias_valid:
            stationary, stationary_reason = (
                self._gyroscope_bias_stationary_gate(
                    message,
                    angular_velocity_radps,
                )
            )

            if not stationary:
                self._reset_gyro_pipeline_after_rejection(
                    reason=stationary_reason
                )

                self._status_reason = (
                    "waiting for stationary robot before gyroscope "
                    f"bias collection: {stationary_reason}"
                )
                return

            self._gyro_bias_samples.append(
                angular_velocity_radps
            )

            required_samples = int(
                self._config["gyro_bias_sample_count"]
            )

            if len(self._gyro_bias_samples) == 1:
                self.get_logger().info(
                    "Gyroscope bias collection started: "
                    f"required_samples={required_samples} "
                    f"epoch={self._epoch}."
                )

            if len(self._gyro_bias_samples) < required_samples:
                self._status_reason = (
                    "collecting gyroscope bias: "
                    f"{len(self._gyro_bias_samples)}/"
                    f"{required_samples}"
                )
                return

            means, standard_deviations = (
                self._vector_mean_and_sample_stddev(
                    self._gyro_bias_samples
                )
            )

            maximum_standard_deviation = max(
                standard_deviations
            )

            maximum_allowed_standard_deviation = float(
                self._config[
                    "gyro_bias_max_stddev_radps"
                ]
            )

            if (
                maximum_standard_deviation
                > maximum_allowed_standard_deviation
            ):
                self._gyro_bias_collection_restart_count += 1
                self._gyro_bias_samples = []

                self.get_logger().warning(
                    "Gyroscope bias calibration rejected: "
                    f"stddev_radps={standard_deviations} "
                    f"maximum_allowed="
                    f"{maximum_allowed_standard_deviation:.6f}; "
                    f"restart_count="
                    f"{self._gyro_bias_collection_restart_count}."
                )
                return

            self._gyro_bias_radps = means
            self._gyro_bias_stddev_radps = standard_deviations
            self._gyro_bias_valid = True
            self._gyro_bias_samples = []

            self._propagated_imu_orientation_odom_xyzw = (
                measured_local_orientation
            )

            self._last_orientation_propagation_header_ns = (
                header_ns
            )

            self._orientation_propagation_active = True
            self._orientation_propagation_count = 0

            self.get_logger().info(
                "Gyroscope bias accepted: "
                f"samples={required_samples} "
                f"bias_radps=("
                f"{means[0]:.6f}, "
                f"{means[1]:.6f}, "
                f"{means[2]:.6f}) "
                f"stddev_radps=("
                f"{standard_deviations[0]:.6f}, "
                f"{standard_deviations[1]:.6f}, "
                f"{standard_deviations[2]:.6f}) "
                "orientation_propagation_active=True; "
                "accelerometer and gravity handling remain pending; "
                f"accepted estimator sequence remains "
                f"{self._next_sequence}."
            )

            return

        bias_corrected_rate = tuple(
            angular_velocity_radps[axis]
            - self._gyro_bias_radps[axis]
            for axis in range(3)
        )

        self._latest_bias_corrected_angular_velocity_imu_radps = (
            bias_corrected_rate
        )

        if (
            not self._orientation_propagation_active
            or self._propagated_imu_orientation_odom_xyzw
            is None
            or self._last_orientation_propagation_header_ns
            is None
        ):
            self._propagated_imu_orientation_odom_xyzw = (
                measured_local_orientation
            )
            self._last_orientation_propagation_header_ns = (
                header_ns
            )
            self._orientation_propagation_active = True

            self.get_logger().warning(
                "Orientation propagation reinitialized from the current "
                f"validated absolute IMU orientation: "
                f"restart_count="
                f"{self._orientation_propagation_restart_count}."
            )
            return

        delta_ns = (
            header_ns
            - self._last_orientation_propagation_header_ns
        )

        dt_sec = delta_ns / NANOSECONDS_PER_SECOND

        maximum_dt = float(
            self._config["max_propagation_dt_sec"]
        )

        if (
            not isfinite(dt_sec)
            or dt_sec <= 0.0
            or dt_sec > maximum_dt
        ):
            self._orientation_propagation_restart_count += 1

            self._propagated_imu_orientation_odom_xyzw = (
                measured_local_orientation
            )
            self._last_orientation_propagation_header_ns = (
                header_ns
            )

            self.get_logger().warning(
                "Orientation propagation interval rejected; "
                "reinitialized from measured orientation: "
                f"dt_sec={dt_sec:.6f} "
                f"maximum_dt={maximum_dt:.6f} "
                f"restart_count="
                f"{self._orientation_propagation_restart_count}."
            )
            return

        self._propagated_imu_orientation_odom_xyzw = (
            self._integrate_body_rate_quaternion(
                self._propagated_imu_orientation_odom_xyzw,
                bias_corrected_rate,
                dt_sec,
            )
        )

        self._last_orientation_propagation_header_ns = header_ns
        self._orientation_propagation_count += 1

        if (
            self._orientation_propagation_count == 1
            or self._orientation_propagation_count % 100 == 0
        ):
            propagated_yaw = self._yaw_from_quaternion_xyzw(
                self._propagated_imu_orientation_odom_xyzw
            )

            self.get_logger().info(
                "Gyroscope orientation propagation: "
                f"count={self._orientation_propagation_count} "
                f"dt_sec={dt_sec:.6f} "
                f"bias_corrected_rate_radps=("
                f"{bias_corrected_rate[0]:.6f}, "
                f"{bias_corrected_rate[1]:.6f}, "
                f"{bias_corrected_rate[2]:.6f}) "
                f"propagated_yaw_rad={propagated_yaw:.6f}; "
                "accelerometer correction pending."
            )

    @staticmethod
    def _clean_near_zero(
        value: float,
    ) -> float:
        """Convert tiny positive or negative values to deterministic +0.0."""

        if abs(value) <= VECTOR_ZERO_EPSILON:
            return 0.0

        return value

    @classmethod
    def _clean_vector3(
        cls,
        vector: Tuple[float, float, float],
    ) -> Tuple[float, float, float]:
        """Canonicalize near-zero components of a three-axis vector."""

        return (
            cls._clean_near_zero(vector[0]),
            cls._clean_near_zero(vector[1]),
            cls._clean_near_zero(vector[2]),
        )

    def _validate_accelerometer_vector(
        self,
        message: HumanoidState,
    ) -> Tuple[
        bool,
        int,
        str,
        Optional[Tuple[float, float, float]],
    ]:
        """Validate pelvis specific force in the declared IMU frame."""

        vector = message.pelvis_linear_acceleration

        components = (
            ("x", float(vector.x)),
            ("y", float(vector.y)),
            ("z", float(vector.z)),
        )

        maximum_component = float(
            self._config[
                "accelerometer_max_abs_component_mps2"
            ]
        )

        for component_name, value in components:
            if not isfinite(value):
                return (
                    False,
                    FloatingBaseState.STATUS_IMU_INVALID,
                    f"pelvis_linear_acceleration.{component_name} "
                    "is not finite",
                    None,
                )

            if abs(value) > maximum_component:
                return (
                    False,
                    FloatingBaseState.STATUS_IMU_INVALID,
                    f"pelvis_linear_acceleration.{component_name}="
                    f"{value:.6f} m/s^2 exceeds "
                    f"accelerometer_max_abs_component_mps2="
                    f"{maximum_component:.6f}",
                    None,
                )

        return (
            True,
            FloatingBaseState.STATUS_INITIALIZING_STATE,
            "accelerometer vector validation passed",
            self._clean_vector3(
                (
                    components[0][1],
                    components[1][1],
                    components[2][1],
                )
            ),
        )

    def _handle_accelerometer_rejection(
        self,
        rejection_status: int,
        validation_reason: str,
    ) -> None:
        """Record an accelerometer rejection and interrupt dependent state."""

        self._accelerometer_rejected_state_count += 1
        self._last_accelerometer_rejection_reason = validation_reason

        reason_count = (
            self._accelerometer_rejection_reason_counts.get(
                validation_reason,
                0,
            )
            + 1
        )

        self._accelerometer_rejection_reason_counts[
            validation_reason
        ] = reason_count

        self._estimator_mode = FloatingBaseState.MODE_INITIALIZING
        self._status_code = rejection_status
        self._status_reason = validation_reason

        self._restart_initialization_progress(
            reason=(
                "accelerometer rejection during initialization: "
                f"{validation_reason}"
            )
        )

        self._reset_gyro_pipeline_after_rejection(
            reason=validation_reason
        )

        self._reset_accelerometer_pipeline_after_rejection(
            reason=validation_reason
        )

        self._reset_joint_continuity_baseline(
            reason=validation_reason
        )

        if (
            reason_count == 1
            or reason_count
            % ACCELEROMETER_REJECTION_LOG_INTERVAL
            == 0
        ):
            self.get_logger().warning(
                "Rejected synchronized HumanoidState accelerometer: "
                f"{validation_reason}; "
                f"reason_occurrence={reason_count} "
                f"accelerometer_valid="
                f"{self._accelerometer_valid_state_count} "
                f"accelerometer_rejected="
                f"{self._accelerometer_rejected_state_count} "
                f"accepted_estimator_sequence="
                f"{self._next_sequence}"
            )

    def _reset_accelerometer_pipeline_after_rejection(
        self,
        *,
        reason: str,
    ) -> None:
        """Invalidate the current gravity-removal output sample."""

        self._gravity_removal_active = False
        self._latest_specific_force_odom_mps2 = None
        self._latest_linear_acceleration_odom_mps2 = None
        self._last_accelerometer_correction_reason = reason

    @staticmethod
    def _quaternion_conjugate_xyzw(
        quaternion_xyzw: Tuple[float, float, float, float],
    ) -> Tuple[float, float, float, float]:
        """Return the conjugate of a normalized quaternion."""

        x, y, z, w = quaternion_xyzw

        return (
            -x,
            -y,
            -z,
            w,
        )

    @classmethod
    def _rotate_vector_by_quaternion_xyzw(
        cls,
        quaternion_xyzw: Tuple[float, float, float, float],
        vector_xyz: Tuple[float, float, float],
    ) -> Tuple[float, float, float]:
        """Rotate a vector using q ⊗ [v,0] ⊗ q*."""

        vector_quaternion = (
            vector_xyz[0],
            vector_xyz[1],
            vector_xyz[2],
            0.0,
        )

        rotated = cls._quaternion_multiply_xyzw(
            cls._quaternion_multiply_xyzw(
                quaternion_xyzw,
                vector_quaternion,
            ),
            cls._quaternion_conjugate_xyzw(
                quaternion_xyzw
            ),
        )

        return cls._clean_vector3(
            (
                rotated[0],
                rotated[1],
                rotated[2],
            )
        )

    @staticmethod
    def _wrap_angle_rad(
        angle_rad: float,
    ) -> float:
        """Wrap one angle to [-pi, pi)."""

        return (
            angle_rad + pi
        ) % (
            2.0 * pi
        ) - pi

    @staticmethod
    def _roll_pitch_yaw_from_quaternion_xyzw(
        quaternion_xyzw: Tuple[float, float, float, float],
    ) -> Tuple[float, float, float]:
        """Extract ZYX roll, pitch and yaw."""

        x, y, z, w = quaternion_xyzw

        roll = atan2(
            2.0 * (w * x + y * z),
            1.0 - 2.0 * (x * x + y * y),
        )

        sin_pitch = 2.0 * (
            w * y - z * x
        )

        sin_pitch = max(
            -1.0,
            min(1.0, sin_pitch),
        )

        pitch = atan2(
            sin_pitch,
            sqrt(
                max(
                    0.0,
                    1.0 - sin_pitch * sin_pitch,
                )
            ),
        )

        yaw = atan2(
            2.0 * (w * z + x * y),
            1.0 - 2.0 * (y * y + z * z),
        )

        return (
            roll,
            pitch,
            yaw,
        )

    @classmethod
    def _quaternion_from_roll_pitch_yaw_xyzw(
        cls,
        roll_rad: float,
        pitch_rad: float,
        yaw_rad: float,
    ) -> Tuple[float, float, float, float]:
        """Create a normalized ZYX roll-pitch-yaw quaternion."""

        half_roll = 0.5 * roll_rad
        half_pitch = 0.5 * pitch_rad
        half_yaw = 0.5 * yaw_rad

        cr = cos(half_roll)
        sr = sin(half_roll)
        cp = cos(half_pitch)
        sp = sin(half_pitch)
        cy = cos(half_yaw)
        sy = sin(half_yaw)

        quaternion = (
            sr * cp * cy - cr * sp * sy,
            cr * sp * cy + sr * cp * sy,
            cr * cp * sy - sr * sp * cy,
            cr * cp * cy + sr * sp * sy,
        )

        return cls._normalize_quaternion_xyzw(
            quaternion
        )

    @staticmethod
    def _accelerometer_roll_pitch_rad(
        specific_force_imu_mps2: Tuple[float, float, float],
    ) -> Tuple[float, float]:
        """Estimate body roll and pitch from gravity-dominated force."""

        ax, ay, az = specific_force_imu_mps2

        roll = atan2(
            ay,
            az,
        )

        pitch = atan2(
            -ax,
            sqrt(
                ay * ay
                + az * az
            ),
        )

        return (
            roll,
            pitch,
        )

    @classmethod
    def _apply_accelerometer_roll_pitch_correction(
        cls,
        orientation_odom_xyzw: Tuple[
            float,
            float,
            float,
            float,
        ],
        specific_force_imu_mps2: Tuple[float, float, float],
        correction_gain: float,
    ) -> Tuple[float, float, float, float]:
        """Correct roll and pitch while preserving propagated yaw."""

        current_roll, current_pitch, current_yaw = (
            cls._roll_pitch_yaw_from_quaternion_xyzw(
                orientation_odom_xyzw
            )
        )

        measured_roll, measured_pitch = (
            cls._accelerometer_roll_pitch_rad(
                specific_force_imu_mps2
            )
        )

        corrected_roll = current_roll + correction_gain * (
            cls._wrap_angle_rad(
                measured_roll - current_roll
            )
        )

        corrected_pitch = current_pitch + correction_gain * (
            cls._wrap_angle_rad(
                measured_pitch - current_pitch
            )
        )

        return cls._quaternion_from_roll_pitch_yaw_xyzw(
            corrected_roll,
            corrected_pitch,
            current_yaw,
        )

    def _accelerometer_correction_gate(
        self,
        *,
        message: HumanoidState,
        specific_force_imu_mps2: Tuple[float, float, float],
        bias_corrected_angular_velocity_radps: Tuple[
            float,
            float,
            float,
        ],
    ) -> Tuple[bool, str, float]:
        """Determine whether specific force is gravity dominated."""

        ax, ay, az = specific_force_imu_mps2

        acceleration_magnitude = sqrt(
            ax * ax
            + ay * ay
            + az * az
        )

        gravity = float(
            self._config["gravity_mps2"]
        )

        magnitude_tolerance = float(
            self._config[
                "accelerometer_stationary_norm_tolerance_mps2"
            ]
        )

        magnitude_error = abs(
            acceleration_magnitude - gravity
        )

        if magnitude_error > magnitude_tolerance:
            return (
                False,
                f"specific-force magnitude error="
                f"{magnitude_error:.6f} m/s^2 exceeds "
                f"tolerance={magnitude_tolerance:.6f}",
                acceleration_magnitude,
            )

        wx, wy, wz = (
            bias_corrected_angular_velocity_radps
        )

        angular_speed = sqrt(
            wx * wx
            + wy * wy
            + wz * wz
        )

        angular_speed_limit = float(
            self._config[
                "accelerometer_correction_max_angular_speed_radps"
            ]
        )

        if angular_speed > angular_speed_limit:
            return (
                False,
                f"bias-corrected angular speed="
                f"{angular_speed:.6f} rad/s exceeds "
                f"correction limit={angular_speed_limit:.6f}",
                acceleration_magnitude,
            )

        if self._latest_valid_joint_velocities_radps is None:
            return (
                False,
                "numerically validated joint velocities are unavailable",
                acceleration_magnitude,
            )

        maximum_joint_speed = max(
            abs(value)
            for value in self._latest_valid_joint_velocities_radps
        )

        joint_speed_limit = float(
            self._config[
                "accelerometer_correction_max_joint_speed_radps"
            ]
        )

        if maximum_joint_speed > joint_speed_limit:
            return (
                False,
                f"maximum joint speed={maximum_joint_speed:.6f} "
                f"rad/s exceeds correction limit="
                f"{joint_speed_limit:.6f}",
                acceleration_magnitude,
            )

        return (
            True,
            "gravity-direction correction gates passed",
            acceleration_magnitude,
        )

    def _update_accelerometer_and_gravity(
        self,
        *,
        message: HumanoidState,
        specific_force_imu_mps2: Tuple[float, float, float],
        angular_velocity_imu_radps: Tuple[float, float, float],
    ) -> None:
        """Correct roll/pitch and remove gravity from specific force."""

        if (
            not self._gyro_bias_valid
            or not self._orientation_propagation_active
            or self._propagated_imu_orientation_odom_xyzw
            is None
        ):
            return

        bias_corrected_rate = self._clean_vector3(
            tuple(
                angular_velocity_imu_radps[axis]
                - self._gyro_bias_radps[axis]
                for axis in range(3)
            )
        )

        self._latest_bias_corrected_angular_velocity_imu_radps = (
            bias_corrected_rate
        )

        (
            correction_allowed,
            correction_reason,
            acceleration_magnitude,
        ) = self._accelerometer_correction_gate(
            message=message,
            specific_force_imu_mps2=(
                specific_force_imu_mps2
            ),
            bias_corrected_angular_velocity_radps=(
                bias_corrected_rate
            ),
        )

        correction_applied = False

        if correction_allowed:
            correction_gain = float(
                self._config[
                    "accelerometer_roll_pitch_correction_gain"
                ]
            )

            self._propagated_imu_orientation_odom_xyzw = (
                self._apply_accelerometer_roll_pitch_correction(
                    self._propagated_imu_orientation_odom_xyzw,
                    specific_force_imu_mps2,
                    correction_gain,
                )
            )

            self._accelerometer_correction_count += 1
            correction_applied = True

        else:
            self._accelerometer_correction_skipped_count += 1

        self._last_accelerometer_correction_reason = (
            correction_reason
        )

        specific_force_odom = (
            self._rotate_vector_by_quaternion_xyzw(
                self._propagated_imu_orientation_odom_xyzw,
                specific_force_imu_mps2,
            )
        )

        gravity = float(
            self._config["gravity_mps2"]
        )

        linear_acceleration_odom = self._clean_vector3(
            (
                specific_force_odom[0],
                specific_force_odom[1],
                specific_force_odom[2] - gravity,
            )
        )

        self._latest_specific_force_odom_mps2 = (
            specific_force_odom
        )

        self._latest_linear_acceleration_odom_mps2 = (
            linear_acceleration_odom
        )

        self._accelerometer_gravity_initialized = True
        self._gravity_removal_active = True
        self._accelerometer_processing_count += 1

        if (
            self._accelerometer_processing_count == 1
            or self._accelerometer_processing_count % 100 == 0
        ):
            roll, pitch, yaw = (
                self._roll_pitch_yaw_from_quaternion_xyzw(
                    self._propagated_imu_orientation_odom_xyzw
                )
            )

            self.get_logger().info(
                "Accelerometer gravity processing: "
                f"count={self._accelerometer_processing_count} "
                f"correction_applied={correction_applied} "
                f"accel_norm_mps2="
                f"{acceleration_magnitude:.6f} "
                f"specific_force_odom_mps2=("
                f"{specific_force_odom[0]:.6f}, "
                f"{specific_force_odom[1]:.6f}, "
                f"{specific_force_odom[2]:.6f}) "
                f"linear_acceleration_odom_mps2=("
                f"{linear_acceleration_odom[0]:.6f}, "
                f"{linear_acceleration_odom[1]:.6f}, "
                f"{linear_acceleration_odom[2]:.6f}) "
                f"orientation_rpy_rad=("
                f"{roll:.6f}, "
                f"{pitch:.6f}, "
                f"{yaw:.6f}) "
                f"reason={correction_reason}; "
                "linear velocity and position remain pending; "
                f"accepted estimator sequence remains "
                f"{self._next_sequence}."
            )

    def _advance_initialization_state(
        self,
        *,
        message: HumanoidState,
        header_ns: int,
        source_sequence: int,
        normalized_imu_orientation_xyzw: Tuple[
            float,
            float,
            float,
            float,
        ],
    ) -> None:
        """Add one timing-valid sample to the initialization state machine."""

        # Once the local origin has been established, later sections continue
        # numerical and orientation initialization without rebuilding it.
        if self._odom_origin_initialized:
            return

        required_samples = int(
            self._config["initialization_sample_count"]
        )

        initialization_timeout_ns = round(
            float(self._config["initialization_timeout_sec"])
            * NANOSECONDS_PER_SECOND
        )

        if self._initialization_phase == (
            INITIALIZATION_PHASE_WAITING_FOR_VALID_INPUT
        ):
            self._start_initialization_window(header_ns)

        assert self._initialization_start_header_ns is not None

        elapsed_ns = (
            header_ns
            - self._initialization_start_header_ns
        )

        if elapsed_ns < 0:
            raise RuntimeError(
                "Initialization received a timestamp earlier than its "
                "window start after timing validation had passed."
            )

        if elapsed_ns > initialization_timeout_ns:
            self._restart_initialization_progress(
                reason=(
                    "initialization timeout exceeded before collecting "
                    f"{required_samples} consecutive samples"
                )
            )

            # The current timing-valid message becomes sample one of a fresh
            # initialization attempt.
            self._start_initialization_window(header_ns)

        self._accumulate_initialization_quaternion(
            normalized_imu_orientation_xyzw
        )

        self._initialization_sample_count += 1
        self._initialization_last_header_ns = header_ns

        if self._initialization_sample_count == 1:
            self.get_logger().info(
                "Initialization sample collection started: "
                f"epoch={self._epoch} "
                f"attempt={self._initialization_attempt_count} "
                f"required_samples={required_samples} "
                f"start_header_ns={header_ns}."
            )

        if self._initialization_sample_count >= required_samples:
            self._establish_initial_odom_origin(
                header_ns=header_ns,
                source_sequence=source_sequence,
            )

    def _accumulate_initialization_quaternion(
        self,
        quaternion_xyzw: Tuple[float, float, float, float],
    ) -> None:
        """Add one normalized quaternion using hemisphere alignment."""

        aligned = quaternion_xyzw

        if self._initialization_quaternion_reference_xyzw is None:
            self._initialization_quaternion_reference_xyzw = (
                quaternion_xyzw
            )
        else:
            reference = (
                self._initialization_quaternion_reference_xyzw
            )

            dot_product = sum(
                reference[index] * quaternion_xyzw[index]
                for index in range(4)
            )

            if dot_product < 0.0:
                aligned = tuple(
                    -value
                    for value in quaternion_xyzw
                )

        for index in range(4):
            self._initialization_quaternion_sum_xyzw[index] += (
                aligned[index]
            )

    def _mean_initialization_quaternion(
        self,
    ) -> Tuple[float, float, float, float]:
        """Return the normalized hemisphere-aligned quaternion mean."""

        x, y, z, w = (
            self._initialization_quaternion_sum_xyzw
        )

        norm = sqrt(
            x * x
            + y * y
            + z * z
            + w * w
        )

        minimum_norm = float(
            self._config["quaternion_min_norm"]
        )

        if norm < minimum_norm:
            raise RuntimeError(
                "Initialization quaternion mean is degenerate after "
                "hemisphere alignment."
            )

        inverse_norm = 1.0 / norm

        return (
            x * inverse_norm,
            y * inverse_norm,
            z * inverse_norm,
            w * inverse_norm,
        )

    @staticmethod
    def _quaternion_multiply_xyzw(
        left_xyzw: Tuple[float, float, float, float],
        right_xyzw: Tuple[float, float, float, float],
    ) -> Tuple[float, float, float, float]:
        """Return left ⊗ right using (x, y, z, w) ordering."""

        lx, ly, lz, lw = left_xyzw
        rx, ry, rz, rw = right_xyzw

        return (
            lw * rx + lx * rw + ly * rz - lz * ry,
            lw * ry - lx * rz + ly * rw + lz * rx,
            lw * rz + lx * ry - ly * rx + lz * rw,
            lw * rw - lx * rx - ly * ry - lz * rz,
        )

    @staticmethod
    def _normalize_quaternion_xyzw(
        quaternion_xyzw: Tuple[float, float, float, float],
    ) -> Tuple[float, float, float, float]:
        """Normalize an internally generated nondegenerate quaternion."""

        x, y, z, w = quaternion_xyzw

        norm = sqrt(
            x * x
            + y * y
            + z * z
            + w * w
        )

        if norm <= 0.0 or not isfinite(norm):
            raise RuntimeError(
                "Internally generated quaternion is degenerate."
            )

        inverse_norm = 1.0 / norm

        return (
            x * inverse_norm,
            y * inverse_norm,
            z * inverse_norm,
            w * inverse_norm,
        )

    @staticmethod
    def _yaw_from_quaternion_xyzw(
        quaternion_xyzw: Tuple[float, float, float, float],
    ) -> float:
        """Extract ZYX yaw from an IMU-to-reference quaternion."""

        x, y, z, w = quaternion_xyzw

        sin_yaw_cos_pitch = 2.0 * (
            w * z + x * y
        )

        cos_yaw_cos_pitch = 1.0 - 2.0 * (
            y * y + z * z
        )

        return atan2(
            sin_yaw_cos_pitch,
            cos_yaw_cos_pitch,
        )

    @staticmethod
    def _yaw_quaternion_xyzw(
        yaw_rad: float,
    ) -> Tuple[float, float, float, float]:
        """Create a pure-Z-axis yaw quaternion."""

        half_yaw = 0.5 * yaw_rad

        return (
            0.0,
            0.0,
            sin(half_yaw),
            cos(half_yaw),
        )

    def _start_initialization_window(
        self,
        header_ns: int,
    ) -> None:
        """Begin a fresh consecutive timing-valid sample window."""

        self._initialization_phase = (
            INITIALIZATION_PHASE_COLLECTING_SAMPLES
        )
        self._initialization_sample_count = 0
        self._initialization_start_header_ns = header_ns
        self._initialization_last_header_ns = None
        self._initialization_attempt_count += 1

        self._initialization_quaternion_reference_xyzw = None
        self._initialization_quaternion_sum_xyzw = [
            0.0,
            0.0,
            0.0,
            0.0,
        ]

    def _restart_initialization_progress(
        self,
        *,
        reason: str,
    ) -> None:
        """Clear an incomplete initialization sample streak.

        Once the odom origin is established, ordinary malformed or stale
        messages are rejected without destroying that origin. A full epoch
        reset remains the mechanism that invalidates an established origin.
        """

        if self._odom_origin_initialized:
            return

        had_progress = (
            self._initialization_phase
            == INITIALIZATION_PHASE_COLLECTING_SAMPLES
            or self._initialization_sample_count > 0
        )

        if had_progress:
            self._initialization_restart_count += 1
            self._last_initialization_restart_reason = reason

            self.get_logger().warning(
                "Initialization progress reset: "
                f"epoch={self._epoch} "
                f"collected_samples="
                f"{self._initialization_sample_count} "
                f"restart_count="
                f"{self._initialization_restart_count} "
                f"reason={reason}."
            )

        self._initialization_phase = (
            INITIALIZATION_PHASE_WAITING_FOR_VALID_INPUT
        )
        self._initialization_sample_count = 0
        self._initialization_start_header_ns = None
        self._initialization_last_header_ns = None

        self._initialization_quaternion_reference_xyzw = None
        self._initialization_quaternion_sum_xyzw = [
            0.0,
            0.0,
            0.0,
            0.0,
        ]

    def _establish_initial_odom_origin(
        self,
        *,
        header_ns: int,
        source_sequence: int,
    ) -> None:
        """Define the current base_footprint as the local odom zero pose."""

        self._initialization_phase = (
            INITIALIZATION_PHASE_ODOM_ORIGIN_ESTABLISHED
        )

        self._odom_origin_initialized = True
        self._odom_origin_epoch = self._epoch
        self._odom_origin_header_ns = header_ns
        self._odom_origin_source_sequence = source_sequence

        self._odom_origin_position_m = (
            0.0,
            0.0,
            0.0,
        )
        self._odom_origin_yaw_rad = 0.0

        # The current epoch now owns a valid local-origin contract.
        self._odom_origin_reset_required = False

        initial_reference_orientation = (
            self._mean_initialization_quaternion()
        )

        initial_reference_yaw = (
            self._yaw_from_quaternion_xyzw(
                initial_reference_orientation
            )
        )

        remove_initial_yaw = (
            self._yaw_quaternion_xyzw(
                -initial_reference_yaw
            )
        )

        initial_odom_orientation = (
            self._quaternion_multiply_xyzw(
                remove_initial_yaw,
                initial_reference_orientation,
            )
        )

        initial_odom_orientation = (
            self._normalize_quaternion_xyzw(
                initial_odom_orientation
            )
        )

        yaw_zeroed_yaw = self._yaw_from_quaternion_xyzw(
            initial_odom_orientation
        )

        self._initial_imu_orientation_reference_xyzw = (
            initial_reference_orientation
        )

        self._initial_imu_orientation_odom_xyzw = (
            initial_odom_orientation
        )

        self._initial_reference_yaw_rad = (
            initial_reference_yaw
        )

        self._initial_yaw_zeroed_yaw_rad = (
            yaw_zeroed_yaw
        )

        self.get_logger().info(
            "Initial local odom origin established: "
            f"epoch={self._odom_origin_epoch} "
            f"header_ns={self._odom_origin_header_ns} "
            f"source_sequence="
            f"{self._odom_origin_source_sequence} "
            f"samples={self._initialization_sample_count} "
            "position_m=(0.0, 0.0, 0.0) "
            "yaw_rad=0.0; "
            f"initial_reference_orientation_xyzw="
            f"{self._initial_imu_orientation_reference_xyzw} "
            f"initial_reference_yaw_rad="
            f"{self._initial_reference_yaw_rad:.6f} "
            f"initial_odom_orientation_xyzw="
            f"{self._initial_imu_orientation_odom_xyzw} "
            f"yaw_zeroed_yaw_rad="
            f"{self._initial_yaw_zeroed_yaw_rad:.6f}; "
            "gyro-bias and orientation propagation remain pending; "
            f"accepted estimator sequence remains "
            f"{self._next_sequence}."
        )

    def _begin_new_epoch(
        self,
        *,
        reset_reason: str,
        triggering_message: HumanoidState,
    ) -> None:
        """Close the old timing history and establish a new estimator epoch.

        The transition is synchronous in the current single-threaded executor.
        No incoming callback can update the old baseline between the reset
        detection and completion of this method.
        """

        (
            trigger_stamp_valid,
            triggering_header_ns,
            conversion_reason,
        ) = self._time_to_nanoseconds(
            triggering_message.header.stamp,
            "header.stamp",
        )

        if not trigger_stamp_valid:
            raise RuntimeError(
                "Epoch reset was requested with an invalid trigger "
                f"timestamp: {conversion_reason}"
            )

        previous_epoch = self._epoch
        previous_header_ns = self._last_timing_valid_header_ns

        self._time_reset_pending = True
        self._estimator_mode = FloatingBaseState.MODE_RESETTING
        self._status_code = FloatingBaseState.STATUS_TIME_RESET
        self._status_reason = reset_reason

        self.get_logger().warning(
            "Detected ROS timing discontinuity; beginning estimator epoch reset: "
            f"old_epoch={previous_epoch} "
            f"previous_header_ns={previous_header_ns} "
            f"trigger_header_ns={triggering_header_ns} "
            f"reason={reset_reason}."
        )

        # The epoch value distinguishes states before and after the
        # discontinuity, even when sequence values restart from zero.
        self._epoch += 1
        self._epoch_reset_count += 1

        if reset_reason.startswith(
            "positive propagation gap:"
        ):
            self.get_logger().warning(
                "FLOATING_BASE_ESTIMATOR POSITIVE_GAP_RESET: "
                f"{reset_reason} "
                f"old_epoch={previous_epoch} "
                f"new_epoch={self._epoch} "
                f"input_sequence="
                f"{int(triggering_message.sequence)}."
            )

        elif reset_reason == (
            "header.stamp moved backward beyond the "
            "configured tolerance"
        ):
            self.get_logger().warning(
                "FLOATING_BASE_ESTIMATOR CLOCK_REWIND_RESET: "
                f"old_epoch={previous_epoch} "
                f"new_epoch={self._epoch} "
                f"previous_header_ns={previous_header_ns} "
                f"trigger_header_ns={triggering_header_ns} "
                f"input_sequence="
                f"{int(triggering_message.sequence)} "
                f"reason={reset_reason}."
            )

        if reset_reason.startswith(
            "pose discontinuity:"
        ):
            self._pose_discontinuity_reset_count += 1

            self.get_logger().warning(
                "FLOATING_BASE_ESTIMATOR "
                "POSE_DISCONTINUITY_RESET: "
                f"{reset_reason} "
                f"old_epoch={previous_epoch} "
                f"new_epoch={self._epoch} "
                f"input_sequence="
                f"{int(triggering_message.sequence)} "
                f"reset_count="
                f"{self._pose_discontinuity_reset_count}."
            )

        # Future accepted-state sequencing is local to one epoch.
        self._next_sequence = 0

        # A new time history requires a new initialization window and local
        # odom origin. Static configuration and canonical joint ordering remain.
        self._initialization_phase = INITIALIZATION_PHASE_RESETTING
        self._initialization_sample_count = 0
        self._initialization_start_header_ns = None
        self._initialization_last_header_ns = None

        self._odom_origin_initialized = False
        self._odom_origin_epoch = None
        self._odom_origin_header_ns = None
        self._odom_origin_source_sequence = None
        self._odom_origin_position_m = (
            0.0,
            0.0,
            0.0,
        )
        self._odom_origin_yaw_rad = 0.0

        self._initial_imu_orientation_reference_xyzw = None
        self._initial_imu_orientation_odom_xyzw = None
        self._initial_reference_yaw_rad = None
        self._initial_yaw_zeroed_yaw_rad = None

        self._initialization_quaternion_reference_xyzw = None
        self._initialization_quaternion_sum_xyzw = [
            0.0,
            0.0,
            0.0,
            0.0,
        ]

        self._latest_normalized_imu_orientation_xyzw = None

        self._clear_current_forward_kinematics_state()

        self._clear_current_support_translation_state()

        self._reset_contact_state_cache()

        self._reset_contact_stream_recovery_state()

        self._reset_flight_mode_state()

        self._reset_pose_fusion_state()

        self._reset_dynamic_support_anchor_state()

        self._reset_pelvis_velocity_baseline()

        self._support_anchor_initialized = False
        self._support_anchor_foot = None
        self._odom_to_support_anchor_transform = None
        self._opposite_anchor_foot = None
        self._odom_to_opposite_foot_anchor_transform = None

        self._clear_current_support_quality_state()
        self._support_anchor_initialized_header_ns = None


        self._state_joint_model_contract_valid = False
        self._state_joint_to_model_indices = None

        self._latest_valid_joint_names = None
        self._latest_valid_joint_positions_rad = None
        self._latest_valid_joint_velocities_radps = None

        self._joint_continuity_baseline_positions_rad = None
        self._joint_continuity_baseline_velocities_radps = None
        self._joint_continuity_baseline_header_ns = None
        self._joint_continuity_baseline_source_sequence = None

        self._last_joint_continuity_max_step_rad = 0.0
        self._last_joint_continuity_max_residual_rad = 0.0

        self._latest_valid_joint_efforts_nm = None
        self._actuator_effort_feedback_quality = (
            EFFORT_FEEDBACK_QUALITY_UNAVAILABLE
        )
        self._effort_unavailable_contract_logged = False

        self._latest_valid_angular_velocity_imu_radps = None
        self._latest_bias_corrected_angular_velocity_imu_radps = None

        self._gyro_bias_samples = []
        self._gyro_bias_valid = False
        self._gyro_bias_radps = (
            0.0,
            0.0,
            0.0,
        )
        self._gyro_bias_stddev_radps = (
            float("inf"),
            float("inf"),
            float("inf"),
        )

        self._orientation_propagation_active = False
        self._propagated_imu_orientation_odom_xyzw = None
        self._last_orientation_propagation_header_ns = None
        self._orientation_propagation_count = 0

        self._latest_valid_specific_force_imu_mps2 = None
        self._latest_specific_force_odom_mps2 = None
        self._latest_linear_acceleration_odom_mps2 = None

        self._accelerometer_gravity_initialized = False
        self._gravity_removal_active = False
        self._accelerometer_processing_count = 0
        self._accelerometer_correction_count = 0
        self._accelerometer_correction_skipped_count = 0
        self._last_accelerometer_correction_reason = ""

        # Clear every implemented timing and source-sequence baseline.
        self._last_timing_valid_state = None
        self._last_timing_valid_header_ns = None
        self._last_timing_valid_joint_ns = None
        self._last_timing_valid_imu_ns = None
        self._last_timing_valid_source_sequence = None

        # Reset per-epoch diagnostics while preserving lifetime totals.
        self._epoch_timing_valid_state_count = 0
        self._epoch_source_sequence_gap_count = 0

        self._last_epoch_reset_reason = reset_reason
        self._last_epoch_reset_previous_header_ns = previous_header_ns
        self._last_epoch_reset_trigger_header_ns = triggering_header_ns

        # The actual odometry origin is introduced later. This flag preserves
        # the configuration decision across the intervening sections.
        self._odom_origin_reset_required = bool(
            self._config["reset_odom_origin_on_epoch"]
        )

        self._initialization_phase = (
            INITIALIZATION_PHASE_WAITING_FOR_VALID_INPUT
        )

        self._time_reset_pending = False
        self._estimator_mode = FloatingBaseState.MODE_INITIALIZING
        self._status_code = FloatingBaseState.STATUS_TIME_RESET
        self._status_reason = (
            f"epoch {self._epoch} established after ROS timing discontinuity; "
            "waiting for first timing-valid state"
        )

        self.get_logger().warning(
            "Estimator epoch advanced: "
            f"old_epoch={previous_epoch} "
            f"new_epoch={self._epoch} "
            f"epoch_reset_count={self._epoch_reset_count} "
            f"next_sequence={self._next_sequence} "
            f"odom_origin_reset_required="
            f"{self._odom_origin_reset_required}."
        )

    def _handle_structural_rejection(
        self,
        rejection_status: int,
        validation_reason: str,
    ) -> None:
        """Record and rate-limit one structural rejection."""

        self._structurally_rejected_state_count += 1
        self._last_structure_rejection_reason = validation_reason

        reason_count = (
            self._structure_rejection_reason_counts.get(
                validation_reason,
                0,
            )
            + 1
        )

        self._structure_rejection_reason_counts[
            validation_reason
        ] = reason_count

        if self._structurally_valid_state_count == 0:
            self._estimator_mode = FloatingBaseState.MODE_UNINITIALIZED
        else:
            self._estimator_mode = FloatingBaseState.MODE_INITIALIZING

        self._status_code = rejection_status
        self._status_reason = validation_reason

        self._restart_initialization_progress(
            reason=(
                "structural rejection during initialization: "
                f"{validation_reason}"
            )
        )

        self._reset_gyro_pipeline_after_rejection(
            reason=validation_reason
        )

        self._reset_accelerometer_pipeline_after_rejection(
            reason=validation_reason
        )

        self._reset_joint_continuity_baseline(
            reason=validation_reason
        )

        if (
            reason_count == 1
            or reason_count % STRUCTURE_REJECTION_LOG_INTERVAL == 0
        ):
            self.get_logger().warning(
                "Rejected synchronized HumanoidState structure: "
                f"{validation_reason}; "
                f"reason_occurrence={reason_count} "
                f"received={self._received_state_count} "
                f"structurally_valid="
                f"{self._structurally_valid_state_count} "
                f"structurally_rejected="
                f"{self._structurally_rejected_state_count} "
                f"accepted_estimator_sequence="
                f"{self._next_sequence}"
            )

    def _handle_timing_rejection(
        self,
        rejection_status: int,
        validation_reason: str,
    ) -> None:
        """Record and rate-limit one timestamp or sequence rejection."""

        self._timing_rejected_state_count += 1
        self._last_timing_rejection_reason = validation_reason

        reason_count = (
            self._timing_rejection_reason_counts.get(
                validation_reason,
                0,
            )
            + 1
        )

        self._timing_rejection_reason_counts[
            validation_reason
        ] = reason_count

        if rejection_status == FloatingBaseState.STATUS_TIME_RESET:
            self._estimator_mode = FloatingBaseState.MODE_RESETTING
            self._time_reset_pending = True
        else:
            self._estimator_mode = FloatingBaseState.MODE_INITIALIZING

        self._status_code = rejection_status
        self._status_reason = validation_reason

        self._restart_initialization_progress(
            reason=(
                "timing rejection during initialization: "
                f"{validation_reason}"
            )
        )

        self._reset_gyro_pipeline_after_rejection(
            reason=validation_reason
        )

        self._reset_accelerometer_pipeline_after_rejection(
            reason=validation_reason
        )

        self._reset_joint_continuity_baseline(
            reason=validation_reason
        )

        if (
            reason_count == 1
            or reason_count % TIMING_REJECTION_LOG_INTERVAL == 0
        ):
            self.get_logger().warning(
                "Rejected synchronized HumanoidState timing: "
                f"{validation_reason}; "
                f"reason_occurrence={reason_count} "
                f"received={self._received_state_count} "
                f"timing_valid={self._timing_valid_state_count} "
                f"timing_rejected="
                f"{self._timing_rejected_state_count} "
                f"time_reset_pending={self._time_reset_pending} "
                f"accepted_estimator_sequence="
                f"{self._next_sequence}"
            )

    def _validate_synchronized_state_timing(
        self,
        message: HumanoidState,
    ) -> Tuple[
        bool,
        int,
        str,
        Optional[int],
        Optional[int],
        Optional[int],
        Optional[int],
        int,
    ]:
        """Validate source timing with backward-time detection first.

        Historical timestamp continuity is evaluated before source-sequence
        monotonicity. A restarted source may legitimately reset its sequence
        when ROS time begins a new epoch.
        """

        if self._time_reset_pending:
            return (
                False,
                FloatingBaseState.STATUS_TIME_RESET,
                "time reset is pending epoch handling",
                None,
                None,
                None,
                None,
                0,
            )

        valid, header_ns, reason = self._time_to_nanoseconds(
            message.header.stamp,
            "header.stamp",
        )

        if not valid:
            return self._timing_failure(reason)

        valid, joint_ns, reason = self._time_to_nanoseconds(
            message.joint_stamp,
            "joint_stamp",
        )

        if not valid:
            return self._timing_failure(reason)

        valid, imu_ns, reason = self._time_to_nanoseconds(
            message.imu_stamp,
            "imu_stamp",
        )

        if not valid:
            return self._timing_failure(reason)

        joint_age = float(message.joint_age_sec)
        imu_age = float(message.imu_age_sec)
        source_skew = float(message.source_skew_sec)

        for field_name, value in (
            ("joint_age_sec", joint_age),
            ("imu_age_sec", imu_age),
            ("source_skew_sec", source_skew),
        ):
            if not isfinite(value):
                return self._timing_failure(
                    f"{field_name} is not finite"
                )

            if value < 0.0:
                return self._timing_failure(
                    f"{field_name} is negative"
                )

        calculated_joint_age = (
            header_ns - joint_ns
        ) / NANOSECONDS_PER_SECOND

        calculated_imu_age = (
            header_ns - imu_ns
        ) / NANOSECONDS_PER_SECOND

        calculated_skew = abs(
            joint_ns - imu_ns
        ) / NANOSECONDS_PER_SECOND

        if calculated_joint_age < 0.0:
            return self._timing_failure(
                "joint_stamp is later than header.stamp"
            )

        if calculated_imu_age < 0.0:
            return self._timing_failure(
                "imu_stamp is later than header.stamp"
            )

        tolerance = TIMING_SELF_CONSISTENCY_TOLERANCE_SEC

        if abs(joint_age - calculated_joint_age) > tolerance:
            return self._timing_failure(
                "joint_age_sec is inconsistent with "
                "header.stamp and joint_stamp"
            )

        if abs(imu_age - calculated_imu_age) > tolerance:
            return self._timing_failure(
                "imu_age_sec is inconsistent with "
                "header.stamp and imu_stamp"
            )

        if abs(source_skew - calculated_skew) > tolerance:
            return self._timing_failure(
                "source_skew_sec is inconsistent with "
                "joint_stamp and imu_stamp"
            )

        if (
            joint_age
            > float(self._config["max_joint_state_age_sec"])
            + tolerance
        ):
            return self._timing_failure(
                f"joint_age_sec={joint_age:.6f} exceeds "
                f"max_joint_state_age_sec="
                f"{float(self._config['max_joint_state_age_sec']):.6f}"
            )

        if (
            imu_age
            > float(self._config["max_imu_age_sec"])
            + tolerance
        ):
            return self._timing_failure(
                f"imu_age_sec={imu_age:.6f} exceeds "
                f"max_imu_age_sec="
                f"{float(self._config['max_imu_age_sec']):.6f}"
            )

        if (
            source_skew
            > float(self._config["max_joint_imu_skew_sec"])
            + tolerance
        ):
            return self._timing_failure(
                f"source_skew_sec={source_skew:.6f} exceeds "
                f"max_joint_imu_skew_sec="
                f"{float(self._config['max_joint_imu_skew_sec']):.6f}"
            )

        backward_tolerance_ns = round(
            float(self._config["backward_time_tolerance_sec"])
            * NANOSECONDS_PER_SECOND
        )

        # Backward synchronized time has priority over sequence checks.
        # A source restart commonly resets both fields together.
        if self._last_timing_valid_header_ns is not None:
            delta_ns = header_ns - self._last_timing_valid_header_ns

            if delta_ns < -backward_tolerance_ns:
                return (
                    False,
                    FloatingBaseState.STATUS_TIME_RESET,
                    "header.stamp moved backward beyond the configured "
                    "tolerance",
                    None,
                    None,
                    None,
                    None,
                    0,
                )

            if delta_ns <= 0:
                return self._timing_failure(
                    "header.stamp did not advance"
                )

            delta_sec = delta_ns / NANOSECONDS_PER_SECOND

            if (
                delta_sec
                > float(self._config["max_propagation_dt_sec"])
                + tolerance
            ):
                return (
                    False,
                    FloatingBaseState.STATUS_TIME_RESET,
                    "positive propagation gap: "
                    f"detected_dt_sec={delta_sec:.6f} "
                    f"max_propagation_dt_sec="
                    f"{float(self._config['max_propagation_dt_sec']):.6f}",
                    None,
                    None,
                    None,
                    None,
                    0,
                )

        source_sequence = message.sequence

        if (
            isinstance(source_sequence, bool)
            or not isinstance(source_sequence, int)
            or source_sequence < 0
        ):
            return self._timing_failure(
                "sequence must be a nonnegative integer"
            )

        sequence_gap = 0

        if self._last_timing_valid_source_sequence is not None:
            if source_sequence <= self._last_timing_valid_source_sequence:
                return self._timing_failure(
                    f"source sequence did not advance: "
                    f"previous="
                    f"{self._last_timing_valid_source_sequence} "
                    f"current={source_sequence}"
                )

            sequence_gap = (
                source_sequence
                - self._last_timing_valid_source_sequence
                - 1
            )

        if (
            self._last_timing_valid_joint_ns is not None
            and joint_ns
            < self._last_timing_valid_joint_ns - backward_tolerance_ns
        ):
            return self._timing_failure(
                "joint_stamp moved backward"
            )

        if (
            self._last_timing_valid_imu_ns is not None
            and imu_ns
            < self._last_timing_valid_imu_ns - backward_tolerance_ns
        ):
            return self._timing_failure(
                "imu_stamp moved backward"
            )

        return (
            True,
            FloatingBaseState.STATUS_INITIALIZING_STATE,
            "timing validation passed",
            header_ns,
            joint_ns,
            imu_ns,
            source_sequence,
            sequence_gap,
        )

    @staticmethod
    def _timing_failure(
        reason: str,
    ) -> Tuple[
        bool,
        int,
        str,
        Optional[int],
        Optional[int],
        Optional[int],
        Optional[int],
        int,
    ]:
        """Return one standard non-reset timing failure result."""

        return (
            False,
            FloatingBaseState.STATUS_TIMING_INVALID,
            reason,
            None,
            None,
            None,
            None,
            0,
        )

    @staticmethod
    def _time_to_nanoseconds(
        stamp,
        field_name: str,
    ) -> Tuple[bool, int, str]:
        """Convert one ROS timestamp after validating its representation."""

        sec = stamp.sec
        nanosec = stamp.nanosec

        if isinstance(sec, bool) or not isinstance(sec, int):
            return (
                False,
                0,
                f"{field_name}.sec is not an integer",
            )

        if isinstance(nanosec, bool) or not isinstance(nanosec, int):
            return (
                False,
                0,
                f"{field_name}.nanosec is not an integer",
            )

        if sec < 0:
            return (
                False,
                0,
                f"{field_name}.sec is negative",
            )

        if not 0 <= nanosec < NANOSECONDS_PER_SECOND:
            return (
                False,
                0,
                f"{field_name}.nanosec is outside [0, 1000000000)",
            )

        return (
            True,
            sec * NANOSECONDS_PER_SECOND + nanosec,
            "",
        )

    @staticmethod
    def _validate_synchronized_state_structure(
        message: HumanoidState,
    ) -> Tuple[bool, int, str]:
        """Validate message dimensions, joint identity and upstream flags.

        This method deliberately performs no floating-point finiteness,
        timestamp, quaternion, age, skew or sequence validation.

        Returns:
            A tuple containing:

            * whether the structure passed,
            * the status code to use when it failed,
            * a deterministic validation reason.
        """

        joint_arrays = (
            ("joint_names", message.joint_names),
            ("position", message.position),
            ("velocity", message.velocity),
            ("effort", message.effort),
        )

        for field_name, values in joint_arrays:
            try:
                field_length = len(values)
            except TypeError:
                return (
                    False,
                    FloatingBaseState.STATUS_JOINT_STATE_INVALID,
                    f"{field_name} does not provide an array length",
                )

            if field_length != EXPECTED_JOINT_COUNT:
                return (
                    False,
                    FloatingBaseState.STATUS_JOINT_STATE_INVALID,
                    f"{field_name} length is {field_length}; "
                    f"expected {EXPECTED_JOINT_COUNT}",
                )

        validated_names = []

        for index, joint_name in enumerate(message.joint_names):
            if not isinstance(joint_name, str):
                return (
                    False,
                    FloatingBaseState.STATUS_JOINT_STATE_INVALID,
                    f"joint_names[{index}] is not a string",
                )

            if not joint_name:
                return (
                    False,
                    FloatingBaseState.STATUS_JOINT_STATE_INVALID,
                    f"joint_names[{index}] is empty",
                )

            if joint_name != joint_name.strip():
                return (
                    False,
                    FloatingBaseState.STATUS_JOINT_STATE_INVALID,
                    f"joint_names[{index}] contains leading or trailing "
                    "whitespace",
                )

            if any(character.isspace() for character in joint_name):
                return (
                    False,
                    FloatingBaseState.STATUS_JOINT_STATE_INVALID,
                    f"joint_names[{index}] contains whitespace",
                )

            validated_names.append(joint_name)

        if len(set(validated_names)) != EXPECTED_JOINT_COUNT:
            return (
                False,
                FloatingBaseState.STATUS_JOINT_STATE_INVALID,
                "joint_names contains one or more duplicate entries",
            )

        # These flags are declarations made by the Layer 03-01 aggregator.
        # Independent timestamp and numerical verification is still required
        # in later sections.
        if not message.joint_state_valid:
            return (
                False,
                FloatingBaseState.STATUS_JOINT_STATE_INVALID,
                "joint_state_valid is false",
            )

        if not message.imu_valid:
            return (
                False,
                FloatingBaseState.STATUS_IMU_INVALID,
                "imu_valid is false",
            )

        if not message.synchronized:
            return (
                False,
                FloatingBaseState.STATUS_TIMING_INVALID,
                "synchronized is false",
            )

        return (
            True,
            FloatingBaseState.STATUS_INITIALIZING_STATE,
            "structural validation passed",
        )

    def _log_startup_contract(self) -> None:
        """Report the accepted configuration and inactive interfaces."""

        self.get_logger().info(
            "Started humanoid floating-base estimator configuration skeleton."
        )

        self.get_logger().info(
            "Accepted root frames: "
            f"{self._config['odom_frame_id']} -> "
            f"{self._config['base_footprint_frame_id']} -> "
            f"{self._config['pelvis_frame_id']}"
        )

        self.get_logger().info(
            "Configured synchronized input: "
            f"{self._config['synchronized_state_topic']}"
        )

        self.get_logger().info(
            "Configured nominal estimator rate: "
            f"{self._config['nominal_update_rate_hz']:.3f} Hz"
        )

        self.get_logger().info(
            "Timing limits: "
            f"joint_age={self._config['max_joint_state_age_sec']:.6f}s "
            f"imu_age={self._config['max_imu_age_sec']:.6f}s "
            f"joint_imu_skew="
            f"{self._config['max_joint_imu_skew_sec']:.6f}s"
        )

        self.get_logger().info(
            "Feature switches: "
            f"contact_aiding={self._config['enable_contact_aiding']} "
            f"external_odom={self._config['enable_external_odom']} "
            f"ground_truth_bypass="
            f"{self._config['ground_truth_bypass_enabled']}"
        )

        self.get_logger().info(
            "Current state: "
            f"mode={self._estimator_mode} "
            f"status={self._status_code} "
            f"epoch={self._epoch} "
            f"next_sequence={self._next_sequence}"
        )

        self.get_logger().info(
            f"Status reason: {self._status_reason}"
        )

        self.get_logger().info(
            "Synchronized-state subscription active: "
            f"topic={self._config['synchronized_state_topic']} "
            f"type=humanoid_control_msgs/msg/HumanoidState "
            f"history=KEEP_LAST "
            f"depth={SYNCHRONIZED_STATE_QOS_DEPTH} "
            f"reliability=BEST_EFFORT "
            f"durability=VOLATILE"
        )

        self.get_logger().info(
            "Structural input gate active: "
            f"expected_joint_count={EXPECTED_JOINT_COUNT}; "
            "nonempty unique joint names required; "
            "stable joint order required; "
            "joint_state_valid, imu_valid and synchronized must be true."
        )

        self.get_logger().info(
            "Timing input gate active: "
            "header, joint and IMU timestamps validated; "
            "reported ages and skew cross-checked; "
            "source sequence must advance; "
            "sequence gaps are recorded; "
            "backward time latches RESETTING."
        )

        self.get_logger().info(
            "Epoch reset manager active: "
            "backward synchronized time closes the old history; "
            "epoch increments; timing and source-sequence baselines clear; "
            "the trigger message is revalidated in the new epoch."
        )

        self.get_logger().info(
            "Epoch policy: "
            f"current_epoch={self._epoch} "
            f"reset_odom_origin_on_epoch="
            f"{self._config['reset_odom_origin_on_epoch']} "
            f"next_sequence={self._next_sequence}."
        )

        self.get_logger().info(
            "IMU interface contract active: "
            f"required_frame_id={self._config['imu_frame_id']!r} "
            f"axis_convention="
            f"{self._config['imu_axis_convention']!r} "
            f"orientation_semantics="
            f"{self._config['imu_orientation_semantics']!r}; "
            "angular velocity and linear acceleration are expressed "
            "in the declared IMU frame."
        )

        self.get_logger().info(
            "Joint numerical gate active: "
            f"expected_joints={EXPECTED_JOINT_COUNT} "
            f"global_position_limit="
            f"{self._config['joint_position_max_abs_rad']:.6f} rad "
            f"global_velocity_limit="
            f"{self._config['joint_velocity_max_abs_radps']:.6f} rad/s; "
            "per-joint model limits remain pending."
        )

        self.get_logger().info(
            "Joint continuity gate active: "
            f"maximum_dt="
            f"{self._config['joint_continuity_max_dt_sec']:.6f} s "
            f"position_step_margin="
            f"{self._config['joint_position_step_margin_rad']:.6f} rad "
            f"velocity_residual_abs_tolerance="
            f"{self._config['joint_velocity_consistency_abs_tolerance_rad']:.6f} rad "
            f"velocity_residual_relative_tolerance="
            f"{self._config['joint_velocity_consistency_relative_tolerance']:.6f}."
        )

        self.get_logger().info(
            "Joint continuity policy: "
            "consecutive accepted states are checked using timestamped "
            "position change and trapezoidal velocity integration; "
            "source gaps, long intervals and resets establish a new "
            "baseline instead of causing a false discontinuity."
        )

        self.get_logger().info(
            "Optional joint effort contract active: "
            f"complete_vector_limit="
            f"{self._config['joint_effort_max_abs_nm']:.6f} N*m; "
            "effort_valid=False is admissible and clears cached effort; "
            "effort_valid=True requires all 25 values to be finite "
            "and bounded."
        )

        self.get_logger().info(
            "Actuator-feedback quality contract: "
            "quality=0.0 means complete effort unavailable; "
            "quality=1.0 means all 25 efforts are valid; "
            "partial-vector quality is not representable by the "
            "current HumanoidState interface."
        )

        self.get_logger().info(
            "Gyroscope gate active: "
            f"maximum_abs_component="
            f"{self._config['gyro_max_abs_rate_radps']:.6f} rad/s; "
            f"bias_samples="
            f"{self._config['gyro_bias_sample_count']} "
            f"stationary_joint_limit="
            f"{self._config['gyro_bias_max_joint_speed_radps']:.6f} "
            f"stationary_gyro_limit="
            f"{self._config['gyro_bias_max_angular_speed_radps']:.6f} "
            f"bias_stddev_limit="
            f"{self._config['gyro_bias_max_stddev_radps']:.6f}."
        )

        self.get_logger().info(
            "Gyroscope propagation policy: "
            "body-frame bias-corrected angular velocity is integrated by "
            "right-multiplying an axis-angle quaternion increment; "
            "accelerometer correction is not active yet."
        )

        self.get_logger().info(
            "Accelerometer gate active: "
            f"gravity={self._config['gravity_mps2']:.5f} m/s^2 "
            f"maximum_abs_component="
            f"{self._config['accelerometer_max_abs_component_mps2']:.3f} "
            f"stationary_norm_tolerance="
            f"{self._config['accelerometer_stationary_norm_tolerance_mps2']:.3f} "
            f"roll_pitch_gain="
            f"{self._config['accelerometer_roll_pitch_correction_gain']:.3f}."
        )

        self.get_logger().info(
            "Accelerometer processing policy: "
            "specific force is expressed in pelvis_imu_link; "
            "gravity-dominated samples correct roll and pitch; "
            "yaw remains gyroscope propagated; "
            "specific force is rotated into odom and gravity is removed."
        )

        self.get_logger().info(
            "Quaternion gate active: "
            f"minimum_norm="
            f"{self._config['quaternion_min_norm']:.12f} "
            f"normalization_tolerance="
            f"{self._config['quaternion_normalization_tolerance']:.12f}; "
            "non-finite, degenerate and excessively non-unit "
            "orientations are rejected."
        )

        self.get_logger().info(
            "Initial orientation policy: "
            "normalized initialization quaternions are hemisphere aligned "
            "and averaged; the mean reference yaw becomes local odom yaw zero."
        )

        self.get_logger().info(
            "Initialization state machine active: "
            f"required_consecutive_samples="
            f"{self._config['initialization_sample_count']} "
            f"timeout_sec="
            f"{self._config['initialization_timeout_sec']:.3f}; "
            "rejected input resets incomplete progress."
        )

        self.get_logger().info(
            "Initial odom-origin policy: "
            "the current base_footprint becomes position=(0,0,0), yaw=0 "
            "after the initialization sample gate passes; "
            "orientation initialization remains pending."
        )

        self.get_logger().info(
            "No estimator publication, /odom publication, TF broadcaster, "
            "contact input or actuator interface is active in this section."
        )

        self.get_logger().info(
            "Safety contract: this node estimates state only and has no "
            "authority to command robot joints or actuators."
        )


def main(args: Optional[List[str]] = None) -> None:
    """Initialize ROS 2, run the node and shut down safely."""

    rclpy.init(args=args)

    node: Optional[HumanoidFloatingBaseEstimator] = None

    try:
        node = HumanoidFloatingBaseEstimator()
        rclpy.spin(node)

    except (KeyboardInterrupt, ExternalShutdownException):
        pass

    finally:
        if node is not None:
            # The ROS signal handler may have already invalidated the context.
            # Use process output for the final lifecycle message rather than
            # attempting another publication through /rosout.
            print(
                "[humanoid_floating_base_estimator] "
                "Shutting down humanoid floating-base estimator.",
                flush=True,
            )

            node.destroy_node()

        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
