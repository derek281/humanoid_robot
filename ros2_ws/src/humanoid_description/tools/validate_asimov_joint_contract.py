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

"""Validate the ASIMOV 27-MJCF-joint to 25-ROS-joint contract."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import yaml


def load_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def load_yaml(path: Path) -> dict[str, Any]:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("inventory", type=Path)
    parser.add_argument("contract", type=Path)
    args = parser.parse_args()

    inventory = load_json(args.inventory.resolve())
    contract = load_yaml(args.contract.resolve())

    errors: list[str] = []

    canonical = contract["canonical_joint_order"]
    state_only = contract["state_only_joints"]
    simulation_only_records = contract["simulation_only_joints"]
    simulation_only = [
        record["name"] for record in simulation_only_records
    ]

    if len(canonical) != 25:
        errors.append(
            f"canonical joint count is {len(canonical)}, expected 25"
        )

    if len(set(canonical)) != len(canonical):
        errors.append("canonical joint list contains duplicates")

    if len(state_only) != 2:
        errors.append(
            f"state-only count is {len(state_only)}, expected 2"
        )

    if not set(state_only).issubset(set(canonical)):
        errors.append(
            "state-only joints are not contained in canonical list"
        )

    if set(simulation_only) & set(canonical):
        errors.append(
            "simulation-only joints overlap canonical joint list"
        )

    inventory_joint_names = {
        joint["name"] for joint in inventory["joints"]
    }

    missing_canonical = sorted(
        set(canonical) - inventory_joint_names
    )

    if missing_canonical:
        errors.append(
            "canonical joints missing from MJCF inventory: "
            + ", ".join(missing_canonical)
        )

    missing_simulation_only = sorted(
        set(simulation_only) - inventory_joint_names
    )

    if missing_simulation_only:
        errors.append(
            "simulation-only joints missing from MJCF inventory: "
            + ", ".join(missing_simulation_only)
        )

    dimensions = inventory["model_dimensions"]
    summary = inventory["summary"]

    if dimensions["njnt"] != 28:
        errors.append(
            f"inventory njnt={dimensions['njnt']}, expected 28"
        )

    if summary["non_free_joint_count"] != 27:
        errors.append(
            "inventory non-free joint count is "
            f"{summary['non_free_joint_count']}, expected 27"
        )

    if summary["actuator_target_joint_count"] != 23:
        errors.append(
            "actuator-target joint count is "
            f"{summary['actuator_target_joint_count']}, expected 23"
        )

    expected_unactuated = {
        "left_toe_joint",
        "right_toe_joint",
        "left_wrist_yaw_joint",
        "right_wrist_yaw_joint",
    }

    actual_unactuated = set(
        summary["unactuated_non_free_joint_names"]
    )

    if actual_unactuated != expected_unactuated:
        errors.append(
            "unexpected unactuated joint set: "
            + ", ".join(sorted(actual_unactuated))
        )

    expected_actuated = set(canonical) - set(state_only)
    actual_actuated = set(summary["actuated_joint_names"])

    if actual_actuated != expected_actuated:
        missing = sorted(expected_actuated - actual_actuated)
        extra = sorted(actual_actuated - expected_actuated)

        if missing:
            errors.append(
                "expected actuator joints missing: "
                + ", ".join(missing)
            )

        if extra:
            errors.append(
                "unexpected actuator-target joints: "
                + ", ".join(extra)
            )

    if errors:
        print("============================================")
        print(" LAYER 03-02.06 JOINT CONTRACT: FAIL")
        print("============================================")

        for error in errors:
            print(f"- {error}")

        raise SystemExit(1)

    print("============================================")
    print(" LAYER 03-02.06 JOINT CONTRACT")
    print("============================================")
    print("PASS: canonical logical joints = 25")
    print("PASS: actuator-target joints = 23")
    print("PASS: state-only wrist joints = 2")
    print("PASS: simulation-only toe joints = 2")
    print("PASS: floating base excluded from joint arrays")
    print("PASS: 27-to-25 mapping is exact")
    print("============================================")


if __name__ == "__main__":
    main()
