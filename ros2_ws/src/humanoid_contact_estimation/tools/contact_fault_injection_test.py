from __future__ import annotations

import argparse
import os
from pathlib import Path
import signal
import subprocess
import time

import rclpy
from humanoid_control_msgs.msg import ContactState, HumanoidState
from rclpy.node import Node
from rclpy.qos import DurabilityPolicy, HistoryPolicy, QoSProfile, ReliabilityPolicy
from std_srvs.srv import Trigger


JOINT_NAMES = [
    "left_hip_pitch_joint", "left_hip_roll_joint", "left_hip_yaw_joint",
    "left_knee_joint", "left_ankle_pitch_joint", "left_ankle_roll_joint",
    "right_hip_pitch_joint", "right_hip_roll_joint", "right_hip_yaw_joint",
    "right_knee_joint", "right_ankle_pitch_joint", "right_ankle_roll_joint",
    "waist_yaw_joint", "neck_yaw_joint", "neck_pitch_joint",
    "right_shoulder_pitch_joint", "right_shoulder_roll_joint",
    "right_shoulder_yaw_joint", "right_elbow_joint", "right_wrist_yaw_joint",
    "left_shoulder_pitch_joint", "left_shoulder_roll_joint",
    "left_shoulder_yaw_joint", "left_elbow_joint", "left_wrist_yaw_joint",
]


class Driver(Node):
    def __init__(self, input_topic: str, output_topic: str) -> None:
        super().__init__("contact_fault_injection_driver")
        best_effort = QoSProfile(
            history=HistoryPolicy.KEEP_LAST,
            depth=10,
            reliability=ReliabilityPolicy.BEST_EFFORT,
            durability=DurabilityPolicy.VOLATILE,
        )
        reliable = QoSProfile(
            history=HistoryPolicy.KEEP_LAST,
            depth=50,
            reliability=ReliabilityPolicy.RELIABLE,
            durability=DurabilityPolicy.VOLATILE,
        )
        self.publisher = self.create_publisher(HumanoidState, input_topic, best_effort)
        self.create_subscription(ContactState, output_topic, self._on_output, reliable)
        self.reset_client = self.create_client(Trigger, "/contact_state_builder_node/reset")
        self.latest: ContactState | None = None
        self.outputs: list[ContactState] = []
        self.sequence = 0

    def _on_output(self, message: ContactState) -> None:
        self.latest = message
        self.outputs.append(message)

    def valid_message(self, stamp_ns: int | None = None) -> HumanoidState:
        message = HumanoidState()
        if stamp_ns is None:
            stamp_ns = self.get_clock().now().nanoseconds
        message.header.stamp.sec = stamp_ns // 1_000_000_000
        message.header.stamp.nanosec = stamp_ns % 1_000_000_000
        message.header.frame_id = "pelvis_link"
        self.sequence += 1
        message.sequence = self.sequence
        message.joint_stamp = message.header.stamp
        message.imu_stamp = message.header.stamp
        message.joint_age_sec = 0.0
        message.imu_age_sec = 0.0
        message.source_skew_sec = 0.0
        message.joint_names = JOINT_NAMES
        message.position = [0.0] * 25
        message.velocity = [0.0] * 25
        message.effort = [float("nan")] * 25
        message.effort_valid = False
        message.pelvis_orientation.w = 1.0
        message.pelvis_linear_acceleration.z = 9.81
        message.joint_state_valid = True
        message.imu_valid = True
        message.synchronized = True
        return message

    def publish_and_wait(self, message: HumanoidState, timeout: float = 1.0) -> ContactState:
        old_count = len(self.outputs)
        for _ in range(3):
            self.publisher.publish(message)
            rclpy.spin_once(self, timeout_sec=0.02)
            if len(self.outputs) > old_count:
                return self.outputs[-1]
            time.sleep(0.01)
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            rclpy.spin_once(self, timeout_sec=0.05)
            if len(self.outputs) > old_count:
                return self.outputs[-1]
        raise RuntimeError("No ContactState output after injected message")


