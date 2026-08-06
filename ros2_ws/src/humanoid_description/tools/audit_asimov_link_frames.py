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

"""Audit whether the ASIMOV MJCF body tree can become a ROS URDF tree."""

from __future__ import annotations

import argparse
import json
import math
from collections import defaultdict
from pathlib import Path
from typing import Any


EPSILON = 1.0e-10

SIMULATION_ONLY_JOINTS = {
    "left_toe_joint",
    "right_toe_joint",
}


def vector_is_zero(values: list[float]) -> bool:
    return all(abs(value) <= EPSILON for value in values)


def quaternion_is_identity(values: list[float]) -> bool:
    expected = [1.0, 0.0, 0.0, 0.0]

    return all(
        math.isclose(
            actual,
            target,
            abs_tol=EPSILON,
            rel_tol=0.0,
        )
        for actual, target in zip(values, expected)
    )


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Audit the ASIMOV MJCF body-to-link hierarchy."
    )
    parser.add_argument("inventory", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()

    inventory_path = args.inventory.expanduser().resolve()
    output_path = args.output.expanduser().resolve()

    if not inventory_path.is_file():
        raise SystemExit(
            f"FAIL: inventory not found: {inventory_path}"
        )

    inventory: dict[str, Any] = json.loads(
        inventory_path.read_text(encoding="utf-8")
    )

    bodies = inventory["bodies"]
    joints = inventory["joints"]

    joints_by_body: dict[int, list[dict[str, Any]]] = defaultdict(list)

    for joint in joints:
        joints_by_body[int(joint["child_body_id"])].append(joint)

    world_bodies = [
        body for body in bodies
        if body["parent_id"] is None
    ]

    robot_bodies = [
        body for body in bodies
        if body["parent_id"] is not None
    ]

    zero_joint_bodies: list[str] = []
    single_joint_bodies: list[str] = []
    multiple_joint_bodies: dict[str, list[str]] = {}

    offset_joint_records: list[dict[str, Any]] = []
    rotated_body_records: list[dict[str, Any]] = []
    toe_merge_records: list[dict[str, Any]] = []

    free_joint_records: list[dict[str, Any]] = []

    body_records: list[dict[str, Any]] = []

    for body in robot_bodies:
        body_id = int(body["id"])
        attached_joints = joints_by_body.get(body_id, [])

        if len(attached_joints) == 0:
            zero_joint_bodies.append(body["name"])
        elif len(attached_joints) == 1:
            single_joint_bodies.append(body["name"])
        else:
            multiple_joint_bodies[body["name"]] = [
                joint["name"] for joint in attached_joints
            ]

        if not quaternion_is_identity(body["quaternion_wxyz"]):
            rotated_body_records.append(
                {
                    "body_name": body["name"],
                    "parent_name": body["parent_name"],
                    "quaternion_wxyz": body["quaternion_wxyz"],
                }
            )

        joint_records = []

        for joint in attached_joints:
            if joint["type"] == "free":
                free_joint_records.append(joint)

            if not vector_is_zero(
                joint["position_xyz_in_child_body"]
            ):
                offset_joint_records.append(
                    {
                        "joint_name": joint["name"],
                        "parent_body_name":
                            joint["parent_body_name"],
                        "child_body_name":
                            joint["child_body_name"],
                        "position_xyz_in_child_body":
                            joint[
                                "position_xyz_in_child_body"
                            ],
                    }
                )

            if joint["name"] in SIMULATION_ONLY_JOINTS:
                toe_merge_records.append(
                    {
                        "joint_name": joint["name"],
                        "parent_body_name":
                            joint["parent_body_name"],
                        "child_body_name":
                            joint["child_body_name"],
                        "joint_position_xyz_in_child_body":
                            joint[
                                "position_xyz_in_child_body"
                            ],
                        "joint_axis_xyz": joint["axis_xyz"],
                        "body_position_xyz":
                            body["position_xyz"],
                        "body_quaternion_wxyz":
                            body["quaternion_wxyz"],
                    }
                )

            joint_records.append(
                {
                    "name": joint["name"],
                    "type": joint["type"],
                    "axis_xyz": joint["axis_xyz"],
                    "position_xyz_in_child_body":
                        joint["position_xyz_in_child_body"],
                }
            )

        body_records.append(
            {
                "body_id": body_id,
                "source_body_name": body["name"],
                "source_parent_body_name":
                    body["parent_name"],
                "body_position_xyz": body["position_xyz"],
                "body_quaternion_wxyz":
                    body["quaternion_wxyz"],
                "mass_kg": body["mass_kg"],
                "attached_joints": joint_records,
                "joint_count": len(attached_joints),
                "urdf_initial_policy": (
                    "merge_into_parent_foot"
                    if any(
                        joint["name"]
                        in SIMULATION_ONLY_JOINTS
                        for joint in attached_joints
                    )
                    else "create_link_candidate"
                ),
            }
        )

    free_root_candidates = [
        {
            "joint_name": joint["name"],
            "child_body_name": joint["child_body_name"],
            "parent_body_name": joint["parent_body_name"],
        }
        for joint in free_joint_records
    ]

    errors: list[str] = []

    if len(world_bodies) != 1:
        errors.append(
            f"expected one world body, found {len(world_bodies)}"
        )

    if len(free_root_candidates) != 1:
        errors.append(
            "expected one floating root joint, found "
            f"{len(free_root_candidates)}"
        )

    if multiple_joint_bodies:
        errors.append(
            "one or more bodies contain multiple joints"
        )

    if len(toe_merge_records) != 2:
        errors.append(
            "expected two toe merge records, found "
            f"{len(toe_merge_records)}"
        )

    result = {
        "schema_version": 1,
        "source_inventory": str(inventory_path),
        "summary": {
            "total_mjcf_bodies_including_world": len(bodies),
            "robot_body_count_excluding_world":
                len(robot_bodies),
            "world_body_count": len(world_bodies),
            "zero_joint_body_count": len(zero_joint_bodies),
            "single_joint_body_count":
                len(single_joint_bodies),
            "multiple_joint_body_count":
                len(multiple_joint_bodies),
            "free_root_joint_count":
                len(free_root_candidates),
            "offset_joint_count":
                len(offset_joint_records),
            "rotated_body_frame_count":
                len(rotated_body_records),
            "toe_merge_record_count":
                len(toe_merge_records),
        },
        "world_bodies": world_bodies,
        "free_root_candidates": free_root_candidates,
        "zero_joint_bodies": zero_joint_bodies,
        "multiple_joint_bodies":
            multiple_joint_bodies,
        "offset_joint_records":
            offset_joint_records,
        "rotated_body_records":
            rotated_body_records,
        "toe_merge_records":
            toe_merge_records,
        "body_records": body_records,
        "errors": errors,
        "direct_tree_conversion_possible":
            len(errors) == 0,
    }

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        json.dumps(result, indent=2) + "\n",
        encoding="utf-8",
    )

    summary = result["summary"]

    print("============================================")
    print(" LAYER 03-02.07 LINK-FRAME AUDIT")
    print("============================================")
    print(
        "Bodies: "
        f"total={summary['total_mjcf_bodies_including_world']} "
        f"robot={summary['robot_body_count_excluding_world']}"
    )
    print(
        "Body joint counts: "
        f"zero={summary['zero_joint_body_count']} "
        f"single={summary['single_joint_body_count']} "
        f"multiple={summary['multiple_joint_body_count']}"
    )
    print(
        "Frame conditions: "
        f"offset_joints={summary['offset_joint_count']} "
        f"rotated_bodies="
        f"{summary['rotated_body_frame_count']}"
    )
    print(
        "Root and toe records: "
        f"free_root={summary['free_root_joint_count']} "
        f"toe_merges={summary['toe_merge_record_count']}"
    )

    print()
    print("Floating root candidate:")

    for record in free_root_candidates:
        print(
            f"  {record['parent_body_name']} "
            f"-> {record['joint_name']} "
            f"-> {record['child_body_name']}"
        )

    print()
    print("Toe merge records:")

    for record in toe_merge_records:
        print(
            f"  {record['parent_body_name']} "
            f"-> {record['joint_name']} "
            f"-> {record['child_body_name']}"
        )

    if offset_joint_records:
        print()
        print("Joints with offset pivots:")

        for record in offset_joint_records:
            print(
                f"  {record['joint_name']}: "
                f"{record['position_xyz_in_child_body']}"
            )

    if multiple_joint_bodies:
        print()
        print("Bodies requiring intermediate URDF links:")

        for body_name, joint_names in multiple_joint_bodies.items():
            print(
                f"  {body_name}: "
                + ", ".join(joint_names)
            )

    print()

    if errors:
        print("RESULT: REQUIRES URDF FRAME DECOMPOSITION")

        for error in errors:
            print(f"  - {error}")
    else:
        print("PASS: MJCF body hierarchy is structurally deterministic")

    print(f"Output: {output_path}")
    print("============================================")

    if errors:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
