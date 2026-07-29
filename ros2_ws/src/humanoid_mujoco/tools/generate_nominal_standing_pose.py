#!/usr/bin/env python3

"""
Generate and validate the ASIMOV v1 canonical joint-mapping contract.

Inputs
------
1. Canonical MuJoCo model:
   humanoid_mujoco/models/asimo/xmls/asimov_integration.xml

2. ROS 2 safe-effort-controller configuration:
   humanoid_mujoco/config/safe_effort_controller.yaml

Outputs
-------
humanoid_control/config/nominal_standing_pose.yaml

The generated contract contains:

- the authoritative 25-joint logical order;
- each joint's MuJoCo qpos and qvel addresses;
- the 23-joint MuJoCo actuator order;
- the 23-joint ROS controller order;
- mapping permutations between actuator and controller order;
- the two passive wrist-yaw joints;
- the nominal standing vector derived from model.qpos0;
- source-file SHA-256 hashes for stale-contract detection.

Safety assumptions
------------------
- left_toe_joint and right_toe_joint are MJCF-only passive joints and are
  deliberately excluded from the 25-joint HumanoidState contract.
- left_wrist_yaw_joint and right_wrist_yaw_joint are logical state joints but
  have no MuJoCo actuators in the current model.
- the model must be the normal unconstrained floating-base model with neq=0.
- no controller is activated by this script.
"""

from __future__ import annotations

import argparse
from datetime import datetime
import hashlib
import math
from pathlib import Path
import shutil
from typing import Any

import mujoco
import yaml


MODEL_PATH = Path(
    "/home/member1/robot_project/humanoid_robot/ros2_ws/src/"
    "humanoid_mujoco/models/asimo/xmls/asimov_integration.xml"
)

CONTROLLER_CONFIG_PATH = Path(
    "/home/member1/robot_project/humanoid_robot/ros2_ws/src/"
    "humanoid_mujoco/config/safe_effort_controller.yaml"
)

OUTPUT_PATH = Path(
    "/home/member1/robot_project/humanoid_robot/ros2_ws/src/"
    "humanoid_control/config/nominal_standing_pose.yaml"
)

CANONICAL_JOINT_NAMES = [
    "left_hip_pitch_joint",
    "left_hip_roll_joint",
    "left_hip_yaw_joint",
    "left_knee_joint",
    "left_ankle_pitch_joint",
    "left_ankle_roll_joint",

    "right_hip_pitch_joint",
    "right_hip_roll_joint",
    "right_hip_yaw_joint",
    "right_knee_joint",
    "right_ankle_pitch_joint",
    "right_ankle_roll_joint",

    "waist_yaw_joint",

    "neck_yaw_joint",
    "neck_pitch_joint",

    "right_shoulder_pitch_joint",
    "right_shoulder_roll_joint",
    "right_shoulder_yaw_joint",
    "right_elbow_joint",
    "right_wrist_yaw_joint",

    "left_shoulder_pitch_joint",
    "left_shoulder_roll_joint",
    "left_shoulder_yaw_joint",
    "left_elbow_joint",
    "left_wrist_yaw_joint",
]

EXPECTED_PASSIVE_JOINT_NAMES = {
    "left_wrist_yaw_joint",
    "right_wrist_yaw_joint",
}

EXCLUDED_MJCF_JOINT_NAMES = {
    "left_toe_joint",
    "right_toe_joint",
}


def sha256_file(path: Path) -> str:
    """Return the SHA-256 fingerprint of one source file."""

    digest = hashlib.sha256()

    with path.open("rb") as input_file:
        for block in iter(
            lambda: input_file.read(1024 * 1024),
            b"",
        ):
            digest.update(block)

    return digest.hexdigest()


def collect_joint_lists(
    value: Any,
    path: tuple[str, ...] = (),
) -> list[tuple[tuple[str, ...], list[str]]]:
    """Recursively collect YAML lists stored under a key named 'joints'."""

    results: list[
        tuple[
            tuple[str, ...],
            list[str],
        ]
    ] = []

    if isinstance(value, dict):
        for key, child in value.items():
            child_path = path + (str(key),)

            if (
                str(key) == "joints"
                and isinstance(child, list)
            ):
                results.append(
                    (
                        child_path,
                        [
                            str(item)
                            for item in child
                        ],
                    )
                )

            results.extend(
                collect_joint_lists(
                    child,
                    child_path,
                )
            )

    elif isinstance(value, list):
        for index, child in enumerate(value):
            results.extend(
                collect_joint_lists(
                    child,
                    path + (str(index),),
                )
            )

    return results


