#!/usr/bin/env python3

from pathlib import Path
import sys

import yaml


def main():
    if len(sys.argv) != 3:
        print(
            "Usage: "
            "validate_motor_mapping_calibration.py "
            "<mapping-contract.yaml> "
            "<virtual-motor-backend.yaml>"
        )

        return 2


    contract_path = Path(
        sys.argv[1]
    )

    backend_path = Path(
        sys.argv[2]
    )


    contract = yaml.safe_load(
        contract_path.read_text(
            encoding="utf-8"
        )
    )


    backend = yaml.safe_load(
        backend_path.read_text(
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
        contract.get(
            "schema_version"
        ) == 1,
        "schema_version == 1",
    )


    check(
        contract.get(
            "layer"
        ) == "09-10.09",
        "layer identifier correct",
    )


    input_state = contract.get(
        "input_state",
        {},
    )


    check(
        input_state.get(
            "calibration_state"
        ) == "NOT_MAPPED",
        "input calibration state = NOT_MAPPED",
    )


    check(
        input_state.get(
            "mapping_status"
        ) == "UNMAPPED",
        "input mapping status = UNMAPPED",
    )


    success_state = contract.get(
        "success_state",
        {},
    )


    check(
        success_state.get(
            "calibration_state"
        ) == "MAPPED",
        "success calibration state = MAPPED",
    )


    check(
        success_state.get(
            "mapping_status"
        ) == "MAPPED",
        "success mapping status = MAPPED",
    )


    joint_contract = contract.get(
        "joint_contract",
        {},
    )


    check(
        joint_contract.get(
            "command_joint_count"
        ) == 23,
        "command joint count = 23",
    )


    check(
        set(
            joint_contract.get(
                "state_only_joints",
                [],
            )
        )
        ==
        {
            "left_wrist_yaw_joint",
            "right_wrist_yaw_joint",
        },
        "two wrist-yaw state-only joints defined",
    )


    check(
        joint_contract.get(
            "state_only_mapping_allowed"
        ) is False,
        "state-only joint mapping prohibited",
    )


    discovery = contract.get(
        "virtual_discovery",
        {},
    )


    check(
        discovery.get(
            "enabled"
        ) is True,
        "virtual discovery enabled",
    )


    check(
        discovery.get(
            "require_discovered_joint_match"
        ) is True,
        "virtual discovered identity must match selected joint",
    )


    duplicate = contract.get(
        "duplicate_policy",
        {},
    )


    check(
        duplicate.get(
            "duplicate_joint_allowed"
        ) is False,
        "duplicate joint mapping prohibited",
    )


    check(
        duplicate.get(
            "duplicate_address_allowed"
        ) is False,
        "duplicate motor address prohibited",
    )


    invalid = contract.get(
        "invalid_mapping_policy",
        {},
    )


    check(
        invalid.get(
            "mutate_record"
        ) is False,
        "failed mapping must not mutate record",
    )


    persistence = contract.get(
        "persistence",
        {},
    )


    check(
        persistence.get(
            "implemented_in_this_layer"
        ) is False,
        "persistence intentionally deferred",
    )


    check(
        persistence.get(
            "planned_layer"
        ) == "09-10.17",
        "persistence assigned to Layer 09-10.17",
    )


    control = contract.get(
        "control_policy",
        {},
    )


    check(
        control.get(
            "send_motor_command"
        ) is False,
        "mapping sends no motor command",
    )


    check(
        control.get(
            "send_joint_trajectory"
        ) is False,
        "mapping sends no trajectory",
    )


    check(
        control.get(
            "modify_ros2_control_system_interface"
        ) is False,
        "SystemInterface modification prohibited",
    )


    check(
        contract.get(
            "hardware_verification_claimed"
        ) is False,
        "hardware verification not claimed",
    )


    motors = backend.get(
        "motors",
        []
    )


    check(
        len(motors) == 23,
        "virtual backend contains 23 motors",
    )


    addresses = {
        (
            motor.get(
                "bus_name"
            ),
            motor.get(
                "motor_id"
            ),
        )
        for motor in motors
    }


    check(
        len(addresses) == 23,
        "23 unique virtual mapping addresses",
    )


    print()
    print(
        "============================================================"
    )


    if failures:
        print(
            " LAYER 09-10.09 MOTOR MAPPING CONTRACT: FAIL"
        )

        print(
            "============================================================"
        )

        print(
            f"FAILURE_COUNT={len(failures)}"
        )

        return 1


    print(
        " LAYER 09-10.09 MOTOR MAPPING CONTRACT: PASS"
    )

    print(
        "============================================================"
    )


    return 0


if __name__ == "__main__":
    raise SystemExit(
        main()
    )
