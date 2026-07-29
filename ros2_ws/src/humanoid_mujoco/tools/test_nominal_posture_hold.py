#!/usr/bin/env python3

"""
Validate the Section 05-06.18 joint impedance controller.

Test sequence
-------------
1. Reset to nominal posture.
2. Enable and unpause the controller.
3. Command a safe 0.04-rad right-elbow offset.
4. Confirm that right_elbow_joint moves toward the reference.
5. Restore the nominal vector.
6. Confirm that the elbow returns near nominal.
7. Confirm all effort commands remain finite and within configured limits.
8. Disable the controller and leave MuJoCo paused.

The test uses no F/T data.
"""

from __future__ import annotations

import math
from pathlib import Path
import time
from typing import Dict, Optional

import rclpy
from rclpy.node import Node
from sensor_msgs.msg import JointState
from std_msgs.msg import Float64MultiArray
from std_srvs.srv import SetBool, Trigger
from mujoco_ros2_control_msgs.srv import (
    ResetWorld,
    SetPause,
    StepSimulation,
)
import yaml


CONTRACT_PATH = Path(
    "/home/member1/robot_project/humanoid_robot/ros2_ws/src/"
    "humanoid_control/config/nominal_standing_pose.yaml"
)

CONTROLLER_CONFIG_PATH = Path(
    "/home/member1/robot_project/humanoid_robot/ros2_ws/src/"
    "humanoid_control/config/nominal_posture_hold_controller.yaml"
)

TEST_JOINT = "right_elbow_joint"
TEST_MAGNITUDE_RAD = 0.04

REFERENCE_PUBLISH_RATE_HZ = 50.0
OFFSET_DURATION_SEC = 2.0
RETURN_DURATION_SEC = 2.0

MINIMUM_REQUIRED_MOVEMENT_RAD = 0.012
MAXIMUM_FINAL_ERROR_RAD = 0.025
MAXIMUM_OTHER_JOINT_DEVIATION_RAD = 0.10


