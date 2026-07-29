#!/usr/bin/env python3

"""
Audit model-based nominal static effort feedforward for ASIMOV v1.

This tool is intentionally read-only.

Inputs
------
- Canonical unconstrained MuJoCo model.
- Section 05-06.17 joint/actuator mapping.
- Section 05-06.19 posture-controller effort limits.

Computation
-----------
1. Load the model at qpos0.
2. Set qvel and qacc to zero.
3. Build current contacts and constraints with mj_forward().
4. Run mj_inverse() for the zero-acceleration nominal condition.
5. Read the required generalized effort at every actuated joint DOF.
6. Convert generalized effort to actuator command using actuator gear.
7. Compare each candidate feedforward command with its configured limit.

Outputs
-------
- Number of contacts and active constraints.
- Residual unactuated floating-base wrench.
- Per-joint inverse-dynamics torque.
- Per-actuator candidate feedforward command.
- Effort-limit utilization.
- Left/right sagittal symmetry differences.

Safety
------
- No ROS command is published.
- No controller is activated.
- No F/T, wrench, CoP, force-z, or measured contact-force topic is used.
- The result is a candidate for review, not an automatically accepted
  real-robot command.
"""

from __future__ import annotations

import math
from pathlib import Path

import mujoco
import yaml


WORKSPACE = Path(
    "/home/member1/robot_project/humanoid_robot/ros2_ws"
)

MODEL_PATH = (
    WORKSPACE
    / "src/humanoid_mujoco/models/asimo/xmls/asimov_integration.xml"
)

CONTRACT_PATH = (
    WORKSPACE
    / "src/humanoid_control/config/nominal_standing_pose.yaml"
)

CONTROLLER_CONFIG_PATH = (
    WORKSPACE
    / "src/humanoid_control/config/"
    "nominal_posture_hold_controller.yaml"
)


for required_path in (
    MODEL_PATH,
    CONTRACT_PATH,
    CONTROLLER_CONFIG_PATH,
):
    if not required_path.is_file():
        raise RuntimeError(
            f"Required file is missing: {required_path}"
        )


model = mujoco.MjModel.from_xml_path(
    str(MODEL_PATH)
)

if (
    int(model.nq) != 34
    or int(model.nv) != 33
    or int(model.nu) != 23
    or int(model.neq) != 0
):
    raise RuntimeError(
        "Expected the unconstrained model with "
        f"nq=34, nv=33, nu=23, neq=0; found "
        f"nq={model.nq}, nv={model.nv}, "
        f"nu={model.nu}, neq={model.neq}"
    )


contract = yaml.safe_load(
    CONTRACT_PATH.read_text(
        encoding="utf-8"
    )
)[
    "section_05_06_17"
]

controller_joint_names = [
    str(value)
    for value in contract[
        "controller_joint_names"
    ]
]

joint_records = {
    str(record["name"]): record
    for record in contract[
        "joints"
    ]
}

controller_configuration = yaml.safe_load(
    CONTROLLER_CONFIG_PATH.read_text(
        encoding="utf-8"
    )
)[
    "nominal_posture_hold_controller"
][
    "ros__parameters"
]

controller_gains = controller_configuration[
    "gains"
]

if len(controller_joint_names) != 23:
    raise RuntimeError(
        "Expected 23 controller joints"
    )


# ----------------------------------------------------------------------
# Construct the nominal zero-velocity, zero-acceleration model state.
# ----------------------------------------------------------------------
data = mujoco.MjData(
    model
)

mujoco.mj_resetData(
    model,
    data,
)

data.qpos[:] = model.qpos0
data.qvel[:] = 0.0
data.qacc[:] = 0.0
data.ctrl[:] = 0.0

# Build body poses, contacts, Jacobians, passive forces and constraints.
mujoco.mj_forward(
    model,
    data,
)

contact_count = int(
    data.ncon
)

constraint_dimension = int(
    data.nefc
)

# mj_forward computes forward acceleration. Restore the requested static
# zero-acceleration condition before invoking inverse dynamics.
data.qacc[:] = 0.0

mujoco.mj_inverse(
    model,
    data,
)


# ----------------------------------------------------------------------
# Inspect the residual wrench on the six unactuated floating-base DOFs.
# Translational and rotational components are reported separately because
# they have different physical units.
# ----------------------------------------------------------------------
base_force_residual = math.sqrt(
    sum(
        float(data.qfrc_inverse[index]) ** 2
        for index in range(3)
    )
)

base_moment_residual = math.sqrt(
    sum(
        float(data.qfrc_inverse[index]) ** 2
        for index in range(3, 6)
    )
)

total_mass = float(
    mujoco.mj_getTotalmass(
        model
    )
)

gravity_magnitude = math.sqrt(
    sum(
        float(value) ** 2
        for value in model.opt.gravity
    )
)

robot_weight = (
    total_mass
    * gravity_magnitude
)


# ----------------------------------------------------------------------
# Calculate the controller-order candidate feedforward vector.
# ----------------------------------------------------------------------
rows = []

candidate_by_joint = {}

