# Readiness of the face identity layer (fail-closed).
#
#   READY      identity_use_allowed = true
#   NOT_READY  starting up or no fresh detector input       -> false
#   DEGRADED   duplicate identity conflict / incompatible
#              enrolled embeddings                           -> false
#   BLOCKED    model missing / hash mismatch, database
#              unavailable / schema unsupported / integrity
#              failure                                       -> false
#
# Readiness only gates named identity exposure. It is NOT a robot safety or
# motion authorization signal.

string STATE_READY="READY"
string STATE_NOT_READY="NOT_READY"
string STATE_DEGRADED="DEGRADED"
string STATE_BLOCKED="BLOCKED"

# stamp = time of evaluation.
std_msgs/Header header

string state
bool identity_use_allowed

bool model_ok
bool model_match_ok
bool database_ok
bool schema_ok
bool integrity_ok
bool conflict_detected

uint32 active_track_count
uint32 known_track_count

int64 database_revision
uint32 enabled_person_count
uint32 compatible_embedding_count
uint32 incompatible_embedding_count
string model_id
# Recognition thresholds are provisional until FAR/FRR calibration.
bool thresholds_calibrated

string reason
