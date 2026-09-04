"""ROS 2 service client framework.

Dashboard 02-46.

Only a WSL2 virtual read-only status service is contacted.
"""

from __future__ import annotations

from std_srvs.srv import Trigger


class DashboardServiceClientManager:

    SERVICE_NAME=(
        "/dashboard_bridge/virtual/get_robot_status"
    )


    def __init__(
        self,
        node,
    ):

        self._node=node

        self._client=(
            node.create_client(
                Trigger,
                self.SERVICE_NAME,
            )
        )


        self._request_sent=False

        self._response_received=False

        self._last_success=None

        self._last_message=None


        self._timer=(
            node.create_timer(
                0.5,
                self._probe_once_ready,
            )
        )


        node.get_logger().info(
            "Virtual ROS service client framework enabled"
        )

        node.get_logger().info(
            "service_client="
            + self.SERVICE_NAME
        )


    def _probe_once_ready(
        self,
    ):

        if self._request_sent:

            return


        if not self._client.service_is_ready():

            return


        self._request_sent=True


        request=Trigger.Request()


        future=(
            self._client.call_async(
                request
            )
        )


        future.add_done_callback(
            self._response_callback
        )


        self._node.get_logger().info(
            "virtual robot-status request sent"
        )


    def _response_callback(
        self,
        future,
    ):

        try:

            response=(
                future.result()
            )


            self._response_received=True

            self._last_success=(
                response.success
            )

            self._last_message=(
                response.message
            )


            self._node.get_logger().info(
                "virtual robot-status response received: "
                f"success={response.success}"
            )


        except Exception as exc:

            self._last_success=False

            self._last_message=(
                repr(exc)
            )


            self._node.get_logger().error(
                "virtual robot-status request failed: "
                + repr(exc)
            )


    def status(
        self,
    ):

        return {
            "service":
                self.SERVICE_NAME,

            "service_ready":
                self._client.service_is_ready(),

            "request_sent":
                self._request_sent,

            "response_received":
                self._response_received,

            "last_success":
                self._last_success,

            "last_message":
                self._last_message,

            "simulation_only":
                True,

            "physical_output":
                False,
        }
