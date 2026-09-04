"""Dashboard 02-64 IMU -> browser JSON snapshot bridge."""

from __future__ import annotations

import json
import math
import os
from pathlib import Path
import time

import rclpy

from rclpy.node import Node

from sensor_msgs.msg import Imu


IMU_TOPIC = (
    "/dashboard_bridge/virtual/imu/data"
)


OUTPUT_DIR = Path(
    "/tmp/humanoid_dashboard"
)


SNAPSHOT_PATH = (
    OUTPUT_DIR
    /
    "imu_orientation.json"
)


CONFIGURED_RATE_HZ = 100.0

SNAPSHOT_DIVIDER = 5


def atomic_write(
    path: Path,
    payload: bytes,
):

    temporary = (
        path.with_suffix(
            path.suffix
            +
            ".tmp"
        )
    )


    with open(
        temporary,
        "wb",
    ) as handle:

        handle.write(
            payload
        )

        handle.flush()

        os.fsync(
            handle.fileno()
        )


    os.replace(
        temporary,
        path,
    )


def quaternion_to_euler(
    x: float,
    y: float,
    z: float,
    w: float,
):

    sinr_cosp = (
        2.0
        *
        (
            w * x
            +
            y * z
        )
    )


    cosr_cosp = (
        1.0
        -
        2.0
        *
        (
            x * x
            +
            y * y
        )
    )


    roll = math.atan2(
        sinr_cosp,
        cosr_cosp,
    )


    sinp = (
        2.0
        *
        (
            w * y
            -
            z * x
        )
    )


    if abs(
        sinp
    ) >= 1.0:

        pitch = math.copysign(
            math.pi / 2.0,
            sinp,
        )

    else:

        pitch = math.asin(
            sinp
        )


    siny_cosp = (
        2.0
        *
        (
            w * z
            +
            x * y
        )
    )


    cosy_cosp = (
        1.0
        -
        2.0
        *
        (
            y * y
            +
            z * z
        )
    )


    yaw = math.atan2(
        siny_cosp,
        cosy_cosp,
    )


    return (
        roll,
        pitch,
        yaw,
    )


class ImuSnapshotBridge(Node):

    def __init__(
        self,
    ):

        super().__init__(
            "dashboard_imu_snapshot_bridge"
        )


        OUTPUT_DIR.mkdir(
            parents=True,
            exist_ok=True,
        )


        self._frame_count = 0

        self._last_message_time = None

        self._rate_ema = None

        self._last_log_time = 0.0


        self._subscription = (
            self.create_subscription(
                Imu,
                IMU_TOPIC,
                self._callback,
                20,
            )
        )


        self.get_logger().info(
            "Dashboard 02-64 IMU snapshot bridge started"
        )

        self.get_logger().info(
            "imu_input_topic="
            +
            IMU_TOPIC
        )

        self.get_logger().info(
            "snapshot_output="
            +
            str(
                SNAPSHOT_PATH
            )
        )

        self.get_logger().info(
            "physical_sensor=false"
        )

        self.get_logger().info(
            "physical_transport=false"
        )


    def _callback(
        self,
        message: Imu,
    ):

        now_monotonic = (
            time.monotonic()
        )


        if (
            self._last_message_time
            is not None
        ):

            delta = (
                now_monotonic
                -
                self._last_message_time
            )


            if delta > 0.0:

                rate = (
                    1.0
                    /
                    delta
                )


                if (
                    self._rate_ema
                    is None
                ):

                    self._rate_ema = rate

                else:

                    self._rate_ema = (
                        0.92
                        *
                        self._rate_ema
                        +
                        0.08
                        *
                        rate
                    )


        self._last_message_time = (
            now_monotonic
        )


        self._frame_count += 1


        if (
            self._frame_count
            %
            SNAPSHOT_DIVIDER
            !=
            0
        ):

            return


        q = (
            message.orientation
        )


        norm = math.sqrt(
            q.x * q.x
            +
            q.y * q.y
            +
            q.z * q.z
            +
            q.w * q.w
        )


        if norm <= 0.0:

            self.get_logger().warning(
                "Rejected zero-length IMU quaternion"
            )

            return


        qx = q.x / norm
        qy = q.y / norm
        qz = q.z / norm
        qw = q.w / norm


        (
            roll,
            pitch,
            yaw,
        ) = quaternion_to_euler(
            qx,
            qy,
            qz,
            qw,
        )


        snapshot = {
            "schema_version":
                "humanoid.dashboard.imu-orientation.v1",

            "timestamp_unix":
                time.time(),

            "frame_count":
                self._frame_count,

            "model":
                "MicroStrain 3DM-GX5-25",

            "source_topic":
                IMU_TOPIC,

            "frame_id":
                str(
                    message.header.frame_id
                ),

            "configured_rate_hz":
                CONFIGURED_RATE_HZ,

            "observed_rate_hz":
                (
                    round(
                        float(
                            self._rate_ema
                        ),
                        2,
                    )
                    if self._rate_ema
                    is not None
                    else
                    None
                ),

            "browser_snapshot_rate_hz":
                (
                    CONFIGURED_RATE_HZ
                    /
                    SNAPSHOT_DIVIDER
                ),

            "quaternion":
                {
                    "x": qx,
                    "y": qy,
                    "z": qz,
                    "w": qw,
                },

            "euler_rad":
                {
                    "roll": roll,
                    "pitch": pitch,
                    "yaw": yaw,
                },

            "euler_deg":
                {
                    "roll":
                        math.degrees(
                            roll
                        ),

                    "pitch":
                        math.degrees(
                            pitch
                        ),

                    "yaw":
                        math.degrees(
                            yaw
                        ),
                },

            "angular_velocity_rad_s":
                {
                    "x":
                        float(
                            message.angular_velocity.x
                        ),

                    "y":
                        float(
                            message.angular_velocity.y
                        ),

                    "z":
                        float(
                            message.angular_velocity.z
                        ),
                },

            "linear_acceleration_m_s2":
                {
                    "x":
                        float(
                            message.linear_acceleration.x
                        ),

                    "y":
                        float(
                            message.linear_acceleration.y
                        ),

                    "z":
                        float(
                            message.linear_acceleration.z
                        ),
                },

            "simulation_only":
                True,

            "virtual_fixture":
                True,

            "physical_sensor":
                False,

            "physical_output":
                False,

            "physical_transport":
                False,
        }


        atomic_write(
            SNAPSHOT_PATH,
            json.dumps(
                snapshot,
                separators=(
                    ",",
                    ":",
                ),
            ).encode(
                "utf-8"
            ),
        )


        if (
            now_monotonic
            -
            self._last_log_time
            >=
            5.0
        ):

            self._last_log_time = (
                now_monotonic
            )


            self.get_logger().info(
                "virtual GX5-25 snapshot active: "
                f"roll={math.degrees(roll):.2f} deg, "
                f"pitch={math.degrees(pitch):.2f} deg, "
                f"yaw={math.degrees(yaw):.2f} deg"
            )


def main(
    args=None,
):

    rclpy.init(
        args=args
    )


    node = ImuSnapshotBridge()


    try:

        rclpy.spin(
            node
        )

    finally:

        node.destroy_node()

        rclpy.shutdown()


if __name__ == "__main__":

    main()
