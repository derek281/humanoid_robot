#!/usr/bin/env python3

import math
from pathlib import Path
import sys

try:
    import yaml
except Exception as exc:
    print(f"FAIL: PyYAML unavailable: {exc}")
    raise SystemExit(2)


EXPECTED_TOP_LEVEL_FIELDS = {
    "schema_version",
    "database_type",
    "robot_name",
    "target_backend",
    "activation_allowed",
    "logical_state_joint_count",
    "command_joint_count",
    "state_only_joints",
    "hardware_verified",
    "generated_timestamp",
    "joints",
}


EXPECTED_RECORD_FIELDS = {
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
}


STATE_ONLY_JOINTS = {
    "left_wrist_yaw_joint",
    "right_wrist_yaw_joint",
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


def load_yaml(path):
    with path.open(
        "r",
        encoding="utf-8",
    ) as stream:
        return yaml.safe_load(stream)


def finite_number(value):
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(float(value))
    )


def validate_record(
    record,
    database_type,
    index,
    errors,
):
    prefix = f"joints[{index}]"

    if not isinstance(record, dict):
        errors.append(
            f"{prefix}: record must be a mapping"
        )
        return

    keys = set(record.keys())

    missing = (
        EXPECTED_RECORD_FIELDS - keys
    )

    extra = (
        keys - EXPECTED_RECORD_FIELDS
    )

    if missing:
        errors.append(
            f"{prefix}: missing fields "
            f"{sorted(missing)}"
        )

    if extra:
        errors.append(
            f"{prefix}: unexpected fields "
            f"{sorted(extra)}"
        )

    joint_name = record.get(
        "joint_name"
    )

    if not (
        isinstance(joint_name, str)
        and joint_name.strip()
    ):
        errors.append(
            f"{prefix}: invalid joint_name"
        )

    if joint_name in STATE_ONLY_JOINTS:
        errors.append(
            f"{prefix}: state-only wrist joint "
            f"cannot be calibrated: "
            f"{joint_name}"
        )

    bus_name = record.get(
        "bus_name"
    )

    if (
        bus_name is not None
        and not (
            isinstance(bus_name, str)
            and bus_name.strip()
        )
    ):
        errors.append(
            f"{prefix}: invalid bus_name"
        )

    motor_id = record.get(
        "motor_id"
    )

    if motor_id is not None:
        if (
            isinstance(motor_id, bool)
            or not isinstance(motor_id, int)
            or motor_id < 0
            or motor_id > 65535
        ):
            errors.append(
                f"{prefix}: motor_id must be "
                f"null or uint16"
            )

    mapping_status = record.get(
        "mapping_status"
    )

    if mapping_status not in {
        "UNMAPPED",
        "MAPPED",
    }:
        errors.append(
            f"{prefix}: invalid mapping_status"
        )

    if mapping_status == "MAPPED":

        if not (
            isinstance(bus_name, str)
            and bus_name.strip()
        ):
            errors.append(
                f"{prefix}: mapped motor requires "
                f"known bus_name"
            )

        if motor_id is None:
            errors.append(
                f"{prefix}: mapped motor requires "
                f"known motor_id"
            )

    direction_sign = record.get(
        "direction_sign"
    )

    if (
        direction_sign is not None
        and direction_sign not in (-1, 1)
    ):
        errors.append(
            f"{prefix}: direction_sign must be "
            f"null, -1, or +1"
        )

    numeric_fields = [
        "encoder_zero",
        "ros_zero",
        "zero_offset",
        "mechanical_min",
        "mechanical_max",
        "operating_min",
        "operating_max",
    ]

    for field in numeric_fields:
        value = record.get(field)

        if (
            value is not None
            and not finite_number(value)
        ):
            errors.append(
                f"{prefix}: {field} must be "
                f"null or finite numeric"
            )

    mechanical_min = record.get(
        "mechanical_min"
    )

    mechanical_max = record.get(
        "mechanical_max"
    )

    if (
        finite_number(mechanical_min)
        and finite_number(mechanical_max)
        and mechanical_min >= mechanical_max
    ):
        errors.append(
            f"{prefix}: mechanical_min "
            f"must be < mechanical_max"
        )

    operating_min = record.get(
        "operating_min"
    )

    operating_max = record.get(
        "operating_max"
    )

    if (
        finite_number(operating_min)
        and finite_number(operating_max)
        and operating_min >= operating_max
    ):
        errors.append(
            f"{prefix}: operating_min "
            f"must be < operating_max"
        )

    if all(
        finite_number(value)
        for value in [
            mechanical_min,
            mechanical_max,
            operating_min,
            operating_max,
        ]
    ):
        if not (
            mechanical_min
            <= operating_min
            < operating_max
            <= mechanical_max
        ):
            errors.append(
                f"{prefix}: operating limits must "
                f"remain inside mechanical limits"
            )

    if (
        record.get(
            "calibration_state"
        )
        not in CALIBRATION_STATES
    ):
        errors.append(
            f"{prefix}: invalid calibration_state"
        )

    if (
        record.get(
            "validation_state"
        )
        not in VALIDATION_STATES
    ):
        errors.append(
            f"{prefix}: invalid validation_state"
        )

    verification_state = record.get(
        "verification_state"
    )

    if (
        verification_state
        not in VERIFICATION_STATES
    ):
        errors.append(
            f"{prefix}: invalid verification_state"
        )

    if record.get(
        "schema_version"
    ) != 1:
        errors.append(
            f"{prefix}: schema_version must be 1"
        )

    if (
        database_type == "virtual_test"
        and verification_state
        == "HARDWARE_VERIFIED"
    ):
        errors.append(
            f"{prefix}: virtual calibration "
            f"may not claim HARDWARE_VERIFIED"
        )


