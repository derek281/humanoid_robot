#!/usr/bin/env python3

"""
Diagnose the exact reason aggregated HumanoidState messages fail R8.

Runtime:
deterministic standing source
    -> raw JointState and IMU
HumanoidState aggregator
    -> /humanoid/state/synchronized/mujoco

No state-estimation pipeline, contact estimator, controller manager,
MuJoCo runtime, or actuator controller is started.
"""

from __future__ import annotations

import argparse
import json
import math
import subprocess
import sys
import time
from collections import Counter
from pathlib import Path

import rclpy
from humanoid_control_msgs.msg import HumanoidState
from rclpy.node import Node
from rclpy.qos import (
    DurabilityPolicy,
    HistoryPolicy,
    QoSProfile,
    ReliabilityPolicy,
)

from deterministic_standing_source import (
    read_required_joint_names,
)
from layer_03_04_29_runner import (
    RuntimeHarness,
    run_controlled,
)
from layer_03_04_29_runtime_control import (
    RuntimeProcessRegistry,
)
from owned_process_group import (
    wait_until_inactive,
)


SOURCE_TOPIC = "/humanoid/state/synchronized/mujoco"


def package_prefix(package_name: str) -> Path:
    """Resolve an installed ROS package prefix."""

    result = subprocess.run(
        [
            "ros2",
            "pkg",
            "prefix",
            package_name,
        ],
        text=True,
        capture_output=True,
        check=False,
    )

    if result.returncode != 0:
        raise RuntimeError(
            f"failed to resolve package {package_name}: "
            f"{result.stderr.strip()}"
        )

    prefix = result.stdout.strip()

    if not prefix:
        raise RuntimeError(
            f"empty package prefix for {package_name}"
        )

    return Path(prefix)


def stamp_to_ns(stamp: object) -> int:
    """Convert one ROS timestamp to integer nanoseconds."""

    return (
        int(stamp.sec) * 1_000_000_000
        + int(stamp.nanosec)
    )


class ValidityProbe(Node):
    """Collect detailed failure reasons from aggregator output."""

    def __init__(
        self,
        expected_joint_names: list[str],
    ) -> None:
        super().__init__(
            "r8_source_validity_diagnostic"
        )

        self.expected_names = tuple(
            expected_joint_names
        )

        self.expected_name_set = set(
            expected_joint_names
        )

        self.message_count = 0
        self.failure_counts: Counter[str] = Counter()
        self.stamps: list[int] = []

        self.first_message: dict[str, object] | None = None

        qos = QoSProfile(
            history=HistoryPolicy.KEEP_LAST,
            depth=200,
            reliability=ReliabilityPolicy.BEST_EFFORT,
            durability=DurabilityPolicy.VOLATILE,
        )

        self.create_subscription(
            HumanoidState,
            SOURCE_TOPIC,
            self._callback,
            qos,
        )

    def _callback(
        self,
        message: HumanoidState,
    ) -> None:
        self.message_count += 1

        names = tuple(message.joint_names)
        positions = list(message.position)
        velocities = list(message.velocity)

        stamp_ns = stamp_to_ns(
            message.header.stamp
        )

        self.stamps.append(stamp_ns)

        if len(names) != 25:
            self.failure_counts[
                "joint_count_not_25"
            ] += 1

        if len(set(names)) != len(names):
            self.failure_counts[
                "duplicate_joint_names"
            ] += 1

        if names != self.expected_names:
            self.failure_counts[
                "joint_name_order_mismatch"
            ] += 1

        if set(names) != self.expected_name_set:
            self.failure_counts[
                "joint_name_set_mismatch"
            ] += 1

        if len(positions) != 25:
            self.failure_counts[
                "position_count_not_25"
            ] += 1

        if len(velocities) != 25:
            self.failure_counts[
                "velocity_count_not_25"
            ] += 1

        values = positions + velocities

        if not all(
            math.isfinite(float(value))
            for value in values
        ):
            self.failure_counts[
                "nonfinite_joint_value"
            ] += 1

        if not bool(message.joint_state_valid):
            self.failure_counts[
                "joint_state_valid_false"
            ] += 1

        if not bool(message.imu_valid):
            self.failure_counts[
                "imu_valid_false"
            ] += 1

        if not bool(message.synchronized):
            self.failure_counts[
                "synchronized_false"
            ] += 1

        if stamp_ns <= 0:
            self.failure_counts[
                "zero_or_negative_stamp"
            ] += 1

        if (
            len(self.stamps) >= 2
            and self.stamps[-1] <= self.stamps[-2]
        ):
            self.failure_counts[
                "non_increasing_stamp"
            ] += 1

        if self.first_message is None:
            missing_names = sorted(
                self.expected_name_set - set(names)
            )

            unexpected_names = sorted(
                set(names) - self.expected_name_set
            )

            first_order_difference = []

            for index, (
                expected,
                actual,
            ) in enumerate(
                zip(
                    self.expected_names,
                    names,
                )
            ):
                if expected != actual:
                    first_order_difference.append(
                        {
                            "index": index,
                            "expected": expected,
                            "actual": actual,
                        }
                    )

                if len(first_order_difference) >= 10:
                    break

            self.first_message = {
                "header_frame_id":
                    message.header.frame_id,
                "stamp_ns": stamp_ns,
                "joint_count": len(names),
                "position_count": len(positions),
                "velocity_count": len(velocities),
                "joint_state_valid":
                    bool(message.joint_state_valid),
                "imu_valid":
                    bool(message.imu_valid),
                "synchronized":
                    bool(message.synchronized),
                "joint_names": list(names),
                "missing_joint_names": missing_names,
                "unexpected_joint_names":
                    unexpected_names,
                "first_order_differences":
                    first_order_difference,
                "field_types":
                    message.get_fields_and_field_types(),
            }


