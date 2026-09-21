#!/usr/bin/env python3

import math
import time

import rclpy

from rclpy.node import Node

from sensor_msgs.msg import JointState
from control_msgs.msg import JointTrajectoryControllerState

from controller_manager_msgs.srv import SwitchController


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

JTC = "position_trajectory_controller"

PREFERRED_LIMIT_RAD = 0.010
HARD_LIMIT_RAD = 0.020


class BumplessProbe(Node):

    def __init__(self):

        super().__init__(
            "encos_stage2b_bumpless_activation_probe"
        )

        self.latest_joint_state = None
        self.latest_joint_state_time = 0.0

        self.latest_controller_state = None
        self.latest_controller_state_time = 0.0

        self.create_subscription(
            JointState,
            "/joint_states",
            self._joint_state_cb,
            20,
        )

        self.create_subscription(
            JointTrajectoryControllerState,
            "/position_trajectory_controller/controller_state",
            self._controller_state_cb,
            20,
        )

        self.switch_client = self.create_client(
            SwitchController,
            "/controller_manager/switch_controller",
        )

    def _joint_state_cb(
        self,
        msg,
    ):

        self.latest_joint_state = msg
        self.latest_joint_state_time = time.monotonic()

    def _controller_state_cb(
        self,
        msg,
    ):

        self.latest_controller_state = msg
        self.latest_controller_state_time = time.monotonic()

    def wait_for_joint_state(
        self,
        newer_than=0.0,
        timeout_sec=5.0,
    ):

        deadline = (
            time.monotonic()
            + timeout_sec
        )

        while (
            rclpy.ok()
            and time.monotonic() < deadline
        ):

            rclpy.spin_once(
                self,
                timeout_sec=0.05,
            )

            if (
                self.latest_joint_state is not None
                and self.latest_joint_state_time
                > newer_than
            ):
                return self.latest_joint_state

        return None

    def wait_for_controller_state(
        self,
        newer_than=0.0,
        timeout_sec=5.0,
    ):

        deadline = (
            time.monotonic()
            + timeout_sec
        )

        while (
            rclpy.ok()
            and time.monotonic() < deadline
        ):

            rclpy.spin_once(
                self,
                timeout_sec=0.05,
            )

            if (
                self.latest_controller_state is not None
                and self.latest_controller_state_time
                > newer_than
            ):
                return self.latest_controller_state

        return None

    def switch(
        self,
        activate=None,
        deactivate=None,
    ):

        activate = activate or []
        deactivate = deactivate or []

        if not self.switch_client.wait_for_service(
            timeout_sec=5.0
        ):
            print(
                "FAIL: switch_controller service unavailable"
            )
            return False

        request = SwitchController.Request()

        request.activate_controllers = activate
        request.deactivate_controllers = deactivate

        # STRICT
        request.strictness = 2

        request.activate_asap = True

        request.timeout.sec = 5
        request.timeout.nanosec = 0

        future = self.switch_client.call_async(
            request
        )

        rclpy.spin_until_future_complete(
            self,
            future,
            timeout_sec=7.0,
        )

        if not future.done():

            print(
                "FAIL: switch_controller timed out"
            )

            return False

        response = future.result()

        if response is None:

            print(
                "FAIL: no switch_controller response"
            )

            return False

        return bool(
            response.ok
        )


def position_map(
    msg,
):

    return {
        name: position
        for name, position in zip(
            msg.name,
            msg.position,
        )
    }


def controller_position_maps(
    msg,
):

    names = list(
        msg.joint_names
    )

    desired = {
        name: value
        for name, value in zip(
            names,
            msg.desired.positions,
        )
    }

    actual = {
        name: value
        for name, value in zip(
            names,
            msg.actual.positions,
        )
    }

    return desired, actual


def finite_joint_map(
    values,
    required,
):

    missing = [
        name
        for name in required
        if name not in values
    ]

    nonfinite = [
        name
        for name in required
        if (
            name in values
            and not math.isfinite(
                values[name]
            )
        )
    ]

    return missing, nonfinite


