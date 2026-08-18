#!/usr/bin/env python3

"""
Audit the ASIMOV v1 foot and toe collision geometry at qpos0.

Purpose
-------
The current nominal state contacts the floor only through toe collision
geometries. The whole-robot COM projection is behind the complete contact
footprint, so the robot cannot satisfy static floating-base equilibrium.

This tool identifies:

- every geom attached to ankle, toe, or foot bodies;
- which geoms are collision-enabled against the floor;
- each geom's approximate world-axis-aligned bounds;
- its vertical clearance or penetration relative to the floor;
- which geoms actually contact the floor at qpos0;
- the actual and potential support footprints;
- whether the COM projection lies inside either footprint;
- whether any rear-sole or heel collision geometry exists.

Safety
------
This is a read-only simulation diagnostic.

It does not:

- modify the MJCF;
- publish ROS commands;
- start MuJoCo through ROS;
- activate ros2_control;
- use F/T sensor feedback;
- write feedforward commands.
"""

from __future__ import annotations

from dataclasses import dataclass
import math
from pathlib import Path
from typing import Optional

import mujoco
import numpy as np


MODEL_PATH = Path(
    "/home/member1/robot_project/humanoid_robot/ros2_ws/src/"
    "humanoid_mujoco/models/asimo/xmls/asimov_integration.xml"
)

FOOT_BODY_TOKENS = (
    "ankle",
    "toe",
    "foot",
    "sole",
    "heel",
)

# Geometries whose lowest point is within this distance above the floor
# are considered possible nominal support geometries.
NEAR_FLOOR_THRESHOLD_M = 0.005

# Report other robot geoms within this larger distance of the floor.
BOTTOM_GEOMETRY_REPORT_THRESHOLD_M = 0.020


@dataclass
class GeomRecord:
    """One model geometry and its approximate world bounds."""

    geom_id: int
    geom_name: str
    body_id: int
    body_name: str
    geom_type: str
    group: int
    contype: int
    conaffinity: int
    floor_collision_eligible: bool
    actual_floor_contact: bool
    approximate_bounds: bool
    center_x: float
    center_y: float
    center_z: float
    minimum_x: float
    maximum_x: float
    minimum_y: float
    maximum_y: float
    minimum_z: float
    maximum_z: float
    floor_gap_m: float
    size_0: float
    size_1: float
    size_2: float
    bounding_radius: float


def object_name(
    model: mujoco.MjModel,
    object_type: mujoco.mjtObj,
    object_id: int,
) -> str:
    """Return a model object name or a stable unnamed fallback."""

    name = mujoco.mj_id2name(
        model,
        object_type,
        int(object_id),
    )

    if name is None:
        return f"<unnamed:{int(object_id)}>"

    return str(name)


def whole_robot_com(
    model: mujoco.MjModel,
    data: mujoco.MjData,
) -> np.ndarray:
    """Calculate the mass-weighted robot COM, excluding the world body."""

    masses = np.asarray(
        model.body_mass[1:],
        dtype=float,
    )

    positions = np.asarray(
        data.xipos[1:],
        dtype=float,
    )

    total_mass = float(
        np.sum(masses)
    )

    if total_mass <= 0.0:
        raise RuntimeError(
            "Total robot mass is not positive"
        )

    return np.sum(
        masses[:, None]
        * positions,
        axis=0,
    ) / total_mass


