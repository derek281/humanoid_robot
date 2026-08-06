#!/usr/bin/env python3

# Copyright 2026 Robot Development Team
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""Build ASIMOV URDF-oriented geometry and inertial properties."""

from __future__ import annotations

import argparse
import json
from collections import defaultdict
from pathlib import Path
from typing import Any

import mujoco
import numpy as np


EPSILON = 1.0e-9


GEOM_TYPE_NAMES = {
    int(mujoco.mjtGeom.mjGEOM_PLANE): "plane",
    int(mujoco.mjtGeom.mjGEOM_HFIELD): "heightfield",
    int(mujoco.mjtGeom.mjGEOM_SPHERE): "sphere",
    int(mujoco.mjtGeom.mjGEOM_CAPSULE): "capsule",
    int(mujoco.mjtGeom.mjGEOM_ELLIPSOID): "ellipsoid",
    int(mujoco.mjtGeom.mjGEOM_CYLINDER): "cylinder",
    int(mujoco.mjtGeom.mjGEOM_BOX): "box",
    int(mujoco.mjtGeom.mjGEOM_MESH): "mesh",
    int(mujoco.mjtGeom.mjGEOM_SDF): "sdf",
}


def load_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def object_name(
    model: mujoco.MjModel,
    object_type: mujoco.mjtObj,
    object_id: int,
    fallback: str,
) -> str:
    name = mujoco.mj_id2name(model, object_type, object_id)
    return name if name else fallback


def vector(values: Any) -> list[float]:
    return [float(value) for value in values]


def matrix(values: np.ndarray) -> list[list[float]]:
    return [
        [float(value) for value in row]
        for row in values
    ]


def quaternion_normalize(
    quaternion_wxyz: np.ndarray,
) -> np.ndarray:
    magnitude = float(np.linalg.norm(quaternion_wxyz))

    if magnitude <= EPSILON:
        raise ValueError("zero-length quaternion")

    return quaternion_wxyz / magnitude


def quaternion_multiply(
    first_wxyz: np.ndarray,
    second_wxyz: np.ndarray,
) -> np.ndarray:
    w1, x1, y1, z1 = first_wxyz
    w2, x2, y2, z2 = second_wxyz

    result = np.array(
        [
            w1 * w2 - x1 * x2 - y1 * y2 - z1 * z2,
            w1 * x2 + x1 * w2 + y1 * z2 - z1 * y2,
            w1 * y2 - x1 * z2 + y1 * w2 + z1 * x2,
            w1 * z2 + x1 * y2 - y1 * x2 + z1 * w2,
        ],
        dtype=float,
    )

    return quaternion_normalize(result)


def quaternion_to_matrix(
    quaternion_wxyz: np.ndarray,
) -> np.ndarray:
    w, x, y, z = quaternion_normalize(quaternion_wxyz)

    return np.array(
        [
            [
                1.0 - 2.0 * (y * y + z * z),
                2.0 * (x * y - z * w),
                2.0 * (x * z + y * w),
            ],
            [
                2.0 * (x * y + z * w),
                1.0 - 2.0 * (x * x + z * z),
                2.0 * (y * z - x * w),
            ],
            [
                2.0 * (x * z - y * w),
                2.0 * (y * z + x * w),
                1.0 - 2.0 * (x * x + y * y),
            ],
        ],
        dtype=float,
    )


def compose_pose(
    parent_position: np.ndarray,
    parent_quaternion: np.ndarray,
    local_position: np.ndarray,
    local_quaternion: np.ndarray,
) -> tuple[np.ndarray, np.ndarray]:
    rotation = quaternion_to_matrix(parent_quaternion)

    output_position = (
        parent_position
        + rotation @ local_position
    )

    output_quaternion = quaternion_multiply(
        parent_quaternion,
        local_quaternion,
    )

    return output_position, output_quaternion


def parallel_axis(
    mass: float,
    displacement: np.ndarray,
) -> np.ndarray:
    identity = np.eye(3, dtype=float)

    return mass * (
        float(displacement @ displacement) * identity
        - np.outer(displacement, displacement)
    )


def geometry_conversion(
    geometry_type: str,
    size: list[float],
    mesh_asset_name: str | None,
) -> dict[str, Any]:
    if geometry_type == "box":
        return {
            "policy": "direct",
            "urdf_type": "box",
            "dimensions_xyz_m": [
                2.0 * size[0],
                2.0 * size[1],
                2.0 * size[2],
            ],
        }

    if geometry_type == "sphere":
        return {
            "policy": "direct",
            "urdf_type": "sphere",
            "radius_m": size[0],
        }

    if geometry_type == "cylinder":
        return {
            "policy": "direct",
            "urdf_type": "cylinder",
            "radius_m": size[0],
            "length_m": 2.0 * size[1],
        }

    if geometry_type == "mesh":
        return {
            "policy": "resolve_mesh_asset",
            "urdf_type": "mesh",
            "mesh_asset_name": mesh_asset_name,
            "mesh_file": None,
            "mesh_scale": None,
        }

    if geometry_type == "capsule":
        return {
            "policy": "decompose_or_export_mesh",
            "urdf_type": None,
            "radius_m": size[0],
            "cylindrical_half_length_m": size[1],
        }

    if geometry_type == "ellipsoid":
        return {
            "policy": "export_scaled_mesh",
            "urdf_type": None,
            "radii_xyz_m": size,
        }

    return {
        "policy": "unsupported_for_robot_urdf",
        "urdf_type": None,
        "source_geometry_type": geometry_type,
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description=(
            "Extract ASIMOV link geometry and merge reduced-link "
            "inertial properties."
        )
    )
    parser.add_argument("model", type=Path)
    parser.add_argument("topology_contract", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()

    model_path = args.model.expanduser().resolve()
    topology_path = (
        args.topology_contract.expanduser().resolve()
    )
    output_path = args.output.expanduser().resolve()

    if not model_path.is_file():
        raise SystemExit(
            f"FAIL: model not found: {model_path}"
        )

    if not topology_path.is_file():
        raise SystemExit(
            f"FAIL: topology contract not found: {topology_path}"
        )

    topology = load_json(topology_path)

    if topology.get("valid") is not True:
        raise SystemExit("FAIL: topology contract is invalid")

    model = mujoco.MjModel.from_xml_path(str(model_path))

    body_names = {
        body_id: object_name(
            model,
            mujoco.mjtObj.mjOBJ_BODY,
            body_id,
            f"unnamed_body_{body_id}",
        )
        for body_id in range(model.nbody)
    }

    body_ids = {
        name: body_id
        for body_id, name in body_names.items()
    }

    retained_source_to_target: dict[str, str] = {}

    for record in topology["retained_links"]:
        retained_source_to_target[
            record["source_body_name"]
        ] = record["canonical_link_name"]

    collapsed_source_to_target: dict[str, str] = {}

    for record in topology["collapsed_bodies"]:
        collapsed_source_to_target[
            record["source_child_body_name"]
        ] = record["target_urdf_link_name"]

    source_to_target = {
        **retained_source_to_target,
        **collapsed_source_to_target,
    }

    errors: list[str] = []

    if len(retained_source_to_target) != 26:
        errors.append(
            "retained source-body count is "
            f"{len(retained_source_to_target)}, expected 26"
        )

    source_body_poses_in_target: dict[
        str,
        tuple[np.ndarray, np.ndarray],
    ] = {}

    for source_body, target_link in source_to_target.items():
        body_id = body_ids.get(source_body)

        if body_id is None:
            errors.append(
                f"source body is absent from MJCF: {source_body}"
            )
            continue

        if source_body == target_link:
            source_body_poses_in_target[source_body] = (
                np.zeros(3, dtype=float),
                np.array([1.0, 0.0, 0.0, 0.0]),
            )
            continue

        parent_id = int(model.body_parentid[body_id])
        parent_name = body_names[parent_id]

        if parent_name != target_link:
            errors.append(
                f"collapsed body {source_body} parent is "
                f"{parent_name}, expected {target_link}"
            )
            continue

        source_body_poses_in_target[source_body] = (
            np.array(model.body_pos[body_id], dtype=float),
            np.array(model.body_quat[body_id], dtype=float),
        )

    source_bodies_by_target: dict[str, list[str]] = defaultdict(list)

    for source_body, target_link in source_to_target.items():
        source_bodies_by_target[target_link].append(source_body)

    link_inertials: list[dict[str, Any]] = []

    original_robot_mass = 0.0
    reduced_robot_mass = 0.0

    for body_id in range(1, model.nbody):
        original_robot_mass += float(model.body_mass[body_id])

    for target_link in sorted(retained_source_to_target.values()):
        source_bodies = source_bodies_by_target[target_link]

        source_mass_records: list[dict[str, Any]] = []
        total_mass = 0.0
        weighted_com = np.zeros(3, dtype=float)

        for source_body in source_bodies:
            body_id = body_ids[source_body]
            mass = float(model.body_mass[body_id])

            body_position, body_quaternion = (
                source_body_poses_in_target[source_body]
            )

            target_from_body_rotation = quaternion_to_matrix(
                body_quaternion
            )

            source_com_in_body = np.array(
                model.body_ipos[body_id],
                dtype=float,
            )

            source_com_in_target = (
                body_position
                + target_from_body_rotation @ source_com_in_body
            )

            source_inertial_quaternion = np.array(
                model.body_iquat[body_id],
                dtype=float,
            )

            target_from_inertial_rotation = (
                target_from_body_rotation
                @ quaternion_to_matrix(
                    source_inertial_quaternion
                )
            )

            principal_inertia = np.diag(
                np.array(
                    model.body_inertia[body_id],
                    dtype=float,
                )
            )

            inertia_at_source_com_in_target = (
                target_from_inertial_rotation
                @ principal_inertia
                @ target_from_inertial_rotation.T
            )

            source_mass_records.append(
                {
                    "source_body_name": source_body,
                    "mass_kg": mass,
                    "com_xyz_m": source_com_in_target,
                    "inertia_at_com":
                        inertia_at_source_com_in_target,
                }
            )

            total_mass += mass
            weighted_com += mass * source_com_in_target

        if total_mass <= EPSILON:
            errors.append(
                f"{target_link}: combined mass is not positive"
            )
            continue

        combined_com = weighted_com / total_mass
        combined_inertia = np.zeros((3, 3), dtype=float)

        for source_record in source_mass_records:
            displacement = (
                source_record["com_xyz_m"] - combined_com
            )

            combined_inertia += (
                source_record["inertia_at_com"]
                + parallel_axis(
                    source_record["mass_kg"],
                    displacement,
                )
            )

        combined_inertia = 0.5 * (
            combined_inertia + combined_inertia.T
        )

        eigenvalues = np.linalg.eigvalsh(combined_inertia)

        if float(np.min(eigenvalues)) < -1.0e-8:
            errors.append(
                f"{target_link}: combined inertia is not "
                "positive semidefinite"
            )

        reduced_robot_mass += total_mass

        link_inertials.append(
            {
                "link_name": target_link,
                "source_body_names": sorted(source_bodies),
                "toe_body_merged":
                    len(source_bodies) > 1,
                "mass_kg": total_mass,
                "inertial_origin": {
                    "xyz_m": vector(combined_com),
                    "rpy_rad": [0.0, 0.0, 0.0],
                },
                "inertia_kg_m2": {
                    "ixx": float(combined_inertia[0, 0]),
                    "ixy": float(combined_inertia[0, 1]),
                    "ixz": float(combined_inertia[0, 2]),
                    "iyy": float(combined_inertia[1, 1]),
                    "iyz": float(combined_inertia[1, 2]),
                    "izz": float(combined_inertia[2, 2]),
                    "matrix": matrix(combined_inertia),
                },
                "minimum_inertia_eigenvalue":
                    float(np.min(eigenvalues)),
            }
        )

    geometries: list[dict[str, Any]] = []
    world_geometry_count = 0
    robot_geometry_count = 0
    visual_candidate_count = 0
    collision_candidate_count = 0
    unresolved_geometry_count = 0
    mesh_geometry_count = 0

    for geometry_id in range(model.ngeom):
        source_body_id = int(model.geom_bodyid[geometry_id])
        source_body_name = body_names[source_body_id]

        if source_body_id == 0:
            world_geometry_count += 1
            continue

        target_link = source_to_target.get(source_body_name)

        if target_link is None:
            errors.append(
                "geometry belongs to unmapped body: "
                f"{source_body_name}"
            )
            continue

        source_body_position, source_body_quaternion = (
            source_body_poses_in_target[source_body_name]
        )

        geometry_position = np.array(
            model.geom_pos[geometry_id],
            dtype=float,
        )

        geometry_quaternion = np.array(
            model.geom_quat[geometry_id],
            dtype=float,
        )

        target_position, target_quaternion = compose_pose(
            source_body_position,
            source_body_quaternion,
            geometry_position,
            geometry_quaternion,
        )

        geometry_type_id = int(model.geom_type[geometry_id])
        geometry_type = GEOM_TYPE_NAMES.get(
            geometry_type_id,
            f"unknown_{geometry_type_id}",
        )

        geometry_name = object_name(
            model,
            mujoco.mjtObj.mjOBJ_GEOM,
            geometry_id,
            f"unnamed_geom_{geometry_id}",
        )

        data_id = int(model.geom_dataid[geometry_id])
        mesh_asset_name = None

        if geometry_type == "mesh" and data_id >= 0:
            mesh_asset_name = object_name(
                model,
                mujoco.mjtObj.mjOBJ_MESH,
                data_id,
                f"unnamed_mesh_{data_id}",
            )
            mesh_geometry_count += 1

        material_id = int(model.geom_matid[geometry_id])
        material_name = None

        if material_id >= 0:
            material_name = object_name(
                model,
                mujoco.mjtObj.mjOBJ_MATERIAL,
                material_id,
                f"unnamed_material_{material_id}",
            )

        rgba = vector(model.geom_rgba[geometry_id])
        size = vector(model.geom_size[geometry_id])

        visual_candidate = rgba[3] > EPSILON
        collision_candidate = (
            int(model.geom_contype[geometry_id]) != 0
            or int(model.geom_conaffinity[geometry_id]) != 0
        )

        conversion = geometry_conversion(
            geometry_type,
            size,
            mesh_asset_name,
        )

        if conversion["policy"] != "direct":
            unresolved_geometry_count += 1

        if visual_candidate:
            visual_candidate_count += 1

        if collision_candidate:
            collision_candidate_count += 1

        robot_geometry_count += 1

        geometries.append(
            {
                "source_geometry_id": geometry_id,
                "source_geometry_name": geometry_name,
                "source_body_name": source_body_name,
                "target_link_name": target_link,
                "merged_from_collapsed_body":
                    source_body_name
                    in collapsed_source_to_target,
                "source_geometry_type": geometry_type,
                "origin": {
                    "xyz_m": vector(target_position),
                    "quaternion_wxyz":
                        vector(target_quaternion),
                },
                "size": size,
                "rgba": rgba,
                "material_asset_name": material_name,
                "mesh_asset_name": mesh_asset_name,
                "collision_filter": {
                    "contype":
                        int(model.geom_contype[geometry_id]),
                    "conaffinity":
                        int(model.geom_conaffinity[geometry_id]),
                },
                "classification": {
                    "visual_candidate": visual_candidate,
                    "collision_candidate":
                        collision_candidate,
                },
                "urdf_conversion": conversion,
            }
        )

    mass_error = abs(
        original_robot_mass - reduced_robot_mass
    )

    if mass_error > 1.0e-8:
        errors.append(
            "reduced total mass does not equal source total mass: "
            f"source={original_robot_mass}, "
            f"reduced={reduced_robot_mass}"
        )

    if len(link_inertials) != 26:
        errors.append(
            f"generated {len(link_inertials)} link inertials, "
            "expected 26"
        )

    result = {
        "schema_version": 1,
        "source_model": str(model_path),
        "source_topology_contract": str(topology_path),
        "coordinate_conventions": {
            "distance": "meter",
            "mass": "kilogram",
            "inertia": "kilogram_meter_squared",
            "source_quaternion_order": "wxyz",
            "urdf_inertial_orientation": "link_frame",
        },
        "summary": {
            "retained_link_count": len(link_inertials),
            "source_robot_body_count": model.nbody - 1,
            "collapsed_toe_body_count":
                len(collapsed_source_to_target),
            "source_total_robot_mass_kg":
                original_robot_mass,
            "reduced_total_robot_mass_kg":
                reduced_robot_mass,
            "mass_preservation_error_kg": mass_error,
            "source_total_geometry_count": model.ngeom,
            "world_geometry_count": world_geometry_count,
            "robot_geometry_count": robot_geometry_count,
            "visual_candidate_count":
                visual_candidate_count,
            "collision_candidate_count":
                collision_candidate_count,
            "mesh_geometry_count": mesh_geometry_count,
            "geometry_requiring_later_conversion_count":
                unresolved_geometry_count,
        },
        "link_inertials": link_inertials,
        "geometries": geometries,
        "rules": [
            (
                "Preserve total robot mass when toe bodies are "
                "collapsed."
            ),
            (
                "Store complete inertia tensors in each canonical "
                "link frame."
            ),
            (
                "Do not include MuJoCo world geometry in the robot "
                "description."
            ),
            (
                "Do not delete toe geometry when collapsing toe "
                "joints."
            ),
            (
                "Resolve mesh file paths before final URDF "
                "generation."
            ),
            (
                "Convert unsupported MuJoCo primitive types before "
                "final URDF generation."
            ),
        ],
        "errors": errors,
        "valid": not errors,
    }

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        json.dumps(result, indent=2) + "\n",
        encoding="utf-8",
    )

    summary = result["summary"]

    print("============================================")
    print(" LAYER 03-02.10 LINK-PROPERTY CONTRACT")
    print("============================================")
    print(
        "Links and bodies       : "
        f"links={summary['retained_link_count']} "
        f"source_bodies="
        f"{summary['source_robot_body_count']} "
        f"collapsed_toes="
        f"{summary['collapsed_toe_body_count']}"
    )
    print(
        "Mass                   : "
        f"source="
        f"{summary['source_total_robot_mass_kg']:.12f} kg "
        f"reduced="
        f"{summary['reduced_total_robot_mass_kg']:.12f} kg"
    )
    print(
        "Mass preservation error: "
        f"{summary['mass_preservation_error_kg']:.3e} kg"
    )
    print(
        "Geometry               : "
        f"source={summary['source_total_geometry_count']} "
        f"world={summary['world_geometry_count']} "
        f"robot={summary['robot_geometry_count']}"
    )
    print(
        "Geometry classification: "
        f"visual={summary['visual_candidate_count']} "
        f"collision={summary['collision_candidate_count']} "
        f"meshes={summary['mesh_geometry_count']} "
        f"pending_conversion="
        f"{summary['geometry_requiring_later_conversion_count']}"
    )
    print()

    if errors:
        print("RESULT: FAIL")

        for error in errors:
            print(f"  - {error}")

        raise SystemExit(1)

    print(
        "PASS: 26-link geometry and inertial contract generated"
    )
    print(f"Output: {output_path}")
    print("============================================")


if __name__ == "__main__":
    main()
