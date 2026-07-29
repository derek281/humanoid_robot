#!/usr/bin/env python3

"""
Audit ASIMOV v1 nominal foot-floor contact equilibrium.

Purpose
-------
The previous inverse-dynamics audit produced very large sagittal joint
commands because the floating-base residual at qpos0 was not near zero.

This tool determines whether that residual is caused by:

- foot-floor penetration;
- non-foot ground contacts;
- robot self-collision;
- an incorrect floating-base height;
- an unfavorable COM/contact-footprint relationship;
- inappropriate use of the forward contact solution as a static inverse
  dynamics solution.

This tool is read-only.

It does not:
- modify the MJCF;
- publish ROS commands;
- activate ros2_control;
- use any F/T sensor;
- use any force topic in a controller.

MuJoCo contact information is used only as an offline simulation diagnostic.
"""

from __future__ import annotations

from dataclasses import dataclass
import math
from pathlib import Path
from typing import List

import mujoco
import numpy as np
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

# Coarse and fine scans change only the floating-base vertical position
# inside temporary MjData objects. The MJCF source is never changed.
COARSE_Z_MIN_M = -0.030
COARSE_Z_MAX_M = +0.030
COARSE_Z_STEP_M = 0.001

FINE_HALF_RANGE_M = 0.0015
FINE_Z_STEP_M = 0.0001

# A characteristic lever length used only to normalize force and moment
# when ranking scan candidates.
MOMENT_NORMALIZATION_LENGTH_M = 0.30


@dataclass
class ContactRecord:
    """One MuJoCo contact record."""

    index: int
    geom1_name: str
    geom2_name: str
    body1_name: str
    body2_name: str
    distance_m: float
    normal_force: float
    position_x: float
    position_y: float
    position_z: float
    world_contact: bool
    self_contact: bool


@dataclass
class Evaluation:
    """Static diagnostic result for one floating-base height offset."""

    z_offset_m: float
    contact_count: int
    world_contact_count: int
    self_contact_count: int
    minimum_contact_distance_m: float
    maximum_penetration_m: float
    contact_x_min: float
    contact_x_max: float
    contact_y_min: float
    contact_y_max: float
    com_x: float
    com_y: float
    com_z: float
    base_force_residual_n: float
    base_moment_residual_nm: float
    forward_base_linear_accel: float
    forward_base_angular_accel: float
    score: float
    contacts: List[ContactRecord]
    bias_effort_by_joint: dict[str, float]
    inverse_effort_by_joint: dict[str, float]


def object_name(
    model: mujoco.MjModel,
    object_type: mujoco.mjtObj,
    object_id: int,
) -> str:
    """Return a MuJoCo object name or a stable fallback."""

    name = mujoco.mj_id2name(
        model,
        object_type,
        int(object_id),
    )

    if name is None:
        return f"<unnamed:{int(object_id)}>"

    return str(name)


def calculate_robot_com(
    model: mujoco.MjModel,
    data: mujoco.MjData,
) -> np.ndarray:
    """Calculate the mass-weighted whole-robot COM in world coordinates."""

    body_masses = np.asarray(
        model.body_mass[1:],
        dtype=float,
    )

    body_positions = np.asarray(
        data.xipos[1:],
        dtype=float,
    )

    total_mass = float(
        np.sum(body_masses)
    )

    if total_mass <= 0.0:
        raise RuntimeError(
            "Robot body mass is not positive"
        )

    return np.sum(
        body_masses[:, None]
        * body_positions,
        axis=0,
    ) / total_mass


