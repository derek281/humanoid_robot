#!/usr/bin/env python3

"""
Audit startup and keyframe poses in the canonical ASIMOV v1 MJCF.

This is an offline model inspection utility.

Inputs
------
- Canonical MuJoCo model:
  asimov_integration.xml

Outputs
-------
- Startup-pose and keyframe geometry measurements.
- A recommended reset keyframe when an upright candidate exists.

Safety
------
- The MJCF is read-only.
- No ROS publisher is created.
- No simulator command is issued.
- No joint or actuator command is generated.
"""

from __future__ import annotations

import math
from pathlib import Path
from typing import Optional

import mujoco
import numpy as np


MODEL_PATH = Path(
    '/home/member1/robot_project/humanoid_robot/'
    'ros2_ws/src/humanoid_mujoco/models/asimo/xmls/'
    'asimov_integration.xml'
)

PELVIS_BODY_NAME = 'pelvis_link'
LEFT_ANKLE_BODY_NAME = 'left_ankle_roll_link'
RIGHT_ANKLE_BODY_NAME = 'right_ankle_roll_link'

MINIMUM_UP_ALIGNMENT = 0.95
MINIMUM_PELVIS_ABOVE_ANKLES_M = 0.40
MAXIMUM_ANKLE_HEIGHT_DIFFERENCE_M = 0.05
MINIMUM_SUBTREE_COM_HEIGHT_M = 0.30
QUATERNION_NORM_TOLERANCE = 1.0e-6


def require_body_id(
    model: mujoco.MjModel,
    body_name: str,
) -> int:
    """Return a required body ID or raise a descriptive error."""

    body_id = mujoco.mj_name2id(
        model,
        mujoco.mjtObj.mjOBJ_BODY,
        body_name,
    )

    if body_id < 0:
        raise RuntimeError(
            f'Required body is missing: {body_name}'
        )

    return int(body_id)


def pose_name_for_keyframe(
    model: mujoco.MjModel,
    keyframe_id: int,
) -> str:
    """Return a stable display name for one keyframe."""

    name = mujoco.mj_id2name(
        model,
        mujoco.mjtObj.mjOBJ_KEY,
        keyframe_id,
    )

    if name:
        return str(name)

    return f'unnamed_keyframe_{keyframe_id}'


def evaluate_pose(
    model: mujoco.MjModel,
    label: str,
    qpos: np.ndarray,
    free_qpos_address: int,
    pelvis_body_id: int,
    left_ankle_body_id: int,
    right_ankle_body_id: int,
) -> bool:
    """Evaluate one candidate pose against conservative upright checks."""

    data = mujoco.MjData(model)

    data.qpos[:] = qpos
    data.qvel[:] = 0.0

    if model.nu:
        data.ctrl[:] = 0.0

    mujoco.mj_forward(
        model,
        data,
    )

    pelvis_rotation = np.asarray(
        data.xmat[pelvis_body_id],
        dtype=float,
    ).reshape(3, 3)

    # The third pelvis body axis should point approximately upward.
    pelvis_up_alignment = float(
        pelvis_rotation[2, 2]
    )

    pelvis_height = float(
        data.xpos[pelvis_body_id][2]
    )

    left_ankle_height = float(
        data.xpos[left_ankle_body_id][2]
    )

    right_ankle_height = float(
        data.xpos[right_ankle_body_id][2]
    )

    ankle_height_difference = abs(
        left_ankle_height
        - right_ankle_height
    )

    pelvis_above_ankles = (
        pelvis_height
        - 0.5
        * (
            left_ankle_height
            + right_ankle_height
        )
    )

    subtree_com = np.asarray(
        data.subtree_com[pelvis_body_id],
        dtype=float,
    )

    subtree_com_height = float(
        subtree_com[2]
    )

    free_quaternion = np.asarray(
        qpos[
            free_qpos_address + 3:
            free_qpos_address + 7
        ],
        dtype=float,
    )

    quaternion_norm = float(
        np.linalg.norm(free_quaternion)
    )

    finite = bool(
        np.all(
            np.isfinite(
                [
                    pelvis_up_alignment,
                    pelvis_height,
                    left_ankle_height,
                    right_ankle_height,
                    ankle_height_difference,
                    pelvis_above_ankles,
                    subtree_com_height,
                    quaternion_norm,
                ]
            )
        )
    )

    quaternion_valid = bool(
        finite
        and abs(quaternion_norm - 1.0)
        <= QUATERNION_NORM_TOLERANCE
    )

    upright = bool(
        finite
        and quaternion_valid
        and pelvis_up_alignment
        >= MINIMUM_UP_ALIGNMENT
        and pelvis_above_ankles
        >= MINIMUM_PELVIS_ABOVE_ANKLES_M
        and ankle_height_difference
        <= MAXIMUM_ANKLE_HEIGHT_DIFFERENCE_M
        and subtree_com_height
        >= MINIMUM_SUBTREE_COM_HEIGHT_M
    )

    print()
    print(f'Candidate: {label}')
    print('-' * 72)
    print(
        'Pelvis up alignment:       '
        f'{pelvis_up_alignment:.6f}'
    )
    print(
        'Pelvis world height:       '
        f'{pelvis_height:.6f} m'
    )
    print(
        'Left ankle world height:   '
        f'{left_ankle_height:.6f} m'
    )
    print(
        'Right ankle world height:  '
        f'{right_ankle_height:.6f} m'
    )
    print(
        'Ankle height difference:   '
        f'{ankle_height_difference:.6f} m'
    )
    print(
        'Pelvis above ankle mean:   '
        f'{pelvis_above_ankles:.6f} m'
    )
    print(
        'Subtree COM world height:  '
        f'{subtree_com_height:.6f} m'
    )
    print(
        'Floating quaternion norm:  '
        f'{quaternion_norm:.9f}'
    )
    print(
        'Result:                    '
        f'{"UPRIGHT" if upright else "NOT UPRIGHT"}'
    )

    return upright


