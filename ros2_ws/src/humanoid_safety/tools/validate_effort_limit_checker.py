#!/usr/bin/env python3
"""Exercise the effort-limit checker with deterministic fault-injection scenarios."""

from __future__ import annotations

import copy
import json
import math
import os
from pathlib import Path
import signal
import subprocess
import sys
import time
from typing import Any
from typing import Callable
from typing import Optional

import rclpy
import yaml

from ament_index_python.packages import get_package_share_directory
from humanoid_control_msgs.msg import HumanoidState
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from std_msgs.msg import String


TEST_STATE_TOPIC = "/test/effort/state"
TEST_STATUS_TOPIC = "/test/effort/status"
TEST_DIAGNOSTICS_TOPIC = "/test/effort/diagnostics"

TEST_CHECKER_NODE = "effort_limit_checker_test_node"

TEMP_CONTRACT_PATH = Path(
    "/tmp/asimov_v1_effort_limit_contract_04_03_06_test.yaml"
)

REPORT_PATH = Path(
    "/tmp/layer_04_03_06_effort_limit_report.json"
)

CHECKER_LOG_PATH = Path(
    "/tmp/layer_04_03_06_effort_checker.log"
)

TARGET_JOINT = "left_elbow_joint"

STATUS_UNKNOWN = 0
STATUS_OK = 1
STATUS_WARNING = 2
STATUS_VIOLATION = 3
STATUS_INVALID = 4


class ValidationNode(Node):
    """ROS node that publishes synthetic state messages and records checker output."""

    def __init__(self) -> None:
        super().__init__(
            "effort_limit_fault_injection_validator"
        )

        self.publisher = self.create_publisher(
            HumanoidState,
            TEST_STATE_TOPIC,
            qos_profile_sensor_data,
        )

        self.subscription = self.create_subscription(
            String,
            TEST_STATUS_TOPIC,
            self._on_status,
            10,
        )

        self.latest_status: Optional[dict[str, Any]] = None
        self.status_count = 0
        self.sequence = 0

    def _on_status(self, message: String) -> None:
        try:
            payload = json.loads(message.data)
        except json.JSONDecodeError:
            return

        if not isinstance(payload, dict):
            return

        self.latest_status = payload
        self.status_count += 1

    def next_sequence(self) -> int:
        self.sequence += 1
        return self.sequence


def spin_once(
    node: ValidationNode,
    timeout_sec: float = 0.02,
) -> None:
    rclpy.spin_once(
        node,
        timeout_sec=timeout_sec,
    )


def wait_for_status(
    node: ValidationNode,
    predicate: Callable[[dict[str, Any]], bool],
    timeout_sec: float = 3.0,
) -> Optional[dict[str, Any]]:
    """Poll until the checker publishes a status payload that satisfies the predicate."""
    deadline = time.monotonic() + timeout_sec

    while time.monotonic() < deadline:
        spin_once(node)

        payload = node.latest_status

        if (
            payload is not None
            and predicate(payload)
        ):
            return copy.deepcopy(payload)

    return None

def wait_for_status_publisher(
    node: ValidationNode,
    timeout_sec: float = 10.0,
) -> bool:
    """Wait until the checker has published its status topic to the ROS graph."""
    deadline = time.monotonic() + timeout_sec

    while time.monotonic() < deadline:
        spin_once(node)

        if (
            node.count_publishers(
                TEST_STATUS_TOPIC
            )
            == 1
        ):
            return True

    return False


def publish_until_status(
    node: ValidationNode,
    message: HumanoidState,
    predicate: Callable[[dict[str, Any]], bool],
    timeout_sec: float = 3.0,
) -> Optional[dict[str, Any]]:
    """Publish a synthetic state repeatedly until the checker reports the expected status."""
    deadline = time.monotonic() + timeout_sec
    next_publish = 0.0

    while time.monotonic() < deadline:
        now = time.monotonic()

        if now >= next_publish:
            node.publisher.publish(message)
            next_publish = now + 0.03

        spin_once(node)

        payload = node.latest_status

        if (
            payload is not None
            and predicate(payload)
        ):
            return copy.deepcopy(payload)

    return None


