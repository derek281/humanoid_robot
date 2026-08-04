#!/usr/bin/env python3
"""Profiled Layer 03 canonical-state input router.

The router is the only publisher of ``/humanoid/state/synchronized`` in this
repair architecture. MuJoCo and real-hardware producers publish to separate
profile topics. This prevents duplicate canonical publishers and permits a
controlled hardware transition without changing downstream nodes.
"""

from __future__ import annotations

import copy
import time
from typing import Optional

import rclpy
from diagnostic_msgs.msg import DiagnosticStatus
from humanoid_control_msgs.msg import HumanoidState
from rclpy.node import Node

from .common import (
    diagnostic_array,
    reliable_qos,
    safe_set,
    spin_node,
)


class HumanoidStateInputRouter(Node):
    """Route one selected source profile to the canonical state topic."""

    VALID_PROFILES = {"mujoco", "real", "auto_failover"}

    def __init__(self) -> None:
        super().__init__("humanoid_state_input_router")

        self.declare_parameter("input_profile", "mujoco")
        self.declare_parameter(
            "mujoco_input_topic",
            "/humanoid/state/synchronized/mujoco",
        )
        self.declare_parameter(
            "real_input_topic",
            "/humanoid/state/synchronized/real",
        )
        self.declare_parameter(
            "output_topic",
            "/humanoid/state/synchronized",
        )
        self.declare_parameter("source_timeout_sec", 0.75)
        self.declare_parameter("prefer_real_in_auto", True)
        self.declare_parameter("diagnostics_topic", "/diagnostics")

        profile = str(self.get_parameter("input_profile").value)

        if profile not in self.VALID_PROFILES:
            raise ValueError(
                f"input_profile must be one of {sorted(self.VALID_PROFILES)}"
            )

        self._profile = profile
        self._sequence = 0
        self._last_mujoco_monotonic: Optional[float] = None
        self._last_real_monotonic: Optional[float] = None
        self._active_source = "none"
        self._published = 0

        self._publisher = self.create_publisher(
            HumanoidState,
            str(self.get_parameter("output_topic").value),
            reliable_qos(10),
        )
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
            str(self.get_parameter("mujoco_input_topic").value),
            lambda message: self._on_source("mujoco", message),
            reliable_qos(10),
        )
        self.create_subscription(
            HumanoidState,
            str(self.get_parameter("real_input_topic").value),
            lambda message: self._on_source("real", message),
            reliable_qos(10),
        )

        self.create_timer(1.0, self._publish_diagnostics)

        self.get_logger().info(
            "LAYER03 REPAIR INPUT ROUTER STARTED: "
            f"profile={self._profile} "
            f"output={self.get_parameter('output_topic').value}"
        )

    def _source_is_selected(self, source: str) -> bool:
        """Return whether this source currently owns canonical output."""

        if self._profile in {"mujoco", "real"}:
            return source == self._profile

        now = time.monotonic()
        timeout = float(
            self.get_parameter("source_timeout_sec").value
        )
        real_fresh = (
            self._last_real_monotonic is not None
            and now - self._last_real_monotonic <= timeout
        )
        mujoco_fresh = (
            self._last_mujoco_monotonic is not None
            and now - self._last_mujoco_monotonic <= timeout
        )
        prefer_real = bool(
            self.get_parameter("prefer_real_in_auto").value
        )

        if prefer_real and real_fresh:
            return source == "real"

        if mujoco_fresh:
            return source == "mujoco"

        return source == "real" and real_fresh

    def _on_source(
        self,
        source: str,
        message: HumanoidState,
    ) -> None:
        """Record receipt and publish only the selected profile."""

        now = time.monotonic()

        if source == "mujoco":
            self._last_mujoco_monotonic = now
        else:
            self._last_real_monotonic = now

        if not self._source_is_selected(source):
            return

        output = copy.deepcopy(message)
        safe_set(output, "sequence", int(self._sequence))

        self._publisher.publish(output)
        self._sequence = (self._sequence + 1) & 0xFFFFFFFFFFFFFFFF
        self._active_source = source
        self._published += 1

    def _publish_diagnostics(self) -> None:
        """Report selected profile and publication continuity."""

        level = (
            DiagnosticStatus.OK
            if self._active_source != "none"
            else DiagnosticStatus.WARN
        )

        self._diagnostics_publisher.publish(
            diagnostic_array(
                stamp=self.get_clock().now().to_msg(),
                name="layer03/state_input_router",
                level=level,
                message=(
                    "HEALTHY"
                    if level == DiagnosticStatus.OK
                    else "WAITING_FOR_SELECTED_SOURCE"
                ),
                values={
                    "configured_profile": self._profile,
                    "active_source": self._active_source,
                    "published": self._published,
                },
            )
        )


def main(args=None) -> None:
    """Run the profiled state router."""

    rclpy.init(args=args)
    spin_node(HumanoidStateInputRouter())


if __name__ == "__main__":
    main()
