#!/usr/bin/env python3
"""Minimal startup joint-impedance posture holder.

Behavior:
  * Disabled at startup.
  * Reads /joint_states.
  * On enable, captures the current complete controller-joint positions as qd.
  * Publishes only qd, qdot_d=0, tau_ff=0, kp, kd and joint_names.
  * Refuses enable if another publisher exists on the candidate topic.
  * Disables if ownership is lost or /joint_states becomes stale.
  * Does not use MuJoCo keyframes, qpos0, or a hard-coded nominal posture.
"""

from __future__ import annotations

import math
from typing import Dict, List, Optional

import rclpy
from rclpy.node import Node
from sensor_msgs.msg import JointState
from std_srvs.srv import Trigger
from rosidl_runtime_py.utilities import get_message

JOINT_STATE_TOPIC = "/joint_states"
CANDIDATE_TOPIC = "/humanoid/control/joint_impedance_candidate"
DEFAULT_COMMAND_TYPE = "humanoid_control_msgs/msg/JointImpedanceCommand"
PUBLISH_RATE_HZ = 100.0
MAX_STATE_AGE_SEC = 0.250

JOINTS: List[str] = [
    "left_hip_pitch_joint", "left_hip_roll_joint", "left_hip_yaw_joint",
    "left_knee_joint", "left_ankle_pitch_joint", "left_ankle_roll_joint",
    "right_hip_pitch_joint", "right_hip_roll_joint", "right_hip_yaw_joint",
    "right_knee_joint", "right_ankle_pitch_joint", "right_ankle_roll_joint",
    "waist_yaw_joint", "neck_yaw_joint", "neck_pitch_joint",
    "right_shoulder_pitch_joint", "right_shoulder_roll_joint",
    "right_shoulder_yaw_joint", "right_elbow_joint",
    "left_shoulder_pitch_joint", "left_shoulder_roll_joint",
    "left_shoulder_yaw_joint", "left_elbow_joint",
]

KP = [250.0, 200.0, 120.0, 100.0, 120.0, 100.0,
      250.0, 200.0, 120.0, 100.0, 120.0, 100.0,
      140.0, 35.0, 35.0, 80.0, 80.0, 50.0, 60.0,
      80.0, 80.0, 50.0, 60.0]

KD = [25.0, 20.0, 12.0, 10.0, 15.0, 12.0,
      25.0, 20.0, 12.0, 10.0, 15.0, 12.0,
      12.0, 3.0, 3.0, 8.0, 8.0, 5.0, 6.0,
      8.0, 8.0, 5.0, 6.0]


def finite(x: float) -> bool:
    return math.isfinite(float(x))


