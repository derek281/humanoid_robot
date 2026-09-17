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


ACTION_NAME = (
    "/humanoid/control/"
    "follow_joint_trajectory"
)

TEST_JOINT = "left_elbow_joint"

TEST_DELTAS = [
    0.001,
    0.002,
    0.005,
    0.010,
    0.020,
]

MOVE_TIME_SEC = 2.0
RETURN_TIME_SEC = 2.0

# Encoder/movement threshold for this simulation test.
MOVEMENT_THRESHOLD_RAD = 0.0002

FINAL_TOLERANCE_RAD = 0.002


class Probe(Node):

    def __init__(self):

        super().__init__(
            "mujoco_low_speed_breakaway_probe"
        )

        self.latest = None

        self.create_subscription(
            JointState,
            "/joint_states",
            self.joint_cb,
            10,
        )

        self.client = ActionClient(
            self,
            FollowJointTrajectory,
            ACTION_NAME,
        )

    def joint_cb(self, msg):

        self.latest = msg

    def wait_joint_state(
        self,
        timeout_sec=5.0,
        after_wall_time=None,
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
                timeout_sec=0.02,
            )

            if self.latest is None:
                continue

            if after_wall_time is None:
                return self.latest

            return self.latest

        return None


def positions(msg):

    return dict(
        zip(
            msg.name,
            msg.position,
        )
    )


def duration(seconds):

    from builtin_interfaces.msg import Duration

    whole = int(seconds)

    ns = int(
        round(
            (
                seconds
                - whole
            )
            * 1e9
        )
    )

    return Duration(
        sec=whole,
        nanosec=ns,
    )


def validate_state(msg):

    p = positions(msg)

    missing = [
        j
        for j in COMMAND_JOINTS
        if j not in p
    ]

    nonfinite = [
        j
        for j in COMMAND_JOINTS
        if (
            j in p
            and not math.isfinite(
                p[j]
            )
        )
    ]

    return p, missing, nonfinite


def send_motion(
    node,
    start_positions,
    target_positions,
):

    goal = FollowJointTrajectory.Goal()

    goal.trajectory.joint_names = list(
        COMMAND_JOINTS
    )

    p1 = JointTrajectoryPoint()

    p1.positions = list(
        target_positions
    )

    p1.velocities = [
        0.0
    ] * len(COMMAND_JOINTS)

    p1.time_from_start = duration(
        MOVE_TIME_SEC
    )

    p2 = JointTrajectoryPoint()

    p2.positions = list(
        start_positions
    )

    p2.velocities = [
        0.0
    ] * len(COMMAND_JOINTS)

    p2.time_from_start = duration(
        MOVE_TIME_SEC
        + RETURN_TIME_SEC
    )

    goal.trajectory.points = [
        p1,
        p2,
    ]

    future = node.client.send_goal_async(
        goal
    )

    rclpy.spin_until_future_complete(
        node,
        future,
        timeout_sec=5.0,
    )

    if not future.done():

        return False, "goal-send timeout"

    handle = future.result()

    if (
        handle is None
        or
        not handle.accepted
    ):

        return False, "goal rejected"

    result_future = (
        handle.get_result_async()
    )

    rclpy.spin_until_future_complete(
        node,
        result_future,
        timeout_sec=10.0,
    )

    if not result_future.done():

        return False, "result timeout"

    wrapped = result_future.result()

    result = wrapped.result

    if result.error_code != 0:

        return (
            False,
            f"trajectory error "
            f"{result.error_code}: "
            f"{result.error_string}"
        )

    return True, "success"


