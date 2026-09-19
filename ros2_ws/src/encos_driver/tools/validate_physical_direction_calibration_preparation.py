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


def fail(message: str) -> None:
    raise SystemExit(f"FAIL: {message}")


def main() -> None:
    if len(sys.argv) != 3:
        fail(
            "usage: validate_physical_direction_calibration_preparation.py "
            "<preparation-yaml> <mapping-yaml>"
        )

    prep_path = Path(sys.argv[1])
    mapping_path = Path(sys.argv[2])

    prep = yaml.safe_load(prep_path.read_text())
    mapping = yaml.safe_load(mapping_path.read_text())

    if prep.get("contract_version") != "layer09-08.10-v1":
        fail("unexpected preparation contract_version")

    if prep.get("mode") != "PREPARATION_ONLY":
        fail("mode must be PREPARATION_ONLY")

    if mapping.get("contract_version") != "layer09-08.09-v1":
        fail("Layer 09-08.09 mapping contract version mismatch")

    authority = prep.get("authority", {})

    if authority.get("software_authorization_policy") != "JOINT_LIMIT_ONLY":
        fail("software authorization policy must be JOINT_LIMIT_ONLY")

    for key in (
        "require_all_23_joint_hold",
        "selected_joint_only_delta",
        "dashboard_direct_can_forbidden",
        "dashboard_direct_motor_forbidden",
        "bypass_jtc_forbidden",
    ):
        if authority.get(key) is not True:
            fail(f"{key} must be true")

    physical = prep.get("physical_output", {})

    if physical.get("enabled") is not False:
        fail("physical output must remain disabled in Layer 09-08.10")

    interaction = prep.get("operator_interaction", {})

    for key in (
        "hold_to_move_required",
        "release_stops_test_request",
        "explicit_joint_selection_required",
        "explicit_direction_confirmation_required",
    ):
        if interaction.get(key) is not True:
            fail(f"{key} must be true")

    policy = prep.get("direction_test_policy", {})

    if policy.get("test_delta_rad") is not None:
        fail("test_delta_rad must remain null until explicitly configured")

    if policy.get("test_delta_configured") is not False:
        fail("test_delta_configured must remain false")

    result = policy.get("direction_result", {})

    if result.get("allowed_values") != [-1, 1]:
        fail("direction_sign allowed values must be [-1, 1]")

    if result.get("unknown_value") is not None:
        fail("unknown direction value must be null")

    command_joints = prep.get("command_joints", [])

    if command_joints != EXPECTED_COMMAND_JOINTS:
        fail("23-joint command contract mismatch")

    if len(command_joints) != 23:
        fail("expected exactly 23 command joints")

    if len(set(command_joints)) != 23:
        fail("duplicate command joints found")

    state_only = set(prep.get("state_only_joints", []))

    if state_only != EXPECTED_STATE_ONLY:
        fail("state-only wrist contract mismatch")

    if state_only & set(command_joints):
        fail("state-only wrist appears in command joints")

    prerequisites = prep.get("runtime_prerequisites", {})

    if prerequisites.get("expected_command_joint_count") != 23:
        fail("expected_command_joint_count must be 23")

    if prerequisites.get("expected_state_joint_count") != 25:
        fail("expected_state_joint_count must be 25")

    for key in (
        "controller_manager_required",
        "joint_state_broadcaster_required",
        "position_trajectory_controller_required",
        "joint_limit_status_required",
        "require_mapping_before_direction",
        "require_known_can_interface",
        "require_known_motor_id",
        "require_direction_unknown_before_test",
        "require_direction_verified_false_before_test",
    ):
        if prerequisites.get(key) is not True:
            fail(f"{key} must be true")

    observation = prep.get("safety_observation", {})

    if observation.get("joint_limit_is_software_authorization_gate") is not True:
        fail("joint limit must remain the software authorization gate")

    if observation.get("fall_state_observation_only") is not True:
        fail("fall state must remain observation-only")

    if observation.get("thermal_state_observation_only") is not True:
        fail("thermal state must remain observation-only")

    if observation.get("estop_is_physical_power_cut") is not True:
        fail("E-stop must remain physical power cut")

    mapping_joints = mapping.get("joints", [])

    if len(mapping_joints) != 23:
        fail("mapping contract must contain 23 joints")

    for joint in mapping_joints:
        name = joint.get("joint_name")

        if joint.get("direction_sign") is not None:
            fail(
                f"{name}: direction_sign must remain null before physical test"
            )

        if joint.get("direction_verified") is not False:
            fail(
                f"{name}: direction_verified must remain false before physical test"
            )

    print("preparation contract: layer09-08.10-v1")
    print("command joints:       23")
    print("state-only wrists:     2")
    print("authorization:         JOINT_LIMIT_ONLY")
    print("all-joint hold:        required")
    print("selected-joint delta:  required")
    print("hold-to-move:          required")
    print("test delta:            UNKNOWN/null")
    print("physical output:       disabled")
    print()
    print("Layer 09-08.10 direction calibration preparation: PASS")


if __name__ == "__main__":
    main()
