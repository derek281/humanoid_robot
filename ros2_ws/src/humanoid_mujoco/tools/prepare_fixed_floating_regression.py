#!/usr/bin/env python3

"""Prepare and validate an ASIMOV fixed-base regression model.

The canonical floating model is never modified.

Generated model
---------------
asimov_fixed_base_regression.xml

Fixed-base implementation
-------------------------
A MuJoCo weld equality attaches pelvis_link to the world. The floating_base
free joint remains present, preserving nq, nv, sensors, odometry and the ROS
interface layout.

Offline perturbation test
-------------------------
The same external pelvis force and torque are applied to both models:

- the floating model should move significantly;
- the welded fixed model should remain close to its reference pose.

This tool does not start ROS 2.
"""

from __future__ import annotations

import hashlib
import json
import math
import xml.etree.ElementTree as ET
from pathlib import Path

import mujoco
import numpy as np


CANONICAL_MODEL = Path(
    "/home/member1/robot_project/humanoid_robot/"
    "ros2_ws/src/humanoid_mujoco/models/asimo/xmls/"
    "asimov_integration.xml"
)

FIXED_MODEL = Path(
    "/home/member1/robot_project/humanoid_robot/"
    "ros2_ws/src/humanoid_mujoco/models/asimo/xmls/"
    "asimov_fixed_base_regression.xml"
)

REPORT_PATH = Path(
    "/home/member1/robot_project/humanoid_robot/"
    "ros2_ws/logs/component_00_06/base_mode_regression/"
    "offline_fixed_floating_report.json"
)

FREE_JOINT_NAME = "floating_base"
PELVIS_BODY_NAME = "pelvis_link"
WELD_NAME = "fixed_base_regression_weld"

EXPECTED_DIMENSIONS = {
    "nq": 34,
    "nv": 33,
    "nu": 23,
    "nsensor": 9,
    "nsensordata": 28,
}


def sha256(path: Path) -> str:
    """Calculate a file checksum."""

    return hashlib.sha256(
        path.read_bytes()
    ).hexdigest()


def quaternion_angle(
    first: np.ndarray,
    second: np.ndarray,
) -> float:
    """Calculate the unsigned angular distance between two quaternions."""

    first_normalized = (
        first / np.linalg.norm(first)
    )

    second_normalized = (
        second / np.linalg.norm(second)
    )

    dot_product = float(
        np.clip(
            abs(
                np.dot(
                    first_normalized,
                    second_normalized,
                )
            ),
            -1.0,
            1.0,
        )
    )

    return float(
        2.0 * math.acos(dot_product)
    )


def find_named_element(
    root: ET.Element,
    tag_name: str,
    object_name: str,
) -> ET.Element | None:
    """Find one named MJCF element anywhere in the document."""

    for element in root.iter(tag_name):
        if element.get("name") == object_name:
            return element

    return None


def insert_equality_section(
    root: ET.Element,
) -> ET.Element:
    """Find or create the top-level equality section."""

    existing = root.find("equality")

    if existing is not None:
        return existing

    equality = ET.Element("equality")

    # Place equality before dynamic declarations when possible.
    preferred_following_tags = {
        "tendon",
        "actuator",
        "sensor",
        "keyframe",
    }

    insertion_index = len(root)

    for index, child in enumerate(root):
        if child.tag in preferred_following_tags:
            insertion_index = index
            break

    root.insert(
        insertion_index,
        equality,
    )

    return equality