for controller_index, joint_name in enumerate(
    controller_joint_names
):
    if joint_name not in joint_records:
        raise RuntimeError(
            f"Missing mapping record: {joint_name}"
        )

    record = joint_records[
        joint_name
    ]

    actuator_index_value = record.get(
        "actuator_index"
    )

    if actuator_index_value is None:
        raise RuntimeError(
            f"Controlled joint has no actuator: {joint_name}"
        )

    actuator_index = int(
        actuator_index_value
    )

    qvel_address = int(
        record[
            "qvel_address"
        ]
    )

    transmission_type = int(
        model.actuator_trntype[
            actuator_index
        ]
    )

    if transmission_type != int(
        mujoco.mjtTrn.mjTRN_JOINT
    ):
        raise RuntimeError(
            f"Actuator is not a joint transmission: {joint_name}"
        )

    gear = float(
        model.actuator_gear[
            actuator_index,
            0,
        ]
    )

    if not math.isfinite(gear) or abs(gear) <= 1.0e-12:
        raise RuntimeError(
            f"Invalid actuator gear for {joint_name}: {gear}"
        )

    generalized_effort = float(
        data.qfrc_inverse[
            qvel_address
        ]
    )

    candidate_command = (
        generalized_effort
        / gear
    )

    effort_limit = float(
        controller_gains[
            joint_name
        ][
            "effort_limit"
        ]
    )

    utilization = (
        100.0
        * abs(candidate_command)
        / effort_limit
    )

    candidate_by_joint[
        joint_name
    ] = candidate_command

    rows.append(
        {
            "controller_index": controller_index,
            "actuator_index": actuator_index,
            "joint_name": joint_name,
            "qvel_address": qvel_address,
            "gear": gear,
            "generalized_effort": generalized_effort,
            "candidate_command": candidate_command,
            "effort_limit": effort_limit,
            "utilization": utilization,
        }
    )


# ----------------------------------------------------------------------
# Report the structural and static model state.
# ----------------------------------------------------------------------
print("Section 05-06.19 nominal static feedforward audit")
print("=" * 112)

print(f"Model nq:                         {model.nq}")
print(f"Model nv:                         {model.nv}")
print(f"Model nu:                         {model.nu}")
print(f"Model neq:                        {model.neq}")
print(f"Nominal contact count:            {contact_count}")
print(f"Constraint-space dimension:       {constraint_dimension}")
print(f"Robot total mass:                 {total_mass:.9f} kg")
print(f"Gravity magnitude:                {gravity_magnitude:.9f} m/s^2")
print(f"Robot weight:                     {robot_weight:.9f} N")
print(
    "Unactuated base-force residual:  "
    f"{base_force_residual:.9f} N"
)
print(
    "Unactuated base-moment residual: "
    f"{base_moment_residual:.9f} N·m"
)

print()
print("Candidate static controller feedforward")
print("-" * 112)
print(
    "ctrl  act   joint name"
    "                              gear"
    "       generalized"
    "       command"
    "       limit"
    "    utilization"
)
print("-" * 112)

for row in rows:
    print(
        f"{row['controller_index']:>4}  "
        f"{row['actuator_index']:>3}   "
        f"{row['joint_name']:<38}"
        f"{row['gear']:>8.3f}"
        f"{row['generalized_effort']:>18.9f}"
        f"{row['candidate_command']:>14.9f}"
        f"{row['effort_limit']:>12.9f}"
        f"{row['utilization']:>11.2f}%"
    )

print("-" * 112)


# ----------------------------------------------------------------------
# Identify the largest candidate commands and any limit violations.
# ----------------------------------------------------------------------
print()
print("Largest candidate feedforward commands")
print("-" * 88)

for row in sorted(
    rows,
    key=lambda item: abs(
        item[
            "candidate_command"
        ]
    ),
    reverse=True,
)[:12]:
    print(
        f"{row['joint_name']:<38} "
        f"command={row['candidate_command']:+.9f}, "
        f"limit={row['effort_limit']:.9f}, "
        f"utilization={row['utilization']:.2f}%"
    )

over_limit_rows = [
    row
    for row in rows
    if row[
        "utilization"
    ] > 100.0 + 1.0e-6
]

near_limit_rows = [
    row
    for row in rows
    if (
        row[
            "utilization"
        ] >= 80.0
        and row[
            "utilization"
        ] <= 100.0 + 1.0e-6
    )
]


# ----------------------------------------------------------------------
# Compare left/right sagittal candidates. Large disagreement may indicate
# asymmetric geometry, coordinate signs, or an incorrect mapping.
# ----------------------------------------------------------------------
print()
print("Left/right sagittal candidate pairs")
print("-" * 88)

for suffix in (
    "hip_pitch_joint",
    "knee_joint",
    "ankle_pitch_joint",
):
    left_name = (
        "left_"
        + suffix
    )

    right_name = (
        "right_"
        + suffix
    )

    left_value = candidate_by_joint[
        left_name
    ]

    right_value = candidate_by_joint[
        right_name
    ]

    print(
        f"{suffix:<30} "
        f"left={left_value:+.9f}, "
        f"right={right_value:+.9f}, "
        f"sum={left_value + right_value:+.9f}, "
        f"magnitude_difference="
        f"{abs(abs(left_value) - abs(right_value)):.9f}"
    )


print()
if contact_count > 0:
    print(
        "PASS: Nominal contact constraints are present"
    )
else:
    print(
        "STOP: No nominal ground contacts are present"
    )

if not over_limit_rows:
    print(
        "PASS: All inverse-dynamics feedforward candidates "
        "fit within configured effort limits"
    )
else:
    print(
        "STOP: Some inverse-dynamics feedforward candidates "
        "exceed configured effort limits"
    )

if near_limit_rows:
    print(
        "NOTICE: Candidate feedforward is at or above 80% "
        "of the configured limit for:"
    )

    for row in near_limit_rows:
        print(
            f"  {row['joint_name']}: "
            f"{row['utilization']:.2f}%"
        )

if over_limit_rows:
    print(
        "Over-limit candidates:"
    )

    for row in over_limit_rows:
        print(
            f"  {row['joint_name']}: "
            f"{row['utilization']:.2f}%"
        )

print()
print(
    "PASS: Static feedforward audit completed without "
    "publishing any actuator command"
)
