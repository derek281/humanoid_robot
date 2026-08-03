"""Publish odom-to-base_footprint dynamic TF from /odom."""

from __future__ import annotations

import signal
from math import isfinite
from typing import Optional

import rclpy
from nav_msgs.msg import Odometry
from rcl_interfaces.msg import ParameterDescriptor
from rclpy.executors import ExternalShutdownException, SingleThreadedExecutor
from rclpy.node import Node
from rclpy.qos import (
    QoSDurabilityPolicy,
    QoSHistoryPolicy,
    QoSProfile,
    QoSReliabilityPolicy,
)
from tf2_ros import TransformBroadcaster

from humanoid_state_estimation.odometry_tf_output import (
    build_odom_to_base_footprint_transform,
    odometry_stamp_ns,
)


class HumanoidOdomTfPublisher(Node):
    """Publish one authoritative odom-to-base_footprint TF edge."""

    def __init__(self) -> None:
        super().__init__(
            "humanoid_odom_tf_publisher"
        )

        read_only = ParameterDescriptor(
            read_only=True
        )

        self.declare_parameter(
            "odometry_topic",
            "/odom",
            descriptor=read_only,
        )

        self.declare_parameter(
            "odom_frame_id",
            "odom",
            descriptor=read_only,
        )

        self.declare_parameter(
            "base_footprint_frame_id",
            "base_footprint",
            descriptor=read_only,
        )

        self.declare_parameter(
            "maximum_quaternion_norm_error",
            1.0e-3,
            descriptor=read_only,
        )

        self._odometry_topic = str(
            self.get_parameter(
                "odometry_topic"
            ).value
        )

        self._odom_frame_id = str(
            self.get_parameter(
                "odom_frame_id"
            ).value
        )

        self._base_footprint_frame_id = str(
            self.get_parameter(
                "base_footprint_frame_id"
            ).value
        )

        self._maximum_quaternion_norm_error = float(
            self.get_parameter(
                "maximum_quaternion_norm_error"
            ).value
        )

        self._validate_configuration()

        qos = QoSProfile(
            history=QoSHistoryPolicy.KEEP_LAST,
            depth=100,
            reliability=QoSReliabilityPolicy.RELIABLE,
            durability=QoSDurabilityPolicy.VOLATILE,
        )

        self._broadcaster = TransformBroadcaster(
            self
        )

        self._subscription = self.create_subscription(
            Odometry,
            self._odometry_topic,
            self._odometry_callback,
            qos,
        )

        self._last_stamp_ns: Optional[int] = None

        self._published_count = 0
        self._rejected_count = 0
        self._time_reset_count = 0

        self.get_logger().info(
            "Humanoid odom TF publisher started: "
            f"input={self._odometry_topic!r} "
            f"parent={self._odom_frame_id!r} "
            f"child={self._base_footprint_frame_id!r}; "
            "publishing dynamic TF only; "
            "base_footprint-to-pelvis is not owned "
            "by this layer."
        )

    def _validate_configuration(self) -> None:
        """Validate immutable node configuration."""

        for parameter_name, value in (
            (
                "odometry_topic",
                self._odometry_topic,
            ),
            (
                "odom_frame_id",
                self._odom_frame_id,
            ),
            (
                "base_footprint_frame_id",
                self._base_footprint_frame_id,
            ),
        ):
            if not value.strip():
                raise ValueError(
                    f"{parameter_name} must not be empty."
                )

        if (
            self._odom_frame_id
            == self._base_footprint_frame_id
        ):
            raise ValueError(
                "TF parent and child frames must differ."
            )

        if (
            not isfinite(
                self._maximum_quaternion_norm_error
            )
            or self._maximum_quaternion_norm_error <= 0.0
        ):
            raise ValueError(
                "maximum_quaternion_norm_error must "
                "be finite and positive."
            )

    def _record_rejection(
        self,
        reason: str,
    ) -> None:
        """Record a bounded-rate rejected Odometry message."""

        self._rejected_count += 1

        if (
            self._rejected_count == 1
            or self._rejected_count % 100 == 0
        ):
            self.get_logger().warning(
                "Rejected Odometry for dynamic TF: "
                f"{reason}; "
                f"rejected={self._rejected_count} "
                f"published={self._published_count}."
            )

    def _odometry_callback(
        self,
        message: Odometry,
    ) -> None:
        """Validate and broadcast one dynamic transform."""

        try:
            stamp_ns = odometry_stamp_ns(
                message
            )

        except ValueError as exception:
            self._record_rejection(
                str(exception)
            )
            return

        if (
            self._last_stamp_ns is not None
            and stamp_ns == self._last_stamp_ns
        ):
            self._record_rejection(
                "duplicate Odometry timestamp: "
                f"stamp_ns={stamp_ns}"
            )
            return

        if (
            self._last_stamp_ns is not None
            and stamp_ns < self._last_stamp_ns
        ):
            self._time_reset_count += 1

            self.get_logger().warning(
                "Backward Odometry time jump detected; "
                "accepting a new dynamic-TF history segment: "
                f"previous_stamp_ns={self._last_stamp_ns} "
                f"new_stamp_ns={stamp_ns} "
                f"reset_count={self._time_reset_count}."
            )

        try:
            transform = (
                build_odom_to_base_footprint_transform(
                    odometry=message,
                    expected_odom_frame_id=(
                        self._odom_frame_id
                    ),
                    expected_base_footprint_frame_id=(
                        self._base_footprint_frame_id
                    ),
                    maximum_quaternion_norm_error=(
                        self._maximum_quaternion_norm_error
                    ),
                )
            )

        except ValueError as exception:
            self._record_rejection(
                str(exception)
            )
            return

        self._broadcaster.sendTransform(
            transform
        )

        self._last_stamp_ns = stamp_ns
        self._published_count += 1

        if self._published_count == 1:
            self.get_logger().info(
                "Published first odom-to-base_footprint TF: "
                f"stamp_ns={stamp_ns} "
                f"translation=("
                f"{transform.transform.translation.x:.9f}, "
                f"{transform.transform.translation.y:.9f}, "
                f"{transform.transform.translation.z:.9f})."
            )

        elif self._published_count % 100 == 0:
            self.get_logger().info(
                "Dynamic odom TF publication progress: "
                f"count={self._published_count} "
                f"stamp_ns={stamp_ns}."
            )


