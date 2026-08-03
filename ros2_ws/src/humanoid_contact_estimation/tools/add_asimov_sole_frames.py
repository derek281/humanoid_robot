#!/usr/bin/env python3

"""
Add explicit ASIMOV left and right sole frames.

The tool:

1. Reads the expanded ASIMOV URDF.
2. Finds collision meshes attached to each ankle-roll link and fixed
   descendants.
3. Transforms all collision vertices into the ankle-roll frame.
4. Calculates the physical footprint center and lowest collision plane.
5. Adds one massless sole link and one fixed sole joint per foot to the
   source xacro.
6. Updates the contact-estimator YAML to use the new sole links.
7. Writes deterministic JSON evidence.

No runtime nodes, controllers, simulators, or actuators are started.
"""

from __future__ import annotations

import argparse
import json
import math
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable


Vector3 = tuple[float, float, float]
Matrix3 = tuple[
    tuple[float, float, float],
    tuple[float, float, float],
    tuple[float, float, float],
]


@dataclass(frozen=True)
class Transform:
    """Rigid transform from a child coordinate system to its parent."""

    rotation: Matrix3
    translation: Vector3


@dataclass(frozen=True)
class FootGeometry:
    """Calculated sole-frame position in one ankle-roll frame."""

    side: str
    ankle_link: str
    sole_link: str
    sole_joint: str

    minimum: Vector3
    maximum: Vector3
    center: Vector3

    collision_count: int
    vertex_count: int


def identity_rotation() -> Matrix3:
    return (
        (1.0, 0.0, 0.0),
        (0.0, 1.0, 0.0),
        (0.0, 0.0, 1.0),
    )


def matmul(a: Matrix3, b: Matrix3) -> Matrix3:
    return tuple(
        tuple(
            sum(a[row][index] * b[index][column] for index in range(3))
            for column in range(3)
        )
        for row in range(3)
    )  # type: ignore[return-value]


def matvec(matrix: Matrix3, vector: Vector3) -> Vector3:
    return tuple(
        sum(matrix[row][column] * vector[column] for column in range(3))
        for row in range(3)
    )  # type: ignore[return-value]


def add(a: Vector3, b: Vector3) -> Vector3:
    return (
        a[0] + b[0],
        a[1] + b[1],
        a[2] + b[2],
    )


def compose(parent: Transform, child: Transform) -> Transform:
    """
    Compose transforms.

    parent maps frame A to the root.
    child maps frame B to frame A.
    Result maps frame B to the root.
    """

    rotation = matmul(parent.rotation, child.rotation)

    translation = add(
        matvec(parent.rotation, child.translation),
        parent.translation,
    )

    return Transform(rotation, translation)


def apply(transform: Transform, point: Vector3) -> Vector3:
    return add(
        matvec(transform.rotation, point),
        transform.translation,
    )


def parse_vector(
    text: str | None,
    *,
    default: Vector3,
) -> Vector3:
    if text is None:
        return default

    values = tuple(float(item) for item in text.split())

    if len(values) != 3:
        raise ValueError(f"expected three values, received: {text!r}")

    return values  # type: ignore[return-value]


def rotation_from_rpy(rpy: Vector3) -> Matrix3:
    roll, pitch, yaw = rpy

    cr = math.cos(roll)
    sr = math.sin(roll)

    cp = math.cos(pitch)
    sp = math.sin(pitch)

    cy = math.cos(yaw)
    sy = math.sin(yaw)

    rotation_x: Matrix3 = (
        (1.0, 0.0, 0.0),
        (0.0, cr, -sr),
        (0.0, sr, cr),
    )

    rotation_y: Matrix3 = (
        (cp, 0.0, sp),
        (0.0, 1.0, 0.0),
        (-sp, 0.0, cp),
    )

    rotation_z: Matrix3 = (
        (cy, -sy, 0.0),
        (sy, cy, 0.0),
        (0.0, 0.0, 1.0),
    )

    return matmul(
        rotation_z,
        matmul(rotation_y, rotation_x),
    )


