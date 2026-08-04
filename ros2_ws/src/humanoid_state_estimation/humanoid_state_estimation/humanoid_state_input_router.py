#!/usr/bin/env python3
"""Route one selected HumanoidState source to the canonical state topic."""

from __future__ import annotations

import copy
import json
import time
from typing import Dict, Optional

import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.qos import (
    DurabilityPolicy,
    HistoryPolicy,
    QoSProfile,
    ReliabilityPolicy,
)
from std_msgs.msg import String

from humanoid_control_msgs.msg import HumanoidState


class HumanoidStateInputRouter(Node):
    """Forward the configured source to the canonical state topic."""

    VALID_PROFILES = (
        "mujoco",
        "real",
    )

    def __init__(self) -> None:
        super().__init__(
            "humanoid_state_input_router"
        )

        self.declare_parameter(
            "input_profile",
            "mujoco",
        )

        self.declare_parameter(
            "mujoco_state_topic",
            "/humanoid/state/synchronized/mujoco",
        )

        self.declare_parameter(
            "real_state_topic",
            "/humanoid/state/synchronized/real",
        )

        self.declare_parameter(
            "canonical_state_topic",
            "/humanoid/state/synchronized",
        )

        self.declare_parameter(
            "status_topic",
            "/humanoid/state/input_router_status",
        )

        self.declare_parameter(
            "source_timeout_sec",
            0.750,
        )

        self.declare_parameter(
            "startup_grace_sec",
            2.000,
        )

        self.declare_parameter(
            "check_period_sec",
            0.050,
        )

        self.input_profile = str(
            self.get_parameter(
                "input_profile"
            ).value
        ).strip().lower()

        self.mujoco_state_topic = str(
            self.get_parameter(
                "mujoco_state_topic"
            ).value
        )

        self.real_state_topic = str(
            self.get_parameter(
                "real_state_topic"
            ).value
        )

        self.canonical_state_topic = str(
            self.get_parameter(
                "canonical_state_topic"
            ).value
        )

        self.status_topic = str(
            self.get_parameter(
                "status_topic"
            ).value
        )

        self.source_timeout_sec = float(
            self.get_parameter(
                "source_timeout_sec"
            ).value
        )

        self.startup_grace_sec = float(
            self.get_parameter(
                "startup_grace_sec"
            ).value
        )

        self.check_period_sec = float(
            self.get_parameter(
                "check_period_sec"
            ).value
        )

        self._validate_configuration()

        self.start_monotonic = time.monotonic()

        self.output_sequence = 0
        self.output_count = 0

        self.source_counts: Dict[str, int] = {
            "mujoco": 0,
            "real": 0,
        }

        self.last_source_receipt: Dict[
            str,
            Optional[float],
        ] = {
            "mujoco": None,
            "real": None,
        }

        self.router_state = "STARTING"

        source_qos = QoSProfile(
            history=HistoryPolicy.KEEP_LAST,
            depth=20,
            reliability=ReliabilityPolicy.BEST_EFFORT,
            durability=DurabilityPolicy.VOLATILE,
        )

        canonical_qos = QoSProfile(
            history=HistoryPolicy.KEEP_LAST,
            depth=20,
            reliability=ReliabilityPolicy.RELIABLE,
            durability=DurabilityPolicy.VOLATILE,
        )

        status_qos = QoSProfile(
            history=HistoryPolicy.KEEP_LAST,
            depth=1,
            reliability=ReliabilityPolicy.RELIABLE,
            durability=DurabilityPolicy.TRANSIENT_LOCAL,
        )

        self.canonical_publisher = self.create_publisher(
            HumanoidState,
            self.canonical_state_topic,
            canonical_qos,
        )

        self.status_publisher = self.create_publisher(
            String,
            self.status_topic,
            status_qos,
        )

        self.mujoco_subscription = self.create_subscription(
            HumanoidState,
            self.mujoco_state_topic,
            lambda message: self._source_callback(
                "mujoco",
                message,
            ),
            source_qos,
        )

        self.real_subscription = self.create_subscription(
            HumanoidState,
            self.real_state_topic,
            lambda message: self._source_callback(
                "real",
                message,
            ),
            source_qos,
        )

        self.status_timer = self.create_timer(
            self.check_period_sec,
            self._status_timer_callback,
        )

        self.get_logger().info(
            "HUMANOID_STATE_INPUT_ROUTER STARTED: "
            f"profile={self.input_profile} "
            f"mujoco_input={self.mujoco_state_topic} "
            f"real_input={self.real_state_topic} "
            f"canonical_output={self.canonical_state_topic}"
        )

    def _validate_configuration(self) -> None:
        """Validate router parameters."""

        if self.input_profile not in self.VALID_PROFILES:
            raise ValueError(
                "input_profile must be mujoco or real."
            )

        for name, value in (
            (
                "mujoco_state_topic",
                self.mujoco_state_topic,
            ),
            (
                "real_state_topic",
                self.real_state_topic,
            ),
            (
                "canonical_state_topic",
                self.canonical_state_topic,
            ),
            (
                "status_topic",
                self.status_topic,
            ),
        ):
            if not value.strip():
                raise ValueError(
                    f"{name} must not be empty."
                )

        if self.source_timeout_sec <= 0.0:
            raise ValueError(
                "source_timeout_sec must be positive."
            )

        if self.startup_grace_sec < 0.0:
            raise ValueError(
                "startup_grace_sec must not be negative."
            )

        if self.check_period_sec <= 0.0:
            raise ValueError(
                "check_period_sec must be positive."
            )

    def _source_callback(
        self,
        source_name: str,
        message: HumanoidState,
    ) -> None:
        """Receive a source-specific state message."""

        now = time.monotonic()

        self.source_counts[source_name] += 1
        self.last_source_receipt[source_name] = now

        if source_name != self.input_profile:
            return

        output = copy.deepcopy(
            message
        )

        output.sequence = int(
            self.output_sequence
        )

        self.canonical_publisher.publish(
            output
        )

        self.output_sequence += 1
        self.output_count += 1

        expected_state = (
            "ACTIVE_MUJOCO"
            if source_name == "mujoco"
            else "ACTIVE_REAL"
        )

        if self.router_state != expected_state:
            self.router_state = expected_state

            self.get_logger().info(
                "INPUT_ROUTER ACTIVE: "
                f"selected_source={source_name}"
            )

    def _selected_source_age(
        self,
        now: float,
    ) -> Optional[float]:
        """Return the selected source receipt age."""

        receipt_time = self.last_source_receipt[
            self.input_profile
        ]

        if receipt_time is None:
            return None

        return max(
            0.0,
            now - receipt_time,
        )

    def _status_timer_callback(self) -> None:
        """Publish router state and freshness."""

        now = time.monotonic()

        source_age_sec = self._selected_source_age(
            now
        )

        elapsed_sec = (
            now - self.start_monotonic
        )

        if source_age_sec is None:
            if elapsed_sec <= self.startup_grace_sec:
                self.router_state = "STARTING"
            else:
                self.router_state = "STALE"

        elif source_age_sec > self.source_timeout_sec:
            self.router_state = "STALE"

        else:
            self.router_state = (
                "ACTIVE_MUJOCO"
                if self.input_profile == "mujoco"
                else "ACTIVE_REAL"
            )

        payload = {
            "automatic_failover_enabled": False,
            "fallback_active": False,
            "mujoco_input_count": (
                self.source_counts["mujoco"]
            ),
            "output_count": self.output_count,
            "profile": self.input_profile,
            "real_input_count": (
                self.source_counts["real"]
            ),
            "router_state": self.router_state,
            "selected_source": self.input_profile,
            "source_age_sec": (
                None
                if source_age_sec is None
                else round(
                    source_age_sec,
                    6,
                )
            ),
            "source_timeout_sec": (
                self.source_timeout_sec
            ),
        }

        status = String()

        status.data = json.dumps(
            payload,
            sort_keys=True,
            separators=(
                ",",
                ":",
            ),
        )

        self.status_publisher.publish(
            status
        )


def main(
    args: Optional[list[str]] = None,
) -> None:
    """Run the state input router."""

    rclpy.init(
        args=args
    )

    node: Optional[
        HumanoidStateInputRouter
    ] = None

    try:
        node = HumanoidStateInputRouter()

        rclpy.spin(
            node
        )

    except (
        KeyboardInterrupt,
        ExternalShutdownException,
    ):
        pass

    finally:
        if node is not None:
            node.get_logger().info(
                "Shutting down humanoid "
                "state input router"
            )

            node.destroy_node()

        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()