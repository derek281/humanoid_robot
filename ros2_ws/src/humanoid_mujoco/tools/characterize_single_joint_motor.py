#!/usr/bin/env python3
from __future__ import annotations

"""Layer 05-03.05: bounded single-joint MuJoCo characterization.

Simulation only. No ROS controller is activated and no hardware command
topic is published. The tool hard-holds every non-target coordinate,
disables gravity/contact loading, applies a bounded impedance position step
to one MuJoCo motor, and writes CSV/JSON evidence.

This characterizes the reduced-order MuJoCo model only. It does not identify
real ENCOS firmware lag or physical RSU transmission dynamics.
"""

import argparse
import csv
import json
import math
from pathlib import Path

import mujoco

from humanoid_mujoco.asimov_v1_actuator_envelope import (
    load_actuator_contract,
)


COMMAND_JOINT_ORDER = [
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
    "left_shoulder_pitch_joint",
    "left_shoulder_roll_joint",
    "left_shoulder_yaw_joint",
    "left_elbow_joint",
]


def clamp(
    value: float,
    limit: float,
) -> float:
    return max(
        -limit,
        min(limit, value),
    )


def finite(*values: float) -> bool:
    return all(
        math.isfinite(float(value))
        for value in values
    )


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--model",
        default=(
            "src/humanoid_mujoco/models/asimo/xmls/"
            "asimov_integration.xml"
        ),
    )

    parser.add_argument(
        "--contract",
        default=(
            "src/humanoid_mujoco/config/"
            "asimov_v1_actuator_dynamics_contract.yaml"
        ),
    )

    parser.add_argument(
        "--joint",
        choices=COMMAND_JOINT_ORDER,
        default="left_hip_pitch_joint",
    )

    parser.add_argument(
        "--step-rad",
        type=float,
        default=0.03,
    )

    parser.add_argument(
        "--kp",
        type=float,
        default=150.0,
    )

    parser.add_argument(
        "--kd",
        type=float,
        default=8.0,
    )

    parser.add_argument(
        "--pre-sec",
        type=float,
        default=0.50,
    )

    parser.add_argument(
        "--hold-sec",
        type=float,
        default=2.00,
    )

    parser.add_argument(
        "--return-sec",
        type=float,
        default=2.00,
    )

    parser.add_argument(
        "--max-excursion-rad",
        type=float,
        default=0.08,
    )

    parser.add_argument(
        "--tag",
        default="positive",
    )

    parser.add_argument(
        "--output-dir",
        default=(
            "src/humanoid_mujoco/evidence/"
            "layer05_03_05"
        ),
    )

    return parser.parse_args()


def settling_time(
    records: list[dict],
    target: float,
    band: float,
    step_start: float,
) -> float | None:

    for index, record in enumerate(records):

        if all(
            abs(
                float(item["position_rad"])
                - target
            )
            <= band
            for item in records[index:]
        ):
            return (
                float(record["time_sec"])
                - step_start
            )

    return None


