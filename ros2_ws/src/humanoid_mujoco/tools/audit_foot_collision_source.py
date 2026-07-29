#!/usr/bin/env python3

"""
Locate the source XML definitions of the ASIMOV v1 foot collision geoms.

Purpose
-------
The compiled MuJoCo model shows that:

- toe collision geoms contact and penetrate the floor;
- existing rear-foot collision geoms are collision-enabled;
- the rear-foot collision geoms are slightly above the floor;
- the potential rear-foot envelope contains the COM projection.

Before changing the model, this tool identifies:

- the XML file containing each named geom;
- its parent body and ancestor hierarchy;
- whether it uses pos or fromto;
- all declared source attributes;
- its compiled lowest world-z coordinate;
- the world-z and parent-local translation needed to align it with the
  median toe support plane;
- the source body containing the floating free joint.

Safety
------
This tool is read-only.

It does not:

- modify any XML file;
- publish ROS commands;
- activate ros2_control;
- use F/T feedback;
- change qpos0;
- apply the suggested translations.
"""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
from pathlib import Path
from statistics import median
from typing import Dict, Iterable, List, Optional, Tuple
import xml.etree.ElementTree as ET

import mujoco
import numpy as np


MODEL_PATH = Path(
    "/home/member1/robot_project/humanoid_robot/ros2_ws/src/"
    "humanoid_mujoco/models/asimo/xmls/asimov_integration.xml"
).resolve()

TARGET_GEOM_NAMES = (
    "left_foot1_collision",
    "left_foot2_collision",
    "left_foot3_collision",
    "left_foot4_collision",
    "left_foot6_collision",
    "left_toe1_collision",
    "left_toe2_collision",
    "left_toe3_collision",
    "left_toe4_collision",
    "left_toe5_collision",
    "right_foot1_collision",
    "right_foot2_collision",
    "right_foot3_collision",
    "right_foot4_collision",
    "right_foot5_collision",
    "right_toe1_collision",
    "right_toe2_collision",
    "right_toe3_collision",
    "right_toe4_collision",
    "right_toe5_collision",
)


@dataclass
class SourceDefinition:
    """One named XML element and its source location."""

    file_path: Path
    element: ET.Element
    parent_map: Dict[ET.Element, ET.Element]
    body_name: str
    hierarchy: str


def sha256_file(
    path: Path,
) -> str:
    """Return the SHA-256 hash of one file."""

    digest = hashlib.sha256()

    with path.open(
        "rb"
    ) as file_handle:
        while True:
            block = file_handle.read(
                1024 * 1024
            )

            if not block:
                break

            digest.update(
                block
            )

    return digest.hexdigest()


def parse_vector(
    text: Optional[str],
) -> Optional[np.ndarray]:
    """Convert one space-separated XML vector to NumPy."""

    if text is None:
        return None

    values = [
        float(value)
        for value in text.split()
    ]

    return np.asarray(
        values,
        dtype=float,
    )


def format_vector(
    values: Iterable[float],
    scale: float = 1.0,
    precision: int = 9,
) -> str:
    """Format a numeric vector."""

    return " ".join(
        f"{float(value) * scale:+.{precision}f}"
        for value in values
    )


def resolve_include(
    including_file: Path,
    include_name: str,
) -> Path:
    """Resolve one MuJoCo include path relative to its source file."""

    include_path = Path(
        include_name
    )

    if not include_path.is_absolute():
        include_path = (
            including_file.parent
            / include_path
        )

    return include_path.resolve()


def collect_xml_files(
    initial_file: Path,
) -> List[Path]:
    """Recursively collect the canonical MJCF and all XML includes."""

    discovered: List[Path] = []
    visited: set[Path] = set()

    def visit(
        current_file: Path,
    ) -> None:
        current_file = current_file.resolve()

        if current_file in visited:
            return

        if not current_file.is_file():
            raise RuntimeError(
                f"Included XML file is missing: {current_file}"
            )

        visited.add(
            current_file
        )

        discovered.append(
            current_file
        )

        root = ET.parse(
            current_file
        ).getroot()

        for include_element in root.iter(
            "include"
        ):
            include_name = include_element.get(
                "file"
            )

            if not include_name:
                raise RuntimeError(
                    "An include element has no file attribute in "
                    f"{current_file}"
                )

            visit(
                resolve_include(
                    current_file,
                    include_name,
                )
            )

    visit(
        initial_file
    )

    return discovered


