"""Dashboard 02-66 virtual speaker fixture.

Dashboard 02 only.

No ALSA PCM is opened.
No physical amplifier is driven.
No physical speaker output is produced.

Control:
  /dashboard_bridge/virtual/speaker/control
      std_msgs/msg/String containing JSON

State:
  /dashboard_bridge/virtual/speaker/state
      std_msgs/msg/String containing JSON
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


CONTROL_TOPIC = (
    "/dashboard_bridge/virtual/speaker/control"
)

STATE_TOPIC = (
    "/dashboard_bridge/virtual/speaker/state"
)


MODEL = (
    "Humanoid Virtual Speaker Output"
)


class VirtualSpeakerFixture(Node):

    def __init__(
        self,
    ):

        super().__init__(
            "dashboard_virtual_speaker_fixture"
        )


        self._gain = 0.50

        self._muted = False

        self._playback_state = (
            "IDLE"
        )

        self._active_clip = None

        self._playback_deadline = None

        self._sequence = 0

        self._last_command = (
            "NONE"
        )


        self._control_sub = (
            self.create_subscription(
                String,
                CONTROL_TOPIC,
                self._control_callback,
                10,
            )
        )


        self._state_pub = (
            self.create_publisher(
                String,
                STATE_TOPIC,
                10,
            )
        )


        self._state_timer = (
            self.create_timer(
                0.10,
                self._publish_state,
            )
        )


        self.get_logger().info(
            "Dashboard 02-66 virtual speaker fixture started"
        )

        self.get_logger().info(
            "control_topic="
            +
            CONTROL_TOPIC
        )

        self.get_logger().info(
            "state_topic="
            +
            STATE_TOPIC
        )

        self.get_logger().info(
            "simulation_only=true"
        )

        self.get_logger().info(
            "physical_speaker=false"
        )

        self.get_logger().info(
            "physical_output=false"
        )

        self.get_logger().info(
            "physical_transport=false"
        )


    def _reject(
        self,
        reason: str,
    ):

        self.get_logger().warning(
            "Virtual speaker command rejected: "
            +
            reason
        )


    def _control_callback(
        self,
        message: String,
    ):

        try:

            command = json.loads(
                message.data
            )


        except Exception:

            self._reject(
                "INVALID_JSON"
            )

            return


        # ====================================================
        # Simulation-only safety gate
        # ====================================================

        if (
            command.get(
                "simulation_only"
            )
            is not True
            or
            command.get(
                "physical_speaker"
            )
            is not False
            or
            command.get(
                "physical_output"
            )
            is not False
            or
            command.get(
                "physical_transport"
            )
            is not False
        ):

            self._reject(
                "UNSAFE_COMMAND_CONTRACT"
            )

            return


        action = str(
            command.get(
                "action",
                "",
            )
        ).upper()


        if action == "SET_GAIN":

            try:

                gain = float(
                    command.get(
                        "gain"
                    )
                )


            except Exception:

                self._reject(
                    "INVALID_GAIN"
                )

                return


            if (
                gain < 0.0
                or
                gain > 1.0
            ):

                self._reject(
                    "GAIN_OUT_OF_RANGE"
                )

                return


            self._gain = gain

            self._last_command = (
                "SET_GAIN"
            )


        elif action == "MUTE":

            self._muted = True

            self._last_command = (
                "MUTE"
            )


        elif action == "UNMUTE":

            self._muted = False

            self._last_command = (
                "UNMUTE"
            )


        elif action == "PLAY_TEST_TONE":

            self._playback_state = (
                "PLAYING"
            )

            self._active_clip = (
                "VIRTUAL_TEST_TONE_440HZ"
            )

            self._playback_deadline = (
                time.monotonic()
                +
                1.5
            )

            self._last_command = (
                "PLAY_TEST_TONE"
            )


        elif action == "STOP":

            self._playback_state = (
                "IDLE"
            )

            self._active_clip = None

            self._playback_deadline = None

            self._last_command = (
                "STOP"
            )


        else:

            self._reject(
                "UNKNOWN_ACTION"
            )

            return


        self.get_logger().info(
            "Virtual speaker command accepted: "
            +
            action
        )


    def _publish_state(
        self,
    ):

        if (
            self._playback_deadline
            is not None
            and
            time.monotonic()
            >=
            self._playback_deadline
        ):

            self._playback_state = (
                "IDLE"
            )

            self._active_clip = None

            self._playback_deadline = None


        self._sequence += 1


        state = {
            "schema_version":
                "humanoid.dashboard.virtual-speaker-state.v1",

            "timestamp_unix":
                time.time(),

            "sequence":
                self._sequence,

            "online":
                True,

            "model":
                MODEL,

            "gain":
                self._gain,

            "muted":
                self._muted,

            "playback_state":
                self._playback_state,

            "active_clip":
                self._active_clip,

            "last_command":
                self._last_command,

            "backend":
                "virtual",

            "simulation_only":
                True,

            "virtual_fixture":
                True,

            "physical_speaker":
                False,

            "physical_output":
                False,

            "physical_transport":
                False,
        }


        message = String()

        message.data = json.dumps(
            state,
            separators=(
                ",",
                ":",
            ),
        )


        self._state_pub.publish(
            message
        )


def main(
    args=None,
):

    rclpy.init(
        args=args
    )


    node = VirtualSpeakerFixture()


    try:

        _safe_rclpy_spin(
            node
        )

    finally:

        node.destroy_node()

        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":

    main()
