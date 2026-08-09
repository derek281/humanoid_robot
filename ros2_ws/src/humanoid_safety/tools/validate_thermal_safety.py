#!/usr/bin/env python3

from __future__ import annotations

import copy
import json
import signal
import subprocess
import time
from pathlib import Path
from typing import Any, Callable

import rclpy
import yaml
from ament_index_python.packages import get_package_share_directory
from rclpy.node import Node
from std_msgs.msg import String


TEST_STATE_TOPIC = "/test/thermal/state"
TEST_STATUS_TOPIC = "/test/thermal/status"
TEST_DIAGNOSTICS_TOPIC = "/test/thermal/diagnostics"
TEST_NODE_NAME = "thermal_safety_test_node"

TEST_CONTRACT_PATH = Path(
    "/tmp/asimov_v1_thermal_limit_contract_04_04_06_test.yaml"
)
REPORT_PATH = Path(
    "/tmp/layer_04_04_06_thermal_safety_report.json"
)
CHECKER_LOG_PATH = Path(
    "/tmp/layer_04_04_06_thermal_safety.log"
)

STATUS_UNKNOWN = 0
STATUS_OK = 1
STATUS_WARNING = 2
STATUS_CRITICAL = 3
STATUS_INVALID = 4

WARNING_TEMP_C = 70.0
CRITICAL_TEMP_C = 80.0
HYSTERESIS_C = 5.0
BASELINE_TEMP_C = 20.0

ACTUATOR_TEST_SOURCE = "left_elbow_joint"
COMPUTE_TEST_SOURCE = "jetson_orin_nx"


class ValidationNode(Node):
    def __init__(self) -> None:
        super().__init__("thermal_safety_validation_node")
        self.publisher = self.create_publisher(
            String,
            TEST_STATE_TOPIC,
            10,
        )
        self.subscription = self.create_subscription(
            String,
            TEST_STATUS_TOPIC,
            self._on_status,
            10,
        )
        self.latest_status: dict[str, Any] | None = None

    def _on_status(self, message: String) -> None:
        try:
            payload = json.loads(message.data)
        except Exception:
            return

        if isinstance(payload, dict):
            self.latest_status = payload

    def publish_payload(self, payload: dict[str, Any]) -> None:
        message = String()
        message.data = json.dumps(
            payload,
            separators=(",", ":"),
            sort_keys=True,
            allow_nan=True,
        )
        self.publisher.publish(message)

    def publish_raw(self, data: str) -> None:
        message = String()
        message.data = data
        self.publisher.publish(message)


def spin_once(node: Node, timeout_sec: float = 0.02) -> None:
    rclpy.spin_once(node, timeout_sec=timeout_sec)


def output_sequence(node: ValidationNode) -> int:
    payload = node.latest_status
    if not isinstance(payload, dict):
        return -1

    value = payload.get("output_sequence")
    if isinstance(value, bool) or not isinstance(value, int):
        return -1

    return value


def wait_for_graph(
    node: ValidationNode,
    timeout_sec: float = 10.0,
) -> bool:
    deadline = time.monotonic() + timeout_sec

    while time.monotonic() < deadline:
        spin_once(node)

        if (
            node.count_publishers(TEST_STATUS_TOPIC) == 1
            and node.count_subscribers(TEST_STATE_TOPIC) == 1
        ):
            return True

    return False


def wait_for_status(
    node: ValidationNode,
    predicate: Callable[[dict[str, Any]], bool],
    *,
    min_sequence: int = -1,
    timeout_sec: float = 3.0,
) -> dict[str, Any] | None:
    deadline = time.monotonic() + timeout_sec

    while time.monotonic() < deadline:
        spin_once(node)

        payload = node.latest_status
        if not isinstance(payload, dict):
            continue

        sequence = payload.get("output_sequence")
        if (
            isinstance(sequence, bool)
            or not isinstance(sequence, int)
            or sequence <= min_sequence
        ):
            continue

        try:
            matched = predicate(payload)
        except Exception:
            matched = False

        if matched:
            return payload

    return None


