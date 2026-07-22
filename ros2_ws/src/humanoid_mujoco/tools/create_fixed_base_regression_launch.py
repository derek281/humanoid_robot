#!/usr/bin/env python3

"""Create the fixed-base regression launch from the floating launch.

Only the canonical MJCF filename is replaced.

The controller configuration, sensors, topics, node names, spawners and
contact process remain identical.
"""

from __future__ import annotations

from pathlib import Path


FLOATING_LAUNCH = Path(
    "/home/member1/robot_project/humanoid_robot/"
    "ros2_ws/src/humanoid_mujoco/launch/"
    "asimov_mujoco_state_sensors.launch.py"
)

FIXED_LAUNCH = Path(
    "/home/member1/robot_project/humanoid_robot/"
    "ros2_ws/src/humanoid_mujoco/launch/"
    "asimov_mujoco_fixed_base_sensors.launch.py"
)

FLOATING_MODEL_NAME = (
    "asimov_integration.xml"
)

FIXED_MODEL_NAME = (
    "asimov_fixed_base_regression.xml"
)


if not FLOATING_LAUNCH.is_file():
    print(
        "FAIL: Floating sensor launch is missing."
    )

else:
    source_text = FLOATING_LAUNCH.read_text(
        encoding="utf-8"
    )

    occurrence_count = source_text.count(
        FLOATING_MODEL_NAME
    )

    print(
        "Canonical model filename occurrences:",
        occurrence_count,
    )

    if occurrence_count != 1:
        print(
            "FAIL: Expected exactly one canonical model reference."
        )

    else:
        fixed_text = source_text.replace(
            FLOATING_MODEL_NAME,
            FIXED_MODEL_NAME,
            1,
        )

        fixed_text = fixed_text.replace(
            "Launch ASIMOV MuJoCo with joint and sensor-state publication.",
            "Launch the fixed-base ASIMOV MuJoCo regression runtime.",
            1,
        )

        FIXED_LAUNCH.write_text(
            fixed_text,
            encoding="utf-8",
        )

        print("Created:", FIXED_LAUNCH)
        print(
            "RESULT: Fixed-base launch generation PASSED."
        )
