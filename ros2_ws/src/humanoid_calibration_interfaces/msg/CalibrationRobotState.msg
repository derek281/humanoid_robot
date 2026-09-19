# Aggregate calibration state.
# calibration_complete may become true ONLY when all 23 command joints
# are explicitly verified.

uint8 SCHEMA_VERSION=1

uint8 schema_version
string contract_version

uint32 command_joint_count
uint32 verified_joint_count

bool calibration_complete

humanoid_calibration_interfaces/CalibrationJointState[] joints
