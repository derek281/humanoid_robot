#!/usr/bin/env python3

"""Install floating-base odometry parameters in ASIMOV control Xacros.

Required hardware parameters
----------------------------
odom_free_joint_name
    Name of the MuJoCo free joint to publish.

odom_topic
    ROS topic that receives nav_msgs/msg/Odometry.

Files updated
-------------
1. asimov_mujoco_control.urdf.xacro
2. asimov_mujoco_control_sensors.urdf.xacro

Safety
------
- The preserved asimov.xml file is never accessed for writing.
- Each Xacro is backed up before modification.
- Exactly one <hardware> block is required.
- Existing parameters are replaced rather than duplicated.
- Repeated execution is safe.
"""

from __future__ import annotations

import re
import shutil
from datetime import datetime
from pathlib import Path


XACRO_PATHS = [
    Path(
        "/home/member1/robot_project/humanoid_robot/"
        "ros2_ws/src/humanoid_mujoco/urdf/"
        "asimov_mujoco_control.urdf.xacro"
    ),
    Path(
        "/home/member1/robot_project/humanoid_robot/"
        "ros2_ws/src/humanoid_mujoco/urdf/"
        "asimov_mujoco_control_sensors.urdf.xacro"
    ),
]

REQUIRED_PARAMETERS = {
    "odom_free_joint_name": "floating_base",
    "odom_topic": "/simulator/floating_base_state",
}


def upsert_parameter(
    hardware_body: str,
    parameter_name: str,
    parameter_value: str,
) -> tuple[str, str]:
    """Replace an existing parameter or insert a missing parameter."""

    parameter_pattern = re.compile(
        r'<param\s+name=["\']'
        + re.escape(parameter_name)
        + r'["\']\s*>.*?</param>',
        flags=re.DOTALL,
    )

    matches = list(
        parameter_pattern.finditer(
            hardware_body
        )
    )

    replacement = (
        f'<param name="{parameter_name}">'
        f'{parameter_value}'
        f'</param>'
    )

    if len(matches) > 1:
        raise RuntimeError(
            f"More than one {parameter_name!r} parameter exists."
        )

    if len(matches) == 1:
        updated_body = parameter_pattern.sub(
            replacement,
            hardware_body,
            count=1,
        )

        return (
            updated_body,
            f"updated {parameter_name}",
        )

    # Match the indentation used by the plugin line.
    plugin_match = re.search(
        r'\n([ \t]*)<plugin>',
        hardware_body,
    )

    indentation = (
        plugin_match.group(1)
        if plugin_match is not None
        else "      "
    )

    inserted_line = (
        "\n"
        + indentation
        + replacement
    )

    updated_body = (
        hardware_body.rstrip()
        + inserted_line
        + "\n"
    )

    return (
        updated_body,
        f"inserted {parameter_name}",
    )


overall_success = True
timestamp = datetime.now().strftime(
    "%Y%m%d_%H%M%S"
)

print("=" * 76)
print("ASIMOV FLOATING-BASE ODOMETRY XACRO REPAIR")
print("=" * 76)

for xacro_path in XACRO_PATHS:
    print()
    print("File:", xacro_path)

    if not xacro_path.is_file():
        print("FAIL: File does not exist.")
        overall_success = False
        continue

    original_text = xacro_path.read_text(
        encoding="utf-8"
    )

    hardware_pattern = re.compile(
        r'(<hardware>)(.*?)(</hardware>)',
        flags=re.DOTALL,
    )

    hardware_matches = list(
        hardware_pattern.finditer(
            original_text
        )
    )

    if len(hardware_matches) != 1:
        print(
            "FAIL: Expected exactly one <hardware> block, "
            f"found {len(hardware_matches)}."
        )

        overall_success = False
        continue

    hardware_match = hardware_matches[0]
    hardware_body = hardware_match.group(2)

    operations: list[str] = []

    try:
        for parameter_name, parameter_value in (
            REQUIRED_PARAMETERS.items()
        ):
            hardware_body, operation = (
                upsert_parameter(
                    hardware_body,
                    parameter_name,
                    parameter_value,
                )
            )

            operations.append(operation)

    except Exception as error:
        print("FAIL:", type(error).__name__, error)
        overall_success = False
        continue

    updated_hardware_block = (
        hardware_match.group(1)
        + hardware_body
        + hardware_match.group(3)
    )

    updated_text = (
        original_text[:hardware_match.start()]
        + updated_hardware_block
        + original_text[hardware_match.end():]
    )

    # Verify that each required parameter occurs exactly once.
    file_valid = True

    for parameter_name, parameter_value in (
        REQUIRED_PARAMETERS.items()
    ):
        expected_text = (
            f'<param name="{parameter_name}">'
            f'{parameter_value}'
            f'</param>'
        )

        occurrence_count = updated_text.count(
            expected_text
        )

        print(
            f"{parameter_name}: "
            f"expected occurrence count={occurrence_count}"
        )

        if occurrence_count != 1:
            file_valid = False

    if not file_valid:
        print("FAIL: Generated parameter layout is invalid.")
        overall_success = False
        continue

    if updated_text == original_text:
        print("INFO: File already contained the required values.")

    else:
        backup_path = xacro_path.with_name(
            xacro_path.name
            + f".before_odom_repair_{timestamp}"
        )

        shutil.copy2(
            xacro_path,
            backup_path,
        )

        xacro_path.write_text(
            updated_text,
            encoding="utf-8",
        )

        print("Backup:", backup_path)

    for operation in operations:
        print("PASS:", operation)

    print("PASS: Xacro odometry parameters are correct.")


print()

if overall_success:
    print("RESULT: ODOMETRY XACRO REPAIR PASSED.")
else:
    print("RESULT: ODOMETRY XACRO REPAIR FAILED.")
