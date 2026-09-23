"""Virtual read-only robot status service.

Dashboard 02-46.

Runs entirely in WSL2.
"""

from __future__ import annotations

import json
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

from std_srvs.srv import Trigger


class VirtualServiceFixture(Node):

    SERVICE_NAME=(
        "/dashboard_bridge/virtual/get_robot_status"
    )


    def __init__(
        self,
    ):

        super().__init__(
            "dashboard_virtual_service_fixture"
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
                "Virtual service fixture forbids "
                "physical_output=true"
            )


        self._request_count=0


        self._service=(
            self.create_service(
                Trigger,
                self.SERVICE_NAME,
                self._handle,
            )
        )


        self.get_logger().info(
            "WSL2 virtual service fixture started"
        )

        self.get_logger().info(
            "service="
            + self.SERVICE_NAME
        )


    def _handle(
        self,
        request,
        response,
    ):

        del request


        self._request_count += 1


        response.success=True

        response.message=json.dumps(
            {
                "schema_version":
                    "humanoid.dashboard.virtual-robot-status.v1",

                "source":
                    "WSL2_VIRTUAL_SERVICE_FIXTURE",

                "request_count":
                    self._request_count,

                "timestamp_unix":
                    time.time(),

                "development_environment":
                    "WSL2",

                "target_control_computer":
                    "NANOPC_T6",

                "target_perception_computer":
                    "JETSON_ORIN_NX",

                "physical_output":
                    False,

                "physical_transport":
                    False,

                "physical_estop_clear_authority":
                    False,

                "physical_estop_reset_authority":
                    False,
            },
            separators=(
                ",",
                ":",
            ),
        )


        return response


def main(
    args=None,
):

    rclpy.init(
        args=args
    )

    node=None


    try:

        node=VirtualServiceFixture()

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
