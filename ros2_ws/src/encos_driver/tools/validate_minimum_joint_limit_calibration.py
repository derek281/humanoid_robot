#!/usr/bin/env python3

from pathlib import Path
import sys
import yaml


def main():
    if len(sys.argv) != 2:
        print(
            "Usage: "
            "validate_minimum_joint_limit_calibration.py "
            "<minimum-joint-limit-calibration.yaml>"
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
        ) == "09-10.12",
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
        ) ==
        "ZERO_CALIBRATED",
        "input state = ZERO_CALIBRATED",
    )


    check(
        input_state.get(
            "mapping_status"
        ) ==
        "MAPPED",
        "input mapping status = MAPPED",
    )


    allowed_direction = (
        input_state.get(
            "direction_sign",
            {}
        ).get(
            "allowed",
            []
        )
    )


    check(
        set(
            allowed_direction
        ) ==
        {-1, 1},
        "input direction_sign exactly {-1,+1}",
    )


    check(
        input_state.get(
            "require_encoder_zero"
        ) is True,
        "encoder_zero prerequisite required",
    )


    check(
        input_state.get(
            "require_ros_zero"
        ) is True,
        "ros_zero prerequisite required",
    )


    check(
        input_state.get(
            "require_zero_offset"
        ) is True,
        "zero_offset prerequisite required",
    )


    check(
        input_state.get(
            "mechanical_min"
        ) is None,
        "input mechanical_min is unknown",
    )


    check(
        input_state.get(
            "mechanical_max"
        ) is None,
        "input mechanical_max is unknown",
    )


    success = config.get(
        "success_state",
        {},
    )


    check(
        success.get(
            "calibration_state"
        ) ==
        "MIN_LIMIT_CALIBRATED",
        "success state = MIN_LIMIT_CALIBRATED",
    )


    check(
        success.get(
            "mechanical_min_known"
        ) is True,
        "success mechanical_min known",
    )


    check(
        success.get(
            "mechanical_max_known"
        ) is False,
        "success mechanical_max still unknown",
    )


    definition = config.get(
        "limit_definition",
        {},
    )


    check(
        definition.get(
            "persisted_coordinate"
        ) ==
        "ros_joint_position",
        "mechanical_min persisted in ROS coordinate",
    )


    check(
        definition.get(
            "persisted_unit"
        ) ==
        "rad",
        "mechanical_min unit = rad",
    )


    expression = (
        definition.get(
            "transform",
            {}
        ).get(
            "expression"
        )
    )


    check(
        expression ==
        "mechanical_min = direction_sign * measured_motor_position_rad + zero_offset",
        "minimum transform equation correct",
    )


    inverse_expression = (
        definition.get(
            "inverse_transform",
            {}
        ).get(
            "expression"
        )
    )


    check(
        inverse_expression ==
        "measured_motor_position_rad = direction_sign * (mechanical_min - zero_offset)",
        "minimum inverse transform equation correct",
    )


    observation = config.get(
        "observation_contract",
        {},
    )


    check(
        observation.get(
            "measured_motor_position_unit"
        ) ==
        "rad",
        "motor observation unit = rad",
    )


    check(
        observation.get(
            "require_finite_motor_position"
        ) is True,
        "finite motor observation required",
    )


    check(
        observation.get(
            "require_finite_transformed_limit"
        ) is True,
        "finite transformed limit required",
    )


    zero_prerequisite = config.get(
        "zero_prerequisite",
        {},
    )


    check(
        zero_prerequisite.get(
            "validate_zero_contract"
        ) is True,
        "zero contract validation enabled",
    )


    check(
        zero_prerequisite.get(
            "equation"
        ) ==
        "ros_zero = direction_sign * encoder_zero + zero_offset",
        "zero prerequisite equation correct",
    )


    mapping_guard = config.get(
        "mapping_guard",
        {},
    )


    check(
        mapping_guard.get(
            "require_bus_name"
        ) is True,
        "bus_name mapping guard enabled",
    )


    check(
        mapping_guard.get(
            "require_motor_id"
        ) is True,
        "motor_id mapping guard enabled",
    )


    check(
        mapping_guard.get(
            "require_virtual_motor_present"
        ) is True,
        "virtual motor presence guard enabled",
    )


    check(
        mapping_guard.get(
            "require_joint_identity_match"
        ) is True,
        "joint identity guard enabled",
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
        "state-only minimum calibration rejected",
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
            "mechanical_min",
            "calibration_state",
        },
        "successful mutation limited to minimum and state",
    )


    check(
        mutation.get(
            "failure_mutates_record"
        ) is False,
        "failed calibration does not mutate record",
    )


    ordering = config.get(
        "ordering_policy",
        {},
    )


    check(
        ordering.get(
            "compare_against_mechanical_max_in_this_layer"
        ) is False,
        "max comparison deferred",
    )


    check(
        ordering.get(
            "mechanical_max_expected_unknown"
        ) is True,
        "mechanical_max expected unknown",
    )


    check(
        ordering.get(
            "full_min_max_order_validation_layer"
        ) ==
        "09-10.13",
        "min/max ordering assigned to Layer 09-10.13",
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
        ) ==
        "09-10.25",
        "trajectory builder assigned to Layer 09-10.25",
    )


    check(
        control.get(
            "future_jtc_integration_layer"
        ) ==
        "09-10.26",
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
        ) ==
        "09-10.17",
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
            "hardware_minimum_limit_claimed"
        ) is False,
        "real hardware minimum limit not claimed",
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
            " LAYER 09-10.12 MINIMUM JOINT-LIMIT CALIBRATION CONTRACT: FAIL"
        )

        print(
            "============================================================"
        )

        print(
            f"FAILURE_COUNT={len(failures)}"
        )

        return 1


    print(
        " LAYER 09-10.12 MINIMUM JOINT-LIMIT CALIBRATION CONTRACT: PASS"
    )

    print(
        "============================================================"
    )


    return 0


if __name__ == "__main__":
    raise SystemExit(
        main()
    )