class PostureHoldSelfTest(Node):
    """Publish test references and audit feedback and effort commands."""

    def __init__(self) -> None:
        super().__init__(
            "section_05_06_18_posture_hold_self_test"
        )

        contract = yaml.safe_load(
            CONTRACT_PATH.read_text(
                encoding="utf-8"
            )
        )[
            "section_05_06_17"
        ]

        self.controller_joint_names = [
            str(value)
            for value in contract[
                "controller_joint_names"
            ]
        ]

        nominal_positions = [
            float(value)
            for value in contract[
                "nominal_controller_positions_rad"
            ]
        ]

        self.nominal_by_joint = dict(
            zip(
                self.controller_joint_names,
                nominal_positions,
                strict=True,
            )
        )

        joint_records = {
            str(record["name"]): record
            for record in contract["joints"]
        }

        test_record = joint_records[
            TEST_JOINT
        ]

        lower_limit = test_record.get(
            "lower_limit_rad"
        )

        upper_limit = test_record.get(
            "upper_limit_rad"
        )

        nominal_test_position = (
            self.nominal_by_joint[
                TEST_JOINT
            ]
        )

        positive_target = (
            nominal_test_position
            + TEST_MAGNITUDE_RAD
        )

        negative_target = (
            nominal_test_position
            - TEST_MAGNITUDE_RAD
        )

        if (
            upper_limit is None
            or positive_target
            <= float(upper_limit) - 0.01
        ):
            self.test_target = positive_target

        elif (
            lower_limit is None
            or negative_target
            >= float(lower_limit) + 0.01
        ):
            self.test_target = negative_target

        else:
            raise RuntimeError(
                "No safe 0.04-rad right-elbow test direction exists"
            )

        controller_configuration = yaml.safe_load(
            CONTROLLER_CONFIG_PATH.read_text(
                encoding="utf-8"
            )
        )[
            "nominal_posture_hold_controller"
        ][
            "ros__parameters"
        ]

        gains = controller_configuration[
            "gains"
        ]

        self.effort_limit_by_joint = {
            joint_name: float(
                gains[
                    joint_name
                ][
                    "effort_limit"
                ]
            )
            for joint_name
            in self.controller_joint_names
        }

        self.position_by_joint: Dict[
            str,
            float,
        ] = {}

        self.initial_position_by_joint: Dict[
            str,
            float,
        ] = {}

        self.maximum_position_by_joint: Dict[
            str,
            float,
        ] = {}

        self.minimum_position_by_joint: Dict[
            str,
            float,
        ] = {}

        self.latest_command: Optional[
            list[float]
        ] = None

        self.maximum_absolute_command_by_joint = {
            joint_name: 0.0
            for joint_name
            in self.controller_joint_names
        }

        self.invalid_command_seen = False

        self.reference_publisher = self.create_publisher(
            JointState,
            "/humanoid/control/joint_posture_reference",
            10,
        )

        self.joint_state_subscription = (
            self.create_subscription(
                JointState,
                "/joint_states",
                self._joint_state_callback,
                50,
            )
        )

        self.command_subscription = (
            self.create_subscription(
                Float64MultiArray,
                "/safe_effort_controller/commands",
                self._command_callback,
                50,
            )
        )

        self.pause_client = self.create_client(
            SetPause,
            "/mujoco_ros2_control_node/set_pause",
        )

        self.reset_client = self.create_client(
            ResetWorld,
            "/mujoco_ros2_control_node/reset_world",
        )

        self.step_client = self.create_client(
            StepSimulation,
            "/mujoco_ros2_control_node/step_simulation",
        )

        self.enable_client = self.create_client(
            SetBool,
            "/nominal_posture_hold_controller/enable",
        )

        self.reset_reference_client = (
            self.create_client(
                Trigger,
                "/nominal_posture_hold_controller/reset_reference",
            )
        )

    def _joint_state_callback(
        self,
        message: JointState,
    ) -> None:
        """Track controller-joint positions."""

        for index, joint_name in enumerate(
            message.name
        ):
            if joint_name not in self.nominal_by_joint:
                continue

            if index >= len(message.position):
                continue

            position = float(
                message.position[index]
            )

            if not math.isfinite(position):
                continue

            self.position_by_joint[
                joint_name
            ] = position

            if joint_name not in self.initial_position_by_joint:
                self.initial_position_by_joint[
                    joint_name
                ] = position

            self.maximum_position_by_joint[
                joint_name
            ] = max(
                self.maximum_position_by_joint.get(
                    joint_name,
                    position,
                ),
                position,
            )

            self.minimum_position_by_joint[
                joint_name
            ] = min(
                self.minimum_position_by_joint.get(
                    joint_name,
                    position,
                ),
                position,
            )

    def _command_callback(
        self,
        message: Float64MultiArray,
    ) -> None:
        """Validate command dimensions, finiteness, and limits."""

        values = [
            float(value)
            for value in message.data
        ]

        self.latest_command = values

        if len(values) != 23:
            self.invalid_command_seen = True
            return

        for joint_name, command in zip(
            self.controller_joint_names,
            values,
            strict=True,
        ):
            if not math.isfinite(command):
                self.invalid_command_seen = True
                continue

            self.maximum_absolute_command_by_joint[
                joint_name
            ] = max(
                self.maximum_absolute_command_by_joint[
                    joint_name
                ],
                abs(command),
            )

            if abs(command) > (
                self.effort_limit_by_joint[
                    joint_name
                ]
                + 1.0e-6
            ):
                self.invalid_command_seen = True

    def _call_service(
        self,
        client,
        request,
        service_name: str,
    ):
        """Call one service with bounded waiting."""

        if not client.wait_for_service(
            timeout_sec=10.0
        ):
            raise RuntimeError(
                f"Service unavailable: {service_name}"
            )

        future = client.call_async(
            request
        )

        rclpy.spin_until_future_complete(
            self,
            future,
            timeout_sec=10.0,
        )

        if not future.done():
            raise RuntimeError(
                f"Service timed out: {service_name}"
            )

        if future.exception() is not None:
            raise RuntimeError(
                f"Service failed: {service_name}: "
                f"{future.exception()}"
            )

        return future.result()

    def _spin_for(
        self,
        duration_sec: float,
    ) -> None:
        """Process callbacks for a bounded wall-time period."""

        deadline = time.monotonic() + duration_sec

        while (
            rclpy.ok()
            and time.monotonic() < deadline
        ):
            rclpy.spin_once(
                self,
                timeout_sec=0.01,
            )

    def _publish_reference_for(
        self,
        reference_by_joint: Dict[str, float],
        duration_sec: float,
    ) -> None:
        """Publish one complete reference repeatedly."""

        period_sec = (
            1.0
            / REFERENCE_PUBLISH_RATE_HZ
        )

        deadline = time.monotonic() + duration_sec
        next_publish_time = time.monotonic()

        while (
            rclpy.ok()
            and time.monotonic() < deadline
        ):
            now = time.monotonic()

            if now >= next_publish_time:
                message = JointState()

                message.name = list(
                    self.controller_joint_names
                )

                message.position = [
                    reference_by_joint[
                        joint_name
                    ]
                    for joint_name
                    in self.controller_joint_names
                ]

                self.reference_publisher.publish(
                    message
                )

                next_publish_time += period_sec

            rclpy.spin_once(
                self,
                timeout_sec=0.005,
            )


