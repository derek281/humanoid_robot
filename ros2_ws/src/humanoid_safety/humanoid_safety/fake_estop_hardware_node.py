#!/usr/bin/env python3

from __future__ import annotations

import json
import math

import rclpy
from rclpy.clock import Clock, ClockType
from rclpy.node import Node
from std_msgs.msg import String


class FakeEstopHardwareNode(Node):
    """
    TEST-ONLY normalized E-stop telemetry source.

    This node has no physical hardware authority.

    It cannot:
      - reset a physical E-stop,
      - control a safety relay,
      - close a main contactor,
      - enable actuator power,
      - activate ROS controllers,
      - publish motor commands.

    Every normal generated payload identifies itself as:
        source_class = TEST
    """

    def __init__(self) -> None:
        super().__init__("fake_estop_hardware_node")

        self.declare_parameter(
            "estop_state_topic",
            "/test/estop/state",
        )

        self.declare_parameter(
            "scenario",
            "silent",
        )

        self.declare_parameter(
            "publish_period_sec",
            0.05,
        )

        self._estop_state_topic = str(
            self.get_parameter(
                "estop_state_topic"
            ).value
        )

        self._publish_period_sec = float(
            self.get_parameter(
                "publish_period_sec"
            ).value
        )

        if (
            not math.isfinite(
                self._publish_period_sec
            )
            or self._publish_period_sec <= 0.0
        ):
            raise ValueError(
                "publish_period_sec must be "
                "finite and > 0"
            )

        self._publisher = self.create_publisher(
            String,
            self._estop_state_topic,
            10,
        )

        self._steady_clock = Clock(
            clock_type=ClockType.STEADY_TIME
        )

        self._timer = self.create_timer(
            self._publish_period_sec,
            self._on_timer,
            clock=self._steady_clock,
        )

        self._sequence = 0
        self._last_scenario = None

        self.get_logger().warning(
            "Fake E-stop hardware source is TEST ONLY. "
            "It publishes source_class=TEST and has no "
            "physical or actuator authority."
        )

    def _base_payload(self) -> dict:
        self._sequence += 1

        return {
            "schema_version": 1,
            "sequence": self._sequence,

            "source":
                "fake_estop_hardware_node",

            "source_class": "TEST",

            "source_valid": True,
            "communication_ok": True,

            "hardware_estop_active": False,
            "hardware_reset_required": False,
            "hardware_latched": False,

            "channel_a_healthy": True,
            "channel_b_healthy": True,

            "safety_controller_healthy": True,

            "actuator_power_permitted": True,
            "contactor_feedback_closed": True,
        }

    def _build_message(
        self,
        scenario: str,
    ) -> str | None:

        # No telemetry.
        #
        # Used for startup UNKNOWN and stale-input tests.
        if scenario == "silent":
            return None

        # Deliberately malformed serialization.
        if scenario == "malformed_json":
            self._sequence += 1
            return "{this-is-not-valid-json"

        # Valid JSON, invalid root type.
        if scenario == "root_not_object":
            self._sequence += 1
            return json.dumps(
                [
                    "invalid",
                    "root",
                    self._sequence,
                ]
            )

        payload = self._base_payload()

        if scenario == "clear":
            # Nominal TEST-source clear state.
            #
            # The supervisor must classify:
            #
            # observed = CLEAR
            # effective = INVALID
            #
            # because TEST sources cannot clear
            # the production gate.
            pass

        elif scenario == "active":
            payload.update(
                {
                    "hardware_estop_active":
                        True,
                    "hardware_reset_required":
                        True,
                    "hardware_latched":
                        True,
                    "actuator_power_permitted":
                        False,
                    "contactor_feedback_closed":
                        False,
                }
            )

        elif scenario == "reset_required":
            payload.update(
                {
                    "hardware_estop_active":
                        False,
                    "hardware_reset_required":
                        True,
                    "hardware_latched":
                        True,
                    "actuator_power_permitted":
                        False,
                    "contactor_feedback_closed":
                        False,
                }
            )

        elif scenario == "channel_disagreement":
            payload.update(
                {
                    "channel_a_healthy":
                        True,
                    "channel_b_healthy":
                        False,
                }
            )

        elif scenario == "safety_controller_fault":
            payload[
                "safety_controller_healthy"
            ] = False

        elif scenario == "contactor_stuck":
            payload.update(
                {
                    "hardware_estop_active":
                        True,
                    "hardware_reset_required":
                        True,
                    "hardware_latched":
                        True,
                    "actuator_power_permitted":
                        False,

                    # Fault injection:
                    # E-stop active but contactor
                    # still reports CLOSED.
                    "contactor_feedback_closed":
                        True,
                }
            )

        elif scenario == "power_permitted_active":
            payload.update(
                {
                    "hardware_estop_active":
                        True,
                    "hardware_reset_required":
                        True,
                    "hardware_latched":
                        True,

                    # Fault injection:
                    "actuator_power_permitted":
                        True,

                    "contactor_feedback_closed":
                        False,
                }
            )

        elif scenario == "source_invalid":
            payload["source_valid"] = False

        elif scenario == "communication_fault":
            payload["communication_ok"] = False

        elif scenario == "missing_field":
            payload.pop(
                "hardware_latched"
            )

        elif scenario == "wrong_type":
            payload[
                "hardware_estop_active"
            ] = "false"

        elif scenario == "unsupported_schema":
            payload["schema_version"] = 99

        elif scenario == "invalid_sequence":
            payload["sequence"] = -1

        elif scenario == "empty_source":
            payload["source"] = ""

        elif scenario == "unknown_source_class":
            payload["source_class"] = (
                "UNQUALIFIED_SOURCE"
            )

        else:
            # Unknown fake-node scenario itself must
            # never accidentally look healthy.
            payload["source_valid"] = False
            payload["source"] = (
                "fake_estop_unknown_scenario"
            )

        return json.dumps(
            payload,
            separators=(",", ":"),
            sort_keys=True,
            allow_nan=False,
        )

    def _on_timer(self) -> None:
        scenario = str(
            self.get_parameter(
                "scenario"
            ).value
        ).strip()

        if scenario != self._last_scenario:
            self.get_logger().info(
                f"TEST E-stop scenario -> "
                f"{scenario}"
            )
            self._last_scenario = scenario

        raw = self._build_message(
            scenario
        )

        if raw is None:
            return

        message = String()
        message.data = raw

        self._publisher.publish(
            message
        )


def main(args=None) -> None:
    rclpy.init(args=args)

    node = FakeEstopHardwareNode()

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
