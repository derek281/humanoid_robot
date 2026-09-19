#!/usr/bin/env python3

from pathlib import Path
import sys
import yaml


def main():
    if len(sys.argv) != 2:
        print(
            "Usage: "
            "validate_calibration_transform_engine.py "
            "<calibration-transform-engine.yaml>"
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
        config.get("layer") == "09-10.15",
        "layer identifier correct",
    )

    check(
        config.get("mode") == "software_only",
        "mode = software_only",
    )

    canonical = config.get(
        "canonical_transform",
        {},
    )

    position = canonical.get(
        "position",
        {},
    )

    velocity = canonical.get(
        "velocity",
        {},
    )

    acceleration = canonical.get(
        "acceleration",
        {},
    )

    check(
        position.get("motor_to_ros") ==
        "q_ros = direction_sign * q_motor + zero_offset",
        "position motor-to-ROS equation correct",
    )

    check(
        position.get("ros_to_motor") ==
        "q_motor = direction_sign * (q_ros - zero_offset)",
        "position ROS-to-motor equation correct",
    )

    check(
        velocity.get("motor_to_ros") ==
        "qdot_ros = direction_sign * qdot_motor",
        "velocity motor-to-ROS equation correct",
    )

    check(
        velocity.get("ros_to_motor") ==
        "qdot_motor = direction_sign * qdot_ros",
        "velocity ROS-to-motor equation correct",
    )

    check(
        acceleration.get("motor_to_ros") ==
        "qddot_ros = direction_sign * qddot_motor",
        "acceleration motor-to-ROS equation correct",
    )

    check(
        acceleration.get("ros_to_motor") ==
        "qddot_motor = direction_sign * qddot_ros",
        "acceleration ROS-to-motor equation correct",
    )

    prereq = config.get(
        "transform_prerequisites",
        {},
    )

    check(
        prereq.get("mapping_status") ==
        "MAPPED",
        "mapping prerequisite = MAPPED",
    )

    check(
        set(
            prereq.get(
                "direction_sign",
                {},
            ).get(
                "allowed",
                [],
            )
        ) == {-1, 1},
        "direction_sign exactly {-1,+1}",
    )

    check(
        prereq.get("require_zero_offset")
        is True,
        "zero_offset required",
    )

    check(
        prereq.get("require_joint_identity_match")
        is True,
        "joint identity match required",
    )

    operating = config.get(
        "operating_contract",
        {},
    )

    check(
        set(
            operating.get(
                "accepted_calibration_states",
                [],
            )
        ) ==
        {"VALIDATED", "VERIFIED"},
        "operating contract accepts VALIDATED/VERIFIED",
    )

    check(
        operating.get("validation_state") ==
        "VALID",
        "validation_state must be VALID",
    )

    for key in [
        "require_mechanical_min",
        "require_mechanical_max",
        "require_operating_min",
        "require_operating_max",
    ]:
        check(
            operating.get(key) is True,
            f"{key} enabled",
        )

    ordering = set(
        operating.get(
            "ordering",
            [],
        )
    )

    check(
        ordering ==
        {
            "mechanical_min < mechanical_max",
            "mechanical_min < operating_min",
            "operating_min < operating_max",
            "operating_max < mechanical_max",
        },
        "mechanical/operating ordering contract complete",
    )

    limits = config.get(
        "limit_semantics",
        {},
    )

    check(
        limits.get("coordinate") ==
        "ros_joint_position",
        "limit coordinate = ROS joint position",
    )

    check(
        limits.get("mechanical_limits_inclusive")
        is True,
        "mechanical boundaries inclusive",
    )

    check(
        limits.get("operating_limits_inclusive")
        is True,
        "operating boundaries inclusive",
    )

    check(
        limits.get("implicit_clamping")
        is False,
        "implicit clamping disabled",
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
            "state_only_transform_allowed"
        ) is False,
        "state-only wrist transform prohibited",
    )

    numerical = config.get(
        "numerical_policy",
        {},
    )

    check(
        numerical.get(
            "reject_non_finite_inputs"
        ) is True,
        "non-finite inputs rejected",
    )

    check(
        numerical.get(
            "round_trip_tolerance_rad"
        ) > 0.0,
        "round-trip tolerance > 0",
    )

    mutation = config.get(
        "mutation_policy",
        {},
    )

    check(
        mutation.get(
            "calibration_record_mutation"
        ) is False,
        "calibration record mutation prohibited",
    )

    check(
        mutation.get(
            "calibration_state_mutation"
        ) is False,
        "calibration state mutation prohibited",
    )

    check(
        mutation.get(
            "validation_state_mutation"
        ) is False,
        "validation state mutation prohibited",
    )

    check(
        mutation.get(
            "verification_state_mutation"
        ) is False,
        "verification state mutation prohibited",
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
        "JointTrajectory sending disabled",
    )

    check(
        control.get(
            "modify_ros2_control_system_interface"
        ) is False,
        "SystemInterface modification prohibited in this layer",
    )

    integration = config.get(
        "integration",
        {},
    )

    check(
        integration.get(
            "canonical_engine_for_future_system_interface_integration"
        ) is True,
        "engine designated for future SystemInterface integration",
    )

    check(
        integration.get(
            "system_interface_integration_layer"
        ) == "09-10.16",
        "SystemInterface integration assigned to Layer 09-10.16",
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
            " LAYER 09-10.15 CALIBRATION TRANSFORM ENGINE CONTRACT: FAIL"
        )
        print(
            "============================================================"
        )
        print(
            f"FAILURE_COUNT={len(failures)}"
        )
        return 1

    print(
        " LAYER 09-10.15 CALIBRATION TRANSFORM ENGINE CONTRACT: PASS"
    )
    print(
        "============================================================"
    )

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