def element_hierarchy(
    element: ET.Element,
    parent_map: Dict[ET.Element, ET.Element],
) -> Tuple[str, str]:
    """Return the nearest body name and full named ancestor hierarchy."""

    current: Optional[ET.Element] = element

    components: List[str] = []
    nearest_body_name = "<no-parent-body>"

    while current is not None:
        element_name = current.get(
            "name"
        )

        if element_name:
            components.append(
                f"{current.tag}[{element_name}]"
            )

        else:
            components.append(
                current.tag
            )

        if (
            current.tag == "body"
            and nearest_body_name
            == "<no-parent-body>"
        ):
            nearest_body_name = current.get(
                "name",
                "<unnamed-body>",
            )

        current = parent_map.get(
            current
        )

    components.reverse()

    return (
        nearest_body_name,
        " / ".join(
            components
        ),
    )


def find_source_definitions(
    xml_files: List[Path],
) -> Dict[str, List[SourceDefinition]]:
    """Find every target geom definition across all included XML files."""

    definitions: Dict[
        str,
        List[SourceDefinition],
    ] = {
        geom_name: []
        for geom_name in TARGET_GEOM_NAMES
    }

    for xml_file in xml_files:
        root = ET.parse(
            xml_file
        ).getroot()

        parent_map = {
            child: parent
            for parent in root.iter()
            for child in parent
        }

        for geom_element in root.iter(
            "geom"
        ):
            geom_name = geom_element.get(
                "name"
            )

            if geom_name not in definitions:
                continue

            body_name, hierarchy = element_hierarchy(
                geom_element,
                parent_map,
            )

            definitions[
                geom_name
            ].append(
                SourceDefinition(
                    file_path=xml_file,
                    element=geom_element,
                    parent_map=parent_map,
                    body_name=body_name,
                    hierarchy=hierarchy,
                )
            )

    return definitions


def geom_lowest_world_z(
    model: mujoco.MjModel,
    data: mujoco.MjData,
    geom_id: int,
) -> Tuple[float, str]:
    """
    Return the lowest world-z point of a compiled geom.

    Capsule and sphere calculations are exact. Box and ellipsoid calculations
    use their exact oriented support extents. Cylinder support is calculated
    from its axial and radial components. Unsupported and mesh geoms use the
    compiled bounding radius conservatively.
    """

    geom_type = int(
        model.geom_type[
            geom_id
        ]
    )

    center = np.asarray(
        data.geom_xpos[
            geom_id
        ],
        dtype=float,
    )

    rotation = np.asarray(
        data.geom_xmat[
            geom_id
        ],
        dtype=float,
    ).reshape(
        3,
        3,
    )

    size = np.asarray(
        model.geom_size[
            geom_id
        ],
        dtype=float,
    )

    if geom_type == int(
        mujoco.mjtGeom.mjGEOM_SPHERE
    ):
        return (
            float(
                center[2]
                - size[0]
            ),
            "exact-sphere",
        )

    if geom_type == int(
        mujoco.mjtGeom.mjGEOM_CAPSULE
    ):
        axis = rotation[
            :,
            2
        ]

        return (
            float(
                center[2]
                - abs(
                    axis[2]
                )
                * size[1]
                - size[0]
            ),
            "exact-capsule",
        )

    if geom_type == int(
        mujoco.mjtGeom.mjGEOM_CYLINDER
    ):
        axis = rotation[
            :,
            2
        ]

        axial_extent = (
            abs(
                axis[2]
            )
            * size[1]
        )

        radial_extent = (
            size[0]
            * np.sqrt(
                max(
                    0.0,
                    1.0
                    - axis[2] ** 2,
                )
            )
        )

        return (
            float(
                center[2]
                - axial_extent
                - radial_extent
            ),
            "exact-cylinder",
        )

    if geom_type in (
        int(
            mujoco.mjtGeom.mjGEOM_BOX
        ),
        int(
            mujoco.mjtGeom.mjGEOM_ELLIPSOID
        ),
    ):
        world_z_extent = float(
            np.sum(
                np.abs(
                    rotation[
                        2,
                        :,
                    ]
                )
                * size[
                    0:3
                ]
            )
        )

        return (
            float(
                center[2]
                - world_z_extent
            ),
            "exact-oriented-extent",
        )

    bounding_radius = float(
        model.geom_rbound[
            geom_id
        ]
    )

    return (
        float(
            center[2]
            - bounding_radius
        ),
        "conservative-bounding-radius",
    )


def body_local_translation(
    model: mujoco.MjModel,
    data: mujoco.MjData,
    geom_id: int,
    world_z_translation: float,
) -> np.ndarray:
    """Convert a world-z geom translation to its parent-body coordinates."""

    body_id = int(
        model.geom_bodyid[
            geom_id
        ]
    )

    body_rotation = np.asarray(
        data.xmat[
            body_id
        ],
        dtype=float,
    ).reshape(
        3,
        3,
    )

    world_translation = np.asarray(
        [
            0.0,
            0.0,
            float(
                world_z_translation
            ),
        ],
        dtype=float,
    )

    return (
        body_rotation.T
        @ world_translation
    )