def publish_until_status(
    node: ValidationNode,
    payload: dict[str, Any],
    predicate: Callable[[dict[str, Any]], bool],
    *,
    timeout_sec: float = 3.0,
) -> dict[str, Any] | None:
    start_sequence = output_sequence(node)
    deadline = time.monotonic() + timeout_sec
    next_publish = 0.0

    while time.monotonic() < deadline:
        now = time.monotonic()

        if now >= next_publish:
            node.publish_payload(payload)
            next_publish = now + 0.05

        spin_once(node)

        status = node.latest_status
        if not isinstance(status, dict):
            continue

        sequence = status.get("output_sequence")
        if (
            isinstance(sequence, bool)
            or not isinstance(sequence, int)
            or sequence <= start_sequence
        ):
            continue

        try:
            matched = predicate(status)
        except Exception:
            matched = False

        if matched:
            return status

    return None


def publish_raw_until_status(
    node: ValidationNode,
    raw_data: str,
    predicate: Callable[[dict[str, Any]], bool],
    *,
    timeout_sec: float = 3.0,
) -> dict[str, Any] | None:
    start_sequence = output_sequence(node)
    deadline = time.monotonic() + timeout_sec
    next_publish = 0.0

    while time.monotonic() < deadline:
        now = time.monotonic()

        if now >= next_publish:
            node.publish_raw(raw_data)
            next_publish = now + 0.05

        spin_once(node)

        status = node.latest_status
        if not isinstance(status, dict):
            continue

        sequence = status.get("output_sequence")
        if (
            isinstance(sequence, bool)
            or not isinstance(sequence, int)
            or sequence <= start_sequence
        ):
            continue

        try:
            matched = predicate(status)
        except Exception:
            matched = False

        if matched:
            return status

    return None


def create_test_contract() -> dict[str, Any]:
    package_share = Path(
        get_package_share_directory("humanoid_safety")
    )
    production_path = (
        package_share
        / "config"
        / "asimov_v1_thermal_limit_contract.yaml"
    )

    if not production_path.is_file():
        raise RuntimeError(
            f"Production thermal contract not found: {production_path}"
        )

    with production_path.open("r", encoding="utf-8") as stream:
        production = yaml.safe_load(stream)

    if not isinstance(production, dict):
        raise RuntimeError("Production thermal contract is invalid.")

    actuators = production.get("actuators")
    computers = production.get("computers")

    if not isinstance(actuators, list) or len(actuators) != 25:
        raise RuntimeError(
            "Production contract must contain exactly 25 actuators."
        )

    if not isinstance(computers, list) or len(computers) != 2:
        raise RuntimeError(
            "Production contract must contain exactly 2 computers."
        )

    test_contract = copy.deepcopy(production)
    qualification = test_contract["qualification"]

    qualification[
        "actuator_temperature_semantics_approved"
    ] = True
    qualification["actuator_limits_validated"] = True
    qualification[
        "compute_temperature_semantics_approved"
    ] = True
    qualification["compute_limits_validated"] = True
    qualification["production_enforcement_enabled"] = True

    for group_name in ("actuators", "computers"):
        for entry in test_contract[group_name]:
            entry["warning_temperature_c"] = WARNING_TEMP_C
            entry["critical_temperature_c"] = CRITICAL_TEMP_C
            entry["hysteresis_c"] = HYSTERESIS_C
            entry["limits_validated"] = True

    with TEST_CONTRACT_PATH.open("w", encoding="utf-8") as stream:
        yaml.safe_dump(
            test_contract,
            stream,
            sort_keys=False,
        )

    return test_contract


def make_baseline_payload(
    contract: dict[str, Any],
) -> dict[str, Any]:
    sources: list[dict[str, Any]] = []

    for entry in contract["actuators"]:
        sources.append(
            {
                "name": entry["name"],
                "domain": "actuator",
                "temperature_c": BASELINE_TEMP_C,
                "source_valid": True,
                "communication_ok": True,
            }
        )

    for entry in contract["computers"]:
        sources.append(
            {
                "name": entry["name"],
                "domain": "compute",
                "temperature_c": BASELINE_TEMP_C,
                "source_valid": True,
                "communication_ok": True,
            }
        )

    return {
        "schema_version": 1,
        "sequence": 1,
        "sources": sources,
    }


