#!/usr/bin/env python3
"""Monitor the compact Layer 03-03 runtime pipeline.

Required streams:

1. canonical HumanoidState;
2. FloatingBaseState;
3. Odometry;
4. odom -> base_footprint TF;
5. base_footprint -> pelvis_link TF.

Health states:

    STARTING
    HEALTHY
    STALE
    RECOVERING
"""

from __future__ import annotations

import json
import time
from typing import Dict, List, Optional, Tuple

import rclpy
from diagnostic_msgs.msg import (
    DiagnosticArray,
    DiagnosticStatus,
    KeyValue,
)
from nav_msgs.msg import Odometry
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.qos import (
    DurabilityPolicy,
    HistoryPolicy,
    QoSProfile,
    ReliabilityPolicy,
)
from std_msgs.msg import String
from tf2_msgs.msg import TFMessage

from humanoid_control_msgs.msg import (
    FloatingBaseState,
    HumanoidState,
)


TfPair = Tuple[
    str,
    str,
]


class HumanoidPipelineWatchdog(Node):
    """Monitor Layer 03-03 streams and root TF edges."""

    HEALTH_CODES = {
        "STARTING": 10,
        "HEALTHY": 20,
        "STALE": 30,
        "RECOVERING": 40,
    }

    def __init__(self) -> None:
        super().__init__(
            "humanoid_pipeline_watchdog"
        )

        self.declare_parameter(
            "canonical_state_topic",
            "/humanoid/state/synchronized",
        )

        self.declare_parameter(
            "floating_base_state_topic",
            "/humanoid/state/floating_base",
        )

        self.declare_parameter(
            "odometry_topic",
            "/odom",
        )

        self.declare_parameter(
            "tf_topic",
            "/tf",
        )

        self.declare_parameter(
            "health_topic",
            "/humanoid/state/pipeline_health",
        )

        self.declare_parameter(
            "check_period_sec",
            0.050,
        )

        self.declare_parameter(
            "startup_grace_sec",
            3.000,
        )

        self.declare_parameter(
            "source_timeout_sec",
            0.750,
        )

        self.declare_parameter(
            "output_timeout_sec",
            0.750,
        )

        self.declare_parameter(
            "recovery_check_count",
            10,
        )

        self.declare_parameter(
            "odom_frame_id",
            "odom",
        )

        self.declare_parameter(
            "base_footprint_frame_id",
            "base_footprint",
        )

        self.declare_parameter(
            "pelvis_frame_id",
            "pelvis_link",
        )

        self.canonical_state_topic = str(
            self.get_parameter(
                "canonical_state_topic"
            ).value
        )

        self.floating_base_state_topic = str(
            self.get_parameter(
                "floating_base_state_topic"
            ).value
        )

        self.odometry_topic = str(
            self.get_parameter(
                "odometry_topic"
            ).value
        )

        self.tf_topic = str(
            self.get_parameter(
                "tf_topic"
            ).value
        )

        self.health_topic = str(
            self.get_parameter(
                "health_topic"
            ).value
        )

        self.check_period_sec = float(
            self.get_parameter(
                "check_period_sec"
            ).value
        )

        self.startup_grace_sec = float(
            self.get_parameter(
                "startup_grace_sec"
            ).value
        )

        self.source_timeout_sec = float(
            self.get_parameter(
                "source_timeout_sec"
            ).value
        )

        self.output_timeout_sec = float(
            self.get_parameter(
                "output_timeout_sec"
            ).value
        )

        self.recovery_check_count = int(
            self.get_parameter(
                "recovery_check_count"
            ).value
        )

        self.odom_frame_id = str(
            self.get_parameter(
                "odom_frame_id"
            ).value
        )

        self.base_footprint_frame_id = str(
            self.get_parameter(
                "base_footprint_frame_id"
            ).value
        )

        self.pelvis_frame_id = str(
            self.get_parameter(
                "pelvis_frame_id"
            ).value
        )

        self._validate_configuration()

        self.start_monotonic = time.monotonic()

        self.health_state = "STARTING"
        self.recovery_checks = 0

        self.last_receipt: Dict[
            str,
            Optional[float],
        ] = {
            "canonical_state": None,
            "floating_base_state": None,
            "odometry": None,
        }

        self.last_validity = {
            "canonical_state": False,
            "floating_base_state": False,
        }

        self.required_tf_pairs: Tuple[
            TfPair,
            ...,
        ] = (
            (
                self.odom_frame_id,
                self.base_footprint_frame_id,
            ),
            (
                self.base_footprint_frame_id,
                self.pelvis_frame_id,
            ),
        )

        self.last_tf_receipt: Dict[
            TfPair,
            Optional[float],
        ] = {
            pair: None
            for pair in self.required_tf_pairs
        }

        reliable_qos = QoSProfile(
            history=HistoryPolicy.KEEP_LAST,
            depth=20,
            reliability=ReliabilityPolicy.RELIABLE,
            durability=DurabilityPolicy.VOLATILE,
        )

        tf_qos = QoSProfile(
            history=HistoryPolicy.KEEP_LAST,
            depth=100,
            reliability=ReliabilityPolicy.BEST_EFFORT,
            durability=DurabilityPolicy.VOLATILE,
        )

        health_qos = QoSProfile(
            history=HistoryPolicy.KEEP_LAST,
            depth=1,
            reliability=ReliabilityPolicy.RELIABLE,
            durability=DurabilityPolicy.TRANSIENT_LOCAL,
        )

        self.health_publisher = self.create_publisher(
            String,
            self.health_topic,
            health_qos,
        )

        self.diagnostics_publisher = self.create_publisher(
            DiagnosticArray,
            "/diagnostics",
            reliable_qos,
        )

        self.canonical_subscription = self.create_subscription(
            HumanoidState,
            self.canonical_state_topic,
            self._canonical_state_callback,
            reliable_qos,
        )

        self.floating_subscription = self.create_subscription(
            FloatingBaseState,
            self.floating_base_state_topic,
            self._floating_base_callback,
            reliable_qos,
        )

        self.odometry_subscription = self.create_subscription(
            Odometry,
            self.odometry_topic,
            self._odometry_callback,
            reliable_qos,
        )

        self.tf_subscription = self.create_subscription(
            TFMessage,
            self.tf_topic,
            self._tf_callback,
            tf_qos,
        )

        self.check_timer = self.create_timer(
            self.check_period_sec,
            self._check_timer_callback,
        )

        self.get_logger().info(
            "HUMANOID_PIPELINE_WATCHDOG STARTED: "
            "required_stream_count=5 "
            "required_tf_pair_count=2"
        )

    def _validate_configuration(self) -> None:
        """Validate watchdog timing and frame parameters."""

        if self.check_period_sec <= 0.0:
            raise ValueError(
                "check_period_sec must be positive."
            )

        if self.startup_grace_sec < 0.0:
            raise ValueError(
                "startup_grace_sec must not be negative."
            )

        if self.source_timeout_sec <= 0.0:
            raise ValueError(
                "source_timeout_sec must be positive."
            )

        if self.output_timeout_sec <= 0.0:
            raise ValueError(
                "output_timeout_sec must be positive."
            )

        if self.recovery_check_count <= 0:
            raise ValueError(
                "recovery_check_count must be positive."
            )

        for frame_name, frame_value in (
            (
                "odom_frame_id",
                self.odom_frame_id,
            ),
            (
                "base_footprint_frame_id",
                self.base_footprint_frame_id,
            ),
            (
                "pelvis_frame_id",
                self.pelvis_frame_id,
            ),
        ):
            if not frame_value.strip():
                raise ValueError(
                    f"{frame_name} must not be empty."
                )

    def _canonical_state_callback(
        self,
        message: HumanoidState,
    ) -> None:
        """Record canonical-state freshness and validity."""

        self.last_receipt[
            "canonical_state"
        ] = time.monotonic()

        self.last_validity[
            "canonical_state"
        ] = bool(
            message.synchronized
            and message.joint_state_valid
            and message.imu_valid
        )

    def _floating_base_callback(
        self,
        message: FloatingBaseState,
    ) -> None:
        """Record floating-base freshness and validity."""

        self.last_receipt[
            "floating_base_state"
        ] = time.monotonic()

        self.last_validity[
            "floating_base_state"
        ] = bool(
            message.timing_valid
            and message.orientation_valid
        )

    def _odometry_callback(
        self,
        _message: Odometry,
    ) -> None:
        """Record odometry freshness."""

        self.last_receipt[
            "odometry"
        ] = time.monotonic()

    def _tf_callback(
        self,
        message: TFMessage,
    ) -> None:
        """Record required dynamic TF edges."""

        now = time.monotonic()

        for transform in message.transforms:
            pair = (
                transform.header.frame_id,
                transform.child_frame_id,
            )

            if pair in self.last_tf_receipt:
                self.last_tf_receipt[pair] = now

    @staticmethod
    def _age(
        now: float,
        receipt_time: Optional[float],
    ) -> Optional[float]:
        """Calculate receipt age."""

        if receipt_time is None:
            return None

        return max(
            0.0,
            now - receipt_time,
        )

    def _calculate_faults(
        self,
        now: float,
    ) -> List[Dict[str, str]]:
        """Calculate all current pipeline faults."""

        faults: List[
            Dict[str, str]
        ] = []

        stream_contracts = (
            (
                "canonical_state",
                self.source_timeout_sec,
                "E1001",
                "canonical HumanoidState",
            ),
            (
                "floating_base_state",
                self.output_timeout_sec,
                "E1002",
                "FloatingBaseState",
            ),
            (
                "odometry",
                self.output_timeout_sec,
                "E1003",
                "Odometry",
            ),
        )

        for (
            stream_key,
            timeout_sec,
            fault_code,
            display_name,
        ) in stream_contracts:
            age_sec = self._age(
                now,
                self.last_receipt[
                    stream_key
                ],
            )

            if age_sec is None:
                faults.append(
                    {
                        "code": fault_code,
                        "reason": (
                            f"{display_name} missing"
                        ),
                    }
                )

            elif age_sec > timeout_sec:
                faults.append(
                    {
                        "code": fault_code,
                        "reason": (
                            f"{display_name} stale: "
                            f"age={age_sec:.6f}"
                        ),
                    }
                )

        if (
            self.last_receipt[
                "canonical_state"
            ]
            is not None
            and not self.last_validity[
                "canonical_state"
            ]
        ):
            faults.append(
                {
                    "code": "E1101",
                    "reason": (
                        "canonical HumanoidState invalid"
                    ),
                }
            )

        if (
            self.last_receipt[
                "floating_base_state"
            ]
            is not None
            and not self.last_validity[
                "floating_base_state"
            ]
        ):
            faults.append(
                {
                    "code": "E1102",
                    "reason": (
                        "FloatingBaseState invalid"
                    ),
                }
            )

        tf_fault_codes = {
            (
                self.odom_frame_id,
                self.base_footprint_frame_id,
            ): "E1091",
            (
                self.base_footprint_frame_id,
                self.pelvis_frame_id,
            ): "E1092",
        }

        for pair in self.required_tf_pairs:
            age_sec = self._age(
                now,
                self.last_tf_receipt[
                    pair
                ],
            )

            parent_frame, child_frame = pair

            if age_sec is None:
                faults.append(
                    {
                        "code": (
                            tf_fault_codes[pair]
                        ),
                        "reason": (
                            f"TF missing: "
                            f"{parent_frame}"
                            "->"
                            f"{child_frame}"
                        ),
                    }
                )

            elif age_sec > self.output_timeout_sec:
                faults.append(
                    {
                        "code": (
                            tf_fault_codes[pair]
                        ),
                        "reason": (
                            f"TF stale: "
                            f"{parent_frame}"
                            "->"
                            f"{child_frame} "
                            f"age={age_sec:.6f}"
                        ),
                    }
                )

        return faults

    def _update_health_state(
        self,
        faults_present: bool,
        elapsed_sec: float,
    ) -> None:
        """Update the watchdog state machine."""

        if self.health_state == "STARTING":
            if not faults_present:
                self.health_state = "HEALTHY"

            elif elapsed_sec > self.startup_grace_sec:
                self.health_state = "STALE"

        elif self.health_state == "HEALTHY":
            if faults_present:
                self.health_state = "STALE"

        elif self.health_state == "STALE":
            if not faults_present:
                self.health_state = "RECOVERING"
                self.recovery_checks = 1

        elif self.health_state == "RECOVERING":
            if faults_present:
                self.health_state = "STALE"
                self.recovery_checks = 0

            else:
                self.recovery_checks += 1

                if (
                    self.recovery_checks
                    >= self.recovery_check_count
                ):
                    self.health_state = "HEALTHY"
                    self.recovery_checks = 0

    def _diagnostic_level(self) -> int:
        """Return the standard diagnostic level."""

        if self.health_state == "HEALTHY":
            return DiagnosticStatus.OK

        if self.health_state == "STALE":
            return DiagnosticStatus.ERROR

        return DiagnosticStatus.WARN

    def _publish_health(
        self,
        faults: List[Dict[str, str]],
    ) -> None:
        """Publish compact JSON and standard diagnostics."""

        fault_codes = [
            fault["code"]
            for fault in faults
        ]

        payload = {
            "state": self.health_state,
            "health_code": self.HEALTH_CODES[
                self.health_state
            ],
            "fault_count": len(
                faults
            ),
            "fault_codes": fault_codes,
            "required_stream_count": 5,
            "required_tf_pair_count": 2,
            "recovery_checks": self.recovery_checks,
        }

        health_message = String()

        health_message.data = json.dumps(
            payload,
            sort_keys=True,
            separators=(
                ",",
                ":",
            ),
        )

        self.health_publisher.publish(
            health_message
        )

        diagnostic_array = DiagnosticArray()

        diagnostic_array.header.stamp = (
            self.get_clock()
            .now()
            .to_msg()
        )

        diagnostic_status = DiagnosticStatus()

        diagnostic_status.level = (
            self._diagnostic_level()
        )

        diagnostic_status.name = (
            "humanoid_state_pipeline"
        )

        diagnostic_status.message = (
            self.health_state
        )

        diagnostic_status.hardware_id = (
            "asimov_v1"
        )

        diagnostic_status.values = [
            KeyValue(
                key="health_code",
                value=str(
                    self.HEALTH_CODES[
                        self.health_state
                    ]
                ),
            ),
            KeyValue(
                key="fault_count",
                value=str(
                    len(
                        faults
                    )
                ),
            ),
            KeyValue(
                key="fault_codes",
                value=",".join(
                    fault_codes
                ),
            ),
            KeyValue(
                key="required_stream_count",
                value="5",
            ),
            KeyValue(
                key="required_tf_pair_count",
                value="2",
            ),
        ]

        diagnostic_array.status = [
            diagnostic_status
        ]

        self.diagnostics_publisher.publish(
            diagnostic_array
        )

    def _check_timer_callback(self) -> None:
        """Evaluate the complete compact pipeline."""

        now = time.monotonic()

        elapsed_sec = (
            now - self.start_monotonic
        )

        faults = self._calculate_faults(
            now
        )

        previous_state = (
            self.health_state
        )

        self._update_health_state(
            faults_present=bool(
                faults
            ),
            elapsed_sec=elapsed_sec,
        )

        if (
            self.health_state
            != previous_state
        ):
            self.get_logger().info(
                "PIPELINE_WATCHDOG STATE: "
                f"{previous_state}"
                "->"
                f"{self.health_state} "
                f"fault_count={len(faults)}"
            )

        self._publish_health(
            faults
        )


def main(
    args: Optional[list[str]] = None,
) -> None:
    """Run the compact pipeline watchdog."""

    rclpy.init(
        args=args
    )

    node: Optional[
        HumanoidPipelineWatchdog
    ] = None

    try:
        node = HumanoidPipelineWatchdog()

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
                "pipeline watchdog"
            )

            node.destroy_node()

        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()