#!/usr/bin/env python3

from pathlib import Path
import sys

import yaml


EXPECTED_COMMAND_ORDER = [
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


def main():
    if len(sys.argv) != 2:
        print(
            "Usage: "
            "validate_selected_joint_trajectory_builder.py "
            "<selected_joint_trajectory_builder.yaml>"
        )
        return 2

    config = yaml.safe_load(
        Path(sys.argv[1]).read_text(
            encoding="utf-8"
        )
    )

    failures = []

    def check(condition, message):
        if condition:
            print(f"PASS: {message}")
        else:
            print(f"FAIL: {message}")
            failures.append(message)

    check(
        config.get("schema_version") == 1,
        "schema_version == 1",
    )

    check(
        config.get("layer") == "09-10.25",
        "layer identifier correct",
    )

    check(
        config.get("mode") == "software_only",
        "mode = software_only",
    )

    dependencies = config.get(
        "dependencies",
        {},
    )

    check(
        dependencies.get(
            "safety_layer"
        ) == "09-10.23",
        "safety dependency = 09-10.23",
    )

    check(
        dependencies.get(
            "bumpless_initialization_layer"
        ) == "09-10.24",
        "bumpless dependency = 09-10.24",
    )

    check(
        dependencies.get(
            "software_authorization_policy"
        ) == "JOINT_LIMIT_ONLY",
        "authorization remains JOINT_LIMIT_ONLY",
    )

    input_cfg = config.get(
        "input",
        {},
    )

    check(
        input_cfg.get(
            "command_reference_source"
        ) == "Layer_09_10_24",
        "reference source = Layer 09-10.24",
    )

    check(
        input_cfg.get(
            "command_joint_count"
        ) == 23,
        "command joint count = 23",
    )

    check(
        input_cfg.get(
            "selected_joint_name_required"
        ) is True,
        "selected joint name required",
    )

    check(
        input_cfg.get(
            "selected_target_position_required"
        ) is True,
        "selected target position required",
    )

    check(
        input_cfg.get(
            "transition_duration_required"
        ) is True,
        "transition duration required",
    )

    check(
        config.get(
            "command_joint_order"
        ) == EXPECTED_COMMAND_ORDER,
        "canonical 23-joint command order preserved",
    )

    check(
        set(
            config.get(
                "state_only_joints",
                [],
            )
        )
        ==
        {
            "left_wrist_yaw_joint",
            "right_wrist_yaw_joint",
        },
        "state-only wrist set correct",
    )

    builder = config.get(
        "builder",
        {},
    )

    check(
        builder.get(
            "trajectory_point_count"
        ) == 2,
        "trajectory point count = 2",
    )

    point0 = builder.get(
        "point_0",
        {},
    )

    check(
        point0.get(
            "time_from_start_sec"
        ) == 0.0,
        "point 0 time = 0",
    )

    check(
        point0.get(
            "position_source"
        ) == "bumpless_q_ref",
        "point 0 uses bumpless q_ref",
    )

    point1 = builder.get(
        "point_1",
        {},
    )

    check(
        point1.get(
            "base_position_source"
        ) == "bumpless_q_ref",
        "point 1 base = bumpless q_ref",
    )

    check(
        point1.get(
            "selected_joint_position_source"
        ) == "selected_target_position_rad",
        "point 1 selected position source correct",
    )

    selected = config.get(
        "selected_joint_policy",
        {},
    )

    check(
        selected.get(
            "exactly_one_selected_joint"
        ) is True,
        "exactly one selected joint",
    )

    check(
        selected.get(
            "selected_joint_must_be_command_joint"
        ) is True,
        "selected joint must be command joint",
    )

    check(
        selected.get(
            "state_only_wrist_selection_allowed"
        ) is False,
        "state-only wrist selection prohibited",
    )

    check(
        selected.get(
            "selected_joint_target_must_be_finite"
        ) is True,
        "selected target must be finite",
    )

    non_selected = config.get(
        "non_selected_joint_policy",
        {},
    )

    check(
        non_selected.get(
            "position_must_equal_bumpless_reference_exactly"
        ) is True,
        "22 non-selected positions stay equal to bumpless reference",
    )

    duration = config.get(
        "duration_policy",
        {},
    )

    check(
        duration.get(
            "finite_required"
        ) is True,
        "duration must be finite",
    )

    check(
        duration.get(
            "strictly_positive_required"
        ) is True,
        "duration must be positive",
    )

    reference = config.get(
        "reference_validation",
        {},
    )

    check(
        reference.get(
            "accepted_reference_required"
        ) is True,
        "accepted bumpless reference required",
    )

    check(
        reference.get(
            "exact_command_joint_count_required"
        ) == 23,
        "exact reference count = 23",
    )

    check(
        reference.get(
            "exact_canonical_order_required"
        ) is True,
        "canonical order validation enabled",
    )

    limit_policy = config.get(
        "limit_policy",
        {},
    )

    check(
        limit_policy.get(
            "implicit_position_clamping"
        ) is False,
        "implicit clamping disabled",
    )

    check(
        limit_policy.get(
            "operating_limit_clamping"
        ) is False,
        "operating-limit clamping disabled",
    )

    check(
        limit_policy.get(
            "mechanical_limit_clamping"
        ) is False,
        "mechanical-limit clamping disabled",
    )

    transport = config.get(
        "trajectory_transport",
        {},
    )

    check(
        transport.get(
            "ros_joint_trajectory_constructed_in_this_layer"
        ) is False,
        "ROS JointTrajectory construction deferred",
    )

    check(
        transport.get(
            "follow_joint_trajectory_goal_sent_in_this_layer"
        ) is False,
        "FollowJointTrajectory sending deferred",
    )

    check(
        transport.get(
            "jtc_integration_layer"
        ) == "09-10.26",
        "JTC integration = Layer 09-10.26",
    )

    mutation = config.get(
        "mutation_policy",
        {},
    )

    for key in (
        "input_bumpless_reference_mutation",
        "CalibrationRecord_mutation",
        "persistent_database_mutation",
        "session_state_mutation",
        "DriverConfig_mutation",
    ):
        check(
            mutation.get(key) is False,
            f"{key}=false",
        )

    control = config.get(
        "control_policy",
        {},
    )

    for key in (
        "direct_motor_command",
        "direct_encos_command",
        "motor_enable",
        "send_joint_trajectory",
        "modify_system_interface",
    ):
        check(
            control.get(key) is False,
            f"{key}=false",
        )

    real = config.get(
        "real_hardware",
        {},
    )

    check(
        real.get("required") is False,
        "real hardware not required",
    )

    check(
        real.get(
            "hardware_verification_claimed"
        ) is False,
        "hardware verification not claimed",
    )

    print()
    print(
        "============================================================"
    )

    if failures:
        print(
            " LAYER 09-10.25 SELECTED-JOINT TRAJECTORY BUILDER CONTRACT: FAIL"
        )
        print(
            "============================================================"
        )
        print(
            f"FAILURE_COUNT={len(failures)}"
        )
        return 1

    print(
        " LAYER 09-10.25 SELECTED-JOINT TRAJECTORY BUILDER CONTRACT: PASS"
    )
    print(
        "============================================================"
    )

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
