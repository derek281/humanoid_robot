#!/usr/bin/env python3

from pathlib import Path
import sys
import yaml


def main():
    if len(sys.argv) != 2:
        print(
            "Usage: "
            "validate_operating_joint_limit_generation.py "
            "<operating-joint-limit-generation.yaml>"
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
        config.get("layer") == "09-10.14",
        "layer identifier correct",
    )

    check(
        config.get("mode") == "software_only",
        "mode = software_only",
    )

    input_state = config.get(
        "input_state",
        {},
    )

    check(
        input_state.get("calibration_state") ==
        "MAX_LIMIT_CALIBRATED",
        "input state = MAX_LIMIT_CALIBRATED",
    )

    check(
        input_state.get("mapping_status") ==
        "MAPPED",
        "input mapping status = MAPPED",
    )

    check(
        input_state.get("require_mechanical_min")
        is True,
        "mechanical_min prerequisite required",
    )

    check(
        input_state.get("require_mechanical_max")
        is True,
        "mechanical_max prerequisite required",
    )

    check(
        input_state.get("operating_min")
        is None,
        "input operating_min unknown",
    )

    check(
        input_state.get("operating_max")
        is None,
        "input operating_max unknown",
    )

    success = config.get(
        "success_state",
        {},
    )

    check(
        success.get("calibration_state") ==
        "VALIDATED",
        "success state = VALIDATED",
    )

    check(
        success.get("validation_state") ==
        "VALID",
        "success validation_state = VALID",
    )

    check(
        success.get("operating_min_known")
        is True,
        "success operating_min known",
    )

    check(
        success.get("operating_max_known")
        is True,
        "success operating_max known",
    )

    generation = config.get(
        "generation",
        {},
    )

    check(
        generation.get("persisted_coordinate") ==
        "ros_joint_position",
        "operating limits persisted in ROS coordinates",
    )

    check(
        generation.get("persisted_unit") ==
        "rad",
        "operating limit unit = rad",
    )

    equations = generation.get(
        "equations",
        {},
    )

    check(
        equations.get("operating_min") ==
        "mechanical_min + lower_margin_rad",
        "operating_min equation correct",
    )

    check(
        equations.get("operating_max") ==
        "mechanical_max - upper_margin_rad",
        "operating_max equation correct",
    )

    margin = config.get(
        "margin_policy",
        {},
    )

    check(
        margin.get("source") ==
        "explicit_runtime_configuration",
        "margin source is explicit runtime configuration",
    )

    check(
        margin.get(
            "implicit_production_default_allowed"
        ) is False,
        "implicit production margin prohibited",
    )

    check(
        margin.get("require_finite_margins")
        is True,
        "finite margins required",
    )

    check(
        margin.get("require_positive_lower_margin")
        is True,
        "positive lower margin required",
    )

    check(
        margin.get("require_positive_upper_margin")
        is True,
        "positive upper margin required",
    )

    virtual_values = margin.get(
        "virtual_test_values",
        {},
    )

    check(
        virtual_values.get("lower_margin_rad") > 0.0,
        "virtual lower margin > 0",
    )

    check(
        virtual_values.get("upper_margin_rad") > 0.0,
        "virtual upper margin > 0",
    )

    range_policy = config.get(
        "range_policy",
        {},
    )

    check(
        range_policy.get(
            "require_mechanical_max_greater_than_mechanical_min"
        ) is True,
        "mechanical max > min prerequisite required",
    )

    containment = set(
        range_policy.get(
            "strict_containment",
            [],
        )
    )

    check(
        containment ==
        {
            "mechanical_min < operating_min",
            "operating_min < operating_max",
            "operating_max < mechanical_max",
        },
        "strict operating-limit containment required",
    )

    check(
        range_policy.get(
            "minimum_operating_range_rad"
        ) > 0.0,
        "minimum operating range > 0",
    )

    zero = config.get(
        "zero_prerequisite",
        {},
    )

    check(
        zero.get("validate_zero_contract")
        is True,
        "zero prerequisite validation enabled",
    )

    mapping = config.get(
        "mapping_guard",
        {},
    )

    check(
        mapping.get("require_bus_name")
        is True,
        "bus_name mapping guard enabled",
    )

    check(
        mapping.get("require_motor_id")
        is True,
        "motor_id mapping guard enabled",
    )

    check(
        mapping.get("require_virtual_motor_present")
        is True,
        "virtual motor presence guard enabled",
    )

    check(
        mapping.get("require_joint_identity_match")
        is True,
        "joint identity guard enabled",
    )

    joint_contract = config.get(
        "joint_contract",
        {},
    )

    check(
        joint_contract.get("command_joint_count")
        == 23,
        "command_joint_count = 23",
    )

    check(
        joint_contract.get(
            "state_only_generation_allowed"
        ) is False,
        "state-only operating-limit generation rejected",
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
        ) ==
        {
            "operating_min",
            "operating_max",
            "calibration_state",
            "validation_state",
        },
        "successful mutation limited to operating limits and validation state",
    )

    check(
        mutation.get("failure_mutates_record")
        is False,
        "failed generation does not mutate record",
    )

    control = config.get(
        "control_policy",
        {},
    )

    check(
        control.get("direct_motor_command")
        is False,
        "direct motor command disabled",
    )

    check(
        control.get("direct_encos_command")
        is False,
        "direct ENCOS command disabled",
    )

    check(
        control.get("send_joint_trajectory")
        is False,
        "no JointTrajectory sent",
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
        persistence.get("planned_layer") ==
        "09-10.17",
        "persistence assigned to Layer 09-10.17",
    )

    real = config.get(
        "real_hardware",
        {},
    )

    check(
        real.get("required")
        is False,
        "real hardware not required",
    )

    check(
        real.get(
            "production_operating_margins_known"
        ) is False,
        "production operating margins remain unknown",
    )

    check(
        real.get(
            "hardware_operating_limits_claimed"
        ) is False,
        "hardware operating limits not claimed",
    )

    check(
        real.get("hardware_verified")
        is False,
        "hardware_verified = false",
    )

    print()
    print(
        "============================================================"
    )

    if failures:
        print(
            " LAYER 09-10.14 OPERATING JOINT-LIMIT GENERATION CONTRACT: FAIL"
        )
        print(
            "============================================================"
        )
        print(
            f"FAILURE_COUNT={len(failures)}"
        )
        return 1

    print(
        " LAYER 09-10.14 OPERATING JOINT-LIMIT GENERATION CONTRACT: PASS"
    )
    print(
        "============================================================"
    )

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