def find_source(
    payload: dict[str, Any],
    name: str,
) -> dict[str, Any]:
    for source in payload["sources"]:
        if source.get("name") == name:
            return source

    raise RuntimeError(f"Source not found: {name}")


def payload_with_temperature(
    baseline: dict[str, Any],
    name: str,
    temperature_c: float,
) -> dict[str, Any]:
    payload = copy.deepcopy(baseline)
    find_source(payload, name)["temperature_c"] = temperature_c
    return payload


def summarize(
    payload: dict[str, Any] | None,
) -> dict[str, Any]:
    if not isinstance(payload, dict):
        return {
            "thermal_status": None,
            "thermal_status_name": None,
        }

    return {
        "thermal_status": payload.get("thermal_status"),
        "thermal_status_name": payload.get("thermal_status_name"),
        "observed_thermal_status": payload.get(
            "observed_thermal_status"
        ),
        "observed_thermal_status_name": payload.get(
            "observed_thermal_status_name"
        ),
        "invalid_reasons": payload.get("invalid_reasons", []),
        "warning_sources": payload.get("warning_sources", []),
        "critical_sources": payload.get("critical_sources", []),
        "invalid_sources": payload.get("invalid_sources", []),
        "qualification_reasons": payload.get(
            "qualification_reasons", []
        ),
        "input_received": payload.get("input_received"),
        "input_age_sec": payload.get("input_age_sec"),
    }


def add_result(
    results: list[dict[str, Any]],
    name: str,
    passed: bool,
    payload: dict[str, Any] | None,
    detail: str,
) -> None:
    results.append(
        {
            "name": name,
            "passed": bool(passed),
            "detail": detail,
            "observation": summarize(payload),
        }
    )

    print(("PASS" if passed else "FAIL") + f": {name} — {detail}")


def status_equals(
    expected: int,
) -> Callable[[dict[str, Any]], bool]:
    return lambda payload: payload.get("thermal_status") == expected


def start_checker() -> tuple[subprocess.Popen, Any]:
    log_stream = CHECKER_LOG_PATH.open("w", encoding="utf-8")

    command = [
        "ros2",
        "run",
        "humanoid_safety",
        "thermal_safety_node",
        "--ros-args",
        "-r",
        f"__node:={TEST_NODE_NAME}",
        "-p",
        f"thermal_state_topic:={TEST_STATE_TOPIC}",
        "-p",
        f"thermal_status_topic:={TEST_STATUS_TOPIC}",
        "-p",
        f"diagnostics_topic:={TEST_DIAGNOSTICS_TOPIC}",
        "-p",
        f"contract_path:={TEST_CONTRACT_PATH}",
        "-p",
        "state_timeout_sec:=0.30",
        "-p",
        "publish_period_sec:=0.02",
        "-p",
        "use_sim_time:=false",
    ]

    process = subprocess.Popen(
        command,
        stdout=log_stream,
        stderr=subprocess.STDOUT,
        text=True,
    )

    return process, log_stream


def stop_checker(
    process: subprocess.Popen | None,
    log_stream: Any,
) -> None:
    if process is not None and process.poll() is None:
        try:
            process.send_signal(signal.SIGINT)
            process.wait(timeout=3.0)
        except subprocess.TimeoutExpired:
            process.terminate()
            try:
                process.wait(timeout=2.0)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=2.0)

    if log_stream is not None:
        log_stream.close()


