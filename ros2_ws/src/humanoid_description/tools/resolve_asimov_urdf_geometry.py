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

"""Resolve every ASIMOV MuJoCo geometry into a URDF representation.

URDF-native box, sphere, and cylinder geometries remain primitives.
Compiled MuJoCo mesh assets are resolved through the compiled-mesh
manifest. Capsules and ellipsoids are deterministically exported as
portable OBJ triangle meshes.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path
from typing import Any


EPSILON = 1.0e-10

PACKAGE_NAME = "humanoid_description"

RADIAL_SEGMENTS = 32
CAPSULE_HEMISPHERE_SEGMENTS = 8
ELLIPSOID_LATITUDE_SEGMENTS = 16

GENERATED_PREFIX = "generated_"


def load_json(path: Path) -> dict[str, Any]:
    """Load a UTF-8 JSON document."""

    return json.loads(path.read_text(encoding="utf-8"))


def vector(values: Any) -> list[float]:
    """Convert a numeric sequence to ordinary floats."""

    return [float(value) for value in values]


def normalize_quaternion(
    quaternion_wxyz: list[float],
) -> tuple[float, float, float, float]:
    """Normalize a WXYZ quaternion."""

    if len(quaternion_wxyz) != 4:
        raise ValueError("quaternion must contain four values")

    w, x, y, z = (
        float(value) for value in quaternion_wxyz
    )

    magnitude = math.sqrt(
        w * w + x * x + y * y + z * z
    )

    if magnitude <= EPSILON:
        raise ValueError("quaternion has zero magnitude")

    return (
        w / magnitude,
        x / magnitude,
        y / magnitude,
        z / magnitude,
    )


def quaternion_wxyz_to_rpy(
    quaternion_wxyz: list[float],
) -> list[float]:
    """Convert a normalized WXYZ quaternion to URDF roll-pitch-yaw."""

    w, x, y, z = normalize_quaternion(quaternion_wxyz)

    sin_roll_cos_pitch = 2.0 * (w * x + y * z)
    cos_roll_cos_pitch = 1.0 - 2.0 * (
        x * x + y * y
    )
    roll = math.atan2(
        sin_roll_cos_pitch,
        cos_roll_cos_pitch,
    )

    sin_pitch = 2.0 * (w * y - z * x)
    sin_pitch = max(-1.0, min(1.0, sin_pitch))
    pitch = math.asin(sin_pitch)

    sin_yaw_cos_pitch = 2.0 * (w * z + x * y)
    cos_yaw_cos_pitch = 1.0 - 2.0 * (
        y * y + z * z
    )
    yaw = math.atan2(
        sin_yaw_cos_pitch,
        cos_yaw_cos_pitch,
    )

    return [roll, pitch, yaw]


def stable_asset_key(
    geometry_type: str,
    dimensions: dict[str, Any],
) -> str:
    """Create a deterministic hash for a generated primitive."""

    payload = {
        "geometry_type": geometry_type,
        "dimensions": dimensions,
        "radial_segments": RADIAL_SEGMENTS,
        "capsule_hemisphere_segments":
            CAPSULE_HEMISPHERE_SEGMENTS,
        "ellipsoid_latitude_segments":
            ELLIPSOID_LATITUDE_SEGMENTS,
    }

    encoded = json.dumps(
        payload,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")

    return hashlib.sha256(encoded).hexdigest()[:12]


def write_obj(
    path: Path,
    object_name: str,
    vertices: list[tuple[float, float, float]],
    faces: list[tuple[int, int, int]],
) -> None:
    """Write one deterministic triangle-mesh OBJ file."""

    with path.open(
        "w",
        encoding="utf-8",
        newline="\n",
    ) as stream:
        stream.write(
            "# Generated from an ASIMOV MuJoCo primitive.\n"
        )
        stream.write(
            "# Do not edit manually; regenerate from the "
            "authoritative contracts.\n"
        )
        stream.write(f"o {object_name}\n")

        for x, y, z in vertices:
            stream.write(
                f"v {x:.12g} {y:.12g} {z:.12g}\n"
            )

        for first, second, third in faces:
            stream.write(
                f"f {first + 1} {second + 1} {third + 1}\n"
            )


def connect_rings(
    faces: list[tuple[int, int, int]],
    first_ring: list[int],
    second_ring: list[int],
) -> None:
    """Connect two equal-sized circular vertex rings."""

    segment_count = len(first_ring)

    if len(second_ring) != segment_count:
        raise ValueError("ring sizes do not match")

    for index in range(segment_count):
        next_index = (index + 1) % segment_count

        a = first_ring[index]
        b = first_ring[next_index]
        c = second_ring[index]
        d = second_ring[next_index]

        faces.append((a, b, c))
        faces.append((b, d, c))


def create_circular_ring(
    vertices: list[tuple[float, float, float]],
    radius: float,
    z_position: float,
    segment_count: int,
) -> list[int]:
    """Append one XY-plane circular ring."""

    indices: list[int] = []

    for segment in range(segment_count):
        angle = (
            2.0 * math.pi * segment / segment_count
        )

        indices.append(len(vertices))

        vertices.append(
            (
                radius * math.cos(angle),
                radius * math.sin(angle),
                z_position,
            )
        )

    return indices


def generate_capsule(
    radius: float,
    cylindrical_half_length: float,
) -> tuple[
    list[tuple[float, float, float]],
    list[tuple[int, int, int]],
]:
    """Generate a Z-axis capsule centered at the origin."""

    if radius <= EPSILON:
        raise ValueError("capsule radius must be positive")

    if cylindrical_half_length < 0.0:
        raise ValueError(
            "capsule half-length must not be negative"
        )

    vertices: list[tuple[float, float, float]] = []
    faces: list[tuple[int, int, int]] = []

    bottom_pole = len(vertices)
    vertices.append(
        (
            0.0,
            0.0,
            -cylindrical_half_length - radius,
        )
    )

    rings: list[list[int]] = []

    # Bottom hemisphere, including its equator at z=-half_length.
    for index in range(
        1,
        CAPSULE_HEMISPHERE_SEGMENTS + 1,
    ):
        angle = (
            -0.5 * math.pi
            + index
            * (
                0.5
                * math.pi
                / CAPSULE_HEMISPHERE_SEGMENTS
            )
        )

        ring_radius = radius * math.cos(angle)
        ring_z = (
            -cylindrical_half_length
            + radius * math.sin(angle)
        )

        rings.append(
            create_circular_ring(
                vertices,
                ring_radius,
                ring_z,
                RADIAL_SEGMENTS,
            )
        )

    # Add the upper cylinder ring only when the cylindrical part
    # has nonzero length.
    if cylindrical_half_length > EPSILON:
        rings.append(
            create_circular_ring(
                vertices,
                radius,
                cylindrical_half_length,
                RADIAL_SEGMENTS,
            )
        )

    # Upper hemisphere, excluding its equator and pole.
    for index in range(
        1,
        CAPSULE_HEMISPHERE_SEGMENTS,
    ):
        angle = (
            index
            * (
                0.5
                * math.pi
                / CAPSULE_HEMISPHERE_SEGMENTS
            )
        )

        ring_radius = radius * math.cos(angle)
        ring_z = (
            cylindrical_half_length
            + radius * math.sin(angle)
        )

        rings.append(
            create_circular_ring(
                vertices,
                ring_radius,
                ring_z,
                RADIAL_SEGMENTS,
            )
        )

    top_pole = len(vertices)
    vertices.append(
        (
            0.0,
            0.0,
            cylindrical_half_length + radius,
        )
    )

    first_ring = rings[0]

    for segment in range(RADIAL_SEGMENTS):
        next_segment = (
            segment + 1
        ) % RADIAL_SEGMENTS

        faces.append(
            (
                bottom_pole,
                first_ring[next_segment],
                first_ring[segment],
            )
        )

    for first_ring, second_ring in zip(
        rings[:-1],
        rings[1:],
    ):
        connect_rings(
            faces,
            first_ring,
            second_ring,
        )

    last_ring = rings[-1]

    for segment in range(RADIAL_SEGMENTS):
        next_segment = (
            segment + 1
        ) % RADIAL_SEGMENTS

        faces.append(
            (
                last_ring[segment],
                last_ring[next_segment],
                top_pole,
            )
        )

    return vertices, faces


def generate_ellipsoid(
    radii_xyz: list[float],
) -> tuple[
    list[tuple[float, float, float]],
    list[tuple[int, int, int]],
]:
    """Generate a centered axis-aligned ellipsoid."""

    if len(radii_xyz) != 3:
        raise ValueError(
            "ellipsoid radii must contain three values"
        )

    radius_x, radius_y, radius_z = (
        float(value) for value in radii_xyz
    )

    if min(radius_x, radius_y, radius_z) <= EPSILON:
        raise ValueError(
            "ellipsoid radii must all be positive"
        )

    vertices: list[tuple[float, float, float]] = []
    faces: list[tuple[int, int, int]] = []

    bottom_pole = len(vertices)
    vertices.append((0.0, 0.0, -radius_z))

    rings: list[list[int]] = []

    for latitude_index in range(
        1,
        ELLIPSOID_LATITUDE_SEGMENTS,
    ):
        latitude = (
            -0.5 * math.pi
            + latitude_index
            * (
                math.pi
                / ELLIPSOID_LATITUDE_SEGMENTS
            )
        )

        ring_indices: list[int] = []

        for segment in range(RADIAL_SEGMENTS):
            longitude = (
                2.0
                * math.pi
                * segment
                / RADIAL_SEGMENTS
            )

            ring_indices.append(len(vertices))

            vertices.append(
                (
                    radius_x
                    * math.cos(latitude)
                    * math.cos(longitude),
                    radius_y
                    * math.cos(latitude)
                    * math.sin(longitude),
                    radius_z * math.sin(latitude),
                )
            )

        rings.append(ring_indices)

    top_pole = len(vertices)
    vertices.append((0.0, 0.0, radius_z))

    first_ring = rings[0]

    for segment in range(RADIAL_SEGMENTS):
        next_segment = (
            segment + 1
        ) % RADIAL_SEGMENTS

        faces.append(
            (
                bottom_pole,
                first_ring[next_segment],
                first_ring[segment],
            )
        )

    for first_ring, second_ring in zip(
        rings[:-1],
        rings[1:],
    ):
        connect_rings(
            faces,
            first_ring,
            second_ring,
        )

    last_ring = rings[-1]

    for segment in range(RADIAL_SEGMENTS):
        next_segment = (
            segment + 1
        ) % RADIAL_SEGMENTS

        faces.append(
            (
                last_ring[segment],
                last_ring[next_segment],
                top_pole,
            )
        )

    return vertices, faces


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


def generated_mesh_uri(filename: str) -> str:
    """Return the portable package URI for a generated mesh."""

    return (
        f"package://{PACKAGE_NAME}/"
        f"meshes/generated_primitives/{filename}"
    )


def main() -> None:
    parser = argparse.ArgumentParser(
        description=(
            "Resolve all ASIMOV geometry instances into final "
            "URDF-native or portable-mesh representations."
        )
    )
    parser.add_argument("link_properties", type=Path)
    parser.add_argument("compiled_mesh_manifest", type=Path)
    parser.add_argument("generated_mesh_directory", type=Path)
    parser.add_argument("output_contract", type=Path)
    args = parser.parse_args()

    properties_path = (
        args.link_properties.expanduser().resolve()
    )
    manifest_path = (
        args.compiled_mesh_manifest.expanduser().resolve()
    )
    generated_mesh_directory = (
        args.generated_mesh_directory.expanduser().resolve()
    )
    output_path = (
        args.output_contract.expanduser().resolve()
    )

    if not properties_path.is_file():
        raise SystemExit(
            f"FAIL: link-property contract missing: "
            f"{properties_path}"
        )

    if not manifest_path.is_file():
        raise SystemExit(
            f"FAIL: compiled mesh manifest missing: "
            f"{manifest_path}"
        )

    properties = load_json(properties_path)
    compiled_manifest = load_json(manifest_path)

    if properties.get("valid") is not True:
        raise SystemExit(
            "FAIL: link-property contract is invalid"
        )

    if compiled_manifest.get("valid") is not True:
        raise SystemExit(
            "FAIL: compiled mesh manifest is invalid"
        )

    generated_mesh_directory.mkdir(
        parents=True,
        exist_ok=True,
    )
    output_path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    # Remove only files owned by this deterministic generator.
    for stale_path in generated_mesh_directory.glob(
        f"{GENERATED_PREFIX}*.obj"
    ):
        stale_path.unlink()

    compiled_assets = {
        asset["mesh_asset_name"]: asset
        for asset in compiled_manifest["mesh_assets"]
    }

    generated_assets: dict[
        tuple[str, str],
        dict[str, Any],
    ] = {}

    geometry_records: list[dict[str, Any]] = []
    errors: list[str] = []

    direct_primitive_instance_count = 0
    compiled_mesh_instance_count = 0
    generated_mesh_instance_count = 0
    excluded_no_role_count = 0
    visual_instance_count = 0
    collision_instance_count = 0

    for geometry in properties["geometries"]:
        geometry_name = geometry["source_geometry_name"]
        geometry_type = geometry["source_geometry_type"]
        classification = geometry["classification"]

        emit_visual = bool(
            classification["visual_candidate"]
        )
        emit_collision = bool(
            classification["collision_candidate"]
        )

        if emit_visual:
            visual_instance_count += 1

        if emit_collision:
            collision_instance_count += 1

        if not emit_visual and not emit_collision:
            excluded_no_role_count += 1

        origin_quaternion = vector(
            geometry["origin"]["quaternion_wxyz"]
        )

        try:
            origin_rpy = quaternion_wxyz_to_rpy(
                origin_quaternion
            )
        except ValueError as error:
            errors.append(
                f"{geometry_name}: invalid orientation: {error}"
            )
            continue

        resolved_geometry: dict[str, Any] | None = None
        resolution_source = None

        if geometry_type == "box":
            dimensions = geometry["urdf_conversion"].get(
                "dimensions_xyz_m"
            )

            if (
                not dimensions
                or len(dimensions) != 3
                or min(float(value) for value in dimensions)
                <= EPSILON
            ):
                errors.append(
                    f"{geometry_name}: invalid box dimensions"
                )
                continue

            resolved_geometry = {
                "type": "box",
                "size_xyz_m": vector(dimensions),
            }
            resolution_source = "native_urdf_primitive"
            direct_primitive_instance_count += 1

        elif geometry_type == "sphere":
            radius = geometry["urdf_conversion"].get(
                "radius_m"
            )

            if radius is None or float(radius) <= EPSILON:
                errors.append(
                    f"{geometry_name}: invalid sphere radius"
                )
                continue

            resolved_geometry = {
                "type": "sphere",
                "radius_m": float(radius),
            }
            resolution_source = "native_urdf_primitive"
            direct_primitive_instance_count += 1

        elif geometry_type == "cylinder":
            radius = geometry["urdf_conversion"].get(
                "radius_m"
            )
            length = geometry["urdf_conversion"].get(
                "length_m"
            )

            if (
                radius is None
                or length is None
                or float(radius) <= EPSILON
                or float(length) <= EPSILON
            ):
                errors.append(
                    f"{geometry_name}: invalid cylinder dimensions"
                )
                continue

            resolved_geometry = {
                "type": "cylinder",
                "radius_m": float(radius),
                "length_m": float(length),
            }
            resolution_source = "native_urdf_primitive"
            direct_primitive_instance_count += 1

        elif geometry_type == "mesh":
            asset_name = geometry.get("mesh_asset_name")
            asset = compiled_assets.get(asset_name)

            if asset is None:
                errors.append(
                    f"{geometry_name}: compiled mesh asset "
                    f"not resolved: {asset_name}"
                )
                continue

            resolved_geometry = {
                "type": "mesh",
                "filename": asset["package_uri"],
                "scale_xyz": [1.0, 1.0, 1.0],
                "asset_class":
                    "compiled_mjcf_mesh",
                "mesh_asset_name": asset_name,
                "sha256": asset["sha256"],
            }
            resolution_source = "compiled_mesh_manifest"
            compiled_mesh_instance_count += 1

        elif geometry_type == "capsule":
            conversion = geometry["urdf_conversion"]
            radius = float(conversion["radius_m"])
            half_length = float(
                conversion["cylindrical_half_length_m"]
            )

            dimensions = {
                "radius_m": radius,
                "cylindrical_half_length_m": half_length,
            }

            key_hash = stable_asset_key(
                "capsule",
                dimensions,
            )
            asset_key = ("capsule", key_hash)

            if asset_key not in generated_assets:
                try:
                    vertices, faces = generate_capsule(
                        radius,
                        half_length,
                    )
                except ValueError as error:
                    errors.append(
                        f"{geometry_name}: {error}"
                    )
                    continue

                filename = (
                    f"generated_capsule_{key_hash}.obj"
                    )
                generated_path = (
                    generated_mesh_directory / filename
                    )

                write_obj(
                    generated_path,
                    f"capsule_{key_hash}",
                    vertices,
                    faces,
                    )

                generated_assets[asset_key] = {
                    "geometry_type": "capsule",
                    "dimensions": dimensions,
                    "filename": filename,
                    "package_uri":
                        generated_mesh_uri(filename),
                    "sha256":
                        sha256_file(generated_path),
                    "vertex_count": len(vertices),
                    "triangle_face_count": len(faces),
                    "generation": {
                        "radial_segments": RADIAL_SEGMENTS,
                        "hemisphere_segments": (
                            CAPSULE_HEMISPHERE_SEGMENTS
                        ),
                        "axis": "z",
                        },
                }

            asset = generated_assets[asset_key]

            resolved_geometry = {
                "type": "mesh",
                "filename": asset["package_uri"],
                "scale_xyz": [1.0, 1.0, 1.0],
                "asset_class":
                    "generated_capsule_mesh",
                "sha256": asset["sha256"],
            }
            resolution_source = "generated_primitive_mesh"
            generated_mesh_instance_count += 1

        elif geometry_type == "ellipsoid":
            conversion = geometry["urdf_conversion"]
            radii = vector(
                conversion["radii_xyz_m"]
            )

            dimensions = {
                "radii_xyz_m": radii,
            }

            key_hash = stable_asset_key(
                "ellipsoid",
                dimensions,
            )
            asset_key = ("ellipsoid", key_hash)

            if asset_key not in generated_assets:
                try:
                    vertices, faces = generate_ellipsoid(
                        radii
                    )
                except ValueError as error:
                    errors.append(
                        f"{geometry_name}: {error}"
                    )
                    continue

                filename = (
                    f"generated_ellipsoid_{key_hash}.obj"
                )
                generated_path = (
                    generated_mesh_directory / filename
                )

                write_obj(
                    generated_path,
                    f"ellipsoid_{key_hash}",
                    vertices,
                    faces,
                )

                generated_assets[asset_key] = {
                    "geometry_type": "ellipsoid",
                    "dimensions": dimensions,
                    "filename": filename,
                    "package_uri":
                        generated_mesh_uri(filename),
                    "sha256":
                        sha256_file(generated_path),
                    "vertex_count": len(vertices),
                    "triangle_face_count": len(faces),
                    "generation": {
                        "radial_segments": RADIAL_SEGMENTS,
                        "latitude_segments": (
                            ELLIPSOID_LATITUDE_SEGMENTS
                        ),
                        },
                }

            asset = generated_assets[asset_key]

            resolved_geometry = {
                "type": "mesh",
                "filename": asset["package_uri"],
                "scale_xyz": [1.0, 1.0, 1.0],
                "asset_class":
                    "generated_ellipsoid_mesh",
                "sha256": asset["sha256"],
            }
            resolution_source = "generated_primitive_mesh"
            generated_mesh_instance_count += 1

        else:
            errors.append(
                f"{geometry_name}: unsupported robot geometry "
                f"type: {geometry_type}"
            )
            continue

        geometry_records.append(
            {
                "source_geometry_id":
                    geometry["source_geometry_id"],
                "source_geometry_name":
                    geometry_name,
                "source_geometry_type":
                    geometry_type,
                "source_body_name":
                    geometry["source_body_name"],
                "target_link_name":
                    geometry["target_link_name"],
                "merged_from_collapsed_body":
                    geometry[
                        "merged_from_collapsed_body"
                    ],
                "origin": {
                    "xyz_m": vector(
                        geometry["origin"]["xyz_m"]
                    ),
                    "rpy_rad": origin_rpy,
                    "source_quaternion_wxyz": origin_quaternion,
                    },
                "roles": {
                    "emit_visual": emit_visual,
                    "emit_collision": emit_collision,
                    "excluded_no_urdf_role": (
                        not emit_visual and not emit_collision
                    ),
                    },
                "material": {
                    "rgba": vector(geometry["rgba"]),
                    "source_material_asset_name": geometry[
                        "material_asset_name"
                    ],
                    },
                "collision_filter_traceability":
                    geometry["collision_filter"],
                "resolution_source":
                    resolution_source,
                "urdf_geometry":
                    resolved_geometry,
            }
        )

    generated_asset_records = sorted(
        generated_assets.values(),
        key=lambda record: (
            record["geometry_type"],
            record["filename"],
        ),
    )

    generated_files = sorted(
        generated_mesh_directory.glob(
            f"{GENERATED_PREFIX}*.obj"
        )
    )

    if len(generated_files) != len(
        generated_asset_records
    ):
        errors.append(
            "generated primitive file count does not match "
            "generated asset count"
        )

    source_geometry_count = len(
        properties["geometries"]
    )
    resolved_geometry_count = len(geometry_records)

    if resolved_geometry_count != source_geometry_count:
        errors.append(
            "resolved geometry count does not match source "
            f"geometry count: resolved={resolved_geometry_count}, "
            f"source={source_geometry_count}"
        )

    unresolved_geometry_count = len(errors)

    result = {
        "schema_version": 1,
        "source_link_property_contract":
            str(properties_path),
        "source_compiled_mesh_manifest":
            str(manifest_path),
        "coordinate_conventions": {
            "distance": "meter",
            "angle": "radian",
            "source_quaternion_order": "wxyz",
            "urdf_origin_rotation": "rpy",
            "generated_mesh_axis": "z_when_applicable",
            },
        "summary": {
            "source_geometry_instance_count": source_geometry_count,
            "resolved_geometry_instance_count": resolved_geometry_count,
            "direct_primitive_instance_count": (
                direct_primitive_instance_count
            ),
            "compiled_mesh_instance_count": compiled_mesh_instance_count,
            "generated_mesh_instance_count": generated_mesh_instance_count,
            "unique_generated_mesh_asset_count": len(
                generated_asset_records
            ),
            "visual_geometry_instance_count": visual_instance_count,
            "collision_geometry_instance_count": (
                collision_instance_count
            ),
            "excluded_no_role_instance_count": excluded_no_role_count,
            "unresolved_geometry_count": unresolved_geometry_count,
            },
        "generation_policy": {
            "capsule_conversion": "deterministic_triangle_mesh",
            "ellipsoid_conversion": "deterministic_triangle_mesh",
            "compiled_mesh_scale_xyz": [1.0, 1.0, 1.0],
            "generated_mesh_scale_xyz": [1.0, 1.0, 1.0],
            "portable_package_name": PACKAGE_NAME,
            },
        "generated_mesh_assets":
            generated_asset_records,
        "geometries": geometry_records,
        "rules": [
            (
                "Use native URDF primitives for boxes, spheres, "
                "and cylinders."
            ),
            (
                "Use the compiled-mesh manifest for MuJoCo mesh "
                "geometries."
            ),
            (
                "Represent capsules and ellipsoids with generated "
                "portable OBJ assets."
            ),
            (
                "Use the recorded origin RPY without additional "
                "mesh normalization transforms."
            ),
            (
                "Preserve geometries originating from collapsed "
                "toe bodies."
            ),
            (
                "Do not generate the final URDF while any geometry "
                "remains unresolved."
            ),
            ],
        "errors": errors,
        "valid": not errors,
    }

    output_path.write_text(
        json.dumps(result, indent=2) + "\n",
        encoding="utf-8",
    )

    summary = result["summary"]

    print("============================================")
    print(" LAYER 03-02.12 RESOLVED URDF GEOMETRY")
    print("============================================")
    print(
        "Geometry instances       : "
        f"source="
        f"{summary['source_geometry_instance_count']} "
        f"resolved="
        f"{summary['resolved_geometry_instance_count']}"
    )
    print(
        "Native primitives        : "
        f"{summary['direct_primitive_instance_count']}"
    )
    print(
        "Compiled mesh instances  : "
        f"{summary['compiled_mesh_instance_count']}"
    )
    print(
        "Generated mesh instances : "
        f"{summary['generated_mesh_instance_count']}"
    )
    print(
        "Unique generated assets  : "
        f"{summary['unique_generated_mesh_asset_count']}"
    )
    print(
        "Visual/collision roles   : "
        f"visual="
        f"{summary['visual_geometry_instance_count']} "
        f"collision="
        f"{summary['collision_geometry_instance_count']}"
    )
    print(
        "Excluded no-role records : "
        f"{summary['excluded_no_role_instance_count']}"
    )
    print(
        "Unresolved geometries    : "
        f"{summary['unresolved_geometry_count']}"
    )
    print()

    if errors:
        print("RESULT: FAIL")

        for error in errors:
            print(f"  - {error}")

        raise SystemExit(1)

    print("PASS: every robot geometry has a URDF representation")
    print(f"Generated meshes: {generated_mesh_directory}")
    print(f"Contract: {output_path}")
    print("============================================")


if __name__ == "__main__":
    main()
