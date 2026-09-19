#!/usr/bin/env python3

from pathlib import Path
import sys

try:
    import yaml
except Exception as exc:
    print(
        f"FAIL: PyYAML unavailable: {exc}"
    )
    raise SystemExit(2)


EXPECTED_SEQUENCE = [
    "UNINITIALIZED",
    "NOT_MAPPED",
    "MAPPED",
    "DIRECTION_CALIBRATED",
    "ZERO_CALIBRATED",
    "MIN_LIMIT_CALIBRATED",
    "MAX_LIMIT_CALIBRATED",
    "VALIDATED",
    "VERIFIED",
]


EXPECTED_FORWARD = {
    "UNINITIALIZED": [
        "NOT_MAPPED",
    ],

    "NOT_MAPPED": [
        "MAPPED",
    ],

    "MAPPED": [
        "DIRECTION_CALIBRATED",
    ],

    "DIRECTION_CALIBRATED": [
        "ZERO_CALIBRATED",
    ],

    "ZERO_CALIBRATED": [
        "MIN_LIMIT_CALIBRATED",
    ],

    "MIN_LIMIT_CALIBRATED": [
        "MAX_LIMIT_CALIBRATED",
    ],

    "MAX_LIMIT_CALIBRATED": [
        "VALIDATED",
    ],

    "VALIDATED": [
        "VERIFIED",
    ],

    "VERIFIED": [],

    "ERROR": [],
}


def check(
    condition,
    message,
    failures,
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


def main():
    if len(sys.argv) != 2:

        print(
            "Usage: "
            "validate_calibration_state_machine.py "
            "<state-machine.yaml>"
        )

        return 2


    path = Path(
        sys.argv[1]
    )


    if not path.is_file():

        print(
            f"FAIL: missing file: {path}"
        )

        return 2


    data = yaml.safe_load(
        path.read_text(
            encoding="utf-8"
        )
    )


    failures = []


    check(
        data.get(
            "schema_version"
        ) == 1,
        "schema_version == 1",
        failures,
    )


    check(
        data.get(
            "normal_sequence"
        ) == EXPECTED_SEQUENCE,
        "normal sequence is exact",
        failures,
    )


    check(
        data.get(
            "legal_forward_transitions"
        ) == EXPECTED_FORWARD,
        "forward transition graph is exact",
        failures,
    )


    error_policy = data.get(
        "error_policy",
        {},
    )


    check(
        error_policy.get(
            "state"
        ) == "ERROR",
        "ERROR state configured",
        failures,
    )


    check(
        error_policy.get(
            "reachable_from_all_non_error_states"
        ) is True,
        "ERROR reachable from every non-error state",
        failures,
    )


    invalid_policy = data.get(
        "invalid_transition_policy",
        {},
    )


    check(
        invalid_policy.get(
            "mutate_record"
        ) is False,
        "invalid transition does not mutate record",
        failures,
    )


    check(
        invalid_policy.get(
            "preserve_previous_state"
        ) is True,
        "invalid transition preserves previous state",
        failures,
    )


    reset_policy = data.get(
        "reset_policy",
        {},
    )


    check(
        reset_policy.get(
            "target_state"
        ) == "NOT_MAPPED",
        "reset target is NOT_MAPPED",
        failures,
    )


    hardware_policy = data.get(
        "hardware_policy",
        {},
    )


    check(
        hardware_policy.get(
            "virtual_verified_is_not_hardware_verified"
        ) is True,
        "virtual verification is isolated from hardware verification",
        failures,
    )


    check(
        hardware_policy.get(
            "automatic_hardware_verification"
        ) is False,
        "automatic hardware verification disabled",
        failures,
    )


    guards = data.get(
        "transition_guards",
        {},
    )


    required_guard_states = {
        "NOT_MAPPED",
        "MAPPED",
        "DIRECTION_CALIBRATED",
        "ZERO_CALIBRATED",
        "MIN_LIMIT_CALIBRATED",
        "MAX_LIMIT_CALIBRATED",
        "VALIDATED",
        "VERIFIED",
    }


    check(
        set(guards.keys()) ==
        required_guard_states,
        "all normal target-state guards are defined",
        failures,
    )


    print()
    print(
        "============================================================"
    )


    if failures:

        print(
            " LAYER 09-10.05 STATE MACHINE CONTRACT: FAIL"
        )

        print(
            "============================================================"
        )

        print(
            f"Failure count: {len(failures)}"
        )

        return 1


    print(
        " LAYER 09-10.05 STATE MACHINE CONTRACT: PASS"
    )

    print(
        "============================================================"
    )


    return 0


if __name__ == "__main__":
    raise SystemExit(
        main()
    )
