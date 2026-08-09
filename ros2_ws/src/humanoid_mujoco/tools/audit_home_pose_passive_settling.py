#!/usr/bin/env python3

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
import sys
from typing import Any, Optional

import mujoco


# Margin used to classify a joint as near its limit without being a violation.
WARNING_MARGIN_RAD = 0.05
# Tolerance used to flag an actual joint limit violation in a sampled pose.
OBSERVATION_TOLERANCE_RAD = 0.005
# Default interior margin for the derived home pose.
DEFAULT_HOME_MARGIN_RAD = 0.10
# Default total duration for each passive settling trial.
DEFAULT_DURATION_SEC = 10.0
# Default time points to sample during the passive settling trial.
DEFAULT_SAMPLE_TIMES_SEC = (0.0, 0.5, 1.0, 2.0, 5.0, 10.0)


def get_joint_name(
    model: mujoco.MjModel,
    joint_id: int,
) -> str:
    """Return the joint name for a MuJoCo joint ID or a fallback label."""
    name = mujoco.mj_id2name(
        model,
        mujoco.mjtObj.mjOBJ_JOINT,
        joint_id,
    )
    return name if name is not None else f"<joint_{joint_id}>"


def limited_scalar_joint_rows(
    model: mujoco.MjModel,
    qpos: Any,
) -> list[dict[str, Any]]:
    """Collect limited scalar joints and evaluate their pose against limits."""
    rows: list[dict[str, Any]] = []

    for joint_id in range(model.njnt):
        joint_type = int(model.jnt_type[joint_id])

        # Only consider hinge and slide joints because they correspond to a
        # single scalar qpos entry and a linear range.
        if joint_type not in (
            int(mujoco.mjtJoint.mjJNT_HINGE),
            int(mujoco.mjtJoint.mjJNT_SLIDE),
        ):
            continue

        # Ignore joints that are not limited, since only limited joints have
        # meaningful boundary warnings and violations.
        if not bool(model.jnt_limited[joint_id]):
            continue

        qpos_index = int(model.jnt_qposadr[joint_id])
        position = float(qpos[qpos_index])
        lower = float(model.jnt_range[joint_id][0])
        upper = float(model.jnt_range[joint_id][1])

        lower_distance = position - lower
        upper_distance = upper - position
        nearest_margin = min(lower_distance, upper_distance)

        # A violation is a joint value that lies outside the allowed range by
        # more than the observation tolerance.
        violation = (
            position < lower - OBSERVATION_TOLERANCE_RAD
            or position > upper + OBSERVATION_TOLERANCE_RAD
        )

        # A warning is when the joint is inside the allowable range but within
        # the warning margin of a boundary.
        warning = (
            not violation
            and nearest_margin <= WARNING_MARGIN_RAD
        )

        rows.append(
            {
                "name": get_joint_name(model, joint_id),
                "joint_id": joint_id,
                "qpos_index": qpos_index,
                "position": position,
                "lower": lower,
                "upper": upper,
                "lower_distance": lower_distance,
                "upper_distance": upper_distance,
                "nearest_margin": nearest_margin,
                "warning": warning,
                "violation": violation,
            }
        )

    return rows


def choose_interior_value(
    value: float,
    lower: float,
    upper: float,
    requested_margin: float,
) -> float:
    """Select a safe joint value inside the joint range with a requested margin."""
    span = upper - lower

    if not math.isfinite(span) or span <= 0.0:
        raise ValueError(
            f"invalid joint range [{lower}, {upper}]"
        )

    # The maximum allowable safety margin is half the joint span, minus a tiny
    # epsilon to avoid collapsing the safe interval.
    maximum_margin = max(0.0, 0.5 * span - 1.0e-9)
    margin = min(requested_margin, maximum_margin)

    safe_lower = lower + margin
    safe_upper = upper - margin

    if value < safe_lower:
        return safe_lower

    if value > safe_upper:
        return safe_upper

    return value