def collect_contacts(
    model: mujoco.MjModel,
    data: mujoco.MjData,
) -> List[ContactRecord]:
    """Read contact geometry and diagnostic contact-force magnitude."""

    records: List[ContactRecord] = []

    for contact_index in range(
        int(data.ncon)
    ):
        contact = data.contact[
            contact_index
        ]

        geom1_id = int(
            contact.geom1
        )

        geom2_id = int(
            contact.geom2
        )

        body1_id = int(
            model.geom_bodyid[
                geom1_id
            ]
        )

        body2_id = int(
            model.geom_bodyid[
                geom2_id
            ]
        )

        world_contact = bool(
            body1_id == 0
            or body2_id == 0
        )

        self_contact = bool(
            body1_id != 0
            and body2_id != 0
        )

        # mj_contactForce returns force in the contact coordinate frame.
        # Its first component is the normal-force component. This value is
        # diagnostic only and never enters a controller.
        contact_force = np.zeros(
            6,
            dtype=float,
        )

        mujoco.mj_contactForce(
            model,
            data,
            contact_index,
            contact_force,
        )

        position = np.asarray(
            contact.pos,
            dtype=float,
        )

        records.append(
            ContactRecord(
                index=contact_index,
                geom1_name=object_name(
                    model,
                    mujoco.mjtObj.mjOBJ_GEOM,
                    geom1_id,
                ),
                geom2_name=object_name(
                    model,
                    mujoco.mjtObj.mjOBJ_GEOM,
                    geom2_id,
                ),
                body1_name=object_name(
                    model,
                    mujoco.mjtObj.mjOBJ_BODY,
                    body1_id,
                ),
                body2_name=object_name(
                    model,
                    mujoco.mjtObj.mjOBJ_BODY,
                    body2_id,
                ),
                distance_m=float(
                    contact.dist
                ),
                normal_force=float(
                    contact_force[0]
                ),
                position_x=float(
                    position[0]
                ),
                position_y=float(
                    position[1]
                ),
                position_z=float(
                    position[2]
                ),
                world_contact=world_contact,
                self_contact=self_contact,
            )
        )

    return records


def evaluate_offset(
    model: mujoco.MjModel,
    controller_joint_names: List[str],
    qvel_address_by_joint: dict[str, int],
    z_offset_m: float,
    robot_weight_n: float,
) -> Evaluation:
    """Evaluate contacts and inverse residual for one pelvis-height offset."""

    data = mujoco.MjData(
        model
    )

    mujoco.mj_resetData(
        model,
        data,
    )

    data.qpos[:] = model.qpos0

    # qpos[0:3] is the root free-joint world position.
    data.qpos[2] += float(
        z_offset_m
    )

    data.qvel[:] = 0.0
    data.qacc[:] = 0.0
    data.ctrl[:] = 0.0

    mujoco.mj_forward(
        model,
        data,
    )

    forward_base_linear_accel = float(
        np.linalg.norm(
            np.asarray(
                data.qacc[0:3],
                dtype=float,
            )
        )
    )

    forward_base_angular_accel = float(
        np.linalg.norm(
            np.asarray(
                data.qacc[3:6],
                dtype=float,
            )
        )
    )

    contacts = collect_contacts(
        model,
        data,
    )

    world_contacts = [
        contact
        for contact in contacts
        if contact.world_contact
    ]

    self_contacts = [
        contact
        for contact in contacts
        if contact.self_contact
    ]

    if contacts:
        minimum_contact_distance_m = min(
            contact.distance_m
            for contact in contacts
        )
    else:
        minimum_contact_distance_m = math.inf

    maximum_penetration_m = max(
        0.0,
        -minimum_contact_distance_m,
    ) if contacts else 0.0

    if world_contacts:
        contact_x_min = min(
            contact.position_x
            for contact in world_contacts
        )

        contact_x_max = max(
            contact.position_x
            for contact in world_contacts
        )

        contact_y_min = min(
            contact.position_y
            for contact in world_contacts
        )

        contact_y_max = max(
            contact.position_y
            for contact in world_contacts
        )

    else:
        contact_x_min = math.nan
        contact_x_max = math.nan
        contact_y_min = math.nan
        contact_y_max = math.nan

    com = calculate_robot_com(
        model,
        data,
    )

    # qfrc_bias contains gravity and velocity-dependent generalized forces.
    # At zero velocity it provides the bias/gravity component independently
    # of the contact-conditioned inverse result.
    bias_effort_by_joint = {
        joint_name: float(
            data.qfrc_bias[
                qvel_address_by_joint[
                    joint_name
                ]
            ]
            - data.qfrc_passive[
                qvel_address_by_joint[
                    joint_name
                ]
            ]
        )
        for joint_name in controller_joint_names
    }

    # Request zero generalized acceleration and calculate the inverse force
    # associated with MuJoCo's current contact-constraint solution.
    data.qacc[:] = 0.0

    mujoco.mj_inverse(
        model,
        data,
    )

    base_force_residual_n = float(
        np.linalg.norm(
            np.asarray(
                data.qfrc_inverse[0:3],
                dtype=float,
            )
        )
    )

    base_moment_residual_nm = float(
        np.linalg.norm(
            np.asarray(
                data.qfrc_inverse[3:6],
                dtype=float,
            )
        )
    )

    inverse_effort_by_joint = {
        joint_name: float(
            data.qfrc_inverse[
                qvel_address_by_joint[
                    joint_name
                ]
            ]
        )
        for joint_name in controller_joint_names
    }

    # Rank physically plausible candidates first.
    # Large penalties prevent self-colliding and no-ground-contact states
    # from being selected merely because one residual component is small.
    score = (
        base_force_residual_n
        / max(
            robot_weight_n,
            1.0e-9,
        )
        + base_moment_residual_nm
        / max(
            robot_weight_n
            * MOMENT_NORMALIZATION_LENGTH_M,
            1.0e-9,
        )
        + 100.0
        * len(
            self_contacts
        )
        + (
            100.0
            if not world_contacts
            else 0.0
        )
        + 20.0
        * max(
            0.0,
            maximum_penetration_m
            - 0.003,
        )
        / 0.003
    )

    return Evaluation(
        z_offset_m=float(
            z_offset_m
        ),
        contact_count=len(
            contacts
        ),
        world_contact_count=len(
            world_contacts
        ),
        self_contact_count=len(
            self_contacts
        ),
        minimum_contact_distance_m=float(
            minimum_contact_distance_m
        ),
        maximum_penetration_m=float(
            maximum_penetration_m
        ),
        contact_x_min=float(
            contact_x_min
        ),
        contact_x_max=float(
            contact_x_max
        ),
        contact_y_min=float(
            contact_y_min
        ),
        contact_y_max=float(
            contact_y_max
        ),
        com_x=float(
            com[0]
        ),
        com_y=float(
            com[1]
        ),
        com_z=float(
            com[2]
        ),
        base_force_residual_n=base_force_residual_n,
        base_moment_residual_nm=base_moment_residual_nm,
        forward_base_linear_accel=forward_base_linear_accel,
        forward_base_angular_accel=forward_base_angular_accel,
        score=float(
            score
        ),
        contacts=contacts,
        bias_effort_by_joint=bias_effort_by_joint,
        inverse_effort_by_joint=inverse_effort_by_joint,
    )