class SimulationStartupPostureHold(Node):
    def __init__(self) -> None:
        super().__init__("simulation_startup_posture_hold")

        self.declare_parameter("command_message_type", DEFAULT_COMMAND_TYPE)
        self.declare_parameter("publish_rate_hz", PUBLISH_RATE_HZ)
        self.declare_parameter("max_state_age_sec", MAX_STATE_AGE_SEC)

        msg_type = str(self.get_parameter("command_message_type").value)
        rate = float(self.get_parameter("publish_rate_hz").value)
        self.max_age = float(self.get_parameter("max_state_age_sec").value)

        if len(JOINTS) != 23 or len(KP) != 23 or len(KD) != 23:
            raise RuntimeError("Joint/gain arrays must each contain 23 entries")

        try:
            self.command_class = get_message(msg_type)
        except Exception as exc:
            raise RuntimeError(f"Cannot load command message type: {msg_type}") from exc

        self.enabled = False
        self.latest_position: Dict[str, float] = {}
        self.reference_position: Optional[Dict[str, float]] = None
        self.received_state = False
        self.last_state_time = self.get_clock().now()
        self.state_sequence = 0
        self.enable_sequence = -1

        self.create_subscription(
            JointState, JOINT_STATE_TOPIC, self.joint_state_callback, 10
        )
        self.command_pub = self.create_publisher(
            self.command_class, CANDIDATE_TOPIC, 10
        )

        self.create_service(Trigger, "~/enable", self.enable_callback)
        self.create_service(Trigger, "~/disable", self.disable_callback)
        self.create_service(Trigger, "~/status", self.status_callback)
        self.create_timer(1.0 / rate, self.publish_callback)

        self.get_logger().info(
            f"Minimal holder ready: DISABLED; joints={len(JOINTS)}; "
            f"candidate={CANDIDATE_TOPIC}; rate={rate:.1f} Hz"
        )

    def joint_state_callback(self, msg: JointState) -> None:
        values = {
            n: float(p) for n, p in zip(msg.name, msg.position) if finite(p)
        }
        missing = [j for j in JOINTS if j not in values]
        if missing:
            return
        self.latest_position = {j: values[j] for j in JOINTS}
        self.last_state_time = self.get_clock().now()
        self.received_state = True
        self.state_sequence += 1

    def state_age(self) -> float:
        if not self.received_state:
            return float("inf")
        return max(0.0, (self.get_clock().now() - self.last_state_time).nanoseconds * 1e-9)

    def state_fresh(self) -> bool:
        return self.received_state and self.state_age() <= self.max_age

    def other_publishers(self) -> List[str]:
        result = []
        own = self.get_name()
        for info in self.get_publishers_info_by_topic(CANDIDATE_TOPIC):
            name = info.node_name
            namespace = info.node_namespace.rstrip("/") or "/"
            if name == own and namespace == (self.get_namespace().rstrip("/") or "/"):
                continue
            result.append(f"{namespace}/{name}".replace("//", "/"))
        return sorted(set(result))

    def ownership_ok(self) -> bool:
        others = self.other_publishers()
        if others:
            self.get_logger().error(
                f"Candidate ownership conflict: {CANDIDATE_TOPIC}; "
                f"other publisher(s): {', '.join(others)}"
            )
            return False
        return True

    def disable_internal(self, reason: str) -> None:
        was_enabled = self.enabled
        self.enabled = False
        self.reference_position = None
        self.enable_sequence = -1
        if was_enabled:
            self.get_logger().warning(f"Holder DISABLED: {reason}")

    def enable_callback(self, request: Trigger.Request, response: Trigger.Response):
        del request
        if not self.ownership_ok():
            response.success = False
            response.message = "ENABLE REJECTED: another candidate publisher exists."
            return response
        if not self.received_state:
            response.success = False
            response.message = "ENABLE REJECTED: no complete /joint_states received."
            return response
        if not self.state_fresh():
            response.success = False
            response.message = f"ENABLE REJECTED: /joint_states stale ({self.state_age():.3f}s)."
            return response

        # Authoritative holder reference: actual initial state seen on /joint_states.
        self.reference_position = {j: float(self.latest_position[j]) for j in JOINTS}
        self.enable_sequence = self.state_sequence
        self.enabled = True

        response.success = True
        response.message = (
            "Holder ENABLED; qd captured from actual /joint_states; "
            "qdot_d=0; tau_ff=0."
        )
        self.get_logger().warning("STARTUP POSTURE HOLDER ENABLED")
        return response

    def disable_callback(self, request: Trigger.Request, response: Trigger.Response):
        del request
        self.disable_internal("disable service")
        response.success = True
        response.message = "Holder DISABLED."
        return response

    def status_callback(self, request: Trigger.Request, response: Trigger.Response):
        del request
        others = self.other_publishers()
        response.success = self.enabled and not others
        response.message = (
            f"enabled={self.enabled}; state_received={self.received_state}; "
            f"state_age_sec={self.state_age():.6f}; "
            f"reference_captured={self.reference_position is not None}; "
            f"other_candidate_publishers={others}"
        )
        return response

    @staticmethod
    def set_field(msg, names: List[str], value) -> str:
        for name in names:
            if hasattr(msg, name):
                setattr(msg, name, value)
                return name
        raise RuntimeError("Message is missing fields: " + ", ".join(names))

    def build_command(self):
        if self.reference_position is None:
            return None
        msg = self.command_class()
        if hasattr(msg, "header"):
            try:
                msg.header.stamp = self.get_clock().now().to_msg()
            except Exception:
                pass
        if hasattr(msg, "joint_names"):
            msg.joint_names = list(JOINTS)

        qd = [self.reference_position[j] for j in JOINTS]
        qdot_d = [0.0] * len(JOINTS)
        tau_ff = [0.0] * len(JOINTS)

        self.set_field(msg, ["desired_position", "qd"], qd)
        self.set_field(msg, ["desired_velocity", "qdot_d"], qdot_d)
        self.set_field(msg, ["feedforward_torque", "tau_ff"], tau_ff)
        self.set_field(msg, ["kp"], list(KP))
        self.set_field(msg, ["kd"], list(KD))

        if hasattr(msg, "enabled"):
            msg.enabled = [True] * len(JOINTS)
        return msg

    def publish_callback(self) -> None:
        if not self.enabled:
            return
        if not self.ownership_ok():
            self.disable_internal("another candidate publisher appeared")
            return
        if not self.state_fresh():
            self.disable_internal("/joint_states became stale")
            return
        if self.state_sequence <= self.enable_sequence:
            return
        msg = self.build_command()
        if msg is not None:
            self.command_pub.publish(msg)


def main() -> None:
    rclpy.init()
    node = None
    try:
        node = SimulationStartupPostureHold()
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        if node is not None:
            node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
