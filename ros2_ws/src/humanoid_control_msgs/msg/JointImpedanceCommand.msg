# Hardware-independent ASIMOV joint impedance command.
#
# Command law:
#
#   tau =
#       kp * (desired_position - measured_position)
#     + kd * (desired_velocity - measured_velocity)
#     + feedforward_torque
#
# joint_names identify every array element.
#
# Receivers shall reorder values by joint name rather than assuming that
# message array order equals an internal actuator-vector order.

std_msgs/Header header

# Monotonically increasing command sequence supplied by the command source.
uint32 sequence

# Commanded joints.
string[] joint_names

# Desired joint position [rad].
float64[] desired_position

# Desired joint velocity [rad/s].
float64[] desired_velocity

# Feed-forward joint torque [N*m].
float64[] feedforward_torque

# Joint stiffness [N*m/rad].
float64[] kp

# Joint damping [N*m*s/rad].
float64[] kd

# Per-joint command enable.
# Disabled joints produce zero impedance effort.
bool[] enabled