def origin_transform(element: ET.Element | None) -> Transform:
    if element is None:
        return Transform(
            identity_rotation(),
            (0.0, 0.0, 0.0),
        )

    xyz = parse_vector(
        element.attrib.get("xyz"),
        default=(0.0, 0.0, 0.0),
    )

    rpy = parse_vector(
        element.attrib.get("rpy"),
        default=(0.0, 0.0, 0.0),
    )

    return Transform(
        rotation_from_rpy(rpy),
        xyz,
    )


def resolve_mesh_path(
    filename: str,
    workspace: Path,
) -> Path:
    package_prefix = "package://humanoid_description/"

    if filename.startswith(package_prefix):
        relative = filename[len(package_prefix):]

        return (
            workspace
            / "src"
            / "humanoid_description"
            / relative
        ).resolve()

    path = Path(filename)

    if path.is_absolute():
        return path

    raise ValueError(
        "unsupported relative mesh path: "
        f"{filename}"
    )


def load_obj_vertices(path: Path) -> list[Vector3]:
    if path.suffix.lower() != ".obj":
        raise ValueError(
            "sole-frame geometry currently requires OBJ collision meshes; "
            f"unsupported file: {path}"
        )

    vertices: list[Vector3] = []

    with path.open("r", encoding="utf-8", errors="strict") as stream:
        for raw_line in stream:
            line = raw_line.strip()

            if not line.startswith("v "):
                continue

            parts = line.split()

            if len(parts) < 4:
                raise ValueError(
                    f"invalid OBJ vertex in {path}: {line!r}"
                )

            vertices.append(
                (
                    float(parts[1]),
                    float(parts[2]),
                    float(parts[3]),
                )
            )

    if not vertices:
        raise ValueError(
            f"OBJ contains no vertices: {path}"
        )

    return vertices


def fixed_descendant_transforms(
    robot: ET.Element,
    root_link: str,
) -> dict[str, Transform]:
    """
    Return transforms from fixed descendant links into root_link.

    Moving descendants are intentionally excluded.
    """

    children: dict[str, list[ET.Element]] = {}

    for joint in robot.findall("joint"):
        parent = joint.find("parent")

        if parent is None:
            continue

        children.setdefault(
            parent.attrib["link"],
            [],
        ).append(joint)

    transforms: dict[str, Transform] = {
        root_link: Transform(
            identity_rotation(),
            (0.0, 0.0, 0.0),
        )
    }

    queue = [root_link]

    while queue:
        parent_link = queue.pop(0)
        parent_transform = transforms[parent_link]

        for joint in children.get(parent_link, []):
            if joint.attrib.get("type") != "fixed":
                continue

            child = joint.find("child")

            if child is None:
                continue

            child_link = child.attrib["link"]

            child_transform = compose(
                parent_transform,
                origin_transform(joint.find("origin")),
            )

            transforms[child_link] = child_transform
            queue.append(child_link)

    return transforms


def collision_vertices_in_ankle_frame(
    robot: ET.Element,
    workspace: Path,
    ankle_link: str,
) -> tuple[list[Vector3], int]:
    link_by_name = {
        link.attrib["name"]: link
        for link in robot.findall("link")
    }

    transforms = fixed_descendant_transforms(
        robot,
        ankle_link,
    )

    all_vertices: list[Vector3] = []
    collision_count = 0

    for link_name, link_transform in transforms.items():
        link = link_by_name.get(link_name)

        if link is None:
            raise ValueError(
                f"link referenced by fixed joint is missing: {link_name}"
            )

        for collision in link.findall("collision"):
            geometry = collision.find("geometry")

            if geometry is None:
                continue

            mesh = geometry.find("mesh")

            if mesh is None:
                raise ValueError(
                    "non-mesh collision geometry is not yet supported for "
                    f"{link_name}"
                )

            filename = mesh.attrib.get("filename")

            if not filename:
                raise ValueError(
                    f"collision mesh filename missing on {link_name}"
                )

            mesh_path = resolve_mesh_path(
                filename,
                workspace,
            )

            if not mesh_path.is_file():
                raise FileNotFoundError(
                    f"collision mesh does not exist: {mesh_path}"
                )

            scale = parse_vector(
                mesh.attrib.get("scale"),
                default=(1.0, 1.0, 1.0),
            )

            collision_transform = compose(
                link_transform,
                origin_transform(collision.find("origin")),
            )

            mesh_vertices = load_obj_vertices(mesh_path)

            for vertex in mesh_vertices:
                scaled = (
                    vertex[0] * scale[0],
                    vertex[1] * scale[1],
                    vertex[2] * scale[2],
                )

                all_vertices.append(
                    apply(collision_transform, scaled)
                )

            collision_count += 1

    if not all_vertices:
        raise ValueError(
            f"no collision vertices found for {ankle_link}"
        )

    return all_vertices, collision_count


