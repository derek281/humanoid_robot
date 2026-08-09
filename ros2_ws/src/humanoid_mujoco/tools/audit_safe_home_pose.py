#!/usr/bin/env python3

from __future__ import annotations

import argparse
import math
from pathlib import Path
import sys
from typing import Optional

import mujoco


# Expected joint limits from the ASIMOV contract. The audit will verify
# that the MuJoCo model's joint ranges match these contract values.
CONTRACT_LIMITS: dict[str, tuple[float, float]] = {
    "left_hip_roll_joint": (-0.785398, 0.785398),
    "left_hip_yaw_joint": (-0.785398, 0.785398),
    "left_knee_joint": (0.0, 1.5),
    "left_ankle_pitch_joint": (-0.35, 0.35),
    "left_ankle_roll_joint": (-0.1, 0.1),
    "right_ankle_pitch_joint": (-0.35, 0.35),
    "right_ankle_roll_joint": (-0.1, 0.1),
    "right_shoulder_yaw_joint": (-1.570796, 1.570796),
    "left_shoulder_pitch_joint": (-3.141593, 0.872665),
    "left_shoulder_roll_joint": (-1.570796, 0.0),
}


# Safe target qpos values for the home pose. These values are used to
# generate a corrected keyframe qpos if the requested keyframe is audited.
SAFE_TARGETS: dict[str, float] = {
    "left_hip_roll_joint": -0.685398,
    "left_hip_yaw_joint": -0.685398,
    "left_knee_joint": 1.4,
    "left_ankle_pitch_joint": 0.25,
    "left_ankle_roll_joint": 0.0,
    "right_ankle_pitch_joint": 0.25,
    "right_ankle_roll_joint": 0.0,
    "right_shoulder_yaw_joint": -1.470796,
    "left_shoulder_pitch_joint": -3.041593,
    "left_shoulder_roll_joint": -1.470796,
}


# Margin inside the contract range that the safe target must remain within.
WARNING_MARGIN_RAD = 0.05
# Tolerance for float comparisons between MuJoCo model ranges and contract values.
RANGE_TOLERANCE_RAD = 1.0e-5


def object_name(
    model: mujoco.MjModel,
    object_type: mujoco.mjtObj,
    object_id: int,
) -> str:
    """Return the name for a MuJoCo object, or an empty string if missing."""
    value = mujoco.mj_id2name(
        model,
        object_type,
        object_id,
    )
    return value if value is not None else ""


def find_key_id(
    model: mujoco.MjModel,
    key_name: Optional[str],
) -> Optional[int]:
    """Map a keyframe name to its MuJoCo key ID, returning None if not found."""
    if key_name is None:
        return None

    key_id = mujoco.mj_name2id(
        model,
        mujoco.mjtObj.mjOBJ_KEY,
        key_name,
    )

    if key_id < 0:
        return None

    return int(key_id)


def format_qpos(values: list[float]) -> str:
    """Format a qpos vector as a single space-separated string."""
    return " ".join(f"{value:.9f}" for value in values)


