# Read-only frozen calibration contract.

uint8 SCHEMA_VERSION=1

uint8 schema_version

string contract_version
string mode

uint32 command_joint_count
string[] command_joints
string[] state_only_joints
string[] workflow_steps

string ros_from_motor_equation
string zero_offset_equation
string motor_from_ros_equation

bool physical_output
bool ros_motor_output
bool can_output
bool jtc_output
bool encos_output

string unknown_value_policy
string verification_policy
string ankle_mapping_policy
