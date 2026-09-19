#!/usr/bin/env python3

import math
from pathlib import Path
import sys

try:
    import yaml
except Exception as exc:
    print(f"FAIL: PyYAML unavailable: {exc}")
    raise SystemExit(2)


REQUIRED_FIELDS = [
    "joint_name",
    "bus_name",
    "motor_id",
    "mapping_status",
    "direction_sign",
    "encoder_zero",
    "ros_zero",
    "zero_offset",
    "mechanical_min",
    "mechanical_max",
    "operating_min",
    "operating_max",
    "calibration_state",
    "validation_state",
    "verification_state",
    "timestamp",
    "schema_version",
]

MAPPING_STATES = {
    "UNMAPPED",
    "MAPPED",
}

CALIBRATION_STATES = {
    "UNINITIALIZED",
    "NOT_MAPPED",
    "MAPPED",
    "DIRECTION_CALIBRATED",
    "ZERO_CALIBRATED",
    "MIN_LIMIT_CALIBRATED",
    "MAX_LIMIT_CALIBRATED",
    "VALIDATED",
    "VERIFIED",
    "ERROR",
}

VALIDATION_STATES = {
    "NOT_VALIDATED",
    "VALID",
    "INVALID",
}

VERIFICATION_STATES = {
    "NOT_VERIFIED",
    "VIRTUAL_VERIFIED",
    "HARDWARE_VERIFIED",
    "FAILED",
}

NUMERIC_OPTIONAL_FIELDS = [
    "encoder_zero",
    "ros_zero",
    "zero_offset",
    "mechanical_min",
    "mechanical_max",
    "operating_min",
    "operating_max",
]


def fail(errors, text):
    errors.append(text)
    print(f"FAIL: {text}")


def passed(text):
    print(f"PASS: {text}")


def is_number(value):
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
    )


def finite_or_none(value):
    if value is None:
        return True

    if not is_number(value):
        return False

    return math.isfinite(float(value))