def load_safe_effort_controller_joints() -> list[str]:
    """Load the unique safe-effort-controller joint list."""

    if not CONTROLLER_CONFIG_PATH.is_file():
        raise RuntimeError(
            "Controller configuration is missing: "
            f"{CONTROLLER_CONFIG_PATH}"
        )

    configuration = yaml.safe_load(
        CONTROLLER_CONFIG_PATH.read_text(
            encoding="utf-8"
        )
    )

    all_joint_lists = collect_joint_lists(
        configuration
    )

    matching_lists = {
        tuple(joint_names)
        for path, joint_names in all_joint_lists
        if any(
            "safe_effort_controller" in path_component
            for path_component in path
        )
    }

    if len(matching_lists) != 1:
        diagnostic = [
            {
                "path": "/".join(path),
                "joints": joint_names,
            }
            for path, joint_names in all_joint_lists
        ]

        raise RuntimeError(
            "Expected one unique safe_effort_controller "
            "joint list. Found candidates: "
            f"{diagnostic}"
        )

    return list(
        next(iter(matching_lists))
    )


def build_contract() -> dict[str, Any]:
    """Build the complete mapping contract from current source files."""

    if len(CANONICAL_JOINT_NAMES) != 25:
        raise RuntimeError(
            "The canonical logical joint list must contain "
            f"25 joints, found {len(CANONICAL_JOINT_NAMES)}"
        )

    if (
        len(CANONICAL_JOINT_NAMES)
        != len(set(CANONICAL_JOINT_NAMES))
    ):
        raise RuntimeError(
            "The canonical logical joint list contains duplicates"
        )

    if not MODEL_PATH.is_file():
        raise RuntimeError(
            f"Canonical MJCF is missing: {MODEL_PATH}"
        )

    model = mujoco.MjModel.from_xml_path(
        str(MODEL_PATH)
    )

    if int(model.nq) != 34:
        raise RuntimeError(
            f"Expected nq=34, found {model.nq}"
        )

    if int(model.nv) != 33:
        raise RuntimeError(
            f"Expected nv=33, found {model.nv}"
        )

    if int(model.nu) != 23:
        raise RuntimeError(
            f"Expected nu=23, found {model.nu}"
        )

    if int(model.neq) != 0:
        raise RuntimeError(
            "The Section 05-06.16 temporary fixture is still "
            f"present: neq={model.neq}"
        )

    scalar_joint_types = {
        int(mujoco.mjtJoint.mjJNT_HINGE),
        int(mujoco.mjtJoint.mjJNT_SLIDE),
    }

    # Raw MuJoCo qpos0 values include each hinge joint's MJCF
    # reference offset. The ROS controller interface reports displacement
    # relative to that reference configuration, so qpos0 corresponds to
    # controller position zero.
    nominal_position_by_joint: dict[str, float] = {}
    controller_nominal_position_by_joint: dict[str, float] = {}

    qpos_address_by_joint: dict[str, int] = {}
    qvel_address_by_joint: dict[str, int] = {}
    joint_limit_by_joint: dict[
        str,
        tuple[bool, float | None, float | None],
    ] = {}

    for joint_name in CANONICAL_JOINT_NAMES:
        joint_id = mujoco.mj_name2id(
            model,
            mujoco.mjtObj.mjOBJ_JOINT,
            joint_name,
        )

        if joint_id < 0:
            raise RuntimeError(
                f"Canonical MJCF joint is missing: {joint_name}"
            )

        joint_type = int(
            model.jnt_type[joint_id]
        )

        if joint_type not in scalar_joint_types:
            raise RuntimeError(
                f"Canonical joint is not scalar: {joint_name}"
            )

        qpos_address = int(
            model.jnt_qposadr[joint_id]
        )

        qvel_address = int(
            model.jnt_dofadr[joint_id]
        )

        nominal_position = float(
            model.qpos0[qpos_address]
        )

        if not math.isfinite(nominal_position):
            raise RuntimeError(
                f"Non-finite qpos0 value for {joint_name}"
            )

        limited = bool(
            model.jnt_limited[joint_id]
        )

        lower_limit: float | None = None
        upper_limit: float | None = None

        if limited:
            lower_limit = float(
                model.jnt_range[joint_id, 0]
            )

            upper_limit = float(
                model.jnt_range[joint_id, 1]
            )

            if nominal_position < lower_limit - 1.0e-9:
                raise RuntimeError(
                    f"Nominal position is below the lower limit: "
                    f"{joint_name}"
                )

            if nominal_position > upper_limit + 1.0e-9:
                raise RuntimeError(
                    f"Nominal position is above the upper limit: "
                    f"{joint_name}"
                )

        nominal_position_by_joint[
            joint_name
        ] = nominal_position

        controller_nominal_position_by_joint[
            joint_name
        ] = 0.0

        qpos_address_by_joint[
            joint_name
        ] = qpos_address

        qvel_address_by_joint[
            joint_name
        ] = qvel_address

        joint_limit_by_joint[
            joint_name
        ] = (
            limited,
            lower_limit,
            upper_limit,
        )

    # Verify the two toe joints exist but remain outside the canonical map.
    for excluded_joint_name in EXCLUDED_MJCF_JOINT_NAMES:
        excluded_joint_id = mujoco.mj_name2id(
            model,
            mujoco.mjtObj.mjOBJ_JOINT,
            excluded_joint_name,
        )

        if excluded_joint_id < 0:
            raise RuntimeError(
                f"Expected MJCF-only joint is missing: "
                f"{excluded_joint_name}"
            )

        if excluded_joint_name in CANONICAL_JOINT_NAMES:
            raise RuntimeError(
                f"MJCF-only toe joint entered the canonical map: "
                f"{excluded_joint_name}"
            )

    actuator_joint_names: list[str] = []
    actuator_names: list[str] = []

    for actuator_index in range(int(model.nu)):
        transmission_type = int(
            model.actuator_trntype[
                actuator_index
            ]
        )

        if transmission_type != int(
            mujoco.mjtTrn.mjTRN_JOINT
        ):
            raise RuntimeError(
                "Expected a joint-transmission actuator at "
                f"index {actuator_index}"
            )

        joint_id = int(
            model.actuator_trnid[
                actuator_index,
                0,
            ]
        )

        if joint_id < 0:
            raise RuntimeError(
                f"Actuator {actuator_index} has no joint target"
            )

        joint_name = mujoco.mj_id2name(
            model,
            mujoco.mjtObj.mjOBJ_JOINT,
            joint_id,
        )

        actuator_name = mujoco.mj_id2name(
            model,
            mujoco.mjtObj.mjOBJ_ACTUATOR,
            actuator_index,
        )

        if not joint_name:
            raise RuntimeError(
                f"Actuator {actuator_index} targets an unnamed joint"
            )

        if joint_name not in CANONICAL_JOINT_NAMES:
            raise RuntimeError(
                "Actuator targets a noncanonical joint: "
                f"actuator={actuator_name}, joint={joint_name}"
            )

        if joint_name in actuator_joint_names:
            raise RuntimeError(
                f"Multiple actuators target {joint_name}"
            )

        actuator_joint_names.append(
            str(joint_name)
        )

        actuator_names.append(
            actuator_name
            or f"actuator_{actuator_index}"
        )

    expected_actuated_joint_names = (
        set(CANONICAL_JOINT_NAMES)
        - EXPECTED_PASSIVE_JOINT_NAMES
    )

    if len(actuator_joint_names) != 23:
        raise RuntimeError(
            "Expected 23 actuated canonical joints, "
            f"found {len(actuator_joint_names)}"
        )

    if set(actuator_joint_names) != expected_actuated_joint_names:
        raise RuntimeError(
            "MuJoCo actuator coverage does not match the expected "
            "23-joint set. "
            f"missing={sorted(expected_actuated_joint_names - set(actuator_joint_names))}, "
            f"unexpected={sorted(set(actuator_joint_names) - expected_actuated_joint_names)}"
        )

    controller_joint_names = (
        load_safe_effort_controller_joints()
    )

    if len(controller_joint_names) != 23:
        raise RuntimeError(
            "safe_effort_controller must contain 23 joints, "
            f"found {len(controller_joint_names)}"
        )

    if len(controller_joint_names) != len(
        set(controller_joint_names)
    ):
        raise RuntimeError(
            "safe_effort_controller joint list contains duplicates"
        )

    if set(controller_joint_names) != expected_actuated_joint_names:
        raise RuntimeError(
            "safe_effort_controller coverage does not match the "
            "MuJoCo actuator set. "
            f"missing={sorted(expected_actuated_joint_names - set(controller_joint_names))}, "
            f"unexpected={sorted(set(controller_joint_names) - expected_actuated_joint_names)}"
        )

    actuator_index_by_joint = {
        joint_name: actuator_index
        for actuator_index, joint_name
        in enumerate(actuator_joint_names)
    }

    controller_index_by_joint = {
        joint_name: controller_index
        for controller_index, joint_name
        in enumerate(controller_joint_names)
    }

    controller_to_actuator_index = [
        actuator_index_by_joint[joint_name]
        for joint_name in controller_joint_names
    ]

    actuator_to_controller_index = [
        controller_index_by_joint[joint_name]
        for joint_name in actuator_joint_names
    ]

    joint_records: list[dict[str, Any]] = []

    for canonical_index, joint_name in enumerate(
        CANONICAL_JOINT_NAMES
    ):
        limited, lower_limit, upper_limit = (
            joint_limit_by_joint[
                joint_name
            ]
        )

        joint_records.append(
            {
                "name": joint_name,
                "canonical_index": canonical_index,
                "qpos_address": qpos_address_by_joint[
                    joint_name
                ],
                "qvel_address": qvel_address_by_joint[
                    joint_name
                ],
                "nominal_position_rad": (
                    controller_nominal_position_by_joint[
                        joint_name
                    ]
                ),
                "model_qpos0_position_rad": nominal_position_by_joint[
                    joint_name
                ],
                "limited": limited,
                "lower_limit_rad": lower_limit,
                "upper_limit_rad": upper_limit,
                "passive": (
                    joint_name
                    in EXPECTED_PASSIVE_JOINT_NAMES
                ),
                "actuator_index": actuator_index_by_joint.get(
                    joint_name
                ),
                "controller_index": controller_index_by_joint.get(
                    joint_name
                ),
            }
        )

    contract: dict[str, Any] = {
        "section_05_06_17": {
            "schema_version": 2,
            "robot_model": "ASIMOV v1",
            "logical_joint_count": 25,
            "actuated_joint_count": 23,
            "passive_logical_joint_count": 2,
            "excluded_mjcf_joint_names": sorted(
                EXCLUDED_MJCF_JOINT_NAMES
            ),
            "source_files": {
                "mujoco_model": str(MODEL_PATH),
                "mujoco_model_sha256": sha256_file(
                    MODEL_PATH
                ),
                "controller_configuration": str(
                    CONTROLLER_CONFIG_PATH
                ),
                "controller_configuration_sha256": sha256_file(
                    CONTROLLER_CONFIG_PATH
                ),
            },
            "model_dimensions": {
                "nq": int(model.nq),
                "nv": int(model.nv),
                "nu": int(model.nu),
                "neq": int(model.neq),
            },
            "floating_base_qpos0": [
                float(value)
                for value in model.qpos0[:7]
            ],
            "full_model_qpos0": [
                float(value)
                for value in model.qpos0
            ],
            "canonical_joint_names": list(
                CANONICAL_JOINT_NAMES
            ),
            "joint_position_coordinate_convention": (
                "ROS controller positions are relative to the "
                "MJCF qpos0/reference configuration"
            ),
            "nominal_joint_positions_rad": [
                controller_nominal_position_by_joint[
                    joint_name
                ]
                for joint_name in CANONICAL_JOINT_NAMES
            ],
            "model_qpos0_joint_positions_rad": [
                nominal_position_by_joint[
                    joint_name
                ]
                for joint_name in CANONICAL_JOINT_NAMES
            ],
            "passive_joint_names": sorted(
                EXPECTED_PASSIVE_JOINT_NAMES
            ),
            "mujoco_actuator_names": actuator_names,
            "mujoco_actuator_joint_names": actuator_joint_names,
            "nominal_actuator_positions_rad": [
                controller_nominal_position_by_joint[
                    joint_name
                ]
                for joint_name in actuator_joint_names
            ],
            "controller_joint_names": controller_joint_names,
            "nominal_controller_positions_rad": [
                controller_nominal_position_by_joint[
                    joint_name
                ]
                for joint_name in controller_joint_names
            ],
            "controller_to_actuator_index": (
                controller_to_actuator_index
            ),
            "actuator_to_controller_index": (
                actuator_to_controller_index
            ),
            "joints": joint_records,
        }
    }

    return contract