def print_contact_table(
    evaluation: Evaluation,
) -> None:
    """Print every contact for one evaluated state."""

    print()
    print(
        f"Contact table at z offset "
        f"{evaluation.z_offset_m * 1000.0:+.3f} mm"
    )

    print("-" * 150)

    print(
        "idx  type   geom 1 / body 1"
        "                              geom 2 / body 2"
        "                              dist(mm)"
        "   normal-force"
        "      position xyz (m)"
    )

    print("-" * 150)

    for contact in evaluation.contacts:
        contact_type = (
            "WORLD"
            if contact.world_contact
            else "SELF"
        )

        print(
            f"{contact.index:>3}  "
            f"{contact_type:<5}  "
            f"{contact.geom1_name} / {contact.body1_name:<40}"
            f"{contact.geom2_name} / {contact.body2_name:<40}"
            f"{contact.distance_m * 1000.0:>10.4f}"
            f"{contact.normal_force:>15.6f}"
            f"   "
            f"({contact.position_x:+.5f}, "
            f"{contact.position_y:+.5f}, "
            f"{contact.position_z:+.5f})"
        )

    print("-" * 150)


if not MODEL_PATH.is_file():
    raise RuntimeError(
        f"Model file is missing: {MODEL_PATH}"
    )

if not CONTRACT_PATH.is_file():
    raise RuntimeError(
        f"Standing contract is missing: {CONTRACT_PATH}"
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
        "Expected unconstrained model dimensions "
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

qvel_address_by_joint = {
    joint_name: int(
        joint_records[
            joint_name
        ][
            "qvel_address"
        ]
    )
    for joint_name
    in controller_joint_names
}

total_mass_kg = float(
    mujoco.mj_getTotalmass(
        model
    )
)

gravity_magnitude = float(
    np.linalg.norm(
        np.asarray(
            model.opt.gravity,
            dtype=float,
        )
    )
)

robot_weight_n = (
    total_mass_kg
    * gravity_magnitude
)

print(
    "Section 05-06.19 nominal contact-equilibrium audit"
)

print("=" * 112)

print(
    f"Model dimensions:             "
    f"nq={model.nq}, nv={model.nv}, "
    f"nu={model.nu}, neq={model.neq}"
)

print(
    f"Robot mass:                  "
    f"{total_mass_kg:.9f} kg"
)

print(
    f"Robot weight:                "
    f"{robot_weight_n:.9f} N"
)

# Evaluate the exact current qpos0 state first.
nominal_evaluation = evaluate_offset(
    model,
    controller_joint_names,
    qvel_address_by_joint,
    0.0,
    robot_weight_n,
)

print()
print("Exact qpos0 diagnostic")
print("-" * 112)

print(
    f"Contacts:                    "
    f"{nominal_evaluation.contact_count}"
)

print(
    f"World contacts:              "
    f"{nominal_evaluation.world_contact_count}"
)

print(
    f"Self contacts:               "
    f"{nominal_evaluation.self_contact_count}"
)

print(
    f"Maximum penetration:         "
    f"{nominal_evaluation.maximum_penetration_m * 1000.0:.6f} mm"
)

print(
    f"Base-force residual:         "
    f"{nominal_evaluation.base_force_residual_n:.9f} N"
)

print(
    f"Base-moment residual:        "
    f"{nominal_evaluation.base_moment_residual_nm:.9f} N·m"
)

print(
    f"Forward base linear accel:   "
    f"{nominal_evaluation.forward_base_linear_accel:.9f} m/s²"
)

print(
    f"Forward base angular accel:  "
    f"{nominal_evaluation.forward_base_angular_accel:.9f} rad/s²"
)

print(
    f"Robot COM:                   "
    f"({nominal_evaluation.com_x:+.9f}, "
    f"{nominal_evaluation.com_y:+.9f}, "
    f"{nominal_evaluation.com_z:+.9f}) m"
)

if nominal_evaluation.world_contact_count > 0:
    print(
        f"World-contact x range:       "
        f"[{nominal_evaluation.contact_x_min:+.9f}, "
        f"{nominal_evaluation.contact_x_max:+.9f}] m"
    )

    print(
        f"World-contact y range:       "
        f"[{nominal_evaluation.contact_y_min:+.9f}, "
        f"{nominal_evaluation.contact_y_max:+.9f}] m"
    )

print_contact_table(
    nominal_evaluation
)

# ----------------------------------------------------------------------
# Coarse vertical scan.
# ----------------------------------------------------------------------
coarse_offsets = np.arange(
    COARSE_Z_MIN_M,
    COARSE_Z_MAX_M
    + 0.5 * COARSE_Z_STEP_M,
    COARSE_Z_STEP_M,
)

coarse_results = [
    evaluate_offset(
        model,
        controller_joint_names,
        qvel_address_by_joint,
        float(offset),
        robot_weight_n,
    )
    for offset in coarse_offsets
]

best_coarse = min(
    coarse_results,
    key=lambda result: result.score,
)

# ----------------------------------------------------------------------
# Fine scan around the best coarse candidate.
# ----------------------------------------------------------------------
fine_offsets = np.arange(
    best_coarse.z_offset_m
    - FINE_HALF_RANGE_M,
    best_coarse.z_offset_m
    + FINE_HALF_RANGE_M
    + 0.5 * FINE_Z_STEP_M,
    FINE_Z_STEP_M,
)

fine_results = [
    evaluate_offset(
        model,
        controller_joint_names,
        qvel_address_by_joint,
        float(offset),
        robot_weight_n,
    )
    for offset in fine_offsets
]

all_results = (
    coarse_results
    + fine_results
)

best_results = sorted(
    all_results,
    key=lambda result: result.score,
)[:12]

print()
print("Best pelvis-height candidates")
print("=" * 146)

print(
    "rank"
    "   dz(mm)"
    "  contacts"
    "  world"
    "  self"
    "  penetration(mm)"
    "  force residual(N)"
    "  moment residual(Nm)"
    "  base lin accel"
    "  base ang accel"
    "      score"
)

print("-" * 146)

for rank, result in enumerate(
    best_results,
    start=1,
):
    print(
        f"{rank:>4}"
        f"{result.z_offset_m * 1000.0:>10.3f}"
        f"{result.contact_count:>10}"
        f"{result.world_contact_count:>7}"
        f"{result.self_contact_count:>6}"
        f"{result.maximum_penetration_m * 1000.0:>17.6f}"
        f"{result.base_force_residual_n:>19.6f}"
        f"{result.base_moment_residual_nm:>22.6f}"
        f"{result.forward_base_linear_accel:>16.6f}"
        f"{result.forward_base_angular_accel:>16.6f}"
        f"{result.score:>11.6f}"
    )

print("=" * 146)

best_evaluation = best_results[0]

print()
print("Best diagnostic candidate")
print("-" * 112)

print(
    f"Pelvis z offset:             "
    f"{best_evaluation.z_offset_m * 1000.0:+.6f} mm"
)

print(
    f"World contacts:              "
    f"{best_evaluation.world_contact_count}"
)

print(
    f"Self contacts:               "
    f"{best_evaluation.self_contact_count}"
)

print(
    f"Maximum penetration:         "
    f"{best_evaluation.maximum_penetration_m * 1000.0:.6f} mm"
)

print(
    f"Base-force residual:         "
    f"{best_evaluation.base_force_residual_n:.9f} N"
)

print(
    f"Base-moment residual:        "
    f"{best_evaluation.base_moment_residual_nm:.9f} N·m"
)

print(
    f"Robot COM:                   "
    f"({best_evaluation.com_x:+.9f}, "
    f"{best_evaluation.com_y:+.9f}, "
    f"{best_evaluation.com_z:+.9f}) m"
)

if best_evaluation.world_contact_count > 0:
    print(
        f"World-contact x range:       "
        f"[{best_evaluation.contact_x_min:+.9f}, "
        f"{best_evaluation.contact_x_max:+.9f}] m"
    )

    print(
        f"World-contact y range:       "
        f"[{best_evaluation.contact_y_min:+.9f}, "
        f"{best_evaluation.contact_y_max:+.9f}] m"
    )

print_contact_table(
    best_evaluation
)

print()
print(
    "Bias-only versus contact-conditioned sagittal generalized effort"
)

print("=" * 102)

print(
    "joint name"
    "                              bias-only"
    "          contact-conditioned"
    "          difference"
)

print("-" * 102)

for joint_name in (
    "left_hip_pitch_joint",
    "left_knee_joint",
    "left_ankle_pitch_joint",
    "right_hip_pitch_joint",
    "right_knee_joint",
    "right_ankle_pitch_joint",
):
    bias_effort = best_evaluation.bias_effort_by_joint[
        joint_name
    ]

    inverse_effort = best_evaluation.inverse_effort_by_joint[
        joint_name
    ]

    print(
        f"{joint_name:<38}"
        f"{bias_effort:>18.9f}"
        f"{inverse_effort:>29.9f}"
        f"{inverse_effort - bias_effort:>20.9f}"
    )

print("=" * 102)

print()
if nominal_evaluation.self_contact_count == 0:
    print(
        "PASS: No robot self-contact exists at exact qpos0"
    )
else:
    print(
        "STOP: Robot self-contact exists at exact qpos0"
    )

if best_evaluation.self_contact_count == 0:
    print(
        "PASS: Best scanned candidate has no self-contact"
    )
else:
    print(
        "STOP: Best scanned candidate contains self-contact"
    )

if best_evaluation.world_contact_count > 0:
    print(
        "PASS: Best scanned candidate retains ground contact"
    )
else:
    print(
        "STOP: Best scanned candidate has no ground contact"
    )

print()
print(
    "PASS: Nominal contact-equilibrium audit completed "
    "without modifying the model"
)

print(
    "NOTICE: Do not apply static feedforward until the "
    "contact geometry and base residual are accepted"
)
