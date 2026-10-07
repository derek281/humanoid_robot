# All faces detected in one camera frame.
#
# header is copied unchanged from the source sensor_msgs/Image, so stamp and
# frame_id identify the exact camera frame the detections belong to.
# A message with face_count == 0 means the frame was processed and no face
# passed the detector filters.

std_msgs/Header header

# Source image size in pixels (the frame the coordinates refer to).
uint32 image_width
uint32 image_height

# Always equal to faces.size().
uint32 face_count

# Sorted by descending confidence.
FaceDetection[] faces