def main(args=None) -> None:
    """Run the node with deterministic signal-aware shutdown."""

    rclpy.init(args=args)

    node = HumanoidOdomTfPublisher()

    executor = SingleThreadedExecutor()
    executor.add_node(node)

    stop_requested = False

    def request_stop(
        _signal_number,
        _stack_frame,
    ) -> None:
        """Request bounded executor-loop termination."""

        nonlocal stop_requested
        stop_requested = True

    # ROS launch sends SIGINT first and may send SIGTERM
    # if a child does not terminate within its grace period.
    # The bounded spin loop guarantees that either signal
    # is observed without waiting indefinitely in rclpy.spin().
    signal.signal(
        signal.SIGINT,
        request_stop,
    )

    signal.signal(
        signal.SIGTERM,
        request_stop,
    )

    try:
        while (
            rclpy.ok()
            and not stop_requested
        ):
            executor.spin_once(
                timeout_sec=0.2
            )

    except (
        KeyboardInterrupt,
        ExternalShutdownException,
    ):
        pass

    finally:
        # Use process output rather than /rosout. The ROS
        # context may already be invalid during launch shutdown.
        print(
            "[humanoid_odom_tf_publisher] "
            "Shutting down humanoid odom TF publisher.",
            flush=True,
        )

        executor.remove_node(node)
        node.destroy_node()

        if rclpy.ok():
            rclpy.shutdown()

if __name__ == "__main__":
    main()
