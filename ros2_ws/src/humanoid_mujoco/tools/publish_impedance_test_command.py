#!/usr/bin/env python3

from __future__ import annotations

import argparse
import time

import rclpy

from humanoid_control_msgs.msg import (
    JointImpedanceCommand,
)

from rclpy.node import Node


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


def main() -> None:

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--joint",
        required=True,
        choices=JOINT_NAMES,
    )

    parser.add_argument(
        "--torque",
        required=True,
        type=float,
    )

    parser.add_argument(
        "--rate",
        type=float,
        default=20.0,
    )

    parser.add_argument(
        "--duration",
        type=float,
        default=10.0,
    )

    args = parser.parse_args()

    rclpy.init()

    node = Node(
        "impedance_test_command_publisher"
    )

    publisher = node.create_publisher(
        JointImpedanceCommand,
        (
            "/humanoid/mujoco/"
            "joint_impedance_command"
        ),
        10,
    )

    target_index = JOINT_NAMES.index(
        args.joint
    )

    count = len(JOINT_NAMES)

    message = JointImpedanceCommand()

    message.sequence = 1

    message.joint_names = list(
        JOINT_NAMES
    )

    message.desired_position = [
        0.0
    ] * count

    message.desired_velocity = [
        0.0
    ] * count

    message.feedforward_torque = [
        0.0
    ] * count

    message.kp = [
        0.0
    ] * count

    message.kd = [
        0.0
    ] * count

    message.enabled = [
        False
    ] * count

    message.feedforward_torque[
        target_index
    ] = float(args.torque)

    message.enabled[
        target_index
    ] = True

    print(
        "DRY-RUN IMPEDANCE TEST"
    )

    print(
        f"joint: {args.joint}"
    )

    print(
        f"requested torque: "
        f"{args.torque} Nm"
    )

    print(
        f"rate: {args.rate} Hz"
    )

    print(
        f"duration: {args.duration} s"
    )

    period = 1.0 / args.rate

    end_time = (
        time.monotonic()
        + args.duration
    )

    try:

        while (
            rclpy.ok()
            and time.monotonic()
            < end_time
        ):

            message.sequence += 1

            publisher.publish(
                message
            )

            rclpy.spin_once(
                node,
                timeout_sec=0.0,
            )

            time.sleep(period)

    finally:

        node.destroy_node()

        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
