#!/usr/bin/env python3

from pathlib import Path
import sys
import yaml


def main():
    if len(sys.argv) != 2:
        print(
            "Usage: "
            "validate_direction_calibration.py "
            "<direction-calibration.yaml>"
        )

        return 2


    path = Path(
        sys.argv[1]
    )


    config = yaml.safe_load(
        path.read_text(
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
                f"PASS: {message}"
            )
        else:
            print(
                f"FAIL: {message}"
            )

            failures.append(
                message
            )


    check(
        config.get(
            "schema_version"
        ) == 1,
        "schema_version == 1",
    )


    check(
        config.get(
            "layer"
        ) == "09-10.10",
        "layer identifier correct",
    )


    check(
        config.get(
            "mode"
        ) == "software_only",
        "mode = software_only",
    )


    input_state = config.get(
        "input_state",
        {},
    )


    check(
        input_state.get(
            "calibration_state"
        ) == "MAPPED",
        "input calibration state = MAPPED",
    )


    check(
        input_state.get(
            "mapping_status"
        ) == "MAPPED",
        "input mapping status = MAPPED",
    )


    check(
        input_state.get(
            "direction_sign"
        ) is None,
        "input direction is unknown",
    )


    success = config.get(
        "success_state",
        {},
    )


    check(
        success.get(
            "calibration_state"
        ) ==
        "DIRECTION_CALIBRATED",
        "success state = DIRECTION_CALIBRATED",
    )


    allowed = (
        success.get(
            "direction_sign",
            {}
        ).get(
            "allowed",
            []
        )
    )


    check(
        set(allowed) ==
        {-1, 1},
        "direction_sign allowed values are exactly {-1,+1}",
    )


    definition = config.get(
        "direction_definition",
        {},
    )


    inference = definition.get(
        "inference",
        {},
    )


    check(
        inference.get(
            "same_sign_result"
        ) == 1,
        "same-sign displacement -> +1",
    )


    check(
        inference.get(
            "opposite_sign_result"
        ) == -1,
        "opposite-sign displacement -> -1",
    )


    observations = config.get(
        "observation_contract",
        {},
    )


    check(
        observations.get(
            "minimum_sample_count"
        ) >= 3,
        "minimum sample count >= 3",
    )


    check(
        observations.get(
            "minimum_reference_delta_rad",
            0.0
        ) > 0.0,
        "reference movement threshold > 0",
    )


    check(
        observations.get(
            "minimum_motor_delta_rad",
            0.0
        ) > 0.0,
        "motor movement threshold > 0",
    )


    check(
        observations.get(
            "require_finite_values"
        ) is True,
        "finite observations required",
    )


    check(
        observations.get(
            "require_consistent_sign"
        ) is True,
        "consistent sample sign required",
    )


    guard = config.get(
        "mapping_guard",
        {},
    )


    check(
        guard.get(
            "require_bus_name"
        ) is True,
        "bus_name mapping guard enabled",
    )


    check(
        guard.get(
            "require_motor_id"
        ) is True,
        "motor_id mapping guard enabled",
    )


    check(
        guard.get(
            "require_virtual_motor_present"
        ) is True,
        "virtual motor presence guard enabled",
    )


    check(
        guard.get(
            "require_joint_identity_match"
        ) is True,
        "joint identity match guard enabled",
    )


    joint_contract = config.get(
        "joint_contract",
        {},
    )


    check(
        joint_contract.get(
            "command_joint_count"
        ) == 23,
        "command_joint_count = 23",
    )


    check(
        joint_contract.get(
            "state_only_calibration_allowed"
        ) is False,
        "state-only calibration rejected",
    )


    mutation = config.get(
        "mutation_policy",
        {},
    )


    check(
        set(
            mutation.get(
                "successful_write",
                [],
            )
        )
        ==
        {
            "direction_sign",
            "calibration_state",
        },
        "successful mutation limited to direction and state",
    )


    check(
        mutation.get(
            "failure_mutates_record"
        ) is False,
        "failed calibration does not mutate record",
    )


    control = config.get(
        "control_policy",
        {},
    )


    check(
        control.get(
            "direct_motor_command"
        ) is False,
        "direct motor command disabled",
    )


    check(
        control.get(
            "direct_encos_command"
        ) is False,
        "direct ENCOS command disabled",
    )


    check(
        control.get(
            "send_joint_trajectory"
        ) is False,
        "this layer sends no JointTrajectory",
    )


    check(
        control.get(
            "future_trajectory_builder_layer"
        ) == "09-10.25",
        "trajectory builder assigned to Layer 09-10.25",
    )


    check(
        control.get(
            "future_jtc_integration_layer"
        ) == "09-10.26",
        "JTC integration assigned to Layer 09-10.26",
    )


    check(
        control.get(
            "modify_ros2_control_system_interface"
        ) is False,
        "SystemInterface modification prohibited",
    )


    persistence = config.get(
        "persistence",
        {},
    )


    check(
        persistence.get(
            "implemented_in_this_layer"
        ) is False,
        "persistence deferred",
    )


    check(
        persistence.get(
            "planned_layer"
        ) == "09-10.17",
        "persistence assigned to Layer 09-10.17",
    )


    real = config.get(
        "real_hardware",
        {},
    )


    check(
        real.get(
            "required"
        ) is False,
        "real hardware not required",
    )


    check(
        real.get(
            "hardware_direction_claimed"
        ) is False,
        "real hardware direction not claimed",
    )


    check(
        real.get(
            "hardware_verified"
        ) is False,
        "hardware_verified = false",
    )


    print()
    print(
        "============================================================"
    )


    if failures:
        print(
            " LAYER 09-10.10 DIRECTION CALIBRATION CONTRACT: FAIL"
        )

        print(
            "============================================================"
        )

        print(
            f"FAILURE_COUNT={len(failures)}"
        )

        return 1


    print(
        " LAYER 09-10.10 DIRECTION CALIBRATION CONTRACT: PASS"
    )

    print(
        "============================================================"
    )


    return 0


if __name__ == "__main__":
    raise SystemExit(
        main()
    )
