#!/usr/bin/env python3

from __future__ import annotations

import copy
import hashlib
import shutil
import sys
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / "tools"
CONFIG = ROOT / "config"

sys.path.insert(
    0,
    str(TOOLS),
)

from calibration_persistence_manager import (  # noqa: E402
    CalibrationPersistenceError,
    CalibrationPersistenceManager,
)


failures = []


def check(condition, message):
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


def load_expected_joint_names():
    contract = yaml.safe_load(
        (
            CONFIG
            / "calibration_joint_contract.yaml"
        ).read_text(
            encoding="utf-8"
        )
    )

    # Prefer explicit command_joints if present.
    candidates = []

    def walk(value):
        if isinstance(value, dict):
            for key, child in value.items():
                if (
                    key == "command_joints"
                    and isinstance(child, list)
                    and all(
                        isinstance(item, str)
                        for item in child
                    )
                ):
                    candidates.append(
                        child
                    )

                walk(child)

        elif isinstance(value, list):
            for child in value:
                walk(child)

    walk(
        contract
    )

    for candidate in candidates:
        if len(candidate) == 23:
            return tuple(
                candidate
            )

    # Fallback: derive the canonical joint set from the validated
    # virtual database itself.
    virtual_db = yaml.safe_load(
        (
            CONFIG
            / "encos_calibration_virtual.yaml"
        ).read_text(
            encoding="utf-8"
        )
    )

    names = tuple(
        record["joint_name"]
        for record in virtual_db["joints"]
    )

    if len(names) != 23:
        raise RuntimeError(
            "unable to resolve exact 23-joint persistence contract"
        )

    return names


def sha256(path):
    return hashlib.sha256(
        Path(path).read_bytes()
    ).hexdigest()


def make_validated_database(source):
    database = copy.deepcopy(
        source
    )

    database["database_type"] = (
        "virtual_persistence_qualification"
    )

    database["hardware_verified"] = False

    for index, record in enumerate(
        database["joints"]
    ):
        record["mapping_status"] = "MAPPED"

        record["direction_sign"] = (
            1
            if index % 2 == 0
            else -1
        )

        record["encoder_zero"] = (
            0.01 * index
        )

        record["ros_zero"] = (
            0.0
        )

        record["zero_offset"] = (
            0.02 * index
        )

        record["mechanical_min"] = (
            -1.20
            - 0.01 * index
        )

        record["mechanical_max"] = (
            1.20
            + 0.01 * index
        )

        record["operating_min"] = (
            record["mechanical_min"]
            + 0.10
        )

        record["operating_max"] = (
            record["mechanical_max"]
            - 0.10
        )

        record["calibration_state"] = (
            "VALIDATED"
        )

        record["validation_state"] = (
            "VALID"
        )

        record["verification_state"] = (
            "NOT_VERIFIED"
        )

        record["timestamp"] = (
            "2026-09-19T00:00:00Z"
        )

    return database


