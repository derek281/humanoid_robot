"""Publish standard Odometry from canonical FloatingBaseState."""

from __future__ import annotations

import signal
from math import isfinite
from typing import Optional

import rclpy
from humanoid_control_msgs.msg import FloatingBaseState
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

from humanoid_state_estimation.odometry_output import (
    build_odometry_from_floating_base_state,
)


class HumanoidOdometryPublisher(Node):
    """Adapt the canonical humanoid state to nav_msgs/Odometry."""

    def __init__(self) -> None:
        super().__init__(
            "humanoid_odometry_publisher"
        )

        read_only = ParameterDescriptor(
            read_only=True
        )

        self.declare_parameter(
            "floating_base_state_topic",
            "/humanoid/state/floating_base",
            descriptor=read_only,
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

        self._input_topic = str(
            self.get_parameter(
                "floating_base_state_topic"
            ).value
        )

        self._output_topic = str(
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
            depth=20,
            reliability=QoSReliabilityPolicy.RELIABLE,
            durability=QoSDurabilityPolicy.VOLATILE,
        )

        self._publisher = self.create_publisher(
            Odometry,
            self._output_topic,
            qos,
        )

        self._subscription = self.create_subscription(
            FloatingBaseState,
            self._input_topic,
            self._state_callback,
            qos,
        )

        self._last_epoch: Optional[int] = None
        self._last_sequence: Optional[int] = None

        self._accepted_count = 0
        self._rejected_count = 0

        self.get_logger().info(
            "Humanoid odometry publisher started: "
            f"input={self._input_topic!r} "
            f"output={self._output_topic!r} "
            f"frame={self._odom_frame_id!r} "
            f"child={self._base_footprint_frame_id!r}; "
            "FloatingBaseState remains the canonical source; "
            "TF publication is disabled in this layer."
        )

    def _validate_configuration(self) -> None:
        """Validate immutable adapter configuration."""

        for parameter_name, value in (
            (
                "floating_base_state_topic",
                self._input_topic,
            ),
            (
                "odometry_topic",
                self._output_topic,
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

        if self._input_topic == self._output_topic:
            raise ValueError(
                "Input and output topics must differ."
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

    def _sequence_is_acceptable(
        self,
        *,
        epoch: int,
        sequence: int,
    ) -> bool:
        """Reject duplicate or backward canonical states."""

        if self._last_epoch is None:
            return True

        assert self._last_sequence is not None

        if epoch < self._last_epoch:
            return False

        if epoch > self._last_epoch:
            return True

        return sequence > self._last_sequence

    def _record_rejection(
        self,
        reason: str,
    ) -> None:
        """Record one bounded-rate rejected state."""

        self._rejected_count += 1

        if (
            self._rejected_count == 1
            or self._rejected_count % 100 == 0
        ):
            self.get_logger().warning(
                "Rejected FloatingBaseState for /odom: "
                f"{reason}; "
                f"rejected={self._rejected_count} "
                f"accepted={self._accepted_count}."
            )

    def _state_callback(
        self,
        message: FloatingBaseState,
    ) -> None:
        """Validate, convert and publish one odometry sample."""

        epoch = int(message.epoch)
        sequence = int(message.sequence)

        if not self._sequence_is_acceptable(
            epoch=epoch,
            sequence=sequence,
        ):
            self._record_rejection(
                "duplicate or backward epoch/sequence: "
                f"epoch={epoch} sequence={sequence} "
                f"last_epoch={self._last_epoch} "
                f"last_sequence={self._last_sequence}"
            )

            return

        try:
            odometry = (
                build_odometry_from_floating_base_state(
                    state=message,
                    expected_odom_frame_id=(
                        self._odom_frame_id
                    ),
                    base_footprint_frame_id=(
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

        self._publisher.publish(
            odometry
        )

        self._last_epoch = epoch
        self._last_sequence = sequence
        self._accepted_count += 1

        if self._accepted_count == 1:
            self.get_logger().info(
                "Published first standard Odometry: "
                f"topic={self._output_topic!r} "
                f"epoch={epoch} "
                f"source_sequence={sequence} "
                f"frame={odometry.header.frame_id!r} "
                f"child={odometry.child_frame_id!r}."
            )

        elif self._accepted_count % 100 == 0:
            self.get_logger().info(
                "Standard Odometry publication progress: "
                f"count={self._accepted_count} "
                f"epoch={epoch} "
                f"source_sequence={sequence}."
            )


def main(args=None) -> None:
    """Run the node with deterministic signal-aware shutdown."""

    rclpy.init(args=args)

    node = HumanoidOdometryPublisher()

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
            "[humanoid_odometry_publisher] "
            "Shutting down humanoid odometry publisher.",
            flush=True,
        )

        executor.remove_node(node)
        node.destroy_node()

        if rclpy.ok():
            rclpy.shutdown()

if __name__ == "__main__":
    main()