def calculate_foot_geometry(
    robot: ET.Element,
    workspace: Path,
    side: str,
) -> FootGeometry:
    ankle_link = f"{side}_ankle_roll_link"
    sole_link = f"{side}_sole_link"
    sole_joint = f"{side}_sole_joint"

    vertices, collision_count = collision_vertices_in_ankle_frame(
        robot,
        workspace,
        ankle_link,
    )

    minimum = tuple(
        min(vertex[axis] for vertex in vertices)
        for axis in range(3)
    )

    maximum = tuple(
        max(vertex[axis] for vertex in vertices)
        for axis in range(3)
    )

    # X and Y use the collision-footprint center.
    # Z uses the lowest collision point, representing the sole plane.
    center: Vector3 = (
        0.5 * (minimum[0] + maximum[0]),
        0.5 * (minimum[1] + maximum[1]),
        minimum[2],
    )

    values = (*minimum, *maximum, *center)

    if not all(math.isfinite(value) for value in values):
        raise ValueError(
            f"nonfinite {side} foot geometry"
        )

    return FootGeometry(
        side=side,
        ankle_link=ankle_link,
        sole_link=sole_link,
        sole_joint=sole_joint,
        minimum=minimum,  # type: ignore[arg-type]
        maximum=maximum,  # type: ignore[arg-type]
        center=center,
        collision_count=collision_count,
        vertex_count=len(vertices),
    )


def format_number(value: float) -> str:
    if abs(value) < 5.0e-13:
        value = 0.0

    return f"{value:.12g}"


def sole_xacro_block(geometry: FootGeometry) -> str:
    x, y, z = geometry.center

    return f"""
  <!-- Layer 03-04 explicit {geometry.side} sole contact frame. -->
  <link name="{geometry.sole_link}"/>

  <joint name="{geometry.sole_joint}" type="fixed">
    <origin
      xyz="{format_number(x)} {format_number(y)} {format_number(z)}"
      rpy="0 0 0"/>
    <parent link="{geometry.ankle_link}"/>
    <child link="{geometry.sole_link}"/>
  </joint>
"""


def patch_xacro(
    xacro_path: Path,
    left: FootGeometry,
    right: FootGeometry,
) -> None:
    text = xacro_path.read_text(encoding="utf-8")

    required_names = [
        left.sole_link,
        left.sole_joint,
        right.sole_link,
        right.sole_joint,
    ]

    present = [
        name in text
        for name in required_names
    ]

    if all(present):
        print(
            "PASS: source xacro already contains both sole frames"
        )
        return

    if any(present):
        raise ValueError(
            "source xacro contains only part of the required sole-frame "
            "definition; manual review is required"
        )

    closing_marker = "</robot>"

    if text.count(closing_marker) != 1:
        raise ValueError(
            "source xacro must contain exactly one </robot> marker"
        )

    block = (
        sole_xacro_block(left)
        + sole_xacro_block(right)
        + "\n"
    )

    patched = text.replace(
        closing_marker,
        block + closing_marker,
        1,
    )

    xacro_path.write_text(
        patched,
        encoding="utf-8",
    )

    print(
        f"PASS: added sole frames to {xacro_path}"
    )


def patch_contact_config(config_path: Path) -> None:
    text = config_path.read_text(encoding="utf-8")

    replacements = {
        "    left_sole_link: left_ankle_roll_link":
            "    left_sole_link: left_sole_link",
        "    right_sole_link: right_ankle_roll_link":
            "    right_sole_link: right_sole_link",
    }

    for old, new in replacements.items():
        if new in text:
            continue

        if old not in text:
            raise ValueError(
                f"expected configuration line not found: {old}"
            )

        text = text.replace(old, new, 1)

    config_path.write_text(
        text,
        encoding="utf-8",
    )

    print(
        f"PASS: updated sole-link configuration in {config_path}"
    )


