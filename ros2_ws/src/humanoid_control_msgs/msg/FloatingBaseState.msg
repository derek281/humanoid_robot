# FloatingBaseState
#
# Canonical local floating-base state for the humanoid robot.
#
# This message represents:
#
#   1. base_footprint pose relative to odom,
#   2. pelvis_link pose relative to base_footprint,
#   3. pelvis motion relative to odom, expressed in pelvis_link,
#   4. estimator uncertainty, timing, support status and validity.
#
# The message is produced by Layer 03-03. It contains no actuator command
# and gives the publisher no authority to move the robot.
#
# Complete root-frame relationship:
#
#   T_odom_pelvis =
#       T_odom_base_footprint * T_base_footprint_pelvis
#
# Fixed frame semantics:
#
#   header.frame_id = "odom"
#
#   base_footprint_pose_in_odom:
#       pose of base_footprint relative to odom
#
#   pelvis_pose_in_base_footprint:
#       pose of pelvis_link relative to base_footprint
#
# Coordinate convention:
#
#   +x = forward
#   +y = left
#   +z = upward
#
# Units:
#
#   position            metres
#   orientation         normalized quaternion
#   linear velocity     metres/second
#   angular velocity    radians/second
#   timing fields       seconds
#
# All required numeric fields must be finite. Invalid or unavailable state
# is communicated through validity flags, mode, status code and covariance.
# NaN, infinity and zero-length quaternions are forbidden in accepted states.


###############################################################################
# ESTIMATOR MODE CONSTANTS
###############################################################################

# No estimator state has been established.
uint8 MODE_UNINITIALIZED=0

# Valid input is being collected, but initialization is incomplete.
uint8 MODE_INITIALIZING=1

# The estimator satisfies the complete active-mode state contract.
uint8 MODE_READY=2

# Useful partial or propagated state exists, but one or more important
# components have reduced validity or excessive uncertainty.
uint8 MODE_DEGRADED=3

# No state suitable for normal downstream operation is available.
uint8 MODE_INVALID=4

# Previous estimator history is being discarded and a new epoch initialized.
uint8 MODE_RESETTING=5

# MuJoCo ground truth is explicitly driving the interface for test purposes.
# This mode validates interfaces and TF structure, not the production estimator.
uint8 MODE_GROUND_TRUTH_BYPASS=6


###############################################################################
# SUPPORT MODE CONSTANTS
###############################################################################

# Support state has not yet been established.
uint8 SUPPORT_UNKNOWN=0

# No reliable stationary support contact is currently accepted.
uint8 SUPPORT_NONE=1

# Left foot is the accepted support.
uint8 SUPPORT_LEFT=2

# Right foot is the accepted support.
uint8 SUPPORT_RIGHT=3

# Both feet provide mutually consistent support constraints.
uint8 SUPPORT_DOUBLE=4

# Support is changing and anchor transfer is in progress.
uint8 SUPPORT_TRANSITION=5

# Contact observations and kinematic constraints disagree.
uint8 SUPPORT_INCONSISTENT=6


###############################################################################
# ACTIVE SUPPORT ANCHOR CONSTANTS
###############################################################################

# No stationary foot pose is currently used as an odom anchor.
uint8 ANCHOR_NONE=0

# The left-foot pose is used as a stationary odom anchor.
uint8 ANCHOR_LEFT=1

# The right-foot pose is used as a stationary odom anchor.
uint8 ANCHOR_RIGHT=2

# Both foot anchors are active and mutually consistent.
uint8 ANCHOR_BOTH=3


###############################################################################
# PRIMARY STATUS CODE CONSTANTS
###############################################################################

# Normal ready operation.
uint16 STATUS_OK=0

# A required source has not yet produced an acceptable sample.
uint16 STATUS_WAITING_FOR_INPUT=1

# Estimator state initialization is in progress.
uint16 STATUS_INITIALIZING_STATE=2

# Timestamp, source age, source skew, propagation interval or epoch failed.
uint16 STATUS_TIMING_INVALID=3

# The required synchronized joint-state contract failed.
uint16 STATUS_JOINT_STATE_INVALID=4

# The required pelvis-IMU contract failed.
uint16 STATUS_IMU_INVALID=5

# No accepted support or external observation currently constrains translation.
uint16 STATUS_NO_TRANSLATION_AIDING=6

# A contact observation was rejected by freshness, slip or residual checks.
uint16 STATUS_CONTACT_REJECTED=7

# State covariance exceeded a configured validity threshold.
uint16 STATUS_COVARIANCE_LIMIT=8

# Published root transforms could not reconstruct the complete pelvis pose.
uint16 STATUS_RECONSTRUCTION_FAILED=9

# A backward ROS-time jump or explicit reset started a new estimator epoch.
uint16 STATUS_TIME_RESET=10

# Explicit MuJoCo ground-truth interface bypass is active.
uint16 STATUS_GROUND_TRUTH_BYPASS=11

# An internal model, numerical or unexpected software failure occurred.
uint16 STATUS_INTERNAL_ERROR=12


###############################################################################
# STATE IDENTITY
###############################################################################

# Physical ROS time represented by this complete estimator state.
#
# frame_id must be exactly "odom".
std_msgs/Header header

# Monotonically increasing accepted-state number within one epoch.
#
# Rejected callbacks must not increment this number.
uint64 sequence

# Identifies one continuous estimator history.
#
# Incremented after a backward ROS-time jump or another full estimator reset.
uint32 epoch


###############################################################################
# ROOT POSES
###############################################################################