def main() -> None:

    args = parse_args()

    if not finite(
        args.step_rad,
        args.kp,
        args.kd,
        args.pre_sec,
        args.hold_sec,
        args.return_sec,
        args.max_excursion_rad,
    ):
        raise ValueError(
            "All numeric arguments must be finite."
        )

    if (
        args.kp < 0.0
        or args.kd < 0.0
    ):
        raise ValueError(
            "kp and kd must be non-negative."
        )

    if min(
        args.pre_sec,
        args.hold_sec,
        args.return_sec,
        args.max_excursion_rad,
    ) <= 0.0:
        raise ValueError(
            "Timing and excursion limits "
            "must be positive."
        )

    if args.step_rad == 0.0:
        raise ValueError(
            "step-rad must be non-zero."
        )

    if (
        abs(args.step_rad)
        > args.max_excursion_rad
    ):
        raise ValueError(
            "Requested step exceeds "
            "max-excursion-rad."
        )

    model_path = Path(
        args.model
    ).expanduser().resolve()

    contract_path = Path(
        args.contract
    ).expanduser().resolve()

    specs, policy = load_actuator_contract(
        contract_path,
        COMMAND_JOINT_ORDER,
    )

    if (
        policy.get("runtime_torque_limit")
        != "rated_only"
    ):
        raise RuntimeError(
            "Expected rated_only torque policy."
        )

    if bool(
        policy.get(
            "peak_operation",
            {},
        ).get(
            "allowed",
            False,
        )
    ):
        raise RuntimeError(
            "Peak operation must remain disabled."
        )

    spec = {
        item.joint_name: item
        for item in specs
    }[args.joint]

    model = mujoco.MjModel.from_xml_path(
        str(model_path)
    )

    if model.nu != 23:
        raise RuntimeError(
            f"Expected 23 actuators, "
            f"found {model.nu}."
        )

    joint_id = mujoco.mj_name2id(
        model,
        mujoco.mjtObj.mjOBJ_JOINT,
        args.joint,
    )

    actuator_name = (
        f"motor_{args.joint}"
    )

    actuator_id = mujoco.mj_name2id(
        model,
        mujoco.mjtObj.mjOBJ_ACTUATOR,
        actuator_name,
    )

    if (
        joint_id < 0
        or actuator_id < 0
    ):
        raise RuntimeError(
            "Target joint/actuator "
            "was not found."
        )

    if (
        model.jnt_type[joint_id]
        != mujoco.mjtJoint.mjJNT_HINGE
    ):
        raise RuntimeError(
            "Target joint must be a hinge."
        )

    if (
        int(
            model.actuator_trnid[
                actuator_id,
                0,
            ]
        )
        != joint_id
    ):
        raise RuntimeError(
            "Actuator transmission does not "
            "target requested joint."
        )

    qpos_adr = int(
        model.jnt_qposadr[joint_id]
    )

    dof_adr = int(
        model.jnt_dofadr[joint_id]
    )

    # Fixed-chain/no-load characterization.
    model.opt.gravity[:] = 0.0

    model.geom_contype[:] = 0
    model.geom_conaffinity[:] = 0

    data = mujoco.MjData(model)

    mujoco.mj_resetData(
        model,
        data,
    )

    mujoco.mj_forward(
        model,
        data,
    )

    qpos_hold = data.qpos.copy()

    q0 = float(
        data.qpos[qpos_adr]
    )

    q_target = (
        q0
        + args.step_rad
    )

    if bool(
        model.jnt_limited[joint_id]
    ):

        lower = float(
            model.jnt_range[
                joint_id,
                0,
            ]
        )

        upper = float(
            model.jnt_range[
                joint_id,
                1,
            ]
        )

        if not (
            lower
            <= q_target
            <= upper
        ):
            raise RuntimeError(
                f"Target {q_target} is "
                f"outside [{lower}, {upper}]."
            )

    rated = float(
        spec.rated_torque_nm
    )

    peak = float(
        spec.peak_torque_nm
    )

    step_start = (
        args.pre_sec
    )

    return_start = (
        args.pre_sec
        + args.hold_sec
    )

    end_time = (
        return_start
        + args.return_sec
    )

    if (
        not finite(
            float(
                model.opt.timestep
            )
        )
        or model.opt.timestep <= 0.0
    ):
        raise RuntimeError(
            "Invalid MuJoCo timestep."
        )

    records: list[dict] = []

    saturation_samples = 0
    max_excursion = 0.0

    aborted = False
    abort_reason = ""

    while (
        float(data.time)
        < end_time
    ):

        q = float(
            data.qpos[qpos_adr]
        )

        dq = float(
            data.qvel[dof_adr]
        )

        # Hard-hold every non-target state.
        data.qpos[:] = qpos_hold
        data.qpos[qpos_adr] = q

        data.qvel[:] = 0.0
        data.qvel[dof_adr] = dq

        now = float(
            data.time
        )

        if now < step_start:
            phase = "PRE"
            qd = q0

        elif now < return_start:
            phase = "STEP"
            qd = q_target

        else:
            phase = "RETURN"
            qd = q0

        q = float(
            data.qpos[qpos_adr]
        )

        dq = float(
            data.qvel[dof_adr]
        )

        raw = (
            args.kp
            * (qd - q)
            + args.kd
            * (-dq)
        )

        limited = clamp(
            raw,
            rated,
        )

        if not math.isclose(
            raw,
            limited,
            rel_tol=0.0,
            abs_tol=1.0e-12,
        ):
            saturation_samples += 1

        data.ctrl[:] = 0.0

        data.ctrl[
            actuator_id
        ] = limited

        mujoco.mj_step(
            model,
            data,
        )

        q_after = float(
            data.qpos[qpos_adr]
        )

        dq_after = float(
            data.qvel[dof_adr]
        )

        actuator_force = float(
            data.actuator_force[
                actuator_id
            ]
        )

        excursion = abs(
            q_after - q0
        )

        max_excursion = max(
            max_excursion,
            excursion,
        )

        if not finite(
            q_after,
            dq_after,
            raw,
            limited,
            actuator_force,
        ):
            aborted = True
            abort_reason = "NONFINITE"
            break

        if (
            excursion
            > args.max_excursion_rad
        ):
            aborted = True
            abort_reason = (
                "MAX_EXCURSION_GUARD"
            )
            break

        normalized = 0.0

        if phase == "STEP":
            normalized = (
                q_after - q0
            ) / args.step_rad

        records.append(
            {
                "time_sec":
                    float(data.time),

                "phase":
                    phase,

                "desired_position_rad":
                    qd,

                "position_rad":
                    q_after,

                "velocity_rad_s":
                    dq_after,

                "raw_torque_nm":
                    raw,

                "limited_torque_nm":
                    limited,

                "actuator_force_nm":
                    actuator_force,

                "normalized_response":
                    normalized,
            }
        )

    step_records = [
        record
        for record in records
        if record["phase"]
        == "STEP"
    ]

    t10 = next(
        (
            float(
                record[
                    "time_sec"
                ]
            )
            for record
            in step_records
            if float(
                record[
                    "normalized_response"
                ]
            )
            >= 0.10
        ),
        None,
    )

    t90 = next(
        (
            float(
                record[
                    "time_sec"
                ]
            )
            for record
            in step_records
            if float(
                record[
                    "normalized_response"
                ]
            )
            >= 0.90
        ),
        None,
    )

    rise_time = None

    if (
        t10 is not None
        and t90 is not None
        and t90 >= t10
    ):
        rise_time = (
            t90 - t10
        )

    max_normalized = max(
        (
            float(
                record[
                    "normalized_response"
                ]
            )
            for record
            in step_records
        ),
        default=0.0,
    )

    overshoot_percent = max(
        0.0,
        100.0
        * (
            max_normalized
            - 1.0
        ),
    )

    settle_band = max(
        0.002,
        0.05
        * abs(
            args.step_rad
        ),
    )

    settle_time = settling_time(
        step_records,
        q_target,
        settle_band,
        step_start,
    )

    tail = step_records[
        -max(
            1,
            len(step_records) // 5,
        ):
    ]

    if tail:
        steady_error = (
            sum(
                abs(
                    q_target
                    - float(
                        record[
                            "position_rad"
                        ]
                    )
                )
                for record
                in tail
            )
            / len(tail)
        )
    else:
        steady_error = math.inf

    if records:
        final_return_error = abs(
            float(
                records[-1][
                    "position_rad"
                ]
            )
            - q0
        )
    else:
        final_return_error = math.inf

    max_abs_velocity = max(
        (
            abs(
                float(
                    record[
                        "velocity_rad_s"
                    ]
                )
            )
            for record
            in records
        ),
        default=0.0,
    )

    max_abs_raw = max(
        (
            abs(
                float(
                    record[
                        "raw_torque_nm"
                    ]
                )
            )
            for record
            in records
        ),
        default=0.0,
    )

    max_abs_limited = max(
        (
            abs(
                float(
                    record[
                        "limited_torque_nm"
                    ]
                )
            )
            for record
            in records
        ),
        default=0.0,
    )

    max_force_error = max(
        (
            abs(
                float(
                    record[
                        "actuator_force_nm"
                    ]
                )
                - float(
                    record[
                        "limited_torque_nm"
                    ]
                )
            )
            for record
            in records
        ),
        default=0.0,
    )

    gates = {
        "completed_without_abort":
            not aborted,

        "rated_limit_respected":
            max_abs_limited
            <= rated + 1.0e-9,

        "peak_operation_not_used":
            (
                max_abs_limited
                <= rated + 1.0e-9
                and rated <= peak
            ),

        "excursion_guard_respected":
            max_excursion
            <= (
                args.max_excursion_rad
                + 1.0e-9
            ),

        "step_reached_80_percent":
            max_normalized >= 0.80,

        "returned_near_initial":
            final_return_error
            <= 0.01,

        "gear1_actuator_force_consistent":
            max_force_error
            <= 1.0e-6,
    }

    passed = all(
        gates.values()
    )

    output_dir = Path(
        args.output_dir
    ).expanduser().resolve()

    output_dir.mkdir(
        parents=True,
        exist_ok=True,
    )

    safe_tag = "".join(
        character
        if (
            character.isalnum()
            or character in "-_"
        )
        else "_"
        for character
        in args.tag
    )

    stem = (
        f"{args.joint}_"
        f"{safe_tag}"
    )

    csv_path = (
        output_dir
        / f"{stem}.csv"
    )

    json_path = (
        output_dir
        / f"{stem}.json"
    )

    fields = [
        "time_sec",
        "phase",
        "desired_position_rad",
        "position_rad",
        "velocity_rad_s",
        "raw_torque_nm",
        "limited_torque_nm",
        "actuator_force_nm",
        "normalized_response",
    ]

    with csv_path.open(
        "w",
        newline="",
        encoding="utf-8",
    ) as handle:

        writer = csv.DictWriter(
            handle,
            fieldnames=fields,
        )

        writer.writeheader()
        writer.writerows(
            records
        )

    summary = {
        "schema_version":
            1,

        "layer":
            "05-03.05",

        "result":
            (
                "PASS"
                if passed
                else "FAIL"
            ),

        "abort_reason":
            abort_reason,

        "test_type":
            (
                "fixed_chain_no_load_"
                "single_joint_mujoco"
            ),

        "joint":
            args.joint,

        "actuator":
            actuator_name,

        "actuator_model":
            spec.actuator_model,

        "torque_domain":
            spec.torque_domain,

        "runtime_torque_policy":
            "rated_only",

        "peak_operation_allowed":
            False,

        "rated_torque_nm":
            rated,

        "peak_torque_nm":
            peak,

        "step_rad":
            args.step_rad,

        "kp":
            args.kp,

        "kd":
            args.kd,

        "initial_position_rad":
            q0,

        "target_position_rad":
            q_target,

        "rise_time_10_90_sec":
            rise_time,

        "settling_time_sec":
            settle_time,

        "settling_band_rad":
            settle_band,

        "overshoot_percent":
            overshoot_percent,

        "steady_state_error_rad":
            steady_error,

        "final_return_error_rad":
            final_return_error,

        "max_excursion_rad":
            max_excursion,

        "max_abs_velocity_rad_s":
            max_abs_velocity,

        "max_abs_raw_torque_nm":
            max_abs_raw,

        "max_abs_limited_torque_nm":
            max_abs_limited,

        "max_actuator_force_error_nm":
            max_force_error,

        "saturation_sample_count":
            saturation_samples,

        "step_completion_fraction":
            max_normalized,

        "development_gates":
            gates,

        "real_encos_firmware_dynamics_identified":
            False,

        "actuator_lag_identified":
            False,

        "physical_rsu_jacobian_identified":
            False,

        "csv":
            str(csv_path),
    }

    with json_path.open(
        "w",
        encoding="utf-8",
    ) as handle:

        json.dump(
            summary,
            handle,
            indent=2,
            sort_keys=True,
        )

        handle.write("\n")

    print()

    print(
        "SINGLE-JOINT CHARACTERIZATION:",
        summary["result"],
    )

    print(
        "JOINT:",
        args.joint,
    )

    print(
        "RATED / PEAK:",
        (
            f"{rated:.3f} / "
            f"{peak:.3f} Nm"
        ),
    )

    print(
        "STEP:",
        f"{args.step_rad:.6f} rad",
    )

    print(
        "KP / KD:",
        (
            f"{args.kp:.3f} / "
            f"{args.kd:.3f}"
        ),
    )

    print(
        "MAX EXCURSION:",
        f"{max_excursion:.6f} rad",
    )

    print(
        "RISE TIME 10-90:",
        (
            f"{rise_time:.6f} s"
            if rise_time is not None
            else "NOT REACHED"
        ),
    )

    print(
        "SETTLING TIME:",
        (
            f"{settle_time:.6f} s"
            if settle_time is not None
            else "NOT SETTLED"
        ),
    )

    print(
        "OVERSHOOT:",
        (
            f"{overshoot_percent:.3f} %"
        ),
    )

    print(
        "STEADY ERROR:",
        (
            f"{steady_error:.6f} rad"
        ),
    )

    print(
        "FINAL RETURN ERROR:",
        (
            f"{final_return_error:.6f} rad"
        ),
    )

    print(
        "MAX RAW / LIMITED TORQUE:",
        (
            f"{max_abs_raw:.3f} / "
            f"{max_abs_limited:.3f} Nm"
        ),
    )

    print(
        "SATURATION SAMPLES:",
        saturation_samples,
    )

    print(
        "ACTUATOR FORCE ERROR:",
        (
            f"{max_force_error:.9f} Nm"
        ),
    )

    print(
        "REAL ENCOS LAG IDENTIFIED:",
        "NO",
    )

    print(
        "CSV:",
        csv_path,
    )

    print(
        "JSON:",
        json_path,
    )

    if not passed:

        failed = [
            name
            for name, ok
            in gates.items()
            if not ok
        ]

        raise SystemExit(
            "FAILED DEVELOPMENT GATES: "
            + ", ".join(failed)
        )


if __name__ == "__main__":
    main()