def generate_fixed_model() -> None:
    """Generate a fixed-base copy from the canonical floating model."""

    tree = ET.parse(
        CANONICAL_MODEL
    )

    root = tree.getroot()

    free_joint = find_named_element(
        root,
        "joint",
        FREE_JOINT_NAME,
    )

    if free_joint is None:
        # The MJCF may use the freejoint shortcut.
        free_joint = find_named_element(
            root,
            "freejoint",
            FREE_JOINT_NAME,
        )

    if free_joint is None:
        raise RuntimeError(
            f"Required free joint was not found: {FREE_JOINT_NAME}"
        )

    pelvis_body = find_named_element(
        root,
        "body",
        PELVIS_BODY_NAME,
    )

    if pelvis_body is None:
        raise RuntimeError(
            f"Required pelvis body was not found: {PELVIS_BODY_NAME}"
        )

    equality = insert_equality_section(
        root
    )

    # Repeated execution must not duplicate the weld.
    for weld in list(
        equality.findall("weld")
    ):
        if weld.get("name") == WELD_NAME:
            equality.remove(weld)

    ET.SubElement(
        equality,
        "weld",
        {
            "name": WELD_NAME,
            "body1": PELVIS_BODY_NAME,
            "active": "true",
        },
    )

    ET.indent(
        tree,
        space="  ",
    )

    tree.write(
        FIXED_MODEL,
        encoding="utf-8",
        xml_declaration=True,
    )


def model_dimensions(
    model: mujoco.MjModel,
) -> dict[str, int]:
    """Return dimensions that must remain interface-compatible."""

    return {
        "nq": int(model.nq),
        "nv": int(model.nv),
        "nu": int(model.nu),
        "nsensor": int(model.nsensor),
        "nsensordata": int(
            model.nsensordata
        ),
    }


def pelvis_perturbation_response(
    model: mujoco.MjModel,
) -> dict[str, float]:
    """Apply the same external perturbation and measure pelvis motion."""

    data = mujoco.MjData(model)

    mujoco.mj_resetData(
        model,
        data,
    )

    mujoco.mj_forward(
        model,
        data,
    )

    pelvis_body_id = mujoco.mj_name2id(
        model,
        mujoco.mjtObj.mjOBJ_BODY,
        PELVIS_BODY_NAME,
    )

    if pelvis_body_id < 0:
        raise RuntimeError(
            "Compiled model does not contain pelvis_link."
        )

    initial_position = np.array(
        data.xpos[pelvis_body_id],
        dtype=float,
        copy=True,
    )

    initial_orientation = np.array(
        data.xquat[pelvis_body_id],
        dtype=float,
        copy=True,
    )

    # Apply a strong but finite lateral perturbation for 0.5 seconds.
    for _ in range(250):
        data.xfrc_applied[
            pelvis_body_id,
            0,
        ] = 300.0

        data.xfrc_applied[
            pelvis_body_id,
            5,
        ] = 40.0

        mujoco.mj_step(
            model,
            data,
        )

    # Remove the perturbation and allow a short response period.
    data.xfrc_applied[
        pelvis_body_id,
        :,
    ] = 0.0

    for _ in range(100):
        mujoco.mj_step(
            model,
            data,
        )

    final_position = np.array(
        data.xpos[pelvis_body_id],
        dtype=float,
        copy=True,
    )

    final_orientation = np.array(
        data.xquat[pelvis_body_id],
        dtype=float,
        copy=True,
    )

    return {
        "translation_m": float(
            np.linalg.norm(
                final_position
                - initial_position
            )
        ),
        "rotation_rad": (
            quaternion_angle(
                initial_orientation,
                final_orientation,
            )
        ),
    }


REPORT_PATH.parent.mkdir(
    parents=True,
    exist_ok=True,
)

canonical_checksum_before = sha256(
    CANONICAL_MODEL
)

generate_fixed_model()

canonical_checksum_after = sha256(
    CANONICAL_MODEL
)

floating_model = (
    mujoco.MjModel.from_xml_path(
        str(CANONICAL_MODEL)
    )
)

fixed_model = (
    mujoco.MjModel.from_xml_path(
        str(FIXED_MODEL)
    )
)

floating_dimensions = model_dimensions(
    floating_model
)

fixed_dimensions = model_dimensions(
    fixed_model
)

