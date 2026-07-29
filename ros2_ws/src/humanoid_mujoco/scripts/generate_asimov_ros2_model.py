#!/usr/bin/env python3

"""Generate an ASIMO MJCF integration model with ROS 2 position actuators."""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path
from typing import Any

import mujoco
import numpy as np
import yaml


GENERATED_BEGIN = (
    "<!-- BEGIN GENERATED HUMANOID ROS2 ACTUATORS -->"
)

GENERATED_END = (
    "<!-- END GENERATED HUMANOID ROS2 ACTUATORS -->"
)


def parse_arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Generate an ASIMO MJCF file containing explicit "
            "MuJoCo position actuators and a startup keyframe."
        )
    )

    parser.add_argument(
        "config",
        type=Path,
        help="Actuator YAML configuration.",
    )

    parser.add_argument(
        "--package-root",
        type=Path,
        default=Path("."),
        help=(
            "humanoid_mujoco package root. "
            "Defaults to the current directory."
        ),
    )

    return parser.parse_args()


def load_yaml(path: Path) -> dict[str, Any]:
    if not path.is_file():
        raise FileNotFoundError(
            f"Configuration file does not exist: {path}"
        )

    content = yaml.safe_load(
        path.read_text(encoding="utf-8")
    )

    if not isinstance(content, dict):
        raise ValueError(
            "YAML root must be a dictionary."
        )

    return content


def require_string(
    mapping: dict[str, Any],
    key: str,
) -> str:
    value = mapping.get(key)

    if not isinstance(value, str) or not value.strip():
        raise ValueError(
            f"'{key}' must be a nonempty string."
        )

    return value.strip()


def require_positive_float(
    mapping: dict[str, Any],
    key: str,
) -> float:
    try:
        value = float(mapping[key])
    except (KeyError, TypeError, ValueError) as exception:
        raise ValueError(
            f"'{key}' must be a positive number."
        ) from exception

    if not math.isfinite(value) or value <= 0.0:
        raise ValueError(
            f"'{key}' must be finite and greater than zero."
        )

    return value


def format_number(value: float) -> str:
    if not math.isfinite(value):
        raise ValueError(
            f"Cannot serialize non-finite value: {value}"
        )

    return f"{value:.12g}"


def format_vector(values: np.ndarray | list[float]) -> str:
    return " ".join(
        format_number(float(value))
        for value in values
    )


def validate_source_xml(source_text: str) -> None:
    if GENERATED_BEGIN in source_text:
        raise ValueError(
            "The source model already contains the generated marker. "
            "Use the original asimov.xml as the source."
        )

    if re.search(
        r"<actuator(?:\s|>)",
        source_text,
        flags=re.IGNORECASE,
    ):
        raise ValueError(
            "The source model already contains an actuator section. "
            "Inspect it before generating another actuator set."
        )

    if re.search(
        r"<keyframe(?:\s|>)",
        source_text,
        flags=re.IGNORECASE,
    ):
        raise ValueError(
            "The source model already contains a keyframe section. "
            "Merge keyframes deliberately instead of generating another."
        )

    if "</mujoco>" not in source_text:
        raise ValueError(
            "Source XML does not contain a closing </mujoco> tag."
        )


def inspect_actuator_specifications(
    model: mujoco.MjModel,
    entries: list[dict[str, Any]],
) -> tuple[
    list[dict[str, Any]],
    list[float],
]:
    if not entries:
        raise ValueError(
            "The actuator configuration is empty."
        )

    seen_ros_names: set[str] = set()
    seen_mujoco_joints: set[str] = set()

    inspected: list[dict[str, Any]] = []
    home_controls: list[float] = []

    for index, entry in enumerate(entries):
        if not isinstance(entry, dict):
            raise ValueError(
                f"Actuator entry {index} is not a dictionary."
            )

        ros_joint = require_string(
            entry,
            "ros_joint",
        )

        mujoco_joint = require_string(
            entry,
            "mujoco_joint",
        )

        kp = require_positive_float(
            entry,
            "kp",
        )

        dampratio = require_positive_float(
            entry,
            "dampratio",
        )

        force_limit = require_positive_float(
            entry,
            "force_limit",
        )

        if ros_joint in seen_ros_names:
            raise ValueError(
                f"Duplicate ROS joint/actuator name: {ros_joint}"
            )

        if mujoco_joint in seen_mujoco_joints:
            raise ValueError(
                "Multiple generated actuators target the same "
                f"MuJoCo joint: {mujoco_joint}"
            )

        seen_ros_names.add(ros_joint)
        seen_mujoco_joints.add(mujoco_joint)

        joint_id = mujoco.mj_name2id(
            model,
            mujoco.mjtObj.mjOBJ_JOINT,
            mujoco_joint,
        )

        if joint_id < 0:
            raise ValueError(
                f"MuJoCo joint does not exist: {mujoco_joint}"
            )

        joint_type = int(
            model.jnt_type[joint_id]
        )

        if joint_type != int(
            mujoco.mjtJoint.mjJNT_HINGE
        ):
            raise ValueError(
                f"{mujoco_joint} is not a hinge joint."
            )

        if not bool(model.jnt_limited[joint_id]):
            raise ValueError(
                f"{mujoco_joint} has no active joint limits. "
                "A commissioning position actuator requires "
                "a finite target range."
            )

        joint_range = np.asarray(
            model.jnt_range[joint_id],
            dtype=float,
        )

        control_min = float(joint_range[0])
        control_max = float(joint_range[1])

        if (
            not math.isfinite(control_min)
            or not math.isfinite(control_max)
            or control_min >= control_max
        ):
            raise ValueError(
                f"Invalid range for {mujoco_joint}: "
                f"{joint_range.tolist()}"
            )

        qpos_address = int(
            model.jnt_qposadr[joint_id]
        )

        home_control = float(
            model.qpos0[qpos_address]
        )

        if not (
            control_min
            <= home_control
            <= control_max
        ):
            raise ValueError(
                f"Reference position for {mujoco_joint} "
                f"({home_control}) is outside its range "
                f"[{control_min}, {control_max}]."
            )

        inspected.append(
            {
                "index": index,
                "ros_joint": ros_joint,
                "mujoco_joint": mujoco_joint,
                "joint_id": int(joint_id),
                "qpos_address": qpos_address,
                "control_min": control_min,
                "control_max": control_max,
                "home_control": home_control,
                "kp": kp,
                "dampratio": dampratio,
                "force_limit": force_limit,
            }
        )

        home_controls.append(home_control)

    return inspected, home_controls


