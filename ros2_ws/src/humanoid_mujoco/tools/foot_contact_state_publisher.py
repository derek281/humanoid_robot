#!/usr/bin/env python3

"""Publish provisional humanoid foot-contact state from FTS wrenches.

Input
-----
/left_foot_ft_broadcaster/wrench
/right_foot_ft_broadcaster/wrench

Raw diagnostic output
---------------------
/left_foot/force_z
/right_foot/force_z

The raw Z fields are preserved for compatibility and diagnostics.

Normal-force output
-------------------
/left_foot/normal_force
/right_foot/normal_force

Runtime standing-versus-unloaded validation identifies local Z as the
provisional foot-normal axis for the active left_foot_ft_frame and
right_foot_ft_frame conventions. The signed local-Z component is published
as normal_force.

Contact output
--------------
/left_foot/contact
/right_foot/contact
/foot_contact_state

Publication architecture
------------------------
The two wrench callbacks only store their newest messages.

A 100 Hz timer publishes one synchronized derived state. This avoids the old
behavior where two 500 Hz callbacks generated approximately 1000 combined
messages per second.

Limitations
-----------
- The MuJoCo FTS is a transmitted body-parent wrench.
- This is not direct per-contact-point ground reaction data.
- The threshold is provisional.
- Contact hysteresis, debounce, center of pressure and support polygons are
  implemented in later humanoid control components.
"""

from __future__ import annotations

import math

import rclpy
from geometry_msgs.msg import WrenchStamped
from rclpy.node import Node
from std_msgs.msg import Bool
from std_msgs.msg import Float64
from std_msgs.msg import Int8MultiArray
from std_msgs.msg import MultiArrayDimension