def make_state(
    node: ValidationNode,
    canonical_names: list[str],
    efforts: Optional[list[float]] = None,
    *,
    effort_valid: bool = True,
    joint_state_valid: bool = True,
    synchronized: bool = True,
) -> HumanoidState:
    # Build a synthetic state message with the requested effort values and metadata.
    message = HumanoidState()

    message.sequence = node.next_sequence()

    message.header.frame_id = "pelvis_link"

    message.joint_age_sec = 0.0
    message.imu_age_sec = 0.0
    message.source_skew_sec = 0.0

    message.joint_names = list(canonical_names)

    message.position = [
        0.0
        for _ in canonical_names
    ]

    message.velocity = [
        0.0
        for _ in canonical_names
    ]

    if efforts is None:
        efforts = [
            0.0
            for _ in canonical_names
        ]

    message.effort = list(efforts)

    message.effort_valid = effort_valid
    message.joint_state_valid = joint_state_valid
    message.imu_valid = True
    message.synchronized = synchronized

    message.pelvis_orientation.w = 1.0

    return message


def summarize(
    payload: Optional[dict[str, Any]],
) -> dict[str, Any]:
    if payload is None:
        return {
            "status": None,
            "status_name": None,
        }

    return {
        "status":
            payload.get("limit_status"),

        "status_name":
            payload.get("limit_status_name"),

        "observed_status":
            payload.get("observed_limit_status"),

        "observed_status_name":
            payload.get("observed_limit_status_name"),

        "invalid_reasons":
            payload.get("invalid_reasons", []),

        "warning_joints":
            payload.get("warning_joints", []),

        "violation_joints":
            payload.get("violation_joints", []),

        "warning_joint_count":
            payload.get("warning_joint_count"),

        "violation_joint_count":
            payload.get("violation_joint_count"),

        "worst_joint":
            payload.get("worst_joint"),

        "worst_rated_ratio":
            payload.get("worst_rated_ratio"),

        "joint_order_matches_contract":
            payload.get(
                "joint_order_matches_contract"
            ),

        "joint_order_reordered_by_name":
            payload.get(
                "joint_order_reordered_by_name"
            ),
    }


def add_result(
    results: list[dict[str, Any]],
    name: str,
    passed: bool,
    payload: Optional[dict[str, Any]],
    detail: str,
) -> None:
    record = {
        "name": name,
        "passed": bool(passed),
        "detail": detail,
        "observation": summarize(payload),
    }

    results.append(record)

    print(
        f"{'PASS' if passed else 'FAIL'}: "
        f"{name} — {detail}"
    )


