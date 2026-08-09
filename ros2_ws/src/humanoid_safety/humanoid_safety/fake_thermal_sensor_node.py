#!/usr/bin/env python3

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

import rclpy
import yaml
from ament_index_python.packages import get_package_share_directory
from rclpy.node import Node
from std_msgs.msg import String


class FakeThermalSensorNode(Node):
    """Synthetic 27-source thermal publisher for Layer 04-04 testing.

    This node never commands actuators and never activates controllers.
    It only publishes normalized thermal telemetry as JSON.
    """

    VALID_SCENARIOS = {
        "normal",
        "custom",
        "warning",
        "critical",
        "nan",
        "missing",
        "domain_mismatch",
        "source_invalid",
        "communication_fault",
        "unexpected",
    }

    def __init__(self) -> None:
        super().__init__("fake_thermal_sensor_node")

        self.declare_parameter(
            "thermal_state_topic",
            "/humanoid/hardware/thermal_state",
        )
        self.declare_parameter("publish_rate_hz", 10.0)
        self.declare_parameter("baseline_temperature_c", 35.0)

        # Scenario can be changed at runtime with:
        # ros2 param set /fake_thermal_sensor_node scenario critical
        self.declare_parameter("scenario", "normal")

        self.declare_parameter(
            "target_source",
            "left_elbow_joint",
        )
        self.declare_parameter("target_temperature_c", 50.0)

        # These are TEST values only. They are not production ENCOS limits.
        self.declare_parameter("test_warning_temperature_c", 70.0)
        self.declare_parameter("test_critical_temperature_c", 80.0)

        self.declare_parameter("contract_path", "")

        self._thermal_state_topic = str(
            self.get_parameter("thermal_state_topic").value
        )

        publish_rate_hz = float(
            self.get_parameter("publish_rate_hz").value
        )

        if (
            not math.isfinite(publish_rate_hz)
            or publish_rate_hz <= 0.0
        ):
            raise ValueError(
                "publish_rate_hz must be finite and > 0"
            )

        requested_contract = str(
            self.get_parameter("contract_path").value
        ).strip()

        if requested_contract:
            self._contract_path = Path(requested_contract)
        else:
            self._contract_path = (
                Path(
                    get_package_share_directory(
                        "humanoid_safety"
                    )
                )
                / "config"
                / "asimov_v1_thermal_limit_contract.yaml"
            )

        self._source_definitions = self._load_sources(
            self._contract_path
        )

        self._publisher = self.create_publisher(
            String,
            self._thermal_state_topic,
            10,
        )

        self._sequence = 0

        self._timer = self.create_timer(
            1.0 / publish_rate_hz,
            self._on_timer,
        )

        self.get_logger().info(
            "Fake thermal sensor publisher started: "
            f"{len(self._source_definitions)} sources -> "
            f"{self._thermal_state_topic}"
        )

        self.get_logger().warning(
            "This is synthetic TEST telemetry only. "
            "It does not validate production thermal limits."
        )

    @staticmethod
    def _load_sources(
        contract_path: Path,
    ) -> list[dict[str, str]]:
        if not contract_path.is_file():
            raise RuntimeError(
                f"Thermal contract not found: {contract_path}"
            )

        with contract_path.open(
            "r",
            encoding="utf-8",
        ) as stream:
            contract = yaml.safe_load(stream)

        if not isinstance(contract, dict):
            raise RuntimeError(
                "Thermal contract root must be a mapping."
            )

        actuators = contract.get("actuators")
        computers = contract.get("computers")

        if (
            not isinstance(actuators, list)
            or len(actuators) != 25
        ):
            raise RuntimeError(
                "Thermal contract must contain 25 actuators."
            )

        if (
            not isinstance(computers, list)
            or len(computers) != 2
        ):
            raise RuntimeError(
                "Thermal contract must contain 2 computers."
            )

        sources: list[dict[str, str]] = []

        for item in actuators:
            if not isinstance(item, dict):
                raise RuntimeError(
                    "Invalid actuator entry in thermal contract."
                )

            name = item.get("name")
            if not isinstance(name, str) or not name:
                raise RuntimeError(
                    "Actuator thermal source name is invalid."
                )

            sources.append(
                {
                    "name": name,
                    "domain": "actuator",
                }
            )

        for item in computers:
            if not isinstance(item, dict):
                raise RuntimeError(
                    "Invalid computer entry in thermal contract."
                )

            name = item.get("name")
            if not isinstance(name, str) or not name:
                raise RuntimeError(
                    "Computer thermal source name is invalid."
                )

            sources.append(
                {
                    "name": name,
                    "domain": "compute",
                }
            )

        names = [
            item["name"]
            for item in sources
        ]

        if len(names) != len(set(names)):
            raise RuntimeError(
                "Duplicate thermal source names in contract."
            )

        return sources

    def _current_parameters(
        self,
    ) -> tuple[
        str,
        str,
        float,
        float,
        float,
        float,
    ]:
        scenario = str(
            self.get_parameter("scenario").value
        ).strip()

        target_source = str(
            self.get_parameter("target_source").value
        ).strip()

        baseline = float(
            self.get_parameter(
                "baseline_temperature_c"
            ).value
        )

        target_temperature = float(
            self.get_parameter(
                "target_temperature_c"
            ).value
        )

        warning_temperature = float(
            self.get_parameter(
                "test_warning_temperature_c"
            ).value
        )

        critical_temperature = float(
            self.get_parameter(
                "test_critical_temperature_c"
            ).value
        )

        return (
            scenario,
            target_source,
            baseline,
            target_temperature,
            warning_temperature,
            critical_temperature,
        )

    def _build_sources(
        self,
    ) -> tuple[list[dict[str, Any]], str]:
        (
            scenario,
            target_source,
            baseline,
            target_temperature,
            warning_temperature,
            critical_temperature,
        ) = self._current_parameters()

        if scenario not in self.VALID_SCENARIOS:
            scenario = "normal"

        sources: list[dict[str, Any]] = []

        for definition in self._source_definitions:
            sources.append(
                {
                    "name": definition["name"],
                    "domain": definition["domain"],
                    "temperature_c": baseline,
                    "source_valid": True,
                    "communication_ok": True,
                }
            )

        target = None

        for source in sources:
            if source["name"] == target_source:
                target = source
                break

        if target is None:
            # Keep the output structurally valid, but make the
            # requested target visible as a test fault.
            sources.append(
                {
                    "name": "unexpected_invalid_target",
                    "domain": "compute",
                    "temperature_c": baseline,
                    "source_valid": True,
                    "communication_ok": True,
                }
            )
            return sources, "unexpected"

        if scenario == "normal":
            pass

        elif scenario == "custom":
            target["temperature_c"] = target_temperature

        elif scenario == "warning":
            target["temperature_c"] = warning_temperature

        elif scenario == "critical":
            target["temperature_c"] = critical_temperature

        elif scenario == "nan":
            target["temperature_c"] = float("nan")

        elif scenario == "missing":
            sources = [
                source
                for source in sources
                if source["name"] != target_source
            ]

        elif scenario == "domain_mismatch":
            target["domain"] = (
                "compute"
                if target["domain"] == "actuator"
                else "actuator"
            )

        elif scenario == "source_invalid":
            target["source_valid"] = False

        elif scenario == "communication_fault":
            target["communication_ok"] = False

        elif scenario == "unexpected":
            sources.append(
                {
                    "name": "unexpected_test_sensor",
                    "domain": "compute",
                    "temperature_c": baseline,
                    "source_valid": True,
                    "communication_ok": True,
                }
            )

        return sources, scenario

    def _on_timer(self) -> None:
        self._sequence += 1

        sources, scenario = self._build_sources()

        payload = {
            "schema_version": 1,
            "sequence": self._sequence,
            "synthetic_test_data": True,
            "scenario": scenario,
            "sources": sources,
        }

        message = String()
        message.data = json.dumps(
            payload,
            separators=(",", ":"),
            sort_keys=True,
            allow_nan=True,
        )

        self._publisher.publish(message)


def main(args=None) -> None:
    rclpy.init(args=args)

    node = FakeThermalSensorNode()

    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()

        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