def main():

    rclpy.init()

    node = BumplessProbe()

    print()
    print(
        "============================================================"
    )
    print(
        " ENCOS STAGE2B BUMPLESS ACTIVATION PROBE"
    )
    print(
        "============================================================"
    )

    print()
    print(
        "NO trajectory goal will be sent."
    )

    print(
        "Only JTC deactivate/reactivate will be tested."
    )

    print()
    print(
        "===== 01. CAPTURE PRE-ACTIVATION STATE ====="
    )

    before = node.wait_for_joint_state()

    if before is None:

        print(
            "FAIL: no /joint_states received"
        )

        node.destroy_node()
        rclpy.shutdown()
        return

    before_map = position_map(
        before
    )

    missing, nonfinite = finite_joint_map(
        before_map,
        COMMAND_JOINTS,
    )

    print(
        "command_joint_count_seen =",
        len(
            set(before_map)
            & set(COMMAND_JOINTS)
        ),
    )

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
            "FAIL: measured state is not valid "
            "for bumpless qualification"
        )

        node.destroy_node()
        rclpy.shutdown()
        return

    print(
        "PASS: valid 23-joint measured baseline"
    )

    print()
    print(
        "===== 02. DEACTIVATE JTC ====="
    )

    if not node.switch(
        deactivate=[JTC],
    ):

        print(
            "FAIL: JTC deactivation rejected"
        )

        node.destroy_node()
        rclpy.shutdown()
        return

    print(
        "PASS: JTC deactivated"
    )

    # Allow controller manager to complete
    # the transition.
    stop_time = time.monotonic()

    time.sleep(
        0.25
    )

    inactive_state = node.wait_for_joint_state(
        newer_than=stop_time,
        timeout_sec=3.0,
    )

    if inactive_state is None:

        print(
            "FAIL: joint feedback disappeared "
            "while JTC inactive"
        )

        node.destroy_node()
        rclpy.shutdown()
        return

    print(
        "PASS: state feedback remains available"
    )

    print()
    print(
        "===== 03. REACTIVATE JTC ====="
    )

    activate_start = time.monotonic()

    if not node.switch(
        activate=[JTC],
    ):

        print(
            "FAIL: JTC activation rejected"
        )

        node.destroy_node()
        rclpy.shutdown()
        return

    activate_done = time.monotonic()

    print(
        "PASS: JTC activation accepted"
    )

    print(
        "activation_service_duration_sec =",
        activate_done - activate_start,
    )

    print()
    print(
        "===== 04. CAPTURE FIRST POST-ACTIVATION STATE ====="
    )

    after = node.wait_for_joint_state(
        newer_than=activate_done,
        timeout_sec=5.0,
    )

    controller_state = (
        node.wait_for_controller_state(
            newer_than=activate_done,
            timeout_sec=5.0,
        )
    )

    if after is None:

        print(
            "FAIL: no post-activation /joint_states"
        )

        node.destroy_node()
        rclpy.shutdown()
        return

    if controller_state is None:

        print(
            "FAIL: no post-activation "
            "controller_state"
        )

        node.destroy_node()
        rclpy.shutdown()
        return

    after_map = position_map(
        after
    )

    desired_map, actual_map = (
        controller_position_maps(
            controller_state
        )
    )

    for label, values in (
        (
            "post_joint_state",
            after_map,
        ),
        (
            "controller_desired",
            desired_map,
        ),
        (
            "controller_actual",
            actual_map,
        ),
    ):

        missing, nonfinite = finite_joint_map(
            values,
            COMMAND_JOINTS,
        )

        if missing or nonfinite:

            print(
                f"FAIL: {label}"
            )

            print(
                "missing =",
                missing,
            )

            print(
                "nonfinite =",
                nonfinite,
            )

            node.destroy_node()
            rclpy.shutdown()
            return

    print(
        "PASS: all post-activation values finite"
    )

    print()
    print(
        "===== 05. ACTIVATION ERROR ====="
    )

    desired_actual_errors = {}

    physical_drift = {}

    for joint in COMMAND_JOINTS:

        desired_actual_errors[joint] = abs(
            desired_map[joint]
            - actual_map[joint]
        )

        physical_drift[joint] = abs(
            after_map[joint]
            - before_map[joint]
        )

    worst_command_joint = max(
        desired_actual_errors,
        key=desired_actual_errors.get,
    )

    worst_drift_joint = max(
        physical_drift,
        key=physical_drift.get,
    )

    max_command_error = (
        desired_actual_errors[
            worst_command_joint
        ]
    )

    max_physical_drift = (
        physical_drift[
            worst_drift_joint
        ]
    )

    print(
        "max_desired_actual_error_rad =",
        max_command_error,
    )

    print(
        "worst_command_joint =",
        worst_command_joint,
    )

    print(
        "max_pre_post_actual_drift_rad =",
        max_physical_drift,
    )

    print(
        "worst_drift_joint =",
        worst_drift_joint,
    )

    print()
    print(
        "===== 06. PER-JOINT RESULTS ====="
    )

    for joint in COMMAND_JOINTS:

        print(
            f"{joint:32s} "
            f"desired_actual="
            f"{desired_actual_errors[joint]:.9f} "
            f"pre_post_drift="
            f"{physical_drift[joint]:.9f}"
        )

    print()
    print(
        "===== 07. ACCEPTANCE ====="
    )

    if (
        max_command_error
        <= PREFERRED_LIMIT_RAD
    ):

        print(
            "PASS: preferred bumpless threshold met"
        )

    elif (
        max_command_error
        <= HARD_LIMIT_RAD
    ):

        print(
            "PASS-WITH-MARGIN: below hard limit "
            "but above preferred threshold"
        )

    else:

        print(
            "FAIL: activation command discontinuity "
            "exceeds hard limit"
        )

    if (
        max_physical_drift
        <= HARD_LIMIT_RAD
    ):

        print(
            "PASS: no significant state jump "
            "across activation"
        )

    else:

        print(
            "FAIL: measured state changed excessively "
            "across activation"
        )

    if (
        max_command_error
        <= HARD_LIMIT_RAD
        and max_physical_drift
        <= HARD_LIMIT_RAD
    ):

        print()
        print(
            "============================================================"
        )
        print(
            " FINAL: BUMPLESS ACTIVATION VALIDATION PASS"
        )
        print(
            "============================================================"
        )

    else:

        print()
        print(
            "============================================================"
        )
        print(
            " FINAL: BUMPLESS ACTIVATION VALIDATION FAIL"
        )
        print(
            "============================================================"
        )

    node.destroy_node()
    rclpy.shutdown()


if __name__ == "__main__":
    main()
