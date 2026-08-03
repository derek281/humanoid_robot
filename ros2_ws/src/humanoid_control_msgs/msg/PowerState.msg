uint8 HEALTH_UNKNOWN=0
uint8 HEALTH_NORMAL=1
uint8 HEALTH_WARNING=2
uint8 HEALTH_CRITICAL=3
uint8 HEALTH_STALE=4
uint8 HEALTH_INVALID=5
uint8 HEALTH_BMS_FAULT=6

builtin_interfaces/Time source_stamp
uint64 sequence
float32 source_age_sec

float32 voltage_v
float32 current_a
float32 electrical_power_w
float32 percentage
float32 temperature_c

uint8 power_supply_status
uint8 power_supply_health
bool present

bool input_fresh
bool voltage_valid
bool current_valid
bool percentage_valid
bool temperature_valid
bool state_valid

uint8 health_state
string status_message
