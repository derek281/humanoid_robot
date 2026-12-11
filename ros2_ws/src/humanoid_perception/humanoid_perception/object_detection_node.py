#!/usr/bin/env python3

import json
from pathlib import Path

import rclpy
from ament_index_python.packages import get_package_share_directory
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data

from sensor_msgs.msg import Image
from std_msgs.msg import String
from cv_bridge import CvBridge

from ultralytics import YOLO


class YoloObjectDetectionNode(Node):
    """
    Perception-Layer YOLO object detection node.

    Subscribes:
        /camera/color/image_raw       sensor_msgs/Image

    Publishes:
        /perception/objects           std_msgs/String, JSON
        /perception/debug_image       sensor_msgs/Image
    """

    def __init__(self):
        super().__init__("object_detection_node")

        # ------------------------------------------------------------
        # Parameters
        # ------------------------------------------------------------
        default_model = Path(get_package_share_directory("humanoid_perception")) / "models" / "yolov8n.pt"
        self.declare_parameter("model_path", str(default_model))
        self.declare_parameter("input_image_topic", "/camera/color/image_raw")
        self.declare_parameter("objects_topic", "/perception/objects")
        self.declare_parameter("debug_image_topic", "/perception/debug_image")
        self.declare_parameter("confidence_threshold", 0.25)
        self.declare_parameter("image_size", 640)
        self.declare_parameter("process_every_n_frames", 5)
        self.declare_parameter("publish_debug_image", True)

        self.model_path = self.get_parameter("model_path").value
        self.input_image_topic = self.get_parameter("input_image_topic").value
        self.objects_topic = self.get_parameter("objects_topic").value
        self.debug_image_topic = self.get_parameter("debug_image_topic").value
        self.confidence_threshold = float(
            self.get_parameter("confidence_threshold").value
        )
        self.image_size = int(self.get_parameter("image_size").value)
        self.process_every_n_frames = int(
            self.get_parameter("process_every_n_frames").value
        )
        self.publish_debug_image = bool(
            self.get_parameter("publish_debug_image").value
        )

        if self.process_every_n_frames < 1:
            self.process_every_n_frames = 1

        # ------------------------------------------------------------
        # Offline model check
        # ------------------------------------------------------------
        model_file = Path(self.model_path)

        if not model_file.is_file():
            raise FileNotFoundError(
                f"YOLO model file not found: {model_file}. "
                "Rebuild humanoid_perception or set model_path to an existing weights file."
            )

        self.get_logger().info("Loading YOLO model...")
        self.get_logger().info(f"Model path: {self.model_path}")

        self.model = YOLO(self.model_path)

        self.get_logger().info("YOLO model loaded successfully.")

        # ------------------------------------------------------------
        # ROS interfaces
        # ------------------------------------------------------------
        self.bridge = CvBridge()

        self.objects_pub = self.create_publisher(
            String,
            self.objects_topic,
            10
        )

        self.debug_image_pub = self.create_publisher(
            Image,
            self.debug_image_topic,
            10
        )

        self.image_sub = self.create_subscription(
            Image,
            self.input_image_topic,
            self.image_callback,
            qos_profile_sensor_data
        )

        self.frame_count = 0

        self.get_logger().info("YOLO object detection node started.")
        self.get_logger().info(f"Subscribe image topic: {self.input_image_topic}")
        self.get_logger().info(f"Publish objects topic: {self.objects_topic}")
        self.get_logger().info(f"Publish debug image topic: {self.debug_image_topic}")
        self.get_logger().info(f"Confidence threshold: {self.confidence_threshold}")
        self.get_logger().info(f"Image size: {self.image_size}")
        self.get_logger().info(
            f"Process every N frames: {self.process_every_n_frames}"
        )

    def get_class_name(self, class_id):
        names = self.model.names

        if isinstance(names, dict):
            return names.get(class_id, str(class_id))

        if isinstance(names, list) and class_id < len(names):
            return names[class_id]

        return str(class_id)

    def image_callback(self, msg):
        self.frame_count += 1

        if self.frame_count % self.process_every_n_frames != 0:
            return

        try:
            # Convert ROS image to OpenCV BGR image.
            cv_image = self.bridge.imgmsg_to_cv2(
                msg,
                desired_encoding="bgr8"
            )

            height, width = cv_image.shape[:2]

            # Run YOLO inference.
            results = self.model.predict(
                source=cv_image,
                conf=self.confidence_threshold,
                imgsz=self.image_size,
                verbose=False
            )

            result = results[0]

            detections = []

            for box in result.boxes:
                xyxy = box.xyxy[0].cpu().numpy().tolist()
                class_id = int(box.cls[0].item())
                confidence = float(box.conf[0].item())
                class_name = self.get_class_name(class_id)

                detection = {
                    "class_id": class_id,
                    "class_name": class_name,
                    "confidence": confidence,
                    "bbox_xyxy": {
                        "x1": float(xyxy[0]),
                        "y1": float(xyxy[1]),
                        "x2": float(xyxy[2]),
                        "y2": float(xyxy[3])
                    }
                }

                detections.append(detection)

            # Publish JSON object result.
            output = {
                "stamp": {
                    "sec": msg.header.stamp.sec,
                    "nanosec": msg.header.stamp.nanosec
                },
                "frame_id": msg.header.frame_id,
                "image_width": width,
                "image_height": height,
                "detections": detections
            }

            objects_msg = String()
            objects_msg.data = json.dumps(output)
            self.objects_pub.publish(objects_msg)

            # Publish debug image.
            if self.publish_debug_image:
                annotated_image = result.plot()

                debug_msg = self.bridge.cv2_to_imgmsg(
                    annotated_image,
                    encoding="bgr8"
                )
                debug_msg.header = msg.header
                self.debug_image_pub.publish(debug_msg)

            if detections:
                detected_names = [d["class_name"] for d in detections]
                self.get_logger().info(f"Detected: {detected_names}")

        except Exception as error:
            self.get_logger().error(f"YOLO detection failed: {error}")


def main(args=None):
    rclpy.init(args=args)

    node = YoloObjectDetectionNode()

    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == "__main__":
    main()