def cleanup_probe(
    probe: ValidityProbe,
) -> None:
    """Destroy the diagnostic node."""

    probe.destroy_node()

    if rclpy.ok():
        rclpy.shutdown()


def test_operation(
    harness: RuntimeHarness,
    workspace: Path,
    evidence_path: Path,
) -> None:
    """Run the focused source-validity diagnostic."""

    source_script = (
        workspace
        / "src"
        / "humanoid_contact_estimation"
        / "tools"
        / "deterministic_standing_source.py"
    )

    contact_config = (
        workspace
        / "src"
        / "humanoid_contact_estimation"
        / "config"
        / "contact_state_builder.yaml"
    )

    processing_prefix = package_prefix(
        "humanoid_state_processing"
    )

    aggregator_executable = (
        processing_prefix
        / "lib"
        / "humanoid_state_processing"
        / "humanoid_state_aggregator"
    )

    aggregator_config = (
        processing_prefix
        / "share"
        / "humanoid_state_processing"
        / "config"
        / "state_aggregator.yaml"
    )

    for gate_name, path in (
        ("R8B_SOURCE_FILE_GATE", source_script),
        ("R8B_CONTACT_CONFIG_GATE", contact_config),
        (
            "R8B_AGGREGATOR_EXECUTABLE_GATE",
            aggregator_executable,
        ),
        (
            "R8B_AGGREGATOR_CONFIG_GATE",
            aggregator_config,
        ),
    ):
        harness.require_file(
            gate_name,
            path,
        )

    expected_names = read_required_joint_names(
        contact_config
    )

    rclpy.init()

    probe = ValidityProbe(expected_names)

    harness.register_cleanup(
        "shutdown R8 source-validity probe",
        lambda: cleanup_probe(probe),
    )

    harness.gate(
        "R8B_CLEAN_TOPIC_GATE",
        probe.count_publishers(
            SOURCE_TOPIC
        ) == 0,
        f"publisher already exists on {SOURCE_TOPIC}",
    )

    registry = RuntimeProcessRegistry(harness)

    source_log = evidence_path.with_suffix(
        ".source.log"
    )

    aggregator_log = evidence_path.with_suffix(
        ".aggregator.log"
    )

    source_group = registry.start(
        name="R8B deterministic source",
        command=[
            sys.executable,
            str(source_script),
            "--run-source",
            "--config",
            str(contact_config),
            "--rate-hz",
            "100.0",
        ],
        cwd=workspace,
        log_path=source_log,
    )

    aggregator_group = registry.start(
        name="R8B HumanoidState aggregator",
        command=[
            str(aggregator_executable),
            "--ros-args",
            "--params-file",
            str(aggregator_config),
            "-r",
            "__node:=humanoid_state_aggregator",
            "-r",
            (
                "/humanoid/state/synchronized:="
                + SOURCE_TOPIC
            ),
        ],
        cwd=workspace,
        log_path=aggregator_log,
    )

    startup_deadline = time.monotonic() + 8.0

    while time.monotonic() < startup_deadline:
        rclpy.spin_once(
            probe,
            timeout_sec=0.05,
        )

        if (
            probe.count_publishers(
                SOURCE_TOPIC
            ) == 1
            and probe.message_count >= 10
        ):
            break

    harness.gate(
        "R8B_AGGREGATOR_OUTPUT_GATE",
        probe.count_publishers(
            SOURCE_TOPIC
        ) == 1,
        "aggregator source publisher was not established",
    )

    collection_deadline = time.monotonic() + 2.0

    while time.monotonic() < collection_deadline:
        rclpy.spin_once(
            probe,
            timeout_sec=0.02,
        )

    harness.gate(
        "R8B_MESSAGE_COUNT_GATE",
        probe.message_count >= 100,
        (
            "fewer than 100 aggregator messages received: "
            f"{probe.message_count}"
        ),
    )

    evidence = {
        "message_count": probe.message_count,
        "failure_counts": dict(
            sorted(probe.failure_counts.items())
        ),
        "first_message": probe.first_message,
    }

    evidence_path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    evidence_path.write_text(
        json.dumps(
            evidence,
            indent=2,
            sort_keys=True,
        )
        + "\n",
        encoding="utf-8",
    )

    print(
        f"Messages inspected: {probe.message_count}",
        flush=True,
    )

    print("Failure counts:", flush=True)

    if probe.failure_counts:
        for reason, count in sorted(
            probe.failure_counts.items()
        ):
            print(
                f"  {reason}: {count}",
                flush=True,
            )
    else:
        print(
            "  none",
            flush=True,
        )

    print("First message summary:", flush=True)

    print(
        json.dumps(
            probe.first_message,
            indent=2,
            sort_keys=True,
        ),
        flush=True,
    )

    aggregator_group.stop()
    source_group.stop()

    aggregator_stopped = wait_until_inactive(
        aggregator_group.pid,
        timeout_sec=3.0,
    )

    source_stopped = wait_until_inactive(
        source_group.pid,
        timeout_sec=3.0,
    )

    harness.gate(
        "R8B_PROCESS_CLEANUP_GATE",
        aggregator_stopped
        and source_stopped,
        "diagnostic processes remain active",
    )

    print(
        "REPAIR 03-04.29-R8B "
        "SOURCE VALIDITY DIAGNOSTIC GATE: PASS",
        flush=True,
    )


def parse_arguments() -> argparse.Namespace:
    """Parse command-line arguments."""

    parser = argparse.ArgumentParser(
        description=(
            "Diagnose R8 aggregated HumanoidState validity"
        )
    )

    parser.add_argument(
        "--run-diagnostic",
        action="store_true",
        required=True,
    )

    parser.add_argument(
        "--workspace",
        type=Path,
        required=True,
    )

    parser.add_argument(
        "--evidence",
        type=Path,
        required=True,
    )

    return parser.parse_args()


def main() -> int:
    """Program entry point."""

    arguments = parse_arguments()

    return run_controlled(
        lambda harness: test_operation(
            harness,
            arguments.workspace.resolve(),
            arguments.evidence.resolve(),
        )
    )


if __name__ == "__main__":
    raise SystemExit(main())