def validate(path):
    with path.open("r", encoding="utf-8") as stream:
        record = yaml.safe_load(stream)

    errors = []

    if not isinstance(record, dict):
        fail(errors, "record root must be a YAML mapping")
        return errors

    actual_fields = list(record.keys())

    missing = [
        field
        for field in REQUIRED_FIELDS
        if field not in record
    ]

    extra = [
        field
        for field in actual_fields
        if field not in REQUIRED_FIELDS
    ]

    if missing:
        fail(
            errors,
            "missing fields: " + ", ".join(missing),
        )
    else:
        passed("all required fields exist")

    if extra:
        fail(
            errors,
            "unexpected fields: " + ", ".join(extra),
        )
    else:
        passed("no unexpected fields")

    joint_name = record.get("joint_name")

    if isinstance(joint_name, str) and joint_name.strip():
        passed("joint_name is a non-empty string")
    else:
        fail(errors, "joint_name must be a non-empty string")

    bus_name = record.get("bus_name")

    if (
        bus_name is None
        or (
            isinstance(bus_name, str)
            and bus_name.strip()
        )
    ):
        passed("bus_name is null or non-empty string")
    else:
        fail(
            errors,
            "bus_name must be null or non-empty string",
        )

    motor_id = record.get("motor_id")

    if motor_id is None:
        passed("motor_id is explicitly unknown")
    elif (
        isinstance(motor_id, int)
        and not isinstance(motor_id, bool)
        and 0 <= motor_id <= 65535
    ):
        passed("motor_id is a valid uint16 value")
    else:
        fail(
            errors,
            "motor_id must be null or integer 0..65535",
        )

    mapping_status = record.get("mapping_status")

    if mapping_status in MAPPING_STATES:
        passed("mapping_status is valid")
    else:
        fail(errors, "mapping_status is invalid")

    if mapping_status == "MAPPED":
        if not (
            isinstance(bus_name, str)
            and bus_name.strip()
        ):
            fail(
                errors,
                "MAPPED record requires known bus_name",
            )

        if motor_id is None:
            fail(
                errors,
                "MAPPED record requires known motor_id",
            )
        else:
            passed(
                "MAPPED record has bus_name and motor_id"
            )

    direction_sign = record.get("direction_sign")

    if direction_sign is None:
        passed("direction_sign is explicitly unknown")
    elif direction_sign in (-1, 1):
        passed("direction_sign is -1 or +1")
    else:
        fail(
            errors,
            "direction_sign must be null, -1, or +1",
        )

    for field in NUMERIC_OPTIONAL_FIELDS:
        value = record.get(field)

        if finite_or_none(value):
            if value is None:
                passed(f"{field} is explicitly unknown")
            else:
                passed(f"{field} is finite")
        else:
            fail(
                errors,
                f"{field} must be null or finite numeric value",
            )

    mechanical_min = record.get("mechanical_min")
    mechanical_max = record.get("mechanical_max")

    if (
        mechanical_min is not None
        and mechanical_max is not None
        and finite_or_none(mechanical_min)
        and finite_or_none(mechanical_max)
    ):
        if mechanical_min < mechanical_max:
            passed(
                "mechanical_min < mechanical_max"
            )
        else:
            fail(
                errors,
                "mechanical_min must be less than mechanical_max",
            )

    operating_min = record.get("operating_min")
    operating_max = record.get("operating_max")

    if (
        operating_min is not None
        and operating_max is not None
        and finite_or_none(operating_min)
        and finite_or_none(operating_max)
    ):
        if operating_min < operating_max:
            passed(
                "operating_min < operating_max"
            )
        else:
            fail(
                errors,
                "operating_min must be less than operating_max",
            )

    if all(
        value is not None
        for value in [
            mechanical_min,
            mechanical_max,
            operating_min,
            operating_max,
        ]
    ):
        if (
            mechanical_min
            <= operating_min
            < operating_max
            <= mechanical_max
        ):
            passed(
                "operating limits are inside mechanical limits"
            )
        else:
            fail(
                errors,
                "operating limits must remain inside mechanical limits",
            )

    calibration_state = record.get(
        "calibration_state"
    )

    if calibration_state in CALIBRATION_STATES:
        passed("calibration_state is valid")
    else:
        fail(errors, "calibration_state is invalid")

    validation_state = record.get(
        "validation_state"
    )

    if validation_state in VALIDATION_STATES:
        passed("validation_state is valid")
    else:
        fail(errors, "validation_state is invalid")

    verification_state = record.get(
        "verification_state"
    )

    if verification_state in VERIFICATION_STATES:
        passed("verification_state is valid")
    else:
        fail(errors, "verification_state is invalid")

    timestamp = record.get("timestamp")

    if timestamp is None:
        passed("timestamp is explicitly unknown")
    elif (
        isinstance(timestamp, str)
        and timestamp.strip()
    ):
        passed("timestamp is a non-empty string")
    else:
        fail(
            errors,
            "timestamp must be null or non-empty ISO-8601 string",
        )

    schema_version = record.get("schema_version")

    if schema_version == 1:
        passed("schema_version == 1")
    else:
        fail(
            errors,
            "schema_version must equal 1",
        )

    return errors


def main():
    if len(sys.argv) < 2:
        print(
            "Usage: validate_calibration_record.py "
            "<record.yaml> [record2.yaml ...]"
        )
        return 2

    total_failures = 0

    for arg in sys.argv[1:]:
        path = Path(arg)

        print()
        print(
            "============================================================"
        )
        print(f" VALIDATING: {path}")
        print(
            "============================================================"
        )

        if not path.is_file():
            print(f"FAIL: file not found: {path}")
            total_failures += 1
            continue

        errors = validate(path)

        if errors:
            print()
            print(
                f"RESULT: FAIL ({len(errors)} error(s))"
            )
            total_failures += len(errors)
        else:
            print()
            print("RESULT: PASS")

    print()
    print(
        "============================================================"
    )

    if total_failures:
        print(
            " LAYER 09-10.03 CALIBRATION RECORD VALIDATION: FAIL"
        )
        print(
            "============================================================"
        )
        return 1

    print(
        " LAYER 09-10.03 CALIBRATION RECORD VALIDATION: PASS"
    )
    print(
        "============================================================"
    )

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
