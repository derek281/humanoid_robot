#!/usr/bin/env python3

"""
Dashboard BMS snapshot bridge.

FINAL CONTRACT

INPUT TOPIC:
    /humanoid/state/power
    humanoid_control_msgs/msg/PowerState

INPUT SERVICE:
    /bms/get_status
    std_srvs/srv/Trigger

OUTPUT:
    /tmp/humanoid_dashboard/bms_telemetry.json

FORBIDDEN DIRECT INPUTS:
    /battery/status
    /dashboard_bridge/virtual/bms/status
    fake battery topics
    virtual battery topics
    raw BMS transport data

The dashboard consumes the processed robot power state and
the BMS supervisor service only.
"""

from __future__ import annotations

import json
import math
import os
from pathlib import Path
import time

import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node

from humanoid_control_msgs.msg import PowerState
from std_srvs.srv import Trigger


POWER_TOPIC = "/humanoid/state/power"
BMS_STATUS_SERVICE = "/bms/get_status"

OUTPUT_DIR = Path(
    "/tmp/humanoid_dashboard"
)

SNAPSHOT_PATH = (
    OUTPUT_DIR
    /
    "bms_telemetry.json"
)


def atomic_write(
    path: Path,
    payload: bytes,
):
    temporary = path.with_suffix(
        path.suffix + ".tmp"
    )

    with open(
        temporary,
        "wb",
    ) as handle:
        handle.write(payload)

    os.replace(
        temporary,
        path,
    )


def safe_float(value):
    """
    Convert a numeric ROS value to a JSON-safe float.

    JSON should not contain NaN/Infinity because some strict
    dashboard clients reject non-standard JSON numeric values.
    """
    try:
        value = float(value)
    except (TypeError, ValueError):
        return None

    if not math.isfinite(value):
        return None

    return value


def health_state_name(value: int) -> str:
    table = {
        PowerState.HEALTH_UNKNOWN:
            "UNKNOWN",

        PowerState.HEALTH_NORMAL:
            "NORMAL",

        PowerState.HEALTH_WARNING:
            "WARNING",

        PowerState.HEALTH_CRITICAL:
            "CRITICAL",

        PowerState.HEALTH_STALE:
            "STALE",

        PowerState.HEALTH_INVALID:
            "INVALID",

        PowerState.HEALTH_BMS_FAULT:
            "BMS_FAULT",
    }

    return table.get(
        int(value),
        "UNKNOWN",
    )


def _safe_rclpy_spin(
    *args,
    **kwargs,
):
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


