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


EXPECTED_STATE_ONLY = {
    "left_wrist_yaw_joint",
    "right_wrist_yaw_joint",
}


def main():
    if len(sys.argv) != 2:
        print(
            "Usage: "
            "validate_bumpless_calibration_command_initialization.py "
            "<bumpless_calibration_command_initialization.yaml>"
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
        config.get("layer") == "09-10.24",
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
        dependencies.get("safety_layer") ==
        "09-10.23",
        "safety dependency = 09-10.23",
    )

    check(
        dependencies.get(
            "software_authorization_policy"
        ) == "JOINT_LIMIT_ONLY",
        "authorization policy remains JOINT_LIMIT_ONLY",
    )

    state = config.get(
        "state_contract",
        {},
    )

    check(
        state.get(
            "expected_state_joint_count"
        ) == 25,
        "state joint count = 25",
    )

    check(
        state.get(
            "expected_command_joint_count"
        ) == 23,
        "command joint count = 23",
    )

    check(
        state.get(
            "mapping_policy"
        ) == "NAME_BASED",
        "mapping policy = NAME_BASED",
    )

    check(
        state.get(
            "incoming_array_order_authoritative"
        ) is False,
        "incoming array order is not authoritative",
    )

    check(
        state.get(
            "command_joint_order"
        ) == EXPECTED_COMMAND_ORDER,
        "canonical 23-joint command order correct",
    )

    check(
        set(
            state.get(
                "state_only_joints",
                [],
            )
        ) == EXPECTED_STATE_ONLY,
        "exact two wrist-yaw state-only joints defined",
    )

    check(
        len(
            state.get(
                "state_joint_order",
                [],
            )
        ) == 25,
        "state-joint order contains 25 names",
    )

    initialization = config.get(
        "initialization",
        {},
    )

    check(
        initialization.get(
            "invariant"
        ) == "q_ref[j] = q_actual[j]",
        "bumpless invariant is q_ref=q_actual",
    )

    check(
        initialization.get(
            "applies_to_command_joint_count"
        ) == 23,
        "bumpless invariant applies to 23 command joints",
    )

    check(
        initialization.get(
            "selected_joint_delta_applied_in_this_layer"
        ) is False,
        "no selected-joint delta in Layer 09-10.24",
    )

    check(
        initialization.get(
            "velocity_reference_initialized_to_zero"
        ) is True,
        "qdot_ref initializes to zero",
    )

    check(
        initialization.get(
            "acceleration_reference_initialized_to_zero"
        ) is True,
        "qddot_ref initializes to zero",
    )

    validation = config.get(
        "input_validation",
        {},
    )

    for key in (
        "names_and_positions_same_length",
        "duplicate_joint_names_rejected",
        "unknown_joint_names_rejected",
        "missing_state_joint_rejected",
        "missing_command_joint_rejected",
        "nonfinite_command_position_rejected",
        "state_only_wrist_position_required_finite",
    ):
        check(
            validation.get(key) is True,
            f"{key}=true",
        )

    check(
        validation.get(
            "exact_state_joint_count_required"
        ) == 25,
        "exactly 25 state joints required",
    )

    output = config.get(
        "output",
        {},
    )

    check(
        output.get("q_ref_count") == 23,
        "q_ref count = 23",
    )

    check(
        output.get("qdot_ref_count") == 23,
        "qdot_ref count = 23",
    )

    check(
        output.get("qddot_ref_count") == 23,
        "qddot_ref count = 23",
    )

    check(
        output.get(
            "output_order"
        ) == "command_joint_order",
        "output order = command_joint_order",
    )

    check(
        output.get(
            "q_ref_equals_current_state_by_name"
        ) is True,
        "q_ref is copied from measured state by name",
    )

    bumpless = config.get(
        "bumpless_policy",
        {},
    )

    check(
        bumpless.get(
            "previous_command_reference_not_used_as_initializer"
        ) is True,
        "previous command reference is not initializer",
    )

    check(
        bumpless.get(
            "zero_pose_not_used_as_initializer"
        ) is True,
        "zero pose is not initializer",
    )

    check(
        bumpless.get(
            "nominal_pose_not_used_as_initializer"
        ) is True,
        "nominal pose is not initializer",
    )

    check(
        bumpless.get(
            "latest_measured_joint_state_is_initializer"
        ) is True,
        "latest measured joint state is initializer",
    )

    handoff = config.get(
        "handoff",
        {},
    )

    check(
        handoff.get(
            "selected_joint_trajectory_builder_layer"
        ) == "09-10.25",
        "trajectory builder = Layer 09-10.25",
    )

    check(
        handoff.get(
            "jtc_integration_layer"
        ) == "09-10.26",
        "JTC integration = Layer 09-10.26",
    )

    check(
        handoff.get(
            "runtime_node_layer"
        ) == "09-10.27",
        "runtime node = Layer 09-10.27",
    )

    mutation = config.get(
        "mutation_policy",
        {},
    )

    for key in (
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
            " LAYER 09-10.24 BUMPLESS INITIALIZATION CONTRACT: FAIL"
        )
        print(
            "============================================================"
        )
        print(
            f"FAILURE_COUNT={len(failures)}"
        )
        return 1

    print(
        " LAYER 09-10.24 BUMPLESS INITIALIZATION CONTRACT: PASS"
    )
    print(
        "============================================================"
    )

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
