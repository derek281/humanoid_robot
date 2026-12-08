#!/usr/bin/env python3

"""
Layer 03-04.29 deterministic canonical-state integration test.

Architecture under test:

deterministic_standing_source
    -> /joint_states
    -> /pelvis_imu_broadcaster/imu
    -> /clock

humanoid_state_aggregator
    -> /humanoid/state/synchronized/mujoco

humanoid_state_input_router
    -> /humanoid/state/synchronized

Every long-running component is started through RuntimeProcessRegistry.
No controller manager, contact estimator, MuJoCo runtime, or actuator
controller is started.
"""

from __future__ import annotations

import argparse
import json
import math
import subprocess
import sys
import time
from pathlib import Path

import rclpy
import yaml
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


CLOCK_TOPIC = "/clock"
JOINT_TOPIC = "/joint_states"
IMU_TOPIC = "/pelvis_imu_broadcaster/imu"

SOURCE_STATE_TOPIC = (
    "/humanoid/state/synchronized/mujoco"
)

CANONICAL_STATE_TOPIC = (
    "/humanoid/state/synchronized"
)

EXPECTED_PIPELINE_NODES = {
    "/humanoid_state_input_router",
    "/humanoid_floating_base_estimator",
    "/humanoid_pipeline_watchdog",
    "/humanoid_odometry_publisher",
    "/humanoid_odom_tf_publisher",
    "/humanoid_pelvis_tf_publisher",
}


def package_prefix(package_name: str) -> Path:
    """Resolve one installed ROS package prefix."""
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
            f"ros2 pkg prefix failed for {package_name}: "
            f"{result.stderr.strip()}"
        )

    text = result.stdout.strip()

    if not text:
        raise RuntimeError(
            f"empty package prefix for {package_name}"
        )

    return Path(text)


def stamp_to_ns(stamp: object) -> int:
    """Convert a ROS stamp to integer nanoseconds."""
    return (
        int(stamp.sec) * 1_000_000_000
        + int(stamp.nanosec)
    )


def nondecreasing(values: list[int]) -> bool:
    """Require timestamps never to move backward."""
    return (
        len(values) >= 2
        and all(
            current >= previous
            for previous, current in zip(
                values,
                values[1:],
            )
        )
    )


def strictly_increasing(values: list[int]) -> bool:
    """Require output identity values to increase."""
    return (
        len(values) >= 2
        and all(
            current > previous
            for previous, current in zip(
                values,
                values[1:],
            )
        )
    )


def unique_stamp_frequency_hz(
    stamps: list[int],
    arrivals: list[float],
) -> float:
    """Calculate the rate at which source time advances."""
    if len(stamps) < 2 or len(arrivals) < 2:
        return 0.0

    duration = arrivals[-1] - arrivals[0]

    if duration <= 0.0:
        return 0.0

    advancing_transitions = sum(
        current > previous
        for previous, current in zip(
            stamps,
            stamps[1:],
        )
    )

    return advancing_transitions / duration


def repeated_stamp_count(values: list[int]) -> int:
    """Count permitted equal consecutive source timestamps."""
    return sum(
        current == previous
        for previous, current in zip(
            values,
            values[1:],
        )
    )


def full_node_names(node: Node) -> set[str]:
    """Return fully qualified node names."""
    result: set[str] = set()

    for name, namespace in (
        node.get_node_names_and_namespaces()
    ):
        if namespace == "/":
            result.add(f"/{name}")
        else:
            result.add(
                f"{namespace.rstrip('/')}/{name}"
            )

    return result


