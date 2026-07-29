#!/usr/bin/env python3

"""Ensure that the ASIMOV ros2_control Xacro publishes free-base odometry.

Problem
-------
The sensor runtime publishes joint, IMU and foot-wrench topics, but does not
publish:

    /simulator/floating_base_state

The MuJoCo hardware interface requires these hardware parameters:

    odom_free_joint_name
    odom_topic

This script guarantees that the enhanced sensor Xacro contains:

    <param name="odom_free_joint_name">floating_base</param>
    <param name="odom_topic">/simulator/floating_base_state</param>

Safety
------
1. The script edits only the enhanced sensor Xacro.
2. A timestamped backup is created before modification.
3. Exactly one <hardware> section is required.
4. Existing parameters are replaced rather than duplicated.
5. The script does not start ROS 2 or MuJoCo.
"""

from __future__ import annotations

import re
import shutil
from datetime import datetime
from pathlib import Path


XACRO_PATH = Path(
    "/home/member1/robot_project/humanoid_robot/"
    "ros2_ws/src/humanoid_mujoco/urdf/"
    "asimov_mujoco_control_sensors.urdf.xacro"
)

REQUIRED_PARAMETERS = {
    "odom_free_joint_name": "floating_base",
    "odom_topic": "/simulator/floating_base_state",
}


def update_parameter(
    hardware_text: str,
    parameter_name: str,
    parameter_value: str,
) -> tuple[str, str]:
    """Insert or replace one hardware parameter.

    Returns
    -------
    updated hardware text
    operation description
    """

    pattern = re.compile(
        r'(<param\s+name=["\']'
        + re.escape(parameter_name)
        + r'["\']\s*>).*?(</param>)',
        flags=re.DOTALL,
    )

    matches = list(
        pattern.finditer(hardware_text)
    )

    if len(matches) > 1:
        raise RuntimeError(
            f"More than one {parameter_name!r} parameter exists."
        )

    replacement = (
        rf'\1{parameter_value}\2'
    )

    if len(matches) == 1:
        updated_text = pattern.sub(
            replacement,
            hardware_text,
            count=1,
        )

        return (
            updated_text,
            f"updated {parameter_name}",
        )

    plugin_indent_match = re.search(
        r'\n([ \t]*)<plugin>',
        hardware_text,
    )

    if plugin_indent_match is None:
        indentation = "      "
    else:
        indentation = plugin_indent_match.group(1)

    inserted_parameter = (
        "\n"
        + indentation
        + f'<param name="{parameter_name}">'
        + parameter_value
        + "</param>"
    )

    updated_text = (
        hardware_text.rstrip()
        + inserted_parameter
        + "\n"
    )

    return (
        updated_text,
        f"inserted {parameter_name}",
    )


if not XACRO_PATH.is_file():
    print("FAIL: Enhanced sensor Xacro is missing.")
    print("Path:", XACRO_PATH)

else:
    original_text = XACRO_PATH.read_text(
        encoding="utf-8"
    )

    hardware_open_count = original_text.count(
        "<hardware>"
    )

    hardware_close_count = original_text.count(
        "</hardware>"
    )

    if (
        hardware_open_count != 1
        or hardware_close_count != 1
    ):
        print(
            "FAIL: Expected exactly one hardware section."
        )
        print(
            "Opening tags:",
            hardware_open_count,
        )
        print(
            "Closing tags:",
            hardware_close_count,
        )

    else:
        hardware_start = (
            original_text.index("<hardware>")
            + len("<hardware>")
        )

        hardware_end = original_text.index(
            "</hardware>",
            hardware_start,
        )

        hardware_text = original_text[
            hardware_start:hardware_end
        ]

        operations: list[str] = []

        for name, value in REQUIRED_PARAMETERS.items():
            hardware_text, operation = (
                update_parameter(
                    hardware_text,
                    name,
                    value,
                )
            )

            operations.append(operation)

        updated_text = (
            original_text[:hardware_start]
            + hardware_text
            + original_text[hardware_end:]
        )

        timestamp = datetime.now().strftime(
            "%Y%m%d_%H%M%S"
        )

        backup_path = XACRO_PATH.with_name(
            XACRO_PATH.name
            + f".before_odom_repair_{timestamp}"
        )

        shutil.copy2(
            XACRO_PATH,
            backup_path,
        )

        XACRO_PATH.write_text(
            updated_text,
            encoding="utf-8",
        )

        print("Backup:", backup_path)

        for operation in operations:
            print("PASS:", operation)

        print(
            "PASS: Floating-base odometry parameters repaired."
        )
