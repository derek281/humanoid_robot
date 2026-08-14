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

"""Export canonical mesh assets from a compiled MuJoCo model.

The tool exports the compiler-processed MuJoCo mesh vertices and
triangle faces. The compiled geometry poses recorded by the link-
property contract will later place these assets in their link frames.

The mesh normalization offsets are recorded for traceability but are
not applied again, because the compiled geometry pose already includes
the corresponding MuJoCo mesh adjustment.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from collections import defaultdict
from pathlib import Path
from typing import Any

import mujoco
import numpy as np


EXPECTED_PACKAGE_NAME = "humanoid_description"
GENERATED_FILE_PREFIX = "mjcf_mesh_"


def load_json(path: Path) -> dict[str, Any]:
    """Load a UTF-8 JSON document."""

    return json.loads(path.read_text(encoding="utf-8"))


def object_name(
    model: mujoco.MjModel,
    object_type: mujoco.mjtObj,
    object_id: int,
    fallback: str,
) -> str:
    """Return the MuJoCo object name or a stable fallback."""

    name = mujoco.mj_id2name(
        model,
        object_type,
        object_id,
    )

    return name if name else fallback


def vector(values: Any) -> list[float]:
    """Convert a numeric vector into JSON-safe floats."""

    return [float(value) for value in values]


def safe_filename_component(value: str) -> str:
    """Convert a MuJoCo asset name into a safe filename component."""

    safe = re.sub(
        r"[^A-Za-z0-9_.-]+",
        "_",
        value.strip(),
    ).strip("._")

    return safe if safe else "unnamed_mesh"


def sha256_file(path: Path) -> str:
    """Calculate a file's SHA-256 checksum."""

    digest = hashlib.sha256()

    with path.open("rb") as stream:
        while True:
            block = stream.read(1024 * 1024)

            if not block:
                break

            digest.update(block)

    return digest.hexdigest()


def resolve_face_indices(
    raw_faces: np.ndarray,
    vertex_address: int,
    vertex_count: int,
) -> np.ndarray:
    """Normalize MuJoCo face indices to mesh-local indices.

    MuJoCo model layouts can be validated defensively by accepting
    either mesh-local indices or indices addressing the global mesh
    vertex array.
    """

    faces = np.asarray(raw_faces, dtype=np.int64).copy()

    if faces.size == 0:
        raise ValueError("mesh contains no triangle faces")

    minimum = int(np.min(faces))
    maximum = int(np.max(faces))

    local_indices = (
        minimum >= 0
        and maximum < vertex_count
    )

    global_indices = (
        minimum >= vertex_address
        and maximum < vertex_address + vertex_count
    )

    if local_indices:
        return faces

    if global_indices:
        return faces - vertex_address

    raise ValueError(
        "face indices are outside both the local and global "
        "vertex ranges"
    )


def write_obj(
    path: Path,
    asset_name: str,
    vertices: np.ndarray,
    faces: np.ndarray,
) -> None:
    """Write one deterministic triangle-mesh OBJ file."""

    with path.open("w", encoding="utf-8", newline="\n") as stream:
        stream.write(
            "# Generated from the compiled ASIMOV MuJoCo model.\n"
        )
        stream.write(
            "# Do not edit manually; regenerate from the "
            "authoritative MJCF.\n"
        )
        stream.write(f"o {safe_filename_component(asset_name)}\n")

        for vertex in vertices:
            stream.write(
                "v "
                f"{float(vertex[0]):.12g} "
                f"{float(vertex[1]):.12g} "
                f"{float(vertex[2]):.12g}\n"
            )

        for face in faces:
            # OBJ indices are one-based.
            stream.write(
                "f "
                f"{int(face[0]) + 1} "
                f"{int(face[1]) + 1} "
                f"{int(face[2]) + 1}\n"
            )


def usage_role(
    visual_candidate: bool,
    collision_candidate: bool,
) -> str:
    """Return a concise aggregate mesh usage role."""

    if visual_candidate and collision_candidate:
        return "visual_and_collision"

    if visual_candidate:
        return "visual_only"

    if collision_candidate:
        return "collision_only"

    return "unclassified"


