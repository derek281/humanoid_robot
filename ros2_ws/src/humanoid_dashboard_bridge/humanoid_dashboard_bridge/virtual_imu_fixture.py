"""Dashboard 02-64 virtual MicroStrain 3DM-GX5-25 IMU fixture.

Dashboard 02 only.

Publishes:
  /dashboard_bridge/virtual/imu/data
      sensor_msgs/msg/Imu

  /dashboard_bridge/virtual/imu/status
      std_msgs/msg/String

No physical serial/USB transport is opened.
"""

from __future__ import annotations

import json
import math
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

from sensor_msgs.msg import Imu
from std_msgs.msg import String


IMU_TOPIC = (
    "/dashboard_bridge/virtual/imu/data"
)

STATUS_TOPIC = (
    "/dashboard_bridge/virtual/imu/status"
)

FRAME_ID = (
    "pelvis_imu_link"
)

MODEL = (
    "MicroStrain 3DM-GX5-25"
)

RATE_HZ = 100.0

GRAVITY = 9.80665


def euler_to_quaternion(
    roll: float,
    pitch: float,
    yaw: float,
):

    cr = math.cos(
        roll * 0.5
    )

    sr = math.sin(
        roll * 0.5
    )

    cp = math.cos(
        pitch * 0.5
    )

    sp = math.sin(
        pitch * 0.5
    )

    cy = math.cos(
        yaw * 0.5
    )

    sy = math.sin(
        yaw * 0.5
    )


    qx = (
        sr * cp * cy
        -
        cr * sp * sy
    )

    qy = (
        cr * sp * cy
        +
        sr * cp * sy
    )

    qz = (
        cr * cp * sy
        -
        sr * sp * cy
    )

    qw = (
        cr * cp * cy
        +
        sr * sp * sy
    )


    return (
        qx,
        qy,
        qz,
        qw,
    )


class VirtualImuFixture(Node):

    def __init__(
        self,
    ):

        super().__init__(
            "dashboard_virtual_imu_fixture"
        )


        self._start_time = (
            time.monotonic()
        )

        self._sequence = 0


        self._imu_pub = (
            self.create_publisher(
                Imu,
                IMU_TOPIC,
                20,
            )
        )


        self._status_pub = (
            self.create_publisher(
                String,
                STATUS_TOPIC,
                10,
            )
        )


        self._imu_timer = (
            self.create_timer(
                1.0 / RATE_HZ,
                self._publish_imu,
            )
        )


        self._status_timer = (
            self.create_timer(
                0.5,
                self._publish_status,
            )
        )


        self.get_logger().info(
            "Dashboard 02-64 virtual GX5-25 fixture started"
        )

        self.get_logger().info(
            "model="
            +
            MODEL
        )

        self.get_logger().info(
            "imu_topic="
            +
            IMU_TOPIC
        )

        self.get_logger().info(
            "frame_id="
            +
            FRAME_ID
        )

        self.get_logger().info(
            f"configured_rate_hz={RATE_HZ:.1f}"
        )

        self.get_logger().info(
            "simulation_only=true"
        )

        self.get_logger().info(
            "physical_sensor=false"
        )

        self.get_logger().info(
            "physical_output=false"
        )

        self.get_logger().info(
            "physical_transport=false"
        )


    def _state(
        self,
    ):

        t = (
            time.monotonic()
            -
            self._start_time
        )


        # Small dynamic pelvis motion.
        roll = (
            0.12
            *
            math.sin(
                0.55 * t
            )
        )


        pitch = (
            0.08
            *
            math.sin(
                0.37 * t
                +
                0.5
            )
        )


        yaw = (
            0.18
            *
            t
        )


        roll_rate = (
            0.12
            *
            0.55
            *
            math.cos(
                0.55 * t
            )
        )


        pitch_rate = (
            0.08
            *
            0.37
            *
            math.cos(
                0.37 * t
                +
                0.5
            )
        )


        yaw_rate = 0.18


        ax = (
            0.10
            *
            math.sin(
                0.70 * t
            )
        )


        ay = (
            0.08
            *
            math.cos(
                0.45 * t
            )
        )


        az = GRAVITY


        return (
            roll,
            pitch,
            yaw,
            roll_rate,
            pitch_rate,
            yaw_rate,
            ax,
            ay,
            az,
        )


    def _publish_imu(
        self,
    ):

        (
            roll,
            pitch,
            yaw,
            roll_rate,
            pitch_rate,
            yaw_rate,
            ax,
            ay,
            az,
        ) = self._state()


        (
            qx,
            qy,
            qz,
            qw,
        ) = euler_to_quaternion(
            roll,
            pitch,
            yaw,
        )


        message = Imu()


        message.header.stamp = (
            self.get_clock()
            .now()
            .to_msg()
        )


        message.header.frame_id = (
            FRAME_ID
        )


        message.orientation.x = qx
        message.orientation.y = qy
        message.orientation.z = qz
        message.orientation.w = qw


        message.angular_velocity.x = (
            roll_rate
        )

        message.angular_velocity.y = (
            pitch_rate
        )

        message.angular_velocity.z = (
            yaw_rate
        )


        message.linear_acceleration.x = ax
        message.linear_acceleration.y = ay
        message.linear_acceleration.z = az


        message.orientation_covariance = [
            0.0025, 0.0,    0.0,
            0.0,    0.0025, 0.0,
            0.0,    0.0,    0.0040,
        ]


        message.angular_velocity_covariance = [
            0.001, 0.0,   0.0,
            0.0,   0.001, 0.0,
            0.0,   0.0,   0.001,
        ]


        message.linear_acceleration_covariance = [
            0.01, 0.0,  0.0,
            0.0,  0.01, 0.0,
            0.0,  0.0,  0.01,
        ]


        self._imu_pub.publish(
            message
        )


        self._sequence += 1


    def _publish_status(
        self,
    ):

        message = String()


        message.data = json.dumps(
            {
                "schema_version":
                    "humanoid.dashboard.virtual-imu-status.v1",

                "timestamp_unix":
                    time.time(),

                "sequence":
                    self._sequence,

                "online":
                    True,

                "model":
                    MODEL,

                "frame_id":
                    FRAME_ID,

                "configured_rate_hz":
                    RATE_HZ,

                "source_topic":
                    IMU_TOPIC,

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
            },
            separators=(
                ",",
                ":",
            ),
        )


        self._status_pub.publish(
            message
        )


def main(
    args=None,
):

    rclpy.init(
        args=args
    )


    node = VirtualImuFixture()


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
