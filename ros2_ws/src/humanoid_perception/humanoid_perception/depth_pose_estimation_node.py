"""Estimate visible object positions from 2D detections and aligned RGB-D data."""

from collections import deque
import json
import math

import cv2
import numpy as np
import rclpy
from cv_bridge import CvBridge, CvBridgeError
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import CameraInfo, Image
from std_msgs.msg import String


def stamp_ns(sec, nanosec):
    if not isinstance(sec, int) or not isinstance(nanosec, int) or not 0 <= nanosec < 10**9:
        raise ValueError("Invalid image timestamp")
    return sec * 10**9 + nanosec


def camera_model(info):
    matrix = np.asarray(info.k, dtype=np.float64).reshape(3, 3)
    distortion = np.asarray(info.d, dtype=np.float64)
    if (
        not np.isfinite(matrix).all() or not np.isfinite(distortion).all()
        or matrix[0, 0] <= 0 or matrix[1, 1] <= 0 or matrix[2, 2] != 1
    ):
        raise ValueError("Invalid color camera intrinsics")
    return matrix, distortion


def estimate_position(depth, scale, bbox, info, matrix, distortion):
    """Deproject robust central-box depth in the color optical frame."""
    height, width = depth.shape
    x1, y1, x2, y2 = (float(bbox[key]) for key in ("x1", "y1", "x2", "y2"))
    if not all(map(math.isfinite, (x1, y1, x2, y2))) or x2 <= x1 or y2 <= y1:
        raise ValueError("Invalid detection bounding box")
    x1, x2 = np.clip((x1, x2), 0, width)
    y1, y2 = np.clip((y1, y2), 0, height)
    if x2 <= x1 or y2 <= y1:
        raise ValueError("Detection box lies outside the depth image")

    u, v = (x1 + x2) / 2, (y1 + y2) / 2
    dx, dy = (x2 - x1) / 4, (y2 - y1) / 4
    roi = depth[math.floor(v - dy):math.ceil(v + dy), math.floor(u - dx):math.ceil(u + dx)]
    valid = roi[np.isfinite(roi) & (roi > 0)]
    if valid.size < 3:
        raise ValueError("Too few valid depth samples in the detection")
    z = float(np.median(valid)) * scale

    if np.any(distortion):
        pixel = np.array([[[u, v]]], dtype=np.float64)
        if info.distortion_model == "equidistant":
            x, y = cv2.fisheye.undistortPoints(pixel, matrix, distortion).reshape(2)
        elif info.distortion_model in ("plumb_bob", "rational_polynomial"):
            x, y = cv2.undistortPoints(pixel, matrix, distortion).reshape(2)
        else:
            raise ValueError(f"Unsupported color distortion model: {info.distortion_model}")
    else:
        x = (u - matrix[0, 2]) / matrix[0, 0]
        y = (v - matrix[1, 2]) / matrix[1, 1]
    if not all(map(math.isfinite, (x * z, y * z, z))):
        raise ValueError("Could not deproject a finite position")
    return {"x": float(x * z), "y": float(y * z), "z": z}, int(valid.size)


