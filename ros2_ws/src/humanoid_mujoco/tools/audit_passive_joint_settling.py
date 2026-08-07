#!/usr/bin/env python3

from __future__ import annotations

import argparse
import math
from pathlib import Path
import sys
from typing import Any

import mujoco


WARNING_MARGIN_RAD = 0.05
OBSERVATION_TOLERANCE_RAD = 0.005
DEFAULT_DURATION_SEC = 10.0
SAMPLE_TIMES_SEC = (0.0, 0.5, 1.0, 2.0, 5.0, 10.0)


def joint_name(model: mujoco.MjModel, joint_id: int) -> str:
    value = mujoco.mj_id2name(
        model,
        mujoco.mjtObj.mjOBJ_JOINT,
        joint_id,
    )
    return value if value is not None else f"<joint_{joint_id}>"


def inspect_limited_scalar_joints(
    model: mujoco.MjModel,
    data: mujoco.MjData,
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []

    for joint_id in range(model.njnt):
        joint_type = int(model.jnt_type[joint_id])

        if joint_type not in (
            int(mujoco.mjtJoint.mjJNT_HINGE),
            int(mujoco.mjtJoint.mjJNT_SLIDE),
        ):
            continue

        if not bool(model.jnt_limited[joint_id]):
            continue

        qpos_index = int(model.jnt_qposadr[joint_id])
        position = float(data.qpos[qpos_index])
        lower = float(model.jnt_range[joint_id][0])
        upper = float(model.jnt_range[joint_id][1])

        lower_distance = position - lower
        upper_distance = upper - position
        nearest_margin = min(lower_distance, upper_distance)

        violation = (
            position < lower - OBSERVATION_TOLERANCE_RAD
            or position > upper + OBSERVATION_TOLERANCE_RAD
        )

        warning = (
            not violation
            and nearest_margin <= WARNING_MARGIN_RAD
        )

        rows.append(
            {
                "name": joint_name(model, joint_id),
                "joint_id": joint_id,
                "qpos_index": qpos_index,
                "position": position,
                "lower": lower,
                "upper": upper,
                "nearest_margin": nearest_margin,
                "warning": warning,
                "violation": violation,
            }
        )

    return rows


def print_snapshot(
    sample_time_sec: float,
    rows: list[dict[str, Any]],
) -> tuple[int, int]:
    warnings = [row for row in rows if row["warning"]]
    violations = [row for row in rows if row["violation"]]

    print()
    print(
        f"t={sample_time_sec:6.3f} s  "
        f"warnings={len(warnings):2d}  "
        f"violations={len(violations):2d}"
    )

    affected = sorted(
        warnings + violations,
        key=lambda row: float(row["nearest_margin"]),
    )

    if not affected:
        print("  OK: all limited scalar joints exceed the warning margin")
        return 0, 0

    for row in affected:
        state = "VIOLATION" if row["violation"] else "WARNING"
        print(
            f"  {state:9s} "
            f"{row['name']}: "
            f"q={row['position']:.9f}, "
            f"range=[{row['lower']:.9f}, {row['upper']:.9f}], "
            f"nearest_margin={row['nearest_margin']:.9f}"
        )

    return len(warnings), len(violations)


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Load the canonical MuJoCo model, apply zero control, "
            "step passive dynamics, and trace joint-limit proximity."
        )
    )
    parser.add_argument(
        "--model",
        required=True,
        help="Canonical MuJoCo XML path.",
    )
    parser.add_argument(
        "--duration-sec",
        type=float,
        default=DEFAULT_DURATION_SEC,
        help="Passive simulation duration.",
    )
    args = parser.parse_args()

    model_path = Path(args.model).expanduser().resolve()

    if not model_path.is_file():
        print(f"ERROR: model does not exist: {model_path}")
        return 1

    if not math.isfinite(args.duration_sec) or args.duration_sec <= 0.0:
        print("ERROR: duration-sec must be finite and positive")
        return 1

    try:
        model = mujoco.MjModel.from_xml_path(str(model_path))
    except Exception as error:
        print(
            "ERROR: MuJoCo model load failed: "
            f"{type(error).__name__}: {error}"
        )
        return 1

    data = mujoco.MjData(model)
    mujoco.mj_resetData(model, data)

    if model.nu > 0:
        data.ctrl[:] = 0.0

    mujoco.mj_forward(model, data)

    requested_samples = sorted(
        {
            sample
            for sample in SAMPLE_TIMES_SEC
            if sample <= args.duration_sec
        }
        | {args.duration_sec}
    )

    print()
    print("=" * 76)
    print("LAYER 04-02.06 — PASSIVE JOINT-SETTLING AUDIT")
    print("=" * 76)
    print(f"Model: {model_path}")
    print(f"timestep: {model.opt.timestep:.9f} s")
    print(f"duration: {args.duration_sec:.3f} s")
    print(f"nq: {model.nq}")
    print(f"nv: {model.nv}")
    print(f"nu: {model.nu}")
    print(f"warning_margin_rad: {WARNING_MARGIN_RAD:.6f}")
    print(
        "observation_tolerance_rad: "
        f"{OBSERVATION_TOLERANCE_RAD:.6f}"
    )
    print("Control input: all zeros")

    sample_index = 0
    initial_warning_count = 0
    final_warning_count = 0
    final_violation_count = 0

    while sample_index < len(requested_samples):
        requested_time = requested_samples[sample_index]

        while data.time + 1.0e-12 < requested_time:
            if model.nu > 0:
                data.ctrl[:] = 0.0
            mujoco.mj_step(model, data)

        rows = inspect_limited_scalar_joints(model, data)
        warning_count, violation_count = print_snapshot(
            float(data.time),
            rows,
        )

        if sample_index == 0:
            initial_warning_count = warning_count

        if sample_index == len(requested_samples) - 1:
            final_warning_count = warning_count
            final_violation_count = violation_count

        sample_index += 1

    print()
    print("=" * 76)
    print("AUDIT SUMMARY")
    print("=" * 76)
    print(f"initial_warning_count: {initial_warning_count}")
    print(f"final_warning_count:   {final_warning_count}")
    print(f"final_violation_count: {final_violation_count}")

    if final_violation_count > 0:
        print(
            "RESULT: PASS — passive zero-control dynamics reproduce "
            "hard limit exceedance."
        )
    elif final_warning_count > initial_warning_count:
        print(
            "RESULT: PASS — passive zero-control dynamics increase "
            "joint-limit warnings."
        )
    elif final_warning_count > 0:
        print(
            "RESULT: PASS — the passive model remains inside the "
            "joint-limit warning band."
        )
    else:
        print(
            "RESULT: INCONCLUSIVE — offline passive dynamics did not "
            "reproduce the live warning."
        )

    return 0


if __name__ == "__main__":
    sys.exit(main())
