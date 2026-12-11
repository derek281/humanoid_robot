# A decoded skill command candidate. Correlate requests by source and request_id.
string request_id
string source
string skill
bool requires_confirmation

# The requested object or destination name, when the skill takes one.
string object_name
string destination

# An object detection is identified within this camera frame and acquisition only.
bool has_detection
std_msgs/Header detection_header
uint32 detection_index
string detection_class
