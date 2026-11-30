# One observed face in a camera image (Bundle 2: geometry + confidence only).
# Carries no identity information.
#
# Pixel coordinates are continuous, in the ORIGINAL source image (origin at
# the top-left corner, x right, y down), clipped to
# [0, image_width] x [0, image_height] of the parent FaceDetectionArray.
# Normalized coordinates are pixel / image_width (x) or / image_height (y),
# clamped to [0.0, 1.0].

# Landmark indices into landmarks / landmarks_normalized (x, y pairs).
# "Left"/"right" are as seen in the image (image-left eye = subject's right
# eye), matching the ArcFace five-point alignment template.
uint8 LANDMARK_LEFT_EYE=0
uint8 LANDMARK_RIGHT_EYE=1
uint8 LANDMARK_NOSE=2
uint8 LANDMARK_LEFT_MOUTH=3
uint8 LANDMARK_RIGHT_MOUTH=4
uint8 NUM_LANDMARKS=5

# Detector confidence in [0, 1].
float32 confidence

# Bounding box [x1, y1, x2, y2], source-image pixels.
float32[4] bbox

# Bounding box [x1, y1, x2, y2], normalized to [0, 1].
float32[4] bbox_normalized

# Five landmarks flattened [x0, y0, x1, y1, ..., x4, y4], source-image pixels.
float32[10] landmarks

# Same five landmarks, normalized to [0, 1].
float32[10] landmarks_normalized
