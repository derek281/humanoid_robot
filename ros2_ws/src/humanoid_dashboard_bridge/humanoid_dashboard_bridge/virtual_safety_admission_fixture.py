"""WSL2 virtual safety-admission fixture.

Dashboard 02-52.

This fixture exists only to test command gating.

It is NOT the physical E-stop and has no physical authority.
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

from std_msgs.msg import String

from std_srvs.srv import SetBool


class VirtualSafetyAdmissionFixture(Node):

    TOPIC=(
        "/dashboard_bridge/virtual/safety/admission"
    )

    SERVICE=(
        "/dashboard_bridge/virtual/safety/set_motion_allowed"
    )


    def __init__(self):

        super().__init__(
            "dashboard_virtual_safety_admission_fixture"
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
                "Virtual safety fixture forbids "
                "physical_output=true"
            )


        self._motion_allowed=False
        self._sequence=0


        self._publisher=(
            self.create_publisher(
                String,
                self.TOPIC,
                10,
            )
        )


        self._service=(
            self.create_service(
                SetBool,
                self.SERVICE,
                self._set_allowed,
            )
        )


        self._timer=(
            self.create_timer(
                0.2,
                self._publish,
            )
        )


        self.get_logger().info(
            "WSL2 virtual safety admission fixture started"
        )

        self.get_logger().info(
            "default_motion_allowed=false"
        )


    def _set_allowed(
        self,
        request,
        response,
    ):

        self._motion_allowed=bool(
            request.data
        )


        response.success=True

        response.message=(
            "simulation motion_allowed="
            + str(
                self._motion_allowed
            ).lower()
        )


        self._publish()


        return response


    def _publish(self):

        self._sequence += 1


        msg=String()


        msg.data=json.dumps(
            {
                "schema_version":
                    "humanoid.dashboard.virtual-safety-admission.v1",

                "sequence":
                    self._sequence,

                "timestamp_unix":
                    time.time(),

                "motion_allowed":
                    self._motion_allowed,

                "source":
                    "WSL2_VIRTUAL_SAFETY_FIXTURE",

                "physical_estop_authority":
                    False,

                "motor_enable_authority":
                    False,

                "simulation_only":
                    True,

                "physical_output":
                    False,
            },
            separators=(",", ":"),
        )


        self._publisher.publish(
            msg
        )


def main(args=None):

    rclpy.init(args=args)

    node=None

    try:

        node=(
            VirtualSafetyAdmissionFixture()
        )

        _safe_rclpy_spin(node)

    except KeyboardInterrupt:

        pass

    finally:

        if node is not None:
            node.destroy_node()

        if rclpy.ok():
            rclpy.shutdown()


if __name__=="__main__":
    main()
