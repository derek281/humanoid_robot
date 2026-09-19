#!/usr/bin/env python3

from pathlib import Path
import sys
import yaml


def main():
    if len(sys.argv) != 2:
        print(
            "Usage: "
            "validate_mechanical_zero_calibration.py "
            "<mechanical-zero-calibration.yaml>"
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
        ) == "09-10.11",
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
        "DIRECTION_CALIBRATED",
        "input state = DIRECTION_CALIBRATED",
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
            "encoder_zero"
        ) is None,
        "input encoder_zero is unknown",
    )


    check(
        input_state.get(
            "ros_zero"
        ) is None,
        "input ros_zero is unknown",
    )


    check(
        input_state.get(
            "zero_offset"
        ) is None,
        "input zero_offset is unknown",
    )


    success = config.get(
        "success_state",
        {},
    )


    check(
        success.get(
            "calibration_state"
        ) ==
        "ZERO_CALIBRATED",
        "success state = ZERO_CALIBRATED",
    )


    zero_definition = config.get(
        "zero_definition",
        {},
    )


    equations = zero_definition.get(
        "calibration_equations",
        {},
    )


    check(
        equations.get(
            "zero_offset"
        ) ==
        "ros_zero - direction_sign * encoder_zero",
        "zero offset equation correct",
    )


    observation = config.get(
        "observation_contract",
        {},
    )


    check(
        observation.get(
            "measured_motor_position_unit"
        ) == "rad",
        "encoder zero unit = rad",
    )


    check(
        observation.get(
            "desired_ros_reference_unit"
        ) == "rad",
        "ROS zero unit = rad",
    )


    check(
        observation.get(
            "require_finite_encoder_zero"
        ) is True,
        "finite encoder zero required",
    )


    check(
        observation.get(
            "require_finite_ros_zero"
        ) is True,
        "finite ROS zero required",
    )


    check(
        observation.get(
            "default_ros_zero_rad"
        ) == 0.0,
        "default ROS zero = 0 rad",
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


    direction_guard = config.get(
        "direction_guard",
        {},
    )


    check(
        direction_guard.get(
            "require_direction_calibrated"
        ) is True,
        "direction calibration prerequisite enabled",
    )


    check(
        set(
            direction_guard.get(
                "allowed_direction_signs",
                [],
            )
        ) ==
        {-1, 1},
        "direction guard permits only {-1,+1}",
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
        "state-only zero calibration rejected",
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
            "encoder_zero",
            "ros_zero",
            "zero_offset",
            "calibration_state",
        },
        "successful mutation limited to zero fields and state",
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
            "hardware_zero_claimed"
        ) is False,
        "real hardware zero not claimed",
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
            " LAYER 09-10.11 MECHANICAL ZERO CALIBRATION CONTRACT: FAIL"
        )

        print(
            "============================================================"
        )

        print(
            f"FAILURE_COUNT={len(failures)}"
        )

        return 1


    print(
        " LAYER 09-10.11 MECHANICAL ZERO CALIBRATION CONTRACT: PASS"
    )

    print(
        "============================================================"
    )


    return 0


if __name__ == "__main__":
    raise SystemExit(
        main()
    )
