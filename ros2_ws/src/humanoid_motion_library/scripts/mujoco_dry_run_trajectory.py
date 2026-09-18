#!/usr/bin/env python3

import math
import time

import rclpy

from rclpy.action import ActionClient
from rclpy.node import Node

from control_msgs.action import FollowJointTrajectory
from sensor_msgs.msg import JointState
from trajectory_msgs.msg import JointTrajectoryPoint


COMMAND_JOINTS = [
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


PUBLIC_ACTION = (
    "/humanoid/control/"
    "follow_joint_trajectory"
)

TEST_JOINT = "left_elbow_joint"

DELTA_RAD = 0.010

MOVE_DURATION_SEC = 2.0

RETURN_DURATION_SEC = 4.0


class DryRunNode(Node):

    def __init__(self):

        super().__init__(
            "mujoco_dry_run_trajectory"
        )

        self.latest_joint_state = None

        self.create_subscription(
            JointState,
            "/joint_states",
            self.joint_state_cb,
            10,
        )

        self.client = ActionClient(
            self,
            FollowJointTrajectory,
            PUBLIC_ACTION,
        )

    def joint_state_cb(
        self,
        msg,
    ):

        self.latest_joint_state = msg

    def wait_for_joint_state(
        self,
        timeout_sec=5.0,
    ):

        deadline = (
            time.monotonic()
            + timeout_sec
        )

        while (
            rclpy.ok()
            and
            time.monotonic() < deadline
        ):

            rclpy.spin_once(
                self,
                timeout_sec=0.05,
            )

            if (
                self.latest_joint_state
                is not None
            ):

                return (
                    self.latest_joint_state
                )

        return None


def position_map(msg):

    return dict(
        zip(
            msg.name,
            msg.position,
        )
    )


def sec_to_duration(value):

    sec = int(value)

    nanosec = int(
        round(
            (
                value
                - sec
            )
            * 1e9
        )
    )

    from builtin_interfaces.msg import Duration

    return Duration(
        sec=sec,
        nanosec=nanosec,
    )


def main():

    rclpy.init()

    node = DryRunNode()

    print()
    print(
        "============================================================"
    )
    print(
        " 09-07.07.06 — MUJOCO DRY-RUN TRAJECTORY"
    )
    print(
        "============================================================"
    )

    print()
    print(
        "===== 01. CAPTURE CURRENT STATE ====="
    )

    msg = node.wait_for_joint_state()

    if msg is None:

        print(
            "FAIL: no /joint_states received"
        )

        node.destroy_node()
        rclpy.shutdown()
        return

    current = position_map(msg)

    missing = [
        name
        for name in COMMAND_JOINTS
        if name not in current
    ]

    nonfinite = [
        name
        for name in COMMAND_JOINTS
        if (
            name in current
            and not math.isfinite(
                current[name]
            )
        )
    ]

    print(
        "missing =",
        missing,
    )

    print(
        "nonfinite =",
        nonfinite,
    )

    if missing or nonfinite:

        print(
            "FAIL: current command-joint "
            "state invalid"
        )

        node.destroy_node()
        rclpy.shutdown()
        return

    start_positions = [
        current[name]
        for name in COMMAND_JOINTS
    ]

    target_positions = list(
        start_positions
    )

    test_index = (
        COMMAND_JOINTS.index(
            TEST_JOINT
        )
    )

    start_value = (
        start_positions[
            test_index
        ]
    )

    target_value = (
        start_value
        + DELTA_RAD
    )

    target_positions[
        test_index
    ] = target_value

    print(
        "test_joint =",
        TEST_JOINT,
    )

    print(
        "start_rad =",
        start_value,
    )

    print(
        "target_rad =",
        target_value,
    )

    print(
        "delta_rad =",
        DELTA_RAD,
    )

    print()
    print(
        "===== 02. WAIT FOR PUBLIC ACTION ====="
    )

    if not node.client.wait_for_server(
        timeout_sec=5.0
    ):

        print(
            "FAIL: public trajectory "
            "action unavailable"
        )

        node.destroy_node()
        rclpy.shutdown()
        return

    print(
        "PASS: public action available"
    )

    goal = FollowJointTrajectory.Goal()

    goal.trajectory.joint_names = list(
        COMMAND_JOINTS
    )

    point1 = JointTrajectoryPoint()

    point1.positions = (
        target_positions
    )

    point1.velocities = [
        0.0
    ] * len(
        COMMAND_JOINTS
    )

    point1.time_from_start = (
        sec_to_duration(
            MOVE_DURATION_SEC
        )
    )

    point2 = JointTrajectoryPoint()

    point2.positions = (
        start_positions
    )

    point2.velocities = [
        0.0
    ] * len(
        COMMAND_JOINTS
    )

    point2.time_from_start = (
        sec_to_duration(
            RETURN_DURATION_SEC
        )
    )

    goal.trajectory.points = [
        point1,
        point2,
    ]

    print()
    print(
        "===== 03. SEND DRY-RUN GOAL ====="
    )

    send_future = (
        node.client.send_goal_async(
            goal
        )
    )

    rclpy.spin_until_future_complete(
        node,
        send_future,
        timeout_sec=5.0,
    )

    if not send_future.done():

        print(
            "FAIL: goal request timed out"
        )

        node.destroy_node()
        rclpy.shutdown()
        return

    goal_handle = (
        send_future.result()
    )

    if (
        goal_handle is None
        or
        not goal_handle.accepted
    ):

        print(
            "FAIL: dry-run goal rejected"
        )

        node.destroy_node()
        rclpy.shutdown()
        return

    print(
        "PASS: dry-run goal accepted"
    )

    print()
    print(
        "===== 04. WAIT FOR RESULT ====="
    )

    result_future = (
        goal_handle.get_result_async()
    )

    rclpy.spin_until_future_complete(
        node,
        result_future,
        timeout_sec=10.0,
    )

    if not result_future.done():

        print(
            "FAIL: trajectory result timeout"
        )

        node.destroy_node()
        rclpy.shutdown()
        return

    wrapped = (
        result_future.result()
    )

    result = wrapped.result

    print(
        "status =",
        wrapped.status,
    )

    print(
        "error_code =",
        result.error_code,
    )

    print(
        "error_string =",
        result.error_string,
    )

    if result.error_code != 0:

        print(
            "FAIL: trajectory execution failed"
        )

        node.destroy_node()
        rclpy.shutdown()
        return

    print(
        "PASS: trajectory completed"
    )

    print()
    print(
        "===== 05. FINAL POSITION CHECK ====="
    )

    final_msg = node.wait_for_joint_state(
        timeout_sec=3.0
    )

    if final_msg is None:

        print(
            "FAIL: no final joint state"
        )

        node.destroy_node()
        rclpy.shutdown()
        return

    final_map = position_map(
        final_msg
    )

    final_value = (
        final_map[
            TEST_JOINT
        ]
    )

    return_error = abs(
        final_value
        - start_value
    )

    print(
        "final_rad =",
        final_value,
    )

    print(
        "return_error_rad =",
        return_error,
    )

    if return_error <= 0.020:

        print(
            "PASS: joint returned "
            "within 0.020 rad"
        )

    else:

        print(
            "FAIL: return error "
            "exceeds 0.020 rad"
        )

    print()
    print(
        "============================================================"
    )
    print(
        " DRY-RUN TRAJECTORY TEST COMPLETE"
    )
    print(
        "============================================================"
    )

    node.destroy_node()

    rclpy.shutdown()


if __name__ == "__main__":
    main()
