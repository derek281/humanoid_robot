#!/usr/bin/env python3
"""Qualify an alternating position-controlled step pair in standalone MuJoCo."""

from dataclasses import dataclass
import json
from pathlib import Path

import mujoco
import numpy as np
from scipy.optimize import least_squares
from scipy.spatial.transform import Rotation
import yaml


PACKAGE = Path(__file__).resolve().parents[1]
MODEL = PACKAGE / "models/asimo/xmls/asimov_integration_position.xml"
CONTROLLER = PACKAGE / "config/layer05_03_position_control/position_trajectory_controller.yaml"
ROS_JOINT_CONTRACT = (
    PACKAGE.parent / "humanoid_description/config/asimov_urdf_joint_frame_contract.json"
)
PLAN_PERIOD = 0.05
MEASURE_PERIOD = 0.01
TRANSFER_SEC = 1.60
SWING_SEC = 0.65
RECENTER_SEC = 0.40
HOLD_SEC = 0.80
FORWARD_M = 0.025
LIFT_M = 0.035


@dataclass(frozen=True)
class Step:
    side: int
    start: float
    touchdown: float
    hold_end: float


def stance_loads(model, data, floor_id, foot_geometries):
    loads = np.zeros(3)
    wrench = np.zeros(6)
    for index, contact in enumerate(data.contact):
        first, second = contact.geom
        if floor_id in (first, second):
            body_geom = second if first == floor_id else first
            mujoco.mj_contactForce(model, data, index, wrench)
            loads[foot_geometries.get(body_geom, 2)] += max(0.0, wrench[0])
    return loads


def plan_cycle(model, initial_qpos, names, actuator_ids, ankles):
    joint_ids = model.actuator_trnid[actuator_ids, 0]
    addresses = model.jnt_qposadr[joint_ids]
    leg_indices = np.array([
        index for index, name in enumerate(names)
        if any(part in name for part in ("_hip_", "_knee_", "_ankle_"))
    ])
    leg_addresses = addresses[leg_indices]
    leg_dofs = model.jnt_dofadr[joint_ids[leg_indices]]
    lower, upper = model.actuator_ctrlrange[actuator_ids[leg_indices]].T
    if len(leg_indices) != 12:
        raise ValueError("Expected six position-controlled joints per leg")

    kinematics = mujoco.MjData(model)
    kinematics.qpos[:] = initial_qpos
    mujoco.mj_forward(model, kinematics)
    feet = kinematics.xpos[ankles].copy()
    initial_feet = feet.copy()
    foot_orientations = kinematics.xmat[ankles].copy().reshape(2, 3, 3)
    initial_orientation = Rotation.from_quat(initial_qpos[[4, 5, 6, 3]])
    base = initial_qpos[:3].copy()
    pelvis = np.r_[base, 0.0]
    joint_positions = initial_qpos[addresses].copy()
    times = [0.0]
    positions = [joint_positions.copy()]
    steps = []
    linear_jacobian = np.zeros((3, model.nv))
    angular_jacobian = np.zeros((3, model.nv))

    def solve_legs(pelvis_goal, foot_goals):
        kinematics.qpos[:3] = pelvis_goal[:3]
        rotation = Rotation.from_euler("x", pelvis_goal[3]) * initial_orientation
        kinematics.qpos[3:7] = rotation.as_quat()[[3, 0, 1, 2]]

        def residual(joint_angles):
            kinematics.qpos[leg_addresses] = joint_angles
            mujoco.mj_forward(model, kinematics)
            return np.concatenate([
                np.r_[
                    kinematics.xpos[ankle] - goal,
                    0.30 * Rotation.from_matrix(
                        kinematics.xmat[ankle].reshape(3, 3) @ orientation.T
                    ).as_rotvec(),
                ]
                for ankle, goal, orientation in zip(ankles, foot_goals, foot_orientations)
            ])

        def jacobian(_joint_angles):
            rows = []
            for ankle in ankles:
                mujoco.mj_jacBody(model, kinematics, linear_jacobian, angular_jacobian, ankle)
                rows.extend((linear_jacobian[:, leg_dofs], 0.30 * angular_jacobian[:, leg_dofs]))
            return np.vstack(rows)

        result = least_squares(
            residual, np.clip(joint_positions[leg_indices], lower + 1e-6, upper - 1e-6),
            jac=jacobian, bounds=(lower, upper), max_nfev=40, ftol=1e-8, gtol=1e-8,
        )
        if not np.all(np.isfinite(result.x)) or np.max(np.abs(result.fun)) > 0.024:
            raise ValueError("Walking pose exceeded the bounded leg IK residual")
        joint_positions[leg_indices] = result.x

    def add_phase(duration, pelvis_goal, foot_goals, swing_side=None):
        nonlocal pelvis, feet
        count = round(duration / PLAN_PERIOD)
        phase_start = times[-1]
        for index in range(1, count + 1):
            u = index / count
            progress = u**3 * (10 - 15 * u + 6 * u**2)
            current_feet = feet + progress * (foot_goals - feet)
            if swing_side is not None:
                current_feet[swing_side, 2] += 64 * LIFT_M * u**3 * (1 - u)**3
            solve_legs(pelvis + progress * (pelvis_goal - pelvis), current_feet)
            times.append(phase_start + duration * u)
            positions.append(joint_positions.copy())
        pelvis, feet = pelvis_goal.copy(), foot_goals.copy()

    for swing_side in (1, 0):
        stance_side = 1 - swing_side
        lateral_sign = 1 if stance_side == 0 else -1
        over_stance = np.r_[base, -0.12 * lateral_sign]
        over_stance[0] = feet[stance_side, 0] - initial_feet[stance_side, 0] + 0.045
        over_stance[1] = 0.057 * lateral_sign
        over_stance[2] -= 0.018
        add_phase(TRANSFER_SEC, over_stance, feet)

        swing_start = times[-1]
        touchdown = feet.copy()
        touchdown[swing_side, 0] += FORWARD_M
        add_phase(SWING_SEC, over_stance, touchdown, swing_side)
        touchdown_time = times[-1]

        settle = over_stance.copy()
        settle[0] = np.mean(feet[:, 0] - initial_feet[:, 0]) + 0.025
        settle[1] = settle[3] = 0.0
        add_phase(RECENTER_SEC, settle, feet)
        add_phase(HOLD_SEC, settle, feet)
        steps.append(Step(swing_side, swing_start, touchdown_time, times[-1]))

    return np.asarray(times), np.asarray(positions), steps


