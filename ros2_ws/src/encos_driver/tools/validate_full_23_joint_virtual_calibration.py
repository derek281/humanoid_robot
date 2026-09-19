#!/usr/bin/env python3

from pathlib import Path
import sys
import yaml


EXPECTED_OPERATIONS = [
    "MAP",
    "CALIBRATE_DIRECTION",
    "CALIBRATE_ZERO",
    "CAPTURE_MINIMUM_LIMIT",
    "CAPTURE_MAXIMUM_LIMIT",
    "GENERATE_OPERATING_LIMITS",
    "VALIDATE",
]


EXPECTED_CAN0 = [
    [1, "left_ankle_pitch_joint"],
    [2, "left_ankle_roll_joint"],
    [3, "left_elbow_joint"],
    [4, "left_hip_pitch_joint"],
    [5, "left_hip_roll_joint"],
    [6, "left_hip_yaw_joint"],
    [7, "left_knee_joint"],
    [8, "left_shoulder_pitch_joint"],
    [9, "left_shoulder_roll_joint"],
    [10, "left_shoulder_yaw_joint"],
    [11, "neck_pitch_joint"],
    [12, "neck_yaw_joint"],
]


EXPECTED_CAN1 = [
    [1, "right_ankle_pitch_joint"],
    [2, "right_ankle_roll_joint"],
    [3, "right_elbow_joint"],
    [4, "right_hip_pitch_joint"],
    [5, "right_hip_roll_joint"],
    [6, "right_hip_yaw_joint"],
    [7, "right_knee_joint"],
    [8, "right_shoulder_pitch_joint"],
    [9, "right_shoulder_roll_joint"],
    [10, "right_shoulder_yaw_joint"],
    [11, "waist_yaw_joint"],
]


