#!/usr/bin/env python3

"""Generate a non-destructive inventory of a compiled MuJoCo model."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path
from typing import Any, Iterable

import mujoco
import numpy as np


EXPECTED_MUJOCO_VERSION = "3.4.0"


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()

    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)

    return digest.hexdigest()


def enum_name(enum_class: Any, value: Any) -> str:
    try:
        return enum_class(int(value)).name
    except Exception:
        return str(int(value))


def object_name(
    model: mujoco.MjModel,
    object_type: Any,
    object_id: int,
) -> str:
    if object_id < 0:
        return ""

    try:
        name = mujoco.mj_id2name(
            model,
            object_type,
            int(object_id),
        )
    except Exception:
        return ""

    return name or ""


def referenced_object_name(
    model: mujoco.MjModel,
    object_type_value: int,
    object_id: int,
) -> str:
    if object_id < 0:
        return ""

    try:
        object_type = mujoco.mjtObj(int(object_type_value))
    except Exception:
        return ""

    return object_name(model, object_type, object_id)


def flat_list(value: Any) -> list[Any]:
    return np.asarray(value).reshape(-1).tolist()


def csv_value(value: Any) -> Any:
    if isinstance(value, (list, tuple, dict)):
        return json.dumps(value, separators=(",", ":"))

    if isinstance(value, np.ndarray):
        return json.dumps(
            flat_list(value),
            separators=(",", ":"),
        )

    if isinstance(value, np.generic):
        return value.item()

    return value


def write_csv(
    output_path: Path,
    rows: list[dict[str, Any]],
    fieldnames: list[str],
) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)

    with output_path.open(
        "w",
        encoding="utf-8",
        newline="",
    ) as stream:
        writer = csv.DictWriter(
            stream,
            fieldnames=fieldnames,
        )

        writer.writeheader()

        for row in rows:
            writer.writerow(
                {
                    field: csv_value(row.get(field, ""))
                    for field in fieldnames
                }
            )


def joint_widths(joint_type: int) -> tuple[int, int]:
    joint_type_enum = mujoco.mjtJoint(int(joint_type))

    if joint_type_enum == mujoco.mjtJoint.mjJNT_FREE:
        return 7, 6

    if joint_type_enum == mujoco.mjtJoint.mjJNT_BALL:
        return 4, 3

    return 1, 1


def get_indexed_scalar(
    model: mujoco.MjModel,
    field_name: str,
    index: int,
    default: Any = "",
) -> Any:
    field = getattr(model, field_name, None)

    if field is None:
        return default

    try:
        value = field[index]
    except Exception:
        return default

    if isinstance(value, np.generic):
        return value.item()

    return value


def get_indexed_vector(
    model: mujoco.MjModel,
    field_name: str,
    index: int,
    default: list[Any] | None = None,
) -> list[Any]:
    field = getattr(model, field_name, None)

    if field is None:
        return [] if default is None else default

    try:
        return flat_list(field[index])
    except Exception:
        return [] if default is None else default


def check_unique_named_objects(
    rows: Iterable[dict[str, Any]],
) -> list[str]:
    names = [
        str(row["name"])
        for row in rows
        if row.get("name")
    ]

    counts = Counter(names)

    return sorted(
        name
        for name, count in counts.items()
        if count > 1
    )


def main() -> int:
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--mjcf",
        required=True,
        type=Path,
    )

    parser.add_argument(
        "--output-dir",
        required=True,
        type=Path,
    )

    args = parser.parse_args()

    mjcf_path = args.mjcf.expanduser().resolve()
    output_dir = args.output_dir.expanduser().resolve()

    output_dir.mkdir(parents=True, exist_ok=True)

    print("=" * 76)
    print("Layer 00 — Component 00-06.07")
    print("Compiled ASIMO Model Inventory")
    print("=" * 76)

    print("Python executable:", sys.executable)
    print("MuJoCo Python:", mujoco.__version__)
    print("MuJoCo native:", mujoco.mj_versionString())
    print("MJCF:", mjcf_path)
    print("Output directory:", output_dir)

    if mujoco.__version__ != EXPECTED_MUJOCO_VERSION:
        raise RuntimeError(
            f"Expected MuJoCo {EXPECTED_MUJOCO_VERSION}, "
            f"found Python package {mujoco.__version__}"
        )

    if mujoco.mj_versionString() != EXPECTED_MUJOCO_VERSION:
        raise RuntimeError(
            f"Expected native MuJoCo {EXPECTED_MUJOCO_VERSION}, "
            f"found {mujoco.mj_versionString()}"
        )

    if not mjcf_path.is_file():
        raise FileNotFoundError(mjcf_path)

    source_hash_before = sha256_file(mjcf_path)

    model = mujoco.MjModel.from_xml_path(str(mjcf_path))
    data = mujoco.MjData(model)

    mujoco.mj_forward(model, data)

    # ---------------------------------------------------------
    # Bodies
    # ---------------------------------------------------------

    bodies: list[dict[str, Any]] = []

    for body_id in range(model.nbody):
        parent_id = int(model.body_parentid[body_id])
        root_id = int(model.body_rootid[body_id])

        bodies.append(
            {
                "id": body_id,
                "name": object_name(
                    model,
                    mujoco.mjtObj.mjOBJ_BODY,
                    body_id,
                ),
                "parent_id": parent_id,
                "parent_name": object_name(
                    model,
                    mujoco.mjtObj.mjOBJ_BODY,
                    parent_id,
                ),
                "root_id": root_id,
                "root_name": object_name(
                    model,
                    mujoco.mjtObj.mjOBJ_BODY,
                    root_id,
                ),
                "mocap_id": int(model.body_mocapid[body_id]),
                "joint_address": int(model.body_jntadr[body_id]),
                "joint_count": int(model.body_jntnum[body_id]),
                "geom_address": int(model.body_geomadr[body_id]),
                "geom_count": int(model.body_geomnum[body_id]),
                "mass_kg": float(model.body_mass[body_id]),
                "inertia": flat_list(model.body_inertia[body_id]),
                "position": flat_list(model.body_pos[body_id]),
                "quaternion": flat_list(model.body_quat[body_id]),
                "inertial_position": flat_list(
                    model.body_ipos[body_id]
                ),
                "inertial_quaternion": flat_list(
                    model.body_iquat[body_id]
                ),
            }
        )

    # ---------------------------------------------------------
    # Joints
    # ---------------------------------------------------------

    joints: list[dict[str, Any]] = []

    for joint_id in range(model.njnt):
        joint_type = int(model.jnt_type[joint_id])
        qpos_width, dof_width = joint_widths(joint_type)

        qpos_address = int(model.jnt_qposadr[joint_id])
        dof_address = int(model.jnt_dofadr[joint_id])
        body_id = int(model.jnt_bodyid[joint_id])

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
                    joint_type,
                ),
                "body_id": body_id,
                "body_name": object_name(
                    model,
                    mujoco.mjtObj.mjOBJ_BODY,
                    body_id,
                ),
                "qpos_address": qpos_address,
                "qpos_width": qpos_width,
                "dof_address": dof_address,
                "dof_width": dof_width,
                "limited": bool(model.jnt_limited[joint_id]),
                "range": flat_list(model.jnt_range[joint_id]),
                "position": flat_list(model.jnt_pos[joint_id]),
                "axis": flat_list(model.jnt_axis[joint_id]),
                "stiffness": float(
                    model.jnt_stiffness[joint_id]
                ),
                "damping": flat_list(
                    model.dof_damping[
                        dof_address : dof_address + dof_width
                    ]
                ),
                "armature": flat_list(
                    model.dof_armature[
                        dof_address : dof_address + dof_width
                    ]
                ),
                "friction_loss": flat_list(
                    model.dof_frictionloss[
                        dof_address : dof_address + dof_width
                    ]
                ),
                "qpos0": flat_list(
                    model.qpos0[
                        qpos_address : qpos_address + qpos_width
                    ]
                ),
            }
        )

    # ---------------------------------------------------------
    # Geometries
    # ---------------------------------------------------------

    geoms: list[dict[str, Any]] = []

    for geom_id in range(model.ngeom):
        body_id = int(model.geom_bodyid[geom_id])
        mesh_id = int(model.geom_dataid[geom_id])
        material_id = int(model.geom_matid[geom_id])

        geoms.append(
            {
                "id": geom_id,
                "name": object_name(
                    model,
                    mujoco.mjtObj.mjOBJ_GEOM,
                    geom_id,
                ),
                "body_id": body_id,
                "body_name": object_name(
                    model,
                    mujoco.mjtObj.mjOBJ_BODY,
                    body_id,
                ),
                "type": enum_name(
                    mujoco.mjtGeom,
                    model.geom_type[geom_id],
                ),
                "mesh_or_data_id": mesh_id,
                "mesh_name": object_name(
                    model,
                    mujoco.mjtObj.mjOBJ_MESH,
                    mesh_id,
                ),
                "material_id": material_id,
                "material_name": object_name(
                    model,
                    mujoco.mjtObj.mjOBJ_MATERIAL,
                    material_id,
                ),
                "group": int(model.geom_group[geom_id]),
                "contype": int(model.geom_contype[geom_id]),
                "conaffinity": int(
                    model.geom_conaffinity[geom_id]
                ),
                "condim": int(model.geom_condim[geom_id]),
                "position": flat_list(model.geom_pos[geom_id]),
                "quaternion": flat_list(model.geom_quat[geom_id]),
                "size": flat_list(model.geom_size[geom_id]),
                "friction": flat_list(
                    model.geom_friction[geom_id]
                ),
                "rgba": flat_list(model.geom_rgba[geom_id]),
                "margin": float(model.geom_margin[geom_id]),
                "gap": float(model.geom_gap[geom_id]),
            }
        )

    # ---------------------------------------------------------
    # Meshes
    # ---------------------------------------------------------

    meshes: list[dict[str, Any]] = []

    for mesh_id in range(model.nmesh):
        meshes.append(
            {
                "id": mesh_id,
                "name": object_name(
                    model,
                    mujoco.mjtObj.mjOBJ_MESH,
                    mesh_id,
                ),
                "vertex_address": int(
                    model.mesh_vertadr[mesh_id]
                ),
                "vertex_count": int(
                    model.mesh_vertnum[mesh_id]
                ),
                "face_address": int(
                    model.mesh_faceadr[mesh_id]
                ),
                "face_count": int(
                    model.mesh_facenum[mesh_id]
                ),
                "scale": get_indexed_vector(
                    model,
                    "mesh_scale",
                    mesh_id,
                ),
                "position": get_indexed_vector(
                    model,
                    "mesh_pos",
                    mesh_id,
                ),
                "quaternion": get_indexed_vector(
                    model,
                    "mesh_quat",
                    mesh_id,
                ),
            }
        )

    # ---------------------------------------------------------
    # Sites
    # ---------------------------------------------------------

    sites: list[dict[str, Any]] = []

    for site_id in range(model.nsite):
        body_id = int(model.site_bodyid[site_id])

        sites.append(
            {
                "id": site_id,
                "name": object_name(
                    model,
                    mujoco.mjtObj.mjOBJ_SITE,
                    site_id,
                ),
                "body_id": body_id,
                "body_name": object_name(
                    model,
                    mujoco.mjtObj.mjOBJ_BODY,
                    body_id,
                ),
                "type": enum_name(
                    mujoco.mjtGeom,
                    model.site_type[site_id],
                ),
                "position": flat_list(model.site_pos[site_id]),
                "quaternion": flat_list(model.site_quat[site_id]),
                "size": flat_list(model.site_size[site_id]),
                "rgba": flat_list(model.site_rgba[site_id]),
            }
        )

    # ---------------------------------------------------------
    # Actuators
    # ---------------------------------------------------------

    actuators: list[dict[str, Any]] = []

    for actuator_id in range(model.nu):
        transmission_object_ids = flat_list(
            model.actuator_trnid[actuator_id]
        )

        joint_or_object_id = (
            int(transmission_object_ids[0])
            if transmission_object_ids
            else -1
        )

        transmission_type = int(
            model.actuator_trntype[actuator_id]
        )

        referenced_name = ""

        if transmission_type in (
            int(mujoco.mjtTrn.mjTRN_JOINT),
            int(mujoco.mjtTrn.mjTRN_JOINTINPARENT),
        ):
            referenced_name = object_name(
                model,
                mujoco.mjtObj.mjOBJ_JOINT,
                joint_or_object_id,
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
                ),
                "transmission_object_ids": (
                    transmission_object_ids
                ),
                "referenced_joint_or_object_name": (
                    referenced_name
                ),
                "group": int(
                    model.actuator_group[actuator_id]
                ),
                "control_limited": bool(
                    model.actuator_ctrllimited[actuator_id]
                ),
                "control_range": flat_list(
                    model.actuator_ctrlrange[actuator_id]
                ),
                "force_limited": bool(
                    model.actuator_forcelimited[actuator_id]
                ),
                "force_range": flat_list(
                    model.actuator_forcerange[actuator_id]
                ),
                "activation_limited": bool(
                    model.actuator_actlimited[actuator_id]
                ),
                "activation_range": flat_list(
                    model.actuator_actrange[actuator_id]
                ),
                "gear": flat_list(
                    model.actuator_gear[actuator_id]
                ),
                "dynamic_type": enum_name(
                    mujoco.mjtDyn,
                    model.actuator_dyntype[actuator_id],
                ),
                "gain_type": enum_name(
                    mujoco.mjtGain,
                    model.actuator_gaintype[actuator_id],
                ),
                "bias_type": enum_name(
                    mujoco.mjtBias,
                    model.actuator_biastype[actuator_id],
                ),
                "activation_address": int(
                    model.actuator_actadr[actuator_id]
                ),
                "activation_count": int(
                    model.actuator_actnum[actuator_id]
                ),
            }
        )

    # ---------------------------------------------------------
    # Sensors
    # ---------------------------------------------------------

    sensors: list[dict[str, Any]] = []

    for sensor_id in range(model.nsensor):
        object_type = int(model.sensor_objtype[sensor_id])
        object_id = int(model.sensor_objid[sensor_id])

        reference_type = int(
            model.sensor_reftype[sensor_id]
        )
        reference_id = int(
            model.sensor_refid[sensor_id]
        )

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
                    model.sensor_type[sensor_id],
                ),
                "data_type": enum_name(
                    mujoco.mjtDataType,
                    model.sensor_datatype[sensor_id],
                ),
                "required_stage": enum_name(
                    mujoco.mjtStage,
                    model.sensor_needstage[sensor_id],
                ),
                "object_type": enum_name(
                    mujoco.mjtObj,
                    object_type,
                ),
                "object_id": object_id,
                "object_name": referenced_object_name(
                    model,
                    object_type,
                    object_id,
                ),
                "reference_type": enum_name(
                    mujoco.mjtObj,
                    reference_type,
                ),
                "reference_id": reference_id,
                "reference_name": referenced_object_name(
                    model,
                    reference_type,
                    reference_id,
                ),
                "data_address": int(
                    model.sensor_adr[sensor_id]
                ),
                "dimension": int(
                    model.sensor_dim[sensor_id]
                ),
                "cutoff": float(
                    model.sensor_cutoff[sensor_id]
                ),
                "noise": float(
                    model.sensor_noise[sensor_id]
                ),
            }
        )

    # ---------------------------------------------------------
    # Cameras
    # ---------------------------------------------------------

    cameras: list[dict[str, Any]] = []

    for camera_id in range(model.ncam):
        body_id = int(model.cam_bodyid[camera_id])
        target_body_id = int(
            model.cam_targetbodyid[camera_id]
        )

        cameras.append(
            {
                "id": camera_id,
                "name": object_name(
                    model,
                    mujoco.mjtObj.mjOBJ_CAMERA,
                    camera_id,
                ),
                "body_id": body_id,
                "body_name": object_name(
                    model,
                    mujoco.mjtObj.mjOBJ_BODY,
                    body_id,
                ),
                "target_body_id": target_body_id,
                "target_body_name": object_name(
                    model,
                    mujoco.mjtObj.mjOBJ_BODY,
                    target_body_id,
                ),
                "mode": int(model.cam_mode[camera_id]),
                "position": flat_list(
                    model.cam_pos[camera_id]
                ),
                "quaternion": flat_list(
                    model.cam_quat[camera_id]
                ),
                "field_of_view_y": float(
                    model.cam_fovy[camera_id]
                ),
                "inter_pupil_distance": float(
                    model.cam_ipd[camera_id]
                ),
            }
        )

    # ---------------------------------------------------------
    # Lights
    # ---------------------------------------------------------

    lights: list[dict[str, Any]] = []

    for light_id in range(model.nlight):
        body_id = int(model.light_bodyid[light_id])
        target_body_id = int(
            model.light_targetbodyid[light_id]
        )

        lights.append(
            {
                "id": light_id,
                "name": object_name(
                    model,
                    mujoco.mjtObj.mjOBJ_LIGHT,
                    light_id,
                ),
                "body_id": body_id,
                "body_name": object_name(
                    model,
                    mujoco.mjtObj.mjOBJ_BODY,
                    body_id,
                ),
                "target_body_id": target_body_id,
                "target_body_name": object_name(
                    model,
                    mujoco.mjtObj.mjOBJ_BODY,
                    target_body_id,
                ),
                # MuJoCo 3.4.0 stores the light category in
                # model.light_type; it has no light_directional array.
                "directional": (
                    int(model.light_type[light_id])
                    == int(
                        mujoco.mjtLightType.mjLIGHT_DIRECTIONAL
                    )
                ),
                "active": bool(
                    model.light_active[light_id]
                ),
                "position": flat_list(
                    model.light_pos[light_id]
                ),
                "direction": flat_list(
                    model.light_dir[light_id]
                ),
                "ambient": flat_list(
                    model.light_ambient[light_id]
                ),
                "diffuse": flat_list(
                    model.light_diffuse[light_id]
                ),
                "specular": flat_list(
                    model.light_specular[light_id]
                ),
            }
        )

    source_hash_after = sha256_file(mjcf_path)

    state_finite = {
        "qpos": bool(np.all(np.isfinite(data.qpos))),
        "qvel": bool(np.all(np.isfinite(data.qvel))),
        "qacc": bool(np.all(np.isfinite(data.qacc))),
        "xpos": bool(np.all(np.isfinite(data.xpos))),
        "xquat": bool(np.all(np.isfinite(data.xquat))),
    }

    joint_type_counts = dict(
        sorted(
            Counter(
                joint["type"]
                for joint in joints
            ).items()
        )
    )

    geom_type_counts = dict(
        sorted(
            Counter(
                geom["type"]
                for geom in geoms
            ).items()
        )
    )

    unnamed_counts = {
        "bodies": sum(not row["name"] for row in bodies),
        "joints": sum(not row["name"] for row in joints),
        "geoms": sum(not row["name"] for row in geoms),
        "meshes": sum(not row["name"] for row in meshes),
        "sites": sum(not row["name"] for row in sites),
        "actuators": sum(
            not row["name"]
            for row in actuators
        ),
        "sensors": sum(
            not row["name"]
            for row in sensors
        ),
        "cameras": sum(
            not row["name"]
            for row in cameras
        ),
        "lights": sum(
            not row["name"]
            for row in lights
        ),
    }

    duplicate_names = {
        "bodies": check_unique_named_objects(bodies),
        "joints": check_unique_named_objects(joints),
        "geoms": check_unique_named_objects(geoms),
        "meshes": check_unique_named_objects(meshes),
        "sites": check_unique_named_objects(sites),
        "actuators": check_unique_named_objects(actuators),
        "sensors": check_unique_named_objects(sensors),
        "cameras": check_unique_named_objects(cameras),
        "lights": check_unique_named_objects(lights),
    }

    summary = {
        "status": "passed",
        "python_executable": sys.executable,
        "mujoco_python_version": mujoco.__version__,
        "mujoco_native_version": mujoco.mj_versionString(),
        "source_mjcf": str(mjcf_path),
        "source_xml_sha256_before": source_hash_before,
        "source_xml_sha256_after": source_hash_after,
        "source_xml_unchanged": (
            source_hash_before == source_hash_after
        ),
        "timestep_seconds": float(model.opt.timestep),
        "dimensions": {
            "nq": int(model.nq),
            "nv": int(model.nv),
            "nu": int(model.nu),
            "na": int(model.na),
            "nbody": int(model.nbody),
            "njnt": int(model.njnt),
            "ngeom": int(model.ngeom),
            "nmesh": int(model.nmesh),
            "nsite": int(model.nsite),
            "ncam": int(model.ncam),
            "nlight": int(model.nlight),
            "nsensor": int(model.nsensor),
            "nsensordata": int(model.nsensordata),
            "ntendon": int(model.ntendon),
            "neq": int(model.neq),
            "nkey": int(model.nkey),
        },
        "joint_type_counts": joint_type_counts,
        "geom_type_counts": geom_type_counts,
        "unnamed_counts": unnamed_counts,
        "duplicate_names": duplicate_names,
        "initial_state_finite": state_finite,
        "joint_order": [
            {
                "id": row["id"],
                "name": row["name"],
                "type": row["type"],
                "qpos_address": row["qpos_address"],
                "dof_address": row["dof_address"],
            }
            for row in joints
        ],
    }

    if not summary["source_xml_unchanged"]:
        raise RuntimeError(
            "Source XML checksum changed during inventory generation."
        )

    if not all(state_finite.values()):
        raise RuntimeError(
            "One or more initial state arrays contain NaN or infinity."
        )

    if any(duplicate_names.values()):
        raise RuntimeError(
            "Duplicate names were found in a compiled object namespace."
        )

    write_csv(
        output_dir / "bodies.csv",
        bodies,
        [
            "id",
            "name",
            "parent_id",
            "parent_name",
            "root_id",
            "root_name",
            "mocap_id",
            "joint_address",
            "joint_count",
            "geom_address",
            "geom_count",
            "mass_kg",
            "inertia",
            "position",
            "quaternion",
            "inertial_position",
            "inertial_quaternion",
        ],
    )

    write_csv(
        output_dir / "joints.csv",
        joints,
        [
            "id",
            "name",
            "type",
            "body_id",
            "body_name",
            "qpos_address",
            "qpos_width",
            "dof_address",
            "dof_width",
            "limited",
            "range",
            "position",
            "axis",
            "stiffness",
            "damping",
            "armature",
            "friction_loss",
            "qpos0",
        ],
    )

    write_csv(
        output_dir / "geoms.csv",
        geoms,
        [
            "id",
            "name",
            "body_id",
            "body_name",
            "type",
            "mesh_or_data_id",
            "mesh_name",
            "material_id",
            "material_name",
            "group",
            "contype",
            "conaffinity",
            "condim",
            "position",
            "quaternion",
            "size",
            "friction",
            "rgba",
            "margin",
            "gap",
        ],
    )

    write_csv(
        output_dir / "meshes.csv",
        meshes,
        [
            "id",
            "name",
            "vertex_address",
            "vertex_count",
            "face_address",
            "face_count",
            "scale",
            "position",
            "quaternion",
        ],
    )

    write_csv(
        output_dir / "sites.csv",
        sites,
        [
            "id",
            "name",
            "body_id",
            "body_name",
            "type",
            "position",
            "quaternion",
            "size",
            "rgba",
        ],
    )

    write_csv(
        output_dir / "actuators.csv",
        actuators,
        [
            "id",
            "name",
            "transmission_type",
            "transmission_object_ids",
            "referenced_joint_or_object_name",
            "group",
            "control_limited",
            "control_range",
            "force_limited",
            "force_range",
            "activation_limited",
            "activation_range",
            "gear",
            "dynamic_type",
            "gain_type",
            "bias_type",
            "activation_address",
            "activation_count",
        ],
    )

    write_csv(
        output_dir / "sensors.csv",
        sensors,
        [
            "id",
            "name",
            "type",
            "data_type",
            "required_stage",
            "object_type",
            "object_id",
            "object_name",
            "reference_type",
            "reference_id",
            "reference_name",
            "data_address",
            "dimension",
            "cutoff",
            "noise",
        ],
    )

    write_csv(
        output_dir / "cameras.csv",
        cameras,
        [
            "id",
            "name",
            "body_id",
            "body_name",
            "target_body_id",
            "target_body_name",
            "mode",
            "position",
            "quaternion",
            "field_of_view_y",
            "inter_pupil_distance",
        ],
    )

    write_csv(
        output_dir / "lights.csv",
        lights,
        [
            "id",
            "name",
            "body_id",
            "body_name",
            "target_body_id",
            "target_body_name",
            "directional",
            "active",
            "position",
            "direction",
            "ambient",
            "diffuse",
            "specular",
        ],
    )

    summary_path = output_dir / "summary.json"

    summary_path.write_text(
        json.dumps(summary, indent=2),
        encoding="utf-8",
    )

    print("\nCompiled dimensions:")

    for name, value in summary["dimensions"].items():
        print(f"  {name:14s}: {value}")

    print("\nJoint-type counts:")

    for name, value in joint_type_counts.items():
        print(f"  {name:24s}: {value}")

    print("\nGeom-type counts:")

    for name, value in geom_type_counts.items():
        print(f"  {name:24s}: {value}")

    print("\nUnnamed-object counts:")

    for name, value in unnamed_counts.items():
        print(f"  {name:24s}: {value}")

    print("\nInitial-state finite checks:")

    for name, value in state_finite.items():
        print(f"  {name:24s}: {value}")

    print("\nSource XML unchanged:", summary["source_xml_unchanged"])

    print("\nGenerated files:")

    for path in sorted(output_dir.iterdir()):
        print(" ", path.name)

    print("\nRESULT: Compiled-model inventory completed successfully.")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