def local_half_extents(
    model: mujoco.MjModel,
    geom_id: int,
) -> tuple[np.ndarray, bool]:
    """
    Return conservative local half extents.

    The boolean indicates whether the bounds are approximate. Boxes,
    spheres, ellipsoids, cylinders and capsules use their declared MuJoCo
    dimensions. Mesh and unsupported types use the geom bounding radius.
    """

    geom_type = int(
        model.geom_type[
            geom_id
        ]
    )

    size = np.asarray(
        model.geom_size[
            geom_id
        ],
        dtype=float,
    )

    bounding_radius = float(
        model.geom_rbound[
            geom_id
        ]
    )

    if geom_type == int(
        mujoco.mjtGeom.mjGEOM_SPHERE
    ):
        radius = float(
            size[0]
        )

        return (
            np.array(
                [
                    radius,
                    radius,
                    radius,
                ],
                dtype=float,
            ),
            False,
        )

    if geom_type == int(
        mujoco.mjtGeom.mjGEOM_BOX
    ):
        return (
            np.asarray(
                size[0:3],
                dtype=float,
            ),
            False,
        )

    if geom_type == int(
        mujoco.mjtGeom.mjGEOM_ELLIPSOID
    ):
        return (
            np.asarray(
                size[0:3],
                dtype=float,
            ),
            False,
        )

    if geom_type == int(
        mujoco.mjtGeom.mjGEOM_CYLINDER
    ):
        radius = float(
            size[0]
        )

        half_length = float(
            size[1]
        )

        return (
            np.array(
                [
                    radius,
                    radius,
                    half_length,
                ],
                dtype=float,
            ),
            True,
        )

    if geom_type == int(
        mujoco.mjtGeom.mjGEOM_CAPSULE
    ):
        radius = float(
            size[0]
        )

        half_length = float(
            size[1]
        )

        return (
            np.array(
                [
                    radius,
                    radius,
                    half_length + radius,
                ],
                dtype=float,
            ),
            True,
        )

    safe_radius = max(
        bounding_radius,
        0.0,
    )

    return (
        np.array(
            [
                safe_radius,
                safe_radius,
                safe_radius,
            ],
            dtype=float,
        ),
        True,
    )


