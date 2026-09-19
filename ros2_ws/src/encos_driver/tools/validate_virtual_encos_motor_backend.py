#!/usr/bin/env python3

from collections import Counter
from pathlib import Path
import math
import sys

import yaml


STATE_ONLY = {
    "left_wrist_yaw_joint",
    "right_wrist_yaw_joint",
}


def fail(
    failures,
    message,
):
    print(
        f"FAIL: {message}"
    )

    failures.append(
        message
    )


def passed(
    message,
):
    print(
        f"PASS: {message}"
    )


def main():
    if len(sys.argv) != 3:
        print(
            "Usage: "
            "validate_virtual_encos_motor_backend.py "
            "<backend.yaml> "
            "<calibration-virtual.yaml>"
        )
        return 2


    backend_path = Path(
        sys.argv[1]
    )

    source_path = Path(
        sys.argv[2]
    )


    backend = yaml.safe_load(
        backend_path.read_text(
            encoding="utf-8"
        )
    )

    source = yaml.safe_load(
        source_path.read_text(
            encoding="utf-8"
        )
    )


    failures = []


    if backend.get(
        "schema_version"
    ) == 1:
        passed(
            "schema_version == 1"
        )
    else:
        fail(
            failures,
            "schema_version must be 1",
        )


    if backend.get(
        "backend_type"
    ) == "virtual":
        passed(
            "backend_type == virtual"
        )
    else:
        fail(
            failures,
            "backend_type must be virtual",
        )


    if backend.get(
        "real_motor_required"
    ) is False:
        passed(
            "real motor not required"
        )
    else:
        fail(
            failures,
            "real_motor_required must be false",
        )


    if backend.get(
        "real_usb_can_required"
    ) is False:
        passed(
            "real USB-CAN not required"
        )
    else:
        fail(
            failures,
            "real_usb_can_required must be false",
        )


    if backend.get(
        "hardware_verified"
    ) is False:
        passed(
            "hardware_verified remains false"
        )
    else:
        fail(
            failures,
            "hardware_verified must remain false",
        )


    motors = backend.get(
        "motors",
        []
    )


    if (
        backend.get(
            "motor_count"
        ) == 23
        and len(motors) == 23
    ):
        passed(
            "exactly 23 virtual motors"
        )
    else:
        fail(
            failures,
            "virtual motor count must equal 23",
        )


    names = [
        motor.get(
            "joint_name"
        )
        for motor in motors
    ]


    if len(names) == len(set(names)):
        passed(
            "virtual joint names unique"
        )
    else:
        fail(
            failures,
            "duplicate virtual joint name",
        )


    if not (
        set(names)
        & STATE_ONLY
    ):
        passed(
            "state-only wrist joints excluded"
        )
    else:
        fail(
            failures,
            "state-only wrist entered backend",
        )


    addresses = [
        (
            motor.get(
                "bus_name"
            ),
            motor.get(
                "motor_id"
            ),
        )
        for motor in motors
    ]


    if (
        len(addresses)
        == len(set(addresses))
    ):
        passed(
            "virtual motor addresses unique"
        )
    else:
        fail(
            failures,
            "duplicate virtual motor address",
        )


    bus_counts = Counter(
        motor.get(
            "bus_name"
        )
        for motor in motors
    )


    if (
        bus_counts.get(
            "virtual_can0",
            0
        ) == 12
    ):
        passed(
            "virtual_can0 has 12 motors"
        )
    else:
        fail(
            failures,
            "virtual_can0 motor count != 12",
        )


    if (
        bus_counts.get(
            "virtual_can1",
            0
        ) == 11
    ):
        passed(
            "virtual_can1 has 11 motors"
        )
    else:
        fail(
            failures,
            "virtual_can1 motor count != 11",
        )


    for motor in motors:

        name = motor.get(
            "joint_name"
        )

        max_velocity = motor.get(
            "max_velocity_rad_s"
        )

        response_delay = motor.get(
            "response_delay_sec"
        )

        if not (
            isinstance(
                max_velocity,
                (int, float),
            )
            and not isinstance(
                max_velocity,
                bool,
            )
            and math.isfinite(
                float(max_velocity)
            )
            and max_velocity > 0.0
        ):
            fail(
                failures,
                f"{name}: invalid max velocity",
            )

        if not (
            isinstance(
                response_delay,
                (int, float),
            )
            and not isinstance(
                response_delay,
                bool,
            )
            and math.isfinite(
                float(response_delay)
            )
            and response_delay >= 0.0
        ):
            fail(
                failures,
                f"{name}: invalid response delay",
            )


    source_records = source.get(
        "joints",
        []
    )


    source_identity = {
        (
            item["joint_name"],
            item["bus_name"],
            item["motor_id"],
        )
        for item in source_records
    }


    backend_identity = {
        (
            item["joint_name"],
            item["bus_name"],
            item["motor_id"],
        )
        for item in motors
    }


    if (
        source_identity ==
        backend_identity
    ):
        passed(
            "backend identity exactly matches "
            "virtual calibration database"
        )
    else:
        fail(
            failures,
            "backend identity differs from "
            "virtual calibration database",
        )


    print()
    print(
        "============================================================"
    )


    if failures:
        print(
            " LAYER 09-10.06 VIRTUAL BACKEND CONTRACT: FAIL"
        )

        print(
            "============================================================"
        )

        print(
            f"FAILURE_COUNT={len(failures)}"
        )

        return 1


    print(
        " LAYER 09-10.06 VIRTUAL BACKEND CONTRACT: PASS"
    )

    print(
        "============================================================"
    )


    return 0


if __name__ == "__main__":
    raise SystemExit(
        main()
    )
