"""Preview walking steps and execute bounded cycles in standalone MuJoCo."""

import json
import math
import os
from pathlib import Path as FilePath
import subprocess
import sys
import time

from geometry_msgs.msg import PoseStamped, Twist
from humanoid_control_msgs.msg import ContactState
from nav_msgs.msg import Path
import rclpy
from rclpy.clock import Clock, ClockType
from rclpy.duration import Duration
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.time import Time
from std_msgs.msg import String
from tf2_ros import Buffer, TransformException, TransformListener


PREFIX = "/humanoid/control/walking"
FRAME = "base_footprint"
SWING_DURATION_NS = 600_000_000
ANKLE_LIFT_M = 0.035
SEGMENTS = 12
MAX_INPUT_AGE_SEC = 0.30
VELOCITY_LIMITS = (0.20, 0.10, 0.40)


def swing_samples(start, displacement):
    """Sample position and yaw with smooth lift and touchdown endpoints."""
    x, y, z = start
    dx, dy, dyaw = displacement
    for index in range(SEGMENTS + 1):
        u = index / SEGMENTS
        progress = u**3 * (10 - 15 * u + 6 * u**2)
        lift = ANKLE_LIFT_M * 64 * u**3 * (1 - u)**3
        yield (
            index * SWING_DURATION_NS // SEGMENTS,
            x + progress * dx,
            y + progress * dy,
            z + lift,
            progress * dyaw,
        )