def build_home_qpos(
    model: mujoco.MjModel,
    home_margin_rad: float,
) -> tuple[list[float], list[dict[str, Any]]]:
    """Build an interior home pose qpos vector and record any adjustments."""
    home_qpos = [
        float(value)
        for value in model.qpos0
    ]

    changes: list[dict[str, Any]] = []

    for row in limited_scalar_joint_rows(
        model,
        home_qpos,
    ):
        original = float(row["position"])
        target = choose_interior_value(
            original,
            float(row["lower"]),
            float(row["upper"]),
            home_margin_rad,
        )

        qpos_index = int(row["qpos_index"])
        home_qpos[qpos_index] = target

        if not math.isclose(
            original,
            target,
            abs_tol=1.0e-12,
        ):
            changes.append(
                {
                    "name": str(row["name"]),
                    "joint_id": int(row["joint_id"]),
                    "qpos_index": qpos_index,
                    "original": original,
                    "target": target,
                    "lower": float(row["lower"]),
                    "upper": float(row["upper"]),
                }
            )

    return home_qpos, changes


def make_data(
    model: mujoco.MjModel,
    initial_qpos: list[float],
) -> mujoco.MjData:
    """Create and initialize MuJoCo data using the provided qpos values."""
    data = mujoco.MjData(model)
    mujoco.mj_resetData(model, data)

    if len(initial_qpos) != model.nq:
        raise ValueError(
            f"initial qpos length {len(initial_qpos)} "
            f"does not match model.nq {model.nq}"
        )

    data.qpos[:] = initial_qpos
    data.qvel[:] = 0.0

    # Reset actuator and controller state to zero for passive settling.
    if model.na > 0:
        data.act[:] = 0.0

    if model.nu > 0:
        data.ctrl[:] = 0.0

    mujoco.mj_forward(model, data)
    return data


