"""ROS 2 action client framework.

Dashboard 02-47.

The client contacts only the WSL2 virtual Fibonacci action.

It cannot command the humanoid robot.
"""

from __future__ import annotations

from example_interfaces.action import Fibonacci

from rclpy.action import ActionClient


class DashboardActionClientManager:

    ACTION_NAME=(
        "/dashboard_bridge/virtual/run_test_action"
    )


    def __init__(
        self,
        node,
    ):

        self._node=node


        self._client=ActionClient(
            node,
            Fibonacci,
            self.ACTION_NAME,
        )


        self._goal_sent=False
        self._goal_accepted=None

        self._result_received=False
        self._result_sequence=None

        self._feedback_count=0


        self._timer=(
            node.create_timer(
                0.5,
                self._send_once_ready,
            )
        )


        node.get_logger().info(
            "Virtual ROS action client framework enabled"
        )

        node.get_logger().info(
            "action_client="
            + self.ACTION_NAME
        )


    def _send_once_ready(
        self,
    ):

        if self._goal_sent:

            return


        if not self._client.server_is_ready():

            return


        goal=(
            Fibonacci.Goal()
        )

        goal.order=6


        self._goal_sent=True


        future=(
            self._client.send_goal_async(
                goal,
                feedback_callback=
                    self._feedback_callback,
            )
        )


        future.add_done_callback(
            self._goal_response_callback
        )


        self._node.get_logger().info(
            "virtual action goal sent"
        )


    def _feedback_callback(
        self,
        feedback_message,
    ):

        del feedback_message

        self._feedback_count += 1


    def _goal_response_callback(
        self,
        future,
    ):

        try:

            goal_handle=(
                future.result()
            )


            self._goal_accepted=(
                goal_handle.accepted
            )


            if not goal_handle.accepted:

                self._node.get_logger().error(
                    "virtual action goal rejected"
                )

                return


            self._node.get_logger().info(
                "virtual action goal accepted"
            )


            result_future=(
                goal_handle
                .get_result_async()
            )


            result_future.add_done_callback(
                self._result_callback
            )


        except Exception as exc:

            self._goal_accepted=False

            self._node.get_logger().error(
                "virtual action goal failed: "
                + repr(exc)
            )


    def _result_callback(
        self,
        future,
    ):

        try:

            wrapped=(
                future.result()
            )


            self._result_sequence=(
                list(
                    wrapped
                    .result
                    .sequence
                )
            )

            self._result_received=True


            self._node.get_logger().info(
                "virtual action result received: "
                + str(
                    self._result_sequence
                )
            )


        except Exception as exc:

            self._node.get_logger().error(
                "virtual action result failure: "
                + repr(exc)
            )


    def status(
        self,
    ):

        return {
            "action":
                self.ACTION_NAME,

            "server_ready":
                self._client.server_is_ready(),

            "goal_sent":
                self._goal_sent,

            "goal_accepted":
                self._goal_accepted,

            "feedback_count":
                self._feedback_count,

            "result_received":
                self._result_received,

            "result_sequence":
                self._result_sequence,

            "simulation_only":
                True,

            "physical_output":
                False,
        }