def main():
    if len(sys.argv) != 2:
        return 2

    data = yaml.safe_load(
        Path(
            sys.argv[1]
        ).read_text(
            encoding="utf-8"
        )
    )

    failures = []

    def check(
        condition,
        message,
    ):
        if condition:
            print(
                "PASS:",
                message,
            )
        else:
            print(
                "FAIL:",
                message,
            )
            failures.append(
                message
            )

    check(
        data.get(
            "schema_version"
        ) == 1,
        "schema_version == 1",
    )

    check(
        data.get(
            "layer"
        ) == "09-10.32",
        "layer identifier correct",
    )

    check(
        data.get(
            "mode"
        ) == "software_only",
        "mode = software_only",
    )

    scope = data.get(
        "scope",
        {},
    )

    check(
        scope.get(
            "command_joint_count"
        ) == 23,
        "command joint count = 23",
    )

    check(
        scope.get(
            "state_joint_count"
        ) == 25,
        "state joint count = 25",
    )

    check(
        scope.get(
            "operation_count_per_joint"
        ) == 7,
        "operation count per joint = 7",
    )

    check(
        scope.get(
            "total_apply_step_operations"
        ) == 161,
        "total ApplyCalibrationStep operations = 161",
    )

    check(
        scope.get(
            "qualification_session_binding"
        ) == "UNBOUND",
        "qualification uses unbound session",
    )

    check(
        data.get(
            "state_only_joints"
        ) == [
            "left_wrist_yaw_joint",
            "right_wrist_yaw_joint",
        ],
        "exact state-only wrists defined",
    )

    check(
        data.get(
            "state_only_calibration_allowed"
        ) is False,
        "state-only wrist calibration rejected",
    )

    topology = data.get(
        "virtual_topology",
        {},
    )

    check(
        topology.get(
            "bus_count"
        ) == 2,
        "virtual bus count = 2",
    )

    check(
        topology.get(
            "virtual_can0",
            {},
        ).get(
            "expected_motor_count"
        ) == 12,
        "virtual_can0 count = 12",
    )

    check(
        topology.get(
            "virtual_can0",
            {},
        ).get(
            "motors"
        ) == EXPECTED_CAN0,
        "virtual_can0 topology exact",
    )

    check(
        topology.get(
            "virtual_can1",
            {},
        ).get(
            "expected_motor_count"
        ) == 11,
        "virtual_can1 count = 11",
    )

    check(
        topology.get(
            "virtual_can1",
            {},
        ).get(
            "motors"
        ) == EXPECTED_CAN1,
        "virtual_can1 topology exact",
    )

    workflow = data.get(
        "workflow",
        {},
    )

    check(
        workflow.get(
            "ordered_operations"
        ) == EXPECTED_OPERATIONS,
        "seven-stage workflow exact",
    )

    check(
        workflow.get(
            "per_joint_final_calibration_state"
        ) == "VERIFIED",
        "per-joint final calibration state = VERIFIED",
    )

    check(
        workflow.get(
            "per_joint_final_validation_state"
        ) == "VALID",
        "per-joint final validation state = VALID",
    )

    check(
        workflow.get(
            "per_joint_final_verification_state"
        ) == "VIRTUAL_VERIFIED",
        "per-joint final verification state = VIRTUAL_VERIFIED",
    )

    acceptance = data.get(
        "acceptance",
        {},
    )

    expected_23 = (
        "mapped_joint_count",
        "direction_calibrated_joint_count",
        "zero_calibrated_joint_count",
        "min_limit_calibrated_joint_count",
        "max_limit_calibrated_joint_count",
        "validated_joint_count",
        "verified_joint_count",
        "virtual_verified_joint_count",
    )

    for field in expected_23:
        check(
            acceptance.get(
                field
            ) == 23,
            f"{field}=23",
        )

    check(
        acceptance.get(
            "hardware_verified_joint_count"
        ) == 0,
        "hardware_verified_joint_count=0",
    )

    check(
        acceptance.get(
            "error_joint_count"
        ) == 0,
        "error_joint_count=0",
    )

    check(
        acceptance.get(
            "database_hardware_verified"
        ) is False,
        "database hardware_verified=false",
    )

    runtime = data.get(
        "runtime",
        {},
    )

    check(
        runtime.get(
            "apply_step_dispatch_layer"
        ) == "09-10.31",
        "runtime reuses Layer 09-10.31 dispatch",
    )

    check(
        runtime.get(
            "unbound_session_can_target_all_command_joints"
        ) is True,
        "unbound session can target all 23 command joints",
    )

    authorization = data.get(
        "authorization_policy",
        {},
    )

    check(
        authorization.get(
            "policy"
        ) == "JOINT_LIMIT_ONLY",
        "authorization remains JOINT_LIMIT_ONLY",
    )

    check(
        authorization.get(
            "only_authorization_input"
        ) == ["joint_limit_ok"],
        "joint_limit_ok remains only authorization input",
    )

    for field in (
        "estop_used_as_software_authorization",
        "fall_used_as_software_authorization",
        "thermal_used_as_software_authorization",
    ):
        check(
            authorization.get(
                field
            ) is False,
            f"{field}=false",
        )

    command = data.get(
        "command_policy",
        {},
    )

    for field in (
        "direct_motor_command",
        "direct_encos_command",
        "direct_joint_trajectory_publish",
        "live_public_action_goal_sent",
        "live_internal_jtc_goal_sent",
    ):
        check(
            command.get(
                field
            ) is False,
            f"{field}=false",
        )

    hardware = data.get(
        "hardware_policy",
        {},
    )

    check(
        hardware.get(
            "real_hardware_required"
        ) is False,
        "real hardware not required",
    )

    check(
        hardware.get(
            "hardware_verification_claimed"
        ) is False,
        "hardware verification not claimed",
    )

    check(
        data.get(
            "next_layer",
            {},
        ).get(
            "id"
        ) == "09-10.33",
        "next layer = 09-10.33",
    )

    print()
    print(
        "============================================================"
    )

    if failures:
        print(
            " LAYER 09-10.32 FULL 23-JOINT VIRTUAL CONTRACT: FAIL"
        )
        print(
            "============================================================"
        )
        print(
            f"FAILURE_COUNT={len(failures)}"
        )
        return 1

    print(
        " LAYER 09-10.32 FULL 23-JOINT VIRTUAL CONTRACT: PASS"
    )
    print(
        "============================================================"
    )

    return 0


if __name__ == "__main__":
    raise SystemExit(
        main()
    )
