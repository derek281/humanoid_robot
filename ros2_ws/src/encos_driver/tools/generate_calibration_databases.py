#!/usr/bin/env python3

from pathlib import Path
from datetime import datetime, timezone
import sys

try:
    import yaml
except Exception as exc:
    print(f"FAIL: PyYAML unavailable: {exc}")
    raise SystemExit(2)


SCHEMA_VERSION = 1

STATE_ONLY_JOINTS = [
    "left_wrist_yaw_joint",
    "right_wrist_yaw_joint",
]


def load_yaml(path: Path):
    with path.open("r", encoding="utf-8") as stream:
        return yaml.safe_load(stream)


def dump_yaml(path: Path, data):
    path.write_text(
        yaml.safe_dump(
            data,
            sort_keys=False,
            default_flow_style=False,
        ),
        encoding="utf-8",
    )


def base_record(joint_name: str):
    return {
        "joint_name": joint_name,
        "bus_name": None,
        "motor_id": None,
        "mapping_status": "UNMAPPED",
        "direction_sign": None,
        "encoder_zero": None,
        "ros_zero": None,
        "zero_offset": None,
        "mechanical_min": None,
        "mechanical_max": None,
        "operating_min": None,
        "operating_max": None,
        "calibration_state": "NOT_MAPPED",
        "validation_state": "NOT_VALIDATED",
        "verification_state": "NOT_VERIFIED",
        "timestamp": None,
        "schema_version": SCHEMA_VERSION,
    }


def create_production_database(joint_names):
    return {
        "schema_version": SCHEMA_VERSION,
        "database_type": "production_uncommissioned",
        "robot_name": "asimov",
        "target_backend": "real",
        "activation_allowed": False,
        "logical_state_joint_count": 25,
        "command_joint_count": 23,
        "state_only_joints": STATE_ONLY_JOINTS,
        "hardware_verified": False,
        "generated_timestamp": None,
        "joints": [
            base_record(name)
            for name in joint_names
        ],
    }


def create_virtual_database(joint_names):
    records = []

    for index, name in enumerate(joint_names):
        record = base_record(name)

        if index < 12:
            bus_name = "virtual_can0"
            motor_id = index + 1
        else:
            bus_name = "virtual_can1"
            motor_id = index - 11

        record["bus_name"] = bus_name
        record["motor_id"] = motor_id
        record["mapping_status"] = "MAPPED"
        record["calibration_state"] = "MAPPED"

        records.append(record)

    return {
        "schema_version": SCHEMA_VERSION,
        "database_type": "virtual_test",
        "robot_name": "asimov",
        "target_backend": "virtual",
        "activation_allowed": True,
        "logical_state_joint_count": 25,
        "command_joint_count": 23,
        "state_only_joints": STATE_ONLY_JOINTS,
        "hardware_verified": False,
        "generated_timestamp": datetime.now(
            timezone.utc
        ).isoformat(),
        "joints": records,
    }


def main():
    if len(sys.argv) != 2:
        print(
            "Usage: generate_calibration_databases.py "
            "<encos_driver_path>"
        )
        return 2

    package = Path(sys.argv[1])

    contract_path = (
        package
        / "config"
        / "calibration_joint_contract.yaml"
    )

    if not contract_path.is_file():
        print(
            f"FAIL: missing joint contract: "
            f"{contract_path}"
        )
        return 1

    contract = load_yaml(contract_path)

    joint_names = contract.get(
        "command_joints",
        [],
    )

    if len(joint_names) != 23:
        print(
            "FAIL: command joint contract must "
            "contain exactly 23 entries"
        )
        return 1

    if len(set(joint_names)) != 23:
        print(
            "FAIL: duplicate command joint "
            "detected in contract"
        )
        return 1

    forbidden = (
        set(joint_names)
        & set(STATE_ONLY_JOINTS)
    )

    if forbidden:
        print(
            "FAIL: state-only joint entered "
            "calibration command contract:",
            sorted(forbidden),
        )
        return 1

    production_path = (
        package
        / "config"
        / "encos_calibration_production_uncommissioned.yaml"
    )

    virtual_path = (
        package
        / "config"
        / "encos_calibration_virtual.yaml"
    )

    dump_yaml(
        production_path,
        create_production_database(
            joint_names
        ),
    )

    dump_yaml(
        virtual_path,
        create_virtual_database(
            joint_names
        ),
    )

    print(
        "PASS: production calibration database generated"
    )
    print(production_path)

    print()
    print(
        "PASS: virtual calibration database generated"
    )
    print(virtual_path)

    print()
    print(
        "COMMAND_JOINT_COUNT = 23"
    )
    print(
        "REAL_HARDWARE_VERIFIED = false"
    )

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
