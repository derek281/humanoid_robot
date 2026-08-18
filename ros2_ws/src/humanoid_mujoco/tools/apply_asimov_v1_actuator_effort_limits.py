#!/usr/bin/env python3

"""
Apply ASIMOV v1 joint-effort limits to the canonical MJCF source tree.

The tool:

1. Loads the actuator-model-independent YAML mapping.
2. Recursively follows MJCF <include file="..."> elements.
3. Locates the actuator that targets every actuated joint.
4. Sets:
       ctrlrange  = ± rated torque
       forcerange = ± peak torque
5. Preserves gear and gain values.
6. Creates timestamped backups.
7. Compiles the complete model and verifies all 23 actuators.

The resulting ros2_control effort command is interpreted in N·m because
the compiled model uses gain=1 and gear=1 for each hinge transmission.
"""

from __future__ import annotations

from datetime import datetime
import math
from pathlib import Path
import re
import shutil
from typing import Dict, Set
import xml.etree.ElementTree as ET

import mujoco
import yaml


ROOT_MODEL_PATH = Path(
    "/home/member1/robot_project/humanoid_robot/ros2_ws/src/"
    "humanoid_mujoco/models/asimo/xmls/asimov_integration.xml"
)

CONFIGURATION_PATH = Path(
    "/home/member1/robot_project/humanoid_robot/ros2_ws/src/"
    "humanoid_mujoco/config/"
    "asimov_v1_actuator_torque_limits.yaml"
)

ACTUATOR_TAG_PATTERN = re.compile(
    r"<(?P<kind>"
    r"motor|general|position|velocity|intvelocity|"
    r"damper|cylinder|muscle"
    r")\b(?P<attributes>[^<>]*?)(?P<closing>/?)>",
    flags=re.IGNORECASE | re.DOTALL,
)

JOINT_ATTRIBUTE_PATTERN = re.compile(
    r"\bjoint\s*=\s*([\"'])(?P<joint_name>.*?)\1",
    flags=re.DOTALL,
)


def collect_xml_files(
    path: Path,
    collected: Set[Path],
) -> None:
    """Recursively collect the root MJCF and every included XML file."""

    resolved_path = path.resolve()

    if resolved_path in collected:
        return

    if not resolved_path.is_file():
        raise FileNotFoundError(
            f"Referenced MJCF file is missing: {resolved_path}"
        )

    collected.add(resolved_path)

    root = ET.parse(
        resolved_path
    ).getroot()

    for element in root.iter():
        local_tag = element.tag.split("}")[-1]

        if local_tag != "include":
            continue

        included_name = element.attrib.get(
            "file",
            "",
        ).strip()

        if not included_name:
            raise RuntimeError(
                f"Empty include filename in {resolved_path}"
            )

        collect_xml_files(
            resolved_path.parent / included_name,
            collected,
        )


def set_xml_attribute(
    tag_text: str,
    attribute_name: str,
    attribute_value: str,
) -> str:
    """Replace or append one attribute inside an XML start tag."""

    pattern = re.compile(
        rf"(\s{re.escape(attribute_name)}\s*=\s*)"
        rf"([\"'])(.*?)\2",
        flags=re.DOTALL,
    )

    if pattern.search(tag_text):
        return pattern.sub(
            lambda match: (
                f'{match.group(1)}"{attribute_value}"'
            ),
            tag_text,
            count=1,
        )

    closing_index = tag_text.rfind("/>")

    if closing_index < 0:
        closing_index = tag_text.rfind(">")

    if closing_index < 0:
        raise RuntimeError(
            f"Malformed actuator tag: {tag_text}"
        )

    return (
        tag_text[:closing_index]
        + f' {attribute_name}="{attribute_value}"'
        + tag_text[closing_index:]
    )


def format_number(value: float) -> str:
    """Produce a compact, deterministic MJCF number."""

    return f"{float(value):.9g}"


if not ROOT_MODEL_PATH.is_file():
    raise FileNotFoundError(
        f"Canonical MJCF is missing: {ROOT_MODEL_PATH}"
    )

if not CONFIGURATION_PATH.is_file():
    raise FileNotFoundError(
        f"Torque-limit configuration is missing: "
        f"{CONFIGURATION_PATH}"
    )

configuration = yaml.safe_load(
    CONFIGURATION_PATH.read_text(
        encoding="utf-8"
    )
)

model_limits: Dict[str, Dict[str, float]] = (
    configuration.get(
        "actuator_models",
        {},
    )
)

