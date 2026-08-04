# Canonical committed fall states.
uint8 STATE_UNKNOWN=0
uint8 STATE_UPRIGHT=1
uint8 STATE_TILTING=2
uint8 STATE_FALLING=3
uint8 STATE_FALLEN=4
uint8 STATE_RECOVERING=5

# Dominant body-relative tilt or fall direction.
uint8 DIRECTION_UNKNOWN=0
uint8 DIRECTION_NONE=1
uint8 DIRECTION_FORWARD=2
uint8 DIRECTION_BACKWARD=3
uint8 DIRECTION_LEFT=4
uint8 DIRECTION_RIGHT=5

# Values intentionally match ContactState support-mode values.
uint8 SUPPORT_UNKNOWN=0
uint8 SUPPORT_LEFT=1
uint8 SUPPORT_RIGHT=2
uint8 SUPPORT_DOUBLE=3
uint8 SUPPORT_FLIGHT=4

std_msgs/Header header
uint32 sequence

builtin_interfaces/Time floating_base_stamp
builtin_interfaces/Time contact_stamp
float64 floating_base_age_sec
float64 contact_age_sec
float64 input_skew_sec

uint8 state
uint8 candidate_state
uint8 direction
float64 state_age_sec
float64 candidate_age_sec

float64 pelvis_roll_rad
float64 pelvis_pitch_rad
float64 pelvis_tilt_rad
float64 roll_rate_rad_s
float64 pitch_rate_rad_s
float64 tilt_rate_rad_s
float64 pelvis_height_m
float64 vertical_velocity_m_s

uint8 support_mode
bool left_contact
bool right_contact

bool floating_base_fresh
bool contact_fresh
bool inputs_synchronized
bool floating_base_valid
bool contact_valid
bool estimate_valid

string status_message
