"""Canonical URDF loading and graph validation for ASIMOV v1."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from math import isfinite, sqrt
from pathlib import Path
from typing import Dict, Mapping, Optional, Tuple
from xml.etree import ElementTree as ET

from ament_index_python.packages import (
    PackageNotFoundError,
    get_package_share_directory,
)
import xacro


SUPPORTED_JOINT_TYPES = {
    "fixed",
    "revolute",
    "continuous",
    "prismatic",
    "floating",
    "planar",
}


@dataclass(frozen=True)
class RobotModelContract:
    """Immutable validated kinematic-model contract."""

    package_name: str
    xacro_relative_path: str
    source_path: str

    robot_name: str
    root_link: str

    link_names: Tuple[str, ...]
    joint_names: Tuple[str, ...]
    movable_joint_names: Tuple[str, ...]

    joint_type_by_name: Mapping[str, str]
    parent_link_by_joint: Mapping[str, str]
    child_link_by_joint: Mapping[str, str]

    joint_origin_xyz_by_name: Mapping[
        str,
        Tuple[float, float, float],
    ]

    joint_origin_rpy_by_name: Mapping[
        str,
        Tuple[float, float, float],
    ]

    joint_axis_xyz_by_name: Mapping[
        str,
        Tuple[float, float, float],
    ]

    movable_joint_index_by_name: Mapping[str, int]

    left_foot_joint_path: Tuple[str, ...]
    right_foot_joint_path: Tuple[str, ...]

    def state_joint_indices(
        self,
        state_joint_names: Tuple[str, ...],
    ) -> Tuple[int, ...]:
        """Map state-joint order into canonical model-joint order."""

        if len(state_joint_names) != len(
            set(state_joint_names)
        ):
            raise ValueError(
                "HumanoidState joint names contain duplicates."
            )

        unknown = [
            name
            for name in state_joint_names
            if name not in self.joint_type_by_name
        ]

        if unknown:
            raise ValueError(
                "HumanoidState contains joints absent from "
                "the robot model: "
                + ", ".join(unknown)
            )

        fixed = [
            name
            for name in state_joint_names
            if self.joint_type_by_name[name] == "fixed"
        ]

        if fixed:
            raise ValueError(
                "HumanoidState contains fixed URDF joints: "
                + ", ".join(fixed)
            )

        non_movable = [
            name
            for name in state_joint_names
            if name not in self.movable_joint_index_by_name
        ]

        if non_movable:
            raise ValueError(
                "HumanoidState contains non-movable model joints: "
                + ", ".join(non_movable)
            )

        return tuple(
            self.movable_joint_index_by_name[name]
            for name in state_joint_names
        )


def _local_name(tag: str) -> str:
    """Remove an optional XML namespace from a tag."""

    return tag.rsplit("}", 1)[-1]


def _optional_child(
    element: ET.Element,
    tag_name: str,
    context: str,
) -> Optional[ET.Element]:
    """Return one optional child while rejecting duplicates."""

    matches = [
        child
        for child in element
        if _local_name(child.tag) == tag_name
    ]

    if len(matches) > 1:
        raise ValueError(
            f"{context} contains more than one "
            f"<{tag_name}> element."
        )

    if not matches:
        return None

    return matches[0]


def _parse_vector3(
    raw_value: Optional[str],
    *,
    default: Tuple[float, float, float],
    context: str,
) -> Tuple[float, float, float]:
    """Parse one finite three-component URDF vector."""

    if raw_value is None:
        return default

    components = raw_value.split()

    if len(components) != 3:
        raise ValueError(
            f"{context} must contain exactly three values."
        )

    try:
        values = tuple(
            float(component)
            for component in components
        )

    except ValueError as exception:
        raise ValueError(
            f"{context} contains a non-numeric value."
        ) from exception

    if not all(
        isfinite(value)
        for value in values
    ):
        raise ValueError(
            f"{context} contains a non-finite value."
        )

    return values


def _normalized_joint_axis(
    joint: ET.Element,
    *,
    joint_name: str,
    joint_type: str,
) -> Tuple[float, float, float]:
    """Parse and normalize one movable-joint axis."""

    if joint_type in {
        "fixed",
        "floating",
    }:
        return (
            0.0,
            0.0,
            0.0,
        )

    default_axis = (
        (0.0, 0.0, 1.0)
        if joint_type == "planar"
        else (1.0, 0.0, 0.0)
    )

    axis_element = _optional_child(
        joint,
        "axis",
        f"joint {joint_name!r}",
    )

    raw_axis = (
        axis_element.attrib.get("xyz")
        if axis_element is not None
        else None
    )

    axis = _parse_vector3(
        raw_axis,
        default=default_axis,
        context=f"joint {joint_name!r} axis",
    )

    norm = sqrt(
        axis[0] * axis[0]
        + axis[1] * axis[1]
        + axis[2] * axis[2]
    )

    if (
        not isfinite(norm)
        or norm <= 1.0e-12
    ):
        raise ValueError(
            f"Joint {joint_name!r} has a zero or "
            "invalid motion axis."
        )

    return (
        axis[0] / norm,
        axis[1] / norm,
        axis[2] / norm,
    )


def _required_child_link(
    joint: ET.Element,
    tag_name: str,
    joint_name: str,
) -> str:
    """Read one required parent or child link declaration."""

    matches = [
        element
        for element in joint
        if _local_name(element.tag) == tag_name
    ]

    if len(matches) != 1:
        raise ValueError(
            f"Joint {joint_name!r} must contain exactly one "
            f"<{tag_name}> element."
        )

    link_name = matches[0].attrib.get(
        "link",
        "",
    ).strip()

    if not link_name:
        raise ValueError(
            f"Joint {joint_name!r} has an empty "
            f"{tag_name} link."
        )

    return link_name


def _find_joint_path(
    *,
    start_link: str,
    target_link: str,
    children_by_parent: Mapping[
        str,
        Tuple[Tuple[str, str], ...],
    ],
) -> Optional[Tuple[str, ...]]:
    """Find the directed joint path from one link to another."""

    pending = [
        (
            start_link,
            tuple(),
        )
    ]

    visited = set()

    while pending:
        current_link, current_path = pending.pop()

        if current_link == target_link:
            return current_path

        if current_link in visited:
            continue

        visited.add(current_link)

        for joint_name, child_link in (
            children_by_parent.get(
                current_link,
                tuple(),
            )
        ):
            pending.append(
                (
                    child_link,
                    current_path + (joint_name,),
                )
            )

    return None


def load_robot_model_contract(
    *,
    package_name: str,
    xacro_relative_path: str,
    expected_root_link: str,
    left_foot_link: str,
    right_foot_link: str,
    minimum_link_count: int,
    minimum_movable_joint_count: int,
) -> RobotModelContract:
    """Resolve, expand and validate one installed robot model."""

    relative_path = Path(
        xacro_relative_path
    )

    if (
        relative_path.is_absolute()
        or ".." in relative_path.parts
    ):
        raise ValueError(
            "Robot-model Xacro path must be relative and "
            "must not contain '..'."
        )

    try:
        package_share = Path(
            get_package_share_directory(
                package_name
            )
        )

    except PackageNotFoundError as exception:
        raise RuntimeError(
            f"Robot-model package {package_name!r} "
            "was not found."
        ) from exception

    model_path = package_share / relative_path

    if not model_path.is_file():
        raise RuntimeError(
            f"Robot-model Xacro is missing: {model_path}"
        )

    try:
        xml_text = xacro.process_file(
            str(model_path)
        ).toxml()

    except Exception as exception:
        raise RuntimeError(
            f"Failed to expand robot model {model_path}: "
            f"{type(exception).__name__}: {exception}"
        ) from exception

    try:
        root = ET.fromstring(xml_text)

    except ET.ParseError as exception:
        raise ValueError(
            f"Expanded robot model is invalid XML: {exception}"
        ) from exception

    if _local_name(root.tag) != "robot":
        raise ValueError(
            "Expanded model root must be <robot>."
        )

    robot_name = root.attrib.get(
        "name",
        "",
    ).strip()

    if not robot_name:
        raise ValueError(
            "Expanded robot model has no robot name."
        )

    link_names = []

    joint_elements = []

    for element in root:
        element_type = _local_name(
            element.tag
        )

        if element_type == "link":
            link_name = element.attrib.get(
                "name",
                "",
            ).strip()

            if not link_name:
                raise ValueError(
                    "A top-level URDF link has no name."
                )

            link_names.append(link_name)

        elif element_type == "joint":
            joint_elements.append(element)

    duplicate_links = sorted(
        name
        for name, count in Counter(
            link_names
        ).items()
        if count > 1
    )

    if duplicate_links:
        raise ValueError(
            "Duplicate URDF links: "
            + ", ".join(duplicate_links)
        )

    link_set = set(link_names)

    if len(link_set) < minimum_link_count:
        raise ValueError(
            "Robot model contains too few links: "
            f"detected={len(link_set)} "
            f"minimum={minimum_link_count}."
        )

    joint_names = []
    joint_type_by_name: Dict[str, str] = {}
    parent_link_by_joint: Dict[str, str] = {}
    child_link_by_joint: Dict[str, str] = {}

    joint_origin_xyz_by_name: Dict[
        str,
        Tuple[float, float, float],
    ] = {}

    joint_origin_rpy_by_name: Dict[
        str,
        Tuple[float, float, float],
    ] = {}

    joint_axis_xyz_by_name: Dict[
        str,
        Tuple[float, float, float],
    ] = {}

    parent_joint_by_child: Dict[str, str] = {}

    mutable_children: Dict[
        str,
        list[Tuple[str, str]],
    ] = {}

    for joint in joint_elements:
        joint_name = joint.attrib.get(
            "name",
            "",
        ).strip()

        joint_type = joint.attrib.get(
            "type",
            "",
        ).strip()

        if not joint_name:
            raise ValueError(
                "A top-level URDF joint has no name."
            )

        if joint_name in joint_type_by_name:
            raise ValueError(
                f"Duplicate URDF joint: {joint_name!r}."
            )

        if joint_type not in SUPPORTED_JOINT_TYPES:
            raise ValueError(
                f"Joint {joint_name!r} has unsupported "
                f"type {joint_type!r}."
            )

        parent_link = _required_child_link(
            joint,
            "parent",
            joint_name,
        )

        child_link = _required_child_link(
            joint,
            "child",
            joint_name,
        )

        origin_element = _optional_child(
            joint,
            "origin",
            f"joint {joint_name!r}",
        )

        origin_xyz = _parse_vector3(
            (
                origin_element.attrib.get("xyz")
                if origin_element is not None
                else None
            ),
            default=(0.0, 0.0, 0.0),
            context=f"joint {joint_name!r} origin xyz",
        )

        origin_rpy = _parse_vector3(
            (
                origin_element.attrib.get("rpy")
                if origin_element is not None
                else None
            ),
            default=(0.0, 0.0, 0.0),
            context=f"joint {joint_name!r} origin rpy",
        )

        normalized_axis = _normalized_joint_axis(
            joint,
            joint_name=joint_name,
            joint_type=joint_type,
        )

        if parent_link not in link_set:
            raise ValueError(
                f"Joint {joint_name!r} references missing "
                f"parent link {parent_link!r}."
            )

        if child_link not in link_set:
            raise ValueError(
                f"Joint {joint_name!r} references missing "
                f"child link {child_link!r}."
            )

        if parent_link == child_link:
            raise ValueError(
                f"Joint {joint_name!r} connects a link "
                "to itself."
            )

        if child_link in parent_joint_by_child:
            raise ValueError(
                f"Link {child_link!r} has multiple "
                "parent joints."
            )

        parent_joint_by_child[
            child_link
        ] = joint_name

        mutable_children.setdefault(
            parent_link,
            [],
        ).append(
            (
                joint_name,
                child_link,
            )
        )

        joint_names.append(joint_name)
        joint_type_by_name[joint_name] = joint_type
        parent_link_by_joint[joint_name] = parent_link
        child_link_by_joint[joint_name] = child_link

        joint_origin_xyz_by_name[
            joint_name
        ] = origin_xyz

        joint_origin_rpy_by_name[
            joint_name
        ] = origin_rpy

        joint_axis_xyz_by_name[
            joint_name
        ] = normalized_axis

    root_links = sorted(
        link_set.difference(
            parent_joint_by_child
        )
    )

    if root_links != [expected_root_link]:
        raise ValueError(
            "Unexpected URDF root-link set: "
            f"detected={root_links} "
            f"expected={[expected_root_link]}."
        )

    if len(joint_names) != len(link_names) - 1:
        raise ValueError(
            "URDF edge count is inconsistent with a tree: "
            f"links={len(link_names)} "
            f"joints={len(joint_names)}."
        )

    children_by_parent = {
        parent: tuple(children)
        for parent, children
        in mutable_children.items()
    }

    visit_state: Dict[str, int] = {}

    def visit(link_name: str) -> None:
        state = visit_state.get(
            link_name,
            0,
        )

        if state == 1:
            raise ValueError(
                f"Kinematic cycle detected at "
                f"link {link_name!r}."
            )

        if state == 2:
            return

        visit_state[link_name] = 1

        for _, child_link in (
            children_by_parent.get(
                link_name,
                tuple(),
            )
        ):
            visit(child_link)

        visit_state[link_name] = 2

    visit(expected_root_link)

    visited_links = {
        name
        for name, state in visit_state.items()
        if state == 2
    }

    disconnected = sorted(
        link_set.difference(
            visited_links
        )
    )

    if disconnected:
        raise ValueError(
            "Disconnected URDF links: "
            + ", ".join(disconnected)
        )

    for required_link in (
        expected_root_link,
        left_foot_link,
        right_foot_link,
    ):
        if required_link not in link_set:
            raise ValueError(
                f"Required model link is missing: "
                f"{required_link!r}."
            )

    left_path = _find_joint_path(
        start_link=expected_root_link,
        target_link=left_foot_link,
        children_by_parent=children_by_parent,
    )

    right_path = _find_joint_path(
        start_link=expected_root_link,
        target_link=right_foot_link,
        children_by_parent=children_by_parent,
    )

    if left_path is None:
        raise ValueError(
            f"Left support link {left_foot_link!r} "
            f"is not a descendant of "
            f"{expected_root_link!r}."
        )

    if right_path is None:
        raise ValueError(
            f"Right support link {right_foot_link!r} "
            f"is not a descendant of "
            f"{expected_root_link!r}."
        )

    movable_joint_names = tuple(
        name
        for name in joint_names
        if joint_type_by_name[name] != "fixed"
    )

    if (
        len(movable_joint_names)
        < minimum_movable_joint_count
    ):
        raise ValueError(
            "Robot model contains too few movable joints: "
            f"detected={len(movable_joint_names)} "
            f"minimum={minimum_movable_joint_count}."
        )

    movable_indices = {
        name: index
        for index, name in enumerate(
            movable_joint_names
        )
    }

    return RobotModelContract(
        package_name=package_name,
        xacro_relative_path=xacro_relative_path,
        source_path=str(model_path),
        robot_name=robot_name,
        root_link=expected_root_link,
        link_names=tuple(link_names),
        joint_names=tuple(joint_names),
        movable_joint_names=movable_joint_names,
        joint_type_by_name=joint_type_by_name,
        parent_link_by_joint=parent_link_by_joint,
        child_link_by_joint=child_link_by_joint,
        joint_origin_xyz_by_name=(
            joint_origin_xyz_by_name
        ),
        joint_origin_rpy_by_name=(
            joint_origin_rpy_by_name
        ),
        joint_axis_xyz_by_name=(
            joint_axis_xyz_by_name
        ),
        movable_joint_index_by_name=movable_indices,
        left_foot_joint_path=left_path,
        right_foot_joint_path=right_path,
    )