def find_free_joint_sources(
    xml_files: List[Path],
) -> List[
    Tuple[
        Path,
        str,
        Dict[str, str],
        Dict[str, str],
        str,
    ]
]:
    """Find bodies containing a freejoint or joint type='free'."""

    results = []

    for xml_file in xml_files:
        root = ET.parse(
            xml_file
        ).getroot()

        parent_map = {
            child: parent
            for parent in root.iter()
            for child in parent
        }

        for freejoint in root.iter(
            "freejoint"
        ):
            body_name, hierarchy = element_hierarchy(
                freejoint,
                parent_map,
            )

            body = parent_map.get(
                freejoint
            )

            body_attributes = (
                dict(
                    body.attrib
                )
                if body is not None
                else {}
            )

            results.append(
                (
                    xml_file,
                    body_name,
                    body_attributes,
                    dict(
                        freejoint.attrib
                    ),
                    hierarchy,
                )
            )

        for joint in root.iter(
            "joint"
        ):
            if joint.get(
                "type"
            ) != "free":
                continue

            body_name, hierarchy = element_hierarchy(
                joint,
                parent_map,
            )

            body = parent_map.get(
                joint
            )

            body_attributes = (
                dict(
                    body.attrib
                )
                if body is not None
                else {}
            )

            results.append(
                (
                    xml_file,
                    body_name,
                    body_attributes,
                    dict(
                        joint.attrib
                    ),
                    hierarchy,
                )
            )

    return results


if not MODEL_PATH.is_file():
    raise RuntimeError(
        f"Canonical model is missing: {MODEL_PATH}"
    )

xml_files = collect_xml_files(
    MODEL_PATH
)

definitions = find_source_definitions(
    xml_files
)

print(
    "Section 05-06.19 foot-collision source audit"
)

print("=" * 112)

print(
    f"Canonical model: "
    f"{MODEL_PATH}"
)

print(
    f"XML files traversed: "
    f"{len(xml_files)}"
)

print()
print("Traversed XML files")
print("-" * 112)

for xml_file in xml_files:
    print(
        f"{xml_file}"
    )

    print(
        f"  sha256: "
        f"{sha256_file(xml_file)}"
    )

missing_definitions = [
    geom_name
    for geom_name, matches
    in definitions.items()
    if len(matches) == 0
]

duplicate_definitions = {
    geom_name: matches
    for geom_name, matches
    in definitions.items()
    if len(matches) > 1
}

if missing_definitions:
    print()
    print(
        "STOP: Source definitions are missing for:"
    )

    for geom_name in missing_definitions:
        print(
            f"  {geom_name}"
        )

if duplicate_definitions:
    print()
    print(
        "STOP: Duplicate source definitions were found:"
    )

    for geom_name, matches in duplicate_definitions.items():
        print(
            f"  {geom_name}: "
            f"{len(matches)} definitions"
        )

if (
    missing_definitions
    or duplicate_definitions
):
    raise RuntimeError(
        "The named collision-source mapping is not unique"
    )

model = mujoco.MjModel.from_xml_path(
    str(
        MODEL_PATH
    )
)

data = mujoco.MjData(
    model
)

mujoco.mj_resetData(
    model,
    data,
)

data.qpos[:] = model.qpos0
data.qvel[:] = 0.0
data.ctrl[:] = 0.0

mujoco.mj_forward(
    model,
    data,
)

compiled_lowest_z: Dict[
    str,
    float,
] = {}

calculation_method: Dict[
    str,
    str,
] = {}

for geom_name in TARGET_GEOM_NAMES:
    geom_id = mujoco.mj_name2id(
        model,
        mujoco.mjtObj.mjOBJ_GEOM,
        geom_name,
    )

    if geom_id < 0:
        raise RuntimeError(
            f"Compiled geom is missing: {geom_name}"
        )

    lowest_z, method = geom_lowest_world_z(
        model,
        data,
        geom_id,
    )

    compiled_lowest_z[
        geom_name
    ] = lowest_z

    calculation_method[
        geom_name
    ] = method

toe_lowest_values = [
    compiled_lowest_z[
        geom_name
    ]
    for geom_name in TARGET_GEOM_NAMES
    if "_toe" in geom_name
]

toe_support_plane_z = float(
    median(
        toe_lowest_values
    )
)

print()
print(
    "Median compiled toe support plane: "
    f"{toe_support_plane_z:+.9f} m"
)

print(
    "Median toe support plane relative to floor: "
    f"{toe_support_plane_z * 1000.0:+.6f} mm"
)

