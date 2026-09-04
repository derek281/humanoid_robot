#!/usr/bin/env python3

"""
ASIMOV v1 WBC Layer-04 candidate output boundary.

Layer 05-05.14

This node owns only the candidate-command publisher:

    /humanoid/control/effort_candidate

It NEVER publishes the final safe-controller command topic.

Output is disabled by default.

This node intentionally exposes a programmatic submit method;
the complete live runtime wiring is finalized in Layer 05-05.15.
"""

from __future__ import annotations

import math

import numpy as np

import rclpy

from rclpy.executors import (
    ExternalShutdownException,
)

from rclpy.node import Node

from rclpy.qos import (
    DurabilityPolicy,
    HistoryPolicy,
    QoSProfile,
    ReliabilityPolicy,
)

from std_msgs.msg import (
    Float64MultiArray,
)


ACTUATED_TORQUE_DIM = 23


class WbcCandidateOutputNode(Node):

    def __init__(self) -> None:

        super().__init__(
            "wbc_candidate_output_node"
        )

        self.declare_parameter(
            "candidate_topic",
            "/humanoid/control/effort_candidate",
        )

        self.declare_parameter(
            "candidate_output_enabled",
            False,
        )

        self.declare_parameter(
            "allow_nonzero_candidate",
            False,
        )

        self.declare_parameter(
            "zero_tolerance_nm",
            1.0e-12,
        )

        self._candidate_topic = str(
            self.get_parameter(
                "candidate_topic"
            ).value
        )

        self._candidate_output_enabled = bool(
            self.get_parameter(
                "candidate_output_enabled"
            ).value
        )

        self._allow_nonzero_candidate = bool(
            self.get_parameter(
                "allow_nonzero_candidate"
            ).value
        )

        self._zero_tolerance_nm = float(
            self.get_parameter(
                "zero_tolerance_nm"
            ).value
        )

        if (
            not math.isfinite(
                self._zero_tolerance_nm
            )
            or self._zero_tolerance_nm < 0.0
        ):
            raise ValueError(
                "zero_tolerance_nm must be "
                "finite and non-negative"
            )

        candidate_qos = QoSProfile(
            history=HistoryPolicy.KEEP_LAST,
            depth=10,
            reliability=(
                ReliabilityPolicy.RELIABLE
            ),
            durability=(
                DurabilityPolicy.VOLATILE
            ),
        )

        self._candidate_publisher = (
            self.create_publisher(
                Float64MultiArray,
                self._candidate_topic,
                candidate_qos,
            )
        )

        self._publish_count = 0

        self.get_logger().warning(
            "WBC candidate output boundary started: "
            f"topic={self._candidate_topic}, "
            f"enabled="
            f"{self._candidate_output_enabled}, "
            f"allow_nonzero="
            f"{self._allow_nonzero_candidate}. "
            "No final-controller publisher exists."
        )

    @property
    def publish_count(
        self,
    ) -> int:

        return self._publish_count

    def submit_candidate(
        self,
        effort,
    ) -> bool:

        if not self._candidate_output_enabled:

            return False

        vector = np.asarray(
            effort,
            dtype=float,
        ).reshape(-1)

        if vector.shape != (
            ACTUATED_TORQUE_DIM,
        ):

            return False

        if not np.all(
            np.isfinite(vector)
        ):

            return False

        nonzero = bool(
            np.any(
                np.abs(vector)
                >
                self._zero_tolerance_nm
            )
        )

        if (
            nonzero
            and not
            self._allow_nonzero_candidate
        ):

            return False

        message = Float64MultiArray()

        message.data = [
            float(value)
            for value in vector
        ]

        self._candidate_publisher.publish(
            message
        )

        self._publish_count += 1

        return True


def main(
    args=None,
) -> None:

    rclpy.init(
        args=args
    )

    node = (
        WbcCandidateOutputNode()
    )

    try:

        rclpy.spin(
            node
        )

    except (
        KeyboardInterrupt,
        ExternalShutdownException,
    ):

        pass

    finally:

        node.destroy_node()

        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":

    main()
