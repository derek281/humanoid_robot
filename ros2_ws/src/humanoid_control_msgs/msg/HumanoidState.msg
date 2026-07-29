# A synchronized high-level ASIMO v1 raw-state snapshot.
#
# The aggregator may publish either:
# - a fully valid synchronized snapshot; or
# - an explicitly invalid snapshot with the validity flags set false.
#
# The fixed joint arrays always use the canonical ASIMO v1 25-joint order.
# Unavailable or invalid numeric entries are represented by NaN.
#
# header.stamp is the later of joint_stamp and imu_stamp.
# header.frame_id is always "pelvis_link".
#
# Foot F/T, wrench, force-z, CoP, and simulator contact truth are
# intentionally excluded from this message and its mandatory computation.

std_msgs/Header header

# Monotonically increasing aggregator output sequence.
# Incremented once for every published snapshot, including invalid snapshots.
uint64 sequence

# Original source timestamps copied without modification.
builtin_interfaces/Time joint_stamp
builtin_interfaces/Time imu_stamp

# Timing quality evaluated at the aggregation publication time.
# Ages are nonnegative seconds.
# source_skew_sec is abs(joint_stamp - imu_stamp).
float64 joint_age_sec
float64 imu_age_sec
float64 source_skew_sec

# Exact canonical ASIMO v1 logical-joint order.
# This array always contains exactly 25 joint names.
string[25] joint_names

# Joint positions are in radians and velocities are in radians per second.
# Invalid or unavailable entries are NaN rather than misleading zeros.
float64[25] position
float64[25] velocity

# Joint effort is expressed in N*m when supplied by the state backend.
# effort_valid is true only when all 25 entries are available and finite.
# When effort_valid is false, unavailable entries are NaN.
float64[25] effort
bool effort_valid

# Pelvis IMU values expressed in the pelvis_link frame.
# Orientation is a finite normalized quaternion when imu_valid is true.
# Angular velocity is in rad/s and linear acceleration is in m/s^2.
geometry_msgs/Quaternion pelvis_orientation
geometry_msgs/Vector3 pelvis_angular_velocity
geometry_msgs/Vector3 pelvis_linear_acceleration

# True when all 25 canonical joint records are complete and finite.
bool joint_state_valid

# True when the pelvis IMU frame, timestamp, quaternion, and vectors are valid.
bool imu_valid

# True only when both sources are valid, fresh, and within the skew limit.
bool synchronized
