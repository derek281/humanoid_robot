# Test script for YOLO offline package set.

print("Testing YOLO offline package set...")

# Test numpy import.
import numpy
print("numpy OK:", numpy.__version__)

# Test OpenCV import if available.
try:
    import cv2
    print("cv2 OK:", cv2.__version__)
except Exception as error:
    print("cv2 test skipped or failed:", error)

# Test Ultralytics import.
from ultralytics import YOLO
print("ultralytics YOLO import OK")

print("YOLO offline package set test passed.")
