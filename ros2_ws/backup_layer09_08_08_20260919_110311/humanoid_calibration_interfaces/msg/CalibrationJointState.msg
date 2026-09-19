# Layer 09-08.08
# Frozen ROS calibration record for one command joint.
#
# Unknown numeric values MUST NOT be silently interpreted as zero.
# Every nullable numeric field therefore has an explicit *_valid flag.

uint8 SCHEMA_VERSION=1

string PHASE_NOT_STARTED=NOT_STARTED
string PHASE_MOTOR_MAPPING=MOTOR_MAPPING
string PHASE_DIRECTION=DIRECTION
string PHASE_ZERO=ZERO
string PHASE_MIN_LIMIT=MIN_LIMIT
string PHASE_MAX_LIMIT=MAX_LIMIT
string PHASE_VALIDATION=VALIDATION
string PHASE_READY_TO_VERIFY=READY_TO_VERIFY
string PHASE_VERIFIED=VERIFIED
string PHASE_ERROR=ERROR

uint8 schema_version
string contract_version

string joint_name
string phase

# STEP 01 — Motor mapping
string can_interface
int32 motor_id
bool motor_id_valid
bool motor_mapping_verified

# STEP 02 — Direction
float64 observed_delta_rad
bool observed_delta_valid
int8 direction_sign
bool direction_sign_valid
bool direction_verified

# STEP 03 — Mechanical zero
float64 raw_position_rad
bool raw_position_valid
float64 zero_offset_rad
bool zero_offset_valid
bool zero_verified

# STEP 04/05 — Limits
float64 mechanical_min_rad
bool mechanical_min_valid
float64 mechanical_max_rad
bool mechanical_max_valid

float64 operating_min_rad
bool operating_min_valid
float64 operating_max_rad
bool operating_max_valid

bool minimum_verified
bool maximum_verified

# STEP 06 — Validation
bool validation_passed
float64 validation_max_error_rad
bool validation_max_error_valid

# STEP 07 — Explicit verification
bool verified

# Empty when healthy.
string error
