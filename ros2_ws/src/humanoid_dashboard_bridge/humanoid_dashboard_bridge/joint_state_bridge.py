"""Read-only dashboard /joint_states bridge.

Dashboard 02-49.

Validates incoming JointState messages against the canonical
20-joint contract.

No joint or actuator commands are produced.
"""

from __future__ import annotations

import json
import time

from sensor_msgs.msg import JointState

from std_msgs.msg import String

from .joint_contract import (
    CANONICAL_JOINTS,
    JOINT_COUNT,
)


class DashboardJointStateBridge:

    SUMMARY_TOPIC=(
        "/dashboard_bridge/joint_states/status"
    )


    def __init__(
        self,
        node,
    ):

        self._node=node


        self._source_topic=str(
            node.get_parameter(
                "joint_state_topic"
            ).value
        )


        self._message_count=0
        self._invalid_count=0
        self._first_received=False


        self._summary_publisher=(
            node.create_publisher(
                String,
                self.SUMMARY_TOPIC,
                10,
            )
        )


        self._subscription=(
            node.create_subscription(
                JointState,
                self._source_topic,
                self._callback,
                10,
            )
        )


        node.get_logger().info(
            "Virtual /joint_states integration enabled"
        )

        node.get_logger().info(
            "joint_state_subscription="
            + self._source_topic
        )

        node.get_logger().info(
            "joint_state_summary="
            + self.SUMMARY_TOPIC
        )


    def _callback(
        self,
        message,
    ):

        self._message_count += 1


        names=list(
            message.name
        )


        joint_count=len(
            names
        )


        canonical_match=(
            names
            ==
            list(
                CANONICAL_JOINTS
            )
        )


        unique_names=(
            len(
                set(
                    names
                )
            )
            ==
            joint_count
        )


        positions_valid=(
            len(
                message.position
            )
            ==
            JOINT_COUNT
        )


        velocities_valid=(
            len(
                message.velocity
            )
            in (
                0,
                JOINT_COUNT,
            )
        )


        efforts_valid=(
            len(
                message.effort
            )
            in (
                0,
                JOINT_COUNT,
            )
        )


        valid=(
            joint_count
            ==
            JOINT_COUNT

            and
            canonical_match

            and
            unique_names

            and
            positions_valid

            and
            velocities_valid

            and
            efforts_valid
        )


        if not valid:

            self._invalid_count += 1


        # Source is 20 Hz.
        # Publish bridge status at ~2 Hz after the first sample.
        if (
            self._message_count != 1
            and
            self._message_count % 10 != 0
        ):

            return


        status=String()


        status.data=json.dumps(
            {
                "schema_version":
                    "humanoid.dashboard.joint-state-status.v1",

                "source_topic":
                    self._source_topic,

                "timestamp_unix":
                    time.time(),

                "message_count":
                    self._message_count,

                "invalid_count":
                    self._invalid_count,

                "valid":
                    valid,

                "joint_count":
                    joint_count,

                "expected_joint_count":
                    JOINT_COUNT,

                "canonical_joint_set_match":
                    canonical_match,

                "unique_joint_names":
                    unique_names,

                "position_count":
                    len(
                        message.position
                    ),

                "velocity_count":
                    len(
                        message.velocity
                    ),

                "effort_count":
                    len(
                        message.effort
                    ),

                "simulation_only":
                    True,

                "physical_output":
                    False,

                "physical_transport":
                    False,

                "direct_actuator_command":
                    False,
            },
            separators=(
                ",",
                ":",
            ),
        )


        self._summary_publisher.publish(
            status
        )


        if not self._first_received:

            self._first_received=True

            self._node.get_logger().info(
                "first virtual /joint_states received: "
                f"valid={valid}, "
                f"joints={joint_count}"
            )
