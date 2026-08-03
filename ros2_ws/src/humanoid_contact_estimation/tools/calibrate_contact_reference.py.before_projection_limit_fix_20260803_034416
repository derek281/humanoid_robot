from __future__ import annotations

import argparse
from pathlib import Path
import statistics
import time

import numpy as np
import rclpy
from humanoid_control_msgs.msg import HumanoidState
from humanoid_contact_estimation.contact_state_builder_node import UrdfKinematics
from rclpy.node import Node
from rclpy.qos import DurabilityPolicy, HistoryPolicy, QoSProfile, ReliabilityPolicy


class Calibrator(Node):
    def __init__(self, topic: str, model: UrdfKinematics, required_samples: int) -> None:
        super().__init__("contact_reference_calibrator")
        self.model = model
        self.required_samples = required_samples
        self.samples: list[float] = []
        self.left_right_differences: list[float] = []
        qos = QoSProfile(
            history=HistoryPolicy.KEEP_LAST,
            depth=10,
            reliability=ReliabilityPolicy.BEST_EFFORT,
            durability=DurabilityPolicy.VOLATILE,
        )
        self.subscription = self.create_subscription(HumanoidState, topic, self._callback, qos)

    def _callback(self, message: HumanoidState) -> None:
        if not (message.joint_state_valid and message.imu_valid and message.synchronized):
            return
        positions = np.asarray(message.position, dtype=float)
        velocities = np.asarray(message.velocity, dtype=float)
        if positions.size != 25 or velocities.size != 25:
            return
        if not np.all(np.isfinite(positions)) or not np.all(np.isfinite(velocities)):
            return
        gyro = np.array(
            [
                message.pelvis_angular_velocity.x,
                message.pelvis_angular_velocity.y,
                message.pelvis_angular_velocity.z,
            ],
            dtype=float,
        )
        accel = np.array(
            [
                message.pelvis_linear_acceleration.x,
                message.pelvis_linear_acceleration.y,
                message.pelvis_linear_acceleration.z,
            ],
            dtype=float,
        )
        if not np.all(np.isfinite(gyro)) or not np.all(np.isfinite(accel)):
            return
        if float(np.max(np.abs(velocities[:12]))) > 0.05:
            return
        if float(np.linalg.norm(gyro)) > 0.10:
            return
        norm = float(np.linalg.norm(accel))
        if norm < 4.0:
            return
        up = accel / norm
        q = dict(zip(message.joint_names, positions.tolist()))
        left, right = self.model.sole_transforms(q)
        left_z = float(up @ left[:3, 3])
        right_z = float(up @ right[:3, 3])
        self.samples.append(max(left_z, right_z))
        self.left_right_differences.append(abs(left_z - right_z))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--workspace", required=True)
    parser.add_argument("--topic", default="/humanoid/state/synchronized")
    parser.add_argument("--samples", type=int, default=100)
    parser.add_argument("--timeout", type=float, default=20.0)
    parser.add_argument("--output", default="/tmp/contact_state_builder_mujoco.yaml")
    parser.add_argument(
        "--maximum-foot-projection-difference-m",
        type=float,
        default=0.010,
        help=(
            "Maximum accepted left/right temporary foot-reference "
            "projection difference. The conservative default remains "
            "0.010 m; larger values require an explicit test command."
        ),
    )
    args = parser.parse_args()

    workspace = Path(args.workspace).expanduser().resolve()
    urdf = workspace / "generated/asimov_contact.urdf"
    base_config = workspace / "src/humanoid_contact_estimation/config/contact_state_builder.yaml"
    model = UrdfKinematics(
        urdf.read_text(encoding="utf-8"),
        "pelvis_link",
        "left_ankle_roll_link",
        "right_ankle_roll_link",
    )

    rclpy.init(args=None)
    node = Calibrator(args.topic, model, args.samples)
    deadline = time.monotonic() + args.timeout
    try:
        while len(node.samples) < args.samples and time.monotonic() < deadline:
            rclpy.spin_once(node, timeout_sec=0.1)
    finally:
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()

    if len(node.samples) < args.samples:
        print(
            f"FAIL: collected {len(node.samples)}/{args.samples} stable synchronized samples"
        )
        return 1

    offset = float(statistics.median(node.samples))
    maximum_difference = max(node.left_right_differences)
    maximum_allowed_difference = float(
        args.maximum_foot_projection_difference_m
    )

    if (
        not np.isfinite(maximum_allowed_difference)
        or maximum_allowed_difference <= 0.0
    ):
        print(
            "FAIL: maximum foot-projection difference must be "
            "finite and greater than zero"
        )
        return 1

    if maximum_difference > maximum_allowed_difference:
        print(
            "FAIL: nominal left/right foot projection differs by "
            f"{maximum_difference:.6f} m; accepted limit is "
            f"{maximum_allowed_difference:.6f} m"
        )
        return 1

    if maximum_difference > 0.010:
        print(
            "WARNING: temporary ankle-link references are asymmetric by "
            f"{maximum_difference:.6f} m; this override is valid only for "
            "MuJoCo runtime integration and does not constitute production "
            "sole-plane calibration"
        )

    text = base_config.read_text(encoding="utf-8")
    text = text.replace(
        "    bootstrap_reference_enabled: false",
        "    bootstrap_reference_enabled: true",
        1,
    )
    old_prefix = "    bootstrap_support_plane_offset_m:"
    lines = []
    replaced = False
    for line in text.splitlines():
        if line.startswith(old_prefix):
            lines.append(f"{old_prefix} {offset:.12f}")
            replaced = True
        else:
            lines.append(line)
    if not replaced:
        raise RuntimeError("bootstrap_support_plane_offset_m not found in YAML")

    output = Path(args.output).expanduser().resolve()
    output.write_text("\n".join(lines) + "\n", encoding="utf-8")

    print(f"PASS: collected {len(node.samples)} stable synchronized samples")
    print(f"PASS: maximum left/right projection difference={maximum_difference:.6f} m")
    print(f"CALIBRATED_SUPPORT_PLANE_OFFSET_M={offset:.12f}")
    print(f"PASS: wrote MuJoCo test configuration: {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