print()
print("Exact source definitions and compiled alignment")
print("=" * 132)

for geom_name in TARGET_GEOM_NAMES:
    source_definition = definitions[
        geom_name
    ][
        0
    ]

    geom_id = mujoco.mj_name2id(
        model,
        mujoco.mjtObj.mjOBJ_GEOM,
        geom_name,
    )

    lowest_z = compiled_lowest_z[
        geom_name
    ]

    required_world_z_translation = (
        toe_support_plane_z
        - lowest_z
    )

    local_translation = body_local_translation(
        model,
        data,
        geom_id,
        required_world_z_translation,
    )

    source_attributes = dict(
        source_definition.element.attrib
    )

    print()
    print("-" * 132)

    print(
        f"Geom:                  "
        f"{geom_name}"
    )

    print(
        f"Source file:           "
        f"{source_definition.file_path}"
    )

    print(
        f"Parent body:           "
        f"{source_definition.body_name}"
    )

    print(
        f"Hierarchy:             "
        f"{source_definition.hierarchy}"
    )

    print(
        f"Compiled geom ID:      "
        f"{geom_id}"
    )

    print(
        f"Compiled body ID:      "
        f"{int(model.geom_bodyid[geom_id])}"
    )

    print(
        f"Lowest world z:        "
        f"{lowest_z:+.9f} m "
        f"({lowest_z * 1000.0:+.6f} mm)"
    )

    print(
        f"Extent calculation:    "
        f"{calculation_method[geom_name]}"
    )

    print(
        f"Required world-z move: "
        f"{required_world_z_translation:+.9f} m "
        f"({required_world_z_translation * 1000.0:+.6f} mm)"
    )

    print(
        "Required body-local translation xyz: "
        f"{format_vector(local_translation)} m"
    )

    if "fromto" in source_attributes:
        fromto = parse_vector(
            source_attributes[
                "fromto"
            ]
        )

        if (
            fromto is None
            or fromto.shape != (
                6,
            )
        ):
            raise RuntimeError(
                f"Invalid fromto for {geom_name}"
            )

        translated_fromto = fromto.copy()

        translated_fromto[
            0:3
        ] += local_translation

        translated_fromto[
            3:6
        ] += local_translation

        print(
            "Source representation:  fromto"
        )

        print(
            "Original fromto:        "
            f"{format_vector(fromto)}"
        )

        print(
            "Candidate fromto:       "
            f"{format_vector(translated_fromto)}"
        )

    elif "pos" in source_attributes:
        position = parse_vector(
            source_attributes[
                "pos"
            ]
        )

        if (
            position is None
            or position.shape != (
                3,
            )
        ):
            raise RuntimeError(
                f"Invalid pos for {geom_name}"
            )

        translated_position = (
            position
            + local_translation
        )

        print(
            "Source representation:  pos"
        )

        print(
            "Original pos:           "
            f"{format_vector(position)}"
        )

        print(
            "Candidate pos:          "
            f"{format_vector(translated_position)}"
        )

    else:
        print(
            "Source representation:  inherited/default or no explicit pos"
        )

        print(
            "NOTICE: This geom cannot be translated safely until "
            "its inherited transform is resolved."
        )

    print(
        "Declared attributes:"
    )

    for attribute_name in sorted(
        source_attributes
    ):
        print(
            f"  {attribute_name}: "
            f"{source_attributes[attribute_name]}"
        )

print()
print("Floating free-joint source")
print("=" * 112)

free_joint_sources = find_free_joint_sources(
    xml_files
)

if not free_joint_sources:
    print(
        "STOP: No free-joint source definition was found"
    )

else:
    for (
        xml_file,
        body_name,
        body_attributes,
        joint_attributes,
        hierarchy,
    ) in free_joint_sources:
        print(
            f"Source file:       {xml_file}"
        )

        print(
            f"Free body:         {body_name}"
        )

        print(
            f"Hierarchy:         {hierarchy}"
        )

        print(
            f"Body attributes:   {body_attributes}"
        )

        print(
            f"Joint attributes:  {joint_attributes}"
        )

        print()

print("Compiled root configuration")
print("-" * 112)

print(
    "qpos0 root xyz:       "
    f"{format_vector(model.qpos0[0:3])} m"
)

print(
    "qpos0 root quaternion "
    "[w x y z]: "
    f"{format_vector(model.qpos0[3:7])}"
)

print()
print(
    "PASS: Every target foot and toe collision geom has one "
    "unique source definition"
)

print(
    "PASS: Candidate alignment translations were calculated "
    "without modifying the model"
)

print(
    "NOTICE: Do not apply these candidate values until the "
    "source representation and parent-body frames are reviewed"
)