def load_and_prepare_test_contract() -> tuple[
    list[str],
    float,
    float,
]:
    """Load the production contract, verify its shape, and write a temporary test copy."""
    package_share = Path(
        get_package_share_directory(
            "humanoid_safety"
        )
    )

    production_path = (
        package_share
        / "config"
        / "asimov_v1_effort_limit_contract.yaml"
    )

    with production_path.open(
        "r",
        encoding="utf-8",
    ) as stream:
        contract = yaml.safe_load(stream)

    if not isinstance(contract, dict):
        raise RuntimeError(
            "Production effort contract is not a mapping."
        )

    if contract.get("schema_version") != 2:
        raise RuntimeError(
            "Expected effort contract schema 2."
        )

    joints = contract.get("joints")

    if (
        not isinstance(joints, list)
        or len(joints) != 25
    ):
        raise RuntimeError(
            "Expected exactly 25 joint contracts."
        )

    canonical_names = [
        str(entry["name"])
        for entry in joints
    ]

    if len(set(canonical_names)) != 25:
        raise RuntimeError(
            "Canonical joint names are not unique."
        )

    by_name = {
        str(entry["name"]): entry
        for entry in joints
    }

    if TARGET_JOINT not in by_name:
        raise RuntimeError(
            f"Missing test joint {TARGET_JOINT}."
        )

    target = by_name[TARGET_JOINT]

    rated = float(
        target["rated_torque_nm"]
    )

    peak = float(
        target["peak_torque_nm"]
    )

    if (
        not math.isfinite(rated)
        or not math.isfinite(peak)
        or rated <= 0.0
        or peak < rated
    ):
        raise RuntimeError(
            "Target torque contract is invalid."
        )

    qualification = contract.get(
        "qualification"
    )

    if not isinstance(
        qualification,
        dict,
    ):
        raise RuntimeError(
            "Qualification section missing."
        )

    if (
        qualification.get(
            "hardware_specification_complete"
        )
        is not True
    ):
        raise RuntimeError(
            "Hardware specification is not complete."
        )

    if (
        qualification.get(
            "hardware_torque_limits_validated"
        )
        is not True
    ):
        raise RuntimeError(
            "Hardware torque limits are not validated."
        )

    #
    # TEST-ONLY qualification override.
    #
    # This temporary copy is used only with synthetic test
    # messages on /test/... topics.
    #
    qualification[
        "backend_semantics_approved"
    ] = True

    qualification[
        "peak_duration_validated"
    ] = True

    qualification[
        "production_enforcement_enabled"
    ] = True

    contract[
        "contract_name"
    ] = (
        "asimov_v1_joint_effort_limits_"
        "LAYER_04_03_06_TEST_ONLY"
    )

    with TEMP_CONTRACT_PATH.open(
        "w",
        encoding="utf-8",
    ) as stream:
        yaml.safe_dump(
            contract,
            stream,
            sort_keys=False,
        )

    return (
        canonical_names,
        rated,
        peak,
    )


def start_test_checker(
    log_stream: Any,
) -> subprocess.Popen[Any]:
    """Launch the checker node with the temporary test contract and test topics."""
    command = [
        "ros2",
        "run",
        "humanoid_safety",
        "effort_limit_checker_node",
        "--ros-args",

        "-r",
        f"__node:={TEST_CHECKER_NODE}",

        "-p",
        (
            "synchronized_state_topic:="
            f"{TEST_STATE_TOPIC}"
        ),

        "-p",
        (
            "status_topic:="
            f"{TEST_STATUS_TOPIC}"
        ),

        "-p",
        (
            "diagnostics_topic:="
            f"{TEST_DIAGNOSTICS_TOPIC}"
        ),

        "-p",
        (
            "contract_path:="
            f"{TEMP_CONTRACT_PATH}"
        ),

        "-p",
        "publish_period_sec:=0.02",

        "-p",
        "use_sim_time:=false",
    ]

    return subprocess.Popen(
        command,
        stdout=log_stream,
        stderr=subprocess.STDOUT,
        start_new_session=True,
    )


def stop_process(
    process: Optional[subprocess.Popen[Any]],
) -> None:
    if process is None:
        return

    if process.poll() is not None:
        return

    try:
        os.killpg(
            process.pid,
            signal.SIGINT,
        )

        process.wait(
            timeout=3.0
        )

    except (
        ProcessLookupError,
        subprocess.TimeoutExpired,
    ):
        try:
            os.killpg(
                process.pid,
                signal.SIGTERM,
            )

            process.wait(
                timeout=2.0
            )

        except (
            ProcessLookupError,
            subprocess.TimeoutExpired,
        ):
            try:
                os.killpg(
                    process.pid,
                    signal.SIGKILL,
                )
            except ProcessLookupError:
                pass


