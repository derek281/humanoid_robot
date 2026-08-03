#!/usr/bin/env python3

"""
Self-test for the Layer 03-04.29 deterministic standing-state source.

The source is started through RuntimeProcessRegistry, which guarantees
private process-group ownership and cleanup.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
import time
from pathlib import Path

import rclpy
from rclpy.node import Node
from rclpy.qos import (
    DurabilityPolicy,
    HistoryPolicy,
    QoSProfile,
    ReliabilityPolicy,
    qos_profile_sensor_data,
)
from rosgraph_msgs.msg import Clock
from sensor_msgs.msg import Imu, JointState

from deterministic_standing_source import (
    GRAVITY_MPS2,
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
    process_is_active,
    wait_until_inactive,
)


CLOCK_TOPIC = "/clock"
JOINT_TOPIC = "/joint_states"
IMU_TOPIC = "/pelvis_imu_broadcaster/imu"

RATE_HZ = 100.0
TICK_NS = 10_000_000


def stamp_to_ns(stamp: object) -> int:
    return (
        int(stamp.sec) * 1_000_000_000
        + int(stamp.nanosec)
    )


def full_node_names(node: Node) -> set[str]:
    names: set[str] = set()

    for name, namespace in node.get_node_names_and_namespaces():
        if namespace == "/":
            names.add(f"/{name}")
        else:
            names.add(
                f"{namespace.rstrip('/')}/{name}"
            )

    return names


class SourceProbe(Node):
    """Collect and validate deterministic source messages."""

    def __init__(self, expected_names: list[str]) -> None:
        super().__init__(
            "deterministic_standing_source_probe"
        )

        self.expected_names = tuple(expected_names)

        self.clock_stamps: list[int] = []
        self.joint_stamps: list[int] = []
        self.imu_stamps: list[int] = []
        self.joint_arrivals: list[float] = []

        self.joint_errors = 0
        self.imu_errors = 0

        clock_qos = QoSProfile(
            history=HistoryPolicy.KEEP_LAST,
            depth=100,
            reliability=ReliabilityPolicy.BEST_EFFORT,
            durability=DurabilityPolicy.VOLATILE,
        )

        self.create_subscription(
            Clock,
            CLOCK_TOPIC,
            self._clock_callback,
            clock_qos,
        )

        self.create_subscription(
            JointState,
            JOINT_TOPIC,
            self._joint_callback,
            qos_profile_sensor_data,
        )

        self.create_subscription(
            Imu,
            IMU_TOPIC,
            self._imu_callback,
            qos_profile_sensor_data,
        )

    def reset_samples(self) -> None:
        self.clock_stamps.clear()
        self.joint_stamps.clear()
        self.imu_stamps.clear()
        self.joint_arrivals.clear()

        self.joint_errors = 0
        self.imu_errors = 0

    def _clock_callback(self, message: Clock) -> None:
        self.clock_stamps.append(
            stamp_to_ns(message.clock)
        )

    def _joint_callback(
        self,
        message: JointState,
    ) -> None:
        self.joint_arrivals.append(
            time.monotonic()
        )

        self.joint_stamps.append(
            stamp_to_ns(message.header.stamp)
        )

        valid = (
            tuple(message.name) == self.expected_names
            and len(message.position) == 25
            and len(message.velocity) == 25
            and len(message.effort) == 25
            and len(set(message.name)) == 25
        )

        values = (
            list(message.position)
            + list(message.velocity)
            + list(message.effort)
        )

        valid = (
            valid
            and all(
                math.isfinite(float(value))
                for value in values
            )
            and all(
                abs(float(value)) <= 1.0e-12
                for value in values
            )
        )

        if not valid:
            self.joint_errors += 1

    def _imu_callback(self, message: Imu) -> None:
        self.imu_stamps.append(
            stamp_to_ns(message.header.stamp)
        )

        acceleration_norm = math.sqrt(
            message.linear_acceleration.x ** 2
            + message.linear_acceleration.y ** 2
            + message.linear_acceleration.z ** 2
        )

        valid = (
            message.header.frame_id
            == "pelvis_link"
            and abs(message.orientation.x) <= 1.0e-12
            and abs(message.orientation.y) <= 1.0e-12
            and abs(message.orientation.z) <= 1.0e-12
            and abs(message.orientation.w - 1.0) <= 1.0e-12
            and abs(message.angular_velocity.x) <= 1.0e-12
            and abs(message.angular_velocity.y) <= 1.0e-12
            and abs(message.angular_velocity.z) <= 1.0e-12
            and abs(
                acceleration_norm - GRAVITY_MPS2
            ) <= 1.0e-6
        )

        if not valid:
            self.imu_errors += 1


def stamps_are_on_grid(
    stamps: list[int],
) -> bool:
    if len(stamps) < 2:
        return False

    return all(
        current > previous
        and (current - previous) % TICK_NS == 0
        for previous, current in zip(
            stamps,
            stamps[1:],
        )
    )


def publisher_counts(
    probe: SourceProbe,
) -> dict[str, int]:
    return {
        CLOCK_TOPIC: probe.count_publishers(
            CLOCK_TOPIC
        ),
        JOINT_TOPIC: probe.count_publishers(
            JOINT_TOPIC
        ),
        IMU_TOPIC: probe.count_publishers(
            IMU_TOPIC
        ),
    }


def cleanup_probe(
    probe: SourceProbe,
) -> None:
    probe.destroy_node()

    if rclpy.ok():
        rclpy.shutdown()


def test_operation(
    harness: RuntimeHarness,
    workspace: Path,
    evidence_path: Path,
) -> None:
    source_script = (
        workspace
        / "src"
        / "humanoid_contact_estimation"
        / "tools"
        / "deterministic_standing_source.py"
    )

    config_path = (
        workspace
        / "src"
        / "humanoid_contact_estimation"
        / "config"
        / "contact_state_builder.yaml"
    )

    harness.require_file(
        "R7_SOURCE_FILE_GATE",
        source_script,
    )

    harness.require_file(
        "R7_CONFIG_FILE_GATE",
        config_path,
    )

    joint_names = read_required_joint_names(
        config_path
    )

    harness.gate(
        "R7_JOINT_CONTRACT_GATE",
        len(joint_names) == 25
        and len(set(joint_names)) == 25,
        "required joint contract is not 25 unique joints",
    )

    rclpy.init()

    probe = SourceProbe(joint_names)

    harness.register_cleanup(
        "shutdown deterministic source probe",
        lambda: cleanup_probe(probe),
    )

    initial_counts = publisher_counts(probe)

    harness.gate(
        "R7_CLEAN_TOPIC_GATE",
        all(
            count == 0
            for count in initial_counts.values()
        ),
        f"existing publishers found: {initial_counts}",
    )

    initial_nodes = full_node_names(probe)

    harness.gate(
        "R7_CLEAN_NODE_GATE",
        "/deterministic_standing_source"
        not in initial_nodes,
        "old deterministic source node remains",
    )

    registry = RuntimeProcessRegistry(harness)

    source_log = evidence_path.with_suffix(
        ".source.log"
    )

    source_group = registry.start(
        name="deterministic standing source",
        command=[
            sys.executable,
            str(source_script),
            "--run-source",
            "--config",
            str(config_path),
            "--rate-hz",
            f"{RATE_HZ:.1f}",
        ],
        cwd=workspace,
        log_path=source_log,
    )

    assert source_group.pid is not None
    assert source_group.pgid is not None

    deadline = time.monotonic() + 8.0

    while time.monotonic() < deadline:
        rclpy.spin_once(
            probe,
            timeout_sec=0.05,
        )

        counts = publisher_counts(probe)
        names = full_node_names(probe)

        if (
            all(count == 1 for count in counts.values())
            and "/deterministic_standing_source" in names
        ):
            break

    counts = publisher_counts(probe)
    names = full_node_names(probe)

    harness.gate(
        "R7_PUBLISHER_TOPOLOGY_GATE",
        all(
            count == 1
            for count in counts.values()
        ),
        f"expected one publisher per source topic: {counts}",
    )

    harness.gate(
        "R7_SOURCE_NODE_GATE",
        "/deterministic_standing_source" in names,
        "deterministic source node is missing",
    )

    harness.gate(
        "R7_NO_CONTROLLER_MANAGER_GATE",
        "/controller_manager" not in names,
        "deterministic source created controller authority",
    )

    probe.reset_samples()

    collection_deadline = time.monotonic() + 2.5

    while time.monotonic() < collection_deadline:
        rclpy.spin_once(
            probe,
            timeout_sec=0.02,
        )

    counts_received = {
        "clock": len(probe.clock_stamps),
        "joint_states": len(probe.joint_stamps),
        "imu": len(probe.imu_stamps),
    }

    harness.gate(
        "R7_MESSAGE_COUNT_GATE",
        all(
            count >= 150
            for count in counts_received.values()
        ),
        f"insufficient messages: {counts_received}",
    )

    harness.gate(
        "R7_JOINT_MESSAGE_GATE",
        probe.joint_errors == 0,
        (
            "invalid deterministic JointState messages: "
            f"{probe.joint_errors}"
        ),
    )

    harness.gate(
        "R7_IMU_MESSAGE_GATE",
        probe.imu_errors == 0,
        (
            "invalid deterministic IMU messages: "
            f"{probe.imu_errors}"
        ),
    )

    harness.gate(
        "R7_CLOCK_STAMP_GATE",
        stamps_are_on_grid(
            probe.clock_stamps
        ),
        "clock stamps are not monotonic on the 10 ms grid",
    )

    harness.gate(
        "R7_JOINT_STAMP_GATE",
        stamps_are_on_grid(
            probe.joint_stamps
        ),
        "joint stamps are not monotonic on the 10 ms grid",
    )

    harness.gate(
        "R7_IMU_STAMP_GATE",
        stamps_are_on_grid(
            probe.imu_stamps
        ),
        "IMU stamps are not monotonic on the 10 ms grid",
    )

    if len(probe.joint_arrivals) >= 2:
        arrival_duration = (
            probe.joint_arrivals[-1]
            - probe.joint_arrivals[0]
        )

        arrival_frequency = (
            len(probe.joint_arrivals) - 1
        ) / arrival_duration
    else:
        arrival_frequency = 0.0

    harness.gate(
        "R7_FREQUENCY_GATE",
        70.0 <= arrival_frequency <= 130.0,
        (
            "observed JointState frequency outside "
            f"70-130 Hz: {arrival_frequency:.3f} Hz"
        ),
    )

    final_stamps = [
        probe.clock_stamps[-1],
        probe.joint_stamps[-1],
        probe.imu_stamps[-1],
    ]

    stamp_spread_ns = (
        max(final_stamps)
        - min(final_stamps)
    )

    harness.gate(
        "R7_SOURCE_ALIGNMENT_GATE",
        stamp_spread_ns <= 2 * TICK_NS,
        (
            "clock/joint/IMU final stamp spread exceeds "
            f"20 ms: {stamp_spread_ns} ns"
        ),
    )

    # Stop explicitly so this test can validate post-cleanup topology.
    source_group.stop()

    leader_stopped = wait_until_inactive(
        source_group.pid,
        timeout_sec=3.0,
    )

    graph_deadline = time.monotonic() + 5.0

    while time.monotonic() < graph_deadline:
        rclpy.spin_once(
            probe,
            timeout_sec=0.05,
        )

        counts_after = publisher_counts(probe)
        names_after = full_node_names(probe)

        if (
            all(
                count == 0
                for count in counts_after.values()
            )
            and "/deterministic_standing_source"
            not in names_after
        ):
            break

    counts_after = publisher_counts(probe)
    names_after = full_node_names(probe)

    harness.gate(
        "R7_PROCESS_CLEANUP_GATE",
        leader_stopped
        and not process_is_active(
            source_group.pid
        ),
        "deterministic source leader remains active",
    )

    harness.gate(
        "R7_PUBLISHER_CLEANUP_GATE",
        all(
            count == 0
            for count in counts_after.values()
        ),
        (
            "deterministic source publishers remain: "
            f"{counts_after}"
        ),
    )

    harness.gate(
        "R7_NODE_CLEANUP_GATE",
        "/deterministic_standing_source"
        not in names_after,
        "deterministic source node remains in graph",
    )

    evidence = {
        "joint_count": len(joint_names),
        "unique_joint_count": len(set(joint_names)),
        "configured_rate_hz": RATE_HZ,
        "observed_joint_rate_hz": arrival_frequency,
        "tick_ns": TICK_NS,
        "messages": counts_received,
        "joint_errors": probe.joint_errors,
        "imu_errors": probe.imu_errors,
        "final_stamp_spread_ns": stamp_spread_ns,
        "source_pid": source_group.pid,
        "source_pgid": source_group.pgid,
        "publishers_after_shutdown": counts_after,
        "controller_manager_created": False,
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
        "REPAIR 03-04.29-R7 "
        "DETERMINISTIC SOURCE GATE: PASS",
        flush=True,
    )


def parse_arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Test deterministic standing-state source"
        )
    )

    parser.add_argument(
        "--self-test",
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
    arguments = parse_arguments()

    workspace = arguments.workspace.resolve()
    evidence = arguments.evidence.resolve()

    return run_controlled(
        lambda harness: test_operation(
            harness,
            workspace,
            evidence,
        )
    )


if __name__ == "__main__":
    raise SystemExit(main())