free_joint_id = mujoco.mj_name2id(
    floating_model,
    mujoco.mjtObj.mjOBJ_JOINT,
    FREE_JOINT_NAME,
)

fixed_free_joint_id = mujoco.mj_name2id(
    fixed_model,
    mujoco.mjtObj.mjOBJ_JOINT,
    FREE_JOINT_NAME,
)

weld_id = mujoco.mj_name2id(
    fixed_model,
    mujoco.mjtObj.mjOBJ_EQUALITY,
    WELD_NAME,
)

floating_response = (
    pelvis_perturbation_response(
        floating_model
    )
)

fixed_response = (
    pelvis_perturbation_response(
        fixed_model
    )
)

checks = {
    "canonical_unchanged": (
        canonical_checksum_before
        == canonical_checksum_after
    ),
    "floating_dimensions_expected": (
        floating_dimensions
        == EXPECTED_DIMENSIONS
    ),
    "fixed_dimensions_expected": (
        fixed_dimensions
        == EXPECTED_DIMENSIONS
    ),
    "dimensions_identical": (
        floating_dimensions
        == fixed_dimensions
    ),
    "floating_free_joint_present": (
        free_joint_id >= 0
    ),
    "fixed_free_joint_preserved": (
        fixed_free_joint_id >= 0
    ),
    "fixed_weld_present": (
        weld_id >= 0
    ),
    "fixed_has_one_additional_equality": (
        fixed_model.neq
        == floating_model.neq + 1
    ),
    "fixed_translation_constrained": (
        fixed_response["translation_m"]
        <= 0.01
    ),
    "fixed_rotation_constrained": (
        fixed_response["rotation_rad"]
        <= 0.02
    ),
    "floating_translation_response": (
        floating_response["translation_m"]
        >= 0.02
    ),
    "floating_moves_more_than_fixed": (
        floating_response["translation_m"]
        >= max(
            0.02,
            5.0
            * fixed_response[
                "translation_m"
            ],
        )
    ),
}

passed = all(
    checks.values()
)

report = {
    "section": "00-06.19",
    "status": (
        "passed"
        if passed
        else "failed"
    ),
    "mujoco_version": (
        mujoco.mj_versionString()
    ),
    "canonical_model": str(
        CANONICAL_MODEL
    ),
    "fixed_model": str(
        FIXED_MODEL
    ),
    "canonical_sha256": (
        canonical_checksum_after
    ),
    "floating_dimensions": (
        floating_dimensions
    ),
    "fixed_dimensions": (
        fixed_dimensions
    ),
    "floating_neq": int(
        floating_model.neq
    ),
    "fixed_neq": int(
        fixed_model.neq
    ),
    "floating_response": (
        floating_response
    ),
    "fixed_response": (
        fixed_response
    ),
    "checks": checks,
}

REPORT_PATH.write_text(
    json.dumps(
        report,
        indent=2,
    ),
    encoding="utf-8",
)

print("=" * 78)
print("SECTION 00-06.19 OFFLINE BASE-MODE REGRESSION")
print("=" * 78)

print("Canonical:", CANONICAL_MODEL)
print("Fixed:", FIXED_MODEL)
print("Canonical checksum:", canonical_checksum_after)
print("Floating dimensions:", floating_dimensions)
print("Fixed dimensions:", fixed_dimensions)
print("Floating equality count:", floating_model.neq)
print("Fixed equality count:", fixed_model.neq)
print("Floating response:", floating_response)
print("Fixed response:", fixed_response)

print()
print("Checks:")

for name, result in checks.items():
    print(
        f"  {name:42s}: "
        f"{'PASS' if result else 'FAIL'}"
    )

print()
print("Report:", REPORT_PATH)

if passed:
    print()
    print(
        "RESULT: Offline fixed/floating regression PASSED."
    )
else:
    print()
    print(
        "RESULT: Offline fixed/floating regression FAILED."
    )
