"""Estimate spatial relationships from stamped 3D detections in a level robot frame."""

from collections import deque
from itertools import combinations
import json
import math

import numpy as np
import rclpy
from rclpy.node import Node
from rclpy.time import Time
from std_msgs.msg import String
from tf2_ros import Buffer, TransformException, TransformListener

from .depth_pose_estimation_node import stamp_ns
from .table_plane_detection_node import transform_points


def message_stamp_ns(stamp):
    timestamp = stamp_ns(stamp["sec"], stamp["nanosec"])
    if timestamp <= 0:
        raise ValueError("Expected a positive acquisition timestamp")
    return timestamp


def pair_relations(objects, deadband, near_distance):
    relationships = []
    for subject, other in combinations(objects, 2):
        delta = subject["position_m"] - other["position_m"]
        distance = math.hypot(*delta)
        if not math.isfinite(distance):
            continue
        predicates = []
        for amount, positive, negative in zip(
            delta,
            ("in_front_of", "left_of", "above"),
            ("behind", "right_of", "below"),
        ):
            if abs(amount) > deadband:
                predicates.append(positive if amount > 0 else negative)
        if distance <= near_distance:
            predicates.append("near")
        relationships.append({
            "subject_index": subject["index"],
            "object_index": other["index"],
            "predicates": predicates,
            "distance_m": distance,
        })
    return relationships


def plane_relations(objects, planes, tolerance):
    relationships = []
    for label in ("floor", "table"):
        plane = planes.get(label)
        if not isinstance(plane, dict):
            continue
        try:
            normal = np.asarray(plane["normal"], dtype=float)
            offset = float(plane["offset_m"])
        except (KeyError, TypeError, ValueError):
            continue
        if normal.shape != (3,) or not np.isfinite(normal).all() or not math.isfinite(offset):
            continue
        length = np.linalg.norm(normal)
        if not math.isfinite(length) or length == 0 or normal[2] / length < math.cos(math.radians(15)):
            continue
        for observation in objects:
            distance = float((normal @ observation["position_m"] + offset) / length)
            if not math.isfinite(distance):
                continue
            if abs(distance) <= tolerance:
                predicate = "near_plane"
            else:
                predicate = "above_plane" if distance > 0 else "below_plane"
            relationships.append({
                "object_index": observation["index"],
                "plane": label,
                "predicate": predicate,
                "signed_distance_m": distance,
            })
    return relationships


class ObjectRelationNode(Node):
    def __init__(self):
        super().__init__("object_relation_node")
        objects = self.declare_parameter("objects_topic", "/perception/objects_3d").value
        planes = self.declare_parameter("planes_topic", "/perception/support_planes").value
        output = self.declare_parameter("output_topic", "/perception/object_relations").value
        self.frame = self.declare_parameter("relation_frame", "base_footprint").value
        self.deadband = self.declare_parameter("axis_deadband_m", 0.05).value
        self.near_distance = self.declare_parameter("near_distance_m", 0.35).value
        self.plane_tolerance = self.declare_parameter("plane_tolerance_m", 0.05).value
        plane_age = self.declare_parameter("max_plane_age_sec", 0.75).value
        if not self.frame or not all(math.isfinite(value) and value > 0 for value in (
            self.deadband, self.near_distance, self.plane_tolerance, plane_age,
        )):
            raise ValueError("Expected a relationship frame and positive finite thresholds")
        self.max_plane_age_ns = round(plane_age * 10**9)
        self.planes = deque(maxlen=16)
        self.tf_buffer = Buffer()
        self.tf_listener = TransformListener(self.tf_buffer, self)
        self.publisher = self.create_publisher(String, output, 10)
        self.create_subscription(String, objects, self.on_objects, 10)
        self.create_subscription(String, planes, self.on_planes, 10)

    def on_planes(self, message):
        try:
            planes = json.loads(message.data)
            timestamp = message_stamp_ns(planes["stamp"])
            if planes["frame_id"] == self.frame:
                # Keep errors too, so a newer failed plane estimate supersedes an older one.
                self.planes.append((timestamp, planes))
        except (KeyError, TypeError, ValueError) as error:
            self.get_logger().warning(f"Invalid support-plane message: {error}")

    def on_objects(self, message):
        try:
            detection = json.loads(message.data)
            stamp = detection["stamp"]
            message_stamp_ns(stamp)
            timestamp = message_stamp_ns(detection.get("depth_stamp") or stamp)
        except (KeyError, TypeError, ValueError) as error:
            self.get_logger().warning(f"Invalid 3D detection message: {error}")
            return
        result = {
            "stamp": stamp,
            "frame_id": self.frame,
            "source_frame_id": detection.get("frame_id"),
            "objects": [],
            "relationships": [],
            "support_plane_stamp": None,
            "plane_relationships": [],
        }
        try:
            if detection.get("error"):
                raise ValueError(f"3D detection unavailable: {detection['error']}")
            self.add_relations(detection, timestamp, result)
        except (KeyError, TypeError, ValueError, TransformException) as error:
            result["error"] = str(error)
        self.publisher.publish(String(data=json.dumps(result, allow_nan=False)))

    def add_relations(self, detection, timestamp, result):
        source_frame = detection["frame_id"]
        if not isinstance(source_frame, str) or not source_frame:
            raise ValueError("3D detections need a source frame")
        if not isinstance(detection["detections"], list):
            raise ValueError("detections must be a list")
        objects = []
        for index, observation in enumerate(detection["detections"]):
            try:
                position = np.array(
                    [float(observation["position_m"][axis]) for axis in ("x", "y", "z")],
                )
            except (KeyError, TypeError, ValueError):
                continue
            if np.isfinite(position).all():
                objects.append({
                    "index": observation.get("detection_index", index),
                    "class_name": observation.get("class_name"), "position_m": position,
                })
        if not objects:
            return
        if source_frame != self.frame:
            transform = self.tf_buffer.lookup_transform(
                self.frame, source_frame, Time(nanoseconds=timestamp),
            )
            positions = transform_points(np.array([item["position_m"] for item in objects]), transform.transform)
            if not np.isfinite(positions).all():
                raise ValueError("Transformed object positions are not finite")
            for item, position in zip(objects, positions):
                item["position_m"] = position
        result["relationships"] = pair_relations(objects, self.deadband, self.near_distance)
        matching = [
            (time_ns, planes) for time_ns, planes in self.planes
            if 0 <= timestamp - time_ns <= self.max_plane_age_ns
        ]
        if matching:
            _, planes = max(matching, key=lambda entry: entry[0])
            if not planes.get("error"):
                result["support_plane_stamp"] = planes["stamp"]
                result["plane_relationships"] = plane_relations(objects, planes, self.plane_tolerance)
        for item in objects:
            item["position_m"] = dict(zip(("x", "y", "z"), item["position_m"].tolist()))
        result["objects"] = objects


def main(args=None):
    rclpy.init(args=args)
    node = ObjectRelationNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.try_shutdown()
