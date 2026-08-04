#!/usr/bin/env python3
"""Layer 03 pipeline watchdog for state streams and unique root TF edges."""

from __future__ import annotations

import time
from typing import Dict

import rclpy
from diagnostic_msgs.msg import DiagnosticStatus
from humanoid_control_msgs.msg import (
    ContactState,
    FloatingBaseState,
    HumanoidState,
)
from nav_msgs.msg import Odometry
from rclpy.node import Node
from sensor_msgs.msg import JointState
from tf2_msgs.msg import TFMessage

from .common import (
    best_effort_qos,
    diagnostic_array,
    reliable_qos,
    spin_node,
)


class HumanoidPipelineWatchdog(Node):
    """Supervise required streams without publishing commands."""

    def __init__(self) -> None:
        super().__init__("humanoid_pipeline_watchdog")

        self.declare_parameter("stream_timeout_sec", 0.75)
        self.declare_parameter("startup_grace_sec", 3.0)
        self.declare_parameter("diagnostics_topic", "/diagnostics")

        self._start_monotonic = time.monotonic()
        self._receipts: Dict[str, float] = {}
        self._tf_receipts: Dict[str, float] = {}

        self._diagnostics_publisher = self.create_publisher(
            __import__(
                "diagnostic_msgs.msg",
                fromlist=["DiagnosticArray"],
            ).DiagnosticArray,
            str(self.get_parameter("diagnostics_topic").value),
            reliable_qos(10),
        )

        self.create_subscription(
            HumanoidState,
            "/humanoid/state/synchronized",
            lambda message: self._record("canonical_state"),
            reliable_qos(10),
        )
        self.create_subscription(
            JointState,
            "/humanoid/state/joint_states_validated",
            lambda message: self._record("validated_joint_state"),
            best_effort_qos(10),
        )
        self.create_subscription(
            FloatingBaseState,
            "/humanoid/state/floating_base",
            lambda message: self._record("floating_base"),
            reliable_qos(10),
        )
        self.create_subscription(
            Odometry,
            "/odom",
            lambda message: self._record("odom"),
            reliable_qos(10),
        )
        self.create_subscription(
            ContactState,
            "/humanoid/state/contact",
            lambda message: self._record("contact"),
            reliable_qos(10),
        )
        self.create_subscription(
            TFMessage,
            "/tf",
            self._on_tf,
            best_effort_qos(100),
        )

        self.create_timer(1.0, self._publish_status)

        self.get_logger().info(
            "HUMANOID_PIPELINE_WATCHDOG STARTED: "
            "required_stream_count=5 required_root_tf_pair_count=2"
        )

    def _record(self, name: str) -> None:
        """Record one local receipt time."""

        self._receipts[name] = time.monotonic()

    def _on_tf(self, message: TFMessage) -> None:
        """Record the two uniquely owned root transform edges."""

        now = time.monotonic()

        for transform in message.transforms:
            pair = (
                f"{transform.header.frame_id}"
                f"->{transform.child_frame_id}"
            )

            if pair in {
                "odom->base_footprint",
                "base_footprint->pelvis_link",
            }:
                self._tf_receipts[pair] = now

    def _publish_status(self) -> None:
        """Publish one consolidated health decision."""

        now = time.monotonic()
        timeout = float(
            self.get_parameter("stream_timeout_sec").value
        )
        grace = float(
            self.get_parameter("startup_grace_sec").value
        )

        required_streams = (
            "canonical_state",
            "validated_joint_state",
            "floating_base",
            "odom",
            "contact",
        )
        required_tf = (
            "odom->base_footprint",
            "base_footprint->pelvis_link",
        )

        stale_streams = [
            name
            for name in required_streams
            if name not in self._receipts
            or now - self._receipts[name] > timeout
        ]
        stale_tf = [
            name
            for name in required_tf
            if name not in self._tf_receipts
            or now - self._tf_receipts[name] > timeout
        ]

        in_grace = now - self._start_monotonic <= grace

        if not stale_streams and not stale_tf:
            level = DiagnosticStatus.OK
            message = "HEALTHY"
        elif in_grace:
            level = DiagnosticStatus.WARN
            message = "STARTUP_GRACE"
        else:
            level = DiagnosticStatus.ERROR
            message = "PIPELINE_INCOMPLETE"

        self._diagnostics_publisher.publish(
            diagnostic_array(
                stamp=self.get_clock().now().to_msg(),
                name="layer03/pipeline_watchdog",
                level=level,
                message=message,
                values={
                    "stale_streams": ",".join(stale_streams) or "none",
                    "stale_root_tf": ",".join(stale_tf) or "none",
                    "required_stream_count": len(required_streams),
                    "required_root_tf_count": len(required_tf),
                },
            )
        )


def main(args=None) -> None:
    """Run the Layer 03 watchdog."""

    rclpy.init(args=args)
    spin_node(HumanoidPipelineWatchdog())


if __name__ == "__main__":
    main()
