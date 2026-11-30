# All faces observed in one camera frame (zero, one or many).
#
# header is copied unchanged from the source sensor_msgs/Image (through the
# detector), so every observation is attributable to the exact camera frame.

std_msgs/Header header

uint32 image_width
uint32 image_height

# Readiness at the time this frame was processed (see FaceReadiness.msg).
string readiness_state
bool identity_use_allowed
int64 database_revision

# Always equal to faces.size().
uint32 face_count
FaceObservation[] faces
