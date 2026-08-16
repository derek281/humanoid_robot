#!/usr/bin/env python3

from __future__ import annotations

import json
import math
import sys
import time
from pathlib import Path
from typing import Any, Callable, Optional

import rclpy
from ament_index_python.packages import get_package_share_directory
from humanoid_control_msgs.msg import HumanoidState
from rclpy.node import Node
from std_msgs.msg import String


STATUS_UNKNOWN = 0
STATUS_OK = 1
STATUS_WARNING = 2
STATUS_VIOLATION = 3
STATUS_INVALID = 4


class JointLimitFaultInjectionTest(Node):
    """Deterministic isolated test for the passive joint-limit checker."""

    def __init__(self) -> None:
        super().__init__("joint_limit_fault_injection_test")

        self._state_topic = "/test/humanoid/state/synchronized"
        self._status_topic = (
            "/test/humanoid/safety/joint_limit_status"
        )

        self._publisher = self.create_publisher(
            HumanoidState,
            self._state_topic,
            10,
        )

        self.create_subscription(
            String,
            self._status_topic,
            self._on_status,
            10,
        )

        self._latest_status: Optional[dict[str, Any]] = None
        self._source_sequence = 0
        self._failures: list[str] = []

        self._joint_records = self._load_contract()

        self._canonical_names = [
            record["name"]
            for record in self._joint_records
        ]

        self._healthy_positions = [
            (
                record["lower"]
                + record["upper"]
            )
            / 2.0
            for record in self._joint_records
        ]

        self._zero_velocities = [
            0.0
            for _ in self._joint_records
        ]

        self._target_index = self._choose_target_joint()

        target = self._joint_records[
            self._target_index
        ]

        self.get_logger().info(
            "Boundary-test joint: "
            f"{target['name']} "
            f"[{target['lower']:.6f}, "
            f"{target['upper']:.6f}]"
        )

    def _load_contract(self) -> list[dict[str, Any]]:
        contract_path = (
            Path(
                get_package_share_directory(
                    "humanoid_description"
                )
            )
            / "config"
            / "asimov_urdf_joint_frame_contract.json"
        )

        document = json.loads(
            contract_path.read_text(
                encoding="utf-8"
            )
        )

        if document.get("valid") is not True:
            raise RuntimeError(
                "Canonical contract valid flag is false."
            )

        joints = document.get("joints", [])

        if len(joints) != 25:
            raise RuntimeError(
                f"Expected 25 joints, received {len(joints)}."
            )

        records: list[dict[str, Any]] = []

        for joint in joints:
            limit = joint["position_limit"]

            if limit.get("limited") is not True:
                raise RuntimeError(
                    "Layer 04-02 expects all 25 joints "
                    "to have finite position limits."
                )

            records.append(
                {
                    "sequence": int(
                        joint["sequence_index"]
                    ),
                    "name": str(
                        joint["joint_name"]
                    ),
                    "lower": float(
                        limit["lower_rad"]
                    ),
                    "upper": float(
                        limit["upper_rad"]
                    ),
                }
            )

        records.sort(
            key=lambda record: record["sequence"]
        )

        return records

    def _choose_target_joint(self) -> int:
        for index, record in enumerate(
            self._joint_records
        ):
            span = (
                record["upper"]
                - record["lower"]
            )

            if span >= 0.2:
                return index

        raise RuntimeError(
            "No suitable joint exists for boundary testing."
        )

    def _on_status(self, message: String) -> None:
        try:
            self._latest_status = json.loads(
                message.data
            )
        except json.JSONDecodeError:
            self._latest_status = {
                "decode_error": True,
                "raw": message.data,
            }

    def _spin_for(self, duration_sec: float) -> None:
        deadline = time.monotonic() + duration_sec

        while (
            rclpy.ok()
            and time.monotonic() < deadline
        ):
            rclpy.spin_once(
                self,
                timeout_sec=0.02,
            )

    def _publish_state(
        self,
        names: list[str],
        positions: list[float],
        velocities: list[float],
        *,
        joint_state_valid: bool = True,
        synchronized: bool = True,
    ) -> None:
        self._source_sequence += 1

        message = HumanoidState()

        message.sequence = self._source_sequence
        message.joint_names = names
        message.position = positions
        message.velocity = velocities

        message.joint_state_valid = (
            joint_state_valid
        )

        message.imu_valid = True
        message.synchronized = synchronized

        self._publisher.publish(message)

    def _wait_for_status(
        self,
        predicate: Callable[
            [dict[str, Any]],
            bool,
        ],
        *,
        timeout_sec: float,
        publish_callback: Optional[
            Callable[[], None]
        ] = None,
    ) -> Optional[dict[str, Any]]:
        baseline_sequence = -1

        if self._latest_status is not None:
            baseline_sequence = int(
                self._latest_status.get(
                    "output_sequence",
                    -1,
                )
            )

        deadline = time.monotonic() + timeout_sec
        next_publish_time = 0.0

        while (
            rclpy.ok()
            and time.monotonic() < deadline
        ):
            now = time.monotonic()

            if (
                publish_callback is not None
                and now >= next_publish_time
            ):
                publish_callback()
                next_publish_time = now + 0.02

            rclpy.spin_once(
                self,
                timeout_sec=0.02,
            )

            status = self._latest_status

            if status is None:
                continue

            output_sequence = int(
                status.get(
                    "output_sequence",
                    -1,
                )
            )

            if output_sequence <= baseline_sequence:
                continue

            if predicate(status):
                return status

        return None

    def _record_case(
        self,
        label: str,
        status: Optional[dict[str, Any]],
    ) -> None:
        if status is None:
            print(f"FAIL: {label}")
            self._failures.append(label)
            return

        status_value = status.get(
            "limit_status"
        )

        status_name = status.get(
            "limit_status_name"
        )

        print(
            f"PASS: {label}: "
            f"{status_value}={status_name}"
        )

    def _run_published_case(
        self,
        label: str,
        *,
        names: list[str],
        positions: list[float],
        velocities: list[float],
        predicate: Callable[
            [dict[str, Any]],
            bool,
        ],
        joint_state_valid: bool = True,
        synchronized: bool = True,
    ) -> Optional[dict[str, Any]]:
        def publish() -> None:
            self._publish_state(
                names,
                positions,
                velocities,
                joint_state_valid=joint_state_valid,
                synchronized=synchronized,
            )

        status = self._wait_for_status(
            predicate,
            timeout_sec=4.0,
            publish_callback=publish,
        )

        self._record_case(label, status)

        return status

    def run(self) -> int:
        print()
        print(
            "============================================"
        )
        print(
            "LAYER 04-02.03 — JOINT-LIMIT FAULT TEST"
        )
        print(
            "============================================"
        )

        unknown_status = self._wait_for_status(
            lambda status: (
                (
                    status.get("limit_status")
                    == STATUS_UNKNOWN
                    and "NO_STATE_MESSAGE"
                    in status.get(
                        "invalid_reasons",
                        [],
                    )
                )
                or
                (
                    status.get("limit_status")
                    == STATUS_INVALID
                    and any(
                        str(reason).startswith(
                            "STATE_TIMEOUT"
                        )
                        for reason in status.get(
                            "invalid_reasons",
                            [],
                        )
                    )
                )
            ),
            timeout_sec=3.0,
        )

        self._record_case(
            "no active input produces a fail-closed state",
            unknown_status,
        )

        healthy_positions = list(
            self._healthy_positions
        )

        healthy_status = self._run_published_case(
            "midpoint positions produce OK",
            names=list(
                self._canonical_names
            ),
            positions=healthy_positions,
            velocities=list(
                self._zero_velocities
            ),
            predicate=lambda status: (
                status.get("limit_status")
                == STATUS_OK
                and status.get(
                    "ok_joint_count"
                )
                == 25
            ),
        )

        target = self._joint_records[
            self._target_index
        ]

        span = (
            target["upper"]
            - target["lower"]
        )

        near_distance = min(
            0.025,
            span * 0.10,
        )

        near_positions = list(
            healthy_positions
        )

        near_positions[
            self._target_index
        ] = (
            target["upper"]
            - near_distance
        )

        near_status = self._run_published_case(
            "near-upper position produces WARNING",
            names=list(
                self._canonical_names
            ),
            positions=near_positions,
            velocities=list(
                self._zero_velocities
            ),
            predicate=lambda status: (
                status.get("limit_status")
                == STATUS_WARNING
                and status.get(
                    "warning_joint_count",
                    0,
                )
                >= 1
            ),
        )

        tolerance_positions = list(
            healthy_positions
        )

        tolerance_positions[
            self._target_index
        ] = target["upper"] + 0.002

        tolerance_status = (
            self._run_published_case(
                (
                    "0.002 rad overshoot remains "
                    "within observation tolerance"
                ),
                names=list(
                    self._canonical_names
                ),
                positions=tolerance_positions,
                velocities=list(
                    self._zero_velocities
                ),
                predicate=lambda status: (
                    status.get("limit_status")
                    == STATUS_WARNING
                    and status.get(
                        "warning_joint_count",
                        0,
                    )
                    >= 1
                ),
            )
        )

        violation_positions = list(
            healthy_positions
        )

        violation_positions[
            self._target_index
        ] = target["upper"] + 0.020

        violation_status = (
            self._run_published_case(
                (
                    "0.020 rad overshoot produces "
                    "VIOLATION"
                ),
                names=list(
                    self._canonical_names
                ),
                positions=violation_positions,
                velocities=list(
                    self._zero_velocities
                ),
                predicate=lambda status: (
                    status.get("limit_status")
                    == STATUS_VIOLATION
                    and status.get(
                        "violation_joint_count",
                        0,
                    )
                    >= 1
                ),
            )
        )

        nonfinite_positions = list(
            healthy_positions
        )

        nonfinite_positions[
            self._target_index
        ] = math.nan

        invalid_status = self._run_published_case(
            "NaN position produces INVALID",
            names=list(
                self._canonical_names
            ),
            positions=nonfinite_positions,
            velocities=list(
                self._zero_velocities
            ),
            predicate=lambda status: (
                status.get("limit_status")
                == STATUS_INVALID
                and "NONFINITE_POSITION"
                in status.get(
                    "invalid_reasons",
                    [],
                )
            ),
        )

        reversed_names = list(
            reversed(
                self._canonical_names
            )
        )

        reversed_positions = list(
            reversed(
                healthy_positions
            )
        )

        reversed_velocities = list(
            reversed(
                self._zero_velocities
            )
        )

        reordered_status = (
            self._run_published_case(
                (
                    "reordered arrays are mapped "
                    "safely by joint name"
                ),
                names=reversed_names,
                positions=reversed_positions,
                velocities=reversed_velocities,
                predicate=lambda status: (
                    status.get("limit_status")
                    == STATUS_OK
                    and status.get(
                        "joint_order_matches_contract"
                    )
                    is False
                    and status.get(
                        "joint_order_reordered_by_name"
                    )
                    is True
                ),
            )
        )

        recovery_status = self._run_published_case(
            "healthy input recovers after INVALID",
            names=list(
                self._canonical_names
            ),
            positions=list(
                healthy_positions
            ),
            velocities=list(
                self._zero_velocities
            ),
            predicate=lambda status: (
                status.get("limit_status")
                == STATUS_OK
            ),
        )

        timeout_status = self._wait_for_status(
            lambda status: (
                status.get("limit_status")
                == STATUS_INVALID
                and any(
                    str(reason).startswith(
                        "STATE_TIMEOUT"
                    )
                    for reason in status.get(
                        "invalid_reasons",
                        [],
                    )
                )
            ),
            timeout_sec=3.0,
            publish_callback=None,
        )

        self._record_case(
            "stopped publisher produces STATE_TIMEOUT",
            timeout_status,
        )

        final_recovery_status = (
            self._run_published_case(
                "healthy input recovers after timeout",
                names=list(
                    self._canonical_names
                ),
                positions=list(
                    healthy_positions
                ),
                velocities=list(
                    self._zero_velocities
                ),
                predicate=lambda status: (
                    status.get("limit_status")
                    == STATUS_OK
                ),
            )
        )

        required_results = [
            unknown_status,
            healthy_status,
            near_status,
            tolerance_status,
            violation_status,
            invalid_status,
            reordered_status,
            recovery_status,
            timeout_status,
            final_recovery_status,
        ]

        if any(
            result is None
            for result in required_results
        ):
            self._failures.append(
                "one_or_more_required_results_missing"
            )

        print()
        print(
            "Boundary joint:",
            target["name"],
        )

        print(
            "Lower limit:",
            f"{target['lower']:.6f}",
        )

        print(
            "Upper limit:",
            f"{target['upper']:.6f}",
        )

        print(
            "Observation tolerance:",
            "0.005000",
        )

        print()
        print(
            "============================================"
        )

        if self._failures:
            print(
                "LAYER 04-02.03 TEST EXIT CODE: 1"
            )

            print("RESULT: FAIL")

            for failure in self._failures:
                print(
                    f"  FAILURE: {failure}"
                )

            return 1

        print(
            "LAYER 04-02.03 TEST EXIT CODE: 0"
        )

        print("RESULT: PASS")

        return 0


def main() -> int:
    rclpy.init()

    node = JointLimitFaultInjectionTest()

    try:
        return node.run()

    finally:
        node.destroy_node()

        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    sys.exit(main())
