from __future__ import annotations

import argparse
from dataclasses import dataclass
import os
from pathlib import Path
import signal
import subprocess
import time

import numpy as np
import rclpy
from humanoid_control_msgs.msg import ContactState, HumanoidState
from humanoid_contact_estimation.contact_state_builder_node import UrdfKinematics
from rclpy.node import Node
from rclpy.qos import DurabilityPolicy, HistoryPolicy, QoSProfile, ReliabilityPolicy


JOINT_NAMES = [
    "left_hip_pitch_joint",
    "left_hip_roll_joint",
    "left_hip_yaw_joint",
    "left_knee_joint",
    "left_ankle_pitch_joint",
    "left_ankle_roll_joint",
    "right_hip_pitch_joint",
    "right_hip_roll_joint",
    "right_hip_yaw_joint",
    "right_knee_joint",
    "right_ankle_pitch_joint",
    "right_ankle_roll_joint",
    "waist_yaw_joint",
    "neck_yaw_joint",
    "neck_pitch_joint",
    "right_shoulder_pitch_joint",
    "right_shoulder_roll_joint",
    "right_shoulder_yaw_joint",
    "right_elbow_joint",
    "right_wrist_yaw_joint",
    "left_shoulder_pitch_joint",
    "left_shoulder_roll_joint",
    "left_shoulder_yaw_joint",
    "left_elbow_joint",
    "left_wrist_yaw_joint",
]


@dataclass
class StageResult:
    name: str
    expected: int
    observed: int | None
    status: str


class Driver(Node):
    def __init__(self, input_topic: str, output_topic: str) -> None:
        super().__init__("contact_synthetic_test_driver")
        input_qos = QoSProfile(
            history=HistoryPolicy.KEEP_LAST,
            depth=10,
            reliability=ReliabilityPolicy.BEST_EFFORT,
            durability=DurabilityPolicy.VOLATILE,
        )
        output_qos = QoSProfile(
            history=HistoryPolicy.KEEP_LAST,
            depth=20,
            reliability=ReliabilityPolicy.RELIABLE,
            durability=DurabilityPolicy.VOLATILE,
        )
        self.publisher = self.create_publisher(HumanoidState, input_topic, input_qos)
        self.subscription = self.create_subscription(
            ContactState,
            output_topic,
            self._on_output,
            output_qos,
        )
        self.latest: ContactState | None = None
        self.received: list[ContactState] = []
        self.sequence = 0

    def _on_output(self, message: ContactState) -> None:
        self.latest = message
        self.received.append(message)

    def make_message(
        self,
        q: dict[str, float],
        acceleration: tuple[float, float, float],
    ) -> HumanoidState:
        message = HumanoidState()
        stamp = self.get_clock().now().to_msg()
        message.header.stamp = stamp
        message.header.frame_id = "pelvis_link"
        self.sequence += 1
        message.sequence = self.sequence
        message.joint_stamp = stamp
        message.imu_stamp = stamp
        message.joint_age_sec = 0.0
        message.imu_age_sec = 0.0
        message.source_skew_sec = 0.0
        message.joint_names = JOINT_NAMES
        message.position = [float(q.get(name, 0.0)) for name in JOINT_NAMES]
        message.velocity = [0.0] * len(JOINT_NAMES)
        message.effort = [float("nan")] * len(JOINT_NAMES)
        message.effort_valid = False
        message.pelvis_orientation.x = 0.0
        message.pelvis_orientation.y = 0.0
        message.pelvis_orientation.z = 0.0
        message.pelvis_orientation.w = 1.0
        message.pelvis_angular_velocity.x = 0.0
        message.pelvis_angular_velocity.y = 0.0
        message.pelvis_angular_velocity.z = 0.0
        message.pelvis_linear_acceleration.x = acceleration[0]
        message.pelvis_linear_acceleration.y = acceleration[1]
        message.pelvis_linear_acceleration.z = acceleration[2]
        message.joint_state_valid = True
        message.imu_valid = True
        message.synchronized = True
        return message

    def publish_for(
        self,
        q: dict[str, float],
        acceleration: tuple[float, float, float],
        duration_sec: float,
        hz: float = 100.0,
    ) -> None:
        period = 1.0 / hz
        deadline = time.monotonic() + duration_sec
        while time.monotonic() < deadline:
            self.publisher.publish(self.make_message(q, acceleration))
            rclpy.spin_once(self, timeout_sec=min(0.003, period / 2.0))
            remaining = period - 0.003
            if remaining > 0:
                time.sleep(remaining)
        for _ in range(8):
            rclpy.spin_once(self, timeout_sec=0.01)


