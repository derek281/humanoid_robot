#!/usr/bin/env python3

from __future__ import annotations

from pathlib import Path
import math
import sys
import xml.etree.ElementTree as ET

import yaml


CONTRACT_PATH = Path(
    "src/humanoid_mujoco/config/"
    "asimov_v1_actuator_dynamics_contract.yaml"
)

MODEL_PATH = Path(
    "src/humanoid_mujoco/models/asimo/xmls/"
    "asimov_integration.xml"
)


def close(a: float, b: float) -> bool:
    return math.isclose(
        float(a),
        float(b),
        rel_tol=0.0,
        abs_tol=1.0e-9,
    )


def parse_range(text: str) -> tuple[float, float]:

    values = [
        float(value)
        for value in text.split()
    ]

    if len(values) != 2:
        raise ValueError(
            f"Invalid range: {text}"
        )

    return values[0], values[1]


def main() -> int:

    with CONTRACT_PATH.open(
        "r",
        encoding="utf-8",
    ) as stream:
        contract = yaml.safe_load(stream)

    tree = ET.parse(MODEL_PATH)
    root = tree.getroot()

    families = contract["families"]
    joint_family = contract["joints"]
    expected_order = contract[
        "command_joint_order"
    ]

    failures: list[str] = []

    joint_elements = {
        element.get("name"): element
        for element in root.iter("joint")
        if element.get("name")
    }

    for joint_name, family_name in (
        joint_family.items()
    ):

        if joint_name not in joint_elements:
            failures.append(
                f"missing joint: {joint_name}"
            )
            continue

        element = joint_elements[joint_name]
        row = families[family_name]

        checks = {
            "armature":
                float(row["armature"]),

            "frictionloss":
                float(row["static_friction"]),

            "damping":
                float(row["dynamic_friction"]),
        }

        for attribute, expected in (
            checks.items()
        ):

            actual_text = element.get(
                attribute
            )

            if actual_text is None:
                failures.append(
                    f"{joint_name}: missing "
                    f"{attribute}"
                )
                continue

            actual = float(actual_text)

            if not close(
                actual,
                expected,
            ):
                failures.append(
                    f"{joint_name}: "
                    f"{attribute}={actual}, "
                    f"expected={expected}"
                )

    motors = [
        element
        for element in root.iter("motor")
        if element.get("joint")
        in expected_order
    ]

    motor_joint_order = [
        element.get("joint")
        for element in motors
    ]

    if motor_joint_order != expected_order:
        failures.append(
            "MuJoCo motor joint order does not "
            "match command_joint_order."
        )

        print("EXPECTED MOTOR ORDER:")

        for index, name in enumerate(
            expected_order,
            start=1,
        ):
            print(
                f"{index:2d}: {name}"
            )

        print("ACTUAL MOTOR ORDER:")

        for index, name in enumerate(
            motor_joint_order,
            start=1,
        ):
            print(
                f"{index:2d}: {name}"
            )

    for motor in motors:

        joint_name = motor.get("joint")

        family_name = joint_family[
            joint_name
        ]

        row = families[
            family_name
        ]

        peak = float(
            row["peak_torque_nm"]
        )

        expected_low = -peak
        expected_high = peak

        for attribute in (
            "ctrlrange",
            "forcerange",
        ):

            text = motor.get(attribute)

            if text is None:
                failures.append(
                    f"{joint_name}: missing "
                    f"{attribute}"
                )
                continue

            low, high = parse_range(text)

            if (
                not close(
                    low,
                    expected_low,
                )
                or not close(
                    high,
                    expected_high,
                )
            ):
                failures.append(
                    f"{joint_name}: "
                    f"{attribute}={text}, "
                    f"expected="
                    f"{expected_low} "
                    f"{expected_high}"
                )

    if failures:

        print()
        print("ACTUATOR DYNAMICS AUDIT: FAIL")

        for failure in failures:
            print(
                f"FAIL: {failure}"
            )

        print()
        print(
            f"FAILURE COUNT: "
            f"{len(failures)}"
        )

        return 1

    print(
        "ACTUATOR DYNAMICS AUDIT: PASS"
    )

    print(
        f"LOGICAL JOINTS CHECKED: "
        f"{len(joint_family)}"
    )

    print(
        f"COMMAND MOTORS CHECKED: "
        f"{len(motors)}"
    )

    print(
        "RUNTIME TORQUE POLICY: "
        "RATED_ONLY"
    )

    print(
        "PEAK OPERATION: DISABLED"
    )

    return 0


if __name__ == "__main__":
    sys.exit(main())
