"""Publish base_footprint-to-pelvis_link dynamic TF."""

from __future__ import annotations

import signal
from math import isfinite
from typing import Optional

import rclpy
from humanoid_control_msgs.msg import FloatingBaseState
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

from humanoid_state_estimation.pelvis_tf_output import (
    build_base_footprint_to_pelvis_transform,
    floating_base_stamp_ns,
)


class HumanoidPelvisTfPublisher(Node):
    """Publish the canonical base_footprint-to-pelvis_link edge."""

    def __init__(self) -> None:
        super().__init__(
            "humanoid_pelvis_tf_publisher"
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
            "pelvis_frame_id",
            "pelvis_link",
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

        self._pelvis_frame_id = str(
            self.get_parameter(
                "pelvis_frame_id"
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
            FloatingBaseState,
            self._input_topic,
            self._state_callback,
            qos,
        )

        self._last_epoch: Optional[int] = None
        self._last_sequence: Optional[int] = None
        self._last_stamp_ns: Optional[int] = None

        self._published_count = 0
        self._rejected_count = 0
        self._epoch_reset_count = 0

        self.get_logger().info(
            "Humanoid pelvis TF publisher started: "
            f"input={self._input_topic!r} "
            f"parent="
            f"{self._base_footprint_frame_id!r} "
            f"child={self._pelvis_frame_id!r}; "
            "publishing dynamic TF only."
        )

    def _validate_configuration(self) -> None:
        """Validate immutable configuration."""

        for name, value in (
            (
                "floating_base_state_topic",
                self._input_topic,
            ),
            (
                "odom_frame_id",
                self._odom_frame_id,
            ),
            (
                "base_footprint_frame_id",
                self._base_footprint_frame_id,
            ),
            (
                "pelvis_frame_id",
                self._pelvis_frame_id,
            ),
        ):
            if not value.strip():
                raise ValueError(
                    f"{name} must not be empty."
                )

        if (
            self._base_footprint_frame_id
            == self._pelvis_frame_id
        ):
            raise ValueError(
                "Pelvis TF parent and child must differ."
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
        """Record one bounded-rate rejected source state."""

        self._rejected_count += 1

        if (
            self._rejected_count == 1
            or self._rejected_count % 100 == 0
        ):
            self.get_logger().warning(
                "Rejected FloatingBaseState for pelvis TF: "
                f"{reason}; "
                f"rejected={self._rejected_count} "
                f"published={self._published_count}."
            )

    def _source_order_is_acceptable(
        self,
        *,
        epoch: int,
        sequence: int,
        stamp_ns: int,
    ) -> bool:
        """Validate epoch, sequence and timestamp progression."""

        if self._last_epoch is None:
            return True

        assert self._last_sequence is not None
        assert self._last_stamp_ns is not None

        if epoch < self._last_epoch:
            return False

        if epoch > self._last_epoch:
            self._epoch_reset_count += 1

            self.get_logger().warning(
                "FloatingBaseState estimator epoch advanced; "
                "accepting a new pelvis-TF history segment: "
                f"previous_epoch={self._last_epoch} "
                f"new_epoch={epoch} "
                f"reset_count={self._epoch_reset_count}."
            )

            return True

        if sequence <= self._last_sequence:
            return False

        if stamp_ns <= self._last_stamp_ns:
            return False

        return True

    def _state_callback(
        self,
        state: FloatingBaseState,
    ) -> None:
        """Validate and broadcast one pelvis transform."""

        epoch = int(
            state.epoch
        )

        sequence = int(
            state.sequence
        )

        try:
            stamp_ns = floating_base_stamp_ns(
                state
            )

        except ValueError as exception:
            self._record_rejection(
                str(exception)
            )
            return

        if not self._source_order_is_acceptable(
            epoch=epoch,
            sequence=sequence,
            stamp_ns=stamp_ns,
        ):
            self._record_rejection(
                "duplicate or backward source order: "
                f"epoch={epoch} "
                f"sequence={sequence} "
                f"stamp_ns={stamp_ns} "
                f"last_epoch={self._last_epoch} "
                f"last_sequence={self._last_sequence} "
                f"last_stamp_ns={self._last_stamp_ns}"
            )
            return

        try:
            transform = (
                build_base_footprint_to_pelvis_transform(
                    state=state,
                    expected_odom_frame_id=(
                        self._odom_frame_id
                    ),
                    base_footprint_frame_id=(
                        self._base_footprint_frame_id
                    ),
                    pelvis_frame_id=(
                        self._pelvis_frame_id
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

        self._last_epoch = epoch
        self._last_sequence = sequence
        self._last_stamp_ns = stamp_ns

        self._published_count += 1

        if self._published_count == 1:
            self.get_logger().info(
                "Published first "
                "base_footprint-to-pelvis_link TF: "
                f"epoch={epoch} "
                f"sequence={sequence} "
                f"stamp_ns={stamp_ns} "
                f"translation=("
                f"{transform.transform.translation.x:.9f}, "
                f"{transform.transform.translation.y:.9f}, "
                f"{transform.transform.translation.z:.9f})."
            )

        elif self._published_count % 100 == 0:
            self.get_logger().info(
                "Dynamic pelvis TF publication progress: "
                f"count={self._published_count} "
                f"epoch={epoch} "
                f"sequence={sequence} "
                f"stamp_ns={stamp_ns}."
            )


def main(args=None) -> None:
    """Run the node with deterministic signal-aware shutdown."""

    rclpy.init(args=args)

    node = HumanoidPelvisTfPublisher()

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
            "[humanoid_pelvis_tf_publisher] "
            "Shutting down humanoid pelvis TF publisher.",
            flush=True,
        )

        executor.remove_node(node)
        node.destroy_node()

        if rclpy.ok():
            rclpy.shutdown()

if __name__ == "__main__":
    main()
