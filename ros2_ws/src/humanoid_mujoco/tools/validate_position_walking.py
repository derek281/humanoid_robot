#!/usr/bin/env python3
"""Qualify an alternating position-controlled step pair in standalone MuJoCo."""

import argparse
from contextlib import contextmanager
from dataclasses import dataclass, replace
from itertools import count
import json
from pathlib import Path
import sys
import threading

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
ROS_POSITION_WARNING_MARGIN_RAD = 0.05
MIN_CYCLE_ADVANCE_M = 0.012
FORWARD_TRANSITION_SEC = 1.85
FORWARD_ANKLE_ROLL_SCALE = 0.94
TRANSFER_SEC = 1.60
SWING_SEC = 0.65
RECENTER_SEC = 0.40
HOLD_SEC = 0.80
DIRECTIONS = {"forward": (1, 0), "left": (0, 1), "right": (0, -1), "backward": (-1, 0)}
TRANSFER_X_M = 0.045
CROUCH_M = 0.018


@dataclass(frozen=True)
class Step:
    side: int
    start: float
    touchdown: float
    hold_end: float


@dataclass(frozen=True)
class Gait:
    stride_m: float
    lift_m: float
    transfer_y_m: float
    settle_x_m: float
    transfer_x_m: float = TRANSFER_X_M
    crouch_m: float = CROUCH_M
    transfer_roll_rad: float = 0.12
    touchdown_offset_m: float = 0.0
    transfer_pitch_rad: float = 0.0
    preload_lift_m: float = 0.0
    swing_pitch_rad: float = 0.0
    swing_orientation_weight: float = 0.30
    pitch_limit_reserve_rad: float = 0.0
    recenter_sec: float = RECENTER_SEC
    landing_sec: float = 0.0


GAITS = {
    "forward": Gait(
        stride_m=0.03223,
        lift_m=0.06684,
        transfer_y_m=0.04235,
        settle_x_m=0.03660,
        transfer_x_m=0.03986,
        crouch_m=0.00455,
        transfer_roll_rad=-0.11631,
        touchdown_offset_m=-0.00316,
        transfer_pitch_rad=0.01370,
        preload_lift_m=0.00490,
        swing_pitch_rad=0.21746,
        swing_orientation_weight=0.04037,
        pitch_limit_reserve_rad=0.08666,
        recenter_sec=0.37,
        landing_sec=0.12,
    ),
    "left": Gait(0.015, 0.045, 0.057, 0.025),
    "right": Gait(0.030, 0.035, 0.053, 0.025),
    "backward": Gait(0.055, 0.035, 0.052, 0.035),
}

FORWARD_REPEAT_GAIT = replace(
    GAITS["forward"],
    stride_m=0.043,
    lift_m=0.060,
    transfer_x_m=0.03686,
    settle_x_m=0.03260,
    transfer_roll_rad=-0.12431,
)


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


