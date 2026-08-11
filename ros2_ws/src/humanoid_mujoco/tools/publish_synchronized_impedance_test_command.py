#!/usr/bin/env python3
from __future__ import annotations

"""Layer 05-03.06 synchronized 23-joint dry-run command publisher.

This tool publishes a complete ASIMOV v1 JointImpedanceCommand vector
for validation of command ordering and per-joint rated torque limiting.

It does NOT publish:
  /humanoid/control/effort_candidate
  /safe_effort_controller/commands

No actuator path is enabled by this tool.
"""

import argparse
import time
from pathlib import Path

import rclpy
from ament_index_python.packages import (
    get_package_share_directory,
)
from humanoid_control_msgs.msg import (
    JointImpedanceCommand,
)
from rclpy.node import Node

from humanoid_mujoco.asimov_v1_actuator_envelope import (
    load_actuator_contract,
)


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

    "left_shoulder_pitch_joint",
    "left_shoulder_roll_joint",
    "left_shoulder_yaw_joint",
    "left_elbow_joint",
]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--profile",
        choices=(
            "overdrive",
            "subrated",
            "disabled",
        ),
        required=True,
    )

    parser.add_argument(
        "--rate",
        type=float,
        default=20.0,
    )

    parser.add_argument(
        "--duration",
        type=float,
        default=30.0,
    )

    parser.add_argument(
        "--topic",
        default=(
            "/humanoid/mujoco/"
            "joint_impedance_command"
        ),
    )

    return parser.parse_args()


class SynchronizedCommandPublisher(Node):

    def __init__(
        self,
        topic: str,
    ) -> None:

        super().__init__(
            "layer05_03_06_"
            "synchronized_command_publisher"
        )

        self.publisher = self.create_publisher(
            JointImpedanceCommand,
            topic,
            10,
        )


def main() -> None:

    args = parse_args()

    if args.rate <= 0.0:
        raise ValueError(
            "rate must be positive."
        )

    if args.duration <= 0.0:
        raise ValueError(
            "duration must be positive."
        )

    package_share = Path(
        get_package_share_directory(
            "humanoid_mujoco"
        )
    )

    contract_path = (
        package_share
        / "config"
        / "asimov_v1_actuator_dynamics_contract.yaml"
    )

    specs, policy = load_actuator_contract(
        contract_path,
        JOINT_NAMES,
    )

    if (
        policy.get("runtime_torque_limit")
        != "rated_only"
    ):
        raise RuntimeError(
            "Expected rated_only runtime policy."
        )

    peak_allowed = bool(
        policy.get(
            "peak_operation",
            {},
        ).get(
            "allowed",
            False,
        )
    )

    if peak_allowed:
        raise RuntimeError(
            "Peak operation must remain disabled."
        )

    rated = [
        float(spec.rated_torque_nm)
        for spec in specs
    ]

    if args.profile == "overdrive":

        scale = 1.25

        enabled = [
            True
            for _ in JOINT_NAMES
        ]

    elif args.profile == "subrated":

        scale = 0.50

        enabled = [
            True
            for _ in JOINT_NAMES
        ]

    else:

        scale = 1.25

        enabled = [
            False
            for _ in JOINT_NAMES
        ]

    signs = [
        1.0 if index % 2 == 0 else -1.0
        for index in range(
            len(JOINT_NAMES)
        )
    ]

    commanded_feedforward = [
        sign * scale * limit
        for sign, limit
        in zip(
            signs,
            rated,
        )
    ]

    if args.profile == "overdrive":

        expected_output = [
            sign * limit
            for sign, limit
            in zip(
                signs,
                rated,
            )
        ]

        expected_saturation_count = 23

        expected_enabled_count = 23

        expected_max_raw = max(
            abs(value)
            for value
            in commanded_feedforward
        )

        expected_max_limited = max(
            rated
        )

    elif args.profile == "subrated":

        expected_output = list(
            commanded_feedforward
        )

        expected_saturation_count = 0

        expected_enabled_count = 23

        expected_max_raw = max(
            abs(value)
            for value
            in commanded_feedforward
        )

        expected_max_limited = (
            expected_max_raw
        )

    else:

        expected_output = [
            0.0
            for _ in JOINT_NAMES
        ]

        expected_saturation_count = 0

        expected_enabled_count = 0

        expected_max_raw = 0.0
        expected_max_limited = 0.0

    print()
    print(
        "LAYER 05-03.06 SYNCHRONIZED "
        "DRY-RUN TEST"
    )

    print(
        "PROFILE:",
        args.profile,
    )

    print(
        "JOINT COUNT:",
        len(JOINT_NAMES),
    )

    print(
        "TORQUE POLICY:",
        "RATED_ONLY",
    )

    print(
        "PEAK OPERATION:",
        "DISABLED",
    )

    print()
    print(
        "EXPECTED OUTPUT VECTOR:"
    )

    for index, (
        joint,
        value,
    ) in enumerate(
        zip(
            JOINT_NAMES,
            expected_output,
        ),
        start=1,
    ):

        print(
            f"{index:2d} "
            f"{joint:32s} "
            f"{value:8.3f} Nm"
        )

    print()

    print(
        "EXPECTED ENABLED COUNT:",
        expected_enabled_count,
    )

    print(
        "EXPECTED SATURATION COUNT:",
        expected_saturation_count,
    )

    print(
        "EXPECTED MAX RAW:",
        f"{expected_max_raw:.3f} Nm",
    )

    print(
        "EXPECTED MAX LIMITED:",
        f"{expected_max_limited:.3f} Nm",
    )

    rclpy.init()

    node = SynchronizedCommandPublisher(
        args.topic
    )

    period = (
        1.0
        / args.rate
    )

    deadline = (
        time.monotonic()
        + args.duration
    )

    sequence = 0

    try:

        while (
            rclpy.ok()
            and time.monotonic()
            < deadline
        ):

            message = (
                JointImpedanceCommand()
            )

            message.header.stamp = (
                node.get_clock()
                .now()
                .to_msg()
            )

            message.sequence = sequence

            message.joint_names = list(
                JOINT_NAMES
            )

            message.desired_position = [
                0.0
                for _ in JOINT_NAMES
            ]

            message.desired_velocity = [
                0.0
                for _ in JOINT_NAMES
            ]

            message.feedforward_torque = list(
                commanded_feedforward
            )

            message.kp = [
                0.0
                for _ in JOINT_NAMES
            ]

            message.kd = [
                0.0
                for _ in JOINT_NAMES
            ]

            message.enabled = list(
                enabled
            )

            node.publisher.publish(
                message
            )

            rclpy.spin_once(
                node,
                timeout_sec=0.0,
            )

            sequence += 1

            time.sleep(
                period
            )

    except KeyboardInterrupt:
        pass

    finally:

        node.destroy_node()

        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
