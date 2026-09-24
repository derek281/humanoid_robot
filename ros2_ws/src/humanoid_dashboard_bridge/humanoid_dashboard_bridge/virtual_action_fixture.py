"""WSL2 virtual ROS 2 action server.

Dashboard 02-47.

This action exists only to validate ROS 2 action communication
inside the WSL2 development environment.

It has:
- no motor authority,
- no joint actuator authority,
- no physical transport,
- no physical output.
"""

from __future__ import annotations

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


from example_interfaces.action import Fibonacci

from rclpy.action import (
    ActionServer,
    CancelResponse,
    GoalResponse,
)

from rclpy.node import Node


class VirtualActionFixture(Node):

    ACTION_NAME=(
        "/dashboard_bridge/virtual/run_test_action"
    )


    def __init__(
        self,
    ):

        super().__init__(
            "dashboard_virtual_action_fixture"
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
                "Virtual action fixture forbids "
                "physical_output=true"
            )


        self._goal_count=0


        self._action_server=ActionServer(
            self,
            Fibonacci,
            self.ACTION_NAME,
            execute_callback=
                self._execute_callback,
            goal_callback=
                self._goal_callback,
            cancel_callback=
                self._cancel_callback,
        )


        self.get_logger().info(
            "WSL2 virtual action fixture started"
        )

        self.get_logger().info(
            "action="
            + self.ACTION_NAME
        )

        self.get_logger().info(
            "physical_output=false"
        )


    def _goal_callback(
        self,
        goal_request,
    ):

        order=int(
            goal_request.order
        )


        if (
            order < 1
            or
            order > 20
        ):

            self.get_logger().warning(
                "virtual Fibonacci goal rejected: "
                f"order={order}"
            )

            return GoalResponse.REJECT


        return GoalResponse.ACCEPT


    def _cancel_callback(
        self,
        goal_handle,
    ):

        del goal_handle

        return CancelResponse.ACCEPT


    def _execute_callback(
        self,
        goal_handle,
    ):

        """Synchronous Humble-compatible action callback."""

        self._goal_count += 1


        order=int(
            goal_handle
            .request
            .order
        )


        sequence=[
            0,
            1,
        ]


        feedback=(
            Fibonacci.Feedback()
        )


        while len(sequence) < order:

            if (
                goal_handle
                .is_cancel_requested
            ):

                goal_handle.canceled()


                result=(
                    Fibonacci.Result()
                )

                result.sequence=(
                    sequence[:order]
                )


                self.get_logger().info(
                    "virtual action canceled"
                )


                return result


            sequence.append(
                sequence[-1]
                +
                sequence[-2]
            )


            # Humble example_interfaces Fibonacci feedback
            # field is named "sequence".
            feedback.sequence=(
                sequence[:]
            )


            goal_handle.publish_feedback(
                feedback
            )


            # Deliberately synchronous.
            # Do NOT use asyncio.sleep() here.
            time.sleep(
                0.03
            )


        goal_handle.succeed()


        result=(
            Fibonacci.Result()
        )


        result.sequence=(
            sequence[:order]
        )


        self.get_logger().info(
            "virtual action completed: "
            f"goal_count={self._goal_count}, "
            f"sequence={result.sequence}"
        )


        return result


def main(
    args=None,
):

    rclpy.init(
        args=args
    )


    node=None


    try:

        node=(
            VirtualActionFixture()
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