def validate_database(
    database,
    contract,
):
    errors = []

    if not isinstance(database, dict):
        return [
            "database root must be a mapping"
        ]

    database_keys = set(
        database.keys()
    )

    missing = (
        EXPECTED_TOP_LEVEL_FIELDS
        - database_keys
    )

    extra = (
        database_keys
        - EXPECTED_TOP_LEVEL_FIELDS
    )

    if missing:
        errors.append(
            "missing top-level fields: "
            + str(sorted(missing))
        )

    if extra:
        errors.append(
            "unexpected top-level fields: "
            + str(sorted(extra))
        )

    if database.get(
        "schema_version"
    ) != 1:
        errors.append(
            "database schema_version must be 1"
        )

    if database.get(
        "logical_state_joint_count"
    ) != 25:
        errors.append(
            "logical_state_joint_count "
            "must equal 25"
        )

    if database.get(
        "command_joint_count"
    ) != 23:
        errors.append(
            "command_joint_count "
            "must equal 23"
        )

    state_only_joints = set(
        database.get(
            "state_only_joints",
            [],
        )
    )

    if (
        state_only_joints
        != STATE_ONLY_JOINTS
    ):
        errors.append(
            "state_only_joints must contain "
            "exactly the two wrist-yaw joints"
        )

    database_type = database.get(
        "database_type"
    )

    if database_type not in {
        "production_uncommissioned",
        "virtual_test",
    }:
        errors.append(
            "invalid database_type"
        )

    if (
        database.get(
            "hardware_verified"
        )
        is not False
    ):
        errors.append(
            "Layer 09-10 database-level "
            "hardware_verified must remain false"
        )

    joints = database.get(
        "joints"
    )

    if not isinstance(joints, list):
        errors.append(
            "joints must be a list"
        )
        return errors

    if len(joints) != 23:
        errors.append(
            f"database must contain exactly "
            f"23 records; found {len(joints)}"
        )

    expected_names = contract.get(
        "command_joints",
        [],
    )

    if len(expected_names) != 23:
        errors.append(
            "joint contract does not contain "
            "exactly 23 joints"
        )

    actual_names = []

    for index, record in enumerate(joints):

        if isinstance(record, dict):
            actual_names.append(
                record.get(
                    "joint_name"
                )
            )

        validate_record(
            record,
            database_type,
            index,
            errors,
        )

    valid_actual_names = [
        name
        for name in actual_names
        if isinstance(name, str)
    ]

    if (
        len(valid_actual_names)
        != len(set(valid_actual_names))
    ):
        errors.append(
            "duplicate joint_name detected"
        )

    expected_set = set(
        expected_names
    )

    actual_set = set(
        valid_actual_names
    )

    missing_joints = (
        expected_set
        - actual_set
    )

    extra_joints = (
        actual_set
        - expected_set
    )

    if missing_joints:
        errors.append(
            "missing command joints: "
            + ", ".join(
                sorted(missing_joints)
            )
        )

    if extra_joints:
        errors.append(
            "extra/invalid command joints: "
            + ", ".join(
                sorted(extra_joints)
            )
        )

    forbidden = (
        actual_set
        & STATE_ONLY_JOINTS
    )

    if forbidden:
        errors.append(
            "state-only joints found in "
            "calibration database: "
            + ", ".join(
                sorted(forbidden)
            )
        )

    addresses = []

    for record in joints:

        if not isinstance(record, dict):
            continue

        if (
            record.get(
                "mapping_status"
            )
            == "MAPPED"
        ):
            bus_name = record.get(
                "bus_name"
            )

            motor_id = record.get(
                "motor_id"
            )

            if (
                isinstance(bus_name, str)
                and motor_id is not None
            ):
                addresses.append(
                    (
                        bus_name,
                        motor_id,
                        record.get(
                            "joint_name"
                        ),
                    )
                )

    seen_addresses = set()

    for (
        bus_name,
        motor_id,
        joint_name,
    ) in addresses:

        key = (
            bus_name,
            motor_id,
        )

        if key in seen_addresses:
            errors.append(
                "duplicate mapped motor address "
                f"{bus_name}:{motor_id} "
                f"at {joint_name}"
            )

        seen_addresses.add(
            key
        )

    if (
        database_type
        == "production_uncommissioned"
    ):
        fields_that_must_be_unknown = [
            "bus_name",
            "motor_id",
            "direction_sign",
            "encoder_zero",
            "ros_zero",
            "zero_offset",
            "mechanical_min",
            "mechanical_max",
            "operating_min",
            "operating_max",
        ]

        for index, record in enumerate(joints):

            if not isinstance(record, dict):
                continue

            for field in (
                fields_that_must_be_unknown
            ):
                if record.get(
                    field
                ) is not None:
                    errors.append(
                        f"joints[{index}]: "
                        f"uncommissioned physical "
                        f"{field} must remain null"
                    )

            if (
                record.get(
                    "mapping_status"
                )
                != "UNMAPPED"
            ):
                errors.append(
                    f"joints[{index}]: "
                    "production uncommissioned "
                    "mapping_status must be UNMAPPED"
                )

            if (
                record.get(
                    "verification_state"
                )
                != "NOT_VERIFIED"
            ):
                errors.append(
                    f"joints[{index}]: "
                    "production uncommissioned "
                    "verification_state must be "
                    "NOT_VERIFIED"
                )

    return errors


