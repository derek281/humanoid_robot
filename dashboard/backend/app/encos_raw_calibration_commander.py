"""
Dashboard raw ENCOS POSITION publisher.

The Dashboard owns no CAN/VCAN device.
EncosSystemInterface remains the single CAN transport owner.
"""

from __future__ import annotations

import math
import threading
import time
from typing import Optional


_TOPIC = (
    "/humanoid/calibration/encos/"
    "raw_position_command"
)


class EncosRawCalibrationCommander:

    def __init__(self) -> None:

        self._lock = (
            threading.Lock()
        )

        self._ready = (
            threading.Event()
        )

        self._started = False

        self._start_error: (
            Optional[str]
        ) = None

        self._publisher = None
        self._message_type = None


    def ensure_started(
        self,
    ) -> None:

        with self._lock:

            if self._started:
                return

            self._started = True

        thread = threading.Thread(
            target=self._run,
            name=(
                "dashboard-encos-raw-"
                "calibration-command"
            ),
            daemon=True,
        )

        thread.start()


    def _run(
        self,
    ) -> None:

        try:

            import rclpy

            from rclpy.context import (
                Context,
            )

            from rclpy.executors import (
                SingleThreadedExecutor,
            )

            from rclpy.node import (
                Node,
            )

            from std_msgs.msg import (
                Float64MultiArray,
            )

            context = Context()

            rclpy.init(
                args=None,
                context=context,
            )

            node = Node(
                (
                    "dashboard_encos_raw_"
                    "calibration_commander"
                ),
                context=context,
            )

            publisher = (
                node.create_publisher(
                    Float64MultiArray,
                    _TOPIC,
                    10,
                )
            )

            executor = (
                SingleThreadedExecutor(
                    context=context,
                )
            )

            executor.add_node(
                node
            )

            with self._lock:

                self._publisher = (
                    publisher
                )

                self._message_type = (
                    Float64MultiArray
                )

                self._start_error = (
                    None
                )

            self._ready.set()

            executor.spin()

        except Exception as exc:

            with self._lock:

                self._start_error = (
                    f"{type(exc).__name__}: "
                    f"{exc}"
                )

            self._ready.set()


    def publish_position(
        self,
        *,
        can_number: int,
        motor_id: int,
        raw_target_rad: float,
    ) -> dict:

        if can_number not in (
            0,
            1,
        ):
            raise ValueError(
                "CAN_NUMBER_MUST_BE_0_OR_1"
            )

        if (
            motor_id <= 0
            or
            motor_id >= 0x7FF
        ):
            raise ValueError(
                "MOTOR_ID_OUT_OF_RANGE"
            )

        if not math.isfinite(
            raw_target_rad
        ):
            raise ValueError(
                "RAW_TARGET_NOT_FINITE"
            )

        self.ensure_started()

        if not self._ready.wait(
            timeout=2.0
        ):
            raise RuntimeError(
                "RAW_COMMAND_ROS_"
                "PUBLISHER_START_TIMEOUT"
            )

        with self._lock:

            publisher = (
                self._publisher
            )

            message_type = (
                self._message_type
            )

            start_error = (
                self._start_error
            )

        if (
            publisher is None
            or
            message_type is None
        ):
            raise RuntimeError(
                "RAW_COMMAND_ROS_"
                "PUBLISHER_UNAVAILABLE"
                +
                (
                    f": {start_error}"
                    if start_error
                    else ""
                )
            )

        # The publisher is created lazily on the first calibration
        # jog. Creation alone does not mean DDS endpoint discovery has
        # completed. With VOLATILE durability, publishing immediately
        # can lose the first command before EncosSystemInterface is
        # matched.
        #
        # Wait briefly for the raw-calibration subscriber before
        # publishing the command.
        discovery_deadline = (
            time.monotonic()
            + 2.0
        )

        while (
            publisher.get_subscription_count()
            < 1
            and
            time.monotonic()
            < discovery_deadline
        ):
            time.sleep(
                0.02
            )

        subscription_count = (
            publisher.get_subscription_count()
        )

        if subscription_count < 1:
            raise RuntimeError(
                "RAW_COMMAND_SUBSCRIBER_NOT_DISCOVERED"
            )

        message = (
            message_type()
        )

        message.data = [
            1.0,
            float(can_number),
            float(motor_id),
            float(raw_target_rad),
        ]

        publisher.publish(
            message
        )

        return {
            "submitted":
                True,

            "topic":
                _TOPIC,

            "command_mode":
                "POSITION",

            "coordinate_space":
                "RAW_MOTOR",

            "can_number":
                int(can_number),

            "motor_id":
                int(motor_id),

            "raw_target_rad":
                float(
                    raw_target_rad
                ),

            "dashboard_socketcan":
                False,

            "single_can_owner":
                (
                    "EncosSystemInterface/"
                    "DriverCore"
                ),

            "direction_applied":
                False,

            "zero_offset_applied":
                False,

            "jtc_used":
                False,

            "subscription_count_at_publish":
                int(
                    subscription_count
                ),

            "published_at_unix":
                time.time(),
        }


encos_raw_calibration_commander = (
    EncosRawCalibrationCommander()
)