class StatePipelineProbe(Node):
    """Collect source and canonical HumanoidState output."""
    def __init__(
        self,
        expected_joint_names: list[str],
    ) -> None:
        super().__init__(
            "deterministic_state_pipeline_probe"
        )

        self.expected_joint_names = tuple(
            expected_joint_names
        )

        self.source_stamps: list[int] = []
        self.canonical_stamps: list[int] = []

        self.source_sequences: list[int] = []
        self.canonical_sequences: list[int] = []

        self.source_arrivals: list[float] = []
        self.canonical_arrivals: list[float] = []

        self.source_errors = 0
        self.canonical_errors = 0

        qos = QoSProfile(
            history=HistoryPolicy.KEEP_LAST,
            depth=200,
            reliability=ReliabilityPolicy.BEST_EFFORT,
            durability=DurabilityPolicy.VOLATILE,
        )

        self.create_subscription(
            HumanoidState,
            SOURCE_STATE_TOPIC,
            self._source_callback,
            qos,
        )

        self.create_subscription(
            HumanoidState,
            CANONICAL_STATE_TOPIC,
            self._canonical_callback,
            qos,
        )

    def reset_samples(self) -> None:
        """Discard startup samples before measurement."""
        self.source_stamps.clear()
        self.canonical_stamps.clear()

        self.source_sequences.clear()
        self.canonical_sequences.clear()

        self.source_arrivals.clear()
        self.canonical_arrivals.clear()

        self.source_errors = 0
        self.canonical_errors = 0

    def _message_is_valid(
        self,
        message: HumanoidState,
    ) -> bool:
        names = tuple(message.joint_names)

        values = (
            list(message.position)
            + list(message.velocity)
        )

        return (
            names == self.expected_joint_names
            and len(names) == 25
            and len(set(names)) == 25
            and len(message.position) == 25
            and len(message.velocity) == 25
            and all(
                math.isfinite(float(value))
                for value in values
            )
            and bool(message.joint_state_valid)
            and bool(message.imu_valid)
            and bool(message.synchronized)
        )

    def _source_callback(
        self,
        message: HumanoidState,
    ) -> None:
        self.source_arrivals.append(
            time.monotonic()
        )

        self.source_stamps.append(
            stamp_to_ns(message.header.stamp)
        )

        self.source_sequences.append(
            int(message.sequence)
        )

        if not self._message_is_valid(message):
            self.source_errors += 1

    def _canonical_callback(
        self,
        message: HumanoidState,
    ) -> None:
        self.canonical_arrivals.append(
            time.monotonic()
        )

        self.canonical_stamps.append(
            stamp_to_ns(message.header.stamp)
        )

        self.canonical_sequences.append(
            int(message.sequence)
        )

        if not self._message_is_valid(message):
            self.canonical_errors += 1


def frequency_hz(arrivals: list[float]) -> float:
    """Calculate observed wall-clock arrival frequency."""
    if len(arrivals) < 2:
        return 0.0

    duration = arrivals[-1] - arrivals[0]

    if duration <= 0.0:
        return 0.0

    return (len(arrivals) - 1) / duration


def publisher_counts(
    probe: StatePipelineProbe,
) -> dict[str, int]:
    """Return all publisher counts relevant to this test."""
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
        SOURCE_STATE_TOPIC: probe.count_publishers(
            SOURCE_STATE_TOPIC
        ),
        CANONICAL_STATE_TOPIC:
            probe.count_publishers(
                CANONICAL_STATE_TOPIC
            ),
    }


def spin_for(
    probe: StatePipelineProbe,
    duration_sec: float,
) -> None:
    """Spin one probe for the requested wall-clock duration."""
    deadline = time.monotonic() + duration_sec

    while time.monotonic() < deadline:
        rclpy.spin_once(
            probe,
            timeout_sec=0.02,
        )


def wait_for_graph(
    probe: StatePipelineProbe,
    predicate: object,
    timeout_sec: float,
) -> bool:
    """Spin until one graph predicate returns true."""
    deadline = time.monotonic() + timeout_sec

    while time.monotonic() < deadline:
        rclpy.spin_once(
            probe,
            timeout_sec=0.05,
        )

        if predicate():
            return True

    return bool(predicate())


def cleanup_probe(
    probe: StatePipelineProbe,
) -> None:
    """Destroy the local probe and shut down rclpy."""
    probe.destroy_node()

    if rclpy.ok():
        rclpy.shutdown()