class DepthPoseEstimationNode(Node):
    def __init__(self):
        super().__init__("depth_pose_estimation_node")
        objects = self.declare_parameter("objects_topic", "/perception/objects").value
        depth = self.declare_parameter("depth_topic", "/camera/aligned_depth_to_color/image_raw").value
        info = self.declare_parameter("camera_info_topic", "/camera/color/camera_info").value
        output = self.declare_parameter("output_topic", "/perception/objects_3d").value
        tolerance = self.declare_parameter("sync_tolerance_sec", 0.05).value
        if not math.isfinite(tolerance) or tolerance < 0:
            raise ValueError("sync_tolerance_sec must be finite and nonnegative")
        self.tolerance_ns = round(tolerance * 10**9)
        self.bridge = CvBridge()
        # Keep depth history so delayed inference can match by acquisition time.
        self.depth_frames = deque(maxlen=60)
        self.pending = deque(maxlen=10)
        self.info = None
        self.publisher = self.create_publisher(String, output, 10)
        self.create_subscription(Image, depth, self.on_depth, qos_profile_sensor_data)
        self.create_subscription(CameraInfo, info, self.on_info, qos_profile_sensor_data)
        self.create_subscription(String, objects, self.on_objects, 10)

    def on_depth(self, message):
        timestamp = stamp_ns(message.header.stamp.sec, message.header.stamp.nanosec)
        self.depth_frames.append((timestamp, message))
        self.process_pending()

    def on_info(self, message):
        self.info = message
        self.process_pending()

    def on_objects(self, message):
        try:
            payload = json.loads(message.data)
            stamp = payload["stamp"]
            timestamp = stamp_ns(stamp["sec"], stamp["nanosec"])
            if not isinstance(payload["detections"], list):
                raise ValueError("detections must be a list")
        except (KeyError, TypeError, ValueError) as error:
            self.get_logger().warning(f"Invalid object detection message: {error}")
            return
        if len(self.pending) == self.pending.maxlen:
            _, expired = self.pending.popleft()
            self.publish(expired, None, [], "No synchronized RGB-D data before queue expiry")
        self.pending.append((timestamp, payload))
        self.process_pending()

    def process_pending(self):
        if self.info is None or not self.depth_frames:
            return
        newest = max(timestamp for timestamp, _ in self.depth_frames)
        for _ in range(len(self.pending)):
            timestamp, payload = self.pending.popleft()
            if newest < timestamp:
                self.pending.append((timestamp, payload))
                continue
            matched, depth = min(self.depth_frames, key=lambda item: abs(item[0] - timestamp))
            if abs(matched - timestamp) > self.tolerance_ns:
                self.publish(payload, None, [], "No aligned depth frame within sync tolerance")
                continue
            self.process_frame(payload, depth)

    def process_frame(self, payload, depth):
        info = self.info
        frame = payload.get("frame_id")
        size = (info.width, info.height)
        if (
            not frame or frame != info.header.frame_id or frame != depth.header.frame_id
            or size != (depth.width, depth.height)
            or size != (payload.get("image_width"), payload.get("image_height"))
        ):
            self.publish(payload, depth.header.stamp, [], "RGB, aligned depth, and camera info must share frame and size")
            return
        try:
            if depth.encoding not in ("16UC1", "32FC1"):
                raise ValueError(f"Unsupported depth encoding: {depth.encoding}")
            pixels = self.bridge.imgmsg_to_cv2(depth, desired_encoding="passthrough")
            if pixels.shape != (info.height, info.width):
                raise ValueError("Invalid aligned depth image dimensions")
            matrix, distortion = camera_model(info)
        except (CvBridgeError, ValueError) as error:
            self.publish(payload, depth.header.stamp, [], str(error))
            return

        scale = 0.001 if depth.encoding == "16UC1" else 1.0
        estimates = []
        for index, detection in enumerate(payload["detections"]):
            if not isinstance(detection, dict):
                continue
            estimate = {
                **detection, "detection_index": index, "position_m": None, "orientation_valid": False,
            }
            try:
                estimate["position_m"], estimate["depth_sample_count"] = estimate_position(
                    pixels, scale, detection["bbox_xyxy"], info, matrix, distortion,
                )
            except (KeyError, TypeError, ValueError, cv2.error) as error:
                estimate["reason"] = str(error)
            estimates.append(estimate)
        self.publish(payload, depth.header.stamp, estimates)

    def publish(self, payload, depth_stamp, estimates, error=None):
        result = {
            "stamp": payload["stamp"],
            "frame_id": payload.get("frame_id"),
            "depth_stamp": None if depth_stamp is None else {
                "sec": depth_stamp.sec, "nanosec": depth_stamp.nanosec,
            },
            "detections": estimates,
        }
        if error:
            result["error"] = error
        self.publisher.publish(String(data=json.dumps(result)))


def main(args=None):
    rclpy.init(args=args)
    node = DepthPoseEstimationNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.try_shutdown()
