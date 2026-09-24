"""Canonical distributed-computer health aggregator.

Consumes:
    /humanoid/compute/nanopc
    /humanoid/compute/jetson

Publishes:
    /humanoid/distributed/health

Network RTT/jitter/loss are intentionally not synthesized.
They remain unavailable until the DDS heartbeat probe is added.
"""

from __future__ import annotations

import json
import math
import time

import rclpy
from rclpy.executors import ExternalShutdownException


def _safe_rclpy_spin(*args, **kwargs):
    """
    Spin until normal ROS shutdown.

    Ctrl+C may invalidate the rclpy context before spin()
    returns.  That is a normal shutdown condition and must
    not be printed as a traceback.
    """
    try:
        return rclpy.spin(
            *args,
            **kwargs,
        )

    except (
        KeyboardInterrupt,
        ExternalShutdownException,
    ):
        return None

from rclpy.node import Node
from std_msgs.msg import String


NANOPC_TOPIC = "/humanoid/compute/nanopc"
JETSON_TOPIC = "/humanoid/compute/jetson"
HEALTH_TOPIC = "/humanoid/distributed/health"

PUBLISH_RATE_HZ = 2.0
SOURCE_TIMEOUT_SEC = 1.5


class DistributedHealthAggregator(Node):

    def __init__(self):

        super().__init__(
            "distributed_health_aggregator"
        )

        self.declare_parameter(
            "nanopc_topic",
            NANOPC_TOPIC,
        )

        self.declare_parameter(
            "jetson_topic",
            JETSON_TOPIC,
        )

        self.declare_parameter(
            "health_topic",
            HEALTH_TOPIC,
        )

        self.declare_parameter(
            "publish_rate_hz",
            PUBLISH_RATE_HZ,
        )

        self.declare_parameter(
            "source_timeout_sec",
            SOURCE_TIMEOUT_SEC,
        )

        self._nanopc_topic = str(
            self.get_parameter(
                "nanopc_topic"
            ).value
        )

        self._jetson_topic = str(
            self.get_parameter(
                "jetson_topic"
            ).value
        )

        self._health_topic = str(
            self.get_parameter(
                "health_topic"
            ).value
        )

        self._publish_rate_hz = float(
            self.get_parameter(
                "publish_rate_hz"
            ).value
        )

        self._source_timeout_sec = float(
            self.get_parameter(
                "source_timeout_sec"
            ).value
        )

        self._nanopc = None
        self._jetson = None

        self._nanopc_received = None
        self._jetson_received = None

        self._sequence = 0

        self.create_subscription(
            String,
            self._nanopc_topic,
            self._nanopc_callback,
            10,
        )

        self.create_subscription(
            String,
            self._jetson_topic,
            self._jetson_callback,
            10,
        )

        self._publisher = (
            self.create_publisher(
                String,
                self._health_topic,
                10,
            )
        )

        self._timer = self.create_timer(
            1.0 / self._publish_rate_hz,
            self._publish,
        )

        self.get_logger().info(
            "Distributed health aggregator started"
        )

        self.get_logger().info(
            f"nanopc_input={self._nanopc_topic}"
        )

        self.get_logger().info(
            f"jetson_input={self._jetson_topic}"
        )

        self.get_logger().info(
            f"health_output={self._health_topic}"
        )

    @staticmethod
    def _decode(
        message: String,
    ):

        try:

            data = json.loads(
                message.data
            )

            if not isinstance(
                data,
                dict,
            ):
                return None

            return data

        except (
            json.JSONDecodeError,
            TypeError,
        ):

            return None

    @staticmethod
    def _canonical_nanopc_ok(
        data,
    ):

        if data is None:
            return False

        return (
            data.get(
                "schema_version"
            )
            ==
            "humanoid.compute.nanopc.v1"

            and
            data.get(
                "target"
            )
            ==
            "NanoPC T6"

            and
            data.get(
                "host_metrics"
            )
            is True

            and
            data.get(
                "virtual_fixture"
            )
            is False

            and
            data.get(
                "physical_output"
            )
            is False

            and
            data.get(
                "role"
            )
            ==
            "CONTROL_SAFETY_AUTHORITY"
        )

    @staticmethod
    def _canonical_jetson_ok(
        data,
    ):

        if data is None:
            return False

        return (
            data.get(
                "host_metrics"
            )
            is True

            and
            data.get(
                "physical_output"
            )
            is False

            and
            data.get(
                "actuator_authority",
                False,
            )
            is False

            and
            data.get(
                "role"
            )
            ==
            "PERCEPTION_AI_COMPUTE"
        )

    def _nanopc_callback(
        self,
        message,
    ):

        data = self._decode(
            message
        )

        if not self._canonical_nanopc_ok(
            data
        ):
            self.get_logger().warning(
                "Rejected invalid canonical NanoPC telemetry"
            )
            return

        self._nanopc = data

        self._nanopc_received = (
            time.monotonic()
        )

    def _jetson_callback(
        self,
        message,
    ):

        data = self._decode(
            message
        )

        if not self._canonical_jetson_ok(
            data
        ):
            self.get_logger().warning(
                "Rejected invalid canonical Jetson telemetry"
            )
            return

        self._jetson = data

        self._jetson_received = (
            time.monotonic()
        )

    def _fresh(
        self,
        received,
    ):

        if received is None:
            return False

        return (
            time.monotonic()
            -
            received
            <
            self._source_timeout_sec
        )

    @staticmethod
    def _age(
        received,
    ):

        if received is None:
            return None

        value = (
            time.monotonic()
            -
            received
        )

        if not math.isfinite(
            value
        ):
            return None

        return max(
            0.0,
            value,
        )

    def _publish(
        self,
    ):

        nanopc_fresh = self._fresh(
            self._nanopc_received
        )

        jetson_fresh = self._fresh(
            self._jetson_received
        )

        nanopc_online = (
            nanopc_fresh
            and
            self._nanopc is not None
            and
            self._nanopc.get(
                "online",
                True,
            )
            is True
        )

        jetson_online = (
            jetson_fresh
            and
            self._jetson is not None
            and
            self._jetson.get(
                "online",
                True,
            )
            is True
        )

        both_compute_sources = (
            nanopc_online
            and
            jetson_online
        )

        #
        # Seeing both compute topics proves that this aggregator
        # can see both ROS 2 sources. It does NOT yet prove a
        # direct NanoPC <-> Jetson heartbeat or measure RTT.
        #
        if both_compute_sources:

            overall_state = (
                "PARTIAL"
            )

            reason = (
                "DDS_HEARTBEAT_NOT_VALIDATED"
            )

        elif nanopc_online:

            overall_state = (
                "DEGRADED"
            )

            reason = (
                "JETSON_OFFLINE"
            )

        elif jetson_online:

            overall_state = (
                "DEGRADED"
            )

            reason = (
                "NANOPC_OFFLINE"
            )

        else:

            overall_state = (
                "OFFLINE"
            )

            reason = (
                "COMPUTE_SOURCES_OFFLINE"
            )

        #
        # overall_ready stays false until the real DDS heartbeat
        # and network-quality measurements are validated.
        #
        overall_ready = False

        nanopc_physical = bool(
            nanopc_online
            and
            self._nanopc.get(
                "physical_nanopc",
                False,
            )
            is True
        )

        jetson_physical = bool(
            jetson_online
            and
            self._jetson.get(
                "physical_jetson",
                False,
            )
            is True
        )

        simulation_only = not (
            nanopc_physical
            and
            jetson_physical
        )

        payload = {

            "schema_version":
                "humanoid.distributed.health.v1",

            "timestamp_unix":
                time.time(),

            "sequence":
                self._sequence,

            "source_mode":
                "canonical",

            "overall_ready":
                overall_ready,

            "overall_state":
                overall_state,

            "reason":
                reason,

            "nanopc": {

                "online":
                    nanopc_online,

                "fresh":
                    nanopc_fresh,

                "age_sec":
                    self._age(
                        self._nanopc_received
                    ),

                "role":
                    "CONTROL_SAFETY_AUTHORITY",

                "runtime_mode":
                    (
                        self._nanopc.get(
                            "runtime_mode"
                        )
                        if self._nanopc
                        else
                        None
                    ),

                "physical":
                    nanopc_physical,
            },

            "jetson": {

                "online":
                    jetson_online,

                "fresh":
                    jetson_fresh,

                "age_sec":
                    self._age(
                        self._jetson_received
                    ),

                "role":
                    "PERCEPTION_AI_COMPUTE",

                "physical":
                    jetson_physical,
            },

            "network": {

                "link_state":
                    (
                        "SOURCES_VISIBLE"
                        if both_compute_sources
                        else
                        "UNAVAILABLE"
                    ),

                #
                # Direct DDS peer verification comes next.
                #
                "dds_peer_visible":
                    None,

                "dds_peer_verified":
                    False,

                "rtt_ms":
                    None,

                "jitter_ms":
                    None,

                "packet_loss_pct":
                    None,

                "measurement_available":
                    False,
            },

            "configured_rate_hz":
                self._publish_rate_hz,

            "simulation_only":
                simulation_only,

            "physical_network":
                False,

            "physical_nanopc":
                nanopc_physical,

            "physical_jetson":
                jetson_physical,

            "physical_output":
                False,

            "physical_transport":
                False,
        }

        message = String()

        message.data = json.dumps(
            payload,
            separators=(
                ",",
                ":",
            ),
            allow_nan=False,
        )

        self._publisher.publish(
            message
        )

        self._sequence += 1


def main(
    args=None,
):

    rclpy.init(
        args=args
    )

    node = (
        DistributedHealthAggregator()
    )

    try:

        _safe_rclpy_spin(
            node
        )

    except KeyboardInterrupt:

        pass

    finally:

        node.destroy_node()

        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
