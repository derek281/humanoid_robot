"""
Transport-independent decoded ENCOS state observer for the Dashboard.

Architecture:

    can0/can1 OR vcan0/vcan1
                |
                v
        EncosSystemInterface
        + DriverCore decoder
                |
                v
        ros2_control state interfaces
                |
                v
        joint_state_broadcaster
        /dynamic_joint_states
                |
                v
        THIS OBSERVER
                |
                v
        Dashboard calibration API

This module has NO SocketCAN access and has NO knowledge of Linux CAN
interface names.  It indexes decoded state using only:

    logical can_number
    motor_id

which are exported by EncosSystemInterface as ros2_control state interfaces.
"""

from __future__ import annotations

from dataclasses import dataclass
import math
import threading
import time
from typing import Dict, Optional, Tuple


_TOPIC = "/dynamic_joint_states"
_RECEIVE_TIMEOUT_SEC = 1.0


@dataclass(frozen=True)
class DecodedMotorSample:
    joint_name: str

    can_number: int
    motor_id: int

    raw_position_rad: float
    raw_velocity_rad_s: float

    current_a: float
    estimated_torque_nm: float

    motor_temperature_c: float
    mos_temperature_c: float

    feedback_age_sec: float
    feedback_fresh: bool
    communication_online: bool

    raw_fault: int

    received_monotonic: float
    received_unix: float

    ros_stamp_sec: int
    ros_stamp_nanosec: int


def _finite(
    value: object,
) -> bool:
    return (
        isinstance(
            value,
            (
                int,
                float,
            ),
        )
        and math.isfinite(
            float(
                value
            )
        )
    )


def _number(
    interfaces: Dict[str, float],
    name: str,
    default: float = float("nan"),
) -> float:
    value = interfaces.get(
        name,
        default,
    )

    try:
        result = float(
            value
        )
    except Exception:
        return default

    return result


