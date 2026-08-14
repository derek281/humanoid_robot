#!/usr/bin/env python3

"""Generate the canonical MuJoCo-to-ROS joint mapping.

Inputs
------
--mjcf:
    Canonical MuJoCo model.

--json-output:
    Persistent machine-readable joint map.

--csv-output:
    Human-readable tabular joint map.

--report:
    Validation report for this generation run.

Mapping policy
--------------
The current MuJoCo model has 27 hinge joints.

The current physical-hardware baseline contains 23 commanded DOFs:

- 12 leg joints;
- 8 arm joints;
- 2 neck joints;
- 1 waist joint.

The MuJoCo toe joints remain simulation-passive.

The MuJoCo wrist-yaw joints remain optional/reserved because the current
23-DOF architecture does not include them in the baseline command vector.

All 27 hinge joints remain visible in the ROS JointState message.

Safety
------
This script reads the canonical MJCF but never modifies it.
The canonical checksum is recorded before and after generation.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

import mujoco


EXPECTED_MUJOCO_VERSION = "3.4.0"


# ---------------------------------------------------------------------
# Current 23-DOF physical-hardware baseline.
#
# The sequence below is not used as the final command order directly.
# Hardware command indices are assigned in compiled MuJoCo joint order.
# This set only identifies which joints belong to the baseline.
# ---------------------------------------------------------------------

HARDWARE_BASELINE_JOINTS = {
    # Left leg: 6 DOFs
    "left_hip_pitch_joint",
    "left_hip_roll_joint",
    "left_hip_yaw_joint",
    "left_knee_joint",
    "left_ankle_pitch_joint",
    "left_ankle_roll_joint",

    # Right leg: 6 DOFs
    "right_hip_pitch_joint",
    "right_hip_roll_joint",
    "right_hip_yaw_joint",
    "right_knee_joint",
    "right_ankle_pitch_joint",
    "right_ankle_roll_joint",

    # Waist: 1 DOF
    "waist_yaw_joint",

    # Head: 2 DOFs
    "neck_yaw_joint",
    "neck_pitch_joint",

    # Right arm: 4 DOFs
    "right_shoulder_pitch_joint",
    "right_shoulder_roll_joint",
    "right_shoulder_yaw_joint",
    "right_elbow_joint",

    # Left arm: 4 DOFs
    "left_shoulder_pitch_joint",
    "left_shoulder_roll_joint",
    "left_shoulder_yaw_joint",
    "left_elbow_joint",
}


# ---------------------------------------------------------------------
# Joints that exist in simulation but are not part of the 23-DOF
# hardware command vector.
# ---------------------------------------------------------------------

PASSIVE_SIMULATION_JOINTS = {
    "left_toe_joint",
    "right_toe_joint",
}


# ---------------------------------------------------------------------
# Wrist-yaw joints are preserved and published, but not currently
# assigned a 23-DOF hardware command index.
#
# This policy can be revised later if wrist-yaw actuators are included
# in the final physical robot architecture.
# ---------------------------------------------------------------------

OPTIONAL_RESERVED_JOINTS = {
    "left_wrist_yaw_joint",
    "right_wrist_yaw_joint",
}


def sha256_file(path: Path) -> str:
    """Calculate one file's SHA-256 checksum."""

    digest = hashlib.sha256()

    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)

    return digest.hexdigest()


def object_name(
    model: mujoco.MjModel,
    object_type: mujoco.mjtObj,
    object_id: int,
) -> str:
    """Return a compiled MuJoCo object name."""

    value = mujoco.mj_id2name(
        model,
        object_type,
        int(object_id),
    )

    return value or ""


def classify_group(joint_name: str) -> str:
    """Classify a joint by humanoid body region."""

    if joint_name.startswith("left_hip_"):
        return "left_leg"

    if joint_name.startswith("left_knee"):
        return "left_leg"

    if joint_name.startswith("left_ankle_"):
        return "left_leg"

    if joint_name == "left_toe_joint":
        return "left_foot"

    if joint_name.startswith("right_hip_"):
        return "right_leg"

    if joint_name.startswith("right_knee"):
        return "right_leg"

    if joint_name.startswith("right_ankle_"):
        return "right_leg"

    if joint_name == "right_toe_joint":
        return "right_foot"

    if joint_name == "waist_yaw_joint":
        return "waist"

    if joint_name.startswith("neck_"):
        return "head"

    if joint_name.startswith("left_shoulder_"):
        return "left_arm"

    if joint_name == "left_elbow_joint":
        return "left_arm"

    if joint_name == "left_wrist_yaw_joint":
        return "left_wrist"

    if joint_name.startswith("right_shoulder_"):
        return "right_arm"

    if joint_name == "right_elbow_joint":
        return "right_arm"

    if joint_name == "right_wrist_yaw_joint":
        return "right_wrist"

    return "unclassified"