def find_lift_pose(
    model: UrdfKinematics,
    side: str,
    plane: float,
) -> tuple[dict[str, float], float]:
    best_pose: dict[str, float] = {}
    best_height = -1e9
    hip = f"{side}_hip_pitch_joint"
    knee = f"{side}_knee_joint"
    ankle = f"{side}_ankle_pitch_joint"
    values = np.linspace(-1.3, 1.3, 27)

    for hip_value in values:
        for knee_value in values:
            q = {name: 0.0 for name in JOINT_NAMES}
            q.update(
                {
                    hip: float(hip_value),
                    knee: float(knee_value),
                }
            )
            # COMPLETE_25_JOINT_LIFT_POSE
            complete_q = {
                name: 0.0
                for name in JOINT_NAMES
            }
            complete_q.update(q)
            q = complete_q
            left, right = model.sole_transforms(q)
            transform = left if side == "left" else right
            height = float(transform[2, 3] - plane)
            if height > best_height:
                best_height = height
                best_pose = q.copy()

    if best_height < 0.025:
        for hip_value in values[::2]:
            for knee_value in values[::2]:
                for ankle_value in values[::3]:
                    q = {name: 0.0 for name in JOINT_NAMES}
                    q.update(
                        {
                            hip: float(hip_value),
                            knee: float(knee_value),
                            ankle: float(ankle_value),
                        }
                    )
                    # COMPLETE_25_JOINT_LIFT_POSE
                    complete_q = {
                        name: 0.0
                        for name in JOINT_NAMES
                    }
                    complete_q.update(q)
                    q = complete_q
                    left, right = model.sole_transforms(q)
                    transform = left if side == "left" else right
                    height = float(transform[2, 3] - plane)
                    if height > best_height:
                        best_height = height
                        best_pose = q.copy()

    if best_height < 0.025:
        raise RuntimeError(
            f"Could not find a {side} lift pose above 0.025 m; best={best_height:.6f} m"
        )
    return best_pose, best_height


def stage(
    driver: Driver,
    name: str,
    q: dict[str, float],
    acceleration: tuple[float, float, float],
    duration: float,
    expected_mode: int,
) -> StageResult:
    driver.publish_for(q, acceleration, duration)
    observed = None if driver.latest is None else int(driver.latest.support_mode)
    status = "NO_OUTPUT" if driver.latest is None else str(driver.latest.status_message)
    result = StageResult(name, expected_mode, observed, status)
    verdict = "PASS" if observed == expected_mode else "FAIL"
    print(
        f"{verdict}: {name}: expected={expected_mode}, observed={observed}, status={status}"
    )
    return result


