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

"""Build the canonical ASIMOV URDF joint-frame contract."""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
from typing import Any


EPSILON = 1.0e-9
EXPECTED_JOINT_COUNT = 25

STATE_ONLY_JOINTS = {
    "left_wrist_yaw_joint",
    "right_wrist_yaw_joint",
}


def load_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def vector_is_zero(values: list[float]) -> bool:
    return all(abs(float(value)) <= EPSILON for value in values)


def quaternion_is_identity(values: list[float]) -> bool:
    expected = [1.0, 0.0, 0.0, 0.0]

    return all(
        math.isclose(
            float(actual),
            expected_value,
            abs_tol=EPSILON,
            rel_tol=0.0,
        )
        for actual, expected_value in zip(values, expected)
    )


def normalize_axis(values: list[float]) -> list[float]:
    axis = [float(value) for value in values]

    magnitude = math.sqrt(sum(value * value for value in axis))

    if magnitude <= EPSILON:
        raise ValueError("joint axis has zero magnitude")

    normalized = [value / magnitude for value in axis]

    if not math.isclose(
        magnitude,
        1.0,
        abs_tol=1.0e-6,
        rel_tol=0.0,
    ):
        raise ValueError(
            f"joint axis is not unit length: magnitude={magnitude}"
        )

    return normalized