def build_generated_xml_block(
    inspected: list[dict[str, Any]],
    qpos0: np.ndarray,
    home_controls: list[float],
    keyframe_name: str,
) -> str:
    lines: list[str] = []

    lines.append("")
    lines.append(f"  {GENERATED_BEGIN}")
    lines.append("")
    lines.append("  <actuator>")

    for actuator in inspected:
        lines.extend(
            [
                "    <position",
                (
                    "      name="
                    f"\"{actuator['ros_joint']}\""
                ),
                (
                    "      joint="
                    f"\"{actuator['mujoco_joint']}\""
                ),
                (
                    "      kp="
                    f"\"{format_number(actuator['kp'])}\""
                ),
                (
                    "      dampratio="
                    f"\"{format_number(actuator['dampratio'])}\""
                ),
                '      ctrllimited="true"',
                (
                    "      ctrlrange=\""
                    f"{format_number(actuator['control_min'])} "
                    f"{format_number(actuator['control_max'])}"
                    "\""
                ),
                '      forcelimited="true"',
                (
                    "      forcerange=\""
                    f"-{format_number(actuator['force_limit'])} "
                    f"{format_number(actuator['force_limit'])}"
                    "\""
                ),
                "    />",
                "",
            ]
        )

    lines.append("  </actuator>")
    lines.append("")
    lines.append("  <keyframe>")
    lines.append("    <key")
    lines.append(
        f'      name="{keyframe_name}"'
    )
    lines.append(
        f'      qpos="{format_vector(qpos0)}"'
    )
    lines.append(
        f'      ctrl="{format_vector(home_controls)}"'
    )
    lines.append("    />")
    lines.append("  </keyframe>")
    lines.append("")
    lines.append(f"  {GENERATED_END}")
    lines.append("")

    return "\n".join(lines)


def write_generated_model(
    source_text: str,
    generated_block: str,
    output_path: Path,
) -> None:
    closing_index = source_text.rfind(
        "</mujoco>"
    )

    if closing_index < 0:
        raise ValueError(
            "Closing </mujoco> tag was not found."
        )

    generated_text = (
        source_text[:closing_index].rstrip()
        + "\n"
        + generated_block
        + "</mujoco>\n"
    )

    output_path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    output_path.write_text(
        generated_text,
        encoding="utf-8",
    )


