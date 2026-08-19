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

"""Export a read-only structural inventory from a compiled MuJoCo model."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import mujoco


JOINT_TYPE_NAMES = {
    int(mujoco.mjtJoint.mjJNT_FREE): "free",
    int(mujoco.mjtJoint.mjJNT_BALL): "ball",
    int(mujoco.mjtJoint.mjJNT_SLIDE): "slide",
    int(mujoco.mjtJoint.mjJNT_HINGE): "hinge",
}

TRANSMISSION_TYPE_NAMES = {
    int(mujoco.mjtTrn.mjTRN_JOINT): "joint",
    int(mujoco.mjtTrn.mjTRN_JOINTINPARENT): "joint_in_parent",
    int(mujoco.mjtTrn.mjTRN_SLIDERCRANK): "slider_crank",
    int(mujoco.mjtTrn.mjTRN_TENDON): "tendon",
    int(mujoco.mjtTrn.mjTRN_SITE): "site",
    int(mujoco.mjtTrn.mjTRN_BODY): "body",
}


def object_name(
    model: mujoco.MjModel,
    object_type: mujoco.mjtObj,
    object_id: int,
    fallback: str,
) -> str:
    """Return a stable name even when the MuJoCo object is unnamed."""

    name = mujoco.mj_id2name(model, object_type, object_id)
    return name if name else fallback


def vector(values: Any) -> list[float]:
    """Convert a MuJoCo numeric vector into JSON-safe floats."""

    return [float(value) for value in values]


def build_inventory(model_path: Path) -> dict[str, Any]:
    """Compile the MJCF and extract its effective model structure."""

    model = mujoco.MjModel.from_xml_path(str(model_path))

    bodies: list[dict[str, Any]] = []

    for body_id in range(model.nbody):
        body_name = object_name(
            model,
            mujoco.mjtObj.mjOBJ_BODY,
            body_id,
            f"unnamed_body_{body_id}",
        )

        parent_id = int(model.body_parentid[body_id])

        if body_id == 0:
            parent_name = None
        else:
            parent_name = object_name(
                model,
                mujoco.mjtObj.mjOBJ_BODY,
                parent_id,
                f"unnamed_body_{parent_id}",
            )

        bodies.append(
            {
                "id": body_id,
                "name": body_name,
                "parent_id": None if body_id == 0 else parent_id,
                "parent_name": parent_name,
                "position_xyz": vector(model.body_pos[body_id]),
                "quaternion_wxyz": vector(model.body_quat[body_id]),
                "mass_kg": float(model.body_mass[body_id]),
                "principal_inertia": vector(model.body_inertia[body_id]),
            }
        )

    joints: list[dict[str, Any]] = []

    for joint_id in range(model.njnt):
        joint_name = object_name(
            model,
            mujoco.mjtObj.mjOBJ_JOINT,
            joint_id,
            f"unnamed_joint_{joint_id}",
        )

        child_body_id = int(model.jnt_bodyid[joint_id])
        child_body_name = object_name(
            model,
            mujoco.mjtObj.mjOBJ_BODY,
            child_body_id,
            f"unnamed_body_{child_body_id}",
        )

        parent_body_id = int(model.body_parentid[child_body_id])
        parent_body_name = object_name(
            model,
            mujoco.mjtObj.mjOBJ_BODY,
            parent_body_id,
            f"unnamed_body_{parent_body_id}",
        )

        joint_type = JOINT_TYPE_NAMES.get(
            int(model.jnt_type[joint_id]),
            f"unknown_{int(model.jnt_type[joint_id])}",
        )

        joints.append(
            {
                "id": joint_id,
                "name": joint_name,
                "type": joint_type,
                "parent_body_id": parent_body_id,
                "parent_body_name": parent_body_name,
                "child_body_id": child_body_id,
                "child_body_name": child_body_name,
                "position_xyz_in_child_body": vector(
                    model.jnt_pos[joint_id]
                ),
                "axis_xyz": vector(model.jnt_axis[joint_id]),
                "limited": bool(model.jnt_limited[joint_id]),
                "range": vector(model.jnt_range[joint_id]),
                # MuJoCo reports ros2_control hinge positions relative to
                # this compiled reference configuration.  Preserve the
                # reference so downstream contracts can express limits in
                # the same controller coordinate system.
                "reference_position_rad": float(
                    model.qpos0[int(model.jnt_qposadr[joint_id])]
                ),
                "qpos_address": int(model.jnt_qposadr[joint_id]),
                "dof_address": int(model.jnt_dofadr[joint_id]),
            }
        )

    actuators: list[dict[str, Any]] = []
    actuator_target_joint_ids: set[int] = set()

    for actuator_id in range(model.nu):
        actuator_name = object_name(
            model,
            mujoco.mjtObj.mjOBJ_ACTUATOR,
            actuator_id,
            f"unnamed_actuator_{actuator_id}",
        )

        transmission_type_id = int(model.actuator_trntype[actuator_id])
        transmission_type = TRANSMISSION_TYPE_NAMES.get(
            transmission_type_id,
            f"unknown_{transmission_type_id}",
        )

        target_id = int(model.actuator_trnid[actuator_id, 0])
        target_joint_name = None

        if transmission_type_id in {
            int(mujoco.mjtTrn.mjTRN_JOINT),
            int(mujoco.mjtTrn.mjTRN_JOINTINPARENT),
        }:
            actuator_target_joint_ids.add(target_id)
            target_joint_name = object_name(
                model,
                mujoco.mjtObj.mjOBJ_JOINT,
                target_id,
                f"unnamed_joint_{target_id}",
            )

        actuators.append(
            {
                "id": actuator_id,
                "name": actuator_name,
                "transmission_type": transmission_type,
                "target_id": target_id,
                "target_joint_name": target_joint_name,
                "control_range": vector(
                    model.actuator_ctrlrange[actuator_id]
                ),
                "force_range": vector(
                    model.actuator_forcerange[actuator_id]
                ),
            }
        )

    non_free_joints = [
        joint for joint in joints if joint["type"] != "free"
    ]

    free_joints = [
        joint for joint in joints if joint["type"] == "free"
    ]

    actuated_joint_names = [
        joints[joint_id]["name"]
        for joint_id in sorted(actuator_target_joint_ids)
        if 0 <= joint_id < len(joints)
    ]

    unactuated_non_free_joint_names = [
        joint["name"]
        for joint in non_free_joints
        if joint["id"] not in actuator_target_joint_ids
    ]

    return {
        "schema_version": 1,
        "source_model": str(model_path),
        "model_dimensions": {
            "nq": int(model.nq),
            "nv": int(model.nv),
            "nu": int(model.nu),
            "nbody": int(model.nbody),
            "njnt": int(model.njnt),
            "ngeom": int(model.ngeom),
        },
        "summary": {
            "free_joint_count": len(free_joints),
            "non_free_joint_count": len(non_free_joints),
            "actuator_target_joint_count": len(
                actuator_target_joint_ids
            ),
            "unactuated_non_free_joint_count": len(
                unactuated_non_free_joint_names
            ),
            "free_joint_names": [
                joint["name"] for joint in free_joints
            ],
            "actuated_joint_names": actuated_joint_names,
            "unactuated_non_free_joint_names":
                unactuated_non_free_joint_names,
        },
        "bodies": bodies,
        "joints": joints,
        "actuators": actuators,
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Export the canonical ASIMOV MJCF inventory."
    )
    parser.add_argument("model", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()

    model_path = args.model.expanduser().resolve()
    output_path = args.output.expanduser().resolve()

    if not model_path.is_file():
        raise SystemExit(f"FAIL: model not found: {model_path}")

    inventory = build_inventory(model_path)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        json.dumps(inventory, indent=2) + "\n",
        encoding="utf-8",
    )

    dimensions = inventory["model_dimensions"]
    summary = inventory["summary"]

    print("============================================")
    print(" LAYER 03-02.05 MJCF INVENTORY")
    print("============================================")
    print(f"Source : {model_path}")
    print(f"Output : {output_path}")
    print(
        "Dimensions: "
        f"nq={dimensions['nq']} "
        f"nv={dimensions['nv']} "
        f"nu={dimensions['nu']} "
        f"nbody={dimensions['nbody']} "
        f"njnt={dimensions['njnt']} "
        f"ngeom={dimensions['ngeom']}"
    )
    print(
        "Joint classes: "
        f"free={summary['free_joint_count']} "
        f"non_free={summary['non_free_joint_count']} "
        f"actuated_targets="
        f"{summary['actuator_target_joint_count']} "
        f"unactuated_non_free="
        f"{summary['unactuated_non_free_joint_count']}"
    )

    print()
    print("Unactuated non-free joints:")

    for name in summary["unactuated_non_free_joint_names"]:
        print(f"  - {name}")

    print()
    print("PASS: MJCF kinematic inventory generated")
    print("============================================")


if __name__ == "__main__":
    main()