class EncosDecodedRosStateObserver:
    def __init__(self) -> None:
        self._lock = threading.Lock()

        self._states: Dict[
            Tuple[int, int],
            DecodedMotorSample,
        ] = {}

        self._started = False
        self._start_error: Optional[str] = None
        self._last_message_monotonic: Optional[float] = None
        self._message_count = 0

    def ensure_started(self) -> None:
        with self._lock:
            if self._started:
                return

            self._started = True

        thread = threading.Thread(
            target=self._run,
            name=(
                "dashboard-encos-decoded-ros-state"
            ),
            daemon=True,
        )

        thread.start()

    def _run(self) -> None:
        try:
            import rclpy

            from control_msgs.msg import (
                DynamicJointState,
            )

            from rclpy.context import (
                Context,
            )

            from rclpy.executors import (
                SingleThreadedExecutor,
            )

            from rclpy.node import Node

            from rclpy.qos import (
                qos_profile_sensor_data,
            )

            context = Context()

            rclpy.init(
                args=None,
                context=context,
            )

            node = Node(
                "dashboard_encos_decoded_state_observer",
                context=context,
            )

            node.create_subscription(
                DynamicJointState,
                _TOPIC,
                self._on_dynamic_joint_state,
                qos_profile_sensor_data,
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
                self._start_error = None

            executor.spin()

        except Exception as exc:
            with self._lock:
                self._start_error = (
                    f"{type(exc).__name__}: "
                    f"{exc}"
                )

    def _on_dynamic_joint_state(
        self,
        message,
    ) -> None:
        received_monotonic = (
            time.monotonic()
        )

        received_unix = (
            time.time()
        )

        try:
            stamp_sec = int(
                message.header.stamp.sec
            )

            stamp_nanosec = int(
                message.header.stamp.nanosec
            )

            joint_names = list(
                message.joint_names
            )

            interface_values = list(
                message.interface_values
            )

        except Exception:
            return

        local_updates: Dict[
            Tuple[int, int],
            DecodedMotorSample,
        ] = {}

        for index, joint_name in enumerate(
            joint_names
        ):
            if index >= len(
                interface_values
            ):
                continue

            value_record = (
                interface_values[
                    index
                ]
            )

            names = list(
                value_record.interface_names
            )

            values = list(
                value_record.values
            )

            interfaces = {
                str(name):
                    float(value)
                for name, value in zip(
                    names,
                    values,
                )
            }

            can_number_value = (
                _number(
                    interfaces,
                    "can_number",
                )
            )

            motor_id_value = (
                _number(
                    interfaces,
                    "motor_id",
                )
            )

            raw_position = (
                _number(
                    interfaces,
                    "raw_position",
                )
            )

            raw_velocity = (
                _number(
                    interfaces,
                    "raw_velocity",
                )
            )

            # This is not an ENCOS-backed joint when the metadata
            # interfaces are absent (for example MuJoCo).
            if (
                not _finite(
                    can_number_value
                )
                or not _finite(
                    motor_id_value
                )
            ):
                continue

            can_number = int(
                round(
                    can_number_value
                )
            )

            motor_id = int(
                round(
                    motor_id_value
                )
            )

            if (
                can_number not in (
                    0,
                    1,
                )
                or motor_id <= 0
                or motor_id >= 0x7FF
            ):
                continue

            feedback_age = (
                _number(
                    interfaces,
                    "feedback_age",
                    float("inf"),
                )
            )

            feedback_fresh_value = (
                _number(
                    interfaces,
                    "feedback_fresh",
                    0.0,
                )
            )

            communication_online_value = (
                _number(
                    interfaces,
                    "communication_online",
                    0.0,
                )
            )

            raw_fault_value = (
                _number(
                    interfaces,
                    "raw_fault",
                    0.0,
                )
            )

            sample = DecodedMotorSample(
                joint_name=str(
                    joint_name
                ),

                can_number=can_number,
                motor_id=motor_id,

                raw_position_rad=(
                    raw_position
                ),

                raw_velocity_rad_s=(
                    raw_velocity
                ),

                current_a=(
                    _number(
                        interfaces,
                        "current",
                    )
                ),

                estimated_torque_nm=(
                    _number(
                        interfaces,
                        "estimated_torque",
                    )
                ),

                motor_temperature_c=(
                    _number(
                        interfaces,
                        "motor_temperature",
                    )
                ),

                mos_temperature_c=(
                    _number(
                        interfaces,
                        "mos_temperature",
                    )
                ),

                feedback_age_sec=(
                    feedback_age
                ),

                feedback_fresh=(
                    feedback_fresh_value
                    >= 0.5
                ),

                communication_online=(
                    communication_online_value
                    >= 0.5
                ),

                raw_fault=int(
                    round(
                        raw_fault_value
                    )
                )
                if _finite(
                    raw_fault_value
                )
                else 0,

                received_monotonic=(
                    received_monotonic
                ),

                received_unix=(
                    received_unix
                ),

                ros_stamp_sec=(
                    stamp_sec
                ),

                ros_stamp_nanosec=(
                    stamp_nanosec
                ),
            )

            local_updates[
                (
                    can_number,
                    motor_id,
                )
            ] = sample

        with self._lock:
            self._message_count += 1

            self._last_message_monotonic = (
                received_monotonic
            )

            self._states.update(
                local_updates
            )

    @staticmethod
    def _as_dict(
        sample: DecodedMotorSample,
    ) -> dict:
        receive_age = max(
            0.0,
            time.monotonic()
            - sample.received_monotonic,
        )

        available = (
            _finite(
                sample.raw_position_rad
            )
        )

        fresh = (
            available
            and sample.feedback_fresh
            and sample.communication_online
            and receive_age
            < _RECEIVE_TIMEOUT_SEC
        )

        return {
            "ok":
                True,

            "available":
                available,

            "fresh":
                fresh,

            "joint_name":
                sample.joint_name,

            "can_number":
                sample.can_number,

            "motor_id":
                sample.motor_id,

            "raw_position_rad":
                sample.raw_position_rad
                if _finite(
                    sample.raw_position_rad
                )
                else None,

            "raw_velocity_rad_s":
                sample.raw_velocity_rad_s
                if _finite(
                    sample.raw_velocity_rad_s
                )
                else None,

            "raw_current_a":
                sample.current_a
                if _finite(
                    sample.current_a
                )
                else None,

            "estimated_torque_nm":
                sample.estimated_torque_nm
                if _finite(
                    sample.estimated_torque_nm
                )
                else None,

            "motor_temperature_c":
                sample.motor_temperature_c
                if _finite(
                    sample.motor_temperature_c
                )
                else None,

            "mos_temperature_c":
                sample.mos_temperature_c
                if _finite(
                    sample.mos_temperature_c
                )
                else None,

            "fault_code":
                sample.raw_fault,

            "feedback_age_sec":
                sample.feedback_age_sec
                if _finite(
                    sample.feedback_age_sec
                )
                else None,

            # Compatibility with the current frontend field.
            "age_sec":
                sample.feedback_age_sec
                if _finite(
                    sample.feedback_age_sec
                )
                else receive_age,

            "ros_receive_age_sec":
                receive_age,

            "feedback_fresh":
                sample.feedback_fresh,

            "communication_online":
                sample.communication_online,

            "received_unix":
                sample.received_unix,

            "ros_stamp_sec":
                sample.ros_stamp_sec,

            "ros_stamp_nanosec":
                sample.ros_stamp_nanosec,

            "source":
                "ROS_DYNAMIC_JOINT_STATES_DECODED_ENCOS",

            "source_topic":
                _TOPIC,

            "transport_independent":
                True,

            "can_transmit":
                False,

            "encos_query_sent":
                False,

            "motor_command_sent":
                False,
        }

    def get(
        self,
        can_number: int,
        motor_id: int,
    ) -> dict:
        self.ensure_started()

        key = (
            int(
                can_number
            ),
            int(
                motor_id
            ),
        )

        with self._lock:
            sample = (
                self._states.get(
                    key
                )
            )

            start_error = (
                self._start_error
            )

        if sample is None:
            return {
                "ok":
                    True,

                "available":
                    False,

                "fresh":
                    False,

                "joint_name":
                    None,

                "can_number":
                    int(
                        can_number
                    ),

                "motor_id":
                    int(
                        motor_id
                    ),

                "raw_position_rad":
                    None,

                "raw_velocity_rad_s":
                    None,

                "raw_current_a":
                    None,

                "estimated_torque_nm":
                    None,

                "motor_temperature_c":
                    None,

                "mos_temperature_c":
                    None,

                "fault_code":
                    None,

                "feedback_age_sec":
                    None,

                "age_sec":
                    None,

                "ros_receive_age_sec":
                    None,

                "feedback_fresh":
                    False,

                "communication_online":
                    False,

                "observer_error":
                    start_error,

                "source":
                    "ROS_DYNAMIC_JOINT_STATES_DECODED_ENCOS",

                "source_topic":
                    _TOPIC,

                "transport_independent":
                    True,

                "can_transmit":
                    False,

                "encos_query_sent":
                    False,

                "motor_command_sent":
                    False,
            }

        result = self._as_dict(
            sample
        )

        result[
            "observer_error"
        ] = start_error

        return result

    def status(self) -> dict:
        self.ensure_started()

        now = time.monotonic()

        with self._lock:
            samples = list(
                self._states.values()
            )

            error = (
                self._start_error
            )

            last_message = (
                self._last_message_monotonic
            )

            message_count = (
                self._message_count
            )

        fresh_count = 0

        for sample in samples:
            result = self._as_dict(
                sample
            )

            if result[
                "fresh"
            ]:
                fresh_count += 1

        return {
            "source":
                "ROS_DYNAMIC_JOINT_STATES_DECODED_ENCOS",

            "topic":
                _TOPIC,

            "sample_count":
                len(
                    samples
                ),

            "fresh_sample_count":
                fresh_count,

            "message_count":
                message_count,

            "last_message_age_sec":
                (
                    None
                    if last_message is None
                    else max(
                        0.0,
                        now
                        - last_message,
                    )
                ),

            "observer_error":
                error,

            "transport_independent":
                True,

            "linux_can_interface_known":
                False,

            "socketcan_used":
                False,

            "can_transmit":
                False,
        }


encos_decoded_state_observer = (
    EncosDecodedRosStateObserver()
)