joint_models: Dict[str, str] = (
    configuration.get(
        "joint_actuator_models",
        {},
    )
)

if len(joint_models) != 23:
    raise RuntimeError(
        "Expected exactly 23 actuated-joint mappings, "
        f"received {len(joint_models)}"
    )

joint_limits: Dict[
    str,
    Dict[str, float],
] = {}

for joint_name, actuator_model in joint_models.items():
    if actuator_model not in model_limits:
        raise RuntimeError(
            f"{joint_name} references unknown actuator model "
            f"{actuator_model}"
        )

    rated_torque = float(
        model_limits[
            actuator_model
        ]["rated_torque_nm"]
    )

    peak_torque = float(
        model_limits[
            actuator_model
        ]["peak_torque_nm"]
    )

    if rated_torque <= 0.0:
        raise RuntimeError(
            f"Invalid rated torque for {actuator_model}"
        )

    if peak_torque <= rated_torque:
        raise RuntimeError(
            f"Invalid peak torque for {actuator_model}"
        )

    joint_limits[joint_name] = {
        "rated_torque_nm": rated_torque,
        "peak_torque_nm": peak_torque,
    }

xml_files: Set[Path] = set()

collect_xml_files(
    ROOT_MODEL_PATH,
    xml_files,
)

source_text: Dict[Path, str] = {
    path: path.read_text(
        encoding="utf-8"
    )
    for path in xml_files
}

occurrences: Dict[str, int] = {
    joint_name: 0
    for joint_name in joint_limits
}

for path, text in source_text.items():
    for match in ACTUATOR_TAG_PATTERN.finditer(text):
        tag_text = match.group(0)

        joint_match = (
            JOINT_ATTRIBUTE_PATTERN.search(
                tag_text
            )
        )

        if joint_match is None:
            continue

        joint_name = joint_match.group(
            "joint_name"
        )

        if joint_name in occurrences:
            occurrences[joint_name] += 1

invalid_occurrences = {
    joint_name: count
    for joint_name, count in occurrences.items()
    if count != 1
}

if invalid_occurrences:
    for joint_name, count in sorted(
        invalid_occurrences.items()
    ):
        print(
            f"STOP: {joint_name} occurs in {count} actuator tags; "
            "expected exactly one"
        )

    raise RuntimeError(
        "MJCF actuator occurrence audit failed"
    )

modified_text: Dict[Path, str] = {}
modified_counts: Dict[str, int] = {
    joint_name: 0
    for joint_name in joint_limits
}


def update_actuator_tag(
    match: re.Match,
) -> str:
    """Apply rated/peak torque limits to one actuator tag."""

    tag_text = match.group(0)

    joint_match = JOINT_ATTRIBUTE_PATTERN.search(
        tag_text
    )

    if joint_match is None:
        return tag_text

    joint_name = joint_match.group(
        "joint_name"
    )

    if joint_name not in joint_limits:
        return tag_text

    rated_torque = joint_limits[
        joint_name
    ]["rated_torque_nm"]

    peak_torque = joint_limits[
        joint_name
    ]["peak_torque_nm"]

    tag_text = set_xml_attribute(
        tag_text,
        "ctrllimited",
        "true",
    )

    tag_text = set_xml_attribute(
        tag_text,
        "ctrlrange",
        (
            f"{format_number(-rated_torque)} "
            f"{format_number(rated_torque)}"
        ),
    )

    tag_text = set_xml_attribute(
        tag_text,
        "forcelimited",
        "true",
    )

    tag_text = set_xml_attribute(
        tag_text,
        "forcerange",
        (
            f"{format_number(-peak_torque)} "
            f"{format_number(peak_torque)}"
        ),
    )

    modified_counts[joint_name] += 1

    return tag_text


for path, text in source_text.items():
    updated_text = ACTUATOR_TAG_PATTERN.sub(
        update_actuator_tag,
        text,
    )

    if updated_text != text:
        modified_text[path] = updated_text

invalid_modifications = {
    joint_name: count
    for joint_name, count in modified_counts.items()
    if count != 1
}

if invalid_modifications:
    for joint_name, count in sorted(
        invalid_modifications.items()
    ):
        print(
            f"STOP: {joint_name} was modified {count} times; "
            "expected exactly once"
        )

    raise RuntimeError(
        "MJCF modification-count audit failed"
    )

timestamp = datetime.now().strftime(
    "%Y%m%d_%H%M%S"
)

