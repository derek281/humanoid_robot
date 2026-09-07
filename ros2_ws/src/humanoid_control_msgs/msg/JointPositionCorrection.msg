# Layer 05-06 bounded joint-position correction.
#
# This message is NOT an actuator command.
# It is an additive correction applied to a separately owned
# nominal 23-joint position reference:
#
#   q_final = q_nominal + position_delta
#
# The joint_names array must contain the canonical 23 commandable
# joints in JointTrajectoryController order.
#
# Wrist-yaw state-only joints are forbidden.

std_msgs/Header header

uint32 sequence

string[] joint_names

# Additive joint-position correction in radians.
float64[] position_delta

# True only when the correction is current, authorized, finite,
# and safe for consumption by the position-reference coordinator.
bool valid

# Human-readable producer identity.
string source

# Diagnostic explanation of the current validity state.
string status_message