def main():
    if len(sys.argv) != 3:
        print(
            "Usage: "
            "validate_calibration_database.py "
            "<joint-contract.yaml> "
            "<database.yaml>"
        )
        return 2

    contract_path = Path(
        sys.argv[1]
    )

    database_path = Path(
        sys.argv[2]
    )

    if not contract_path.is_file():
        print(
            f"FAIL: missing contract: "
            f"{contract_path}"
        )
        return 2

    if not database_path.is_file():
        print(
            f"FAIL: missing database: "
            f"{database_path}"
        )
        return 2

    contract = load_yaml(
        contract_path
    )

    database = load_yaml(
        database_path
    )

    errors = validate_database(
        database,
        contract,
    )

    print(
        "============================================================"
    )

    print(
        f" CALIBRATION DATABASE: "
        f"{database_path.name}"
    )

    print(
        "============================================================"
    )

    if errors:

        for error in errors:
            print(
                f"FAIL: {error}"
            )

        print()
        print(
            f"RESULT: FAIL "
            f"({len(errors)} error(s))"
        )

        return 1

    print(
        "PASS: schema_version == 1"
    )

    print(
        "PASS: logical state-joint count == 25"
    )

    print(
        "PASS: command-joint count == 23"
    )

    print(
        "PASS: exactly 23 unique command joints"
    )

    print(
        "PASS: state-only wrist joints excluded"
    )

    print(
        "PASS: calibration records satisfy schema"
    )

    print(
        "PASS: mapped physical addresses are unique"
    )

    print(
        "PASS: hardware_verified remains false"
    )

    print()
    print(
        "RESULT: PASS"
    )

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