class WalkingControllerNode(Node):
    """Preview a single swing from measured ankle and contact state."""

    def __init__(self):
        super().__init__("walking_controller_node")
        self.contact = None
        self.contact_received_at = 0.0
        self.tf_buffer = Buffer()
        self.tf_listener = TransformListener(self.tf_buffer, self)
        self.paths = {
            side: self.create_publisher(Path, f"{PREFIX}/preview/{side}_ankle", 1)
            for side in ("left", "right")
        }
        self.status = self.create_publisher(String, f"{PREFIX}/preview/status", 10)
        self.create_subscription(ContactState, "/humanoid/state/contact", self.on_contact, 1)
        self.create_subscription(Twist, f"{PREFIX}/preview_velocity", self.on_request, 1)
        runner = self.declare_parameter("simulation_runner", "").value
        self.simulation_process = None
        if runner:
            self.simulation_runner = FilePath(runner).resolve(strict=True)
            self.simulation_status = self.create_publisher(String, f"{PREFIX}/simulation/status", 10)
            self.create_subscription(String, f"{PREFIX}/simulation/direction", self.on_simulation, 1)
            # Standalone physics has its own clock and does not require ROS /clock.
            self.create_timer(0.1, self.poll_simulation, clock=Clock(clock_type=ClockType.STEADY_TIME))

    def report_simulation(self, state, **details):
        self.simulation_status.publish(String(data=json.dumps({"state": state, **details})))

    def on_simulation(self, request):
        direction = request.data.strip().lower()
        if direction not in ("forward", "left", "right", "backward"):
            self.report_simulation("rejected", reason="Expected forward, left, right or backward")
            return
        if self.simulation_process is not None:
            self.report_simulation("rejected", reason="A simulation cycle is already running")
            return
        try:
            self.simulation_process = subprocess.Popen(
                [sys.executable, str(self.simulation_runner), "--direction", direction],
                stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                env={**os.environ, "OPENBLAS_NUM_THREADS": "1"},
            )
        except OSError as error:
            self.report_simulation("failed", direction=direction, reason=str(error))
            return
        self.simulation_direction = direction
        self.simulation_deadline = time.monotonic() + 60
        self.report_simulation("running", direction=direction)

    def poll_simulation(self):
        process = self.simulation_process
        if process is None:
            return
        if process.poll() is None:
            if time.monotonic() < self.simulation_deadline:
                return
            process.kill()
        output, errors = process.communicate()
        self.simulation_process = None
        direction = self.simulation_direction
        try:
            result = json.loads(output)[direction]
        except (ValueError, KeyError):
            reason = errors.strip().splitlines()
            self.report_simulation(
                "failed", direction=direction,
                reason=reason[-1] if reason else f"Simulation exited with code {process.returncode}",
            )
            return
        state = "failed"
        if process.returncode == 0 and result["standalone_passed"]:
            state = "passed" if result["qualified"] else "unqualified"
        self.report_simulation(state, direction=direction, result=result)

    def destroy_node(self):
        if self.simulation_process is not None:
            self.simulation_process.kill()
            self.simulation_process.communicate()
        super().destroy_node()

    def on_contact(self, message):
        self.contact = message
        self.contact_received_at = time.monotonic()

    @staticmethod
    def recent(stamp, now):
        age_ns = now.nanoseconds - Time.from_msg(stamp).nanoseconds
        return (stamp.sec != 0 or stamp.nanosec != 0) and (
            0 <= age_ns <= MAX_INPUT_AGE_SEC * 1_000_000_000
        )

    def on_request(self, request):
        components = (request.linear.x, request.linear.y, request.angular.z)
        unsupported = (request.linear.z, request.angular.x, request.angular.y)
        try:
            if any(unsupported):
                raise ValueError("Only planar x, y and yaw velocity requests are supported")
            if not all(math.isfinite(value) for value in components):
                raise ValueError("Preview velocities must be finite")
            if not any(components):
                raise ValueError("Zero velocity requests generate no step")
            if any(abs(value) > limit for value, limit in zip(components, VELOCITY_LIMITS)):
                raise ValueError("Request exceeds a preview velocity limit")
            side = "left" if request.linear.y > 0.0 else "right"
            self.paths[side].publish(self.build_path(side, components))
        except (ValueError, TransformException) as error:
            self.status.publish(String(data=json.dumps({"accepted": False, "reason": str(error)})))
            return
        self.status.publish(String(data=json.dumps({"accepted": True, "swing_side": side})))

    def build_path(self, side, components):
        now = self.get_clock().now()
        contact = self.contact
        if not (
            contact is not None
            and contact.estimate_valid
            and contact.synchronized_inputs
            and contact.support_mode == ContactState.SUPPORT_DOUBLE
            and contact.left_contact
            and contact.right_contact
            and time.monotonic() - self.contact_received_at <= MAX_INPUT_AGE_SEC
            and self.recent(contact.header.stamp, now)
        ):
            raise ValueError("Fresh, qualified double support is required")

        ankle = self.tf_buffer.lookup_transform(FRAME, f"{side}_ankle_roll_link", Time())
        if not self.recent(ankle.header.stamp, now):
            raise ValueError("The swing ankle transform is stale")
        position = ankle.transform.translation
        orientation = ankle.transform.rotation
        if not all(math.isfinite(value) for value in (
            position.x, position.y, position.z,
            orientation.x, orientation.y, orientation.z, orientation.w,
        )):
            raise ValueError("The swing ankle transform must be finite")

        # Apply the planned yaw change around the footprint frame's vertical axis.
        displacement = tuple(value * SWING_DURATION_NS / 1_000_000_000 for value in components)
        path = Path()
        path.header.frame_id = FRAME
        path.header.stamp = now.to_msg()
        samples = swing_samples((position.x, position.y, position.z), displacement)
        for offset_ns, x, y, z, yaw_delta in samples:
            pose = PoseStamped()
            pose.header.frame_id = FRAME
            pose.header.stamp = (now + Duration(nanoseconds=offset_ns)).to_msg()
            pose.pose.position.x = x
            pose.pose.position.y = y
            pose.pose.position.z = z
            sin_half = math.sin(yaw_delta / 2.0)
            cos_half = math.cos(yaw_delta / 2.0)
            pose.pose.orientation.x = cos_half * orientation.x - sin_half * orientation.y
            pose.pose.orientation.y = cos_half * orientation.y + sin_half * orientation.x
            pose.pose.orientation.z = cos_half * orientation.z + sin_half * orientation.w
            pose.pose.orientation.w = cos_half * orientation.w - sin_half * orientation.z
            path.poses.append(pose)
        return path


def main():
    rclpy.init()
    node = None
    try:
        node = WalkingControllerNode()
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        if node is not None:
            node.destroy_node()
        rclpy.try_shutdown()
