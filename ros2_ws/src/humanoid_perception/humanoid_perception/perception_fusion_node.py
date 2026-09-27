#!/usr/bin/env python3

"""
Unified humanoid perception fusion node.

Runs on the perception/Jetson side.

Current inputs:
    /perception/debug_image
        sensor_msgs/msg/Image

    /perception/objects
        std_msgs/msg/String

Optional future semantic inputs:
    /perception/face_recognition/result
    /perception/facial_expression/result
    /perception/action/result
    /perception/ocr/result
    /perception/apriltag/result
    /perception/segmentation/result_json

Unified Dashboard-facing outputs:
    /perception/fused/image/compressed
        sensor_msgs/msg/CompressedImage

    /perception/fused/result
        std_msgs/msg/String

The Dashboard receives ONE final visual stream.
"""

from __future__ import annotations

import json
import threading
import time
from typing import Any

import cv2
import numpy as np

import rclpy

from cv_bridge import CvBridge

from rclpy.node import Node
from rclpy.qos import QoSProfile

from sensor_msgs.msg import (
    CompressedImage,
    Image,
)

from std_msgs.msg import String


class PerceptionFusionNode(Node):

    def __init__(self):

        super().__init__(
            "perception_fusion_node"
        )


        # ----------------------------------------------------
        # Parameters
        # ----------------------------------------------------

        self.declare_parameter(
            "image_input_topic",
            "/perception/debug_image",
        )

        self.declare_parameter(
            "object_input_topic",
            "/perception/objects",
        )

        self.declare_parameter(
            "fused_image_topic",
            "/perception/fused/image/compressed",
        )

        self.declare_parameter(
            "fused_result_topic",
            "/perception/fused/result",
        )

        self.declare_parameter(
            "jpeg_quality",
            80,
        )

        self.declare_parameter(
            "fused_image_period_sec",
            5.0,
        )

        self.declare_parameter(
            "active_functions",
            [
                "object_detection",
            ],
        )


        self._image_input_topic = str(
            self.get_parameter(
                "image_input_topic"
            ).value
        )

        self._object_input_topic = str(
            self.get_parameter(
                "object_input_topic"
            ).value
        )

        self._fused_image_topic = str(
            self.get_parameter(
                "fused_image_topic"
            ).value
        )

        self._fused_result_topic = str(
            self.get_parameter(
                "fused_result_topic"
            ).value
        )

        self._jpeg_quality = int(
            self.get_parameter(
                "jpeg_quality"
            ).value
        )

        self._fused_image_period_sec = max(
            0.1,
            float(
                self.get_parameter(
                    "fused_image_period_sec"
                ).value
            ),
        )

        self._last_fused_image_publish_monotonic = (
            0.0
        )


        # ----------------------------------------------------
        # Runtime
        # ----------------------------------------------------

        self._lock = threading.RLock()

        self._bridge = CvBridge()

        self._latest_objects = []

        self._latest_object_payload = {}

        self._semantic_results: dict[
            str,
            Any,
        ] = {
            "face_recognition":
                None,

            "facial_expression":
                None,

            "action_recognition":
                None,

            "ocr":
                None,

            "apriltag":
                None,

            "segmentation":
                None,
        }

        self._frame_sequence = 0

        #
        # Latest segmentation mask is held locally and composed
        # into the single fused image.
        #
        self._latest_segmentation_mask = None

        self._latest_segmentation_mask_timestamp = (
            0.0
        )


        qos = QoSProfile(
            depth=5
        )


        # ----------------------------------------------------
        # Existing current inputs
        # ----------------------------------------------------

        self._image_subscription = (
            self.create_subscription(
                Image,
                self._image_input_topic,
                self._on_image,
                qos,
            )
        )

        self._object_subscription = (
            self.create_subscription(
                String,
                self._object_input_topic,
                self._on_objects,
                qos,
            )
        )


        self._segmentation_mask_subscription = (
            self.create_subscription(
                Image,
                "/perception/segmentation/mask_image",
                self._on_segmentation_mask,
                qos,
            )
        )


        # ----------------------------------------------------
        # Future lightweight semantic inputs
        # ----------------------------------------------------

        self._create_json_subscription(
            "/perception/face_recognition/result",
            "face_recognition",
            qos,
        )

        self._create_json_subscription(
            "/perception/facial_expression/result",
            "facial_expression",
            qos,
        )

        self._create_json_subscription(
            "/perception/action/result",
            "action_recognition",
            qos,
        )

        self._create_json_subscription(
            "/perception/ocr/result",
            "ocr",
            qos,
        )

        self._create_json_subscription(
            "/perception/apriltag/result",
            "apriltag",
            qos,
        )

        self._create_json_subscription(
            "/perception/segmentation/result_json",
            "segmentation",
            qos,
        )


        # ----------------------------------------------------
        # Unified outputs
        # ----------------------------------------------------

        self._image_publisher = (
            self.create_publisher(
                CompressedImage,
                self._fused_image_topic,
                qos,
            )
        )

        self._result_publisher = (
            self.create_publisher(
                String,
                self._fused_result_topic,
                qos,
            )
        )


        self.get_logger().info(
            "Unified perception fusion node started"
        )

        self.get_logger().info(
            "image_input="
            +
            self._image_input_topic
        )

        self.get_logger().info(
            "object_input="
            +
            self._object_input_topic
        )

        self.get_logger().info(
            "fused_image="
            +
            self._fused_image_topic
        )

        self.get_logger().info(
            "fused_result="
            +
            self._fused_result_topic
        )


    # ========================================================
    # Optional semantic result subscriber
    # ========================================================

    def _create_json_subscription(
        self,
        topic: str,
        key: str,
        qos: QoSProfile,
    ):

        def callback(
            message: String,
        ):

            try:

                payload = json.loads(
                    message.data
                )

            except Exception:

                payload = {
                    "raw":
                        message.data,
                }


            with self._lock:

                self._semantic_results[
                    key
                ] = payload


        self.create_subscription(
            String,
            topic,
            callback,
            qos,
        )


    # ========================================================
    # Segmentation mask
    # ========================================================

    def _on_segmentation_mask(
        self,
        message: Image,
    ):

        try:

            mask = (
                self._bridge
                .imgmsg_to_cv2(
                    message,
                    desired_encoding="mono8",
                )
            )

        except Exception as exc:

            self.get_logger().warning(
                "Segmentation mask conversion failed: "
                +
                str(exc)
            )

            return


        with self._lock:

            self._latest_segmentation_mask = (
                mask.copy()
            )

            self._latest_segmentation_mask_timestamp = (
                time.monotonic()
            )


    # ========================================================
    # Object Detection metadata
    # ========================================================

    def _on_objects(
        self,
        message: String,
    ):

        try:

            payload = json.loads(
                message.data
            )

        except Exception as exc:

            self.get_logger().warning(
                "Object Detection JSON rejected: "
                +
                str(exc)
            )

            return


        detections = []


        if isinstance(
            payload,
            list,
        ):

            detections = payload


        elif isinstance(
            payload,
            dict,
        ):

            for key in (
                "detections",
                "objects",
                "object_detections",
            ):

                candidate = payload.get(
                    key
                )

                if isinstance(
                    candidate,
                    list,
                ):

                    detections = candidate
                    break


        with self._lock:

            self._latest_objects = list(
                detections
            )

            self._latest_object_payload = (
                payload
                if isinstance(
                    payload,
                    dict,
                )
                else {
                    "objects":
                        detections,
                }
            )


    # ========================================================
    # Helpers
    # ========================================================

    @staticmethod
    def _object_label(
        item: dict,
    ) -> str:

        for key in (
            "class_name",
            "class",
            "label",
            "name",
        ):

            value = item.get(
                key
            )

            if value not in (
                None,
                "",
            ):

                return str(
                    value
                ).strip()

        return "object"


    def _active_functions(
        self,
    ) -> list[str]:

        value = (
            self.get_parameter(
                "active_functions"
            ).value
        )


        if isinstance(
            value,
            (
                list,
                tuple,
            ),
        ):

            return [
                str(item)
                for item in value
            ]


        return [
            "object_detection"
        ]


    # ========================================================
    # Overall natural-language result
    # ========================================================

    def _build_overall_result(
        self,
        *,
        active_functions: list[str],
        objects: list,
        semantics: dict,
    ) -> str:

        sentences = []


        # ----------------------------------------------------
        # Object Detection
        # ----------------------------------------------------

        if (
            "object_detection"
            in active_functions
        ):

            labels = []

            for item in objects:

                if not isinstance(
                    item,
                    dict,
                ):
                    continue


                label = (
                    self._object_label(
                        item
                    )
                    .lower()
                )


                labels.append(
                    label
                )


            person_count = (
                labels.count(
                    "person"
                )
            )


            if person_count == 1:

                sentences.append(
                    "There is a person "
                    "in front of the robot."
                )


            elif person_count > 1:

                sentences.append(
                    f"There are {person_count} people "
                    "in front of the robot."
                )


            elif labels:

                unique = []

                for label in labels:

                    if label not in unique:

                        unique.append(
                            label
                        )


                sentences.append(
                    "Detected objects: "
                    +
                    ", ".join(
                        unique[:5]
                    )
                    +
                    "."
                )


        # ----------------------------------------------------
        # Face Recognition
        # ----------------------------------------------------

        if (
            "face_recognition"
            in active_functions
        ):

            result = semantics.get(
                "face_recognition"
            )


            if isinstance(
                result,
                dict,
            ):

                name = (
                    result.get(
                        "name"
                    )
                    or
                    result.get(
                        "identity"
                    )
                    or
                    result.get(
                        "person"
                    )
                )


                if name:

                    sentences.append(
                        "The detected person is "
                        f"recognized as {name}."
                    )


        # ----------------------------------------------------
        # Facial Expression
        # ----------------------------------------------------

        if (
            "facial_expression"
            in active_functions
        ):

            result = semantics.get(
                "facial_expression"
            )


            if isinstance(
                result,
                dict,
            ):

                expression = (
                    result.get(
                        "expression"
                    )
                    or
                    result.get(
                        "label"
                    )
                )


                if expression:

                    expression = (
                        str(
                            expression
                        )
                        .strip()
                        .lower()
                    )


                    if expression in (
                        "happy",
                        "smile",
                        "smiling",
                    ):

                        sentences.append(
                            "The person appears "
                            "to be smiling."
                        )

                    else:

                        sentences.append(
                            "The detected facial expression "
                            f"appears {expression}."
                        )


        # ----------------------------------------------------
        # Action / Human-object interaction
        # ----------------------------------------------------

        if (
            "action_recognition"
            in active_functions
        ):

            result = semantics.get(
                "action_recognition"
            )


            if isinstance(
                result,
                dict,
            ):

                action = (
                    result.get(
                        "action"
                    )
                    or
                    result.get(
                        "label"
                    )
                )

                target = (
                    result.get(
                        "object"
                    )
                    or
                    result.get(
                        "target"
                    )
                )


                if action and target:

                    sentences.append(
                        "The person is "
                        f"{action} {target}."
                    )


                elif action:

                    sentences.append(
                        "Detected action: "
                        f"{action}."
                    )


        # ----------------------------------------------------
        # OCR
        # ----------------------------------------------------

        if (
            "ocr"
            in active_functions
        ):

            result = semantics.get(
                "ocr"
            )


            if isinstance(
                result,
                dict,
            ):

                text = (
                    result.get(
                        "text"
                    )
                    or
                    result.get(
                        "result"
                    )
                )


                if text:

                    sentences.append(
                        'Detected text: "'
                        +
                        str(
                            text
                        )
                        +
                        '".'
                    )


        # ----------------------------------------------------
        # AprilTag
        # ----------------------------------------------------

        if (
            "apriltag"
            in active_functions
        ):

            result = semantics.get(
                "apriltag"
            )


            if isinstance(
                result,
                dict,
            ):

                tag_id = (
                    result.get(
                        "id"
                    )
                )

                name = (
                    result.get(
                        "name"
                    )
                )

                description = (
                    result.get(
                        "description"
                    )
                )


                if (
                    tag_id is not None
                    and
                    name
                ):

                    sentence = (
                        f"AprilTag {tag_id} "
                        f"identifies {name}."
                    )


                    if description:

                        sentence += (
                            " "
                            +
                            str(
                                description
                            )
                        )


                    sentences.append(
                        sentence
                    )


                elif tag_id is not None:

                    sentences.append(
                        f"AprilTag {tag_id} "
                        "was detected."
                    )


        if not sentences:

            return (
                "No perception result "
                "is currently available."
            )


        return " ".join(
            sentences
        )


    # ========================================================
    # Image callback
    #
    # Every received processed frame produces:
    #
    #   1 compressed fused image
    #   1 semantic result
    #
    # ========================================================

    def _on_image(
        self,
        message: Image,
    ):

        try:

            image = (
                self._bridge
                .imgmsg_to_cv2(
                    message,
                    desired_encoding="bgr8",
                )
            )

        except Exception as exc:

            self.get_logger().warning(
                "Image conversion failed: "
                +
                str(exc)
            )

            return


        with self._lock:

            objects = list(
                self._latest_objects
            )

            semantics = dict(
                self._semantic_results
            )


        active_functions = (
            self._active_functions()
        )


        # ----------------------------------------------------
        # Add segmentation mask to the SAME fused image.
        #
        # Do not create another Dashboard image stream.
        # ----------------------------------------------------

        if (
            "segmentation"
            in
            active_functions
        ):

            with self._lock:

                segmentation_mask = (
                    None
                    if
                    self._latest_segmentation_mask
                    is
                    None
                    else
                    self._latest_segmentation_mask.copy()
                )

                segmentation_age = (
                    time.monotonic()
                    -
                    self._latest_segmentation_mask_timestamp
                )


            #
            # Segmentation is intentionally lower-rate than the
            # camera.  Keep a recent mask for up to 2 seconds.
            #
            if (
                segmentation_mask
                is not None
                and
                segmentation_age
                <=
                2.0
            ):

                if (
                    segmentation_mask.shape[:2]
                    !=
                    image.shape[:2]
                ):

                    segmentation_mask = (
                        cv2.resize(
                            segmentation_mask,
                            (
                                image.shape[1],
                                image.shape[0],
                            ),
                            interpolation=
                                cv2.INTER_NEAREST,
                        )
                    )


                mask_active = (
                    segmentation_mask
                    >
                    0
                )


                #
                # Green-tinted translucent overlay.
                #
                overlay = (
                    image.copy()
                )


                overlay[
                    mask_active
                ] = (
                    0,
                    255,
                    0,
                )


                image = (
                    cv2.addWeighted(
                        image,
                        0.72,
                        overlay,
                        0.28,
                        0.0,
                    )
                )


        overall_result = (
            self._build_overall_result(
                active_functions=
                    active_functions,

                objects=
                    objects,

                semantics=
                    semantics,
            )
        )


        #
        # Frame identity is independent of whether
        # a JPEG is published this cycle.
        #
        frame_id = (
            message.header.frame_id
            or
            "perception_fused"
        )


        now_monotonic = (
            time.monotonic()
        )


        publish_image_now = (
            self._last_fused_image_publish_monotonic
            <=
            0.0
            or
            (
                now_monotonic
                -
                self._last_fused_image_publish_monotonic
            )
            >=
            self._fused_image_period_sec
        )


        jpeg_bytes = 0

        image_published = False


        # ----------------------------------------------------
        # Heavy visual stream:
        #
        # only once every fused_image_period_sec.
        # ----------------------------------------------------

        if publish_image_now:

            ok, jpeg = cv2.imencode(
                ".jpg",
                image,
                [
                    int(
                        cv2.IMWRITE_JPEG_QUALITY
                    ),
                    int(
                        self._jpeg_quality
                    ),
                ],
            )


            if not ok:

                self.get_logger().warning(
                    "JPEG encoding failed"
                )

            else:

                fused_image = (
                    CompressedImage()
                )


                fused_image.header = (
                    message.header
                )


                fused_image.header.frame_id = (
                    frame_id
                )


                fused_image.format = (
                    "jpeg"
                )


                fused_image.data = (
                    jpeg.tobytes()
                )


                self._image_publisher.publish(
                    fused_image
                )


                jpeg_bytes = len(
                    fused_image.data
                )


                image_published = True


                self._last_fused_image_publish_monotonic = (
                    now_monotonic
                )


        # ----------------------------------------------------
        # Lightweight semantic stream:
        #
        # remains responsive on every processed frame.
        # ----------------------------------------------------

        self._frame_sequence += 1


        payload = {
            "schema_version":
                "humanoid.perception.fused.v1",

            "timestamp_unix":
                time.time(),

            "frame_sequence":
                self._frame_sequence,

            "frame_id":
                frame_id,

            "active_functions":
                active_functions,

            "overall_result":
                overall_result,

            "object_count":
                len(
                    objects
                ),

            "objects":
                objects,

            "detections":
                objects,

            "object_detections":
                objects,

            "face_recognition":
                semantics.get(
                    "face_recognition"
                ),

            "facial_expression":
                semantics.get(
                    "facial_expression"
                ),

            "action_recognition":
                semantics.get(
                    "action_recognition"
                ),

            "ocr":
                semantics.get(
                    "ocr"
                ),

            "apriltag":
                semantics.get(
                    "apriltag"
                ),

            "segmentation":
                semantics.get(
                    "segmentation"
                ),

            "image_topic":
                self._fused_image_topic,

            "result_topic":
                self._fused_result_topic,

            "single_visual_stream":
                True,

            "fused_image_period_sec":
                self._fused_image_period_sec,

            "image_published_this_cycle":
                image_published,
        }


        result_message = (
            String()
        )


        result_message.data = (
            json.dumps(
                payload,
                separators=(
                    ",",
                    ":",
                ),
                ensure_ascii=False,
            )
        )


        self._result_publisher.publish(
            result_message
        )


        if image_published:

            self.get_logger().info(
                "Fused image published: "
                f"sequence={self._frame_sequence}, "
                f"objects={len(objects)}, "
                f"jpeg_bytes={jpeg_bytes}, "
                "period_sec="
                f"{self._fused_image_period_sec:.3f}"
            )


def main(
    args=None,
):

    rclpy.init(
        args=args
    )


    node = (
        PerceptionFusionNode()
    )


    try:

        rclpy.spin(
            node
        )

    except KeyboardInterrupt:

        pass

    finally:

        node.destroy_node()

        rclpy.shutdown()


if __name__ == "__main__":

    main()
