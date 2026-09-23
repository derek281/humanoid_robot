"""Virtual humanoid /joint_states publisher.

Dashboard 02-49.

Runs entirely inside WSL2.

This node publishes state only.
It never publishes actuator commands.
"""

from __future__ import annotations

import math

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

from sensor_msgs.msg import JointState

from .joint_contract import (
    CANONICAL_JOINTS,
    JOINT_COUNT,
)


class VirtualJointStateFixture(Node):

    TOPIC="/joint_states"


    def __init__(
        self,
    ):

        super().__init__(
            "dashboard_virtual_joint_state_fixture"
        )


        self.declare_parameter(
            "physical_output",
            False,
        )


        if bool(
            self.get_parameter(
                "physical_output"
            ).value
        ):

            raise RuntimeError(
                "Virtual joint-state fixture forbids "
                "physical_output=true"
            )


        self._publisher=(
            self.create_publisher(
                JointState,
                self.TOPIC,
                10,
            )
        )


        self._start_time=(
            self.get_clock()
            .now()
        )


        # 20 Hz virtual state.
        self._timer=(
            self.create_timer(
                0.05,
                self._publish,
            )
        )


        self.get_logger().info(
            "WSL2 virtual joint-state fixture started"
        )

        self.get_logger().info(
            "topic=/joint_states"
        )

        self.get_logger().info(
            f"joint_count={JOINT_COUNT}"
        )

        self.get_logger().info(
            "rate_hz=20"
        )

        self.get_logger().info(
            "physical_output=false"
        )


    def _publish(
        self,
    ):

        now=(
            self.get_clock()
            .now()
        )


        elapsed=(
            now
            -
            self._start_time
        ).nanoseconds / 1e9


        msg=JointState()

        msg.header.stamp=(
            now.to_msg()
        )


        msg.name=list(
            CANONICAL_JOINTS
        )


        # Small virtual motion only.
        msg.position=[

            0.02
            *
            math.sin(
                elapsed
                +
                index * 0.13
            )

            for index
            in range(
                JOINT_COUNT
            )
        ]


        msg.velocity=[

            0.02
            *
            math.cos(
                elapsed
                +
                index * 0.13
            )

            for index
            in range(
                JOINT_COUNT
            )
        ]


        msg.effort=[
            0.0
            for _
            in range(
                JOINT_COUNT
            )
        ]


        self._publisher.publish(
            msg
        )


def main(
    args=None,
):

    rclpy.init(
        args=args
    )

    node=None


    try:

        node=(
            VirtualJointStateFixture()
        )

        _safe_rclpy_spin(
            node
        )


    except KeyboardInterrupt:

        pass


    finally:

        if node is not None:

            node.destroy_node()


        if rclpy.ok():

            rclpy.shutdown()


if __name__=="__main__":

    main()
