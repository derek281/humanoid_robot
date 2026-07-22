#!/usr/bin/env python3

"""Generate the ASIMOV MuJoCo safety-limit manifest.

The canonical MJCF is compiled through MuJoCo before any value is accepted.

The manifest contains:
- one record for every actuator;
- actuator-to-joint mapping;
- actuator control ranges;
- joint position ranges;
- the initial joint position;
- static safety validation results.

This tool does not modify the MJCF or ROS control descriptions.
"""

from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path

import mujoco


MODEL_PATH = Path(
    "/home/member1/robot_project/humanoid_robot/"
    "ros2_ws/src/humanoid_mujoco/models/asimo/xmls/"
    "asimov_integration.xml"
)

MANIFEST_PATH = Path(
    "/home/member1/robot_project/humanoid_robot/"
    "ros2_ws/logs/component_00_06/safety/"
    "asimov_safety_manifest.json"
)

EXPECTED_ACTUATOR_COUNT = 23


def object_name(
    model: mujoco.MjModel,
    object_type: mujoco.mjtObj,
    object_id: int,
) -> str:
    """Return a MuJoCo object name or a readable fallback."""

    name = mujoco.mj_id2name(
        model,
        object_type,
        object_id,
    )

    return (
        name
        if name is not None
        else f"<unnamed_{object_id}>"
    )


def finite_pair(values: list[float]) -> bool:
    """Check a finite ordered two-value range."""

    return (
        len(values) == 2
        and all(math.isfinite(value) for value in values)
        and values[0] < values[1]
    )


model_bytes = MODEL_PATH.read_bytes()

model_sha256 = hashlib.sha256(
    model_bytes
).hexdigest()

model = mujoco.MjModel.from_xml_path(
    str(MODEL_PATH)
)

data = mujoco.MjData(model)

mujoco.mj_forward(
    model,
    data,
)

actuators: list[dict[str, object]] = []

checks: dict[str, bool] = {
    "model_compiles": True,
    "nq_34": model.nq == 34,
    "nv_33": model.nv == 33,
    "nu_23": model.nu == EXPECTED_ACTUATOR_COUNT,
}

all_joint_transmissions = True
all_control_ranges_valid = True
all_control_ranges_enabled = True
all_controlled_joint_ranges_valid = True
all_initial_positions_inside_limits = True
all_names_unique = True

seen_actuator_names: set[str] = set()
seen_joint_names: set[str] = set()