def plan_cycle(model, initial_qpos, names, actuator_ids, ankles, direction, gait, limits,
               standing_ankle_center=None):
    joint_ids = model.actuator_trnid[actuator_ids, 0]
    addresses = model.jnt_qposadr[joint_ids]
    leg_indices = np.array([
        index for index, name in enumerate(names)
        if any(part in name for part in ("_hip_", "_knee_", "_ankle_"))
    ])
    leg_addresses = addresses[leg_indices]
    leg_dofs = model.jnt_dofadr[joint_ids[leg_indices]]
    lower, upper = model.actuator_ctrlrange[actuator_ids[leg_indices]].T.copy()
    if len(leg_indices) != 12:
        raise ValueError("Expected six position-controlled joints per leg")
    if gait.pitch_limit_reserve_rad:
        for leg_index, name_index in enumerate(leg_indices):
            name = names[name_index]
            limit = limits[name]
            if limit["limited"]:
                # Reserve room for measured position lag and overshoot under load.
                reserve = gait.pitch_limit_reserve_rad if "_pitch_" in name else 0.064
                lower[leg_index] = max(lower[leg_index], limit["lower_rad"] + reserve)
                upper[leg_index] = min(upper[leg_index], limit["upper_rad"] - reserve)

    kinematics = mujoco.MjData(model)
    kinematics.qpos[:] = initial_qpos
    mujoco.mj_forward(model, kinematics)
    feet = kinematics.xpos[ankles].copy()
    initial_feet = feet.copy()
    foot_orientations = kinematics.xmat[ankles].copy().reshape(2, 3, 3)
    initial_orientation = Rotation.from_quat(initial_qpos[[4, 5, 6, 3]])
    # Re-anchor the pelvis targets to the current support feet on each cycle.
    # Accumulating an offset from the last measured pelvis would drift the
    # nominal transfer further ahead of the feet at every cycle.
    base = initial_qpos[:3]
    origin = (
        np.zeros(2) if standing_ankle_center is None
        else np.mean(feet, axis=0)[:2] - standing_ankle_center[:2]
    )
    pelvis = np.r_[initial_qpos[:3], 0.0, 0.0]
    joint_positions = initial_qpos[addresses].copy()
    times = [0.0]
    positions = [joint_positions.copy()]
    steps = []
    linear_jacobian = np.zeros((3, model.nv))
    angular_jacobian = np.zeros((3, model.nv))

    def solve_legs(pelvis_goal, foot_goals, swing_side, swing_profile):
        kinematics.qpos[:3] = pelvis_goal[:3]
        rotation = Rotation.from_euler("xy", pelvis_goal[3:]) * initial_orientation
        kinematics.qpos[3:7] = rotation.as_quat()[[3, 0, 1, 2]]
        orientations = foot_orientations.copy()
        orientation_weights = [0.30, 0.30]
        if swing_side is not None:
            # Let the airborne foot pitch while the knee bends. Restore its
            # contact orientation smoothly at touchdown.
            pitch = Rotation.from_euler("y", gait.swing_pitch_rad * swing_profile)
            orientations[swing_side] = pitch.as_matrix() @ orientations[swing_side]
            orientation_weights[swing_side] += (gait.swing_orientation_weight - 0.30) * swing_profile

        def residual(joint_angles):
            kinematics.qpos[leg_addresses] = joint_angles
            mujoco.mj_kinematics(model, kinematics)
            return np.concatenate([
                np.r_[
                    kinematics.xpos[ankle] - goal,
                    weight * Rotation.from_matrix(
                        kinematics.xmat[ankle].reshape(3, 3) @ orientation.T
                    ).as_rotvec(),
                ]
                for ankle, goal, orientation, weight in zip(
                    ankles, foot_goals, orientations, orientation_weights,
                )
            ])

        def jacobian(_joint_angles):
            mujoco.mj_comPos(model, kinematics)
            rows = []
            for ankle, weight in zip(ankles, orientation_weights):
                mujoco.mj_jacBody(model, kinematics, linear_jacobian, angular_jacobian, ankle)
                rows.extend((linear_jacobian[:, leg_dofs], weight * angular_jacobian[:, leg_dofs]))
            return np.vstack(rows)

        result = least_squares(
            residual, np.clip(joint_positions[leg_indices], lower + 1e-6, upper - 1e-6),
            jac=jacobian, bounds=(lower, upper), max_nfev=40, ftol=1e-8, gtol=1e-8,
        )
        if not np.all(np.isfinite(result.x)) or np.max(np.abs(result.fun)) > 0.045:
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
            swing_profile = 64 * u**3 * (1 - u)**3
            if swing_side is not None:
                current_feet[swing_side, 2] += gait.lift_m * swing_profile
            solve_legs(pelvis + progress * (pelvis_goal - pelvis), current_feet, swing_side, swing_profile)
            times.append(phase_start + duration * u)
            positions.append(joint_positions.copy())
        pelvis, feet = pelvis_goal.copy(), foot_goals.copy()

    for swing_side in ((0, 1) if direction[1] > 0 else (1, 0)):
        stance_side = 1 - swing_side
        lateral_sign = 1 if stance_side == 0 else -1
        over_stance = np.r_[base, -gait.transfer_roll_rad * lateral_sign, gait.transfer_pitch_rad]
        over_stance[0] = origin[0] + feet[stance_side, 0] - initial_feet[stance_side, 0] + gait.transfer_x_m
        over_stance[1] = origin[1] + np.mean(feet[:, 1] - initial_feet[:, 1]) + gait.transfer_y_m * lateral_sign
        over_stance[2] -= gait.crouch_m
        previous_height = feet[swing_side, 2]
        transfer_feet = feet.copy()
        transfer_feet[swing_side, 2] += gait.preload_lift_m
        add_phase(TRANSFER_SEC, over_stance, transfer_feet)

        swing_start = times[-1]
        touchdown = feet.copy()
        touchdown[swing_side, :2] += gait.stride_m * direction
        touchdown[swing_side, 2] = previous_height + gait.touchdown_offset_m
        add_phase(SWING_SEC, over_stance, touchdown, swing_side)
        touchdown_time = times[-1]

        settle = over_stance.copy()
        settle[0] = origin[0] + np.mean(feet[:, 0] - initial_feet[:, 0]) + gait.settle_x_m
        settle[1] = origin[1] + np.mean(feet[:, 1] - initial_feet[:, 1])
        settle[3] = 0.0
        if gait.landing_sec:
            landing = over_stance.copy()
            landing[1] += (settle[1] - landing[1]) * 0.30
            landing[3] *= 0.70
            add_phase(gait.landing_sec, landing, feet)
        add_phase(gait.recenter_sec, settle, feet)
        add_phase(HOLD_SEC, settle, feet)
        steps.append(Step(swing_side, swing_start, touchdown_time, times[-1]))

    return np.asarray(times), np.asarray(positions), steps