def sustained_duration(mask):
    longest = consecutive = 0
    for sample in mask:
        consecutive = consecutive + 1 if sample else 0
        longest = max(longest, consecutive)
    return longest * MEASURE_PERIOD


def execute_cycle(model, data, actuator_ids, ankles, times, positions, steps):
    feet_start = data.xpos[ankles].copy()
    base_start = data.qpos[:3].copy()
    floor = model.geom("floor").id
    foot_geometries = {
        index: side
        for side, name in enumerate(("left", "right"))
        for index in range(model.ngeom)
        if model.geom(index).name.startswith((f"{name}_foot", f"{name}_toe"))
    }
    weight = float(np.sum(model.body_mass) * abs(model.opt.gravity[2]))
    step_size = model.opt.timestep
    sample_every = round(MEASURE_PERIOD / step_size)
    initial_qpos = data.qpos.copy()
    joint_addresses = model.jnt_qposadr[model.actuator_trnid[actuator_ids, 0]]
    measured_min = initial_qpos[joint_addresses].copy()
    measured_max = measured_min.copy()
    data.qvel[:] = 0.0
    data.ctrl[:] = 0.0
    data.ctrl[actuator_ids] = positions[0]
    mujoco.mj_forward(model, data)
    elapsed_times, loads, ankle_positions, pelvis_positions, tilt = [], [], [], [], []
    for index in range(round((times[-1] + 1.8) / step_size)):
        elapsed = index * step_size
        data.ctrl[actuator_ids] = [
            np.interp(elapsed, times, joint) for joint in positions.T
        ]
        mujoco.mj_step(model, data)
        np.minimum(measured_min, data.qpos[joint_addresses], out=measured_min)
        np.maximum(measured_max, data.qpos[joint_addresses], out=measured_max)
        if index % sample_every == 0:
            elapsed_times.append(elapsed)
            loads.append(stance_loads(model, data, floor, foot_geometries))
            ankle_positions.append(data.xpos[ankles].copy())
            pelvis_positions.append(data.qpos[:3].copy())
            tilt.append(np.max(np.abs(Rotation.from_quat(data.qpos[[4, 5, 6, 3]])
                                      .as_euler("xyz")[:2])))
    elapsed = np.asarray(elapsed_times)
    loads = np.asarray(loads)
    lift = np.asarray(ankle_positions)[:, :, 2] - feet_start[:, 2]
    feet_forward = ankle_positions[-1][:, 0] - feet_start[:, 0]
    minimum_height = float(np.min(np.asarray(pelvis_positions)[:, 2]))
    maximum_tilt = float(np.max(tilt))
    final_pelvis_speed = float(np.linalg.norm(data.qvel[:3]))
    final_double_support = bool(np.all(loads[elapsed >= elapsed[-1] - 0.5, :2] > 0.15 * weight))
    checks = []
    for index, step in enumerate(steps):
        swing, stance = step.side, 1 - step.side
        swing_window = (elapsed >= step.start) & (elapsed < step.touchdown)
        transfer_window = (elapsed >= step.start - 0.3) & (elapsed < step.start)
        # Include the final settling interval after the last commanded waypoint.
        touchdown_end = step.hold_end if index + 1 < len(steps) else elapsed[-1]
        touchdown_window = (elapsed >= step.touchdown) & (elapsed < touchdown_end)
        clearance = float(np.max(lift[swing_window, swing]))
        single_support = sustained_duration(
            swing_window & (loads[:, swing] < 0.016 * weight)
            & (loads[:, stance] > 0.63 * weight) & (lift[:, swing] >= 0.006)
        )
        planted = sustained_duration(touchdown_window & np.all(loads[:, :2] > 0.15 * weight, axis=1))
        load_transfer = float(np.mean(loads[transfer_window, stance]) / weight)
        checks.append({
            "swing_foot": ("left", "right")[swing],
            "stance_load_fraction_before_swing": round(load_transfer, 3),
            "ankle_clearance_m": round(clearance, 4),
            "single_support_s": round(single_support, 2),
            "double_support_after_touchdown_s": round(planted, 2),
            "passed": load_transfer >= 0.70 and single_support >= 0.08 and planted >= 0.10,
        })
    report = {
        "steps": checks,
        "minimum_pelvis_height_m": round(minimum_height, 4),
        "maximum_pelvis_tilt_rad": round(maximum_tilt, 4),
        "pelvis_forward_m": round(float(pelvis_positions[-1][0] - base_start[0]), 4),
        "final_pelvis_speed_m_s": round(final_pelvis_speed, 4),
        "ankle_forward_m": np.round(feet_forward, 4).tolist(),
        "final_double_support": final_double_support,
        "standalone_passed": all(check["passed"] for check in checks)
        and final_double_support and final_pelvis_speed < 0.035
        and minimum_height > initial_qpos[2] - 0.08
        and maximum_tilt < 0.25 and np.max(loads[:, 2]) < 1.0
        and bool(np.all(feet_forward > 0.012)),
    }
    return report, measured_min, measured_max