def main():

    rclpy.init()

    node = Probe()

    print()
    print(
        "============================================================"
    )
    print(
        " 09-07.07.07A — MUJOCO LOW-SPEED BREAKAWAY PROBE"
    )
    print(
        "============================================================"
    )

    if not node.client.wait_for_server(
        timeout_sec=5.0
    ):

        print(
            "FAIL: public trajectory action unavailable"
        )

        node.destroy_node()
        rclpy.shutdown()
        return

    print(
        "PASS: public trajectory action available"
    )

    results = []

    for delta in TEST_DELTAS:

        print()
        print(
            "------------------------------------------------------------"
        )

        print(
            f"TEST DELTA = {delta:.6f} rad"
        )

        state = node.wait_joint_state()

        if state is None:

            print(
                "FAIL: no joint state"
            )
            break

        pmap, missing, nonfinite = (
            validate_state(state)
        )

        if missing or nonfinite:

            print(
                "FAIL: invalid measured state"
            )

            print(
                "missing =",
                missing,
            )

            print(
                "nonfinite =",
                nonfinite,
            )

            break

        start = [
            pmap[j]
            for j in COMMAND_JOINTS
        ]

        index = COMMAND_JOINTS.index(
            TEST_JOINT
        )

        q_start = start[index]

        target = list(start)

        q_target = (
            q_start
            + delta
        )

        target[index] = q_target

        print(
            "q_start_rad =",
            q_start,
        )

        print(
            "q_target_rad =",
            q_target,
        )

        # Record maximum observed movement while the
        # trajectory executes.
        max_positive_motion = 0.0

        goal = FollowJointTrajectory.Goal()

        goal.trajectory.joint_names = list(
            COMMAND_JOINTS
        )

        point1 = JointTrajectoryPoint()

        point1.positions = target

        point1.velocities = [
            0.0
        ] * len(COMMAND_JOINTS)

        point1.time_from_start = duration(
            MOVE_TIME_SEC
        )

        point2 = JointTrajectoryPoint()

        point2.positions = start

        point2.velocities = [
            0.0
        ] * len(COMMAND_JOINTS)

        point2.time_from_start = duration(
            MOVE_TIME_SEC
            + RETURN_TIME_SEC
        )

        goal.trajectory.points = [
            point1,
            point2,
        ]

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
                "FAIL: goal send timeout"
            )
            break

        handle = send_future.result()

        if (
            handle is None
            or
            not handle.accepted
        ):

            print(
                "FAIL: goal rejected"
            )
            break

        start_time = time.monotonic()

        while (
            time.monotonic()
            - start_time
            < MOVE_TIME_SEC + 0.20
        ):

            rclpy.spin_once(
                node,
                timeout_sec=0.01,
            )

            if node.latest is None:
                continue

            live = positions(
                node.latest
            )

            if TEST_JOINT not in live:
                continue

            movement = (
                live[TEST_JOINT]
                - q_start
            )

            max_positive_motion = max(
                max_positive_motion,
                movement,
            )

        result_future = (
            handle.get_result_async()
        )

        rclpy.spin_until_future_complete(
            node,
            result_future,
            timeout_sec=5.0,
        )

        if not result_future.done():

            print(
                "FAIL: trajectory result timeout"
            )
            break

        wrapped = result_future.result()

        print(
            "action_status =",
            wrapped.status,
        )

        print(
            "error_code =",
            wrapped.result.error_code,
        )

        final_state = (
            node.wait_joint_state(
                timeout_sec=2.0
            )
        )

        final_map = positions(
            final_state
        )

        q_final = final_map[
            TEST_JOINT
        ]

        return_error = abs(
            q_final
            - q_start
        )

        movement_ratio = (
            max_positive_motion
            / delta
            if delta > 0.0
            else 0.0
        )

        moved = (
            max_positive_motion
            >= MOVEMENT_THRESHOLD_RAD
        )

        print(
            "max_motion_rad =",
            max_positive_motion,
        )

        print(
            "movement_ratio =",
            movement_ratio,
        )

        print(
            "movement_detected =",
            moved,
        )

        print(
            "q_final_rad =",
            q_final,
        )

        print(
            "return_error_rad =",
            return_error,
        )

        results.append(
            (
                delta,
                max_positive_motion,
                movement_ratio,
                moved,
                return_error,
            )
        )

        time.sleep(
            0.25
        )

    print()
    print(
        "============================================================"
    )
    print(
        " SUMMARY"
    )
    print(
        "============================================================"
    )

    print(
        "delta_rad      max_motion      ratio      moved      return_error"
    )

    for (
        delta,
        motion,
        ratio,
        moved,
        error,
    ) in results:

        print(
            f"{delta:0.6f}       "
            f"{motion:0.9f}    "
            f"{ratio:0.3f}      "
            f"{str(moved):5s}      "
            f"{error:0.9f}"
        )

    if results:

        moving = [
            x
            for x in results
            if x[3]
        ]

        if moving:

            minimum = min(
                x[0]
                for x in moving
            )

            print()
            print(
                "minimum_detected_motion_command_rad =",
                minimum,
            )

        else:

            print()
            print(
                "minimum_detected_motion_command_rad = NONE"
            )

    print()
    print(
        "Model note:"
    )

    print(
        "left_elbow frictionloss = 0.40 Nm"
    )

    print(
        "left_elbow actuator kp = 1000 Nm/rad"
    )

    print(
        "left_elbow force limit = +/-36 Nm"
    )

    node.destroy_node()

    rclpy.shutdown()


if __name__ == "__main__":
    main()