backups: Dict[Path, Path] = {}

for path in modified_text:
    backup_path = path.with_name(
        path.name
        + ".before_actuator_effort_limit_repair_"
        + timestamp
    )

    shutil.copy2(
        path,
        backup_path,
    )

    backups[path] = backup_path

    print(
        f"PASS: Backup created: {backup_path}"
    )

try:
    for path, text in modified_text.items():
        path.write_text(
            text,
            encoding="utf-8",
        )

    compiled_model = mujoco.MjModel.from_xml_path(
        str(ROOT_MODEL_PATH)
    )

    if int(compiled_model.nu) != 23:
        raise RuntimeError(
            "Expected 23 compiled actuators, "
            f"received {compiled_model.nu}"
        )

    joint_transmission_types = {
        int(mujoco.mjtTrn.mjTRN_JOINT),
    }

    if hasattr(
        mujoco.mjtTrn,
        "mjTRN_JOINTINPARENT",
    ):
        joint_transmission_types.add(
            int(
                mujoco.mjtTrn.mjTRN_JOINTINPARENT
            )
        )

    print()
    print("Compiled actuator effort-limit verification")
    print("=" * 116)

    for joint_name, limits in joint_limits.items():
        joint_id = mujoco.mj_name2id(
            compiled_model,
            mujoco.mjtObj.mjOBJ_JOINT,
            joint_name,
        )

        if joint_id < 0:
            raise RuntimeError(
                f"Compiled joint is missing: {joint_name}"
            )

        matching_actuators = []

        for actuator_id in range(
            int(compiled_model.nu)
        ):
            if (
                int(
                    compiled_model.actuator_trntype[
                        actuator_id
                    ]
                )
                in joint_transmission_types
                and int(
                    compiled_model.actuator_trnid[
                        actuator_id,
                        0,
                    ]
                )
                == int(joint_id)
            ):
                matching_actuators.append(
                    actuator_id
                )

        if len(matching_actuators) != 1:
            raise RuntimeError(
                f"{joint_name} maps to actuator IDs "
                f"{matching_actuators}"
            )

        actuator_id = int(
            matching_actuators[0]
        )

        gear = float(
            compiled_model.actuator_gear[
                actuator_id,
                0,
            ]
        )

        gain = float(
            compiled_model.actuator_gainprm[
                actuator_id,
                0,
            ]
        )

        control_lower = float(
            compiled_model.actuator_ctrlrange[
                actuator_id,
                0,
            ]
        )

        control_upper = float(
            compiled_model.actuator_ctrlrange[
                actuator_id,
                1,
            ]
        )

        force_lower = float(
            compiled_model.actuator_forcerange[
                actuator_id,
                0,
            ]
        )

        force_upper = float(
            compiled_model.actuator_forcerange[
                actuator_id,
                1,
            ]
        )

        rated = float(
            limits["rated_torque_nm"]
        )

        peak = float(
            limits["peak_torque_nm"]
        )

        checks = [
            bool(
                compiled_model.actuator_ctrllimited[
                    actuator_id
                ]
            ),
            bool(
                compiled_model.actuator_forcelimited[
                    actuator_id
                ]
            ),
            math.isclose(
                gear,
                1.0,
                abs_tol=1.0e-12,
            ),
            math.isclose(
                gain,
                1.0,
                abs_tol=1.0e-12,
            ),
            math.isclose(
                control_lower,
                -rated,
                abs_tol=1.0e-9,
            ),
            math.isclose(
                control_upper,
                rated,
                abs_tol=1.0e-9,
            ),
            math.isclose(
                force_lower,
                -peak,
                abs_tol=1.0e-9,
            ),
            math.isclose(
                force_upper,
                peak,
                abs_tol=1.0e-9,
            ),
        ]

        if not all(checks):
            raise RuntimeError(
                f"Compiled effort-limit verification failed for "
                f"{joint_name}"
            )

        print(
            f"PASS: {joint_name:<34} "
            f"rated=±{rated:6.1f} N·m  "
            f"peak=±{peak:6.1f} N·m"
        )

except Exception:
    for path, backup_path in backups.items():
        shutil.copy2(
            backup_path,
            path,
        )

    print(
        "STOP: Verification failed; original XML files "
        "were restored from backups."
    )

    raise

print("=" * 116)
print(
    "PASS: All 23 MJCF effort interfaces now use "
    "rated/peak torque units."
)