def main():
    print(
        "============================================================"
    )
    print(
        " LAYER 09-10.17 — CALIBRATION PERSISTENCE MANAGER TEST"
    )
    print(
        "============================================================"
    )

    expected_names = (
        load_expected_joint_names()
    )

    manager = (
        CalibrationPersistenceManager(
            expected_names
        )
    )

    check(
        len(
            manager.expected_joint_names
        ) == 23,
        "persistence contract contains exactly 23 command joints",
    )

    virtual_path = (
        CONFIG
        / "encos_calibration_virtual.yaml"
    )

    production_path = (
        CONFIG
        / "encos_calibration_production_uncommissioned.yaml"
    )

    production_hash_before = (
        sha256(
            production_path
        )
    )

    virtual_hash_before = (
        sha256(
            virtual_path
        )
    )

    source = manager.load(
        virtual_path
    )

    check(
        len(source["joints"]) == 23,
        "existing virtual database loads successfully",
    )

    database = make_validated_database(
        source
    )

    manager.validate_database(
        database
    )

    check(
        True,
        "fully VALIDATED 23-joint database accepted",
    )

    runtime_dir = Path(
        "/tmp/humanoid_layer09_10_17"
    )

    if runtime_dir.exists():
        shutil.rmtree(
            runtime_dir
        )

    runtime_dir.mkdir(
        parents=True,
        exist_ok=True,
    )

    runtime_db = (
        runtime_dir
        / "encos_calibration_runtime.yaml"
    )

    digest = manager.save_atomic(
        runtime_db,
        database,
    )

    check(
        runtime_db.is_file(),
        "atomic save creates runtime database",
    )

    check(
        len(digest) == 64,
        "save returns SHA-256 digest",
    )

    check(
        digest
        == manager.sha256_file(
            runtime_db
        ),
        "returned digest matches committed file",
    )

    loaded = manager.load(
        runtime_db
    )

    check(
        manager.canonical_bytes(
            loaded
        )
        ==
        manager.canonical_bytes(
            database
        ),
        "save/load round trip preserves complete database",
    )

    check(
        manager.round_trip_equal(
            runtime_db,
            database,
        ),
        "explicit round-trip equality qualification passes",
    )

    baseline_bytes = (
        runtime_db.read_bytes()
    )

    invalid = copy.deepcopy(
        database
    )

    invalid["joints"][0][
        "direction_sign"
    ] = 0

    invalid_rejected = False

    try:
        manager.save_atomic(
            runtime_db,
            invalid,
        )
    except CalibrationPersistenceError:
        invalid_rejected = True

    check(
        invalid_rejected,
        "invalid direction record rejected before commit",
    )

    check(
        runtime_db.read_bytes()
        == baseline_bytes,
        "failed validation leaves previous committed file unchanged",
    )

    duplicate_joint = copy.deepcopy(
        database
    )

    duplicate_joint["joints"][1][
        "joint_name"
    ] = duplicate_joint[
        "joints"
    ][0]["joint_name"]

    duplicate_rejected = False

    try:
        manager.save_atomic(
            runtime_db,
            duplicate_joint,
        )
    except CalibrationPersistenceError:
        duplicate_rejected = True

    check(
        duplicate_rejected,
        "duplicate joint rejected before commit",
    )

    check(
        runtime_db.read_bytes()
        == baseline_bytes,
        "duplicate-joint failure preserves previous file",
    )

    duplicate_address = copy.deepcopy(
        database
    )

    duplicate_address["joints"][1][
        "bus_name"
    ] = duplicate_address[
        "joints"
    ][0]["bus_name"]

    duplicate_address["joints"][1][
        "motor_id"
    ] = duplicate_address[
        "joints"
    ][0]["motor_id"]

    address_rejected = False

    try:
        manager.save_atomic(
            runtime_db,
            duplicate_address,
        )
    except CalibrationPersistenceError:
        address_rejected = True

    check(
        address_rejected,
        "duplicate mapped motor address rejected before commit",
    )

    wrist = copy.deepcopy(
        database
    )

    wrist["joints"][0][
        "joint_name"
    ] = "left_wrist_yaw_joint"

    wrist_rejected = False

    try:
        manager.save_atomic(
            runtime_db,
            wrist,
        )
    except CalibrationPersistenceError:
        wrist_rejected = True

    check(
        wrist_rejected,
        "state-only wrist record rejected",
    )

    bad_limits = copy.deepcopy(
        database
    )

    bad_limits["joints"][0][
        "operating_min"
    ] = bad_limits[
        "joints"
    ][0]["mechanical_min"] - 0.1

    limits_rejected = False

    try:
        manager.save_atomic(
            runtime_db,
            bad_limits,
        )
    except CalibrationPersistenceError:
        limits_rejected = True

    check(
        limits_rejected,
        "invalid operating limits rejected",
    )

    bad_count = copy.deepcopy(
        database
    )

    bad_count["joints"].pop()

    count_rejected = False

    try:
        manager.save_atomic(
            runtime_db,
            bad_count,
        )
    except CalibrationPersistenceError:
        count_rejected = True

    check(
        count_rejected,
        "wrong joint count rejected",
    )

    corrupt_file = (
        runtime_dir
        / "corrupt.yaml"
    )

    corrupt_file.write_text(
        "schema_version: [broken\n",
        encoding="utf-8",
    )

    corrupt_rejected = False

    try:
        manager.load(
            corrupt_file
        )
    except CalibrationPersistenceError:
        corrupt_rejected = True

    check(
        corrupt_rejected,
        "malformed YAML rejected on load",
    )

    temp_files = list(
        runtime_dir.glob(
            ".encos_calibration_runtime.yaml.*.tmp"
        )
    )

    check(
        len(temp_files) == 0,
        "no stale temporary files remain",
    )

    check(
        sha256(
            production_path
        )
        == production_hash_before,
        "production uncommissioned template remains byte-identical",
    )

    check(
        sha256(
            virtual_path
        )
        == virtual_hash_before,
        "virtual source template remains byte-identical",
    )

    print(
        "============================================================"
    )

    if failures:
        print(
            " LAYER 09-10.17 CALIBRATION PERSISTENCE MANAGER: FAIL"
        )
        print(
            f" FAILURE_COUNT={len(failures)}"
        )
        print(
            "============================================================"
        )

        return 1

    print(
        " LAYER 09-10.17 CALIBRATION PERSISTENCE MANAGER: PASS"
    )
    print(
        "============================================================"
    )

    return 0


if __name__ == "__main__":
    raise SystemExit(
        main()
    )
