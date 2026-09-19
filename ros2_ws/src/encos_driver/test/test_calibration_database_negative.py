#!/usr/bin/env python3

from copy import deepcopy
from pathlib import Path
import subprocess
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

SOURCE_DATABASE = (
    ROOT
    / "config"
    / "encos_calibration_virtual.yaml"
)

VALIDATOR = (
    ROOT
    / "tools"
    / "validate_calibration_database.py"
)


def load_yaml(path):
    return yaml.safe_load(
        path.read_text(
            encoding="utf-8"
        )
    )


def expect_rejected(
    name,
    database,
):
    with tempfile.NamedTemporaryFile(
        mode="w",
        suffix=".yaml",
        delete=False,
    ) as stream:

        yaml.safe_dump(
            database,
            stream,
            sort_keys=False,
        )

        temp_path = Path(
            stream.name
        )

    result = subprocess.run(
        [
            "python3",
            str(VALIDATOR),
            str(CONTRACT),
            str(temp_path),
        ],
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        check=False,
    )

    temp_path.unlink(
        missing_ok=True
    )

    if result.returncode == 0:

        print(
            f"FAIL: {name} was accepted"
        )

        print(
            result.stdout
        )

        return False

    print(
        f"PASS: {name} rejected"
    )

    return True


def main():

    source = load_yaml(
        SOURCE_DATABASE
    )

    results = []

    case = deepcopy(
        source
    )

    case["joints"][1][
        "joint_name"
    ] = case["joints"][0][
        "joint_name"
    ]

    results.append(
        expect_rejected(
            "duplicate joint_name",
            case,
        )
    )


    case = deepcopy(
        source
    )

    case["joints"].pop()

    results.append(
        expect_rejected(
            "missing command joint",
            case,
        )
    )


    case = deepcopy(
        source
    )

    case["joints"][0][
        "joint_name"
    ] = "left_wrist_yaw_joint"

    results.append(
        expect_rejected(
            "state-only left wrist",
            case,
        )
    )


    case = deepcopy(
        source
    )

    case["joints"][0][
        "joint_name"
    ] = "right_wrist_yaw_joint"

    results.append(
        expect_rejected(
            "state-only right wrist",
            case,
        )
    )


    case = deepcopy(
        source
    )

    case["joints"][1][
        "bus_name"
    ] = case["joints"][0][
        "bus_name"
    ]

    case["joints"][1][
        "motor_id"
    ] = case["joints"][0][
        "motor_id"
    ]

    results.append(
        expect_rejected(
            "duplicate mapped motor address",
            case,
        )
    )


    case = deepcopy(
        source
    )

    case["joints"][0][
        "motor_id"
    ] = None

    results.append(
        expect_rejected(
            "mapped motor missing motor_id",
            case,
        )
    )


    case = deepcopy(
        source
    )

    case["joints"][0][
        "direction_sign"
    ] = 0

    results.append(
        expect_rejected(
            "invalid direction_sign=0",
            case,
        )
    )


    case = deepcopy(
        source
    )

    case["joints"][0][
        "verification_state"
    ] = "HARDWARE_VERIFIED"

    results.append(
        expect_rejected(
            "virtual HARDWARE_VERIFIED claim",
            case,
        )
    )


    case = deepcopy(
        source
    )

    case["joints"][0][
        "mechanical_min"
    ] = 1.0

    case["joints"][0][
        "mechanical_max"
    ] = -1.0

    results.append(
        expect_rejected(
            "reversed mechanical limits",
            case,
        )
    )


    print()
    print(
        "============================================================"
    )

    if not all(results):

        print(
            " LAYER 09-10.04 NEGATIVE TESTS: FAIL"
        )

        print(
            "============================================================"
        )

        return 1

    print(
        " LAYER 09-10.04 NEGATIVE TESTS: PASS"
    )

    print(
        "============================================================"
    )

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
