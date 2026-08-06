# Accepted Layer 03-01/03-02 synchronized state interface snapshot.

std_msgs/Header header
builtin_interfaces/Time joint_stamp
builtin_interfaces/Time imu_stamp
uint64 sequence

float64 joint_age_sec
float64 imu_age_sec
float64 source_skew_sec

string[] joint_names
float64[] position
float64[] velocity
float64[] effort
bool effort_valid

geometry_msgs/Quaternion pelvis_orientation
geometry_msgs/Vector3 pelvis_angular_velocity
geometry_msgs/Vector3 pelvis_linear_acceleration

bool joint_state_valid
bool imu_valid
bool synchronized
