#!/usr/bin/env python3
"""
Simulation-only startup posture reference holder for Layer 05-06.03.

Purpose
-------
Provide a temporary standing-reference fixture while the real balance
controller is being developed.

This node does NOT publish raw actuator effort.  It publishes the canonical
hardware-independent JointImpedanceCommand to:

    /humanoid/control/joint_impedance_candidate

The normal runtime path remains:

    simulation_startup_posture_hold
        -> /humanoid/control/joint_impedance_candidate
        -> command_safety_gate_node
        -> /humanoid/control/joint_impedance_safe
        -> mujoco_joint_impedance_servo_node
        -> /safe_effort_controller/commands
        -> safe_effort_controller

The holder is intentionally not the final standing/balance controller.

Inputs
------
/joint_states
    sensor_msgs/msg/JointState

Output
------
/humanoid/control/joint_impedance_candidate
    humanoid_control_msgs/msg/JointImpedanceCommand

Services
--------
~/capture_and_enable
    Capture the current complete actuated-joint posture and enable the holder.

~/arm_capture_on_next_state
    Clear cached joint measurements and capture the first subsequent complete
    JointState.  For reset bootstrap, call this while the simulation is paused
    immediately before reset_world, then resume the simulation.

~/disable
    Disable the holder and publish a disabled impedance command.

~/get_status
    Return the current holder state.

Status topic
------------
/humanoid/mujoco/startup_posture_hold_status
    std_msgs/msg/String

Architectural constraints
-------------------------
1. Simulation-only startup/validation fixture.
2. Never publishes /safe_effort_controller/commands.
3. Never bypasses command_safety_gate_node.
4. Never publishes /humanoid/control/joint_impedance_safe.
5. Never commands MuJoCo actuators directly.
6. Candidate-command ownership must be exclusive.
7. q_des is captured from measured joint position.
8. qdot_des = 0.
9. feedforward_torque = 0.
10. Peak-torque logic is not implemented here; actuator limits remain the
    responsibility of the safety/servo backend.
"""

from __future__ import annotations

import json
import math
import time
from typing import Dict, List, Optional, Tuple

import rclpy
from humanoid_control_msgs.msg import JointImpedanceCommand
from rcl_interfaces.srv import GetParameters
from rclpy.node import Node
from rclpy.qos import (
    QoSProfile,
    ReliabilityPolicy,
)
from sensor_msgs.msg import JointState
from std_msgs.msg import String
from std_srvs.srv import Trigger


NODE_NAME = "simulation_startup_posture_hold"

JOINT_STATE_TOPIC = "/joint_states"
CANDIDATE_COMMAND_TOPIC = (
    "/humanoid/control/joint_impedance_candidate"
)
STATUS_TOPIC = (
    "/humanoid/mujoco/startup_posture_hold_status"
)

CONTROLLER_PARAMETER_SERVICE = (
    "/safe_effort_controller/get_parameters"
)

PUBLISH_PERIOD_SEC = 0.010
STATUS_PERIOD_SEC = 0.500

# Maximum age of live JointState data, measured in wall time.
# The holder may intentionally keep refreshing its command while MuJoCo is
# paused, but it must not enable from a stale pre-arm sample.
ENABLE_STATE_MAX_AGE_SEC = 0.250


def finite(value: float) -> bool:
    """Return True only for a finite numeric value."""
    return math.isfinite(float(value))