def sustained_duration(mask):
    longest = consecutive = 0
    for sample in mask:
        consecutive = consecutive + 1 if sample else 0
        longest = max(longest, consecutive)
    return longest * MEASURE_PERIOD


def execute_cycle(model, data, actuator_ids, ankles, times, positions, steps, direction, viewer=None):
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
    mujoco.mj_forward(model, data)
    elapsed_times, loads, ankle_positions, pelvis_positions, tilt = [], [], [], [], []
    sample_times = np.arange(round((times[-1] + 1.8) / step_size)) * step_size
    controls = np.column_stack([np.interp(sample_times, times, joint) for joint in positions.T])
    for index, (elapsed, control) in enumerate(zip(sample_times, controls)):
        data.ctrl[actuator_ids] = control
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
            if viewer is not None and index % (2 * sample_every) == 0:
                if not viewer.is_running():
                    raise ValueError("MuJoCo viewer was closed")
                viewer.sync()
    elapsed = np.asarray(elapsed_times)
    loads = np.asarray(loads)
    lift = np.asarray(ankle_positions)[:, :, 2] - feet_start[:, 2]
    ankle_displacement = ankle_positions[-1][:, :2] - feet_start[:, :2]
    pelvis_displacement = pelvis_positions[-1][:2] - base_start[:2]
    advance = pelvis_displacement @ direction
    cross_track = pelvis_displacement @ np.array([-direction[1], direction[0]])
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
        "pelvis_displacement_xy_m": np.round(pelvis_displacement, 4).tolist(),
        "final_pelvis_speed_m_s": round(final_pelvis_speed, 4),
        "ankle_displacement_xy_m": np.round(ankle_displacement, 4).tolist(),
        "final_double_support": final_double_support,
        "standalone_passed": bool(
            all(check["passed"] for check in checks)
            and final_double_support and final_pelvis_speed < 0.035
            and minimum_height > initial_qpos[2] - 0.08
            and maximum_tilt < 0.25 and np.max(loads[:, 2]) < 1.0
            and np.all(ankle_displacement @ direction > MIN_CYCLE_ADVANCE_M)
            and advance > MIN_CYCLE_ADVANCE_M and abs(cross_track) < advance
        ),
    }
    return report, measured_min, measured_max


def forward_cycle_references(model, data, names, actuator_ids, ankles, direction, limits):
    """Generate both lead-foot variants around the model's standing joint offsets."""
    times, positions, steps = plan_cycle(
        model, data.qpos, names, actuator_ids, ankles, direction, FORWARD_REPEAT_GAIT, limits,
    )
    joints = model.actuator_trnid[actuator_ids, 0]
    addresses = model.jnt_qposadr[joints]
    neutral = model.key("standing").qpos[addresses]
    roll_indices = [names.index(f"{side}_ankle_roll_joint") for side in ("left", "right")]
    positions[:, roll_indices] = neutral[roll_indices] + FORWARD_ANKLE_ROLL_SCALE * (
        positions[:, roll_indices] - neutral[roll_indices]
    )
    reflected = positions.copy()
    for side, opposite in (("left", "right"), ("right", "left")):
        for joint in ("hip_pitch", "hip_roll", "hip_yaw", "knee", "ankle_pitch", "ankle_roll"):
            index = names.index(f"{side}_{joint}_joint")
            source = names.index(f"{opposite}_{joint}_joint")
            # With the ASIMOV joint axes, all six leg angles reverse sign under
            # sagittal reflection. The upper body stays at its standing targets.
            reflected[:, index] = neutral[index] - (positions[:, source] - neutral[source])
    return [
        (times, positions, steps),
        (times, reflected, [replace(step, side=1 - step.side) for step in steps]),
    ]