def main() -> None:
    parser = argparse.ArgumentParser(
        description=(
            "Build the 25-joint ASIMOV URDF frame and "
            "position-limit contract."
        )
    )
    parser.add_argument("topology_contract", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()

    topology_path = args.topology_contract.expanduser().resolve()
    output_path = args.output.expanduser().resolve()

    if not topology_path.is_file():
        raise SystemExit(
            f"FAIL: topology contract not found: {topology_path}"
        )

    topology_contract = load_json(topology_path)

    if topology_contract.get("valid") is not True:
        raise SystemExit("FAIL: topology contract is invalid")

    source_joints = topology_contract["canonical_joints"]

    errors: list[str] = []
    output_joints: list[dict[str, Any]] = []

    joint_names: set[str] = set()

    limited_count = 0
    continuous_count = 0
    actuated_count = 0
    state_only_count = 0

    for source_joint in source_joints:
        joint_name = source_joint["canonical_joint_name"]

        if joint_name in joint_names:
            errors.append(f"duplicate joint name: {joint_name}")
            continue

        joint_names.add(joint_name)

        body_position = [
            float(value)
            for value in source_joint[
                "source_body_position_xyz"
            ]
        ]

        body_quaternion = [
            float(value)
            for value in source_joint[
                "source_body_quaternion_wxyz"
            ]
        ]

        joint_position = [
            float(value)
            for value in source_joint[
                "source_joint_position_xyz_in_child_body"
            ]
        ]

        if not quaternion_is_identity(body_quaternion):
            errors.append(
                f"{joint_name}: child body quaternion "
                "is not identity"
            )

        if not vector_is_zero(joint_position):
            errors.append(
                f"{joint_name}: joint pivot is offset "
                "inside the child body"
            )

        try:
            axis = normalize_axis(source_joint["axis_xyz"])
        except ValueError as error:
            errors.append(f"{joint_name}: {error}")
            continue

        limited = bool(source_joint["limited"])
        source_range = [
            float(value)
            for value in source_joint["range"]
        ]
        reference_position = float(
            source_joint["reference_position_rad"]
        )

        if not math.isfinite(reference_position):
            errors.append(
                f"{joint_name}: non-finite reference position"
            )

        if limited:
            physical_lower = source_range[0]
            physical_upper = source_range[1]

            if physical_lower >= physical_upper:
                errors.append(
                    f"{joint_name}: invalid physical position range "
                    f"[{physical_lower}, {physical_upper}]"
                )

            # Canonical HumanoidState and ros2_control positions are
            # relative to the compiled MJCF joint reference.  Runtime
            # position limits must use that same coordinate convention.
            lower = physical_lower - reference_position
            upper = physical_upper - reference_position

            if not (
                math.isfinite(lower)
                and math.isfinite(upper)
                and lower < upper
            ):
                errors.append(
                    f"{joint_name}: invalid controller position range "
                    f"[{lower}, {upper}]"
                )

            urdf_joint_type = "revolute"
            limited_count += 1
        else:
            physical_lower = None
            physical_upper = None
            lower = None
            upper = None
            urdf_joint_type = "continuous"
            continuous_count += 1

        if joint_name in STATE_ONLY_JOINTS:
            interface_class = "state_only"
            state_only_count += 1
        else:
            interface_class = "actuated"
            actuated_count += 1

        output_joints.append(
            {
                "sequence_index":
                    int(source_joint["sequence_index"]),
                "joint_name": joint_name,
                "parent_link":
                    source_joint["parent_link_name"],
                "child_link":
                    source_joint["child_link_name"],
                "urdf_joint_type": urdf_joint_type,
                "origin": {
                    "xyz_m": body_position,
                    "rpy_rad": [0.0, 0.0, 0.0],
                    },

                "axis_xyz": axis,

                "reference_position_rad": {
                    "value_rad": reference_position,
                    "source": "compiled_mjcf_qpos0",
                    },
                "physical_position_limit": {
                    "limited": limited,
                    "lower_rad": physical_lower,
                    "upper_rad": physical_upper,
                    "source": "compiled_mjcf_joint_range",
                    },
                "position_limit": {
                    "limited": limited,
                    "lower_rad": lower,
                    "upper_rad": upper,
                    "source": (
                        "compiled_mjcf_joint_range_minus_reference"
                    ),
                    "coordinate_convention": (
                        "controller_relative_to_mjcf_reference"
                    ),
                    },
                "velocity_limit": {
                    "value_rad_per_second": None,
                    "source": "pending_joint_safety_contract",
                    },
                "effort_limit": {
                    "value_newton_meter": None,
                    "source": "pending_encos_hardware_contract",
                    },
                "interface_class": interface_class,
                "included_in_humanoid_state": True,
                "included_in_tf_joint_state": True,
                "included_in_current_command_vector": interface_class == "actuated",
            }
        )

    if len(output_joints) != EXPECTED_JOINT_COUNT:
        errors.append(
            f"generated {len(output_joints)} joints, "
            f"expected {EXPECTED_JOINT_COUNT}"
        )

    if actuated_count != 23:
        errors.append(
            f"actuated joint count is {actuated_count}, expected 23"
        )

    if state_only_count != 2:
        errors.append(
            f"state-only joint count is {state_only_count}, expected 2"
        )

    output_joints.sort(key=lambda record: record["sequence_index"])

    result = {
        "schema_version": 1,
        "source_topology_contract": str(topology_path),
        "coordinate_conventions": {
            "distance": "meter",
            "angle": "radian",
            "joint_axis_frame": "joint_frame",
            "quaternion_order_in_source": "wxyz",
            "urdf_origin_rotation_representation": "rpy",
            "joint_position": (
                "controller_relative_to_mjcf_reference"
            ),
            "physical_joint_range": "compiled_mjcf_absolute_qpos",
        },
        "conversion_conditions": {
            "all_joint_pivots_at_child_body_origin": True,
            "all_child_body_quaternions_identity": True,
            "direct_origin_conversion_permitted": not errors,
        },
        "summary": {
            "joint_count": len(output_joints),
            "actuated_joint_count": actuated_count,
            "state_only_joint_count": state_only_count,
            "limited_joint_count": limited_count,
            "continuous_joint_count": continuous_count,
            "missing_effort_limit_count": len(output_joints),
            "missing_velocity_limit_count": len(output_joints),
        },
        "joints": output_joints,
        "rules": [
            (
                "Do not invent effort limits before the ENCOS "
                "hardware contract is accepted."
            ),
            (
                "Do not invent velocity limits before the joint "
                "safety contract is accepted."
            ),
            (
                "Preserve all 25 canonical joint names and their "
                "parent-child relationships."
            ),
            (
                "Keep both wrist-yaw joints movable and visible "
                "to robot_state_publisher."
            ),
            (
                "Do not add the two simulation-only toe joints."
            ),
            (
                "Runtime position limits use controller coordinates: "
                "compiled physical range minus MJCF reference."
            ),
        ],
        "errors": errors,
        "valid": not errors,
    }

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        json.dumps(result, indent=2) + "\n",
        encoding="utf-8",
    )

    print("============================================")
    print(" LAYER 03-02.09 URDF JOINT-FRAME CONTRACT")
    print("============================================")
    print(f"Joint count       : {len(output_joints)}")
    print(f"Actuated joints   : {actuated_count}")
    print(f"State-only joints : {state_only_count}")
    print(f"Limited joints    : {limited_count}")
    print(f"Continuous joints : {continuous_count}")
    print()
    print("Effort limits     : pending ENCOS contract")
    print("Velocity limits   : pending safety contract")
    print()

    if errors:
        print("RESULT: FAIL")

        for error in errors:
            print(f"  - {error}")

        raise SystemExit(1)

    print("PASS: canonical URDF joint frames are valid")
    print(f"Output: {output_path}")
    print("============================================")


if __name__ == "__main__":
    main()
