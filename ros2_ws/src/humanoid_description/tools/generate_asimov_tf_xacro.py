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

"""Generate the canonical ASIMOV TF and kinematic Xacro.

This generator combines the accepted topology, joint-frame, inertial,
and resolved-geometry contracts. The generated description is intended
for robot_state_publisher, TF, visualization, collision inspection, and
kinematic consumers.

Effort and velocity values are deliberately zero-valued TF-only
sentinels. They are not approved hardware limits and must not be used
as the ros2_control safety contract.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import xml.etree.ElementTree as ET
from collections import defaultdict
from pathlib import Path
from typing import Any


XACRO_NAMESPACE = "http://www.ros.org/wiki/xacro"

EXPECTED_ROOT_LINK = "pelvis_link"
EXPECTED_LINK_COUNT = 26
EXPECTED_JOINT_COUNT = 25

TF_ONLY_EFFORT_LIMIT = 0.0
TF_ONLY_VELOCITY_LIMIT = 0.0

FORBIDDEN_LINK_NAMES = {
    "world",
    "left_toe_link",
    "right_toe_link",
}

FORBIDDEN_JOINT_NAMES = {
    "floating_base",
    "left_toe_joint",
    "right_toe_joint",
}


ET.register_namespace("xacro", XACRO_NAMESPACE)


def load_json(path: Path) -> dict[str, Any]:
    """Load one UTF-8 JSON contract."""

    return json.loads(path.read_text(encoding="utf-8"))


def sha256_file(path: Path) -> str:
    """Calculate the SHA-256 checksum of one file."""

    digest = hashlib.sha256()

    with path.open("rb") as stream:
        while True:
            block = stream.read(1024 * 1024)

            if not block:
                break

            digest.update(block)

    return digest.hexdigest()


def number(value: float) -> str:
    """Format a float deterministically for XML output."""

    numeric = float(value)

    if abs(numeric) < 1.0e-15:
        numeric = 0.0

    return f"{numeric:.12g}"


def vector(values: list[float]) -> str:
    """Format a three- or four-element numeric vector."""

    return " ".join(number(value) for value in values)


def safe_name(value: str) -> str:
    """Create a stable XML name component."""

    cleaned = re.sub(
        r"[^A-Za-z0-9_.-]+",
        "_",
        value,
    ).strip("._")

    return cleaned if cleaned else "unnamed"


def material_name(rgba: list[float]) -> str:
    """Create a deterministic name for an RGBA material."""

    payload = ",".join(number(value) for value in rgba)
    digest = hashlib.sha256(
        payload.encode("utf-8")
    ).hexdigest()[:12]

    return f"asimov_rgba_{digest}"


def add_origin(
    parent: ET.Element,
    xyz: list[float],
    rpy: list[float],
) -> None:
    """Add one URDF origin element."""

    ET.SubElement(
        parent,
        "origin",
        {
            "xyz": vector(xyz),
            "rpy": vector(rpy),
        },
    )


def add_geometry(
    parent: ET.Element,
    geometry: dict[str, Any],
) -> None:
    """Add one resolved URDF geometry element."""

    geometry_element = ET.SubElement(parent, "geometry")
    geometry_type = geometry["type"]

    if geometry_type == "box":
        ET.SubElement(
            geometry_element,
            "box",
            {
                "size": vector(
                    geometry["size_xyz_m"]
                ),
            },
        )
        return

    if geometry_type == "sphere":
        ET.SubElement(
            geometry_element,
            "sphere",
            {
                "radius": number(
                    geometry["radius_m"]
                ),
            },
        )
        return

    if geometry_type == "cylinder":
        ET.SubElement(
            geometry_element,
            "cylinder",
            {
                "radius": number(
                    geometry["radius_m"]
                ),
                "length": number(
                    geometry["length_m"]
                ),
            },
        )
        return

    if geometry_type == "mesh":
        ET.SubElement(
            geometry_element,
            "mesh",
            {
                "filename": geometry["filename"],
                "scale": vector(
                    geometry["scale_xyz"]
                ),
            },
        )
        return

    raise ValueError(
        f"unsupported resolved geometry type: {geometry_type}"
    )


def main() -> None:
    parser = argparse.ArgumentParser(
        description=(
            "Generate the complete canonical ASIMOV TF Xacro "
            "from accepted model contracts."
        )
    )
    parser.add_argument("topology_contract", type=Path)
    parser.add_argument("joint_frame_contract", type=Path)
    parser.add_argument("link_property_contract", type=Path)
    parser.add_argument("geometry_contract", type=Path)
    parser.add_argument("output_xacro", type=Path)
    parser.add_argument("output_report", type=Path)
    args = parser.parse_args()

    topology_path = args.topology_contract.expanduser().resolve()
    joint_path = args.joint_frame_contract.expanduser().resolve()
    link_path = args.link_property_contract.expanduser().resolve()
    geometry_path = args.geometry_contract.expanduser().resolve()
    output_xacro_path = args.output_xacro.expanduser().resolve()
    output_report_path = args.output_report.expanduser().resolve()

    input_paths = {
        "topology": topology_path,
        "joint_frames": joint_path,
        "link_properties": link_path,
        "resolved_geometry": geometry_path,
    }

    errors: list[str] = []

    for name, path in input_paths.items():
        if not path.is_file():
            errors.append(
                f"{name} contract does not exist: {path}"
            )

    if errors:
        for error in errors:
            print(f"FAIL: {error}")

        raise SystemExit(1)

    topology = load_json(topology_path)
    joint_contract = load_json(joint_path)
    link_contract = load_json(link_path)
    geometry_contract = load_json(geometry_path)

    contracts = {
        "topology": topology,
        "joint_frames": joint_contract,
        "link_properties": link_contract,
        "resolved_geometry": geometry_contract,
    }

    for name, contract in contracts.items():
        if contract.get("valid") is not True:
            errors.append(f"{name} contract is invalid")

    retained_links = sorted(
        topology["retained_links"],
        key=lambda record: int(record["source_body_id"]),
    )

    link_names = [
        record["canonical_link_name"]
        for record in retained_links
    ]
    link_name_set = set(link_names)

    topology_joints = sorted(
        topology["canonical_joints"],
        key=lambda record: int(record["sequence_index"]),
    )

    topology_joint_names = [
        record["canonical_joint_name"]
        for record in topology_joints
    ]

    joint_records = sorted(
        joint_contract["joints"],
        key=lambda record: int(record["sequence_index"]),
    )

    joint_names = [
        record["joint_name"]
        for record in joint_records
    ]

    inertials_by_link = {
        record["link_name"]: record
        for record in link_contract["link_inertials"]
    }

    geometries_by_link: dict[
        str,
        list[dict[str, Any]],
    ] = defaultdict(list)

    for geometry in geometry_contract["geometries"]:
        geometries_by_link[
            geometry["target_link_name"]
        ].append(geometry)

    for records in geometries_by_link.values():
        records.sort(
            key=lambda record: int(
                record["source_geometry_id"]
            )
        )

    if len(link_names) != EXPECTED_LINK_COUNT:
        errors.append(
            f"link count is {len(link_names)}, "
            f"expected {EXPECTED_LINK_COUNT}"
        )

    if len(set(link_names)) != len(link_names):
        errors.append("link names contain duplicates")

    if len(joint_names) != EXPECTED_JOINT_COUNT:
        errors.append(
            f"joint count is {len(joint_names)}, "
            f"expected {EXPECTED_JOINT_COUNT}"
        )

    if len(set(joint_names)) != len(joint_names):
        errors.append("joint names contain duplicates")

    if joint_names != topology_joint_names:
        errors.append(
            "joint-frame order does not match topology order"
        )

    if set(inertials_by_link) != link_name_set:
        missing = sorted(
            link_name_set - set(inertials_by_link)
        )
        extra = sorted(
            set(inertials_by_link) - link_name_set
        )

        if missing:
            errors.append(
                "missing inertials for links: "
                + ", ".join(missing)
            )

        if extra:
            errors.append(
                "inertials exist for unknown links: "
                + ", ".join(extra)
            )

    unknown_geometry_links = sorted(
        set(geometries_by_link) - link_name_set
    )

    if unknown_geometry_links:
        errors.append(
            "geometry targets unknown links: "
            + ", ".join(unknown_geometry_links)
        )

    forbidden_links_present = sorted(
        link_name_set & FORBIDDEN_LINK_NAMES
    )

    if forbidden_links_present:
        errors.append(
            "forbidden links retained: "
            + ", ".join(forbidden_links_present)
        )

    forbidden_joints_present = sorted(
        set(joint_names) & FORBIDDEN_JOINT_NAMES
    )

    if forbidden_joints_present:
        errors.append(
            "forbidden joints retained: "
            + ", ".join(forbidden_joints_present)
        )

    child_links: set[str] = set()

    for joint in joint_records:
        parent_link = joint["parent_link"]
        child_link = joint["child_link"]

        if parent_link not in link_name_set:
            errors.append(
                f"{joint['joint_name']}: unknown parent "
                f"{parent_link}"
            )

        if child_link not in link_name_set:
            errors.append(
                f"{joint['joint_name']}: unknown child "
                f"{child_link}"
            )

        if child_link in child_links:
            errors.append(
                f"{child_link}: more than one parent joint"
            )

        child_links.add(child_link)

    roots = sorted(link_name_set - child_links)

    if roots != [EXPECTED_ROOT_LINK]:
        errors.append(
            "calculated roots are "
            + ", ".join(roots)
            + f"; expected only {EXPECTED_ROOT_LINK}"
        )

    visual_count = 0
    collision_count = 0
    excluded_geometry_count = 0
    mesh_instance_count = 0
    native_primitive_instance_count = 0

    rgba_values: dict[str, list[float]] = {}

    for geometry in geometry_contract["geometries"]:
        roles = geometry["roles"]
        resolved = geometry["urdf_geometry"]

        if roles["emit_visual"]:
            visual_count += 1
            rgba = [
                float(value)
                for value in geometry["material"]["rgba"]
            ]
            rgba_values[material_name(rgba)] = rgba

        if roles["emit_collision"]:
            collision_count += 1

        if roles["excluded_no_urdf_role"]:
            excluded_geometry_count += 1

        if resolved["type"] == "mesh":
            mesh_instance_count += 1

            filename = resolved["filename"]

            if not filename.startswith(
                "package://humanoid_description/"
            ):
                errors.append(
                    f"{geometry['source_geometry_name']}: "
                    "mesh URI is not portable"
                )

            if resolved["scale_xyz"] != [
                1.0,
                1.0,
                1.0,
            ]:
                errors.append(
                    f"{geometry['source_geometry_name']}: "
                    "mesh scale is not 1 1 1"
                )
        elif resolved["type"] in {
            "box",
            "sphere",
            "cylinder",
        }:
            native_primitive_instance_count += 1
        else:
            errors.append(
                f"{geometry['source_geometry_name']}: "
                f"unsupported final type {resolved['type']}"
            )

    if errors:
        print("============================================")
        print(" LAYER 03-02.13 XACRO GENERATION: FAIL")
        print("============================================")

        for error in errors:
            print(f"- {error}")

        raise SystemExit(1)

    root = ET.Element(
        "robot",
        {
            "name": "asimov_v1",
        },
    )

    root.append(
        ET.Comment(
            " Generated from accepted Layer 03-02 model contracts. "
        )
    )
    root.append(
        ET.Comment(
            " TF and kinematic description only. "
            "Do not use the zero effort/velocity values as "
            "production actuator limits. "
        )
    )

    ET.SubElement(
        root,
        f"{{{XACRO_NAMESPACE}}}property",
        {
            "name": "tf_only_effort_limit",
            "value": number(TF_ONLY_EFFORT_LIMIT),
        },
    )

    ET.SubElement(
        root,
        f"{{{XACRO_NAMESPACE}}}property",
        {
            "name": "tf_only_velocity_limit",
            "value": number(TF_ONLY_VELOCITY_LIMIT),
        },
    )

    for name in sorted(rgba_values):
        material = ET.SubElement(
            root,
            "material",
            {
                "name": name,
            },
        )

        ET.SubElement(
            material,
            "color",
            {
                "rgba": vector(rgba_values[name]),
            },
        )

    for link_name in link_names:
        link_element = ET.SubElement(
            root,
            "link",
            {
                "name": link_name,
            },
        )

        inertial_record = inertials_by_link[link_name]
        inertial_element = ET.SubElement(
            link_element,
            "inertial",
        )

        add_origin(
            inertial_element,
            inertial_record["inertial_origin"]["xyz_m"],
            inertial_record["inertial_origin"]["rpy_rad"],
        )

        ET.SubElement(
            inertial_element,
            "mass",
            {
                "value": number(
                    inertial_record["mass_kg"]
                ),
            },
        )

        inertia = inertial_record["inertia_kg_m2"]

        ET.SubElement(
            inertial_element,
            "inertia",
            {
                "ixx": number(inertia["ixx"]),
                "ixy": number(inertia["ixy"]),
                "ixz": number(inertia["ixz"]),
                "iyy": number(inertia["iyy"]),
                "iyz": number(inertia["iyz"]),
                "izz": number(inertia["izz"]),
            },
        )

        for geometry in geometries_by_link.get(
            link_name,
            [],
        ):
            roles = geometry["roles"]

            if roles["emit_visual"]:
                visual_element = ET.SubElement(
                    link_element,
                    "visual",
                    {
                        "name": (
                            "visual_"
                            f"{int(geometry['source_geometry_id']):03d}_"
                            f"{safe_name(geometry['source_geometry_name'])}"
                        ),
                    },
                )

                add_origin(
                    visual_element,
                    geometry["origin"]["xyz_m"],
                    geometry["origin"]["rpy_rad"],
                )

                add_geometry(
                    visual_element,
                    geometry["urdf_geometry"],
                )

                rgba = [
                    float(value)
                    for value in geometry["material"]["rgba"]
                ]

                ET.SubElement(
                    visual_element,
                    "material",
                    {
                        "name": material_name(rgba),
                    },
                )

            if roles["emit_collision"]:
                collision_element = ET.SubElement(
                    link_element,
                    "collision",
                    {
                        "name": (
                            "collision_"
                            f"{int(geometry['source_geometry_id']):03d}_"
                            f"{safe_name(geometry['source_geometry_name'])}"
                        ),
                    },
                )

                add_origin(
                    collision_element,
                    geometry["origin"]["xyz_m"],
                    geometry["origin"]["rpy_rad"],
                )

                add_geometry(
                    collision_element,
                    geometry["urdf_geometry"],
                )

    for joint in joint_records:
        joint_element = ET.SubElement(
            root,
            "joint",
            {
                "name": joint["joint_name"],
                "type": joint["urdf_joint_type"],
            },
        )

        add_origin(
            joint_element,
            joint["origin"]["xyz_m"],
            joint["origin"]["rpy_rad"],
        )

        ET.SubElement(
            joint_element,
            "parent",
            {
                "link": joint["parent_link"],
            },
        )

        ET.SubElement(
            joint_element,
            "child",
            {
                "link": joint["child_link"],
            },
        )

        ET.SubElement(
            joint_element,
            "axis",
            {
                "xyz": vector(joint["axis_xyz"]),
            },
        )

        position_limit = joint["position_limit"]

        limit_attributes = {
            "effort": "${tf_only_effort_limit}",
            "velocity": "${tf_only_velocity_limit}",
        }

        if position_limit["limited"]:
            limit_attributes["lower"] = number(
                position_limit["lower_rad"]
            )
            limit_attributes["upper"] = number(
                position_limit["upper_rad"]
            )

        ET.SubElement(
            joint_element,
            "limit",
            limit_attributes,
        )

    ET.indent(root, space="  ")

    output_xacro_path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )
    output_report_path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    tree = ET.ElementTree(root)
    tree.write(
        output_xacro_path,
        encoding="utf-8",
        xml_declaration=True,
        short_empty_elements=True,
    )

    # Reparse immediately to prove that the generated XML is
    # structurally well formed before reporting success.
    ET.parse(output_xacro_path)

    report = {
        "schema_version": 1,
        "output_xacro": str(output_xacro_path),
        "output_xacro_sha256":
            sha256_file(output_xacro_path),
        "source_contracts": {
            name: {
                "path": str(path),
                "sha256": sha256_file(path),
            }
            for name, path in input_paths.items()
        },
        "summary": {
            "root_link": EXPECTED_ROOT_LINK,
            "link_count": len(link_names),
            "joint_count": len(joint_names),
            "material_count": len(rgba_values),
            "visual_count": visual_count,
            "collision_count": collision_count,
            "mesh_geometry_instance_count":
                mesh_instance_count,
            "native_primitive_instance_count":
                native_primitive_instance_count,
            "excluded_no_role_geometry_count":
                excluded_geometry_count,
        },
        "readiness": {
            "xml_well_formed": True,
            "tf_structure_ready": True,
            "robot_state_publisher_candidate": True,
            "production_control_limit_ready": False,
            "ros2_control_description": False,
        },
        "tf_only_limit_policy": {
            "effort_value": TF_ONLY_EFFORT_LIMIT,
            "velocity_value": TF_ONLY_VELOCITY_LIMIT,
            "meaning": (
                "disabled sentinel values required only to form "
                "a complete TF-oriented URDF"
            ),
        },
        "forbidden_content": {
            "world_link_present": False,
            "floating_base_joint_present": False,
            "toe_links_present": False,
            "toe_joints_present": False,
            "ros2_control_present": False,
            "transmissions_present": False,
        },
        "valid": True,
    }

    output_report_path.write_text(
        json.dumps(report, indent=2) + "\n",
        encoding="utf-8",
    )

    print("============================================")
    print(" LAYER 03-02.13 CANONICAL TF XACRO")
    print("============================================")
    print(f"Root link          : {EXPECTED_ROOT_LINK}")
    print(f"Links              : {len(link_names)}")
    print(f"Joints             : {len(joint_names)}")
    print(f"Materials          : {len(rgba_values)}")
    print(f"Visual elements    : {visual_count}")
    print(f"Collision elements : {collision_count}")
    print(f"Mesh instances     : {mesh_instance_count}")
    print(
        "Native primitives  : "
        f"{native_primitive_instance_count}"
    )
    print()
    print(
        "Control limits      : NOT READY "
        "(zero TF-only sentinels)"
    )
    print(f"Xacro              : {output_xacro_path}")
    print(f"Report             : {output_report_path}")
    print()
    print("PASS: canonical ASIMOV TF Xacro generated")
    print("============================================")


if __name__ == "__main__":
    main()