def load_controller_joints_from_runtime(
    node: Node,
) -> List[str]:
    """
    Read the authoritative safe_effort_controller joint order.

    The holder uses this order only to construct a complete command.  Downstream
    receivers are still required to map by joint_names rather than assuming
    vector order.
    """

    client = node.create_client(
        GetParameters,
        CONTROLLER_PARAMETER_SERVICE,
    )

    if not client.wait_for_service(timeout_sec=10.0):
        raise RuntimeError(
            "Controller parameter service is unavailable: "
            f"{CONTROLLER_PARAMETER_SERVICE}"
        )

    request = GetParameters.Request()
    request.names = ["joints"]

    future = client.call_async(request)

    rclpy.spin_until_future_complete(
        node,
        future,
        timeout_sec=10.0,
    )

    if not future.done():
        raise RuntimeError(
            "Timed out while reading safe_effort_controller.joints"
        )

    exception = future.exception()
    if exception is not None:
        raise RuntimeError(
            "Controller parameter request failed: "
            f"{type(exception).__name__}: {exception}"
        )

    response = future.result()

    if response is None or len(response.values) != 1:
        raise RuntimeError(
            "Controller parameter response did not contain "
            "exactly one value"
        )

    joints = [
        str(name)
        for name in response.values[0].string_array_value
    ]

    if not joints:
        raise RuntimeError(
            "safe_effort_controller.joints is empty"
        )

    if len(joints) != len(set(joints)):
        raise RuntimeError(
            "safe_effort_controller.joints contains duplicates"
        )

    return joints


def joint_impedance_gains(
    joint_name: str,
) -> Tuple[float, float]:
    """
    Return conservative startup-reference impedance gains.

    These are reference-level gains.  The MuJoCo impedance servo remains
    responsible for converting the safe command to effort and enforcing its
    actuator contract.
    """

    if "knee" in joint_name:
        return 500.0, 40.0

    if "hip" in joint_name or "ankle" in joint_name:
        return 400.0, 32.0

    if "waist" in joint_name:
        return 140.0, 12.0

    if "shoulder" in joint_name:
        return 90.0, 8.0

    if "elbow" in joint_name:
        return 70.0, 7.0

    if "neck" in joint_name:
        return 35.0, 3.0

    return 60.0, 6.0


