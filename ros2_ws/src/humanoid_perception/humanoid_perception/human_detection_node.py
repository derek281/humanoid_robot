"""Track anonymous person boxes from the Chapter 06-01 object detector."""

import json
import math

import numpy as np
import rclpy
from rclpy.node import Node
from std_msgs.msg import String

from .depth_pose_estimation_node import stamp_ns
from .face_tracker import FaceTracker, TrackedDetection, TrackerConfig


def person_boxes(detections, width, height):
    people = []
    for index, detection in enumerate(detections):
        if not isinstance(detection, dict) or detection.get("class_name") != "person":
            continue
        try:
            box = np.array([float(detection["bbox_xyxy"][key]) for key in ("x1", "y1", "x2", "y2")])
            confidence = float(detection["confidence"])
        except (KeyError, TypeError, ValueError):
            continue
        if not np.isfinite(box).all() or not 0 <= confidence <= 1:
            continue
        box = np.clip(box, 0, [width, height, width, height])
        if box[2] > box[0] and box[3] > box[1]:
            people.append((index, TrackedDetection(box, np.empty((0, 2)), confidence)))
    return people


def serialize_track(track, detection_index):
    return {
        "detection_index": detection_index,
        "track_id": track.track_id,
        "state": track.state,
        "visible": track.visible,
        "confidence": track.confidence,
        "bbox_xyxy": dict(zip(("x1", "y1", "x2", "y2"), track.bbox.tolist())),
        "hits": track.hits,
        "missed_frames": track.missed_frames,
    }


class HumanDetectionNode(Node):
    def __init__(self):
        super().__init__("human_detection_node")
        source = self.declare_parameter("objects_topic", "/perception/objects").value
        output = self.declare_parameter("people_topic", "/perception/people").value
        missed = self.declare_parameter("max_missed_frames", 5).value
        gap = self.declare_parameter("max_frame_gap_sec", 1.5).value
        if not math.isfinite(gap) or gap <= 0:
            raise ValueError("max_frame_gap_sec must be positive and finite")
        self.max_gap_ns = round(gap * 10**9)
        # The existing tracker associates boxes by overlap, size and center
        # distance. Landmarks and identity recognition are separate concerns.
        self.tracker = FaceTracker(TrackerConfig(max_missed_frames=missed))
        self.last_timestamp = None
        self.image_stream = None
        self.publisher = self.create_publisher(String, output, 10)
        self.create_subscription(String, source, self.on_detections, 10)

    def on_detections(self, message):
        try:
            payload = json.loads(message.data)
            stamp = payload["stamp"]
            timestamp = stamp_ns(stamp["sec"], stamp["nanosec"])
            frame = payload["frame_id"]
            width, height = payload["image_width"], payload["image_height"]
            if (
                timestamp <= 0 or not isinstance(frame, str) or not frame
                or not isinstance(width, int) or not isinstance(height, int)
                or min(width, height) <= 0 or not isinstance(payload["detections"], list)
            ):
                raise ValueError("Expected stamped detections with a frame ID and positive image size")
        except (KeyError, TypeError, ValueError) as error:
            self.get_logger().warning(f"Invalid object detections: {error}")
            return

        stream = (frame, width, height)
        if stream == self.image_stream and timestamp <= self.last_timestamp:
            return
        expired = []
        if stream != self.image_stream or timestamp - self.last_timestamp > self.max_gap_ns:
            expired.extend(track.track_id for track in self.tracker.clear())
        self.image_stream, self.last_timestamp = stream, timestamp

        people = person_boxes(payload["detections"], width, height)
        update = self.tracker.update([box for _, box in people], timestamp / 10**9)
        expired.extend(track.track_id for track in update.expired)
        self.publisher.publish(String(data=json.dumps({
            "stamp": stamp,
            "frame_id": frame,
            "image_width": width,
            "image_height": height,
            "people": [serialize_track(track, people[index][0]) for track, index in update.visible],
            "lost_track_ids": [track.track_id for track in update.lost],
            "expired_track_ids": expired,
        }, allow_nan=False)))


def main(args=None):
    rclpy.init(args=args)
    node = HumanDetectionNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.try_shutdown()
