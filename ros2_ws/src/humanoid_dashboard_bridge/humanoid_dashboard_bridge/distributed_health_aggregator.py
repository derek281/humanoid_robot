"""Dashboard 02-70 distributed health aggregator.

Inputs:
    /dashboard_bridge/virtual/nanopc/compute
    /dashboard_bridge/virtual/jetson/compute
    /dashboard_bridge/virtual/network/status

Output:
    /dashboard_bridge/virtual/distributed/health
"""

from __future__ import annotations

import json
import time

import rclpy

from rclpy.node import Node

from std_msgs.msg import String


NANOPC_TOPIC = (
    "/dashboard_bridge/virtual/nanopc/compute"
)

JETSON_TOPIC = (
    "/dashboard_bridge/virtual/jetson/compute"
)

NETWORK_TOPIC = (
    "/dashboard_bridge/virtual/network/status"
)

HEALTH_TOPIC = (
    "/dashboard_bridge/virtual/distributed/health"
)


PUBLISH_RATE_HZ = 2.0

STALE_AFTER_SEC = 2.0


class DistributedHealthAggregator(Node):

    def __init__(self):

        super().__init__(
            "dashboard_distributed_health_aggregator"
        )


        self._nanopc = None

        self._jetson = None

        self._network = None

        self._sequence = 0


        self.create_subscription(
            String,
            NANOPC_TOPIC,
            self._nanopc_callback,
            10,
        )


        self.create_subscription(
            String,
            JETSON_TOPIC,
            self._jetson_callback,
            10,
        )


        self.create_subscription(
            String,
            NETWORK_TOPIC,
            self._network_callback,
            10,
        )


        self._publisher = self.create_publisher(
            String,
            HEALTH_TOPIC,
            10,
        )


        self._timer = self.create_timer(
            1.0 / PUBLISH_RATE_HZ,
            self._publish,
        )


        self.get_logger().info(
            "Dashboard 02-70 distributed health aggregator started"
        )


    @staticmethod
    def _decode(message):

        try:

            return json.loads(
                message.data
            )

        except Exception:

            return None


    def _nanopc_callback(
        self,
        message,
    ):

        data = self._decode(
            message
        )


        if data is not None:

            self._nanopc = data


    def _jetson_callback(
        self,
        message,
    ):

        data = self._decode(
            message
        )


        if data is not None:

            self._jetson = data


    def _network_callback(
        self,
        message,
    ):

        data = self._decode(
            message
        )


        if data is not None:

            self._network = data


    @staticmethod
    def _age(
        data,
        now,
    ):

        if not data:

            return None


        try:

            return max(
                0.0,
                now
                -
                float(
                    data.get(
                        "timestamp_unix",
                        0.0,
                    )
                ),
            )

        except Exception:

            return None


    def _publish(self):

        now = time.time()


        nanopc_age = self._age(
            self._nanopc,
            now,
        )


        jetson_age = self._age(
            self._jetson,
            now,
        )


        network_age = self._age(
            self._network,
            now,
        )


        nanopc_fresh = (
            nanopc_age is not None
            and
            nanopc_age
            <
            STALE_AFTER_SEC
        )


        jetson_fresh = (
            jetson_age is not None
            and
            jetson_age
            <
            STALE_AFTER_SEC
        )


        network_fresh = (
            network_age is not None
            and
            network_age
            <
            STALE_AFTER_SEC
        )


        network_up = (
            network_fresh
            and
            self._network.get(
                "link_state"
            )
            ==
            "UP"
        )


        dds_peer_visible = (
            network_fresh
            and
            self._network.get(
                "dds_peer_visible"
            )
            is True
        )


        nanopc_role_ok = (
            nanopc_fresh
            and
            self._nanopc.get(
                "role"
            )
            ==
            "CONTROL_SAFETY_AUTHORITY"
        )


        jetson_role_ok = (
            jetson_fresh
            and
            self._jetson.get(
                "role"
            )
            ==
            "PERCEPTION_AI_COMPUTE"
        )


        jetson_no_actuator_authority = (
            jetson_fresh
            and
            self._jetson.get(
                "actuator_authority",
                False,
            )
            is False
        )


        virtual_contract_ok = (
            nanopc_fresh
            and
            jetson_fresh
            and
            network_fresh

            and
            self._nanopc.get(
                "simulation_only"
            )
            is True

            and
            self._jetson.get(
                "simulation_only"
            )
            is True

            and
            self._network.get(
                "simulation_only"
            )
            is True

            and
            self._nanopc.get(
                "physical_nanopc"
            )
            is False

            and
            self._jetson.get(
                "physical_jetson"
            )
            is False

            and
            self._network.get(
                "physical_network"
            )
            is False
        )


        ready = all(
            (
                nanopc_fresh,
                jetson_fresh,
                network_fresh,
                network_up,
                dds_peer_visible,
                nanopc_role_ok,
                jetson_role_ok,
                jetson_no_actuator_authority,
                virtual_contract_ok,
            )
        )


        if ready:

            state = (
                "READY"
            )

            reason = (
                "ALL_VIRTUAL_DISTRIBUTED_COMPONENTS_HEALTHY"
            )

        elif not nanopc_fresh:

            state = (
                "DEGRADED"
            )

            reason = (
                "NANOPC_STALE"
            )

        elif not jetson_fresh:

            state = (
                "DEGRADED"
            )

            reason = (
                "JETSON_STALE"
            )

        elif not network_up:

            state = (
                "DEGRADED"
            )

            reason = (
                "NETWORK_DOWN_OR_STALE"
            )

        elif not dds_peer_visible:

            state = (
                "DEGRADED"
            )

            reason = (
                "DDS_PEER_NOT_VISIBLE"
            )

        else:

            state = (
                "FAULT"
            )

            reason = (
                "DISTRIBUTED_CONTRACT_FAILURE"
            )


        self._sequence += 1


        payload = {

            "schema_version":
                "humanoid.dashboard.distributed-health.v1",

            "timestamp_unix":
                now,

            "sequence":
                self._sequence,

            "overall_state":
                state,

            "overall_ready":
                ready,

            "reason":
                reason,

            "nanopc": {

                "online":
                    nanopc_fresh,

                "age_sec":
                    nanopc_age,

                "role":
                    (
                        self._nanopc.get(
                            "role"
                        )
                        if self._nanopc
                        else None
                    ),

                "cpu_percent":
                    (
                        self._nanopc.get(
                            "cpu_percent"
                        )
                        if self._nanopc
                        else None
                    ),
            },

            "jetson": {

                "online":
                    jetson_fresh,

                "age_sec":
                    jetson_age,

                "role":
                    (
                        self._jetson.get(
                            "role"
                        )
                        if self._jetson
                        else None
                    ),

                "gpu_percent":
                    (
                        self._jetson.get(
                            "gpu_percent"
                        )
                        if self._jetson
                        else None
                    ),

                "actuator_authority":
                    False,
            },

            "network": {

                "online":
                    network_fresh,

                "age_sec":
                    network_age,

                "link_state":
                    (
                        self._network.get(
                            "link_state"
                        )
                        if self._network
                        else None
                    ),

                "rtt_ms":
                    (
                        self._network.get(
                            "rtt_ms"
                        )
                        if self._network
                        else None
                    ),

                "jitter_ms":
                    (
                        self._network.get(
                            "jitter_ms"
                        )
                        if self._network
                        else None
                    ),

                "packet_loss_pct":
                    (
                        self._network.get(
                            "packet_loss_pct"
                        )
                        if self._network
                        else None
                    ),

                "dds_peer_visible":
                    dds_peer_visible,
            },

            "stale_after_sec":
                STALE_AFTER_SEC,

            "configured_rate_hz":
                PUBLISH_RATE_HZ,

            "simulation_only":
                True,

            "virtual_fixture":
                True,

            "physical_network":
                False,

            "physical_nanopc":
                False,

            "physical_jetson":
                False,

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
        )


        self._publisher.publish(
            message
        )


def main(args=None):

    rclpy.init(
        args=args
    )


    node = DistributedHealthAggregator()


    try:

        rclpy.spin(
            node
        )

    finally:

        node.destroy_node()

        rclpy.shutdown()


if __name__ == "__main__":

    main()
