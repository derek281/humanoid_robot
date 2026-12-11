#!/usr/bin/env python3

import json
from pathlib import Path
import time

import cv2
import numpy as np

import rclpy
from ament_index_python.packages import get_package_share_directory
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data

from sensor_msgs.msg import Image
from std_msgs.msg import String
from cv_bridge import CvBridge

from ultralytics import YOLO

class YoloSegmentationNode(Node):
    def __init__(self):
        super().__init__("yolo_segmentation_node")

        # ------------------------------------------------------------
        # Parameters
        # ------------------------------------------------------------
        self.declare_parameter(
            "image_topic",
            "/camera/color/image_raw"
        )

        self.declare_parameter(
            "model_path",
            str(Path(get_package_share_directory("humanoid_perception")) / "models" / "yolov8n-seg.pt")
        )

        self.declare_parameter("confidence_threshold", 0.40)
        self.declare_parameter("mask_threshold", 0.50)
        self.declare_parameter("image_size", 640)
        self.declare_parameter("device", "cpu")
        self.declare_parameter("max_fps", 2.0)

        self.image_topic = self.get_parameter(
            "image_topic"
        ).get_parameter_value().string_value

        self.model_path = self.get_parameter(
            "model_path"
        ).get_parameter_value().string_value

        self.confidence_threshold = self.get_parameter(
            "confidence_threshold"
        ).get_parameter_value().double_value

        self.mask_threshold = self.get_parameter(
            "mask_threshold"
        ).get_parameter_value().double_value

        self.image_size = self.get_parameter(
            "image_size"
        ).get_parameter_value().integer_value

        self.device = self.get_parameter(
            "device"
        ).get_parameter_value().string_value

        self.max_fps = self.get_parameter(
            "max_fps"
        ).get_parameter_value().double_value

        # ------------------------------------------------------------
        # ROS/OpenCV bridge
        # ------------------------------------------------------------
        self.bridge = CvBridge()

        # ------------------------------------------------------------
        # Subscriber
        # ------------------------------------------------------------
        self.image_sub = self.create_subscription(
            Image,
            self.image_topic,
            self.image_callback,
            qos_profile_sensor_data
        )

        # ------------------------------------------------------------
        # Publishers
        # ------------------------------------------------------------
        self.mask_pub = self.create_publisher(
            Image,
            "/perception/segmentation/mask_image",
            10
        )

        self.declare_parameter(
            "process_every_n_frames",
            5,
        )

        self.process_every_n_frames = int(
            self.get_parameter(
                "process_every_n_frames"
            ).value
        )

        if self.process_every_n_frames < 1:
            self.process_every_n_frames = 1

        self.frame_count = 0

        self.debug_pub = self.create_publisher(
            Image,
            "/perception/segmentation/debug_image",
            10
        )

        self.result_pub = self.create_publisher(
            String,
            "/perception/segmentation/result_json",
            10
        )

        # ------------------------------------------------------------
        # Load YOLO segmentation model
        # ------------------------------------------------------------
        model_file = Path(self.model_path)
        if not model_file.is_file():
            raise FileNotFoundError(
                f"YOLO segmentation model file not found: {model_file}. "
                "Rebuild humanoid_perception or set model_path to an existing weights file."
            )
        self.get_logger().info(
            f"Loading YOLO segmentation model: {self.model_path}"
        )

        self.model = YOLO(self.model_path)
        if self.model.task != "segment":
            raise ValueError(f"Expected YOLO segmentation weights: {model_file}")

        # ------------------------------------------------------------
        # Runtime control
        # ------------------------------------------------------------
        self.last_inference_time = 0.0
        self.busy = False

        self.get_logger().info("yolo_segmentation_node started")
        self.get_logger().info(f"Subscribed image topic: {self.image_topic}")
        self.get_logger().info(f"Model path: {self.model_path}")
        self.get_logger().info(f"Device: {self.device}")
        self.get_logger().info(f"Max FPS: {self.max_fps}")
        self.get_logger().info(
            f"Confidence threshold: {self.confidence_threshold}"
        )
        self.get_logger().info(
            f"Mask threshold: {self.mask_threshold}"
        )

    def image_callback(self, msg):
        # ------------------------------------------------------------
        # Limit inference FPS
        # ------------------------------------------------------------
        self.frame_count += 1

        if (
            self.frame_count
            % self.process_every_n_frames
            != 0
        ):
            return

        now = time.time()

        if self.max_fps > 0.0:
            min_interval = 1.0 / self.max_fps
        else:
            min_interval = 0.0

        if now - self.last_inference_time < min_interval:
            return

        # ------------------------------------------------------------
        # Avoid overlapping inference calls
        # ------------------------------------------------------------
        if self.busy:
            return

        self.busy = True
        self.last_inference_time = now

        try:
            # --------------------------------------------------------
            # Convert ROS Image to OpenCV BGR image
            # --------------------------------------------------------
            frame = self.bridge.imgmsg_to_cv2(
                msg,
                desired_encoding="bgr8"
            )

            height, width = frame.shape[:2]

            # --------------------------------------------------------
            # Run YOLO segmentation
            # --------------------------------------------------------
            results = self.model.predict(
                source=frame,
                imgsz=self.image_size,
                conf=self.confidence_threshold,
                device=self.device,
                retina_masks=True,
                verbose=False
            )

            result = results[0]

            # --------------------------------------------------------
            # Prepare output images/data
            # --------------------------------------------------------
            combined_mask = np.zeros(
                (height, width),
                dtype=np.uint8
            )

            debug_image = frame.copy()
            detections = []

            # --------------------------------------------------------
            # If no masks or boxes are detected
            # --------------------------------------------------------
            if result.masks is None or result.boxes is None:
                self.publish_outputs(
                    msg.header,
                    combined_mask,
                    debug_image,
                    detections
                )

                return

            masks = result.masks.data.cpu().numpy()
            boxes = result.boxes

            # --------------------------------------------------------
            # Process each detected instance
            # --------------------------------------------------------
            for i in range(len(masks)):
                cls_id = int(boxes.cls[i].item())
                confidence = float(boxes.conf[i].item())

                class_name = self.model.names.get(
                    cls_id,
                    str(cls_id)
                )

                x1, y1, x2, y2 = boxes.xyxy[i].cpu().numpy().astype(int)

                raw_mask = masks[i]

                # ----------------------------------------------------
                # Resize YOLO mask to original camera image size
                # ----------------------------------------------------
                if raw_mask.shape[0] != height or raw_mask.shape[1] != width:
                    raw_mask = cv2.resize(
                        raw_mask,
                        (width, height),
                        interpolation=cv2.INTER_NEAREST
                    )

                # ----------------------------------------------------
                # Convert probability mask to binary mask
                # ----------------------------------------------------
                binary_mask = (
                    raw_mask > self.mask_threshold
                ).astype(np.uint8) * 255

                # ----------------------------------------------------
                # Add this instance mask to the combined mask
                # ----------------------------------------------------
                combined_mask = np.maximum(
                    combined_mask,
                    binary_mask
                )

                mask_area = int(np.count_nonzero(binary_mask))

                # ----------------------------------------------------
                # Draw mask contour on debug image
                # ----------------------------------------------------
                contours, _ = cv2.findContours(
                    binary_mask,
                    cv2.RETR_EXTERNAL,
                    cv2.CHAIN_APPROX_SIMPLE
                )

                cv2.drawContours(
                    debug_image,
                    contours,
                    -1,
                    (0, 255, 0),
                    2
                )

                # ----------------------------------------------------
                # Draw bounding box
                # ----------------------------------------------------
                cv2.rectangle(
                    debug_image,
                    (x1, y1),
                    (x2, y2),
                    (0, 255, 0),
                    2
                )

                # ----------------------------------------------------
                # Draw label text
                # ----------------------------------------------------
                label = f"{class_name} {confidence:.2f}"

                cv2.putText(
                    debug_image,
                    label,
                    (x1, max(y1 - 10, 20)),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.6,
                    (0, 255, 0),
                    2
                )

                # ----------------------------------------------------
                # Store machine-readable result
                # ----------------------------------------------------
                detections.append({
                    "class_id": cls_id,
                    "class_name": class_name,
                    "confidence": confidence,
                    "box_xyxy": [
                        int(x1),
                        int(y1),
                        int(x2),
                        int(y2)
                    ],
                    "mask_area_pixel": mask_area
                })

            # --------------------------------------------------------
            # Publish all output topics
            # --------------------------------------------------------
            self.publish_outputs(
                msg.header,
                combined_mask,
                debug_image,
                detections
            )

        except Exception as e:
            self.get_logger().error(
                f"YOLO segmentation error: {str(e)}"
            )

        finally:
            self.busy = False

    def publish_outputs(
        self,
        header,
        mask_image,
        debug_image,
        detections
    ):
        # ------------------------------------------------------------
        # Publish mask image
        # ------------------------------------------------------------
        mask_msg = self.bridge.cv2_to_imgmsg(
            mask_image,
            encoding="mono8"
        )

        mask_msg.header = header
        self.mask_pub.publish(mask_msg)

        # ------------------------------------------------------------
        # Publish debug image
        # ------------------------------------------------------------
        debug_msg = self.bridge.cv2_to_imgmsg(
            debug_image,
            encoding="bgr8"
        )

        debug_msg.header = header
        self.debug_pub.publish(debug_msg)

        # ------------------------------------------------------------
        # Publish JSON result
        # ------------------------------------------------------------
        json_msg = String()
        json_msg.data = json.dumps({
            "stamp": {
                "sec": int(header.stamp.sec),
                "nanosec": int(header.stamp.nanosec)
            },
            "detections": detections
        })

        self.result_pub.publish(json_msg)

def main(args=None):
    rclpy.init(args=args)

    node = YoloSegmentationNode()

    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass

    node.destroy_node()
    rclpy.shutdown()

if __name__ == "__main__":
    main()
