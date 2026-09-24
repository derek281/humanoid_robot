#!/usr/bin/env python3

from __future__ import annotations

import json
import os
from pathlib import Path
import time

import rclpy
from rclpy.executors import ExternalShutdownException


def _safe_rclpy_spin(*args, **kwargs):
    """
    Spin until normal ROS shutdown.

    Ctrl+C may invalidate the rclpy context before spin()
    returns.  That is a normal shutdown condition and must
    not be printed as a traceback.
    """
    try:
        return rclpy.spin(
            *args,
            **kwargs,
        )

    except (
        KeyboardInterrupt,
        ExternalShutdownException,
    ):
        return None


from rclpy.node import Node
from std_msgs.msg import String


OBJECTS_TOPIC = "/perception/objects"

OUTPUT_DIR = Path(
    "/tmp/humanoid_dashboard"
)

SNAPSHOT_PATH = (
    OUTPUT_DIR
    /
    "perception_objects.json"
)


def clamp01(value: float) -> float:
    return max(
        0.0,
        min(
            1.0,
            float(value),
        ),
    )


class PerceptionSnapshotBridge(Node):

    def __init__(self):

        super().__init__(
            "dashboard_perception_snapshot_bridge"
        )

        OUTPUT_DIR.mkdir(
            parents=True,
            exist_ok=True,
        )

        self.sequence = 0

        self.subscription = (
            self.create_subscription(
                String,
                OBJECTS_TOPIC,
                self.objects_callback,
                10,
            )
        )

        self.get_logger().info(
            "Dashboard perception snapshot bridge started"
        )

        self.get_logger().info(
            f"input={OBJECTS_TOPIC}"
        )

        self.get_logger().info(
            f"snapshot={SNAPSHOT_PATH}"
        )


    def objects_callback(
        self,
        message: String,
    ):

        try:

            source = json.loads(
                message.data
            )

            image_width = int(
                source.get(
                    "image_width",
                    0,
                )
            )

            image_height = int(
                source.get(
                    "image_height",
                    0,
                )
            )

            if (
                image_width <= 0
                or image_height <= 0
            ):

                raise ValueError(
                    "invalid image dimensions"
                )

            source_detections = (
                source.get(
                    "detections",
                    []
                )
            )

            if not isinstance(
                source_detections,
                list,
            ):

                raise ValueError(
                    "detections is not a list"
                )

            detections = []

            for detection in source_detections:

                bbox = (
                    detection.get(
                        "bbox_xyxy",
                        {}
                    )
                )

                x1 = float(
                    bbox.get(
                        "x1",
                        0.0,
                    )
                )

                y1 = float(
                    bbox.get(
                        "y1",
                        0.0,
                    )
                )

                x2 = float(
                    bbox.get(
                        "x2",
                        x1,
                    )
                )

                y2 = float(
                    bbox.get(
                        "y2",
                        y1,
                    )
                )

                #
                # Dashboard receives normalized coordinates.
                #
                # This avoids assuming 1280x720 in the browser
                # and works with the current 810x1080 test image
                # as well as future D435i resolutions.
                #

                x = clamp01(
                    x1
                    /
                    image_width
                )

                y = clamp01(
                    y1
                    /
                    image_height
                )

                width = clamp01(
                    (
                        x2
                        -
                        x1
                    )
                    /
                    image_width
                )

                height = clamp01(
                    (
                        y2
                        -
                        y1
                    )
                    /
                    image_height
                )

                detections.append(
                    {
                        "label":
                            str(
                                detection.get(
                                    "class_name",
                                    "unknown",
                                )
                            ),

                        "class_id":
                            int(
                                detection.get(
                                    "class_id",
                                    -1,
                                )
                            ),

                        "confidence":
                            float(
                                detection.get(
                                    "confidence",
                                    0.0,
                                )
                            ),

                        "x":
                            x,

                        "y":
                            y,

                        "width":
                            width,

                        "height":
                            height,

                        "bbox_xyxy":
                            {
                                "x1": x1,
                                "y1": y1,
                                "x2": x2,
                                "y2": y2,
                            },
                    }
                )

            self.sequence += 1

            snapshot = {
                "schema_version":
                    "humanoid.dashboard.perception-snapshot.v1",

                "timestamp_unix":
                    time.time(),

                "sequence":
                    self.sequence,

                "online":
                    True,

                "source":
                    "ROS2_YOLO",

                "source_topic":
                    OBJECTS_TOPIC,

                "frame_id":
                    source.get(
                        "frame_id",
                        "",
                    ),

                "image_width":
                    image_width,

                "image_height":
                    image_height,

                "detection_count":
                    len(
                        detections
                    ),

                "detections":
                    detections,

                "virtual_fixture":
                    False,
            }

            temporary_path = (
                Path(
                    str(
                        SNAPSHOT_PATH
                    )
                    +
                    ".tmp"
                )
            )

            temporary_path.write_text(
                json.dumps(
                    snapshot,
                    separators=(
                        ",",
                        ":",
                    ),
                )
            )

            os.replace(
                temporary_path,
                SNAPSHOT_PATH,
            )

            if (
                self.sequence == 1
                or
                self.sequence % 30 == 0
            ):

                self.get_logger().info(
                    "YOLO snapshot active: "
                    f"sequence={self.sequence}, "
                    f"detections={len(detections)}, "
                    f"image={image_width}x{image_height}"
                )

        except Exception as error:

            self.get_logger().error(
                "Perception snapshot rejected: "
                f"{error}"
            )


def main(args=None):

    rclpy.init(
        args=args
    )

    node = (
        PerceptionSnapshotBridge()
    )

    try:

        _safe_rclpy_spin(
            node
        )

    finally:

        node.destroy_node()

        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