class FootContactStatePublisher(Node):
    """Convert two six-axis wrenches into synchronized contact state."""

    def __init__(self) -> None:
        """Initialize parameters, subscriptions, publishers and timer."""

        super().__init__(
            "foot_contact_state_publisher"
        )

        # ------------------------------------------------------------
        # Configurable contact policy
        # ------------------------------------------------------------

        self.declare_parameter(
            "contact_threshold_n",
            20.0,
        )

        self.declare_parameter(
            "left_normal_axis",
            "z",
        )

        self.declare_parameter(
            "right_normal_axis",
            "z",
        )

        self.declare_parameter(
            "publish_rate_hz",
            100.0,
        )

        self.contact_threshold_n = float(
            self.get_parameter(
                "contact_threshold_n"
            ).value
        )

        self.left_normal_axis = str(
            self.get_parameter(
                "left_normal_axis"
            ).value
        ).lower()

        self.right_normal_axis = str(
            self.get_parameter(
                "right_normal_axis"
            ).value
        ).lower()

        self.publish_rate_hz = float(
            self.get_parameter(
                "publish_rate_hz"
            ).value
        )

        valid_axes = {
            "x",
            "y",
            "z",
        }

        if (
            not math.isfinite(
                self.contact_threshold_n
            )
            or self.contact_threshold_n < 0.0
        ):
            raise ValueError(
                "contact_threshold_n must be finite and nonnegative"
            )

        if self.left_normal_axis not in valid_axes:
            raise ValueError(
                "left_normal_axis must be x, y or z"
            )

        if self.right_normal_axis not in valid_axes:
            raise ValueError(
                "right_normal_axis must be x, y or z"
            )

        if (
            not math.isfinite(
                self.publish_rate_hz
            )
            or self.publish_rate_hz <= 0.0
        ):
            raise ValueError(
                "publish_rate_hz must be finite and positive"
            )

        # ------------------------------------------------------------
        # Newest input samples
        # ------------------------------------------------------------

        self.left_wrench: WrenchStamped | None = None
        self.right_wrench: WrenchStamped | None = None

        # ------------------------------------------------------------
        # Wrench subscriptions
        #
        # These callbacks only store data. They do not publish output.
        # ------------------------------------------------------------

        self.create_subscription(
            WrenchStamped,
            "/left_foot_ft_broadcaster/wrench",
            self.left_wrench_callback,
            10,
        )

        self.create_subscription(
            WrenchStamped,
            "/right_foot_ft_broadcaster/wrench",
            self.right_wrench_callback,
            10,
        )

        # ------------------------------------------------------------
        # Raw force publications
        # ------------------------------------------------------------

        self.left_force_z_publisher = (
            self.create_publisher(
                Float64,
                "/left_foot/force_z",
                10,
            )
        )

        self.right_force_z_publisher = (
            self.create_publisher(
                Float64,
                "/right_foot/force_z",
                10,
            )
        )

        # ------------------------------------------------------------
        # Selected local-normal force publications
        # ------------------------------------------------------------

        self.left_normal_force_publisher = (
            self.create_publisher(
                Float64,
                "/left_foot/normal_force",
                10,
            )
        )

        self.right_normal_force_publisher = (
            self.create_publisher(
                Float64,
                "/right_foot/normal_force",
                10,
            )
        )

        # ------------------------------------------------------------
        # Contact publications
        # ------------------------------------------------------------

        self.left_contact_publisher = (
            self.create_publisher(
                Bool,
                "/left_foot/contact",
                10,
            )
        )

        self.right_contact_publisher = (
            self.create_publisher(
                Bool,
                "/right_foot/contact",
                10,
            )
        )

        self.combined_contact_publisher = (
            self.create_publisher(
                Int8MultiArray,
                "/foot_contact_state",
                10,
            )
        )

        # ------------------------------------------------------------
        # Fixed derived-state rate
        # ------------------------------------------------------------

        self.create_timer(
            1.0 / self.publish_rate_hz,
            self.publish_derived_state,
        )

        self.get_logger().info(
            "Foot-contact publisher started: "
            f"left_axis={self.left_normal_axis}, "
            f"right_axis={self.right_normal_axis}, "
            f"threshold={self.contact_threshold_n:.3f} N, "
            f"rate={self.publish_rate_hz:.3f} Hz"
        )

    def left_wrench_callback(
        self,
        message: WrenchStamped,
    ) -> None:
        """Store the newest left-foot wrench."""

        self.left_wrench = message

    def right_wrench_callback(
        self,
        message: WrenchStamped,
    ) -> None:
        """Store the newest right-foot wrench."""

        self.right_wrench = message

    @staticmethod
    def selected_component(
        message: WrenchStamped,
        axis_name: str,
    ) -> float:
        """Return one force component from a WrenchStamped message."""

        force = message.wrench.force

        if axis_name == "x":
            return float(force.x)

        if axis_name == "y":
            return float(force.y)

        return float(force.z)

    def is_contact(
        self,
        normal_force: float,
    ) -> bool:
        """Apply the provisional magnitude threshold."""

        return (
            abs(normal_force)
            >= self.contact_threshold_n
        )

    def publish_derived_state(self) -> None:
        """Publish one synchronized left/right contact-state sample."""

        if (
            self.left_wrench is None
            or self.right_wrench is None
        ):
            return

        left_force_z = float(
            self.left_wrench.wrench.force.z
        )

        right_force_z = float(
            self.right_wrench.wrench.force.z
        )

        left_normal_force = (
            self.selected_component(
                self.left_wrench,
                self.left_normal_axis,
            )
        )

        right_normal_force = (
            self.selected_component(
                self.right_wrench,
                self.right_normal_axis,
            )
        )

        left_contact = self.is_contact(
            left_normal_force
        )

        right_contact = self.is_contact(
            right_normal_force
        )

        left_force_z_message = Float64()
        left_force_z_message.data = left_force_z

        right_force_z_message = Float64()
        right_force_z_message.data = right_force_z

        left_normal_message = Float64()
        left_normal_message.data = (
            left_normal_force
        )

        right_normal_message = Float64()
        right_normal_message.data = (
            right_normal_force
        )

        left_contact_message = Bool()
        left_contact_message.data = (
            left_contact
        )

        right_contact_message = Bool()
        right_contact_message.data = (
            right_contact
        )

        combined_message = Int8MultiArray()

        dimension = MultiArrayDimension()
        dimension.label = "left_right_contact"
        dimension.size = 2
        dimension.stride = 2

        combined_message.layout.dim = [
            dimension
        ]

        combined_message.layout.data_offset = 0

        combined_message.data = [
            1 if left_contact else 0,
            1 if right_contact else 0,
        ]

        self.left_force_z_publisher.publish(
            left_force_z_message
        )

        self.right_force_z_publisher.publish(
            right_force_z_message
        )

        self.left_normal_force_publisher.publish(
            left_normal_message
        )

        self.right_normal_force_publisher.publish(
            right_normal_message
        )

        self.left_contact_publisher.publish(
            left_contact_message
        )

        self.right_contact_publisher.publish(
            right_contact_message
        )

        self.combined_contact_publisher.publish(
            combined_message
        )


def main() -> None:
    """Start the ROS 2 contact-state process."""

    rclpy.init()

    node = FootContactStatePublisher()

    try:
        rclpy.spin(node)

    except KeyboardInterrupt:
        pass

    finally:
        node.destroy_node()

        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