def regenerate_urdf(
    xacro_path: Path,
    output_path: Path,
) -> None:
    result = subprocess.run(
        [
            "xacro",
            str(xacro_path),
        ],
        text=True,
        capture_output=True,
        check=False,
    )

    if result.returncode != 0:
        if result.stdout:
            print(result.stdout, end="")

        if result.stderr:
            print(result.stderr, end="", file=sys.stderr)

        raise RuntimeError(
            f"xacro failed with exit code {result.returncode}"
        )

    if not result.stdout.strip():
        raise RuntimeError(
            "xacro produced an empty URDF"
        )

    output_path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    temporary_path = output_path.with_suffix(
        output_path.suffix + ".tmp"
    )

    temporary_path.write_text(
        result.stdout,
        encoding="utf-8",
    )

    ET.parse(temporary_path)

    temporary_path.replace(output_path)

    print(
        f"PASS: regenerated {output_path}"
    )


def validate_urdf(
    urdf_path: Path,
    left: FootGeometry,
    right: FootGeometry,
) -> dict[str, object]:
    robot = ET.parse(urdf_path).getroot()

    links = {
        link.attrib["name"]
        for link in robot.findall("link")
    }

    joints = {
        joint.attrib["name"]: joint
        for joint in robot.findall("joint")
    }

    for geometry in (left, right):
        if geometry.sole_link not in links:
            raise ValueError(
                f"generated URDF missing {geometry.sole_link}"
            )

        joint = joints.get(geometry.sole_joint)

        if joint is None:
            raise ValueError(
                f"generated URDF missing {geometry.sole_joint}"
            )

        if joint.attrib.get("type") != "fixed":
            raise ValueError(
                f"{geometry.sole_joint} is not fixed"
            )

        parent = joint.find("parent")
        child = joint.find("child")
        origin = joint.find("origin")

        if parent is None or child is None or origin is None:
            raise ValueError(
                f"incomplete fixed joint: {geometry.sole_joint}"
            )

        if parent.attrib.get("link") != geometry.ankle_link:
            raise ValueError(
                f"incorrect parent for {geometry.sole_joint}"
            )

        if child.attrib.get("link") != geometry.sole_link:
            raise ValueError(
                f"incorrect child for {geometry.sole_joint}"
            )

        actual_xyz = parse_vector(
            origin.attrib.get("xyz"),
            default=(math.nan, math.nan, math.nan),
        )

        for actual, expected in zip(
            actual_xyz,
            geometry.center,
        ):
            if abs(actual - expected) > 1.0e-9:
                raise ValueError(
                    f"incorrect origin for {geometry.sole_joint}: "
                    f"{actual_xyz} != {geometry.center}"
                )

    movable_joint_count = sum(
        joint.attrib.get("type")
        not in {"fixed", "floating"}
        for joint in robot.findall("joint")
    )

    if movable_joint_count != 25:
        raise ValueError(
            "sole-frame patch changed the actuated-joint count: "
            f"{movable_joint_count}"
        )

    return {
        "robot": robot.attrib.get("name", ""),
        "link_count": len(robot.findall("link")),
        "joint_count": len(robot.findall("joint")),
        "movable_joint_count": movable_joint_count,
    }


def validate_symmetry(
    left: FootGeometry,
    right: FootGeometry,
) -> dict[str, float]:
    x_difference = abs(
        left.center[0] - right.center[0]
    )

    z_difference = abs(
        left.center[2] - right.center[2]
    )

    mirrored_y_difference = abs(
        left.center[1] + right.center[1]
    )

    # These limits detect incorrect mesh grouping or asymmetric model data.
    if x_difference > 0.003:
        raise ValueError(
            "left/right sole-frame x centers differ by "
            f"{x_difference:.6f} m"
        )

    if z_difference > 0.003:
        raise ValueError(
            "left/right sole heights differ by "
            f"{z_difference:.6f} m"
        )

    if mirrored_y_difference > 0.003:
        raise ValueError(
            "left/right mirrored sole y centers differ by "
            f"{mirrored_y_difference:.6f} m"
        )

    return {
        "x_difference_m": x_difference,
        "z_difference_m": z_difference,
        "mirrored_y_difference_m": mirrored_y_difference,
    }