def main() -> int:
    # Parse command-line options.
    parser = argparse.ArgumentParser(
        description=(
            "Audit the canonical ASIMOV MuJoCo model and optionally "
            "generate a corrected startup keyframe qpos vector."
        )
    )
    parser.add_argument(
        "--model",
        required=True,
        help="Canonical MuJoCo XML model path.",
    )
    parser.add_argument(
        "--key-name",
        default=None,
        help="Optional startup keyframe name.",
    )
    args = parser.parse_args()

    model_path = Path(args.model).expanduser().resolve()

    # Ensure the requested model file exists before attempting to load it.
    if not model_path.is_file():
        print(f"ERROR: model does not exist: {model_path}")
        return 1

    try:
        model = mujoco.MjModel.from_xml_path(str(model_path))
    except Exception as error:
        print(
            "ERROR: MuJoCo model load failed: "
            f"{type(error).__name__}: {error}"
        )
        return 1

    # Print basic model metadata and available keyframes.
    print()
    print("=" * 72)
    print("LAYER 04-02.06 — MUJOCO HOME-POSE AUDIT")
    print("=" * 72)
    print(f"Model: {model_path}")
    print(f"nq: {model.nq}")
    print(f"nv: {model.nv}")
    print(f"njnt: {model.njnt}")
    print(f"nkey: {model.nkey}")

    print()
    print("Available keyframes:")

    if model.nkey == 0:
        print("  NONE")
    else:
        for key_id in range(model.nkey):
            name = object_name(
                model,
                mujoco.mjtObj.mjOBJ_KEY,
                key_id,
            )
            print(
                f"  key_id={key_id} "
                f"name={name or '<unnamed>'}"
            )

    # If the user requested a keyframe name, resolve it to a numeric ID.
    key_id = find_key_id(model, args.key_name)

    if args.key_name is not None and key_id is None:
        print()
        print(
            "ERROR: requested keyframe was not found: "
            f"{args.key_name}"
        )
        return 1

    corrected_qpos: Optional[list[float]] = None

    # Prepare a corrected qpos vector if a startup keyframe is selected.
    if key_id is not None:
        corrected_qpos = [
            float(value)
            for value in model.key_qpos[key_id]
        ]

    errors: list[str] = []

    print()
    print("Joint audit:")
    print("-" * 72)

    for joint_name, target in SAFE_TARGETS.items():
        # Lookup the joint in the MuJoCo model by name.
        joint_id = mujoco.mj_name2id(
            model,
            mujoco.mjtObj.mjOBJ_JOINT,
            joint_name,
        )

        if joint_id < 0:
            error = f"JOINT_NOT_FOUND:{joint_name}"
            errors.append(error)
            print(f"FAIL: {error}")
            continue

        joint_id = int(joint_id)
        joint_type = int(model.jnt_type[joint_id])

        # Only hinge and slide joint types are supported for this audit.
        if joint_type not in (
            int(mujoco.mjtJoint.mjJNT_HINGE),
            int(mujoco.mjtJoint.mjJNT_SLIDE),
        ):
            error = (
                "UNSUPPORTED_JOINT_TYPE:"
                f"{joint_name}:{joint_type}"
            )
            errors.append(error)
            print(f"FAIL: {error}")
            continue

        qpos_index = int(model.jnt_qposadr[joint_id])
        mujoco_lower = float(model.jnt_range[joint_id][0])
        mujoco_upper = float(model.jnt_range[joint_id][1])
        contract_lower, contract_upper = CONTRACT_LIMITS[joint_name]
        qpos0_value = float(model.qpos0[qpos_index])

        key_value: Optional[float] = None
        if key_id is not None:
            key_value = float(model.key_qpos[key_id, qpos_index])

        # Compare the MuJoCo joint range to the contract range.
        range_matches = (
            math.isclose(
                mujoco_lower,
                contract_lower,
                abs_tol=RANGE_TOLERANCE_RAD,
            )
            and math.isclose(
                mujoco_upper,
                contract_upper,
                abs_tol=RANGE_TOLERANCE_RAD,
            )
        )

        # Validate that the safe target lies inside the contract limits,
        # leaving a small warning margin from the boundaries.
        target_valid = (
            target >= contract_lower + WARNING_MARGIN_RAD
            and target <= contract_upper - WARNING_MARGIN_RAD
        )

        # Print per-joint audit details for review.
        print()
        print(f"Joint: {joint_name}")
        print(f"  joint_id:       {joint_id}")
        print(f"  qpos_index:     {qpos_index}")
        print(
            "  contract_range: "
            f"[{contract_lower:.6f}, {contract_upper:.6f}]"
        )
        print(
            "  mujoco_range:   "
            f"[{mujoco_lower:.6f}, {mujoco_upper:.6f}]"
        )
        print(f"  qpos0:          {qpos0_value:.9f}")

        if key_value is not None:
            print(f"  key_qpos:       {key_value:.9f}")

        print(f"  safe_target:    {target:.9f}")
        print(f"  range_match:    {range_matches}")
        print(f"  target_valid:   {target_valid}")

        if not range_matches:
            errors.append(f"RANGE_MISMATCH:{joint_name}")

        if not target_valid:
            errors.append(f"TARGET_INVALID:{joint_name}")

        # If a keyframe was selected, update the corrected qpos value.
        if corrected_qpos is not None:
            corrected_qpos[qpos_index] = target

    print()
    print("=" * 72)

    # Output the corrected qpos vector if a keyed startup pose is available.
    if corrected_qpos is not None:
        print("CORRECTED KEYFRAME QPOS")
        print("=" * 72)
        print(format_qpos(corrected_qpos))
        print("=" * 72)
    else:
        print(
            "No keyframe selected. Use --key-name after identifying "
            "the startup keyframe."
        )

    if errors:
        print()
        print("RESULT: FAIL")
        for error in errors:
            print(f"  {error}")
        return 1

    print()
    print("RESULT: PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
