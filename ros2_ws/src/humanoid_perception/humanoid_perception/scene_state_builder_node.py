"""Assemble timestamped object, people, and surface estimates into a scene."""

from collections import deque
from dataclasses import dataclass, field
import json
import math
import time

import rclpy
from rclpy.clock import Clock, ClockType
from rclpy.node import Node
from std_msgs.msg import String

from .object_relation_node import message_stamp_ns


INPUTS = {
    "objects": "/perception/objects",
    "depth": "/perception/objects_3d",
    "people": "/perception/people",
    "relations": "/perception/object_relations",
    "planes": "/perception/support_planes",
}
COMPANIONS = ("depth", "people", "relations")


@dataclass
class SceneFrame:
    messages: dict = field(default_factory=dict)
    deadline: float | None = None


def input_status(payload):
    if payload is None:
        return {"state": "missing"}
    if payload.get("error"):
        return {"state": "error", "reason": payload["error"]}
    return {"state": "ready"}


def by_detection_index(items):
    return {
        item["detection_index"]: item for item in items
        if isinstance(item, dict) and type(item.get("detection_index")) is int
    }


def assemble_scene(messages, planes):
    source = messages["objects"]
    depth = messages.get("depth")
    people = messages.get("people")
    relations = messages.get("relations")
    status = {name: input_status(messages.get(name)) for name in COMPANIONS}
    status["planes"] = input_status(planes)
    estimates = by_detection_index(depth.get("detections", [])) if status["depth"]["state"] == "ready" else {}
    tracks = by_detection_index(people.get("people", [])) if status["people"]["state"] == "ready" else {}
    objects = []
    for index, item in enumerate(source["detections"]):
        if not isinstance(item, dict):
            continue
        objects.append({
            **item,
            "detection_index": index,
            "position_m": estimates.get(index, {}).get("position_m"),
            "track_id": tracks.get(index, {}).get("track_id"),
        })
    relations_ready = status["relations"]["state"] == "ready"
    return {
        "schema_version": 1,
        "stamp": source["stamp"],
        "frame_id": source["frame_id"],
        "image_width": source.get("image_width"),
        "image_height": source.get("image_height"),
        "depth_stamp": depth.get("depth_stamp") if depth else None,
        "spatial_frame_id": relations["frame_id"] if relations_ready else None,
        "inputs": status,
        "objects": objects,
        "people": list(tracks.values()),
        "relationships": relations.get("relationships", []) if relations_ready else [],
        "plane_relationships": relations.get("plane_relationships", []) if relations_ready else [],
        "relationship_plane_stamp": relations.get("support_plane_stamp") if relations_ready else None,
        "support_planes": planes if status["planes"]["state"] == "ready" else None,
    }


class SceneStateBuilderNode(Node):
    def __init__(self):
        super().__init__("scene_state_builder_node")
        output = self.declare_parameter("output_topic", "/perception/scene_state").value
        self.ground_frame = self.declare_parameter("ground_frame", "base_footprint").value
        self.wait_sec = self.declare_parameter("assembly_wait_sec", 0.5).value
        plane_age = self.declare_parameter("max_plane_age_sec", 0.75).value
        if not self.ground_frame or not all(math.isfinite(value) and value > 0 for value in (
            self.wait_sec, plane_age,
        )):
            raise ValueError("Expected a ground frame and positive finite timeouts")
        self.plane_age_ns = round(plane_age * 10**9)
        self.frames = {}
        self.published = deque(maxlen=64)
        self.planes = deque(maxlen=16)
        self.publisher = self.create_publisher(String, output, 10)
        for name, default in INPUTS.items():
            topic = self.declare_parameter(f"{name}_topic", default).value
            self.create_subscription(String, topic, lambda msg, key=name: self.on_message(key, msg), 10)
        self.create_timer(0.05, self.flush, clock=Clock(clock_type=ClockType.STEADY_TIME))

    def on_message(self, name, message):
        try:
            payload = json.loads(message.data)
            stamp = message_stamp_ns(payload["stamp"])
            frame = payload["source_frame_id"] if name == "relations" else payload["frame_id"]
            if not isinstance(frame, str) or not frame:
                raise ValueError("Expected a source frame")
            if name == "objects" and not isinstance(payload["detections"], list):
                raise ValueError("Expected a detection list")
            if name == "depth" and payload.get("depth_stamp") is not None:
                message_stamp_ns(payload["depth_stamp"])
            if name in ("depth", "people"):
                key = "detections" if name == "depth" else "people"
                if not isinstance(payload.get(key), list):
                    raise ValueError(f"Expected a {key} list")
            if name == "relations":
                if not isinstance(payload.get("frame_id"), str) or not payload["frame_id"]:
                    raise ValueError("Expected a spatial frame")
                if payload.get("support_plane_stamp") is not None:
                    message_stamp_ns(payload["support_plane_stamp"])
        except (KeyError, TypeError, ValueError) as error:
            self.get_logger().warning(f"Invalid scene input {name}: {error}")
            return
        if name == "planes":
            if frame == self.ground_frame:
                self.planes.append((stamp, payload))
            return
        key = (frame, stamp)
        if key in self.published:
            return
        if key not in self.frames and len(self.frames) >= 32:
            oldest = next(iter(self.frames))
            if self.frames[oldest].deadline is None:
                del self.frames[oldest]
            else:
                self.publish(oldest, self.matching_planes(oldest, self.frames[oldest].messages))
        scene = self.frames.setdefault(key, SceneFrame())
        scene.messages[name] = payload
        if name == "objects" and scene.deadline is None:
            scene.deadline = time.monotonic() + self.wait_sec

    def flush(self):
        now = time.monotonic()
        for key, scene in list(self.frames.items()):
            if scene.deadline is None:
                continue
            if now >= scene.deadline or all(item in scene.messages for item in COMPANIONS):
                planes = self.matching_planes(key, scene.messages)
                relations = scene.messages.get("relations", {})
                if now >= scene.deadline or planes is not None or relations.get("support_plane_stamp") is None:
                    self.publish(key, planes)

    def matching_planes(self, key, messages):
        depth = messages.get("depth")
        depth_stamp = depth.get("depth_stamp") if depth else None
        timestamp = message_stamp_ns(depth_stamp) if depth_stamp else key[1]
        relations = messages.get("relations", {})
        relation_plane = relations.get("support_plane_stamp")
        if relation_plane is not None and relations["frame_id"] != self.ground_frame:
            return None
        fresh = [
            (stamp, planes) for stamp, planes in self.planes
            if 0 <= timestamp - stamp <= self.plane_age_ns
            and (relation_plane is None or planes["stamp"] == relation_plane)
        ]
        _, planes = max(fresh, key=lambda entry: entry[0], default=(None, None))
        return planes

    def publish(self, key, planes):
        scene = self.frames.pop(key)
        result = assemble_scene(scene.messages, planes)
        self.publisher.publish(String(data=json.dumps(result)))
        self.published.append(key)


def main(args=None):
    rclpy.init(args=args)
    node = SceneStateBuilderNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.try_shutdown()