def classify_policy(joint_name: str) -> str:
    """Return the current actuation policy for one hinge joint."""

    if joint_name in HARDWARE_BASELINE_JOINTS:
        return "hardware_baseline_23dof"

    if joint_name in PASSIVE_SIMULATION_JOINTS:
        return "simulation_passive"

    if joint_name in OPTIONAL_RESERVED_JOINTS:
        return "optional_reserved"

    return "unmapped"


def write_csv(
    output_path: Path,
    rows: list[dict[str, Any]],
) -> None:
    """Write the joint map as a CSV file."""

    fieldnames = [
        "ros_joint_state_index",
        "ros_joint_name",
        "functional_group",
        "actuation_policy",
        "hardware_command_index",
        "mujoco_joint_id",
        "mujoco_joint_type",
        "mujoco_body_id",
        "mujoco_body_name",
        "mujoco_qpos_index",
        "mujoco_qvel_index",
        "joint_limited",
        "joint_range_min",
        "joint_range_max",
    ]

    output_path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    with output_path.open(
        "w",
        encoding="utf-8",
        newline="",
    ) as stream:
        writer = csv.DictWriter(
            stream,
            fieldnames=fieldnames,
        )

        writer.writeheader()
        writer.writerows(rows)


def main() -> int:
    """Compile the model and generate the joint map."""

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--mjcf",
        required=True,
        type=Path,
        help="Canonical MuJoCo MJCF path.",
    )

    parser.add_argument(
        "--json-output",
        required=True,
        type=Path,
        help="Persistent JSON mapping output.",
    )

    parser.add_argument(
        "--csv-output",
        required=True,
        type=Path,
        help="Persistent CSV mapping output.",
    )

    parser.add_argument(
        "--report",
        required=True,
        type=Path,
        help="Per-run JSON validation report.",
    )

    args = parser.parse_args()

    mjcf_path = args.mjcf.expanduser().resolve()
    json_output = args.json_output.expanduser().resolve()
    csv_output = args.csv_output.expanduser().resolve()
    report_path = args.report.expanduser().resolve()

    print("=" * 76)
    print("Layer 00 — Component 00-06.10")
    print("MuJoCo-to-ROS Joint Mapping Generation")
    print("=" * 76)

    print("Python:", sys.executable)
    print("MuJoCo Python:", mujoco.__version__)
    print("MuJoCo native:", mujoco.mj_versionString())
    print("MJCF:", mjcf_path)

    # -----------------------------------------------------------------
    # Verify runtime and source model.
    # -----------------------------------------------------------------

    if mujoco.__version__ != EXPECTED_MUJOCO_VERSION:
        raise RuntimeError(
            f"Expected MuJoCo {EXPECTED_MUJOCO_VERSION}, "
            f"found {mujoco.__version__}"
        )

    if mujoco.mj_versionString() != EXPECTED_MUJOCO_VERSION:
        raise RuntimeError(
            f"Expected native MuJoCo {EXPECTED_MUJOCO_VERSION}, "
            f"found {mujoco.mj_versionString()}"
        )

    if not mjcf_path.is_file():
        raise FileNotFoundError(
            f"Canonical MJCF does not exist: {mjcf_path}"
        )

    checksum_before = sha256_file(mjcf_path)

    # Compile the canonical model. Compiled IDs and addresses become the
    # authoritative MuJoCo coordinate ordering.
    model = mujoco.MjModel.from_xml_path(str(mjcf_path))

    # -----------------------------------------------------------------
    # Validate the floating-base joint separately.
    # -----------------------------------------------------------------

    floating_base_id = mujoco.mj_name2id(
        model,
        mujoco.mjtObj.mjOBJ_JOINT,
        "floating_base",
    )

    if floating_base_id < 0:
        raise RuntimeError(
            "Required floating_base joint was not found."
        )

    if (
        int(model.jnt_type[floating_base_id])
        != int(mujoco.mjtJoint.mjJNT_FREE)
    ):
        raise RuntimeError(
            "floating_base is not a MuJoCo free joint."
        )

    # -----------------------------------------------------------------
    # Generate mappings for the 27 scalar hinge joints.
    #
    # The free joint is not included in ROS JointState.name because the
    # floating-base pose will later be represented through odometry and TF.
    # -----------------------------------------------------------------

    rows: list[dict[str, Any]] = []

    hardware_command_index = 0

    for joint_id in range(model.njnt):
        joint_type = mujoco.mjtJoint(
            int(model.jnt_type[joint_id])
        )

        # Skip the 6-DOF free joint. It is mapped separately to odometry/TF.
        if joint_type == mujoco.mjtJoint.mjJNT_FREE:
            continue

        if joint_type != mujoco.mjtJoint.mjJNT_HINGE:
            raise RuntimeError(
                "Unexpected non-hinge scalar joint found: "
                f"joint ID {joint_id}, type {joint_type.name}"
            )

        joint_name = object_name(
            model,
            mujoco.mjtObj.mjOBJ_JOINT,
            joint_id,
        )

        body_id = int(model.jnt_bodyid[joint_id])

        body_name = object_name(
            model,
            mujoco.mjtObj.mjOBJ_BODY,
            body_id,
        )

        qpos_index = int(model.jnt_qposadr[joint_id])
        qvel_index = int(model.jnt_dofadr[joint_id])

        policy = classify_policy(joint_name)
        group = classify_group(joint_name)

        # Assign a contiguous hardware command index only to the current
        # physical 23-DOF baseline.
        if policy == "hardware_baseline_23dof":
            assigned_hardware_index: int | None = (
                hardware_command_index
            )
            hardware_command_index += 1
        else:
            assigned_hardware_index = None

        limited = bool(model.jnt_limited[joint_id])
        joint_range = model.jnt_range[joint_id]

        rows.append(
            {
                # ROS JointState arrays use this complete 27-joint order.
                "ros_joint_state_index": len(rows),

                # Current policy keeps ROS and MJCF joint names identical.
                "ros_joint_name": joint_name,

                "functional_group": group,
                "actuation_policy": policy,

                # Null for passive or optional joints.
                "hardware_command_index": (
                    assigned_hardware_index
                ),

                # Compiled MuJoCo identifiers and coordinate addresses.
                "mujoco_joint_id": int(joint_id),
                "mujoco_joint_type": joint_type.name,
                "mujoco_body_id": body_id,
                "mujoco_body_name": body_name,
                "mujoco_qpos_index": qpos_index,
                "mujoco_qvel_index": qvel_index,

                # Joint-limit information is retained for later command
                # validation and actuator generation.
                "joint_limited": limited,
                "joint_range_min": float(joint_range[0]),
                "joint_range_max": float(joint_range[1]),
            }
        )

    # -----------------------------------------------------------------
    # Validate mapping completeness.
    # -----------------------------------------------------------------

    compiled_joint_names = {
        row["ros_joint_name"]
        for row in rows
    }

    expected_all_names = (
        HARDWARE_BASELINE_JOINTS
        | PASSIVE_SIMULATION_JOINTS
        | OPTIONAL_RESERVED_JOINTS
    )

    missing_expected_names = sorted(
        expected_all_names - compiled_joint_names
    )

    unexpected_compiled_names = sorted(
        compiled_joint_names - expected_all_names
    )

    unmapped_rows = [
        row["ros_joint_name"]
        for row in rows
        if row["actuation_policy"] == "unmapped"
    ]

    duplicate_ros_names = sorted(
        {
            name
            for name in compiled_joint_names
            if sum(
                row["ros_joint_name"] == name
                for row in rows
            )
            > 1
        }
    )

    hardware_rows = [
        row
        for row in rows
        if row["actuation_policy"]
        == "hardware_baseline_23dof"
    ]

    passive_rows = [
        row
        for row in rows
        if row["actuation_policy"]
        == "simulation_passive"
    ]

    optional_rows = [
        row
        for row in rows
        if row["actuation_policy"]
        == "optional_reserved"
    ]

    # Hinge qpos addresses should occupy indices 7 through 33.
    expected_qpos_indices = list(range(7, 34))
    actual_qpos_indices = [
        row["mujoco_qpos_index"]
        for row in rows
    ]

    # Hinge qvel addresses should occupy indices 6 through 32.
    expected_qvel_indices = list(range(6, 33))
    actual_qvel_indices = [
        row["mujoco_qvel_index"]
        for row in rows
    ]

    checks = {
        "one_floating_base_joint": (
            floating_base_id == 0
        ),
        "total_hinge_joint_count_27": (
            len(rows) == 27
        ),
        "hardware_baseline_count_23": (
            len(hardware_rows) == 23
        ),
        "passive_toe_count_2": (
            len(passive_rows) == 2
        ),
        "optional_wrist_count_2": (
            len(optional_rows) == 2
        ),
        "all_expected_joint_names_found": (
            not missing_expected_names
        ),
        "no_unexpected_joint_names": (
            not unexpected_compiled_names
        ),
        "no_unmapped_joints": (
            not unmapped_rows
        ),
        "no_duplicate_ros_joint_names": (
            not duplicate_ros_names
        ),
        "hardware_indices_contiguous": (
            [
                row["hardware_command_index"]
                for row in hardware_rows
            ]
            == list(range(23))
        ),
        "joint_state_indices_contiguous": (
            [
                row["ros_joint_state_index"]
                for row in rows
            ]
            == list(range(27))
        ),
        "qpos_indices_contiguous": (
            actual_qpos_indices == expected_qpos_indices
        ),
        "qvel_indices_contiguous": (
            actual_qvel_indices == expected_qvel_indices
        ),
    }

    checksum_after = sha256_file(mjcf_path)

    checks["canonical_mjcf_unchanged"] = (
        checksum_before == checksum_after
    )

    status = (
        "passed"
        if all(checks.values())
        else "failed"
    )

    mapping = {
        "schema_version": 1,
        "status": status,
        "section": "00-06.10",
        "mujoco_version": EXPECTED_MUJOCO_VERSION,
        "canonical_mjcf": str(mjcf_path),
        "canonical_mjcf_sha256": checksum_before,

        "mapping_policy": {
            "ros_joint_state_joint_count": 27,
            "hardware_baseline_dof_count": 23,
            "simulation_passive_joint_count": 2,
            "optional_reserved_joint_count": 2,
            "floating_base_transport": (
                "ROS odometry and TF; not sensor_msgs/JointState"
            ),
            "decision_note": (
                "Wrist-yaw joints are reserved because the current "
                "hardware baseline is 23 DOF. Revisit this policy if "
                "wrist-yaw actuators are included in final hardware."
            ),
        },

        "floating_base": {
            "mujoco_joint_id": int(floating_base_id),
            "joint_name": "floating_base",
            "qpos_start": int(
                model.jnt_qposadr[floating_base_id]
            ),
            "qpos_width": 7,
            "qvel_start": int(
                model.jnt_dofadr[floating_base_id]
            ),
            "qvel_width": 6,
            "ros_transport": "odometry_and_tf",
        },

        "joints": rows,
    }

    report = {
        "status": status,
        "section": "00-06.10",
        "canonical_checksum_before": checksum_before,
        "canonical_checksum_after": checksum_after,
        "checks": checks,
        "counts": {
            "compiled_hinge_joints": len(rows),
            "hardware_baseline": len(hardware_rows),
            "simulation_passive": len(passive_rows),
            "optional_reserved": len(optional_rows),
        },
        "missing_expected_names": missing_expected_names,
        "unexpected_compiled_names": unexpected_compiled_names,
        "unmapped_joints": unmapped_rows,
        "duplicate_ros_joint_names": duplicate_ros_names,
    }

    json_output.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    report_path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    json_output.write_text(
        json.dumps(mapping, indent=2),
        encoding="utf-8",
    )

    write_csv(csv_output, rows)

    report_path.write_text(
        json.dumps(report, indent=2),
        encoding="utf-8",
    )

    # -----------------------------------------------------------------
    # Print a concise terminal summary.
    # -----------------------------------------------------------------

    print("\nMapping counts:")
    print("  ROS JointState joints:", len(rows))
    print("  Hardware baseline:", len(hardware_rows))
    print("  Simulation-passive:", len(passive_rows))
    print("  Optional reserved:", len(optional_rows))

    print("\nHardware command order:")

    for row in hardware_rows:
        print(
            f"  {row['hardware_command_index']:2d}: "
            f"{row['ros_joint_name']} "
            f"(qpos={row['mujoco_qpos_index']}, "
            f"qvel={row['mujoco_qvel_index']})"
        )

    print("\nNon-baseline joints:")

    for row in passive_rows + optional_rows:
        print(
            f"  {row['ros_joint_name']}: "
            f"{row['actuation_policy']}"
        )

    print("\nChecks:")

    for name, passed in checks.items():
        print(
            f"  {name:38s}: "
            f"{'PASS' if passed else 'FAIL'}"
        )

    print("\nJSON map:", json_output)
    print("CSV map:", csv_output)
    print("Report:", report_path)

    if status != "passed":
        print("\nRESULT: Joint mapping generation FAILED.")
        return 1

    print("\nRESULT: Joint mapping generation PASSED.")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
