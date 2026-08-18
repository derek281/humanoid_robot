#!/usr/bin/env python3

"""Inspect a MuJoCo humanoid model and write a JSON inventory report."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

import mujoco
import numpy as np


MESH_EXTENSIONS = {".stl", ".obj", ".dae", ".ply"}
TEXTURE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".bmp", ".tga"}
XML_EXTENSIONS = {".xml", ".mjcf"}


def parse_arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Inspect an ASIMO MuJoCo model."
    )
    parser.add_argument(
        "model",
        type=Path,
        help="Path to the main MJCF/XML scene file.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("asimo_model_inventory.json"),
        help="Output JSON report path.",
    )
    return parser.parse_args()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()

    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)

    return digest.hexdigest()


def object_name(
    model: mujoco.MjModel,
    object_type: mujoco.mjtObj,
    object_id: int,
) -> str | None:
    if object_id < 0:
        return None

    return mujoco.mj_id2name(
        model,
        object_type,
        int(object_id),
    )


def enum_name(enum_type: Any, value: int, prefix: str) -> str:
    integer_value = int(value)

    for attribute_name in dir(enum_type):
        if not attribute_name.startswith(prefix):
            continue

        try:
            attribute_value = int(getattr(enum_type, attribute_name))
        except (TypeError, ValueError):
            continue

        if attribute_value == integer_value:
            return attribute_name

    return f"UNKNOWN_{integer_value}"


def array_to_list(value: Any) -> list[Any]:
    return np.asarray(value).tolist()


def scan_model_files(model_path: Path) -> dict[str, list[dict[str, Any]]]:
    root = model_path.parent

    result: dict[str, list[dict[str, Any]]] = {
        "xml": [],
        "meshes": [],
        "textures": [],
        "other": [],
    }

    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue

        suffix = path.suffix.lower()

        entry = {
            "path": str(path.relative_to(root)),
            "size_bytes": path.stat().st_size,
            "sha256": sha256_file(path),
        }

        if suffix in XML_EXTENSIONS:
            result["xml"].append(entry)
        elif suffix in MESH_EXTENSIONS:
            result["meshes"].append(entry)
        elif suffix in TEXTURE_EXTENSIONS:
            result["textures"].append(entry)
        else:
            result["other"].append(entry)

    return result


def inspect_bodies(model: mujoco.MjModel) -> list[dict[str, Any]]:
    bodies: list[dict[str, Any]] = []

    for body_id in range(model.nbody):
        parent_id = int(model.body_parentid[body_id])

        bodies.append(
            {
                "id": body_id,
                "name": object_name(
                    model,
                    mujoco.mjtObj.mjOBJ_BODY,
                    body_id,
                ),
                "parent_id": parent_id,
                "parent_name": (
                    object_name(
                        model,
                        mujoco.mjtObj.mjOBJ_BODY,
                        parent_id,
                    )
                    if body_id != 0
                    else None
                ),
                "mass_kg": float(model.body_mass[body_id]),
                "inertia_kg_m2": array_to_list(
                    model.body_inertia[body_id]
                ),
                "position_m": array_to_list(
                    model.body_pos[body_id]
                ),
                "quaternion_wxyz": array_to_list(
                    model.body_quat[body_id]
                ),
            }
        )

    return bodies


def inspect_joints(model: mujoco.MjModel) -> list[dict[str, Any]]:
    joints: list[dict[str, Any]] = []

    for joint_id in range(model.njnt):
        body_id = int(model.jnt_bodyid[joint_id])
        joint_type_value = int(model.jnt_type[joint_id])

        joints.append(
            {
                "id": joint_id,
                "name": object_name(
                    model,
                    mujoco.mjtObj.mjOBJ_JOINT,
                    joint_id,
                ),
                "type": enum_name(
                    mujoco.mjtJoint,
                    joint_type_value,
                    "mjJNT_",
                ),
                "body_id": body_id,
                "body_name": object_name(
                    model,
                    mujoco.mjtObj.mjOBJ_BODY,
                    body_id,
                ),
                "qpos_address": int(
                    model.jnt_qposadr[joint_id]
                ),
                "dof_address": int(
                    model.jnt_dofadr[joint_id]
                ),
                "axis": array_to_list(
                    model.jnt_axis[joint_id]
                ),
                "position": array_to_list(
                    model.jnt_pos[joint_id]
                ),
                "limited": bool(
                    model.jnt_limited[joint_id]
                ),
                "range": array_to_list(
                    model.jnt_range[joint_id]
                ),
                "damping": float(
                    model.dof_damping[
                        model.jnt_dofadr[joint_id]
                    ]
                ),
            }
        )

    return joints


def inspect_actuators(model: mujoco.MjModel) -> list[dict[str, Any]]:
    actuators: list[dict[str, Any]] = []

    for actuator_id in range(model.nu):
        transmission_type = int(
            model.actuator_trntype[actuator_id]
        )
        target_id = int(
            model.actuator_trnid[actuator_id, 0]
        )

        target_name: str | None = None

        if transmission_type in {
            int(mujoco.mjtTrn.mjTRN_JOINT),
            int(mujoco.mjtTrn.mjTRN_JOINTINPARENT),
        }:
            target_name = object_name(
                model,
                mujoco.mjtObj.mjOBJ_JOINT,
                target_id,
            )
        elif transmission_type == int(
            mujoco.mjtTrn.mjTRN_TENDON
        ):
            target_name = object_name(
                model,
                mujoco.mjtObj.mjOBJ_TENDON,
                target_id,
            )
        elif transmission_type == int(
            mujoco.mjtTrn.mjTRN_SITE
        ):
            target_name = object_name(
                model,
                mujoco.mjtObj.mjOBJ_SITE,
                target_id,
            )
        elif transmission_type == int(
            mujoco.mjtTrn.mjTRN_BODY
        ):
            target_name = object_name(
                model,
                mujoco.mjtObj.mjOBJ_BODY,
                target_id,
            )

        actuators.append(
            {
                "id": actuator_id,
                "name": object_name(
                    model,
                    mujoco.mjtObj.mjOBJ_ACTUATOR,
                    actuator_id,
                ),
                "transmission_type": enum_name(
                    mujoco.mjtTrn,
                    transmission_type,
                    "mjTRN_",
                ),
                "target_id": target_id,
                "target_name": target_name,
                "control_limited": bool(
                    model.actuator_ctrllimited[actuator_id]
                ),
                "control_range": array_to_list(
                    model.actuator_ctrlrange[actuator_id]
                ),
                "force_limited": bool(
                    model.actuator_forcelimited[actuator_id]
                ),
                "force_range": array_to_list(
                    model.actuator_forcerange[actuator_id]
                ),
                "gear": array_to_list(
                    model.actuator_gear[actuator_id]
                ),
                "gain_type": enum_name(
                    mujoco.mjtGain,
                    int(model.actuator_gaintype[actuator_id]),
                    "mjGAIN_",
                ),
                "bias_type": enum_name(
                    mujoco.mjtBias,
                    int(model.actuator_biastype[actuator_id]),
                    "mjBIAS_",
                ),
                "dynamics_type": enum_name(
                    mujoco.mjtDyn,
                    int(model.actuator_dyntype[actuator_id]),
                    "mjDYN_",
                ),
            }
        )

    return actuators


def inspect_sensors(model: mujoco.MjModel) -> list[dict[str, Any]]:
    sensors: list[dict[str, Any]] = []

    for sensor_id in range(model.nsensor):
        object_type_value = int(
            model.sensor_objtype[sensor_id]
        )
        object_id = int(
            model.sensor_objid[sensor_id]
        )

        target_name: str | None = None

        if object_id >= 0:
            try:
                target_name = mujoco.mj_id2name(
                    model,
                    object_type_value,
                    object_id,
                )
            except Exception:
                target_name = None

        sensors.append(
            {
                "id": sensor_id,
                "name": object_name(
                    model,
                    mujoco.mjtObj.mjOBJ_SENSOR,
                    sensor_id,
                ),
                "type": enum_name(
                    mujoco.mjtSensor,
                    int(model.sensor_type[sensor_id]),
                    "mjSENS_",
                ),
                "object_type": enum_name(
                    mujoco.mjtObj,
                    object_type_value,
                    "mjOBJ_",
                ),
                "object_id": object_id,
                "object_name": target_name,
                "data_address": int(
                    model.sensor_adr[sensor_id]
                ),
                "dimension": int(
                    model.sensor_dim[sensor_id]
                ),
                "cutoff": float(
                    model.sensor_cutoff[sensor_id]
                ),
            }
        )

    return sensors


def inspect_keyframes(model: mujoco.MjModel) -> list[dict[str, Any]]:
    keyframes: list[dict[str, Any]] = []

    for key_id in range(model.nkey):
        keyframes.append(
            {
                "id": key_id,
                "name": object_name(
                    model,
                    mujoco.mjtObj.mjOBJ_KEY,
                    key_id,
                ),
                "time": float(model.key_time[key_id]),
                "qpos": array_to_list(
                    model.key_qpos[key_id]
                ),
                "qvel": array_to_list(
                    model.key_qvel[key_id]
                ),
                "ctrl": array_to_list(
                    model.key_ctrl[key_id]
                ),
            }
        )

    return keyframes


def build_report(model_path: Path) -> dict[str, Any]:
    model = mujoco.MjModel.from_xml_path(str(model_path))

    free_joint_names = []

    for joint_id in range(model.njnt):
        if int(model.jnt_type[joint_id]) == int(
            mujoco.mjtJoint.mjJNT_FREE
        ):
            free_joint_names.append(
                object_name(
                    model,
                    mujoco.mjtObj.mjOBJ_JOINT,
                    joint_id,
                )
            )

    return {
        "model_file": str(model_path),
        "model_name": getattr(model, "name", None),
        "model_file_sha256": sha256_file(model_path),
        "files": scan_model_files(model_path),
        "summary": {
            "nq": int(model.nq),
            "nv": int(model.nv),
            "na": int(model.na),
            "nu": int(model.nu),
            "nbody": int(model.nbody),
            "njnt": int(model.njnt),
            "ngeom": int(model.ngeom),
            "nsite": int(model.nsite),
            "nsensor": int(model.nsensor),
            "nsensordata": int(model.nsensordata),
            "nkey": int(model.nkey),
            "ntendon": int(model.ntendon),
            "neq": int(model.neq),
            "physics_timestep_sec": float(
                model.opt.timestep
            ),
            "gravity_m_per_s2": array_to_list(
                model.opt.gravity
            ),
            "free_joints": free_joint_names,
        },
        "bodies": inspect_bodies(model),
        "joints": inspect_joints(model),
        "actuators": inspect_actuators(model),
        "sensors": inspect_sensors(model),
        "keyframes": inspect_keyframes(model),
    }


def print_summary(report: dict[str, Any]) -> None:
    summary = report["summary"]

    print()
    print("=== ASIMO MuJoCo Model Inventory ===")
    print(f"Model file: {report['model_file']}")
    print(f"Bodies: {summary['nbody']}")
    print(f"Joints: {summary['njnt']}")
    print(f"Actuators: {summary['nu']}")
    print(f"Sensors: {summary['nsensor']}")
    print(f"Keyframes: {summary['nkey']}")
    print(f"qpos size (nq): {summary['nq']}")
    print(f"qvel size (nv): {summary['nv']}")
    print(
        "Physics timestep: "
        f"{summary['physics_timestep_sec']} s"
    )
    print(f"Free joints: {summary['free_joints']}")
    print()

    print("Controlled actuators:")
    for actuator in report["actuators"]:
        print(
            f"  [{actuator['id']:02d}] "
            f"{actuator['name']} -> "
            f"{actuator['target_name']} "
            f"({actuator['transmission_type']})"
        )

    print()

    print("Sensors:")
    for sensor in report["sensors"]:
        print(
            f"  [{sensor['id']:02d}] "
            f"{sensor['name']} "
            f"({sensor['type']}, "
            f"dim={sensor['dimension']})"
        )


def main() -> int:
    arguments = parse_arguments()

    model_path = arguments.model.expanduser().resolve()
    output_path = arguments.output.expanduser().resolve()

    if not model_path.is_file():
        print(
            f"ERROR: model file does not exist: {model_path}",
            file=sys.stderr,
        )
        return 1

    try:
        report = build_report(model_path)
    except Exception as exception:
        print(
            f"ERROR: MuJoCo could not load the model: {exception}",
            file=sys.stderr,
        )
        return 2

    output_path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    output_path.write_text(
        json.dumps(
            report,
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    print_summary(report)
    print(f"JSON report written to: {output_path}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