def geometry_to_dict(
    geometry: FootGeometry,
) -> dict[str, object]:
    return {
        "side": geometry.side,
        "ankle_link": geometry.ankle_link,
        "sole_link": geometry.sole_link,
        "sole_joint": geometry.sole_joint,
        "minimum_m": list(geometry.minimum),
        "maximum_m": list(geometry.maximum),
        "sole_origin_in_ankle_frame_m": list(geometry.center),
        "collision_count": geometry.collision_count,
        "vertex_count": geometry.vertex_count,
    }


def parse_arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Add explicit ASIMOV sole frames"
    )

    parser.add_argument(
        "--workspace",
        type=Path,
        required=True,
    )

    parser.add_argument(
        "--evidence",
        type=Path,
        required=True,
    )

    return parser.parse_args()


def main() -> int:
    arguments = parse_arguments()

    workspace = arguments.workspace.resolve()

    source_xacro = (
        workspace
        / "src"
        / "humanoid_description"
        / "urdf"
        / "asimov"
        / "asimov.urdf.xacro"
    )

    generated_urdf = (
        workspace
        / "generated"
        / "asimov_contact.urdf"
    )

    contact_config = (
        workspace
        / "src"
        / "humanoid_contact_estimation"
        / "config"
        / "contact_state_builder.yaml"
    )

    for path in (
        source_xacro,
        generated_urdf,
        contact_config,
    ):
        if not path.is_file():
            print(
                f"FAIL: required file missing: {path}",
                file=sys.stderr,
            )
            return 1

    stamp = __import__("datetime").datetime.now().strftime(
        "%Y%m%d_%H%M%S"
    )

    for path in (
        source_xacro,
        generated_urdf,
        contact_config,
    ):
        backup = path.with_name(
            f"{path.name}.before_sole_frames_{stamp}"
        )

        shutil.copy2(path, backup)

        print(f"BACKUP: {backup}")

    original_robot = ET.parse(
        generated_urdf
    ).getroot()

    try:
        left = calculate_foot_geometry(
            original_robot,
            workspace,
            "left",
        )

        right = calculate_foot_geometry(
            original_robot,
            workspace,
            "right",
        )

        symmetry = validate_symmetry(
            left,
            right,
        )

        patch_xacro(
            source_xacro,
            left,
            right,
        )

        patch_contact_config(
            contact_config,
        )

        regenerate_urdf(
            source_xacro,
            generated_urdf,
        )

        urdf_summary = validate_urdf(
            generated_urdf,
            left,
            right,
        )

    except Exception as exc:
        print(
            f"FAIL: {type(exc).__name__}: {exc}",
            file=sys.stderr,
        )
        return 1

    evidence = {
        "left": geometry_to_dict(left),
        "right": geometry_to_dict(right),
        "symmetry": symmetry,
        "urdf": urdf_summary,
        "contact_config": {
            "left_sole_link": "left_sole_link",
            "right_sole_link": "right_sole_link",
            "bootstrap_reference_enabled": False,
        },
    }

    arguments.evidence.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    arguments.evidence.write_text(
        json.dumps(
            evidence,
            indent=2,
            sort_keys=True,
        )
        + "\n",
        encoding="utf-8",
    )

    print(
        "LEFT_SOLE_ORIGIN_M="
        + " ".join(format_number(value) for value in left.center)
    )

    print(
        "RIGHT_SOLE_ORIGIN_M="
        + " ".join(format_number(value) for value in right.center)
    )

    print(
        "PASS: left/right sole geometry is symmetric"
    )

    print(
        "PASS: generated URDF retains 25 movable joints"
    )

    print(
        "REPAIR 03-04.29-R6 SOLE FRAME GATE: PASS"
    )

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
