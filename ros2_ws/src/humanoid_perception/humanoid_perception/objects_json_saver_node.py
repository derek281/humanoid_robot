#!/usr/bin/env python3

import json
from pathlib import Path
from datetime import datetime

import rclpy
from rclpy.node import Node

from std_msgs.msg import String


class ObjectsJsonSaverNode(Node):
    """
    Save YOLO object detection JSON messages.

    Subscribes:
        /perception/objects      std_msgs/String, JSON text

    Saves:
        yolo_objects.jsonl       one JSON message per line
        latest_objects_pretty.json
    """

    def __init__(self):
        super().__init__("objects_json_saver_node")

        self.declare_parameter("objects_topic", "/perception/objects")
        self.declare_parameter("output_dir", "/home/member1/robot_project/humanoid_robot/ros2_ws/src/humanoid_perception/offline_pkg/04_TEST_LOGS/yolo_object_json")
        self.declare_parameter("jsonl_filename", "yolo_objects.jsonl")
        self.declare_parameter("latest_filename", "latest_objects_pretty.json")
        self.declare_parameter("max_messages", 10)

        self.objects_topic = self.get_parameter("objects_topic").value
        self.output_dir = Path(self.get_parameter("output_dir").value)
        self.jsonl_filename = self.get_parameter("jsonl_filename").value
        self.latest_filename = self.get_parameter("latest_filename").value
        self.max_messages = int(self.get_parameter("max_messages").value)

        if self.max_messages < 1:
            self.max_messages = 1

        self.output_dir.mkdir(parents=True, exist_ok=True)

        self.jsonl_path = self.output_dir / self.jsonl_filename
        self.latest_path = self.output_dir / self.latest_filename

        self.saved_count = 0

        self.subscription = self.create_subscription(
            String,
            self.objects_topic,
            self.objects_callback,
            10
        )

        self.get_logger().info("Objects JSON saver node started.")
        self.get_logger().info(f"Subscribe topic: {self.objects_topic}")
        self.get_logger().info(f"JSONL output: {self.jsonl_path}")
        self.get_logger().info(f"Latest pretty JSON: {self.latest_path}")
        self.get_logger().info(f"Max messages: {self.max_messages}")

    def objects_callback(self, msg):
        try:
            # Parse JSON from object_detection_node.py
            data = json.loads(msg.data)

            # Add saver-side metadata.
            data["_saved_by"] = "objects_json_saver_node"
            data["_saved_wall_time"] = datetime.now().isoformat(timespec="seconds")

            # Append one-line JSON to JSONL file.
            with self.jsonl_path.open("a", encoding="utf-8") as f:
                f.write(json.dumps(data, ensure_ascii=False) + "\n")

            # Save latest message as pretty JSON for human checking.
            with self.latest_path.open("w", encoding="utf-8") as f:
                json.dump(data, f, indent=2, ensure_ascii=False)

            self.saved_count += 1

            detections = data.get("detections", [])
            names = [d.get("class_name", "unknown") for d in detections]

            self.get_logger().info(
                f"Saved object JSON {self.saved_count}/{self.max_messages}: {names}"
            )

            if self.saved_count >= self.max_messages:
                self.get_logger().info("Max message count reached. Shutting down.")
                rclpy.shutdown()

        except json.JSONDecodeError as error:
            self.get_logger().error(f"Invalid JSON received: {error}")
            self.get_logger().error(f"Raw data: {msg.data}")

        except Exception as error:
            self.get_logger().error(f"Failed to save object JSON: {error}")


def main(args=None):
    rclpy.init(args=args)

    node = ObjectsJsonSaverNode()

    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        if rclpy.ok():
            node.destroy_node()
            rclpy.shutdown()


if __name__ == "__main__":
    main()
