#!/usr/bin/env python3

from __future__ import annotations

import sys
from pathlib import Path

import yaml


EXPECTED_COMMAND_JOINTS = [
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

EXPECTED_STATE_ONLY = {
    "left_wrist_yaw_joint",
    "right_wrist_yaw_joint",
}

NULL_FIELDS = (
    "can_interface",
    "motor_id",
    "direction_sign",
    "zero_offset_rad",
    "mechanical_min_rad",
    "mechanical_max_rad",
    "operating_min_rad",
    "operating_max_rad",
)

FALSE_FIELDS = (
    "mapping_verified",
    "direction_verified",
    "zero_verified",
    "minimum_verified",
    "maximum_verified",
    "validation_passed",
    "verified",
)


def fail(message: str) -> None:
    raise SystemExit(f"FAIL: {message}")


def main() -> None:
    if len(sys.argv) != 2:
        fail("usage: validate_encos_calibration_mapping_contract.py <yaml>")

    path = Path(sys.argv[1])

    data = yaml.safe_load(
        path.read_text()
    )

    if data.get("contract_version") != "layer09-08.09-v1":
        fail("unexpected contract_version")

    rules = data.get("rules", {})

    if rules.get("command_joint_count") != 23:
        fail("command_joint_count must be 23")

    if rules.get("require_all_23_joints") is not True:
        fail("require_all_23_joints must be true")

    for key in (
        "physical_output_enabled",
        "can_write_enabled",
        "jtc_write_enabled",
        "encos_write_enabled",
        "ankle_ab_mapping_frozen",
    ):
        if rules.get(key) is not False:
            fail(f"{key} must remain false")

    state_only = set(
        data.get("state_only_joints", [])
    )

    if state_only != EXPECTED_STATE_ONLY:
        fail("state-only joint contract mismatch")

    joints = data.get("joints", [])

    if len(joints) != 23:
        fail(f"expected 23 joint records, found {len(joints)}")

    names = [
        joint.get("joint_name")
        for joint in joints
    ]

    if names != EXPECTED_COMMAND_JOINTS:
        fail("joint order/name contract mismatch")

    if len(set(names)) != 23:
        fail("duplicate joint names found")

    if set(names) & EXPECTED_STATE_ONLY:
        fail("state-only wrist found in command calibration table")

    for joint in joints:
        name = joint["joint_name"]

        for field in NULL_FIELDS:
            if joint.get(field) is not None:
                fail(
                    f"{name}: {field} must remain null "
                    "before physical commissioning"
                )

        for field in FALSE_FIELDS:
            if joint.get(field) is not False:
                fail(
                    f"{name}: {field} must remain false "
                    "before physical commissioning"
                )

    transform = data.get("transform", {})

    if transform.get("ros_from_motor") != "q_ROS = s_i * q_motor + b_i":
        fail("forward transform mismatch")

    if (
        transform.get("motor_from_ros")
        !=
        "q_motor_cmd = s_i * (q_ROS_cmd - b_i)"
    ):
        fail("inverse transform mismatch")

    print("contract_version: layer09-08.09-v1")
    print("command_joints:   23")
    print("state_only:       2")
    print("physical values:  all UNKNOWN/null")
    print("verification:     all false")
    print("CAN write:        disabled")
    print("JTC write:        disabled")
    print("ENCOS write:      disabled")
    print()
    print("Layer 09-08.09 ENCOS calibration mapping contract: PASS")


if __name__ == "__main__":
    main()