def summarize_rows(
    rows: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Separate joint rows into warnings and violations and sort them."""
    warnings = [
        row
        for row in rows
        if bool(row["warning"])
    ]
    violations = [
        row
        for row in rows
        if bool(row["violation"])
    ]

    warnings.sort(
        key=lambda row: float(row["nearest_margin"])
    )
    violations.sort(
        key=lambda row: float(row["nearest_margin"])
    )

    return warnings, violations


def print_snapshot(
    trial_name: str,
    sample_time_sec: float,
    rows: list[dict[str, Any]],
) -> tuple[int, int]:
    """Print a summary of joint warnings and violations at a sample time."""
    warnings, violations = summarize_rows(rows)

    print()
    print(
        f"[{trial_name}] "
        f"t={sample_time_sec:7.3f} s  "
        f"warnings={len(warnings):2d}  "
        f"violations={len(violations):2d}"
    )

    affected_by_name: dict[str, dict[str, Any]] = {}

    # Deduplicate by joint name so a joint is printed only once per snapshot.
    for row in warnings + violations:
        affected_by_name[str(row["name"])] = row

    affected = sorted(
        affected_by_name.values(),
        key=lambda row: float(row["nearest_margin"]),
    )

    if not affected:
        print(
            "  OK: every limited scalar joint is outside "
            "the warning band"
        )
        return 0, 0

    for row in affected:
        state = (
            "VIOLATION"
            if bool(row["violation"])
            else "WARNING"
        )

        print(
            f"  {state:9s} "
            f"{row['name']}: "
            f"q={float(row['position']): .9f}, "
            f"range=[{float(row['lower']): .9f}, "
            f"{float(row['upper']): .9f}], "
            f"nearest_margin="
            f"{float(row['nearest_margin']): .9f}"
        )

    return len(warnings), len(violations)


def run_trial(
    *,
    model: mujoco.MjModel,
    trial_name: str,
    initial_qpos: list[float],
    duration_sec: float,
    sample_times_sec: tuple[float, ...],
) -> dict[str, Any]:
    """Simulate passive settling and collect snapshots at requested times."""
    data = make_data(model, initial_qpos)

    requested_samples = sorted(
        {
            sample
            for sample in sample_times_sec
            if 0.0 <= sample <= duration_sec
        }
        | {0.0, duration_sec}
    )

    snapshots: list[dict[str, Any]] = []

    for requested_time in requested_samples:
        while data.time + 1.0e-12 < requested_time:
            if model.nu > 0:
                data.ctrl[:] = 0.0

            mujoco.mj_step(model, data)

        rows = limited_scalar_joint_rows(
            model,
            data.qpos,
        )

        warning_count, violation_count = print_snapshot(
            trial_name,
            float(data.time),
            rows,
        )

        snapshots.append(
            {
                "time_sec": float(data.time),
                "warning_count": warning_count,
                "violation_count": violation_count,
                "affected_joints": [
                    str(row["name"])
                    for row in rows
                    if bool(row["warning"])
                    or bool(row["violation"])
                ],
            }
        )

    return {
        "trial": trial_name,
        "snapshots": snapshots,
        "initial_warning_count":
            int(snapshots[0]["warning_count"]),
        "initial_violation_count":
            int(snapshots[0]["violation_count"]),
        "final_warning_count":
            int(snapshots[-1]["warning_count"]),
        "final_violation_count":
            int(snapshots[-1]["violation_count"]),
    }


def save_json(
    output_path: Path,
    payload: dict[str, Any],
) -> None:
    """Write an output payload to JSON, creating directories as needed."""
    output_path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    output_path.write_text(
        json.dumps(
            payload,
            indent=2,
            sort_keys=True,
        )
        + "\n",
        encoding="utf-8",
    )


def main() -> int:
    """Parse arguments, run baseline and home pose trials, and print the summary."""
    parser = argparse.ArgumentParser(
        description=(
            "Compare the canonical qpos0 against an automatically "
            "interior home pose under passive zero-control dynamics."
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
        help="Passive simulation duration for each trial.",
    )

    parser.add_argument(
        "--home-margin-rad",
        type=float,
        default=DEFAULT_HOME_MARGIN_RAD,
        help=(
            "Minimum desired initial distance from each limited "
            "joint boundary."
        ),
    )

    parser.add_argument(
        "--output-json",
        default=None,
        help=(
            "Optional output JSON path for the derived home pose "
            "and trial summaries."
        ),
    )

    args = parser.parse_args()

    model_path = Path(args.model).expanduser().resolve()

    if not model_path.is_file():
        print(
            f"ERROR: model does not exist: "
            f"{model_path}"
        )
        return 1

    if (
        not math.isfinite(args.duration_sec)
        or args.duration_sec <= 0.0
    ):
        print(
            "ERROR: duration-sec must be finite "
            "and positive"
        )
        return 1

    if (
        not math.isfinite(args.home_margin_rad)
        or args.home_margin_rad
        <= WARNING_MARGIN_RAD
    ):
        print(
            "ERROR: home-margin-rad must be finite and "
            f"greater than {WARNING_MARGIN_RAD:.6f}"
        )
        return 1

    try:
        model = mujoco.MjModel.from_xml_path(
            str(model_path)
        )
    except Exception as error:
        print(
            "ERROR: MuJoCo model load failed: "
            f"{type(error).__name__}: {error}"
        )
        return 1

    baseline_qpos = [
        float(value)
        for value in model.qpos0
    ]

    home_qpos, home_changes = build_home_qpos(
        model,
        args.home_margin_rad,
    )

    home_initial_rows = limited_scalar_joint_rows(
        model,
        home_qpos,
    )

    home_initial_warnings, home_initial_violations = (
        summarize_rows(home_initial_rows)
    )

    print()
    print("=" * 80)
    print(
        "LAYER 04-02.06 — HOME-POSE PASSIVE "
        "SETTLING COMPARISON"
    )
    print("=" * 80)
    print(f"Model: {model_path}")
    print(f"timestep_sec: {model.opt.timestep:.9f}")
    print(f"duration_sec: {args.duration_sec:.3f}")
    print(
        f"warning_margin_rad: "
        f"{WARNING_MARGIN_RAD:.6f}"
    )
    print(
        f"observation_tolerance_rad: "
        f"{OBSERVATION_TOLERANCE_RAD:.6f}"
    )
    print(
        f"requested_home_margin_rad: "
        f"{args.home_margin_rad:.6f}"
    )
    print("Control input: all zeros")
    print("XML modification: none")
    print("ROS interaction: none")

    print()
    print("Derived home-pose changes:")
    print("-" * 80)

    if not home_changes:
        print("  NONE")
    else:
        for change in home_changes:
            print(
                f"  {change['name']}: "
                f"{change['original']:.9f} -> "
                f"{change['target']:.9f} "
                f"(range=[{change['lower']:.9f}, "
                f"{change['upper']:.9f}])"
            )

    print()
    print(
        "Derived home-pose initial classification: "
        f"warnings={len(home_initial_warnings)}, "
        f"violations={len(home_initial_violations)}"
    )

    baseline_result = run_trial(
        model=model,
        trial_name="BASELINE_QPOS0",
        initial_qpos=baseline_qpos,
        duration_sec=args.duration_sec,
        sample_times_sec=DEFAULT_SAMPLE_TIMES_SEC,
    )

    home_result = run_trial(
        model=model,
        trial_name="INTERIOR_HOME",
        initial_qpos=home_qpos,
        duration_sec=args.duration_sec,
        sample_times_sec=DEFAULT_SAMPLE_TIMES_SEC,
    )

    output_payload = {
        "schema_version": 1,
        "model": str(model_path),
        "warning_margin_rad": WARNING_MARGIN_RAD,
        "observation_tolerance_rad":
            OBSERVATION_TOLERANCE_RAD,
        "requested_home_margin_rad":
            float(args.home_margin_rad),
        "duration_sec": float(args.duration_sec),
        "home_pose_changes": home_changes,
        "home_qpos": home_qpos,
        "baseline": baseline_result,
        "home": home_result,
        "xml_modified": False,
        "ros_interaction": False,
        "control_profile": "ZERO_CONTROL",
    }

    if args.output_json:
        output_path = (
            Path(args.output_json)
            .expanduser()
            .resolve()
        )

        save_json(
            output_path,
            output_payload,
        )

        print()
        print(f"Saved JSON: {output_path}")

    baseline_initial_warning_count = int(
        baseline_result["initial_warning_count"]
    )

    home_initial_warning_count = int(
        home_result["initial_warning_count"]
    )

    home_initial_violation_count = int(
        home_result["initial_violation_count"]
    )

    home_final_warning_count = int(
        home_result["final_warning_count"]
    )

    home_final_violation_count = int(
        home_result["final_violation_count"]
    )

    home_pose_initially_improved = (
        home_initial_warning_count
        < baseline_initial_warning_count
        and home_initial_violation_count == 0
    )

    print()
    print("=" * 80)
    print("COMPARISON SUMMARY")
    print("=" * 80)
    print(
        "baseline_initial_warning_count: "
        f"{baseline_initial_warning_count}"
    )
    print(
        "home_initial_warning_count:     "
        f"{home_initial_warning_count}"
    )
    print(
        "home_initial_violation_count:   "
        f"{home_initial_violation_count}"
    )
    print(
        "home_final_warning_count:       "
        f"{home_final_warning_count}"
    )
    print(
        "home_final_violation_count:     "
        f"{home_final_violation_count}"
    )

    if not home_pose_initially_improved:
        print(
            "RESULT: FAIL — derived home pose did not improve "
            "the initial joint-limit condition."
        )
        return 1

    if (
        home_final_warning_count == 0
        and home_final_violation_count == 0
    ):
        print(
            "RESULT: PASS — the derived home pose starts healthy "
            "and remains healthy under passive zero control."
        )
    else:
        print(
            "RESULT: PASS — the derived home pose removes initial "
            "boundary warnings, but passive zero-control dynamics "
            "still drive joints back toward limits."
        )

    return 0


if __name__ == "__main__":
    sys.exit(main())