def transition_to_cycle(reference, positions_now):
    """Enter the next cycle smoothly from measured positions without a physics reset."""
    times, positions, steps = reference
    duration = FORWARD_TRANSITION_SEC
    transition_times = np.linspace(0.0, duration, round(duration / PLAN_PERIOD), endpoint=False)
    progress = transition_times[:, None] / duration
    blend = progress**3 * (10 + progress * (-15 + 6 * progress))
    transition = positions_now + blend * (positions[0] - positions_now)
    return (
        np.r_[transition_times, times + duration],
        np.vstack((transition, positions)),
        [
            Step(step.side, step.start + duration, step.touchdown + duration, step.hold_end + duration)
            for step in steps
        ],
    )


@contextmanager
def walking_viewer(model, data, enabled):
    if not enabled:
        yield None
        return
    from mujoco import viewer

    existing_threads = set(threading.enumerate())
    window = viewer.launch_passive(model, data)
    viewer_threads = set(threading.enumerate()) - existing_threads
    try:
        with window.lock():
            window.cam.type = mujoco.mjtCamera.mjCAMERA_TRACKING
            window.cam.trackbodyid = model.body("pelvis_link").id
            window.cam.distance = 2.4
        yield window
    finally:
        # Passive viewer shutdown is asynchronous. Keep the model and data
        # alive until the rendering thread has released them.
        window.close()
        for thread in viewer_threads:
            thread.join(timeout=5)


def run_walking(direction_name, cycles, require_ros_margin, *, distance_m=None, show_viewer=False):
    direction = np.array(DIRECTIONS[direction_name])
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
    # Begin from the settled standing pose. Consecutive cycles keep the
    # simulated position, velocity, and contact state from the previous cycle.
    data.qvel[:] = 0.0
    mujoco.mj_forward(model, data)
    standing_ankle_center = np.mean(data.xpos[ankles], axis=0)
    contract = json.loads(ROS_JOINT_CONTRACT.read_text())
    limits = {joint["joint_name"]: joint["position_limit"] for joint in contract["joints"]}
    results = []
    start_xy = data.qpos[:2].copy()
    qualified_xy = start_xy.copy()
    pass_key = "qualified" if require_ros_margin or distance_m is not None else "standalone_passed"
    repeating_forward = direction_name == "forward" and (cycles > 1 or distance_m is not None)
    if repeating_forward:
        references = forward_cycle_references(model, data, names, actuator_ids, ankles, direction, limits)
        addresses = model.jnt_qposadr[model.actuator_trnid[actuator_ids, 0]]
    next_progress_m = 1
    cycle_indices = count() if distance_m is not None else range(cycles)
    with walking_viewer(model, data, show_viewer) as viewer:
        for index in cycle_indices:
            try:
                if repeating_forward:
                    plan = references[index % len(references)]
                    if index:
                        plan = transition_to_cycle(plan, data.qpos[addresses])
                else:
                    plan = plan_cycle(
                        model, data.qpos.copy(), names, actuator_ids, ankles, direction, GAITS[direction_name], limits,
                        standing_ankle_center if index else None,
                    )
                result = qualify_cycle(
                    model, data, names, actuator_ids, ankles, direction, limits, plan, viewer,
                )
            except ValueError as error:
                result = {"standalone_passed": False, "qualified": False, "reason": str(error)}
            results.append(result)
            if not result[pass_key]:
                break
            qualified_xy = data.qpos[:2].copy()
            if distance_m is not None:
                advance = (qualified_xy - start_xy) @ direction
                if advance >= next_progress_m:
                    print(f"{advance:.2f} / {distance_m:g} m after {index + 1} step pairs", file=sys.stderr, flush=True)
                    next_progress_m = int(advance) + 1
                if advance >= distance_m:
                    break
    if distance_m is not None:
        displacement = qualified_xy - start_xy
        advance = float(displacement @ direction)
        reached = advance >= distance_m
        return {
            "target_distance_m": distance_m,
            "planned_stride_m": FORWARD_REPEAT_GAIT.stride_m,
            "qualified_forward_distance_m": round(advance, 4),
            "qualified_displacement_xy_m": np.round(displacement, 4).tolist(),
            "cycles_completed": sum(result[pass_key] for result in results),
            "standalone_passed": reached,
            "qualified": reached,
            "last_cycle": results[-1],
        }
    if cycles == 1:
        return results[0]
    return {
        "cycles_requested": cycles,
        "cycles_completed": sum(result[pass_key] for result in results),
        "standalone_passed": len(results) == cycles and all(result["standalone_passed"] for result in results),
        "qualified": len(results) == cycles and all(result["qualified"] for result in results),
        "cycle_results": results,
    }


