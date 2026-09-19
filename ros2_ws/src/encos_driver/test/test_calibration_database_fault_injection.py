#!/usr/bin/env python3

from copy import deepcopy
from pathlib import Path
import subprocess
import sys
import tempfile

import yaml


ROOT = Path(
    "src/encos_driver"
)

CONTRACT = (
    ROOT
    / "config"
    / "calibration_joint_contract.yaml"
)

BASELINE = (
    ROOT
    / "config"
    / "encos_calibration_virtual.yaml"
)

VALIDATOR = (
    ROOT
    / "tools"
    / "validate_calibration_database.py"
)


def run_validator(data):
    with tempfile.TemporaryDirectory(
        prefix="layer09_10_34_"
    ) as tmp:
        path = (
            Path(tmp)
            / "fault.yaml"
        )

        path.write_text(
            yaml.safe_dump(
                data,
                sort_keys=False,
            ),
            encoding="utf-8",
        )

        result = subprocess.run(
            [
                sys.executable,
                str(VALIDATOR),
                str(CONTRACT),
                str(path),
            ],
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            check=False,
        )

        return (
            result.returncode,
            result.stdout,
        )


def expect_reject(
    baseline,
    label,
    mutate,
):
    data = deepcopy(
        baseline
    )

    mutate(
        data
    )

    rc, output = run_validator(
        data
    )

    if rc == 0:
        print(
            "FAIL:",
            label,
            "was accepted unexpectedly",
        )

        print(
            output
        )

        return False

    print(
        "PASS:",
        label,
        "rejected",
    )

    return True


def main():
    baseline = yaml.safe_load(
        BASELINE.read_text(
            encoding="utf-8"
        )
    )

    baseline_rc, baseline_output = (
        run_validator(
            baseline
        )
    )

    if baseline_rc != 0:
        print(
            "FAIL: baseline virtual database failed before fault injection"
        )

        print(
            baseline_output
        )

        return 1

    print(
        "PASS: baseline virtual database accepted"
    )

    checks = []

    def duplicate_joint(data):
        data["joints"][-1][
            "joint_name"
        ] = data["joints"][0][
            "joint_name"
        ]

    checks.append(
        expect_reject(
            baseline,
            "duplicate joint_name",
            duplicate_joint,
        )
    )

    def missing_joint(data):
        data[
            "joints"
        ].pop()

    checks.append(
        expect_reject(
            baseline,
            "missing command joint",
            missing_joint,
        )
    )

    def inject_wrist(data):
        data["joints"][-1][
            "joint_name"
        ] = "right_wrist_yaw_joint"

    checks.append(
        expect_reject(
            baseline,
            "state-only wrist record",
            inject_wrist,
        )
    )

    def duplicate_address(data):
        data["joints"][1][
            "bus_name"
        ] = data["joints"][0][
            "bus_name"
        ]

        data["joints"][1][
            "motor_id"
        ] = data["joints"][0][
            "motor_id"
        ]

    checks.append(
        expect_reject(
            baseline,
            "duplicate motor address",
            duplicate_address,
        )
    )

    def missing_bus(data):
        data["joints"][0][
            "bus_name"
        ] = None

    checks.append(
        expect_reject(
            baseline,
            "mapped record missing bus_name",
            missing_bus,
        )
    )

    def missing_motor_id(data):
        data["joints"][0][
            "motor_id"
        ] = None

    checks.append(
        expect_reject(
            baseline,
            "mapped record missing motor_id",
            missing_motor_id,
        )
    )

    def invalid_direction(data):
        data["joints"][0][
            "direction_sign"
        ] = 0

    checks.append(
        expect_reject(
            baseline,
            "invalid direction_sign=0",
            invalid_direction,
        )
    )

    def nonfinite_encoder(data):
        data["joints"][0][
            "encoder_zero"
        ] = float(
            "nan"
        )

    checks.append(
        expect_reject(
            baseline,
            "non-finite encoder_zero",
            nonfinite_encoder,
        )
    )

    def reversed_mechanical(data):
        record = data[
            "joints"
        ][0]

        record[
            "mechanical_min"
        ] = 1.0

        record[
            "mechanical_max"
        ] = -1.0

    checks.append(
        expect_reject(
            baseline,
            "reversed mechanical limits",
            reversed_mechanical,
        )
    )

    def invalid_schema(data):
        data[
            "schema_version"
        ] = 2

    checks.append(
        expect_reject(
            baseline,
            "invalid schema_version",
            invalid_schema,
        )
    )

    def invalid_state(data):
        data["joints"][0][
            "calibration_state"
        ] = "CORRUPTED_STATE"

    checks.append(
        expect_reject(
            baseline,
            "invalid calibration_state",
            invalid_state,
        )
    )

    def claim_hardware(data):
        data[
            "hardware_verified"
        ] = True

        data[
            "joints"
        ][0][
            "verification_state"
        ] = "HARDWARE_VERIFIED"

    checks.append(
        expect_reject(
            baseline,
            "virtual hardware verification claim",
            claim_hardware,
        )
    )

    after = yaml.safe_load(
        BASELINE.read_text(
            encoding="utf-8"
        )
    )

    unchanged = (
        after ==
        baseline
    )

    if unchanged:
        print(
            "PASS: source virtual database unchanged by fault injection"
        )
    else:
        print(
            "FAIL: source virtual database changed"
        )

    checks.append(
        unchanged
    )

    print()
    print(
        "============================================================"
    )

    if not all(
        checks
    ):
        print(
            " LAYER 09-10.34 YAML DATABASE FAULT TEST: FAIL"
        )
        print(
            "============================================================"
        )
        return 1

    print(
        " LAYER 09-10.34 YAML DATABASE FAULT TEST: PASS"
    )
    print(
        "============================================================"
    )

    return 0


if __name__ == "__main__":
    raise SystemExit(
        main()
    )