def main():
    model = mujoco.MjModel.from_xml_path(str(MODEL))
    data = mujoco.MjData(model)
    controller = yaml.safe_load(CONTROLLER.read_text())
    names = controller["/**/position_trajectory_controller"]["ros__parameters"]["joints"]
    actuator_ids = np.array([model.actuator(f"motor_{name}").id for name in names])
    ankles = [model.body(f"{side}_ankle_roll_link").id for side in ("left", "right")]
    position_servo = np.isclose(
        model.actuator_biasprm[actuator_ids, 1], -model.actuator_gainprm[actuator_ids, 0]
    )
    if len(set(actuator_ids)) != 23 or not np.all(
        (model.actuator_biastype[actuator_ids] == mujoco.mjtBias.mjBIAS_AFFINE) & position_servo
    ):
        raise ValueError("Expected 23 unique native position actuators")

    mujoco.mj_resetDataKeyframe(model, data, model.key("standing").id)
    data.ctrl[actuator_ids] = data.qpos[model.jnt_qposadr[model.actuator_trnid[actuator_ids, 0]]]
    for _ in range(round(1.0 / model.opt.timestep)):
        mujoco.mj_step(model, data)
    times, positions, steps = plan_cycle(model, data.qpos.copy(), names, actuator_ids, ankles)
    lowest, highest = model.actuator_ctrlrange[actuator_ids].T
    if (
        not np.all(np.isfinite(positions))
        or np.any(positions < lowest - 1e-9)
        or np.any(positions > highest + 1e-9)
    ):
        raise ValueError("A walking goal exceeded the model's position limits")
    result, measured_min, measured_max = execute_cycle(
        model, data, actuator_ids, ankles, times, positions, steps
    )
    contract = json.loads(ROS_JOINT_CONTRACT.read_text())
    limits = {joint["joint_name"]: joint["position_limit"] for joint in contract["joints"]}
    # Match the default warning margin configured by joint_limit_checker_node.
    warning_margin_rad = 0.05
    result["ros_joint_limit_conflicts"] = [
        {"joint": name, "minimum_rad": round(float(low), 4), "maximum_rad": round(float(high), 4)}
        for name, low, high in zip(names, measured_min, measured_max)
        if limits[name]["limited"] and (
            low <= limits[name]["lower_rad"] + warning_margin_rad
            or high >= limits[name]["upper_rad"] - warning_margin_rad
        )
    ]
    result["ros_position_margin_passed"] = not result["ros_joint_limit_conflicts"]
    print(json.dumps(result, indent=2))
    return 0 if result["standalone_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