rclpy.init()
node = PostureHoldSelfTest()

overall_pass = False

try:
    pause_request = SetPause.Request()
    pause_request.paused = True

    pause_response = node._call_service(
        node.pause_client,
        pause_request,
        "/mujoco_ros2_control_node/set_pause",
    )

    print(
        f"PASS: Initial pause request: "
        f"{pause_response.message}"
    )

    reset_request = ResetWorld.Request()
    reset_request.keyframe = ""

    reset_response = node._call_service(
        node.reset_client,
        reset_request,
        "/mujoco_ros2_control_node/reset_world",
    )

    if not reset_response.success:
        raise RuntimeError(
            reset_response.message
        )

    print(
        f"PASS: Reset world: "
        f"{reset_response.message}"
    )

    # MuJoCo is paused after reset. Advance a bounded deterministic window
    # so the broadcaster publishes feedback from the new reset epoch.
    step_request = StepSimulation.Request()
    step_request.steps = 40

    step_response = node._call_service(
        node.step_client,
        step_request,
        "/mujoco_ros2_control_node/step_simulation",
    )

    if not step_response.success:
        raise RuntimeError(
            step_response.message
        )

    print(
        f"PASS: Fresh post-reset feedback steps: "
        f"{step_response.message}"
    )

    node._spin_for(
        0.20
    )

    if set(node.position_by_joint) != set(
        node.controller_joint_names
    ):
        raise RuntimeError(
            "Fresh complete 23-joint feedback was not received "
            "after deterministic stepping"
        )

    enable_request = SetBool.Request()
    enable_request.data = True

    enable_response = node._call_service(
        node.enable_client,
        enable_request,
        "/nominal_posture_hold_controller/enable",
    )

    if not enable_response.success:
        raise RuntimeError(
            enable_response.message
        )

    print(
        f"PASS: Controller enabled: "
        f"{enable_response.message}"
    )

    resume_request = SetPause.Request()
    resume_request.paused = False

    resume_response = node._call_service(
        node.pause_client,
        resume_request,
        "/mujoco_ros2_control_node/set_pause",
    )

    if not resume_response.success:
        raise RuntimeError(
            resume_response.message
        )

    node._spin_for(
        1.50
    )

    if set(node.position_by_joint) != set(
        node.controller_joint_names
    ):
        raise RuntimeError(
            "Complete 23-joint feedback was not received"
        )

    offset_reference = dict(
        node.nominal_by_joint
    )

    offset_reference[
        TEST_JOINT
    ] = node.test_target

    elbow_before_offset = (
        node.position_by_joint[
            TEST_JOINT
        ]
    )

    print(
        f"Test joint:              {TEST_JOINT}"
    )

    print(
        f"Nominal position:        "
        f"{node.nominal_by_joint[TEST_JOINT]:+.9f} rad"
    )

    print(
        f"Offset target:           "
        f"{node.test_target:+.9f} rad"
    )

    node._publish_reference_for(
        offset_reference,
        OFFSET_DURATION_SEC,
    )

    elbow_after_offset = (
        node.position_by_joint[
            TEST_JOINT
        ]
    )

    movement = (
        elbow_after_offset
        - elbow_before_offset
    )

    desired_direction = math.copysign(
        1.0,
        node.test_target
        - node.nominal_by_joint[
            TEST_JOINT
        ],
    )

    directed_movement = (
        movement
        * desired_direction
    )

    node._publish_reference_for(
        node.nominal_by_joint,
        RETURN_DURATION_SEC,
    )

    node._spin_for(
        0.30
    )

    final_elbow_position = (
        node.position_by_joint[
            TEST_JOINT
        ]
    )

    final_elbow_error = abs(
        final_elbow_position
        - node.nominal_by_joint[
            TEST_JOINT
        ]
    )

    maximum_other_joint_deviation = max(
        abs(
            node.position_by_joint[
                joint_name
            ]
            - node.nominal_by_joint[
                joint_name
            ]
        )
        for joint_name
        in node.controller_joint_names
        if joint_name != TEST_JOINT
    )

    pause_request = SetPause.Request()
    pause_request.paused = True

    final_pause_response = node._call_service(
        node.pause_client,
        pause_request,
        "/mujoco_ros2_control_node/set_pause",
    )

    disable_request = SetBool.Request()
    disable_request.data = False

    disable_response = node._call_service(
        node.enable_client,
        disable_request,
        "/nominal_posture_hold_controller/enable",
    )

    print()
    print("Section 05-06.18 self-test result")
    print("=" * 78)

    print(
        f"Elbow before offset:     "
        f"{elbow_before_offset:+.9f} rad"
    )

    print(
        f"Elbow after offset:      "
        f"{elbow_after_offset:+.9f} rad"
    )

    print(
        f"Directed movement:       "
        f"{directed_movement:+.9f} rad"
    )

    print(
        f"Final elbow position:    "
        f"{final_elbow_position:+.9f} rad"
    )

    print(
        f"Final elbow error:       "
        f"{final_elbow_error:.9f} rad"
    )

    print(
        f"Maximum other-joint "
        f"deviation: {maximum_other_joint_deviation:.9f} rad"
    )

    print(
        f"Final pause response:    "
        f"{final_pause_response.message}"
    )

    print(
        f"Disable response:        "
        f"{disable_response.message}"
    )

    movement_pass = bool(
        directed_movement
        >= MINIMUM_REQUIRED_MOVEMENT_RAD
    )

    recovery_pass = bool(
        final_elbow_error
        <= MAXIMUM_FINAL_ERROR_RAD
    )

    isolation_pass = bool(
        maximum_other_joint_deviation
        <= MAXIMUM_OTHER_JOINT_DEVIATION_RAD
    )

    effort_pass = bool(
        node.latest_command is not None
        and not node.invalid_command_seen
    )

    if movement_pass:
        print(
            "PASS: Correct right-elbow mapping produced "
            "movement toward the offset reference"
        )
    else:
        print(
            "STOP: Right elbow did not move sufficiently "
            "toward the reference"
        )

    if recovery_pass:
        print(
            "PASS: Right elbow returned near nominal"
        )
    else:
        print(
            "STOP: Right elbow did not recover near nominal"
        )

    if isolation_pass:
        print(
            "PASS: Other joints remained within the validation bound"
        )
    else:
        print(
            "STOP: Another joint exceeded the validation bound"
        )

    if effort_pass:
        print(
            "PASS: All observed effort commands were finite "
            "and within per-joint limits"
        )
    else:
        print(
            "STOP: Invalid or over-limit effort command observed"
        )

    overall_pass = bool(
        movement_pass
        and recovery_pass
        and isolation_pass
        and effort_pass
        and disable_response.success
        and final_pause_response.success
    )

    if overall_pass:
        print()
        print(
            "PASS: Section 05-06.18 joint impedance "
            "and nominal posture hold accepted"
        )
    else:
        print()
        print(
            "STOP: Section 05-06.18 acceptance failed"
        )

finally:
    node.destroy_node()

    if rclpy.ok():
        rclpy.shutdown()