def main() -> None:
    """Load and audit the canonical model."""

    if not MODEL_PATH.is_file():
        print(
            'STOP: Canonical MuJoCo model is missing: '
            f'{MODEL_PATH}'
        )
        raise SystemExit(1)

    try:
        model = mujoco.MjModel.from_xml_path(
            str(MODEL_PATH)
        )
    except Exception as exception:
        print(
            'STOP: Could not compile the canonical MJCF: '
            f'{type(exception).__name__}: {exception}'
        )
        raise SystemExit(1)

    free_joint_ids = [
        joint_id
        for joint_id in range(model.njnt)
        if int(model.jnt_type[joint_id])
        == int(mujoco.mjtJoint.mjJNT_FREE)
    ]

    if len(free_joint_ids) != 1:
        print(
            'STOP: Expected exactly one floating-base free joint, '
            f'found {len(free_joint_ids)}'
        )
        raise SystemExit(1)

    free_joint_id = free_joint_ids[0]

    free_qpos_address = int(
        model.jnt_qposadr[free_joint_id]
    )

    try:
        pelvis_body_id = require_body_id(
            model,
            PELVIS_BODY_NAME,
        )

        left_ankle_body_id = require_body_id(
            model,
            LEFT_ANKLE_BODY_NAME,
        )

        right_ankle_body_id = require_body_id(
            model,
            RIGHT_ANKLE_BODY_NAME,
        )

    except RuntimeError as exception:
        print(f'STOP: {exception}')
        raise SystemExit(1)

    print('ASIMOV v1 upright-pose audit')
    print('=' * 72)
    print(f'Model:          {MODEL_PATH}')
    print(f'MuJoCo version: {mujoco.mj_versionString()}')
    print(f'nq:             {model.nq}')
    print(f'nv:             {model.nv}')
    print(f'nu:             {model.nu}')
    print(f'Keyframes:      {model.nkey}')
    print(
        'Free-joint qpos address: '
        f'{free_qpos_address}'
    )

    recommended_keyframe: Optional[str] = None

    startup_upright = evaluate_pose(
        model=model,
        label='<startup qpos0>',
        qpos=np.asarray(
            model.qpos0,
            dtype=float,
        ).copy(),
        free_qpos_address=free_qpos_address,
        pelvis_body_id=pelvis_body_id,
        left_ankle_body_id=left_ankle_body_id,
        right_ankle_body_id=right_ankle_body_id,
    )

    if startup_upright:
        recommended_keyframe = ''

    for keyframe_id in range(model.nkey):
        keyframe_name = pose_name_for_keyframe(
            model,
            keyframe_id,
        )

        keyframe_upright = evaluate_pose(
            model=model,
            label=keyframe_name,
            qpos=np.asarray(
                model.key_qpos[keyframe_id],
                dtype=float,
            ).copy(),
            free_qpos_address=free_qpos_address,
            pelvis_body_id=pelvis_body_id,
            left_ankle_body_id=left_ankle_body_id,
            right_ankle_body_id=right_ankle_body_id,
        )

        if (
            recommended_keyframe is None
            and keyframe_upright
        ):
            recommended_keyframe = keyframe_name

    print()
    print('=' * 72)

    if recommended_keyframe is None:
        print(
            'STOP: No upright startup pose or keyframe '
            'was found.'
        )
        print(
            'Do not resume MuJoCo and do not enable '
            'any low-level controller.'
        )
        raise SystemExit(1)

    if recommended_keyframe == '':
        print(
            'RECOMMENDED_RESET_KEYFRAME: <startup>'
        )
        print(
            'PASS: The startup qpos0 is a valid '
            'upright reset candidate.'
        )
    else:
        print(
            'RECOMMENDED_RESET_KEYFRAME: '
            f'{recommended_keyframe}'
        )
        print(
            'PASS: A valid named upright keyframe '
            'was found.'
        )


if __name__ == '__main__':
    main()