# Pose of base_footprint relative to odom.
#
# Translation:
#   x = local horizontal position
#   y = local horizontal position
#   z = accepted local support-plane height
#
# Orientation:
#   yaw   = local robot heading
#   roll  = zero by frame definition
#   pitch = zero by frame definition
#
# This field is the direct canonical source for:
#
#   /odom.pose
#   odom -> base_footprint
#
# Covariance order:
#
#   [x, y, z, rotation about X, rotation about Y, rotation about Z]
geometry_msgs/PoseWithCovariance base_footprint_pose_in_odom

# Pose of pelvis_link relative to base_footprint.
#
# This pose normally contains:
#
#   pelvis height above the support plane
#   pelvis roll
#   pelvis pitch
#   the exact residual transform produced by root decomposition
#
# This field is the direct canonical source for:
#
#   base_footprint -> pelvis_link
#
# The complete pelvis pose in odom must be reconstructed by composing this
# pose with base_footprint_pose_in_odom.
geometry_msgs/PoseWithCovariance pelvis_pose_in_base_footprint


###############################################################################
# FLOATING-BASE VELOCITY
###############################################################################

# Motion of pelvis_link relative to odom, expressed in pelvis_link.
#
# linear:
#   x = pelvis-forward velocity
#   y = pelvis-left velocity
#   z = pelvis-upward velocity
#
# angular:
#   x = angular velocity around pelvis +x
#   y = angular velocity around pelvis +y
#   z = angular velocity around pelvis +z
#
# This is not automatically identical to /odom.twist because pelvis_link and
# base_footprint are different reference points and use different orientations.
#
# Covariance order:
#
#   [vx, vy, vz, wx, wy, wz]
geometry_msgs/TwistWithCovariance pelvis_twist_in_pelvis


###############################################################################
# SOURCE TIMESTAMPS
###############################################################################

# Timestamp of the accepted joint state used for kinematics.
builtin_interfaces/Time joint_state_stamp

# Timestamp of the accepted pelvis IMU measurement.
builtin_interfaces/Time imu_stamp

# Timestamp of the accepted contact observation.
#
# Ignore this field when contact_state_present is false.
builtin_interfaces/Time contact_state_stamp

# Timestamp of the accepted visual, LiDAR or other external odometry
# observation.
#
# Ignore this field when external_odom_present is false.
builtin_interfaces/Time external_odom_stamp

# True when a contact-state source is represented by this estimator state.
bool contact_state_present

# True when an external-odometry source is represented by this estimator state.
bool external_odom_present


###############################################################################
# SOURCE AGE AND SYNCHRONIZATION
###############################################################################

# State time minus accepted joint-state source time.
float64 joint_state_age_sec

# State time minus accepted IMU source time.
float64 imu_age_sec

# State time minus accepted contact-state source time.
#
# Ignore when contact_state_present is false.
float64 contact_state_age_sec

# State time minus accepted external-odometry source time.
#
# Ignore when external_odom_present is false.
float64 external_odom_age_sec

# Absolute difference between accepted joint-state and IMU timestamps.
float64 joint_imu_skew_sec

# Duration for which the current state has been propagated beyond its
# principal direct observation time.
float64 propagation_age_sec

# Duration since the last accepted correction of floating-base translation.
#
# A correction can come from a stationary support anchor, external odometry
# or another explicitly approved translation observation.
float64 translation_correction_age_sec


###############################################################################
# SUPPORT AND OBSERVATION STATE
###############################################################################

# One of the SUPPORT_* constants defined above.
uint8 support_mode

# One of the ANCHOR_* constants defined above.
uint8 active_support_anchor

# Contact-estimator confidence in the range [0.0, 1.0].
#
# Confidence does not itself mean that the foot has been accepted as a
# stationary support anchor.
float32 left_contact_confidence
float32 right_contact_confidence

# True when at least one accepted support observation is actively correcting
# the floating-base state.
bool support_constraint_active

# True when estimator residuals indicate possible motion of a contacting foot
# relative to the environment.
bool slip_suspected

# True when an accepted external motion observation is actively correcting
# the estimator.
bool external_aiding_active


###############################################################################
# COMPONENT-LEVEL VALIDITY
###############################################################################

# Full pelvis orientation is usable under the estimator contract.
bool orientation_valid

# Planar heading is usable under the heading-specific uncertainty contract.
#
# This is separate from orientation_valid because roll and pitch can remain
# gravity constrained while yaw becomes uncertain or geometrically degenerate.
bool heading_valid

# Pelvis angular velocity is usable.
bool angular_velocity_valid

# Pelvis linear velocity is usable.
bool linear_velocity_valid

# Local root position in odom is usable.
#
# This does not mean that global map localization is available.
bool position_valid

# Pelvis height relative to the accepted support plane is usable.
bool height_valid

# At least one accepted support constraint is usable by the estimator.
bool support_valid

# Timestamp, age, skew, propagation interval and epoch satisfy the contract.
bool timing_valid

# All state components required by the active estimator mode are valid.
bool complete_state_valid


###############################################################################
# OVERALL ESTIMATOR STATUS
###############################################################################

# One of the MODE_* constants defined above.
uint8 estimator_mode

# One of the STATUS_* constants defined above.
uint16 status_code

# Concise deterministic description of the current primary state.
#
# Examples:
#
#   "state ready"
#   "waiting for first valid pelvis IMU"
#   "left support rejected: stationary residual exceeded limit"
#   "backward ROS-time jump created a new estimator epoch"
#
# The bounded string avoids unrestricted allocation on a high-rate state topic.
string<=160 status_reason