def validate_generated_model(
    generated_path: Path,
    inspected: list[dict[str, Any]],
    keyframe_name: str,
) -> dict[str, Any]:
    generated_model = mujoco.MjModel.from_xml_path(
        str(generated_path)
    )

    errors: list[str] = []
    actuator_results: list[dict[str, Any]] = []

    if generated_model.nu != len(inspected):
        errors.append(
            "Generated actuator count mismatch: "
            f"expected {len(inspected)}, "
            f"compiled {generated_model.nu}."
        )

    for expected in inspected:
        actuator_id = mujoco.mj_name2id(
            generated_model,
            mujoco.mjtObj.mjOBJ_ACTUATOR,
            expected["ros_joint"],
        )

        result: dict[str, Any] = {
            "ros_joint": expected["ros_joint"],
            "mujoco_joint": expected["mujoco_joint"],
            "actuator_id": int(actuator_id),
            "exists": actuator_id >= 0,
            "targets_expected_joint": False,
        }

        if actuator_id < 0:
            errors.append(
                "Generated actuator does not exist: "
                f"{expected['ros_joint']}"
            )

            actuator_results.append(result)
            continue

        target_joint_id = int(
            generated_model.actuator_trnid[
                actuator_id,
                0,
            ]
        )

        expected_joint_id = mujoco.mj_name2id(
            generated_model,
            mujoco.mjtObj.mjOBJ_JOINT,
            expected["mujoco_joint"],
        )

        result["target_joint_id"] = target_joint_id
        result["expected_joint_id"] = int(
            expected_joint_id
        )

        result["targets_expected_joint"] = (
            target_joint_id == expected_joint_id
        )

        if not result["targets_expected_joint"]:
            errors.append(
                f"{expected['ros_joint']} targets joint ID "
                f"{target_joint_id}, expected "
                f"{expected_joint_id}."
            )

        actuator_results.append(result)

    keyframe_id = mujoco.mj_name2id(
        generated_model,
        mujoco.mjtObj.mjOBJ_KEY,
        keyframe_name,
    )

    if keyframe_id < 0:
        errors.append(
            f"Generated keyframe does not exist: "
            f"{keyframe_name}"
        )

    return {
        "success": not errors,
        "errors": errors,
        "compiled_dimensions": {
            "nbody": int(generated_model.nbody),
            "njnt": int(generated_model.njnt),
            "nq": int(generated_model.nq),
            "nv": int(generated_model.nv),
            "nu": int(generated_model.nu),
            "nkey": int(generated_model.nkey),
            "nsensor": int(generated_model.nsensor),
        },
        "keyframe_name": keyframe_name,
        "keyframe_id": int(keyframe_id),
        "actuators": actuator_results,
    }


def main() -> int:
    arguments = parse_arguments()

    package_root = (
        arguments.package_root
        .expanduser()
        .resolve()
    )

    config_path = (
        arguments.config
        .expanduser()
        .resolve()
    )

    try:
        config = load_yaml(config_path)

        source_relative = require_string(
            config,
            "source_model",
        )

        output_relative = require_string(
            config,
            "output_model",
        )

        report_relative = require_string(
            config,
            "report_file",
        )

        keyframe_name = require_string(
            config,
            "keyframe_name",
        )

        entries = config.get("actuators")

        if not isinstance(entries, list):
            raise ValueError(
                "'actuators' must be a list."
            )

        source_path = (
            package_root / source_relative
        ).resolve()

        output_path = (
            package_root / output_relative
        ).resolve()

        report_path = (
            package_root / report_relative
        ).resolve()

        if not source_path.is_file():
            raise FileNotFoundError(
                f"Source model does not exist: "
                f"{source_path}"
            )

        source_text = source_path.read_text(
            encoding="utf-8"
        )

        validate_source_xml(source_text)

        source_model = mujoco.MjModel.from_xml_path(
            str(source_path)
        )

        inspected, home_controls = (
            inspect_actuator_specifications(
                source_model,
                entries,
            )
        )

        generated_block = build_generated_xml_block(
            inspected=inspected,
            qpos0=np.asarray(
                source_model.qpos0,
                dtype=float,
            ),
            home_controls=home_controls,
            keyframe_name=keyframe_name,
        )

        write_generated_model(
            source_text=source_text,
            generated_block=generated_block,
            output_path=output_path,
        )

        validation = validate_generated_model(
            generated_path=output_path,
            inspected=inspected,
            keyframe_name=keyframe_name,
        )

        report = {
            "source_model": str(source_path),
            "output_model": str(output_path),
            "configured_actuator_count": len(
                inspected
            ),
            "actuator_configuration": inspected,
            "validation": validation,
        }

        report_path.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        report_path.write_text(
            json.dumps(
                report,
                indent=2,
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )

    except Exception as exception:
        print(
            f"ERROR: {exception}",
            file=sys.stderr,
        )
        return 1

    print()
    print("=== ASIMO ROS 2 MJCF Generation ===")
    print(f"Source: {source_path}")
    print(f"Output: {output_path}")
    print(
        f"Configured actuators: {len(inspected)}"
    )
    print(
        "Compiled actuators: "
        f"{validation['compiled_dimensions']['nu']}"
    )
    print(
        "Compiled keyframes: "
        f"{validation['compiled_dimensions']['nkey']}"
    )
    print(f"Keyframe: {keyframe_name}")
    print()

    for actuator in inspected:
        print(
            f"[{actuator['index']:02d}] "
            f"{actuator['ros_joint']} -> "
            f"{actuator['mujoco_joint']} "
            f"range=["
            f"{actuator['control_min']:.6f}, "
            f"{actuator['control_max']:.6f}"
            f"] "
            f"home={actuator['home_control']:.6f}"
        )

    print()
    print(f"Report: {report_path}")

    if validation["success"]:
        print("PASS: generated MJCF validation succeeded.")
        return 0

    print("FAIL: generated MJCF validation failed.")

    for error in validation["errors"]:
        print(f"  - {error}")

    return 2


if __name__ == "__main__":
    raise SystemExit(main())