def qualify_cycle(model, data, names, actuator_ids, ankles, direction, limits, plan, viewer):
    times, positions, steps = plan
    lowest, highest = model.actuator_ctrlrange[actuator_ids].T
    if (
        not np.all(np.isfinite(positions))
        or np.any(positions < lowest - 1e-9)
        or np.any(positions > highest + 1e-9)
    ):
        raise ValueError("A walking goal exceeded the model's position limits")
    result, measured_min, measured_max = execute_cycle(
        model, data, actuator_ids, ankles, times, positions, steps, direction, viewer,
    )
    result["ros_joint_limit_conflicts"] = position_margin_conflicts(
        names, measured_min, measured_max, limits,
    )
    result["ros_target_limit_conflicts"] = position_margin_conflicts(
        names, np.min(positions, axis=0), np.max(positions, axis=0), limits,
    )
    result["ros_position_margin_passed"] = not (
        result["ros_joint_limit_conflicts"] or result["ros_target_limit_conflicts"]
    )
    result["qualified"] = result["standalone_passed"] and result["ros_position_margin_passed"]
    return result


def position_margin_conflicts(names, minimum, maximum, limits):
    """Apply the joint limit checker's warning margin to a position envelope."""
    return [
        {"joint": name, "minimum_rad": round(float(low), 4), "maximum_rad": round(float(high), 4)}
        for name, low, high in zip(names, minimum, maximum)
        if limits[name]["limited"] and (
            low <= limits[name]["lower_rad"] + ROS_POSITION_WARNING_MARGIN_RAD
            or high >= limits[name]["upper_rad"] - ROS_POSITION_WARNING_MARGIN_RAD
        )
    ]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--direction", choices=(*DIRECTIONS, "all"), default="forward")
    duration = parser.add_mutually_exclusive_group()
    duration.add_argument("--cycles", type=int, default=1,
                          help="Test this many consecutive step pairs without resetting the simulation.")
    duration.add_argument("--distance-m", type=float,
                          help="Require this much qualified forward travel in one continuous simulation.")
    parser.add_argument("--require-ros-margin", action="store_true",
                        help="Fail if a measured or commanded position enters the ROS warning margin.")
    parser.add_argument("--viewer", action="store_true", help="Show the same simulation in the MuJoCo viewer.")
    args = parser.parse_args()
    if args.cycles < 1:
        parser.error("--cycles must be positive")
    if args.distance_m is not None and (
        args.direction != "forward" or not np.isfinite(args.distance_m) or args.distance_m <= 0
    ):
        parser.error("--distance-m requires a positive finite distance and --direction forward")
    require_ros_margin = args.require_ros_margin or args.distance_m is not None
    directions = DIRECTIONS if args.direction == "all" else (args.direction,)
    results = {}
    for name in directions:
        try:
            results[name] = run_walking(
                name, args.cycles, require_ros_margin, distance_m=args.distance_m, show_viewer=args.viewer,
            )
        except ValueError as error:
            results[name] = {"standalone_passed": False, "qualified": False, "reason": str(error)}
    print(json.dumps(results, indent=2))
    check = "qualified" if require_ros_margin else "standalone_passed"
    return 0 if all(result[check] for result in results.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