def write_contract(
    contract: dict[str, Any],
) -> None:
    """Write the mapping contract with an automatic backup."""

    OUTPUT_PATH.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    if OUTPUT_PATH.exists():
        backup_path = OUTPUT_PATH.with_name(
            OUTPUT_PATH.name
            + ".before_section_05_06_17_"
            + datetime.now().strftime(
                "%Y%m%d_%H%M%S"
            )
        )

        shutil.copy2(
            OUTPUT_PATH,
            backup_path,
        )

        print(
            f"PASS: Existing contract backed up: "
            f"{backup_path}"
        )

    OUTPUT_PATH.write_text(
        yaml.safe_dump(
            contract,
            sort_keys=False,
            allow_unicode=True,
        ),
        encoding="utf-8",
    )

    print(
        f"PASS: Nominal standing contract written: "
        f"{OUTPUT_PATH}"
    )


def validate_existing_contract(
    expected_contract: dict[str, Any],
) -> None:
    """Verify that the stored YAML exactly matches current sources."""

    if not OUTPUT_PATH.is_file():
        raise RuntimeError(
            f"Nominal standing contract is missing: {OUTPUT_PATH}"
        )

    actual_contract = yaml.safe_load(
        OUTPUT_PATH.read_text(
            encoding="utf-8"
        )
    )

    if actual_contract != expected_contract:
        raise RuntimeError(
            "Stored nominal standing contract is stale or inconsistent "
            "with the current MJCF/controller configuration"
        )

    print(
        "PASS: Stored nominal standing contract exactly matches "
        "the current model and controller configuration"
    )