def stop_group(process: subprocess.Popen, stream) -> None:
    try:
        if process.poll() is None:
            os.killpg(process.pid, signal.SIGINT)
            process.wait(timeout=8)
    finally:
        stream.close()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--workspace", required=True)
    args = parser.parse_args()
    workspace = Path(args.workspace).expanduser().resolve()
    config = workspace / "src/humanoid_contact_estimation/config/contact_state_builder.yaml"
    input_topic = "/test/contact/fault_input"
    output_topic = "/test/contact/fault_output"
    log_path = Path("/tmp/contact_fault_injection.log")

    command = [
        "ros2", "run", "humanoid_contact_estimation", "contact_state_builder_node",
        "--ros-args", "--params-file", str(config),
        "-p", f"input_topic:={input_topic}",
        "-p", f"output_topic:={output_topic}",
        "-p", "maximum_source_age_sec:=0.1",
        "-p", "future_stamp_tolerance_sec:=0.005",
        "-p", "maximum_input_gap_sec:=0.05",
        "-p", "callback_timeout_sec:=0.2",
    ]
    stream = log_path.open("w", encoding="utf-8")
    process = subprocess.Popen(
        command,
        cwd=workspace,
        stdout=stream,
        stderr=subprocess.STDOUT,
        start_new_session=True,
        text=True,
    )

    rclpy.init(args=None)
    driver = Driver(input_topic, output_topic)
    failures: list[str] = []

    def check(name: str, message: HumanoidState, expected_status: str) -> None:
        output = driver.publish_and_wait(message)
        ok = (
            output.status_message == expected_status
            and not output.estimate_valid
            and output.support_mode == ContactState.SUPPORT_UNKNOWN
        )
        print(
            f"{'PASS' if ok else 'FAIL'}: {name}: "
            (
                f"status={output.status_message}, "
                f"support={output.support_mode}, "
                f"valid={output.estimate_valid}"
            )
        )
        if not ok:
            failures.append(name)

    try:
        deadline = time.monotonic() + 8.0
        while time.monotonic() < deadline:
            rclpy.spin_once(driver, timeout_sec=0.05)
            if driver.count_subscribers(input_topic) > 0:
                break
        else:
            raise RuntimeError("Fault-test estimator did not subscribe")

        now = driver.get_clock().now().nanoseconds

        invalid_joint_flag = driver.valid_message(now)
        invalid_joint_flag.joint_state_valid = False
        check("joint validity flag", invalid_joint_flag, "JOINT_STATE_INVALID")

        invalid_imu_flag = driver.valid_message(driver.get_clock().now().nanoseconds)
        invalid_imu_flag.imu_valid = False
        check("IMU validity flag", invalid_imu_flag, "IMU_STATE_INVALID")

        unsynchronized = driver.valid_message(driver.get_clock().now().nanoseconds)
        unsynchronized.synchronized = False
        check("synchronization flag", unsynchronized, "INPUT_UNSYNCHRONIZED")

        nonfinite_joint = driver.valid_message(driver.get_clock().now().nanoseconds)
        values = list(nonfinite_joint.position)
        values[3] = float("nan")
        nonfinite_joint.position = values
        check("nonfinite joint", nonfinite_joint, "NONFINITE_JOINT_STATE")

        nonfinite_orientation = driver.valid_message(driver.get_clock().now().nanoseconds)
        nonfinite_orientation.pelvis_orientation.x = float("nan")
        check("nonfinite orientation", nonfinite_orientation, "NONFINITE_IMU_ORIENTATION")

        future = driver.valid_message(driver.get_clock().now().nanoseconds + 100_000_000)
        check("future timestamp", future, "SOURCE_TIME_IN_FUTURE")

        stale = driver.valid_message(driver.get_clock().now().nanoseconds - 500_000_000)
        check("stale timestamp", stale, "INPUT_STALE")

        first = driver.valid_message(driver.get_clock().now().nanoseconds)
        driver.publish_and_wait(first)
        backward = driver.valid_message(
            int(first.header.stamp.sec) * 1_000_000_000
            + int(first.header.stamp.nanosec)
            - 1_000_000
        )
        check("backward timestamp", backward, "TIME_MOVED_BACKWARD")

        gap_base = driver.valid_message(driver.get_clock().now().nanoseconds)
        driver.publish_and_wait(gap_base)
        gap_stamp = (
            int(gap_base.header.stamp.sec) * 1_000_000_000
            + int(gap_base.header.stamp.nanosec)
            + 70_000_000
        )
        # Let wall/ROS time advance beyond the synthetic source gap so the
        # sample is a gap, not a future timestamp.
        time.sleep(0.08)
        gap = driver.valid_message(gap_stamp)
        check("source time gap", gap, "SOURCE_TIME_GAP")

        valid = driver.valid_message(driver.get_clock().now().nanoseconds)
        driver.publish_and_wait(valid)
        deadline = time.monotonic() + 1.0
        watchdog_output = None
        while time.monotonic() < deadline:
            rclpy.spin_once(driver, timeout_sec=0.05)
            if driver.latest is not None and driver.latest.status_message == "INPUT_UNAVAILABLE":
                watchdog_output = driver.latest
                break
        if watchdog_output is None:
            print("FAIL: publisher silence did not produce INPUT_UNAVAILABLE")
            failures.append("publisher silence")
        else:
            print("PASS: publisher silence produced INPUT_UNAVAILABLE")

        if not driver.reset_client.wait_for_service(timeout_sec=3.0):
            print("FAIL: reset service unavailable")
            failures.append("reset service unavailable")
        else:
            future_result = driver.reset_client.call_async(Trigger.Request())
            deadline = time.monotonic() + 3.0
            while not future_result.done() and time.monotonic() < deadline:
                rclpy.spin_once(driver, timeout_sec=0.05)
            if not future_result.done() or not future_result.result().success:
                print("FAIL: reset service failed")
                failures.append("reset service failed")
            else:
                print("PASS: reset service succeeded")
                deadline = time.monotonic() + 1.0
                while time.monotonic() < deadline:
                    rclpy.spin_once(driver, timeout_sec=0.05)
                    if (
                        driver.latest is not None
                        and driver.latest.status_message == "RESET_COMPLETE_WAITING_FOR_INPUT"
                    ):
                        break
                else:
                    print("FAIL: reset output status not observed")
                    failures.append("reset output status")

        if failures:
            print("LAYER 03-04.30 RESULT: FAIL")
            for failure in failures:
                print(f"FAILED CASE: {failure}")
            return 1

        print("PASS: all mandatory faults failed closed")
        print("PASS: watchdog and reset behavior are deterministic")
        print("LAYER 03-04.30 RESULT: PASS")
        return 0
    finally:
        driver.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()
        stop_group(process, stream)
        print(f"Fault-test node log: {log_path}")


if __name__ == "__main__":
    raise SystemExit(main())