def main() -> int:
    """Run the deterministic validation cases and write a JSON report."""
    results: list[dict[str, Any]] = []

    checker_process: Optional[
        subprocess.Popen[Any]
    ] = None

    validation_node: Optional[
        ValidationNode
    ] = None

    log_stream = None

    try:
        (
            canonical_names,
            rated,
            peak,
        ) = load_and_prepare_test_contract()

        print(
            f"TEST JOINT: {TARGET_JOINT}"
        )
        print(
            f"RATED TORQUE: {rated:.6f} N*m"
        )
        print(
            f"PEAK TORQUE: {peak:.6f} N*m"
        )
        print(
            f"TEST CONTRACT: {TEMP_CONTRACT_PATH}"
        )

        log_stream = CHECKER_LOG_PATH.open(
            "w",
            encoding="utf-8",
        )

        checker_process = start_test_checker(
            log_stream
        )

        rclpy.init()

        validation_node = ValidationNode()

        #
        # 01 — Startup without source state.
        #
        # Wait for DDS discovery before evaluating the
        # startup state. This removes process/discovery
        # timing from the actual UNKNOWN-state test.
        #
        publisher_ready = (
            wait_for_status_publisher(
                validation_node,
                timeout_sec=10.0,
            )
        )

        payload = None

        if publisher_ready:
            payload = wait_for_status(
                validation_node,
                lambda p:
                    p.get("limit_status")
                    == STATUS_UNKNOWN
                    and p.get(
                        "state_received"
                    )
                    is False,
                timeout_sec=5.0,
            )

        add_result(
            results,
            "01_STARTUP_UNKNOWN",
            (
                publisher_ready
                and payload is not None
            ),
            payload,
            (
                "status publisher discovered and "
                "no source state -> UNKNOWN"
            ),
        )

        #
        # 02 — Baseline all-zero effort.
        #
        baseline = make_state(
            validation_node,
            canonical_names,
        )

        payload = publish_until_status(
            validation_node,
            baseline,
            lambda p:
                p.get("limit_status")
                == STATUS_OK
                and p.get(
                    "observed_limit_status"
                )
                == STATUS_OK,
        )

        add_result(
            results,
            "02_BASELINE_OK",
            payload is not None,
            payload,
            "25 finite zero efforts -> OK",
        )

        target_index = (
            canonical_names.index(
                TARGET_JOINT
            )
        )

        #
        # 03 — Exactly rated torque.
        #
        efforts = [
            0.0
            for _ in canonical_names
        ]

        efforts[target_index] = rated

        state = make_state(
            validation_node,
            canonical_names,
            efforts,
        )

        payload = publish_until_status(
            validation_node,
            state,
            lambda p:
                p.get("limit_status")
                == STATUS_WARNING
                and TARGET_JOINT
                in p.get(
                    "warning_joints",
                    [],
                ),
        )

        add_result(
            results,
            "03_RATED_BOUNDARY_WARNING",
            payload is not None,
            payload,
            (
                f"|tau| = rated = {rated:.6f} "
                "N*m -> WARNING"
            ),
        )

        #
        # 04 — Exactly peak torque.
        #
        efforts = [
            0.0
            for _ in canonical_names
        ]

        efforts[target_index] = peak

        state = make_state(
            validation_node,
            canonical_names,
            efforts,
        )

        payload = publish_until_status(
            validation_node,
            state,
            lambda p:
                p.get("limit_status")
                == STATUS_WARNING
                and TARGET_JOINT
                in p.get(
                    "warning_joints",
                    [],
                ),
        )

        add_result(
            results,
            "04_PEAK_BOUNDARY_WARNING",
            payload is not None,
            payload,
            (
                f"|tau| = peak = {peak:.6f} "
                "N*m -> WARNING"
            ),
        )

        #
        # 05 — Positive over-peak.
        #
        over_peak = (
            peak
            + max(
                0.1,
                peak * 0.01,
            )
        )

        efforts = [
            0.0
            for _ in canonical_names
        ]

        efforts[target_index] = over_peak

        state = make_state(
            validation_node,
            canonical_names,
            efforts,
        )

        payload = publish_until_status(
            validation_node,
            state,
            lambda p:
                p.get("limit_status")
                == STATUS_VIOLATION
                and TARGET_JOINT
                in p.get(
                    "violation_joints",
                    [],
                ),
        )

        add_result(
            results,
            "05_POSITIVE_OVER_PEAK_VIOLATION",
            payload is not None,
            payload,
            (
                f"tau = +{over_peak:.6f} "
                "N*m -> VIOLATION"
            ),
        )

        #
        # 06 — Negative over-peak proves absolute-value check.
        #
        efforts[target_index] = -over_peak

        state = make_state(
            validation_node,
            canonical_names,
            efforts,
        )

        payload = publish_until_status(
            validation_node,
            state,
            lambda p:
                p.get("limit_status")
                == STATUS_VIOLATION
                and TARGET_JOINT
                in p.get(
                    "violation_joints",
                    [],
                ),
        )

        add_result(
            results,
            "06_NEGATIVE_OVER_PEAK_VIOLATION",
            payload is not None,
            payload,
            (
                f"tau = -{over_peak:.6f} "
                "N*m -> VIOLATION"
            ),
        )

        #
        # 07 — effort_valid=false.
        #
        state = make_state(
            validation_node,
            canonical_names,
            effort_valid=False,
        )

        payload = publish_until_status(
            validation_node,
            state,
            lambda p:
                p.get("limit_status")
                == STATUS_INVALID
                and "EFFORT_INVALID"
                in p.get(
                    "invalid_reasons",
                    [],
                ),
        )

        add_result(
            results,
            "07_EFFORT_VALID_FALSE",
            payload is not None,
            payload,
            "effort_valid=false -> INVALID",
        )

        #
        # 08 — Nonfinite effort.
        #
        efforts = [
            0.0
            for _ in canonical_names
        ]

        efforts[target_index] = math.nan

        state = make_state(
            validation_node,
            canonical_names,
            efforts,
        )

        payload = publish_until_status(
            validation_node,
            state,
            lambda p:
                p.get("limit_status")
                == STATUS_INVALID
                and "EFFORT_NONFINITE"
                in p.get(
                    "invalid_reasons",
                    [],
                ),
        )

        add_result(
            results,
            "08_NONFINITE_EFFORT",
            payload is not None,
            payload,
            "NaN effort -> INVALID",
        )

        #
        # 09 — Unsynchronized source.
        #
        state = make_state(
            validation_node,
            canonical_names,
            synchronized=False,
        )

        payload = publish_until_status(
            validation_node,
            state,
            lambda p:
                p.get("limit_status")
                == STATUS_INVALID
                and "STATE_NOT_SYNCHRONIZED"
                in p.get(
                    "invalid_reasons",
                    [],
                ),
        )

        add_result(
            results,
            "09_UNSYNCHRONIZED_STATE",
            payload is not None,
            payload,
            "synchronized=false -> INVALID",
        )

        #
        # 10 — Wrong canonical name.
        #
        wrong_names = list(
            canonical_names
        )

        wrong_names[0] = (
            "invalid_test_joint_name"
        )

        state = make_state(
            validation_node,
            wrong_names,
        )

        payload = publish_until_status(
            validation_node,
            state,
            lambda p:
                p.get("limit_status")
                == STATUS_INVALID
                and (
                    "MISSING_CANONICAL_JOINTS"
                    in p.get(
                        "invalid_reasons",
                        [],
                    )
                )
                and (
                    "UNEXPECTED_JOINTS"
                    in p.get(
                        "invalid_reasons",
                        [],
                    )
                ),
        )

        add_result(
            results,
            "10_WRONG_JOINT_NAME",
            payload is not None,
            payload,
            "wrong canonical name -> INVALID",
        )

        #
        # 11 — Same canonical set, reordered.
        #
        reordered_names = list(
            canonical_names
        )

        reordered_names[0], reordered_names[1] = (
            reordered_names[1],
            reordered_names[0],
        )

        state = make_state(
            validation_node,
            reordered_names,
        )

        payload = publish_until_status(
            validation_node,
            state,
            lambda p:
                p.get("limit_status")
                == STATUS_OK
                and p.get(
                    "joint_order_reordered_by_name"
                )
                is True,
        )

        add_result(
            results,
            "11_REORDER_BY_NAME_OK",
            payload is not None,
            payload,
            "valid 25-joint set in different order -> OK",
        )

        #
        # Return to canonical baseline before timeout test.
        #
        baseline = make_state(
            validation_node,
            canonical_names,
        )

        payload = publish_until_status(
            validation_node,
            baseline,
            lambda p:
                p.get("limit_status")
                == STATUS_OK,
        )

        baseline_reached = (
            payload is not None
        )

        #
        # 12 — Stop publishing and wait for steady-clock timeout.
        #
        stale_payload = None

        if baseline_reached:
            stale_payload = wait_for_status(
                validation_node,
                lambda p:
                    p.get("limit_status")
                    == STATUS_INVALID
                    and "STATE_TIMEOUT"
                    in p.get(
                        "invalid_reasons",
                        [],
                    ),
                timeout_sec=2.0,
            )

        add_result(
            results,
            "12_STALE_INPUT",
            stale_payload is not None,
            stale_payload,
            "input stops > timeout -> INVALID/STATE_TIMEOUT",
        )

        #
        # 13 — Fresh data recovers deterministically.
        #
        recovery = make_state(
            validation_node,
            canonical_names,
        )

        payload = publish_until_status(
            validation_node,
            recovery,
            lambda p:
                p.get("limit_status")
                == STATUS_OK
                and p.get(
                    "observed_limit_status"
                )
                == STATUS_OK,
        )

        add_result(
            results,
            "13_RECOVERY_OK",
            payload is not None,
            payload,
            "fresh valid state restores OK",
        )

    except Exception as error:
        print(
            "VALIDATION EXCEPTION: "
            f"{type(error).__name__}: {error}",
            file=sys.stderr,
        )

        results.append(
            {
                "name":
                    "VALIDATION_EXCEPTION",

                "passed":
                    False,

                "detail":
                    (
                        f"{type(error).__name__}: "
                        f"{error}"
                    ),

                "observation":
                    {},
            }
        )

    finally:
        if validation_node is not None:
            validation_node.destroy_node()

        if rclpy.ok():
            rclpy.shutdown()

        stop_process(
            checker_process
        )

        if log_stream is not None:
            log_stream.close()

    overall_pass = (
        len(results) == 13
        and all(
            result["passed"]
            for result in results
        )
    )

    report = {
        "layer":
            "04-03.06",

        "test":
            "deterministic_effort_limit_fault_injection",

        "overall_pass":
            overall_pass,

        "test_state_topic":
            TEST_STATE_TOPIC,

        "test_status_topic":
            TEST_STATUS_TOPIC,

        "temporary_contract":
            str(TEMP_CONTRACT_PATH),

        "checker_log":
            str(CHECKER_LOG_PATH),

        "results":
            results,
    }

    with REPORT_PATH.open(
        "w",
        encoding="utf-8",
    ) as stream:
        json.dump(
            report,
            stream,
            indent=2,
            sort_keys=True,
            allow_nan=False,
        )

    print()
    print(
        "========================================"
    )
    print(
        "LAYER 04-03.06 RESULT:",
        "PASS" if overall_pass else "FAIL",
    )
    print(
        "REPORT:",
        REPORT_PATH,
    )
    print(
        "CHECKER LOG:",
        CHECKER_LOG_PATH,
    )
    print(
        "========================================"
    )

    return (
        0
        if overall_pass
        else 1
    )


if __name__ == "__main__":
    raise SystemExit(
        main()
    )
