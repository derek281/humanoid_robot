"""Forward Layer 05-03 position-action execution state to Dashboard HTTP."""

from __future__ import annotations

import json
import urllib.error
import urllib.request

import rclpy

from rclpy.node import Node

from std_msgs.msg import String


class PositionActionStateHttpForwarder(
    Node
):

    ROS_TOPIC = (
        "/dashboard_bridge/"
        "position_action/state"
    )

    HTTP_URL = (
        "http://127.0.0.1:8000"
        "/api/ros/position_action_state"
    )


    def __init__(
        self,
    ):

        super().__init__(
            "dashboard_position_action_state_http_forwarder"
        )


        self._subscription = (
            self.create_subscription(
                String,
                self.ROS_TOPIC,
                self._state_callback,
                10,
            )
        )


        self.get_logger().info(
            "Layer 05-03 position-action state HTTP forwarder enabled"
        )

        self.get_logger().info(
            "ros_topic="
            +
            self.ROS_TOPIC
        )

        self.get_logger().info(
            "http_url="
            +
            self.HTTP_URL
        )


    def _state_callback(
        self,
        message: String,
    ):

        try:

            payload = json.loads(
                message.data
            )


            if not isinstance(
                payload,
                dict,
            ):

                raise ValueError(
                    "position-action state must be a JSON object"
                )


            encoded = json.dumps(
                payload,
                separators=(
                    ",",
                    ":",
                ),
            ).encode(
                "utf-8"
            )


            request = urllib.request.Request(
                self.HTTP_URL,
                data=encoded,
                headers={
                    "Content-Type":
                        "application/json",
                },
                method="POST",
            )


            with urllib.request.urlopen(
                request,
                timeout=1.0,
            ) as response:

                if (
                    response.status
                    !=
                    200
                ):

                    self.get_logger().warning(
                        "position-action state HTTP POST returned "
                        +
                        str(
                            response.status
                        )
                    )


        except (
            urllib.error.URLError,
            TimeoutError,
        ) as exc:

            self.get_logger().warning(
                "position-action state HTTP forwarding failed: "
                +
                str(
                    exc
                )
            )


        except Exception as exc:

            self.get_logger().error(
                "invalid position-action state: "
                +
                str(
                    exc
                )
            )


def main(
    args=None,
):

    rclpy.init(
        args=args
    )


    node = (
        PositionActionStateHttpForwarder()
    )


    try:

        rclpy.spin(
            node
        )


    except KeyboardInterrupt:

        pass


    finally:

        node.destroy_node()

        rclpy.shutdown()


if __name__ == "__main__":

    main()