class SimulationStartupPostureHold(Node):
    """
    Temporary captured-posture impedance-reference publisher.

    This class deliberately contains no MuJoCo model, no direct effort
    publisher, and no attitude/balance controller.  Layer 05-06.03 develops
    the actual balance controller separately.
    """

    def __init__(self) -> None:
        # Keep the node on wall time so it continues refreshing the reference
        # while simulation time is paused.  Command timestamps are copied from
        # the latest JointState header, which preserves the simulation-time
        # domain expected by the command-safety path.
        super().__init__(NODE_NAME)

        self.controller_joints = (
            load_controller_joints_from_runtime(self)
        )

        self.latest_position: Dict[str, float] = {}
        self.latest_velocity: Dict[str, float] = {}

        self.latest_joint_stamp_sec: Optional[int] = None
        self.latest_joint_stamp_nanosec: Optional[int] = None
        self.latest_joint_state_wall_time: Optional[float] = None

        self.reference_position: Optional[
            Dict[str, float]
        ] = None

        self.enabled = False
        self.capture_on_next_state = False
        self.fresh_joint_state_after_arm = False

        self.sequence = 0
        self.command_count = 0
        self.disabled_command_count = 0
        self.last_ownership_error_logged = False

        # JointState is sensor data.  BEST_EFFORT avoids QoS incompatibility
        # with a BEST_EFFORT joint_state_broadcaster.
        joint_state_qos = QoSProfile(
            depth=20,
            reliability=ReliabilityPolicy.BEST_EFFORT,
        )

        command_qos = QoSProfile(
            depth=20,
            reliability=ReliabilityPolicy.RELIABLE,
        )

        self.joint_subscription = self.create_subscription(
            JointState,
            JOINT_STATE_TOPIC,
            self.joint_state_callback,
            joint_state_qos,
        )

        self.command_publisher = self.create_publisher(
            JointImpedanceCommand,
            CANDIDATE_COMMAND_TOPIC,
            command_qos,
        )

        self.status_publisher = self.create_publisher(
            String,
            STATUS_TOPIC,
            10,
        )

        self.capture_service = self.create_service(
            Trigger,
            "~/capture_and_enable",
            self.capture_and_enable_callback,
        )

        self.arm_capture_service = self.create_service(
            Trigger,
            "~/arm_capture_on_next_state",
            self.arm_capture_on_next_state_callback,
        )

        self.disable_service = self.create_service(
            Trigger,
            "~/disable",
            self.disable_callback,
        )

        self.status_service = self.create_service(
            Trigger,
            "~/get_status",
            self.get_status_callback,
        )

        self.command_timer = self.create_timer(
            PUBLISH_PERIOD_SEC,
            self.publish_command,
        )

        self.status_timer = self.create_timer(
            STATUS_PERIOD_SEC,
            self.publish_status,
        )

        self.get_logger().info(
            "Started simulation startup posture reference holder: "
            f"{len(self.controller_joints)} actuated joints; "
            f"candidate_topic={CANDIDATE_COMMAND_TOPIC}; "
            "direct_effort_output=DISABLED; "
            "balance_control=DISABLED."
        )

    # ------------------------------------------------------------------
    # State handling
    # ------------------------------------------------------------------

    def joint_state_callback(
        self,
        message: JointState,
    ) -> None:
        """Store the latest finite controller-joint state by joint name."""

        position_by_name = {
            str(name): float(position)
            for name, position in zip(
                message.name,
                message.position,
            )
            if finite(position)
        }

        velocity_by_name = {
            str(name): float(velocity)
            for name, velocity in zip(
                message.name,
                message.velocity,
            )
            if finite(velocity)
        }

        for joint_name in self.controller_joints:
            if joint_name in position_by_name:
                self.latest_position[joint_name] = (
                    position_by_name[joint_name]
                )

            self.latest_velocity[joint_name] = (
                velocity_by_name.get(joint_name, 0.0)
            )

        self.latest_joint_stamp_sec = int(
            message.header.stamp.sec
        )
        self.latest_joint_stamp_nanosec = int(
            message.header.stamp.nanosec
        )
        self.latest_joint_state_wall_time = (
            time.monotonic()
        )

        if self.capture_on_next_state:
            self.fresh_joint_state_after_arm = (
                self.have_complete_joint_state()
            )
            self.try_complete_fresh_state_capture()

    def have_complete_joint_state(self) -> bool:
        """True when every controller joint has a finite measured position."""

        return all(
            joint_name in self.latest_position
            for joint_name in self.controller_joints
        )

    def joint_state_is_fresh(self) -> bool:
        """True when the most recently received JointState is wall-time fresh."""

        if self.latest_joint_state_wall_time is None:
            return False

        return (
            time.monotonic()
            - self.latest_joint_state_wall_time
            <= ENABLE_STATE_MAX_AGE_SEC
        )

    # ------------------------------------------------------------------
    # Command ownership
    # ------------------------------------------------------------------

    def candidate_topic_owned_exclusively(self) -> bool:
        """
        True only when this holder is the sole candidate-command publisher.

        command_safety_gate_node is a subscriber on this topic, so a count of
        exactly one means this holder owns the command source without a
        competing stand_pose_node or balance_controller_node.
        """

        return (
            self.count_publishers(
                CANDIDATE_COMMAND_TOPIC
            )
            == 1
        )

    def enforce_exclusive_ownership(self) -> bool:
        """
        Disable command generation if another candidate publisher exists.

        Returns True when exclusive ownership is valid.
        """

        publisher_count = self.count_publishers(
            CANDIDATE_COMMAND_TOPIC
        )

        if publisher_count == 1:
            self.last_ownership_error_logged = False
            return True

        if self.enabled or self.capture_on_next_state:
            self.enabled = False
            self.capture_on_next_state = False
            self.fresh_joint_state_after_arm = False
            self.reference_position = None

        if not self.last_ownership_error_logged:
            self.get_logger().error(
                "Candidate-command ownership invalid: "
                f"{CANDIDATE_COMMAND_TOPIC} must have exactly "
                "one publisher (this holder only); "
                f"found {publisher_count}. Holder disabled."
            )
            self.last_ownership_error_logged = True

        return False

    # ------------------------------------------------------------------
    # Services
    # ------------------------------------------------------------------

    def arm_capture_on_next_state_callback(
        self,
        request: Trigger.Request,
        response: Trigger.Response,
    ) -> Trigger.Response:
        """
        Clear cached measurements and arm first-fresh-state capture.

        For deterministic reset bootstrap, invoke while MuJoCo is paused,
        perform reset_world, then resume the simulation.  This prevents a
        pre-reset JointState from racing with the reset.
        """

        del request

        publisher_count = self.count_publishers(
            CANDIDATE_COMMAND_TOPIC
        )

        if publisher_count != 1:
            self.enabled = False
            self.capture_on_next_state = False
            self.fresh_joint_state_after_arm = False
            self.reference_position = None

            response.success = False
            response.message = (
                "Fresh-state capture rejected: "
                f"{CANDIDATE_COMMAND_TOPIC} must have exactly "
                "one publisher (this holder only); "
                f"found {publisher_count}."
            )
            return response

        self.enabled = False
        self.capture_on_next_state = True
        self.fresh_joint_state_after_arm = False

        # Discard all pre-arm state.
        self.latest_position.clear()
        self.latest_velocity.clear()
        self.latest_joint_stamp_sec = None
        self.latest_joint_stamp_nanosec = None
        self.latest_joint_state_wall_time = None
        self.reference_position = None

        self.publish_disabled_command()

        response.success = True
        response.message = (
            "Armed first-fresh-JointState capture. "
            "Holder remains disabled until one complete new "
            "JointState is received."
        )

        return response

    def try_complete_fresh_state_capture(
        self,
    ) -> None:
        """Enable the holder after a complete, fresh post-arm JointState."""

        if not self.capture_on_next_state:
            return

        if not self.fresh_joint_state_after_arm:
            return

        if not self.have_complete_joint_state():
            return

        if not self.joint_state_is_fresh():
            return

        if not self.enforce_exclusive_ownership():
            return

        self.reference_position = {
            joint_name: float(
                self.latest_position[joint_name]
            )
            for joint_name in self.controller_joints
        }

        self.capture_on_next_state = False
        self.fresh_joint_state_after_arm = False
        self.enabled = True

        self.get_logger().warning(
            "Captured first fresh complete JointState and "
            "enabled simulation startup posture reference."
        )

        # Publish immediately rather than waiting for the next timer tick.
        self.publish_command()

    def capture_and_enable_callback(
        self,
        request: Trigger.Request,
        response: Trigger.Response,
    ) -> Trigger.Response:
        """Capture the current complete actuator posture and enable holding."""

        del request

        publisher_count = self.count_publishers(
            CANDIDATE_COMMAND_TOPIC
        )

        if publisher_count != 1:
            self.enabled = False
            self.reference_position = None

            response.success = False
            response.message = (
                "Startup posture capture rejected: "
                f"{CANDIDATE_COMMAND_TOPIC} must have exactly "
                "one publisher (this holder only); "
                f"found {publisher_count}."
            )
            return response

        if not self.have_complete_joint_state():
            missing = [
                joint_name
                for joint_name in self.controller_joints
                if joint_name not in self.latest_position
            ]

            response.success = False
            response.message = (
                "Cannot capture startup posture; missing joints: "
                + ", ".join(missing)
            )
            return response

        if not self.joint_state_is_fresh():
            response.success = False
            response.message = (
                "Cannot capture startup posture; latest JointState "
                "is stale or unavailable."
            )
            return response

        self.capture_on_next_state = False
        self.fresh_joint_state_after_arm = False

        self.reference_position = {
            joint_name: float(
                self.latest_position[joint_name]
            )
            for joint_name in self.controller_joints
        }

        self.enabled = True

        self.publish_command()

        response.success = True
        response.message = (
            "Captured and enabled simulation startup posture "
            f"reference for {len(self.controller_joints)} actuated joints."
        )

        return response

    def disable_callback(
        self,
        request: Trigger.Request,
        response: Trigger.Response,
    ) -> Trigger.Response:
        """Disable the holder and publish an explicitly disabled command."""

        del request

        self.enabled = False
        self.capture_on_next_state = False
        self.fresh_joint_state_after_arm = False
        self.reference_position = None

        self.publish_disabled_command()

        response.success = True
        response.message = (
            "Simulation startup posture holder disabled; "
            "published enabled=false candidate command."
        )

        return response

    def get_status_callback(
        self,
        request: Trigger.Request,
        response: Trigger.Response,
    ) -> Trigger.Response:
        """Return a compact machine-readable holder status."""

        del request
        response.success = True
        response.message = self.status_json()
        return response

    # ------------------------------------------------------------------
    # Message construction
    # ------------------------------------------------------------------

    def apply_latest_joint_stamp(
        self,
        message: JointImpedanceCommand,
    ) -> None:
        """
        Stamp the command in the same time domain as /joint_states.

        The node itself uses wall time so its timer continues while simulation
        time is paused.  Copying the source JointState timestamp prevents an
        epoch-time/simulation-time mismatch at the command safety gate.
        """

        if (
            self.latest_joint_stamp_sec is not None
            and self.latest_joint_stamp_nanosec is not None
        ):
            message.header.stamp.sec = int(
                self.latest_joint_stamp_sec
            )
            message.header.stamp.nanosec = int(
                self.latest_joint_stamp_nanosec
            )
        else:
            now = self.get_clock().now().to_msg()
            message.header.stamp.sec = int(now.sec)
            message.header.stamp.nanosec = int(
                now.nanosec
            )

        message.header.frame_id = ""

    def next_sequence(self) -> int:
        """Return a monotonically increasing uint32 command sequence."""
        self.sequence = (self.sequence + 1) & 0xFFFFFFFF
        return self.sequence

    def make_disabled_command(
        self,
    ) -> JointImpedanceCommand:
        """Construct a complete disabled candidate impedance command."""

        message = JointImpedanceCommand()
        self.apply_latest_joint_stamp(message)

        message.sequence = self.next_sequence()
        message.joint_names = list(
            self.controller_joints
        )

        joint_count = len(self.controller_joints)

        message.desired_position = [
            0.0
            for _ in range(joint_count)
        ]
        message.desired_velocity = [
            0.0
            for _ in range(joint_count)
        ]
        message.feedforward_torque = [
            0.0
            for _ in range(joint_count)
        ]
        message.kp = [
            0.0
            for _ in range(joint_count)
        ]
        message.kd = [
            0.0
            for _ in range(joint_count)
        ]
        message.enabled = [
            False
            for _ in range(joint_count)
        ]

        return message

    def make_hold_command(
        self,
    ) -> JointImpedanceCommand:
        """Construct the captured-posture impedance reference."""

        if self.reference_position is None:
            raise RuntimeError(
                "Cannot build hold command without a reference posture"
            )

        message = JointImpedanceCommand()
        self.apply_latest_joint_stamp(message)

        message.sequence = self.next_sequence()
        message.joint_names = list(
            self.controller_joints
        )

        message.desired_position = [
            float(
                self.reference_position[joint_name]
            )
            for joint_name in self.controller_joints
        ]

        message.desired_velocity = [
            0.0
            for _ in self.controller_joints
        ]

        # Startup fixture does not inject balance/gravity feed-forward torque.
        # The actual Layer 05-06 balance controller owns that functionality.
        message.feedforward_torque = [
            0.0
            for _ in self.controller_joints
        ]

        kp: List[float] = []
        kd: List[float] = []

        for joint_name in self.controller_joints:
            proportional_gain, derivative_gain = (
                joint_impedance_gains(joint_name)
            )
            kp.append(float(proportional_gain))
            kd.append(float(derivative_gain))

        message.kp = kp
        message.kd = kd
        message.enabled = [
            True
            for _ in self.controller_joints
        ]

        return message

    # ------------------------------------------------------------------
    # Publishing
    # ------------------------------------------------------------------

    def publish_disabled_command(self) -> None:
        """
        Publish one disabled candidate command.

        If another candidate publisher exists, do not publish at all; this
        avoids creating an intentional command-source conflict.
        """

        if not self.candidate_topic_owned_exclusively():
            return

        self.command_publisher.publish(
            self.make_disabled_command()
        )

        self.disabled_command_count += 1

    def publish_command(self) -> None:
        """Publish the current startup impedance reference."""

        if not self.enforce_exclusive_ownership():
            return

        if (
            not self.enabled
            or self.reference_position is None
        ):
            self.publish_disabled_command()
            return

        if not self.have_complete_joint_state():
            self.enabled = False
            self.reference_position = None
            self.publish_disabled_command()
            self.get_logger().error(
                "Lost complete JointState; holder disabled."
            )
            return

        message = self.make_hold_command()

        self.command_publisher.publish(message)
        self.command_count += 1

    # ------------------------------------------------------------------
    # Status
    # ------------------------------------------------------------------

    def status_dict(self) -> dict:
        """Build the holder status dictionary."""

        latest_age = None

        if self.latest_joint_state_wall_time is not None:
            latest_age = (
                time.monotonic()
                - self.latest_joint_state_wall_time
            )

        return {
            "node": NODE_NAME,
            "enabled": bool(self.enabled),
            "capture_on_next_state": bool(
                self.capture_on_next_state
            ),
            "candidate_topic": CANDIDATE_COMMAND_TOPIC,
            "candidate_publisher_count": int(
                self.count_publishers(
                    CANDIDATE_COMMAND_TOPIC
                )
            ),
            "exclusive_candidate_ownership": bool(
                self.candidate_topic_owned_exclusively()
            ),
            "controller_joint_count": int(
                len(self.controller_joints)
            ),
            "complete_joint_state": bool(
                self.have_complete_joint_state()
            ),
            "joint_state_age_sec": (
                None
                if latest_age is None
                else float(latest_age)
            ),
            "command_count": int(self.command_count),
            "disabled_command_count": int(
                self.disabled_command_count
            ),
            "raw_effort_output": False,
            "balance_control": False,
        }

    def status_json(self) -> str:
        """Serialize status as compact JSON."""
        return json.dumps(
            self.status_dict(),
            separators=(",", ":"),
            sort_keys=True,
        )

    def publish_status(self) -> None:
        """Publish periodic holder status."""
        message = String()
        message.data = self.status_json()
        self.status_publisher.publish(message)

def main(args=None) -> None:
    """Run the simulation-only startup posture reference holder."""

    rclpy.init(args=args)

    node: Optional[
        SimulationStartupPostureHold
    ] = None

    try:
        node = SimulationStartupPostureHold()
        rclpy.spin(node)

    except KeyboardInterrupt:
        pass

    finally:
        if node is not None:
            node.enabled = False
            node.capture_on_next_state = False
            node.fresh_joint_state_after_arm = False
            node.reference_position = None

            # Only use ROS graph/publisher APIs while the rclpy context
            # is still valid.  On ROS 2 Humble, Ctrl+C may invalidate
            # the context before execution reaches this finally block.
            if rclpy.ok():
                for _ in range(5):
                    node.publish_disabled_command()

            try:
                node.destroy_node()
            except Exception:
                # Shutdown cleanup must never convert Ctrl+C into a
                # process failure merely because the ROS context has
                # already been invalidated.
                pass

        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
