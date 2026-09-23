"""WSL2 virtual ROS diagnostics fixture.

Dashboard 02-48.
"""

from __future__ import annotations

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


from diagnostic_msgs.msg import (
    DiagnosticArray,
    DiagnosticStatus,
    KeyValue,
)

from rclpy.node import Node


class VirtualDiagnosticsFixture(Node):

    TOPIC=(
        "/dashboard_bridge/virtual/diagnostics"
    )


    def __init__(
        self,
    ):

        super().__init__(
            "dashboard_virtual_diagnostics_fixture"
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
                "Virtual diagnostics fixture forbids "
                "physical_output=true"
            )


        self._sequence=0


        self._publisher=(
            self.create_publisher(
                DiagnosticArray,
                self.TOPIC,
                10,
            )
        )


        self._timer=(
            self.create_timer(
                0.5,
                self._publish,
            )
        )


        self.get_logger().info(
            "WSL2 virtual diagnostics fixture started"
        )

        self.get_logger().info(
            "topic="
            + self.TOPIC
        )


    def _status(
        self,
        name,
        role,
    ):

        status=(
            DiagnosticStatus()
        )


        status.level=(
            DiagnosticStatus.OK
        )

        status.name=name

        status.message=(
            "WSL2 simulation healthy"
        )

        status.hardware_id=(
            "VIRTUAL_WSL2"
        )


        status.values=[
            KeyValue(
                key="source",
                value="WSL2_VIRTUAL_FIXTURE",
            ),

            KeyValue(
                key="role",
                value=role,
            ),

            KeyValue(
                key="physical_board_present",
                value="false",
            ),

            KeyValue(
                key="physical_output",
                value="false",
            ),
        ]


        return status


    def _publish(
        self,
    ):

        self._sequence += 1


        message=(
            DiagnosticArray()
        )


        message.header.stamp=(
            self.get_clock()
            .now()
            .to_msg()
        )


        message.status=[

            self._status(
                "dashboard/virtual/nanopc",
                "FUTURE_CONTROL_TARGET",
            ),

            self._status(
                "dashboard/virtual/jetson",
                "FUTURE_PERCEPTION_TARGET",
            ),

            self._status(
                "dashboard/virtual/perception",
                "SIMULATED_PERCEPTION",
            ),
        ]


        self._publisher.publish(
            message
        )


def main(
    args=None,
):

    rclpy.init(
        args=args
    )

    node=None


    try:

        node=VirtualDiagnosticsFixture()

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