for actuator_id in range(model.nu):
    actuator_name = object_name(
        model,
        mujoco.mjtObj.mjOBJ_ACTUATOR,
        actuator_id,
    )

    transmission_type = mujoco.mjtTrn(
        int(model.actuator_trntype[actuator_id])
    ).name

    target_joint_id = int(
        model.actuator_trnid[
            actuator_id,
            0,
        ]
    )

    target_joint_name = (
        object_name(
            model,
            mujoco.mjtObj.mjOBJ_JOINT,
            target_joint_id,
        )
        if target_joint_id >= 0
        else "<no_joint>"
    )

    joint_transmission = (
        transmission_type == "mjTRN_JOINT"
        and target_joint_id >= 0
    )

    all_joint_transmissions = (
        all_joint_transmissions
        and joint_transmission
    )

    control_limited = bool(
        model.actuator_ctrllimited[
            actuator_id
        ]
    )

    control_range = [
        float(
            model.actuator_ctrlrange[
                actuator_id,
                0,
            ]
        ),
        float(
            model.actuator_ctrlrange[
                actuator_id,
                1,
            ]
        ),
    ]

    control_range_valid = finite_pair(
        control_range
    )

    all_control_ranges_enabled = (
        all_control_ranges_enabled
        and control_limited
    )

    all_control_ranges_valid = (
        all_control_ranges_valid
        and control_range_valid
    )

    joint_type = "<unknown>"
    joint_limited = False
    joint_range: list[float] | None = None
    initial_position: float | None = None
    initial_inside_limit = False

    if target_joint_id >= 0:
        joint_type = mujoco.mjtJoint(
            int(model.jnt_type[target_joint_id])
        ).name

        joint_limited = bool(
            model.jnt_limited[
                target_joint_id
            ]
        )

        raw_joint_range = [
            float(
                model.jnt_range[
                    target_joint_id,
                    0,
                ]
            ),
            float(
                model.jnt_range[
                    target_joint_id,
                    1,
                ]
            ),
        ]

        joint_range_valid = (
            joint_limited
            and finite_pair(raw_joint_range)
        )

        if joint_range_valid:
            joint_range = raw_joint_range

        qpos_address = int(
            model.jnt_qposadr[
                target_joint_id
            ]
        )

        initial_position = float(
            model.qpos0[qpos_address]
        )

        initial_inside_limit = (
            joint_range is not None
            and joint_range[0]
            <= initial_position
            <= joint_range[1]
        )

        all_controlled_joint_ranges_valid = (
            all_controlled_joint_ranges_valid
            and joint_range_valid
        )

        all_initial_positions_inside_limits = (
            all_initial_positions_inside_limits
            and initial_inside_limit
        )

    if actuator_name in seen_actuator_names:
        all_names_unique = False

    if target_joint_name in seen_joint_names:
        all_names_unique = False

    seen_actuator_names.add(
        actuator_name
    )

    seen_joint_names.add(
        target_joint_name
    )

    actuators.append(
        {
            "actuator_id": actuator_id,
            "actuator_name": actuator_name,
            "transmission_type": transmission_type,
            "target_joint_id": target_joint_id,
            "target_joint_name": target_joint_name,
            "joint_type": joint_type,
            "control_limited": control_limited,
            "control_range": control_range,
            "control_range_valid": control_range_valid,
            "joint_limited": joint_limited,
            "joint_range": joint_range,
            "initial_position": initial_position,
            "initial_inside_limit": initial_inside_limit,
        }
    )


checks.update(
    {
        "all_joint_transmissions":
            all_joint_transmissions,

        "all_control_ranges_enabled":
            all_control_ranges_enabled,

        "all_control_ranges_valid":
            all_control_ranges_valid,

        "all_controlled_joint_ranges_valid":
            all_controlled_joint_ranges_valid,

        "all_initial_positions_inside_limits":
            all_initial_positions_inside_limits,

        "all_names_unique":
            all_names_unique,
    }
)

manifest_passed = all(
    checks.values()
)

manifest = {
    "section": "00-06.18",
    "status": (
        "passed"
        if manifest_passed
        else "failed"
    ),
    "model_path": str(MODEL_PATH),
    "model_sha256": model_sha256,
    "mujoco_version": (
        mujoco.mj_versionString()
    ),
    "dimensions": {
        "nq": model.nq,
        "nv": model.nv,
        "nu": model.nu,
        "nsensor": model.nsensor,
        "nsensordata": (
            model.nsensordata
        ),
    },
    "checks": checks,
    "actuators": actuators,
}

MANIFEST_PATH.parent.mkdir(
    parents=True,
    exist_ok=True,
)

MANIFEST_PATH.write_text(
    json.dumps(
        manifest,
        indent=2,
    ),
    encoding="utf-8",
)

print("=" * 78)
print("ASIMOV STATIC SAFETY-LIMIT AUDIT")
print("=" * 78)

print("Model:", MODEL_PATH)
print("SHA-256:", model_sha256)
print("Actuator count:", model.nu)

print()

for actuator in actuators:
    print(
        f"{actuator['actuator_id']:2d} "
        f"{actuator['target_joint_name']:<32} "
        f"joint={actuator['joint_range']} "
        f"effort={actuator['control_range']} "
        f"initial={actuator['initial_position']}"
    )

print()
print("Checks:")

for check_name, passed in checks.items():
    print(
        f"  {check_name:42s}: "
        f"{'PASS' if passed else 'FAIL'}"
    )

print()
print("Manifest:", MANIFEST_PATH)

if manifest_passed:
    print()
    print(
        "RESULT: Static safety-limit audit PASSED."
    )
else:
    print()
    print(
        "RESULT: Static safety-limit audit FAILED."
    )