def test_operation(
    harness: RuntimeHarness,
    workspace: Path,
    evidence_path: Path,
) -> None:
    """Run the complete deterministic state-pipeline test."""
    tools_directory = (
        workspace
        / "src"
        / "humanoid_contact_estimation"
        / "tools"
    )

    source_script = (
        tools_directory
        / "deterministic_standing_source.py"
    )

    contact_config = (
        workspace
        / "src"
        / "humanoid_contact_estimation"
        / "config"
        / "contact_state_builder.yaml"
    )

    state_processing_prefix = package_prefix(
        "humanoid_state_processing"
    )

    aggregator_executable = (
        state_processing_prefix
        / "lib"
        / "humanoid_state_processing"
        / "humanoid_state_aggregator"
    )

    aggregator_config = (
        state_processing_prefix
        / "share"
        / "humanoid_state_processing"
        / "config"
        / "state_aggregator.yaml"
    )

    for gate_name, path in (
        (
            "R8_SOURCE_FILE_GATE",
            source_script,
        ),
        (
            "R8_CONTACT_CONFIG_GATE",
            contact_config,
        ),
        (
            "R8_AGGREGATOR_EXECUTABLE_GATE",
            aggregator_executable,
        ),
        (
            "R8_AGGREGATOR_CONFIG_GATE",
            aggregator_config,
        ),
    ):
        harness.require_file(
            gate_name,
            path,
        )

    joint_names = read_required_joint_names(
        contact_config
    )

    harness.gate(
        "R8_JOINT_CONTRACT_GATE",
        len(joint_names) == 25
        and len(set(joint_names)) == 25,
        "joint contract is not exactly 25 unique names",
    )

    parameters = yaml.safe_load(aggregator_config.read_text(encoding="utf-8"))[
        "humanoid_state_aggregator"
    ]["ros__parameters"]
    expected_rate_hz = float(parameters["publish_rate_hz"])
    observation_duration_sec = 3.0
    minimum_rate_hz = 0.7 * expected_rate_hz
    maximum_rate_hz = 1.3 * expected_rate_hz
    minimum_samples = math.floor(minimum_rate_hz * observation_duration_sec)

    rclpy.init()

    probe = StatePipelineProbe(joint_names)

    harness.register_cleanup(
        "shutdown deterministic pipeline probe",
        lambda: cleanup_probe(probe),
    )

    clean_counts = publisher_counts(probe)
    clean_nodes = full_node_names(probe)

    harness.gate(
        "R8_CLEAN_TOPIC_GATE",
        all(
            count == 0
            for count in clean_counts.values()
        ),
        f"publishers already exist: {clean_counts}",
    )

    forbidden_clean_nodes = (
        {
            "/deterministic_standing_source",
            "/humanoid_state_aggregator",
            "/contact_state_builder_node",
            "/controller_manager",
        }
        | EXPECTED_PIPELINE_NODES
    )

    present_forbidden = (
        clean_nodes & forbidden_clean_nodes
    )

    harness.gate(
        "R8_CLEAN_NODE_GATE",
        not present_forbidden,
        (
            "runtime nodes already exist: "
            f"{sorted(present_forbidden)}"
        ),
    )

    registry = RuntimeProcessRegistry(harness)

    source_log = evidence_path.with_suffix(
        ".source.log"
    )

    aggregator_log = evidence_path.with_suffix(
        ".aggregator.log"
    )

    pipeline_log = evidence_path.with_suffix(
        ".pipeline.log"
    )

    source_group = registry.start(
        name="deterministic standing source",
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

    source_ready = wait_for_graph(
        probe,
        lambda: (
            probe.count_publishers(
                CLOCK_TOPIC
            ) == 1
            and probe.count_publishers(
                JOINT_TOPIC
            ) == 1
            and probe.count_publishers(
                IMU_TOPIC
            ) == 1
            and "/deterministic_standing_source"
            in full_node_names(probe)
        ),
        timeout_sec=8.0,
    )

    harness.gate(
        "R8_RAW_SOURCE_STARTUP_GATE",
        source_ready,
        (
            "deterministic raw source did not establish "
            "one publisher per raw topic"
        ),
    )

    aggregator_group = registry.start(
        name="HumanoidState aggregator",
        command=[
            str(aggregator_executable),
            "--ros-args",
            "--params-file",
            str(aggregator_config),
            "-p",
            "use_sim_time:=true",
            "-r",
            "__node:=humanoid_state_aggregator",
            "-r",
            (
                "/humanoid/state/synchronized:="
                + SOURCE_STATE_TOPIC
            ),
        ],
        cwd=workspace,
        log_path=aggregator_log,
    )

    aggregator_ready = wait_for_graph(
        probe,
        lambda: (
            probe.count_publishers(
                SOURCE_STATE_TOPIC
            ) == 1
            and "/humanoid_state_aggregator"
            in full_node_names(probe)
        ),
        timeout_sec=8.0,
    )

    harness.gate(
        "R8_AGGREGATOR_STARTUP_GATE",
        aggregator_ready,
        (
            "aggregator did not establish exactly one "
            f"publisher on {SOURCE_STATE_TOPIC}"
        ),
    )

    pipeline_group = registry.start(
        name="profiled state pipeline",
        command=[
            "ros2",
            "launch",
            "humanoid_state_estimation",
            "asimov_profiled_state_pipeline.launch.py",
            "input_profile:=mujoco",
            "use_sim_time:=true",
        ],
        cwd=workspace,
        log_path=pipeline_log,
    )

    pipeline_ready = wait_for_graph(
        probe,
        lambda: (
            probe.count_publishers(
                CANONICAL_STATE_TOPIC
            ) == 1
            and EXPECTED_PIPELINE_NODES.issubset(
                full_node_names(probe)
            )
        ),
        timeout_sec=12.0,
    )

    harness.gate(
        "R8_PIPELINE_STARTUP_GATE",
        pipeline_ready,
        (
            "profiled state pipeline did not establish "
            f"the canonical publisher and {len(EXPECTED_PIPELINE_NODES)} expected nodes"
        ),
    )

    counts = publisher_counts(probe)
    nodes = full_node_names(probe)

    expected_counts = {
        CLOCK_TOPIC: 1,
        JOINT_TOPIC: 1,
        IMU_TOPIC: 1,
        SOURCE_STATE_TOPIC: 1,
        CANONICAL_STATE_TOPIC: 1,
    }

    harness.gate(
        "R8_COMPLETE_TOPOLOGY_GATE",
        counts == expected_counts,
        (
            "publisher topology differs from the "
            f"one-publisher contract: {counts}"
        ),
    )

    missing_pipeline_nodes = (
        EXPECTED_PIPELINE_NODES - nodes
    )

    harness.gate(
        "R8_PIPELINE_NODE_GATE",
        not missing_pipeline_nodes,
        (
            "missing pipeline nodes: "
            f"{sorted(missing_pipeline_nodes)}"
        ),
    )

    harness.gate(
        "R8_NO_CONTROLLER_MANAGER_GATE",
        "/controller_manager" not in nodes,
        "controller manager unexpectedly exists",
    )

    harness.gate(
        "R8_NO_CONTACT_ESTIMATOR_GATE",
        "/contact_state_builder_node"
        not in nodes,
        "contact estimator started before calibration",
    )

    registry.require_running(
        "R8_SOURCE_PROCESS_GATE",
        source_group,
    )

    registry.require_running(
        "R8_AGGREGATOR_PROCESS_GATE",
        aggregator_group,
    )

    registry.require_running(
        "R8_PIPELINE_PROCESS_GATE",
        pipeline_group,
    )

    harness.gate(
        "R8_VALID_STATE_STARTUP_GATE",
        wait_for_graph(
            probe,
            lambda: (
                len(probe.source_stamps) > probe.source_errors
                and len(probe.canonical_stamps) > probe.canonical_errors
            ),
            timeout_sec=8.0,
        ),
        "both streams must publish valid state before sampling",
    )
    probe.reset_samples()
    spin_for(probe, observation_duration_sec)

    source_frequency = frequency_hz(
        probe.source_arrivals
    )

    canonical_frequency = frequency_hz(
        probe.canonical_arrivals
    )

    source_unique_stamp_frequency = (
        unique_stamp_frequency_hz(
            probe.source_stamps,
            probe.source_arrivals,
        )
    )

    canonical_unique_stamp_frequency = (
        unique_stamp_frequency_hz(
            probe.canonical_stamps,
            probe.canonical_arrivals,
        )
    )

    source_repeated_stamps = repeated_stamp_count(
        probe.source_stamps
    )

    canonical_repeated_stamps = repeated_stamp_count(
        probe.canonical_stamps
    )

    message_counts = {
        "source": len(probe.source_stamps),
        "canonical": len(
            probe.canonical_stamps
        ),
    }

    harness.gate(
        "R8_MESSAGE_COUNT_GATE",
        message_counts["source"] >= minimum_samples
        and message_counts["canonical"] >= minimum_samples,
        f"insufficient HumanoidState messages: {message_counts}",
    )

    harness.gate(
        "R8_SOURCE_VALIDITY_GATE",
        probe.source_errors == 0,
        (
            "invalid source HumanoidState messages: "
            f"{probe.source_errors}"
        ),
    )

    harness.gate(
        "R8_CANONICAL_VALIDITY_GATE",
        probe.canonical_errors == 0,
        (
            "invalid canonical HumanoidState messages: "
            f"{probe.canonical_errors}"
        ),
    )

    harness.gate(
        "R8_SOURCE_STAMP_GATE",
        nondecreasing(
            probe.source_stamps
        ),
        "source HumanoidState timestamp moved backward",
    )

    harness.gate(
        "R8_CANONICAL_STAMP_GATE",
        nondecreasing(
            probe.canonical_stamps
        ),
        "canonical HumanoidState timestamp moved backward",
    )

    harness.gate(
        "R8_SOURCE_SEQUENCE_GATE",
        strictly_increasing(
            probe.source_sequences
        ),
        "source HumanoidState sequence is not increasing",
    )

    harness.gate(
        "R8_CANONICAL_SEQUENCE_GATE",
        strictly_increasing(
            probe.canonical_sequences
        ),
        "canonical HumanoidState sequence is not increasing",
    )

    harness.gate(
        "R8_SOURCE_FREQUENCY_GATE",
        minimum_rate_hz <= source_frequency <= maximum_rate_hz,
        (
            "source HumanoidState frequency outside "
            f"{minimum_rate_hz:g}-{maximum_rate_hz:g} Hz: {source_frequency:.3f} Hz"
        ),
    )

    harness.gate(
        "R8_CANONICAL_FREQUENCY_GATE",
        minimum_rate_hz <= canonical_frequency <= maximum_rate_hz,
        (
            "canonical HumanoidState frequency outside "
            f"{minimum_rate_hz:g}-{maximum_rate_hz:g} Hz: {canonical_frequency:.3f} Hz"
        ),
    )

    harness.gate(
        "R8_SOURCE_UNIQUE_STAMP_RATE_GATE",
        minimum_rate_hz <= source_unique_stamp_frequency <= maximum_rate_hz,
        (
            f"source time advances outside {minimum_rate_hz:g}-{maximum_rate_hz:g} Hz: "
            f"{source_unique_stamp_frequency:.3f} Hz"
        ),
    )

    harness.gate(
        "R8_CANONICAL_UNIQUE_STAMP_RATE_GATE",
        minimum_rate_hz <= canonical_unique_stamp_frequency <= maximum_rate_hz,
        (
            "canonical source time advances outside "
            f"{minimum_rate_hz:g}-{maximum_rate_hz:g} Hz: "
            f"{canonical_unique_stamp_frequency:.3f} Hz"
        ),
    )

    print(
        "R8 timestamp observations: "
        f"source_repeats={source_repeated_stamps}, "
        f"canonical_repeats={canonical_repeated_stamps}, "
        "source_unique_rate_hz="
        f"{source_unique_stamp_frequency:.3f}, "
        "canonical_unique_rate_hz="
        f"{canonical_unique_stamp_frequency:.3f}",
        flush=True,
    )

    source_stamp_set = set(
        probe.source_stamps
    )

    matched_canonical_stamps = sum(
        stamp in source_stamp_set
        for stamp in probe.canonical_stamps
    )

    canonical_match_ratio = (
        matched_canonical_stamps
        / len(probe.canonical_stamps)
    )

    harness.gate(
        "R8_STAMP_CORRESPONDENCE_GATE",
        canonical_match_ratio >= 0.95,
        (
            "fewer than 95% of canonical stamps correspond "
            "to observed source stamps: "
            f"{canonical_match_ratio:.6f}"
        ),
    )

    # ----------------------------------------------------------
    # Explicit reverse-order shutdown.
    # ----------------------------------------------------------

    pipeline_group.stop()

    pipeline_stopped = wait_until_inactive(
        pipeline_group.pid,
        timeout_sec=3.0,
    )

    canonical_removed = wait_for_graph(
        probe,
        lambda: (
            probe.count_publishers(
                CANONICAL_STATE_TOPIC
            ) == 0
            and not (
                EXPECTED_PIPELINE_NODES
                & full_node_names(probe)
            )
        ),
        timeout_sec=6.0,
    )

    harness.gate(
        "R8_PIPELINE_CLEANUP_GATE",
        pipeline_stopped
        and canonical_removed,
        (
            "state-pipeline process, nodes, or canonical "
            "publisher remain after shutdown"
        ),
    )

    aggregator_group.stop()

    aggregator_stopped = wait_until_inactive(
        aggregator_group.pid,
        timeout_sec=3.0,
    )

    aggregator_removed = wait_for_graph(
        probe,
        lambda: (
            probe.count_publishers(
                SOURCE_STATE_TOPIC
            ) == 0
            and "/humanoid_state_aggregator"
            not in full_node_names(probe)
        ),
        timeout_sec=6.0,
    )

    harness.gate(
        "R8_AGGREGATOR_CLEANUP_GATE",
        aggregator_stopped
        and aggregator_removed,
        (
            "aggregator process, node, or source-state "
            "publisher remains after shutdown"
        ),
    )

    source_group.stop()

    source_stopped = wait_until_inactive(
        source_group.pid,
        timeout_sec=3.0,
    )

    source_removed = wait_for_graph(
        probe,
        lambda: all(
            probe.count_publishers(topic) == 0
            for topic in (
                CLOCK_TOPIC,
                JOINT_TOPIC,
                IMU_TOPIC,
            )
        ),
        timeout_sec=6.0,
    )

    harness.gate(
        "R8_SOURCE_CLEANUP_GATE",
        source_stopped
        and source_removed,
        (
            "deterministic source process or raw "
            "publisher remains after shutdown"
        ),
    )

    counts_after = publisher_counts(probe)
    nodes_after = full_node_names(probe)

    runtime_nodes = (
        {
            "/deterministic_standing_source",
            "/humanoid_state_aggregator",
        }
        | EXPECTED_PIPELINE_NODES
    )

    harness.gate(
        "R8_FINAL_PUBLISHER_CLEANUP_GATE",
        all(
            count == 0
            for count in counts_after.values()
        ),
        f"publishers remain after shutdown: {counts_after}",
    )

    harness.gate(
        "R8_FINAL_NODE_CLEANUP_GATE",
        not (nodes_after & runtime_nodes),
        (
            "runtime nodes remain after shutdown: "
            f"{sorted(nodes_after & runtime_nodes)}"
        ),
    )

    evidence = {
        "publisher_counts_during_runtime": counts,
        "publisher_counts_after_shutdown": counts_after,
        "expected_pipeline_nodes": sorted(
            EXPECTED_PIPELINE_NODES
        ),
        "source_message_count": message_counts["source"],
        "canonical_message_count":
            message_counts["canonical"],
        "expected_aggregator_rate_hz": expected_rate_hz,
        "source_frequency_hz": source_frequency,
        "canonical_frequency_hz":
            canonical_frequency,
        "source_unique_stamp_frequency_hz":
            source_unique_stamp_frequency,
        "canonical_unique_stamp_frequency_hz":
            canonical_unique_stamp_frequency,
        "source_repeated_stamp_count":
            source_repeated_stamps,
        "canonical_repeated_stamp_count":
            canonical_repeated_stamps,
        "source_sequence_first":
            probe.source_sequences[0],
        "source_sequence_last":
            probe.source_sequences[-1],
        "canonical_sequence_first":
            probe.canonical_sequences[0],
        "canonical_sequence_last":
            probe.canonical_sequences[-1],
        "source_errors": probe.source_errors,
        "canonical_errors":
            probe.canonical_errors,
        "canonical_stamp_match_ratio":
            canonical_match_ratio,
        "source_pid": source_group.pid,
        "source_pgid": source_group.pgid,
        "aggregator_pid": aggregator_group.pid,
        "aggregator_pgid":
            aggregator_group.pgid,
        "pipeline_pid": pipeline_group.pid,
        "pipeline_pgid": pipeline_group.pgid,
        "controller_manager_created": False,
        "contact_estimator_started": False,
        "shutdown_order": [
            "profiled state pipeline",
            "HumanoidState aggregator",
            "deterministic standing source",
        ],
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
        "REPAIR 03-04.29-R8 "
        "CANONICAL STATE PIPELINE GATE: PASS",
        flush=True,
    )


def parse_arguments() -> argparse.Namespace:
    """Parse test arguments."""
    parser = argparse.ArgumentParser(
        description=(
            "Test the deterministic canonical "
            "HumanoidState pipeline"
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