class BmsSnapshotBridge(Node):

    def __init__(self):
        super().__init__(
            "dashboard_bms_snapshot_bridge"
        )

        OUTPUT_DIR.mkdir(
            parents=True,
            exist_ok=True,
        )

        # =====================================================
        # Processed power state
        # =====================================================

        self._power = None

        self._last_power_receive_monotonic = None
        self._last_source_stamp = None

        self._observed_rate_hz = None

        self._power_sub = (
            self.create_subscription(
                PowerState,
                POWER_TOPIC,
                self._power_callback,
                10,
            )
        )

        # =====================================================
        # BMS supervisor service
        # =====================================================

        self._bms_status = {
            "service":
                BMS_STATUS_SERVICE,

            "available":
                False,

            "request_pending":
                False,

            "success":
                False,

            "message":
                "",

            "last_response_monotonic":
                None,

            "last_response_age_sec":
                None,
        }

        self._bms_status_client = (
            self.create_client(
                Trigger,
                BMS_STATUS_SERVICE,
            )
        )

        self._bms_status_future = None

        # Query supervisor at 2 Hz.
        self._service_timer = (
            self.create_timer(
                0.5,
                self._request_bms_status,
            )
        )

        # Snapshot output at 10 Hz.
        self._snapshot_timer = (
            self.create_timer(
                0.10,
                self._write_snapshot,
            )
        )

        self.get_logger().info(
            "Dashboard BMS snapshot bridge started"
        )

        self.get_logger().info(
            "power_input="
            +
            POWER_TOPIC
        )

        self.get_logger().info(
            "bms_status_service="
            +
            BMS_STATUS_SERVICE
        )

        self.get_logger().info(
            "snapshot_output="
            +
            str(SNAPSHOT_PATH)
        )

    # =========================================================
    # PowerState input
    # =========================================================

    def _power_callback(
        self,
        message: PowerState,
    ):
        now_monotonic = time.monotonic()

        source_stamp = (
            float(
                message.source_stamp.sec
            )
            +
            float(
                message.source_stamp.nanosec
            )
            *
            1.0e-9
        )

        if (
            self._last_source_stamp
            is not None
        ):
            dt = (
                source_stamp
                -
                self._last_source_stamp
            )

            if (
                0.001
                <
                dt
                <
                5.0
            ):
                instant_rate = (
                    1.0
                    /
                    dt
                )

                if (
                    self._observed_rate_hz
                    is None
                ):
                    self._observed_rate_hz = (
                        instant_rate
                    )

                else:
                    self._observed_rate_hz = (
                        0.90
                        *
                        self._observed_rate_hz
                        +
                        0.10
                        *
                        instant_rate
                    )

        self._last_source_stamp = (
            source_stamp
        )

        self._last_power_receive_monotonic = (
            now_monotonic
        )

        percentage_fraction = (
            safe_float(
                message.percentage
            )
        )

        percentage_display = None

        if (
            percentage_fraction
            is not None
        ):
            percentage_display = (
                percentage_fraction
                *
                100.0
            )

        self._power = {
            "source_stamp": {
                "sec":
                    int(
                        message.source_stamp.sec
                    ),

                "nanosec":
                    int(
                        message.source_stamp.nanosec
                    ),
            },

            "sequence":
                int(
                    message.sequence
                ),

            "source_age_sec":
                safe_float(
                    message.source_age_sec
                ),

            "voltage_v":
                safe_float(
                    message.voltage_v
                ),

            "current_a":
                safe_float(
                    message.current_a
                ),

            "electrical_power_w":
                safe_float(
                    message.electrical_power_w
                ),

            # Preserve both representations because existing
            # dashboard code may use either field.
            "soc":
                percentage_fraction,

            "percentage_fraction":
                percentage_fraction,

            "percentage":
                percentage_display,

            "temperature_c":
                safe_float(
                    message.temperature_c
                ),

            "power_supply_status":
                int(
                    message.power_supply_status
                ),

            "power_supply_health":
                int(
                    message.power_supply_health
                ),

            "present":
                bool(
                    message.present
                ),

            "input_fresh":
                bool(
                    message.input_fresh
                ),

            "voltage_valid":
                bool(
                    message.voltage_valid
                ),

            "current_valid":
                bool(
                    message.current_valid
                ),

            "percentage_valid":
                bool(
                    message.percentage_valid
                ),

            "temperature_valid":
                bool(
                    message.temperature_valid
                ),

            "state_valid":
                bool(
                    message.state_valid
                ),

            "health_state":
                int(
                    message.health_state
                ),

            "health_state_name":
                health_state_name(
                    message.health_state
                ),

            "status_message":
                str(
                    message.status_message
                ),
        }

    # =========================================================
    # /bms/get_status client
    # =========================================================

    def _request_bms_status(self):
        # Do not stack requests if the previous call is still
        # waiting for its response.
        if (
            self._bms_status_future
            is not None
        ):
            if not self._bms_status_future.done():
                return

            self._bms_status_future = None

        service_ready = (
            self._bms_status_client.service_is_ready()
        )

        self._bms_status[
            "available"
        ] = bool(
            service_ready
        )

        if not service_ready:
            self._bms_status[
                "request_pending"
            ] = False

            return

        request = Trigger.Request()

        self._bms_status[
            "request_pending"
        ] = True

        future = (
            self._bms_status_client.call_async(
                request
            )
        )

        self._bms_status_future = future

        future.add_done_callback(
            self._bms_status_response
        )

    def _bms_status_response(
        self,
        future,
    ):
        self._bms_status[
            "request_pending"
        ] = False

        try:
            response = future.result()

        except Exception as exc:
            self._bms_status[
                "success"
            ] = False

            self._bms_status[
                "message"
            ] = (
                "BMS status service call failed: "
                +
                str(exc)
            )

            self._bms_status[
                "last_response_monotonic"
            ] = time.monotonic()

            return

        self._bms_status[
            "success"
        ] = bool(
            response.success
        )

        self._bms_status[
            "message"
        ] = str(
            response.message
        )

        self._bms_status[
            "last_response_monotonic"
        ] = time.monotonic()

    # =========================================================
    # Snapshot
    # =========================================================

    def _write_snapshot(self):
        now_monotonic = time.monotonic()

        power_receive_age_sec = None

        if (
            self._last_power_receive_monotonic
            is not None
        ):
            power_receive_age_sec = (
                now_monotonic
                -
                self._last_power_receive_monotonic
            )

        supervisor_response_age_sec = None

        last_response_monotonic = (
            self._bms_status.get(
                "last_response_monotonic"
            )
        )

        if (
            last_response_monotonic
            is not None
        ):
            supervisor_response_age_sec = (
                now_monotonic
                -
                last_response_monotonic
            )

        self._bms_status[
            "last_response_age_sec"
        ] = (
            safe_float(
                supervisor_response_age_sec
            )
        )

        snapshot = {
            "schema":
                2,

            "source":
                "humanoid_state_power",

            "power_topic":
                POWER_TOPIC,

            "bms_status_service":
                BMS_STATUS_SERVICE,

            "power_received":
                self._power
                is not None,

            "power_receive_age_sec":
                safe_float(
                    power_receive_age_sec
                ),

            "observed_rate_hz":
                safe_float(
                    self._observed_rate_hz
                ),

            "power":
                self._power,

            "bms_supervisor":
                {
                    "service":
                        self._bms_status[
                            "service"
                        ],

                    "available":
                        bool(
                            self._bms_status[
                                "available"
                            ]
                        ),

                    "request_pending":
                        bool(
                            self._bms_status[
                                "request_pending"
                            ]
                        ),

                    "success":
                        bool(
                            self._bms_status[
                                "success"
                            ]
                        ),

                    "message":
                        str(
                            self._bms_status[
                                "message"
                            ]
                        ),

                    "last_response_age_sec":
                        self._bms_status[
                            "last_response_age_sec"
                        ],
                },

            # Compatibility fields for the existing dashboard
            # snapshot consumer. All are populated ONLY from
            # /humanoid/state/power -- never from /battery/status.
            "battery":
                self._power,

            "status":
                {
                    "available":
                        bool(
                            self._bms_status[
                                "available"
                            ]
                        ),

                    "success":
                        bool(
                            self._bms_status[
                                "success"
                            ]
                        ),

                    "message":
                        str(
                            self._bms_status[
                                "message"
                            ]
                        ),
                },

            "generated_monotonic_sec":
                safe_float(
                    now_monotonic
                ),
        }

        encoded = json.dumps(
            snapshot,
            separators=(
                ",",
                ":",
            ),
            allow_nan=False,
        ).encode(
            "utf-8"
        )

        atomic_write(
            SNAPSHOT_PATH,
            encoded,
        )


def main(
    args=None,
):
    rclpy.init(
        args=args
    )

    node = None

    try:
        node = (
            BmsSnapshotBridge()
        )

        _safe_rclpy_spin(
            node
        )

    finally:
        if node is not None:
            try:
                node.destroy_node()
            except Exception:
                pass

        if rclpy.ok():
            try:
                rclpy.shutdown()
            except Exception:
                pass


if __name__ == "__main__":
    main()
