#!/usr/bin/env python3

"""
Offline A/B diagnostic for ASIMOV startup attitude-feedback signs.

This script does not use ROS and does not modify the running simulation.
It loads the canonical MuJoCo model and compares:

1. JOINT_PD_ONLY
2. CURRENT_ATTITUDE_SIGN
3. INVERTED_ATTITUDE_SIGN

The controller equations intentionally mirror
simulation_startup_posture_hold.py.
"""

from __future__ import annotations

import math
from pathlib import Path
from typing import Dict, Tuple

import mujoco
import numpy as np


MODEL_PATH = Path(
    "/home/member1/robot_project/humanoid_robot/ros2_ws/src/"
    "humanoid_mujoco/models/asimo/xmls/asimov_integration.xml"
)

CONTROLLER_JOINTS = [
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


ATTITUDE_PITCH_KP = 20.0
ATTITUDE_PITCH_KD = 4.0

ATTITUDE_ROLL_KP = 20.0
ATTITUDE_ROLL_KD = 4.0

HIP_ATTITUDE_SHARE = 0.25

MAX_ANKLE_PITCH_CORRECTION_NM = 10.0
MAX_ANKLE_ROLL_CORRECTION_NM = 8.0
MAX_HIP_PITCH_CORRECTION_NM = 6.0
MAX_HIP_ROLL_CORRECTION_NM = 5.0

MAX_ATTITUDE_CONTROL_ERROR_RAD = 0.40


def joint_gains(
    joint_name: str,
) -> Tuple[float, float]:

    if "knee" in joint_name:
        return 500.0, 40.0

    if (
        "hip" in joint_name
        or "ankle" in joint_name
    ):
        return 400.0, 32.0

    if "waist" in joint_name:
        return 140.0, 12.0

    if "shoulder" in joint_name:
        return 90.0, 8.0

    if "elbow" in joint_name:
        return 70.0, 7.0

    if "neck" in joint_name:
        return 35.0, 3.0

    return 60.0, 6.0


def clamp(
    value: float,
    lower: float,
    upper: float,
) -> float:
    return max(
        lower,
        min(
            upper,
            value,
        ),
    )


def quaternion_to_roll_pitch(
    quaternion,
) -> Tuple[float, float]:

    w = float(quaternion[0])
    x = float(quaternion[1])
    y = float(quaternion[2])
    z = float(quaternion[3])

    sin_roll_cos_pitch = 2.0 * (
        w * x
        + y * z
    )

    cos_roll_cos_pitch = 1.0 - 2.0 * (
        x * x
        + y * y
    )

    roll = math.atan2(
        sin_roll_cos_pitch,
        cos_roll_cos_pitch,
    )

    sin_pitch = 2.0 * (
        w * y
        - z * x
    )

    sin_pitch = clamp(
        sin_pitch,
        -1.0,
        1.0,
    )

    pitch = math.asin(
        sin_pitch
    )

    return roll, pitch


def actuator_for_joint(
    model: mujoco.MjModel,
    joint_id: int,
) -> int:

    matches = []

    joint_types = {
        int(mujoco.mjtTrn.mjTRN_JOINT),
    }

    if hasattr(
        mujoco.mjtTrn,
        "mjTRN_JOINTINPARENT",
    ):
        joint_types.add(
            int(
                mujoco.mjtTrn.mjTRN_JOINTINPARENT
            )
        )

    for actuator_id in range(
        int(model.nu)
    ):
        transmission_type = int(
            model.actuator_trntype[
                actuator_id
            ]
        )

        target_id = int(
            model.actuator_trnid[
                actuator_id,
                0,
            ]
        )

        if (
            transmission_type in joint_types
            and target_id == joint_id
        ):
            matches.append(
                actuator_id
            )

    if len(matches) != 1:
        raise RuntimeError(
            f"Joint id {joint_id}: expected one actuator, "
            f"found {matches}"
        )

    return int(matches[0])


def build_mapping(
    model: mujoco.MjModel,
):
    mapping = {}

    for joint_name in CONTROLLER_JOINTS:
        joint_id = mujoco.mj_name2id(
            model,
            mujoco.mjtObj.mjOBJ_JOINT,
            joint_name,
        )

        if joint_id < 0:
            raise RuntimeError(
                f"Missing joint: {joint_name}"
            )

        actuator_id = actuator_for_joint(
            model,
            int(joint_id),
        )

        qpos_address = int(
            model.jnt_qposadr[
                joint_id
            ]
        )

        dof_address = int(
            model.jnt_dofadr[
                joint_id
            ]
        )

        if bool(
            model.actuator_ctrllimited[
                actuator_id
            ]
        ):
            low = float(
                model.actuator_ctrlrange[
                    actuator_id,
                    0,
                ]
            )

            high = float(
                model.actuator_ctrlrange[
                    actuator_id,
                    1,
                ]
            )

            command_limit = 0.90 * max(
                abs(low),
                abs(high),
            )

        else:
            command_limit = 45.0

        mapping[joint_name] = (
            int(joint_id),
            actuator_id,
            qpos_address,
            dof_address,
            command_limit,
        )

    return mapping


def attitude_correction(
    joint_name: str,
    roll_error: float,
    pitch_error: float,
    roll_rate: float,
    pitch_rate: float,
    sign_multiplier: float,
) -> float:

    if (
        abs(roll_error)
        > MAX_ATTITUDE_CONTROL_ERROR_RAD
        or abs(pitch_error)
        > MAX_ATTITUDE_CONTROL_ERROR_RAD
    ):
        return 0.0

    physical_pitch_correction = (
        ATTITUDE_PITCH_KP
        * pitch_error
        + ATTITUDE_PITCH_KD
        * pitch_rate
    )

    physical_roll_correction = (
        ATTITUDE_ROLL_KP
        * roll_error
        + ATTITUDE_ROLL_KD
        * roll_rate
    )

    correction = 0.0

    if joint_name == "left_ankle_pitch_joint":
        correction = clamp(
            physical_pitch_correction,
            -MAX_ANKLE_PITCH_CORRECTION_NM,
            MAX_ANKLE_PITCH_CORRECTION_NM,
        )

    elif joint_name == "right_ankle_pitch_joint":
        correction = clamp(
            -physical_pitch_correction,
            -MAX_ANKLE_PITCH_CORRECTION_NM,
            MAX_ANKLE_PITCH_CORRECTION_NM,
        )

    elif joint_name == "left_ankle_roll_joint":
        correction = clamp(
            -physical_roll_correction,
            -MAX_ANKLE_ROLL_CORRECTION_NM,
            MAX_ANKLE_ROLL_CORRECTION_NM,
        )

    elif joint_name == "right_ankle_roll_joint":
        correction = clamp(
            -physical_roll_correction,
            -MAX_ANKLE_ROLL_CORRECTION_NM,
            MAX_ANKLE_ROLL_CORRECTION_NM,
        )

    elif joint_name == "left_hip_pitch_joint":
        correction = clamp(
            HIP_ATTITUDE_SHARE
            * physical_pitch_correction,
            -MAX_HIP_PITCH_CORRECTION_NM,
            MAX_HIP_PITCH_CORRECTION_NM,
        )

    elif joint_name == "right_hip_pitch_joint":
        correction = clamp(
            -HIP_ATTITUDE_SHARE
            * physical_pitch_correction,
            -MAX_HIP_PITCH_CORRECTION_NM,
            MAX_HIP_PITCH_CORRECTION_NM,
        )

    elif joint_name == "left_hip_roll_joint":
        correction = clamp(
            HIP_ATTITUDE_SHARE
            * physical_roll_correction,
            -MAX_HIP_ROLL_CORRECTION_NM,
            MAX_HIP_ROLL_CORRECTION_NM,
        )

    elif joint_name == "right_hip_roll_joint":
        correction = clamp(
            HIP_ATTITUDE_SHARE
            * physical_roll_correction,
            -MAX_HIP_ROLL_CORRECTION_NM,
            MAX_HIP_ROLL_CORRECTION_NM,
        )

    return (
        sign_multiplier
        * correction
    )


def run_case(
    case_name: str,
    sign_multiplier: float,
) -> None:

    model = mujoco.MjModel.from_xml_path(
        str(MODEL_PATH)
    )

    data = mujoco.MjData(
        model
    )

    mapping = build_mapping(
        model
    )

    pelvis_id = mujoco.mj_name2id(
        model,
        mujoco.mjtObj.mjOBJ_BODY,
        "pelvis_link",
    )

    mujoco.mj_forward(
        model,
        data,
    )

    # First 50 ms: reproduce the existing runtime capture delay.
    free_steps = int(
        round(
            0.050
            / float(model.opt.timestep)
        )
    )

    data.ctrl[:] = 0.0

    for _ in range(
        free_steps
    ):
        mujoco.mj_step(
            model,
            data,
        )

    reference_position: Dict[
        str,
        float,
    ] = {}

    for joint_name, values in mapping.items():
        qpos_address = values[2]

        reference_position[
            joint_name
        ] = float(
            data.qpos[
                qpos_address
            ]
        )

    reference_roll, reference_pitch = (
        quaternion_to_roll_pitch(
            data.xquat[
                pelvis_id
            ]
        )
    )

    controller_period_steps = int(
        round(
            0.010
            / float(model.opt.timestep)
        )
    )

    if controller_period_steps < 1:
        controller_period_steps = 1

    sample_times = [
        0.050,
        0.100,
        0.200,
        0.300,
        0.500,
        0.750,
        1.000,
        1.500,
        2.000,
    ]

    next_sample = 0

    maximum_abs_roll = 0.0
    maximum_abs_pitch = 0.0

    velocity = np.zeros(
        6,
        dtype=float,
    )

    total_steps = int(
        round(
            2.0
            / float(model.opt.timestep)
        )
    )

    print()
    print(
        "=" * 72
    )
    print(
        f"CASE: {case_name}"
    )
    print(
        f"ATTITUDE SIGN MULTIPLIER: "
        f"{sign_multiplier:+.1f}"
    )
    print(
        f"CAPTURE REFERENCE: "
        f"roll={reference_roll:+.8f} "
        f"pitch={reference_pitch:+.8f}"
    )
    print(
        "=" * 72
    )

    for physics_step in range(
        free_steps,
        total_steps + 1,
    ):
        if (
            physics_step
            % controller_period_steps
            == 0
        ):
            roll, pitch = (
                quaternion_to_roll_pitch(
                    data.xquat[
                        pelvis_id
                    ]
                )
            )

            mujoco.mj_objectVelocity(
                model,
                data,
                mujoco.mjtObj.mjOBJ_BODY,
                pelvis_id,
                velocity,
                1,
            )

            roll_rate = float(
                velocity[0]
            )

            pitch_rate = float(
                velocity[1]
            )

            roll_error = (
                roll
                - reference_roll
            )

            pitch_error = (
                pitch
                - reference_pitch
            )

            for (
                joint_name,
                values,
            ) in mapping.items():
                (
                    _joint_id,
                    actuator_id,
                    qpos_address,
                    dof_address,
                    command_limit,
                ) = values

                measured_position = float(
                    data.qpos[
                        qpos_address
                    ]
                )

                measured_velocity = float(
                    data.qvel[
                        dof_address
                    ]
                )

                desired_position = float(
                    reference_position[
                        joint_name
                    ]
                )

                position_error = (
                    desired_position
                    - measured_position
                )

                kp, kd = joint_gains(
                    joint_name
                )

                joint_pd_effort = (
                    kp
                    * position_error
                    - kd
                    * measured_velocity
                )

                correction = (
                    attitude_correction(
                        joint_name,
                        roll_error,
                        pitch_error,
                        roll_rate,
                        pitch_rate,
                        sign_multiplier,
                    )
                )

                requested_effort = (
                    joint_pd_effort
                    + correction
                )

                data.ctrl[
                    actuator_id
                ] = clamp(
                    requested_effort,
                    -command_limit,
                    command_limit,
                )

        roll, pitch = (
            quaternion_to_roll_pitch(
                data.xquat[
                    pelvis_id
                ]
            )
        )

        maximum_abs_roll = max(
            maximum_abs_roll,
            abs(
                roll
                - reference_roll
            ),
        )

        maximum_abs_pitch = max(
            maximum_abs_pitch,
            abs(
                pitch
                - reference_pitch
            ),
        )

        while (
            next_sample
            < len(sample_times)
            and data.time
            >= sample_times[
                next_sample
            ] - 1.0e-10
        ):
            print(
                f"TIME={data.time:7.3f} "
                f"Z={float(data.xpos[pelvis_id][2]):+.6f} "
                f"ROLL={roll:+.6f} "
                f"PITCH={pitch:+.6f} "
                f"NCON={int(data.ncon)}"
            )

            next_sample += 1

        if physics_step < total_steps:
            mujoco.mj_step(
                model,
                data,
            )

    print(
        "RESULT "
        f"max_abs_roll_error="
        f"{maximum_abs_roll:.6f} "
        f"max_abs_pitch_error="
        f"{maximum_abs_pitch:.6f}"
    )


def main() -> None:

    print(
        f"MODEL: {MODEL_PATH}"
    )

    model = mujoco.MjModel.from_xml_path(
        str(MODEL_PATH)
    )

    print(
        f"MuJoCo timestep: "
        f"{float(model.opt.timestep):.6f} s"
    )

    run_case(
        "JOINT_PD_ONLY",
        0.0,
    )

    run_case(
        "CURRENT_ATTITUDE_SIGN",
        +1.0,
    )

    run_case(
        "INVERTED_ATTITUDE_SIGN",
        -1.0,
    )


if __name__ == "__main__":
    main()
