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

"""Build and validate the reduced ASIMOV URDF topology contract."""

from __future__ import annotations

import argparse
import json
from collections import defaultdict, deque
from pathlib import Path
from typing import Any

import yaml


EXPECTED_ROOT_LINK = "pelvis_link"
EXPECTED_LINK_COUNT = 26
EXPECTED_JOINT_COUNT = 25


def load_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def load_yaml(path: Path) -> dict[str, Any]:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def main() -> None:
    parser = argparse.ArgumentParser(
        description=(
            "Build the reduced 26-link, 25-joint ASIMOV "
            "URDF topology contract."
        )
    )
    parser.add_argument("inventory", type=Path)
    parser.add_argument("joint_contract", type=Path)
    parser.add_argument("link_audit", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()

    inventory_path = args.inventory.expanduser().resolve()
    joint_contract_path = args.joint_contract.expanduser().resolve()
    link_audit_path = args.link_audit.expanduser().resolve()
    output_path = args.output.expanduser().resolve()

    inventory = load_json(inventory_path)
    joint_contract = load_yaml(joint_contract_path)
    link_audit = load_json(link_audit_path)

    errors: list[str] = []

    bodies = inventory["bodies"]
    joints = inventory["joints"]

    bodies_by_name = {
        body["name"]: body
        for body in bodies
    }

    joints_by_name = {
        joint["name"]: joint
        for joint in joints
    }

    canonical_joint_order = list(
        joint_contract["canonical_joint_order"]
    )

    simulation_only_joint_names = {
        record["name"]
        for record in joint_contract["simulation_only_joints"]
    }

    free_root_candidates = link_audit["free_root_candidates"]

    if len(free_root_candidates) != 1:
        errors.append(
            "expected one floating-root candidate, found "
            f"{len(free_root_candidates)}"
        )
        root_link_name = None
    else:
        root_record = free_root_candidates[0]
        root_link_name = root_record["child_body_name"]

        if root_record["joint_name"] != "floating_base":
            errors.append(
                "floating-root joint is "
                f"{root_record['joint_name']}, expected floating_base"
            )

    if root_link_name != EXPECTED_ROOT_LINK:
        errors.append(
            f"root link is {root_link_name}, "
            f"expected {EXPECTED_ROOT_LINK}"
        )

    collapsed_body_names: set[str] = set()
    collapse_records: list[dict[str, Any]] = []

    for joint_name in sorted(simulation_only_joint_names):
        joint = joints_by_name.get(joint_name)

        if joint is None:
            errors.append(
                f"simulation-only joint missing: {joint_name}"
            )
            continue

        child_body_name = joint["child_body_name"]
        parent_body_name = joint["parent_body_name"]

        collapsed_body_names.add(child_body_name)

        collapse_records.append(
            {
                "source_joint_name": joint_name,
                "source_parent_body_name": parent_body_name,
                "source_child_body_name": child_body_name,
                "target_urdf_link_name": parent_body_name,
                "policy": (
                    "merge_child_geometry_and_inertia_into_parent"
                ),
                "nominal_joint_position": 0.0,
            }
        )

    retained_body_records: list[dict[str, Any]] = []

    for body in bodies:
        if body["parent_id"] is None:
            # Exclude MuJoCo world.
            continue

        if body["name"] in collapsed_body_names:
            continue

        retained_body_records.append(
            {
                "source_body_id": body["id"],
                "source_body_name": body["name"],
                "canonical_link_name": body["name"],
                "source_parent_body_name": body["parent_name"],
                "mass_kg_before_toe_merge": body["mass_kg"],
                "naming_policy": "preserve_verified_source_name",
            }
        )

    retained_link_names = {
        record["canonical_link_name"]
        for record in retained_body_records
    }

    topology_joint_records: list[dict[str, Any]] = []

    for sequence_index, joint_name in enumerate(
        canonical_joint_order
    ):
        joint = joints_by_name.get(joint_name)

        if joint is None:
            errors.append(
                f"canonical joint missing from inventory: {joint_name}"
            )
            continue

        parent_name = joint["parent_body_name"]
        child_name = joint["child_body_name"]

        if parent_name not in retained_link_names:
            errors.append(
                f"{joint_name} parent is not retained: {parent_name}"
            )

        if child_name not in retained_link_names:
            errors.append(
                f"{joint_name} child is not retained: {child_name}"
            )

        topology_joint_records.append(
            {
                "sequence_index": sequence_index,
                "canonical_joint_name": joint_name,
                "source_joint_name": joint_name,
                "joint_type": (
                    "revolute"
                    if joint["type"] == "hinge"
                    else joint["type"]
                ),
                "parent_link_name": parent_name,
                "child_link_name": child_name,
                "axis_xyz": joint["axis_xyz"],
                "source_body_position_xyz":
                    bodies_by_name[child_name]["position_xyz"],
                "source_body_quaternion_wxyz":
                    bodies_by_name[child_name][
                        "quaternion_wxyz"
                    ],
                "source_joint_position_xyz_in_child_body":
                    joint["position_xyz_in_child_body"],
                "limited": joint["limited"],
                "range": joint["range"],
                "reference_position_rad":
                    joint["reference_position_rad"],
            }
        )

    if len(retained_body_records) != EXPECTED_LINK_COUNT:
        errors.append(
            f"retained link count is {len(retained_body_records)}, "
            f"expected {EXPECTED_LINK_COUNT}"
        )

    if len(topology_joint_records) != EXPECTED_JOINT_COUNT:
        errors.append(
            f"retained joint count is {len(topology_joint_records)}, "
            f"expected {EXPECTED_JOINT_COUNT}"
        )

    if simulation_only_joint_names & set(canonical_joint_order):
        errors.append(
            "simulation-only joints overlap canonical joints"
        )

    adjacency: dict[str, list[str]] = defaultdict(list)
    indegree = {
        link_name: 0
        for link_name in retained_link_names
    }

    for joint in topology_joint_records:
        parent = joint["parent_link_name"]
        child = joint["child_link_name"]

        adjacency[parent].append(child)

        if child in indegree:
            indegree[child] += 1

    zero_indegree_links = sorted(
        link_name
        for link_name, count in indegree.items()
        if count == 0
    )

    if zero_indegree_links != [EXPECTED_ROOT_LINK]:
        errors.append(
            "topology roots are "
            + ", ".join(zero_indegree_links)
            + f"; expected only {EXPECTED_ROOT_LINK}"
        )

    multiple_parent_links = sorted(
        link_name
        for link_name, count in indegree.items()
        if count > 1
    )

    if multiple_parent_links:
        errors.append(
            "links with multiple parents: "
            + ", ".join(multiple_parent_links)
        )

    visited: set[str] = set()

    if EXPECTED_ROOT_LINK in retained_link_names:
        queue: deque[str] = deque([EXPECTED_ROOT_LINK])

        while queue:
            link_name = queue.popleft()

            if link_name in visited:
                continue

            visited.add(link_name)

            for child_name in adjacency.get(link_name, []):
                queue.append(child_name)

    unreachable_links = sorted(
        retained_link_names - visited
    )

    if unreachable_links:
        errors.append(
            "links unreachable from pelvis_link: "
            + ", ".join(unreachable_links)
        )

    cycle_detected = False
    visit_state: dict[str, int] = {
        name: 0 for name in retained_link_names
    }

    def visit(link_name: str) -> None:
        nonlocal cycle_detected

        if visit_state[link_name] == 1:
            cycle_detected = True
            return

        if visit_state[link_name] == 2:
            return

        visit_state[link_name] = 1

        for child_name in adjacency.get(link_name, []):
            visit(child_name)

        visit_state[link_name] = 2

    if EXPECTED_ROOT_LINK in retained_link_names:
        visit(EXPECTED_ROOT_LINK)

    if cycle_detected:
        errors.append("cycle detected in reduced topology")

    result = {
        "schema_version": 1,
        "source_files": {
            "inventory": str(inventory_path),
            "joint_contract": str(joint_contract_path),
            "link_frame_audit": str(link_audit_path),
        },
        "topology": {
            "root_link_name": root_link_name,
            "retained_link_count": len(retained_body_records),
            "retained_joint_count": len(topology_joint_records),
            "collapsed_body_count": len(collapsed_body_names),
            "excluded_world_body_count": 1,
            "excluded_floating_joint_count": 1,
            "connected_link_count": len(visited),
            "tree_is_connected": not unreachable_links,
            "tree_is_acyclic": not cycle_detected,
            "single_root": zero_indegree_links == [
                EXPECTED_ROOT_LINK
            ],
        },
        "retained_links": retained_body_records,
        "canonical_joints": topology_joint_records,
        "collapsed_bodies": collapse_records,
        "rules": {
            "world_body_in_urdf": False,
            "floating_base_joint_in_urdf": False,
            "toe_joints_movable_in_urdf": False,
            "canonical_movable_joint_count": 25,
            "initial_body_name_policy":
                "preserve_verified_mjcf_body_names",
        },
        "errors": errors,
        "valid": not errors,
    }

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        json.dumps(result, indent=2) + "\n",
        encoding="utf-8",
    )

    print("============================================")
    print(" LAYER 03-02.08 URDF TOPOLOGY CONTRACT")
    print("============================================")
    print(f"Root link          : {root_link_name}")
    print(
        "Retained topology  : "
        f"{len(retained_body_records)} links / "
        f"{len(topology_joint_records)} joints"
    )
    print(
        "Collapsed bodies   : "
        f"{len(collapsed_body_names)}"
    )
    print(
        "Connected links    : "
        f"{len(visited)} / {len(retained_body_records)}"
    )
    print(
        "Tree properties    : "
        f"single_root={result['topology']['single_root']} "
        f"connected={result['topology']['tree_is_connected']} "
        f"acyclic={result['topology']['tree_is_acyclic']}"
    )

    print()
    print("Collapsed toe bodies:")

    for record in collapse_records:
        print(
            f"  {record['source_parent_body_name']} "
            f"<- {record['source_joint_name']} "
            f"<- {record['source_child_body_name']}"
        )

    print()

    if errors:
        print("RESULT: FAIL")

        for error in errors:
            print(f"  - {error}")

        raise SystemExit(1)

    print("PASS: reduced 26-link / 25-joint topology is valid")
    print(f"Output: {output_path}")
    print("============================================")


if __name__ == "__main__":
    main()