def main() -> int:
    results: list[dict[str, Any]] = []
    process = None
    log_stream = None
    validation_node = None

    test_contract = create_test_contract()
    baseline = make_baseline_payload(test_contract)

    print("ACTUATOR TEST SOURCE:", ACTUATOR_TEST_SOURCE)
    print("COMPUTE TEST SOURCE:", COMPUTE_TEST_SOURCE)
    print("WARNING:", f"{WARNING_TEMP_C:.1f} C")
    print("CRITICAL:", f"{CRITICAL_TEMP_C:.1f} C")
    print("HYSTERESIS:", f"{HYSTERESIS_C:.1f} C")
    print("TEST CONTRACT:", TEST_CONTRACT_PATH)

    rclpy.init()

    try:
        validation_node = ValidationNode()
        process, log_stream = start_checker()

        if not wait_for_graph(validation_node, timeout_sec=10.0):
            raise RuntimeError(
                "Test checker ROS graph was not discovered."
            )

        observation = wait_for_status(
            validation_node,
            lambda p: (
                p.get("thermal_status") == STATUS_UNKNOWN
                and p.get("input_received") is False
            ),
            timeout_sec=5.0,
        )
        add_result(
            results,
            "01_STARTUP_UNKNOWN",
            observation is not None,
            observation,
            "no thermal input -> UNKNOWN",
        )

        observation = publish_until_status(
            validation_node,
            baseline,
            lambda p: (
                p.get("thermal_status") == STATUS_OK
                and p.get("observed_thermal_status") == STATUS_OK
            ),
        )
        add_result(
            results,
            "02_BASELINE_OK",
            observation is not None,
            observation,
            "27 valid sources at 20 C -> OK",
        )

        payload = payload_with_temperature(
            baseline,
            ACTUATOR_TEST_SOURCE,
            WARNING_TEMP_C,
        )
        observation = publish_until_status(
            validation_node,
            payload,
            lambda p: (
                p.get("thermal_status") == STATUS_WARNING
                and ACTUATOR_TEST_SOURCE
                in p.get("warning_sources", [])
            ),
        )
        add_result(
            results,
            "03_WARNING_BOUNDARY",
            observation is not None,
            observation,
            "actuator at 70 C -> WARNING",
        )

        payload = payload_with_temperature(
            baseline,
            ACTUATOR_TEST_SOURCE,
            67.0,
        )
        observation = publish_until_status(
            validation_node,
            payload,
            lambda p: (
                p.get("thermal_status") == STATUS_WARNING
                and ACTUATOR_TEST_SOURCE
                in p.get("warning_sources", [])
            ),
        )
        add_result(
            results,
            "04_WARNING_HYSTERESIS_HOLD",
            observation is not None,
            observation,
            "67 C remains WARNING after warning entry",
        )

        payload = payload_with_temperature(
            baseline,
            ACTUATOR_TEST_SOURCE,
            64.9,
        )
        observation = publish_until_status(
            validation_node,
            payload,
            status_equals(STATUS_OK),
        )
        add_result(
            results,
            "05_WARNING_HYSTERESIS_CLEAR",
            observation is not None,
            observation,
            "64.9 C clears WARNING -> OK",
        )

        publish_until_status(
            validation_node,
            baseline,
            status_equals(STATUS_OK),
        )

        payload = payload_with_temperature(
            baseline,
            ACTUATOR_TEST_SOURCE,
            CRITICAL_TEMP_C,
        )
        observation = publish_until_status(
            validation_node,
            payload,
            lambda p: (
                p.get("thermal_status") == STATUS_CRITICAL
                and ACTUATOR_TEST_SOURCE
                in p.get("critical_sources", [])
            ),
        )
        add_result(
            results,
            "06_CRITICAL_BOUNDARY",
            observation is not None,
            observation,
            "actuator at 80 C -> CRITICAL",
        )

        payload = payload_with_temperature(
            baseline,
            ACTUATOR_TEST_SOURCE,
            77.0,
        )
        observation = publish_until_status(
            validation_node,
            payload,
            lambda p: (
                p.get("thermal_status") == STATUS_CRITICAL
                and ACTUATOR_TEST_SOURCE
                in p.get("critical_sources", [])
            ),
        )
        add_result(
            results,
            "07_CRITICAL_HYSTERESIS_HOLD",
            observation is not None,
            observation,
            "77 C remains CRITICAL after critical entry",
        )

        payload = payload_with_temperature(
            baseline,
            ACTUATOR_TEST_SOURCE,
            74.0,
        )
        observation = publish_until_status(
            validation_node,
            payload,
            lambda p: (
                p.get("thermal_status") == STATUS_WARNING
                and ACTUATOR_TEST_SOURCE
                in p.get("warning_sources", [])
            ),
        )
        add_result(
            results,
            "08_CRITICAL_TO_WARNING",
            observation is not None,
            observation,
            "74 C exits CRITICAL but remains WARNING",
        )

        publish_until_status(
            validation_node,
            baseline,
            status_equals(STATUS_OK),
        )

        payload = payload_with_temperature(
            baseline,
            COMPUTE_TEST_SOURCE,
            CRITICAL_TEMP_C,
        )
        observation = publish_until_status(
            validation_node,
            payload,
            lambda p: (
                p.get("thermal_status") == STATUS_CRITICAL
                and COMPUTE_TEST_SOURCE
                in p.get("critical_sources", [])
            ),
        )
        add_result(
            results,
            "09_COMPUTE_CRITICAL",
            observation is not None,
            observation,
            "Jetson synthetic temperature at 80 C -> CRITICAL",
        )

        payload = copy.deepcopy(baseline)
        payload["sources"] = [
            source
            for source in payload["sources"]
            if source["name"] != ACTUATOR_TEST_SOURCE
        ]
        observation = publish_until_status(
            validation_node,
            payload,
            lambda p: (
                p.get("thermal_status") == STATUS_INVALID
                and "REQUIRED_SOURCES_MISSING"
                in p.get("invalid_reasons", [])
                and ACTUATOR_TEST_SOURCE
                in p.get("invalid_sources", [])
            ),
        )
        add_result(
            results,
            "10_REQUIRED_SOURCE_MISSING",
            observation is not None,
            observation,
            "missing required actuator -> INVALID",
        )

        payload = copy.deepcopy(baseline)
        find_source(
            payload,
            ACTUATOR_TEST_SOURCE,
        )["domain"] = "compute"
        observation = publish_until_status(
            validation_node,
            payload,
            lambda p: (
                p.get("thermal_status") == STATUS_INVALID
                and ACTUATOR_TEST_SOURCE
                in p.get("invalid_sources", [])
            ),
        )
        add_result(
            results,
            "11_DOMAIN_MISMATCH",
            observation is not None,
            observation,
            "actuator reported as compute source -> INVALID",
        )

        payload = copy.deepcopy(baseline)
        find_source(
            payload,
            ACTUATOR_TEST_SOURCE,
        )["source_valid"] = False
        observation = publish_until_status(
            validation_node,
            payload,
            lambda p: (
                p.get("thermal_status") == STATUS_INVALID
                and ACTUATOR_TEST_SOURCE
                in p.get("invalid_sources", [])
            ),
        )
        add_result(
            results,
            "12_SOURCE_VALID_FALSE",
            observation is not None,
            observation,
            "source_valid=false -> INVALID",
        )

        payload = copy.deepcopy(baseline)
        find_source(
            payload,
            ACTUATOR_TEST_SOURCE,
        )["communication_ok"] = False
        observation = publish_until_status(
            validation_node,
            payload,
            lambda p: (
                p.get("thermal_status") == STATUS_INVALID
                and ACTUATOR_TEST_SOURCE
                in p.get("invalid_sources", [])
            ),
        )
        add_result(
            results,
            "13_COMMUNICATION_FALSE",
            observation is not None,
            observation,
            "communication_ok=false -> INVALID",
        )

        payload = copy.deepcopy(baseline)
        find_source(
            payload,
            ACTUATOR_TEST_SOURCE,
        )["temperature_c"] = float("nan")
        observation = publish_until_status(
            validation_node,
            payload,
            lambda p: (
                p.get("thermal_status") == STATUS_INVALID
                and ACTUATOR_TEST_SOURCE
                in p.get("invalid_sources", [])
            ),
        )
        add_result(
            results,
            "14_NONFINITE_TEMPERATURE",
            observation is not None,
            observation,
            "NaN temperature -> INVALID",
        )

        payload = copy.deepcopy(baseline)
        payload["sources"].append(
            {
                "name": "unexpected_test_sensor",
                "domain": "compute",
                "temperature_c": 20.0,
                "source_valid": True,
                "communication_ok": True,
            }
        )
        observation = publish_until_status(
            validation_node,
            payload,
            lambda p: (
                p.get("thermal_status") == STATUS_INVALID
                and "UNEXPECTED_SOURCES"
                in p.get("invalid_reasons", [])
            ),
        )
        add_result(
            results,
            "15_UNEXPECTED_SOURCE",
            observation is not None,
            observation,
            "unconfigured thermal source -> INVALID",
        )

        observation = publish_raw_until_status(
            validation_node,
            "{invalid-json",
            lambda p: (
                p.get("thermal_status") == STATUS_INVALID
                and any(
                    str(reason).startswith("JSON_DECODE_ERROR")
                    for reason in p.get("invalid_reasons", [])
                )
            ),
        )
        add_result(
            results,
            "16_MALFORMED_JSON",
            observation is not None,
            observation,
            "malformed JSON -> INVALID",
        )

        baseline_ok = publish_until_status(
            validation_node,
            baseline,
            status_equals(STATUS_OK),
        )
        start_sequence = output_sequence(validation_node)
        observation = None

        if baseline_ok is not None:
            observation = wait_for_status(
                validation_node,
                lambda p: (
                    p.get("thermal_status") == STATUS_INVALID
                    and "THERMAL_STATE_STALE"
                    in p.get("invalid_reasons", [])
                ),
                min_sequence=start_sequence,
                timeout_sec=2.0,
            )

        add_result(
            results,
            "17_STALE_INPUT",
            observation is not None,
            observation,
            "input stops beyond watchdog -> INVALID",
        )

        observation = publish_until_status(
            validation_node,
            baseline,
            status_equals(STATUS_OK),
        )
        add_result(
            results,
            "18_RECOVERY_OK",
            observation is not None,
            observation,
            "fresh valid telemetry restores OK",
        )

    except Exception as error:
        print(
            "VALIDATION ERROR:",
            f"{type(error).__name__}:",
            error,
        )
        results.append(
            {
                "name": "VALIDATOR_EXCEPTION",
                "passed": False,
                "detail": f"{type(error).__name__}: {error}",
                "observation": {},
            }
        )

    finally:
        stop_checker(process, log_stream)

        if validation_node is not None:
            validation_node.destroy_node()

        if rclpy.ok():
            rclpy.shutdown()

    overall_pass = (
        len(results) == 18
        and all(item["passed"] for item in results)
    )

    report = {
        "layer": "04-04.06",
        "test": "deterministic_thermal_fault_injection",
        "overall_pass": overall_pass,
        "test_contract": str(TEST_CONTRACT_PATH),
        "checker_log": str(CHECKER_LOG_PATH),
        "test_state_topic": TEST_STATE_TOPIC,
        "test_status_topic": TEST_STATUS_TOPIC,
        "synthetic_limits": {
            "warning_temperature_c": WARNING_TEMP_C,
            "critical_temperature_c": CRITICAL_TEMP_C,
            "hysteresis_c": HYSTERESIS_C,
        },
        "results": results,
    }

    with REPORT_PATH.open("w", encoding="utf-8") as stream:
        json.dump(
            report,
            stream,
            indent=4,
            sort_keys=True,
            allow_nan=False,
        )
        stream.write("\n")

    print()
    print("========================================")
    print(
        "LAYER 04-04.06 RESULT:",
        "PASS" if overall_pass else "FAIL",
    )
    print("REPORT:", REPORT_PATH)
    print("CHECKER LOG:", CHECKER_LOG_PATH)
    print("========================================")

    return 0 if overall_pass else 1


if __name__ == "__main__":
    raise SystemExit(main())