def print_mapping_summary(
    contract: dict[str, Any],
) -> None:
    """Print the canonical mapping table for human review."""

    section = contract[
        "section_05_06_17"
    ]

    print()
    print("ASIMOV v1 canonical joint mapping")
    print("=" * 118)

    print(
        "idx  joint name"
        "                              nominal(rad)"
        "   qpos  qvel"
        "   actuator  controller  mode"
    )

    print("-" * 118)

    for joint in section["joints"]:
        actuator_index = joint[
            "actuator_index"
        ]

        controller_index = joint[
            "controller_index"
        ]

        actuator_text = (
            "-"
            if actuator_index is None
            else str(actuator_index)
        )

        controller_text = (
            "-"
            if controller_index is None
            else str(controller_index)
        )

        mode = (
            "passive"
            if joint["passive"]
            else "actuated"
        )

        print(
            f"{joint['canonical_index']:>3}  "
            f"{joint['name']:<38}"
            f"{joint['nominal_position_rad']:>13.8f}"
            f"{joint['qpos_address']:>7}"
            f"{joint['qvel_address']:>6}"
            f"{actuator_text:>11}"
            f"{controller_text:>12}"
            f"  {mode}"
        )

    print("=" * 118)

    print(
        "PASS: 25 canonical logical joints validated"
    )

    print(
        "PASS: 23 MuJoCo actuator mappings validated"
    )

    print(
        "PASS: 23 safe-effort-controller mappings validated"
    )

    print(
        "PASS: Passive logical joints are exactly "
        "left_wrist_yaw_joint and right_wrist_yaw_joint"
    )

    print(
        "PASS: left_toe_joint and right_toe_joint are excluded "
        "from the canonical contract"
    )


def main() -> None:
    """Generate or validate the nominal standing contract."""

    parser = argparse.ArgumentParser()

    operation_group = parser.add_mutually_exclusive_group(
        required=True
    )

    operation_group.add_argument(
        "--write",
        action="store_true",
        help="Generate and write the current contract.",
    )

    operation_group.add_argument(
        "--check-only",
        action="store_true",
        help="Validate the existing contract without modifying it.",
    )

    arguments = parser.parse_args()

    contract = build_contract()

    if arguments.write:
        write_contract(
            contract
        )

    validate_existing_contract(
        contract
    )

    print_mapping_summary(
        contract
    )

    print()
    print(
        "PASS: Section 05-06.17 canonical joint mapping "
        "and nominal standing vector accepted"
    )


if __name__ == "__main__":
    main()