def stop_process_group(process: subprocess.Popen, log_stream) -> None:
    try:
        if process.poll() is None:
            os.killpg(process.pid, signal.SIGINT)
            process.wait(timeout=8.0)
    except subprocess.TimeoutExpired:
        os.killpg(process.pid, signal.SIGTERM)
        process.wait(timeout=3.0)
    finally:
        log_stream.close()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--workspace", required=True)
    args = parser.parse_args()

    workspace = Path(args.workspace).expanduser().resolve()
    config = workspace / "src/humanoid_contact_estimation/config/contact_state_builder.yaml"
    urdf = workspace / "generated/asimov_contact.urdf"
    log_path = Path("/tmp/contact_synthetic_transition.log")

    xml_text = urdf.read_text(encoding="utf-8")
    model = UrdfKinematics(
        xml_text,
        "pelvis_link",
        "left_ankle_roll_link",
        "right_ankle_roll_link",
    )
    # The production FK contract requires every movable model joint to be
    # explicitly present.  A missing joint must never be silently treated as
    # zero, even in a test.
    zero: dict[str, float] = {name: 0.0 for name in JOINT_NAMES}
    # COMPLETE_25_JOINT_ZERO_POSE
    zero = {
        name: 0.0
        for name in JOINT_NAMES
    }
    left_zero, right_zero = model.sole_transforms(zero)
    plane = max(float(left_zero[2, 3]), float(right_zero[2, 3]))
    left_lift, left_height = find_lift_pose(model, "left", plane)
    right_lift, right_height = find_lift_pose(model, "right", plane)

    print(f"Synthetic support plane: {plane:.9f} m")
    print(f"Left lift height: {left_height:.6f} m, pose={left_lift}")
    print(f"Right lift height: {right_height:.6f} m, pose={right_lift}")

    input_topic = "/test/contact/input"
    output_topic = "/test/contact/output"
    command = [
        "ros2",
        "run",
        "humanoid_contact_estimation",
        "contact_state_builder_node",
        "--ros-args",
        "--params-file",
        str(config),
        "-p",
        f"input_topic:={input_topic}",
        "-p",
        f"output_topic:={output_topic}",
        "-p",
        "bootstrap_reference_enabled:=true",
        "-p",
        f"bootstrap_support_plane_offset_m:={plane:.12f}",
        "-p",
        "maximum_source_age_sec:=0.5",
        "-p",
        "callback_timeout_sec:=0.6",
    ]

    log_stream = log_path.open("w", encoding="utf-8")
    process = subprocess.Popen(
        command,
        cwd=workspace,
        stdout=log_stream,
        stderr=subprocess.STDOUT,
        start_new_session=True,
        text=True,
    )

    rclpy.init(args=None)
    driver = Driver(input_topic, output_topic)
    results: list[StageResult] = []

    try:
        deadline = time.monotonic() + 8.0
        while time.monotonic() < deadline:
            rclpy.spin_once(driver, timeout_sec=0.05)
            if driver.count_subscribers(input_topic) > 0:
                break
        else:
            raise RuntimeError("Contact estimator did not subscribe to synthetic input")

        normal = (0.0, 0.0, 9.81)
        free_fall = (0.0, 0.0, 0.0)

        results.append(
            stage(
                driver,
                "double support",
                zero,
                normal,
                0.45,
                ContactState.SUPPORT_DOUBLE,
            )
        )
        results.append(
            stage(
                driver,
                "right foot released",
                right_lift,
                normal,
                0.40,
                ContactState.SUPPORT_LEFT,
            )
        )
        results.append(
            stage(
                driver,
                "double support reacquired",
                zero,
                normal,
                0.45,
                ContactState.SUPPORT_DOUBLE,
            )
        )
        results.append(
            stage(
                driver,
                "left foot released",
                left_lift,
                normal,
                0.40,
                ContactState.SUPPORT_RIGHT,
            )
        )
        results.append(
            stage(
                driver,
                "double support reacquired again",
                zero,
                normal,
                0.45,
                ContactState.SUPPORT_DOUBLE,
            )
        )
        results.append(
            stage(
                driver,
                "free-fall override",
                zero,
                free_fall,
                0.18,
                ContactState.SUPPORT_FLIGHT,
            )
        )
        results.append(
            stage(
                driver,
                "post-free-fall reacquisition",
                zero,
                normal,
                0.45,
                ContactState.SUPPORT_DOUBLE,
            )
        )

        failed = [result for result in results if result.observed != result.expected]
        if failed:
            print("LAYER 03-04.28 RESULT: FAIL")
            for result in failed:
                print(result)
            return 1

        sequences = [int(message.sequence) for message in driver.received]
        if sequences != sorted(sequences) or len(set(sequences)) != len(sequences):
            print("FAIL: output sequence is not strictly increasing")
            return 1

        print("PASS: output sequence is strictly increasing")
        print("LAYER 03-04.28 RESULT: PASS")
        return 0
    finally:
        driver.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()
        stop_process_group(process, log_stream)
        print(f"Synthetic node log: {log_path}")


if __name__ == "__main__":
    raise SystemExit(main())
