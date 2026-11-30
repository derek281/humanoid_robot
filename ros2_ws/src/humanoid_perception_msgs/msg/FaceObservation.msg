# One face observed in one camera frame: geometry + tracking + GATED identity.
#
# Privacy: this message never carries embeddings or biometric templates.
# person_id / display_name are non-empty ONLY when identity_use_allowed is
# true (readiness READY, integrity OK, temporally stable KNOWN identity).
#
# Coordinates follow FaceDetection.msg: continuous source-image pixels;
# normalized = x / image_width, y / image_height, clamped to [0.0, 1.0].
# Landmark order: left eye, right eye, nose, left mouth, right mouth
# ("left" = image-left).
#
# Observation/context only: nothing in this message may authorize motion.

# recognition_state: per-frame decision of the latest recognition on this track
string RECOGNITION_KNOWN="KNOWN"
string RECOGNITION_UNKNOWN="UNKNOWN"
string RECOGNITION_NOT_EVALUATED="NOT_EVALUATED"

# stable_identity_state: temporally stabilized identity of the track
string IDENTITY_UNRESOLVED="UNRESOLVED"
string IDENTITY_CANDIDATE="CANDIDATE"
string IDENTITY_STABLE_KNOWN="STABLE_KNOWN"
string IDENTITY_STABLE_UNKNOWN="STABLE_UNKNOWN"
string IDENTITY_CONFLICT="CONFLICT"

# integrity_state
string INTEGRITY_OK="OK"
string INTEGRITY_NOT_STABLE="NOT_STABLE"
string INTEGRITY_TRACK_CONFLICT="TRACK_CONFLICT"
string INTEGRITY_REVOKED="REVOKED"
string INTEGRITY_DUPLICATE_IDENTITY="DUPLICATE_IDENTITY"
string INTEGRITY_IDENTITY_BLOCKED="IDENTITY_BLOCKED"

# Tracking (track_id is a per-process handle, NOT a person identity).
uint32 track_id
# NEW or ACTIVE (only faces visible in this frame are published).
string track_state
builtin_interfaces/Time first_seen
uint32 age_frames

# Geometry (Bundle 2 detector output for this frame).
float32 detection_confidence
float32[4] bbox
float32[4] bbox_normalized
float32[10] landmarks
float32[10] landmarks_normalized

# Latest per-frame recognition on this track.
string recognition_state
# KNOWN, UNKNOWN_BELOW_THRESHOLD, UNKNOWN_LOW_MARGIN, UNKNOWN_DATABASE_EMPTY,
# UNKNOWN_NO_VALID_EMBEDDINGS, MODEL_MISMATCH, DATABASE_UNAVAILABLE,
# INVALID_QUERY_EMBEDDING, QUALITY:<reasons>, PENDING, IDENTITY_BLOCKED
string recognition_reason
# Cosine similarity of the best gallery match (NaN when not evaluated).
float32 recognition_similarity
# True when recognition ran on this exact frame.
bool recognition_updated
# Heuristic sample quality in [0, 1] (not a calibrated biometric measure).
float32 quality_score

# Temporal stabilization + integrity.
string stable_identity_state
float32 identity_vote_ratio
string integrity_state

# Gated identity.
bool identity_use_allowed
string person_id
string display_name