def main() -> None:
    parser = argparse.ArgumentParser(
        description=(
            "Export the unique compiled MuJoCo meshes used by the "
            "canonical ASIMOV ROS description."
        )
    )
    parser.add_argument("model", type=Path)
    parser.add_argument("link_properties", type=Path)
    parser.add_argument("output_mesh_directory", type=Path)
    parser.add_argument("output_manifest", type=Path)
    args = parser.parse_args()

    model_path = args.model.expanduser().resolve()
    properties_path = (
        args.link_properties.expanduser().resolve()
    )
    output_mesh_directory = (
        args.output_mesh_directory.expanduser().resolve()
    )
    output_manifest = (
        args.output_manifest.expanduser().resolve()
    )

    if not model_path.is_file():
        raise SystemExit(
            f"FAIL: MJCF model not found: {model_path}"
        )

    if not properties_path.is_file():
        raise SystemExit(
            "FAIL: link-property contract not found: "
            f"{properties_path}"
        )

    properties = load_json(properties_path)

    if properties.get("valid") is not True:
        raise SystemExit(
            "FAIL: link-property contract is invalid"
        )

    model = mujoco.MjModel.from_xml_path(str(model_path))

    output_mesh_directory.mkdir(
        parents=True,
        exist_ok=True,
    )
    output_manifest.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    # Remove only files generated by this tool. Other package meshes
    # are left untouched.
    for stale_path in output_mesh_directory.glob(
        f"{GENERATED_FILE_PREFIX}*.obj"
    ):
        stale_path.unlink()

    mesh_usages: dict[str, list[dict[str, Any]]] = defaultdict(list)
    errors: list[str] = []

    mesh_geometry_instance_count = 0

    for geometry in properties["geometries"]:
        if geometry["source_geometry_type"] != "mesh":
            continue

        mesh_geometry_instance_count += 1
        asset_name = geometry.get("mesh_asset_name")

        if not asset_name:
            errors.append(
                "mesh geometry has no mesh asset name: "
                f"{geometry['source_geometry_name']}"
            )
            continue

        classification = geometry["classification"]

        mesh_usages[asset_name].append(
            {
                "source_geometry_name":
                    geometry["source_geometry_name"],
                "source_body_name":
                    geometry["source_body_name"],
                "target_link_name":
                    geometry["target_link_name"],
                "merged_from_collapsed_body":
                    geometry[
                        "merged_from_collapsed_body"
                    ],
                "visual_candidate":
                    bool(
                        classification["visual_candidate"]
                    ),
                "collision_candidate":
                    bool(
                        classification[
                            "collision_candidate"
                        ]
                    ),
                "rgba": geometry["rgba"],
            }
        )

    asset_records: list[dict[str, Any]] = []

    for asset_name in sorted(mesh_usages):
        mesh_id = mujoco.mj_name2id(
            model,
            mujoco.mjtObj.mjOBJ_MESH,
            asset_name,
        )

        if mesh_id < 0:
            errors.append(
                f"mesh asset is absent from compiled model: "
                f"{asset_name}"
            )
            continue

        vertex_address = int(
            model.mesh_vertadr[mesh_id]
        )
        vertex_count = int(
            model.mesh_vertnum[mesh_id]
        )
        face_address = int(
            model.mesh_faceadr[mesh_id]
        )
        face_count = int(
            model.mesh_facenum[mesh_id]
        )

        if vertex_count <= 0:
            errors.append(
                f"{asset_name}: mesh contains no vertices"
            )
            continue

        if face_count <= 0:
            errors.append(
                f"{asset_name}: mesh contains no triangle faces"
            )
            continue

        vertices = np.asarray(
            model.mesh_vert[
                vertex_address:
                vertex_address + vertex_count
            ],
            dtype=np.float64,
        ).copy()

        raw_faces = np.asarray(
            model.mesh_face[
                face_address:
                face_address + face_count
            ],
            dtype=np.int64,
        ).copy()

        if vertices.shape != (vertex_count, 3):
            errors.append(
                f"{asset_name}: unexpected vertex-array shape "
                f"{vertices.shape}"
            )
            continue

        if raw_faces.shape != (face_count, 3):
            errors.append(
                f"{asset_name}: unexpected face-array shape "
                f"{raw_faces.shape}"
            )
            continue

        if not np.all(np.isfinite(vertices)):
            errors.append(
                f"{asset_name}: mesh contains non-finite vertices"
            )
            continue

        try:
            faces = resolve_face_indices(
                raw_faces,
                vertex_address,
                vertex_count,
            )
        except ValueError as error:
            errors.append(f"{asset_name}: {error}")
            continue

        safe_name = safe_filename_component(asset_name)
        filename = (
            f"{GENERATED_FILE_PREFIX}"
            f"{mesh_id:03d}_{safe_name}.obj"
        )
        output_path = output_mesh_directory / filename

        write_obj(
            output_path,
            asset_name,
            vertices,
            faces,
        )

        minimum = np.min(vertices, axis=0)
        maximum = np.max(vertices, axis=0)
        dimensions = maximum - minimum

        usages = mesh_usages[asset_name]
        visual_candidate = any(
            usage["visual_candidate"]
            for usage in usages
        )
        collision_candidate = any(
            usage["collision_candidate"]
            for usage in usages
        )

        package_relative_path = (
            "meshes/compiled_mjcf/"
            f"{filename}"
        )
        package_uri = (
            f"package://{EXPECTED_PACKAGE_NAME}/"
            f"{package_relative_path}"
        )

        asset_records.append(
            {
                "mesh_id": mesh_id,
                "mesh_asset_name": asset_name,
                "export_format": "obj_triangle_mesh",
                "exported_filename": filename,
                "package_relative_path":
                    package_relative_path,
                "package_uri": package_uri,
                "sha256": sha256_file(output_path),
                "vertex_count": vertex_count,
                "triangle_face_count": face_count,
                "bounding_box": {
                    "minimum_xyz_m": vector(minimum),
                    "maximum_xyz_m": vector(maximum),
                    "dimensions_xyz_m":
                        vector(dimensions),
                },
                "compiled_asset_metadata": {
                    "mesh_scale":
                        vector(model.mesh_scale[mesh_id]),
                    "mesh_pos":
                        vector(model.mesh_pos[mesh_id]),
                    "mesh_quat_wxyz":
                        vector(model.mesh_quat[mesh_id]),
                    "metadata_policy":
                        (
                            "traceability_only_do_not_apply_again"
                        ),
                },
                "urdf_mesh": {
                    "filename": package_uri,
                    "scale_xyz": [1.0, 1.0, 1.0],
                    "placement_source":
                        (
                            "compiled_geom_origin_from_"
                            "link_property_contract"
                        ),
                },
                "usage": {
                    "role": usage_role(
                        visual_candidate,
                        collision_candidate,
                    ),
                    "visual_candidate":
                        visual_candidate,
                    "collision_candidate":
                        collision_candidate,
                    "geometry_instance_count":
                        len(usages),
                    "target_links": sorted(
                        {
                            usage["target_link_name"]
                            for usage in usages
                        }
                    ),
                    "geometry_instances": usages,
                },
            }
        )

    exported_usage_count = sum(
        record["usage"]["geometry_instance_count"]
        for record in asset_records
    )

    if exported_usage_count != mesh_geometry_instance_count:
        errors.append(
            "exported mesh usage count does not match the "
            "link-property contract: "
            f"exported={exported_usage_count}, "
            f"expected={mesh_geometry_instance_count}"
        )

    exported_files = sorted(
        output_mesh_directory.glob(
            f"{GENERATED_FILE_PREFIX}*.obj"
        )
    )

    if len(exported_files) != len(asset_records):
        errors.append(
            "exported file count does not match mesh asset count: "
            f"files={len(exported_files)}, "
            f"assets={len(asset_records)}"
        )

    visual_asset_count = sum(
        record["usage"]["visual_candidate"]
        for record in asset_records
    )
    collision_asset_count = sum(
        record["usage"]["collision_candidate"]
        for record in asset_records
    )
    both_role_asset_count = sum(
        record["usage"]["visual_candidate"]
        and record["usage"]["collision_candidate"]
        for record in asset_records
    )

    result = {
        "schema_version": 1,
        "source_model": str(model_path),
        "source_link_property_contract":
            str(properties_path),
        "export_policy": {
            "source_geometry":
                "compiled_mujoco_mesh_vertices_and_faces",
            "output_format": "obj_triangle_mesh",
            "mesh_normalization_reapplied": False,
            "compiled_geom_pose_required": True,
            "urdf_mesh_scale": [1.0, 1.0, 1.0],
            "package_name": EXPECTED_PACKAGE_NAME,
        },
        "summary": {
            "mesh_geometry_instance_count":
                mesh_geometry_instance_count,
            "unique_mesh_asset_count":
                len(mesh_usages),
            "exported_mesh_asset_count":
                len(asset_records),
            "exported_obj_file_count":
                len(exported_files),
            "visual_mesh_asset_count":
                visual_asset_count,
            "collision_mesh_asset_count":
                collision_asset_count,
            "visual_and_collision_asset_count":
                both_role_asset_count,
            "unresolved_mesh_asset_count":
                len(mesh_usages) - len(asset_records),
        },
        "mesh_assets": asset_records,
        "rules": [
            (
                "Use the package URI recorded in this manifest "
                "instead of source filesystem paths."
            ),
            (
                "Use scale 1 1 1 for exported compiled OBJ assets."
            ),
            (
                "Use the compiled geometry origin from the link-"
                "property contract."
            ),
            (
                "Do not apply mesh_pos or mesh_quat a second time."
            ),
            (
                "Do not edit generated OBJ files manually."
            ),
            (
                "Regenerate assets when the authoritative MJCF "
                "changes."
            ),
        ],
        "errors": errors,
        "valid": not errors,
    }

    output_manifest.write_text(
        json.dumps(result, indent=2) + "\n",
        encoding="utf-8",
    )

    summary = result["summary"]

    print("============================================")
    print(" LAYER 03-02.11 COMPILED MESH EXPORT")
    print("============================================")
    print(
        "Mesh geometry instances : "
        f"{summary['mesh_geometry_instance_count']}"
    )
    print(
        "Unique mesh assets       : "
        f"{summary['unique_mesh_asset_count']}"
    )
    print(
        "Exported OBJ assets      : "
        f"{summary['exported_mesh_asset_count']}"
    )
    print(
        "Visual mesh assets       : "
        f"{summary['visual_mesh_asset_count']}"
    )
    print(
        "Collision mesh assets    : "
        f"{summary['collision_mesh_asset_count']}"
    )
    print(
        "Unresolved mesh assets   : "
        f"{summary['unresolved_mesh_asset_count']}"
    )
    print()

    if errors:
        print("RESULT: FAIL")

        for error in errors:
            print(f"  - {error}")

        raise SystemExit(1)

    print("PASS: canonical compiled mesh assets exported")
    print(f"Mesh directory: {output_mesh_directory}")
    print(f"Manifest: {output_manifest}")
    print("============================================")


if __name__ == "__main__":
    main()