def make_geom_record(
    model: mujoco.MjModel,
    data: mujoco.MjData,
    geom_id: int,
    floor_id: int,
    actual_floor_contact_geom_ids: set[int],
    floor_z: float,
) -> GeomRecord:
    """Build one geometry record from the compiled MuJoCo model."""

    body_id = int(
        model.geom_bodyid[
            geom_id
        ]
    )

    body_name = object_name(
        model,
        mujoco.mjtObj.mjOBJ_BODY,
        body_id,
    )

    geom_name = object_name(
        model,
        mujoco.mjtObj.mjOBJ_GEOM,
        geom_id,
    )

    geom_type = mujoco.mjtGeom(
        int(
            model.geom_type[
                geom_id
            ]
        )
    ).name

    contype = int(
        model.geom_contype[
            geom_id
        ]
    )

    conaffinity = int(
        model.geom_conaffinity[
            geom_id
        ]
    )

    floor_contype = int(
        model.geom_contype[
            floor_id
        ]
    )

    floor_conaffinity = int(
        model.geom_conaffinity[
            floor_id
        ]
    )

    floor_collision_eligible = bool(
        (
            contype
            & floor_conaffinity
        )
        != 0
        or (
            floor_contype
            & conaffinity
        )
        != 0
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

    half_extents, approximate = (
        local_half_extents(
            model,
            geom_id,
        )
    )

    # Convert conservative local extents to a world-axis-aligned envelope.
    world_half_extents = (
        np.abs(
            rotation
        )
        @ half_extents
    )

    minimum = (
        center
        - world_half_extents
    )

    maximum = (
        center
        + world_half_extents
    )

    size = np.asarray(
        model.geom_size[
            geom_id
        ],
        dtype=float,
    )

    return GeomRecord(
        geom_id=int(
            geom_id
        ),
        geom_name=geom_name,
        body_id=body_id,
        body_name=body_name,
        geom_type=geom_type,
        group=int(
            model.geom_group[
                geom_id
            ]
        ),
        contype=contype,
        conaffinity=conaffinity,
        floor_collision_eligible=floor_collision_eligible,
        actual_floor_contact=bool(
            geom_id
            in actual_floor_contact_geom_ids
        ),
        approximate_bounds=approximate,
        center_x=float(
            center[0]
        ),
        center_y=float(
            center[1]
        ),
        center_z=float(
            center[2]
        ),
        minimum_x=float(
            minimum[0]
        ),
        maximum_x=float(
            maximum[0]
        ),
        minimum_y=float(
            minimum[1]
        ),
        maximum_y=float(
            maximum[1]
        ),
        minimum_z=float(
            minimum[2]
        ),
        maximum_z=float(
            maximum[2]
        ),
        floor_gap_m=float(
            minimum[2]
            - floor_z
        ),
        size_0=float(
            size[0]
        ),
        size_1=float(
            size[1]
        ),
        size_2=float(
            size[2]
        ),
        bounding_radius=float(
            model.geom_rbound[
                geom_id
            ]
        ),
    )


def print_geom_table(
    title: str,
    records: list[GeomRecord],
) -> None:
    """Print a compact geometry audit table."""

    print()
    print(title)
    print("=" * 178)

    print(
        " id  contact  eligible  approx  geom name"
        "                              body"
        "                                  type"
        "        group"
        "  bits"
        "       x-range(m)"
        "                 y-range(m)"
        "                 z-range(m)"
        "              floor-gap(mm)"
    )

    print("-" * 178)

    for record in records:
        contact_text = (
            "YES"
            if record.actual_floor_contact
            else "no"
        )

        eligible_text = (
            "YES"
            if record.floor_collision_eligible
            else "no"
        )

        approximate_text = (
            "yes"
            if record.approximate_bounds
            else "no"
        )

        print(
            f"{record.geom_id:>3}  "
            f"{contact_text:<7}  "
            f"{eligible_text:<8}  "
            f"{approximate_text:<6}  "
            f"{record.geom_name:<38}"
            f"{record.body_name:<38}"
            f"{record.geom_type:<12}"
            f"{record.group:>5}  "
            f"{record.contype:>3}/"
            f"{record.conaffinity:<3}  "
            f"[{record.minimum_x:+.5f}, "
            f"{record.maximum_x:+.5f}]  "
            f"[{record.minimum_y:+.5f}, "
            f"{record.maximum_y:+.5f}]  "
            f"[{record.minimum_z:+.5f}, "
            f"{record.maximum_z:+.5f}]  "
            f"{record.floor_gap_m * 1000.0:+.5f}"
        )

    print("=" * 178)


def range_from_records(
    records: list[GeomRecord],
) -> Optional[
    tuple[
        float,
        float,
        float,
        float,
    ]
]:
    """Return combined x/y footprint or None for an empty list."""

    if not records:
        return None

    return (
        min(
            record.minimum_x
            for record in records
        ),
        max(
            record.maximum_x
            for record in records
        ),
        min(
            record.minimum_y
            for record in records
        ),
        max(
            record.maximum_y
            for record in records
        ),
    )


if not MODEL_PATH.is_file():
    raise RuntimeError(
        f"Model is missing: {MODEL_PATH}"
    )

model = mujoco.MjModel.from_xml_path(
    str(MODEL_PATH)
)

if (
    int(model.nq) != 34
    or int(model.nv) != 33
    or int(model.nu) != 23
    or int(model.neq) != 0
):
    raise RuntimeError(
        "Expected unconstrained model "
        "nq=34, nv=33, nu=23, neq=0; "
        f"found nq={model.nq}, nv={model.nv}, "
        f"nu={model.nu}, neq={model.neq}"
    )

floor_id = mujoco.mj_name2id(
    model,
    mujoco.mjtObj.mjOBJ_GEOM,
    "floor",
)

if floor_id < 0:
    raise RuntimeError(
        "The required floor geom does not exist"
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

floor_z = float(
    data.geom_xpos[
        floor_id
    ][
        2
    ]
)

actual_floor_contact_geom_ids: set[int] = set()

actual_contact_x_values: list[float] = []
actual_contact_y_values: list[float] = []

for contact_index in range(
    int(data.ncon)
):
    contact = data.contact[
        contact_index
    ]

    geom1_id = int(
        contact.geom1
    )

    geom2_id = int(
        contact.geom2
    )

    if geom1_id == floor_id:
        other_geom_id = geom2_id

    elif geom2_id == floor_id:
        other_geom_id = geom1_id

    else:
        continue

    actual_floor_contact_geom_ids.add(
        other_geom_id
    )

    actual_contact_x_values.append(
        float(
            contact.pos[0]
        )
    )

    actual_contact_y_values.append(
        float(
            contact.pos[1]
        )
    )

records = [
    make_geom_record(
        model,
        data,
        geom_id,
        floor_id,
        actual_floor_contact_geom_ids,
        floor_z,
    )
    for geom_id in range(
        int(model.ngeom)
    )
    if geom_id != floor_id
]

foot_records = [
    record
    for record in records
    if any(
        token in record.body_name.lower()
        or token in record.geom_name.lower()
        for token in FOOT_BODY_TOKENS
    )
]

bottom_records = [
    record
    for record in records
    if (
        record.body_id != 0
        and record.floor_collision_eligible
        and record.floor_gap_m
        <= BOTTOM_GEOMETRY_REPORT_THRESHOLD_M
    )
]

potential_support_records = [
    record
    for record in foot_records
    if (
        record.floor_collision_eligible
        and record.floor_gap_m
        <= NEAR_FLOOR_THRESHOLD_M
    )
]

actual_support_records = [
    record
    for record in foot_records
    if record.actual_floor_contact
]

com = whole_robot_com(
    model,
    data,
)

print("Section 05-06.19 foot-support geometry audit")
print("=" * 112)

print(
    f"Model dimensions:                 "
    f"nq={model.nq}, nv={model.nv}, "
    f"nu={model.nu}, neq={model.neq}"
)

print(
    f"Compiled geometry count:          "
    f"{model.ngeom}"
)

print(
    f"Floor z:                          "
    f"{floor_z:+.9f} m"
)

print(
    f"Robot COM:                        "
    f"({float(com[0]):+.9f}, "
    f"{float(com[1]):+.9f}, "
    f"{float(com[2]):+.9f}) m"
)

print(
    f"Actual floor-contact count:       "
    f"{len(actual_contact_x_values)}"
)

print(
    f"Actual contacting robot geoms:    "
    f"{len(actual_floor_contact_geom_ids)}"
)

print_geom_table(
    "All ankle, toe, foot, sole and heel geometries",
    sorted(
        foot_records,
        key=lambda record: (
            record.body_name,
            record.geom_name,
            record.geom_id,
        ),
    ),
)

print_geom_table(
    (
        "All collision-enabled robot geometries whose lower bound "
        "is within 20 mm of the floor"
    ),
    sorted(
        bottom_records,
        key=lambda record: (
            record.floor_gap_m,
            record.body_name,
            record.geom_name,
        ),
    ),
)

print()
print("Support-footprint summary")
print("=" * 112)

actual_contact_range = None

if actual_contact_x_values:
    actual_contact_range = (
        min(
            actual_contact_x_values
        ),
        max(
            actual_contact_x_values
        ),
        min(
            actual_contact_y_values
        ),
        max(
            actual_contact_y_values
        ),
    )

potential_range = range_from_records(
    potential_support_records
)

actual_geom_range = range_from_records(
    actual_support_records
)

if actual_contact_range is None:
    print(
        "Actual contact-point footprint:    unavailable"
    )

else:
    print(
        "Actual contact-point x range:      "
        f"[{actual_contact_range[0]:+.9f}, "
        f"{actual_contact_range[1]:+.9f}] m"
    )

    print(
        "Actual contact-point y range:      "
        f"[{actual_contact_range[2]:+.9f}, "
        f"{actual_contact_range[3]:+.9f}] m"
    )

if actual_geom_range is None:
    print(
        "Actual contact-geom footprint:     unavailable"
    )

else:
    print(
        "Actual contact-geom x envelope:    "
        f"[{actual_geom_range[0]:+.9f}, "
        f"{actual_geom_range[1]:+.9f}] m"
    )

    print(
        "Actual contact-geom y envelope:    "
        f"[{actual_geom_range[2]:+.9f}, "
        f"{actual_geom_range[3]:+.9f}] m"
    )

if potential_range is None:
    print(
        "Potential foot support envelope:  unavailable"
    )

else:
    print(
        "Potential foot-support x range:   "
        f"[{potential_range[0]:+.9f}, "
        f"{potential_range[1]:+.9f}] m"
    )

    print(
        "Potential foot-support y range:   "
        f"[{potential_range[2]:+.9f}, "
        f"{potential_range[3]:+.9f}] m"
    )

print(
    f"COM projection:                    "
    f"({float(com[0]):+.9f}, "
    f"{float(com[1]):+.9f}) m"
)

print(
    f"Potential support geom count:      "
    f"{len(potential_support_records)}"
)

print(
    f"Actual support geom count:         "
    f"{len(actual_support_records)}"
)

actual_com_inside = False

if actual_contact_range is not None:
    actual_com_inside = bool(
        actual_contact_range[0]
        <= float(com[0])
        <= actual_contact_range[1]
        and actual_contact_range[2]
        <= float(com[1])
        <= actual_contact_range[3]
    )

potential_com_inside = False

if potential_range is not None:
    potential_com_inside = bool(
        potential_range[0]
        <= float(com[0])
        <= potential_range[1]
        and potential_range[2]
        <= float(com[1])
        <= potential_range[3]
    )

if actual_contact_range is not None:
    if float(com[0]) < actual_contact_range[0]:
        sagittal_gap = (
            actual_contact_range[0]
            - float(com[0])
        )

        print(
            "COM is behind actual contact range by: "
            f"{sagittal_gap:.9f} m"
        )

    elif float(com[0]) > actual_contact_range[1]:
        sagittal_gap = (
            float(com[0])
            - actual_contact_range[1]
        )

        print(
            "COM is ahead of actual contact range by: "
            f"{sagittal_gap:.9f} m"
        )

    else:
        print(
            "COM x lies inside the actual contact range"
        )

actual_contact_names = sorted(
    {
        record.geom_name
        for record in actual_support_records
    }
)

print()
print("Actual contacting geometry names")
print("-" * 112)

for geom_name in actual_contact_names:
    print(
        f"  {geom_name}"
    )

toe_only_contacts = bool(
    actual_contact_names
    and all(
        "toe" in geom_name.lower()
        for geom_name in actual_contact_names
    )
)

rear_support_candidates = [
    record
    for record in potential_support_records
    if (
        "heel" in record.geom_name.lower()
        or "sole" in record.geom_name.lower()
        or record.minimum_x
        <= float(com[0])
    )
]

print()
if not actual_com_inside:
    print(
        "STOP: COM projection is outside the actual contact footprint"
    )
else:
    print(
        "PASS: COM projection lies inside the actual contact footprint"
    )

if not potential_com_inside:
    print(
        "STOP: COM projection is outside the potential foot-support envelope"
    )
else:
    print(
        "PASS: COM projection lies inside the potential foot-support envelope"
    )

if toe_only_contacts:
    print(
        "STOP: All actual floor-contact geometries are toe geometries"
    )
else:
    print(
        "PASS: Floor contacts are not limited exclusively to toe geometries"
    )

if rear_support_candidates:
    print(
        "PASS: At least one potential rear-sole or heel support "
        "geometry was detected"
    )

    for record in rear_support_candidates:
        print(
            f"  candidate: {record.geom_name} on {record.body_name}, "
            f"x=[{record.minimum_x:+.6f}, "
            f"{record.maximum_x:+.6f}], "
            f"floor_gap={record.floor_gap_m * 1000.0:+.6f} mm"
        )

else:
    print(
        "STOP: No potential rear-sole or heel collision geometry "
        "covers the COM projection"
    )

print()
print(
    "PASS: Foot-support geometry audit completed without "
    "modifying the model"
)

print(
    "NOTICE: Do not rerun floating-base standing until "
    "the support geometry is repaired and re-audited"
)
