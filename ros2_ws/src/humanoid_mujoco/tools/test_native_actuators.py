#!/usr/bin/env python3

"""Directly test the native MuJoCo torque actuators.

Inputs
------
--mjcf:
    Canonical actuated MuJoCo model.

--joint-map:
    Section 00-06.10 MuJoCo-to-ROS joint mapping.

--actuator-config:
    Section 00-06.11 actuator configuration.

--report:
    JSON report containing every test result.

--response-csv:
    Short time-series response for the selected test joint.

Tests
-----
1. Validate model dimensions.
2. Validate actuator IDs and target joints.
3. Validate actuator control and force limits.
4. Validate zero-command behavior.
5. Validate positive and negative torque signs.
6. Validate control and force clipping.
7. Validate generalized-force mapping.
8. Validate one-joint dynamic response.
9. Validate simulation reset behavior.
10. Verify that the MJCF checksum remains unchanged.

Important
---------
This test does not modify the MJCF.

Gravity is temporarily disabled only in the in-memory MjModel during the
isolated dynamic-response test. The XML file is never changed.

The selected dynamic test joint is neck_yaw_joint because it is not directly
constrained by foot-floor contacts.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

import mujoco
import numpy as np


EXPECTED_MUJOCO_VERSION = "3.4.0"
TEST_JOINT_NAME = "neck_yaw_joint"

# A small command safely inside the current provisional +/-1 N*m range.
IN_RANGE_TEST_COMMAND = 0.25

# Number of short simulation steps recorded in the response CSV.
RESPONSE_STEP_COUNT = 25

# Numerical tolerance for compiled actuator and force checks.
ABSOLUTE_TOLERANCE = 1e-10


def sha256_file(path: Path) -> str:
    """Return the SHA-256 checksum of one file."""

    digest = hashlib.sha256()

    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)

    return digest.hexdigest()


def object_name(
    model: mujoco.MjModel,
    object_type: mujoco.mjtObj,
    object_id: int,
) -> str:
    """Return a compiled MuJoCo object name."""

    if object_id < 0:
        return ""

    name = mujoco.mj_id2name(
        model,
        object_type,
        int(object_id),
    )

    return name or ""


def load_json(path: Path) -> dict[str, Any]:
    """Load one JSON object and verify that its root is a dictionary."""

    value = json.loads(path.read_text(encoding="utf-8"))

    if not isinstance(value, dict):
        raise RuntimeError(f"Expected a JSON object in {path}")

    return value


def get_hardware_mapping_rows(
    mapping: dict[str, Any],
) -> list[dict[str, Any]]:
    """Return the 23 hardware-baseline joints in command order."""

    rows = [
        row
        for row in mapping.get("joints", [])
        if row.get("actuation_policy")
        == "hardware_baseline_23dof"
    ]

    rows.sort(
        key=lambda row: int(row["hardware_command_index"])
    )

    expected_indices = list(range(23))

    actual_indices = [
        int(row["hardware_command_index"])
        for row in rows
    ]

    if actual_indices != expected_indices:
        raise RuntimeError(
            "Hardware command indices are not contiguous 0 through 22."
        )

    return rows


def find_actuator_for_joint(
    model: mujoco.MjModel,
    joint_name: str,
) -> tuple[int, int, int]:
    """Return actuator ID, joint ID, and joint DOF index.

    The function requires exactly one actuator targeting the requested
    joint. This avoids silently selecting an ambiguous actuator.
    """

    joint_id = mujoco.mj_name2id(
        model,
        mujoco.mjtObj.mjOBJ_JOINT,
        joint_name,
    )

    if joint_id < 0:
        raise RuntimeError(f"Joint not found: {joint_name}")

    actuator_ids: list[int] = []

    for actuator_id in range(model.nu):
        target_joint_id = int(
            model.actuator_trnid[actuator_id][0]
        )

        transmission_type = int(
            model.actuator_trntype[actuator_id]
        )

        if (
            transmission_type
            == int(mujoco.mjtTrn.mjTRN_JOINT)
            and target_joint_id == joint_id
        ):
            actuator_ids.append(actuator_id)

    if len(actuator_ids) != 1:
        raise RuntimeError(
            f"Expected exactly one actuator for {joint_name}, "
            f"found {len(actuator_ids)}"
        )

    dof_index = int(model.jnt_dofadr[joint_id])

    return actuator_ids[0], joint_id, dof_index


def evaluate_single_command(
    model: mujoco.MjModel,
    actuator_id: int,
    target_dof_index: int,
    requested_control: float,
) -> dict[str, Any]:
    """Evaluate one actuator command without advancing simulation time.

    mj_forward() calculates actuator force and generalized force but does
    not integrate qpos or qvel. This makes it suitable for checking direct
    command-to-force behavior.
    """

    data = mujoco.MjData(model)

    # Start from a known reset state.
    mujoco.mj_resetData(model, data)

    # Explicitly clear every actuator command.
    data.ctrl[:] = 0.0

    # Apply one command to one actuator.
    data.ctrl[actuator_id] = requested_control

    # Compute forces and accelerations without advancing time.
    mujoco.mj_forward(model, data)

    control_min = float(
        model.actuator_ctrlrange[actuator_id][0]
    )

    control_max = float(
        model.actuator_ctrlrange[actuator_id][1]
    )

    force_min = float(
        model.actuator_forcerange[actuator_id][0]
    )

    force_max = float(
        model.actuator_forcerange[actuator_id][1]
    )

    # Expected control after runtime control clamping.
    expected_clamped_control = float(
        np.clip(
            requested_control,
            control_min,
            control_max,
        )
    )

    # For the current direct motor, fixed gain is 1. The scalar actuator
    # force should therefore equal the clamped control before gear mapping,
    # subject to the actuator force range.
    expected_actuator_force = float(
        np.clip(
            expected_clamped_control,
            force_min,
            force_max,
        )
    )

    actual_actuator_force = float(
        data.actuator_force[actuator_id]
    )

    actual_generalized_force = float(
        data.qfrc_actuator[target_dof_index]
    )

    gear = float(
        model.actuator_gear[actuator_id][0]
    )

    expected_generalized_force = (
        expected_actuator_force * gear
    )

    # Verify that no unexpected actuator generalized force appears at
    # another DOF when only this actuator is commanded.
    other_generalized_forces = (
        data.qfrc_actuator.copy()
    )

    other_generalized_forces[target_dof_index] = 0.0

    return {
        "requested_control": requested_control,
        "control_range": [control_min, control_max],
        "force_range": [force_min, force_max],
        "expected_clamped_control": (
            expected_clamped_control
        ),
        "expected_actuator_force": (
            expected_actuator_force
        ),
        "actual_actuator_force": (
            actual_actuator_force
        ),
        "gear": gear,
        "expected_generalized_force": (
            expected_generalized_force
        ),
        "actual_generalized_force": (
            actual_generalized_force
        ),
        "other_generalized_force_norm": float(
            np.linalg.norm(other_generalized_forces)
        ),
        "actuator_force_correct": bool(
            np.isclose(
                actual_actuator_force,
                expected_actuator_force,
                atol=ABSOLUTE_TOLERANCE,
                rtol=0.0,
            )
        ),
        "generalized_force_correct": bool(
            np.isclose(
                actual_generalized_force,
                expected_generalized_force,
                atol=ABSOLUTE_TOLERANCE,
                rtol=0.0,
            )
        ),
        "other_generalized_forces_zero": bool(
            np.allclose(
                other_generalized_forces,
                0.0,
                atol=ABSOLUTE_TOLERANCE,
                rtol=0.0,
            )
        ),
    }


def one_step_result(
    model: mujoco.MjModel,
    actuator_id: int,
    command: float,
) -> tuple[mujoco.MjData, np.ndarray]:
    """Advance a fresh simulation by one timestep.

    A copy of qacc before integration is returned together with the
    integrated MjData state.
    """

    data = mujoco.MjData(model)
    mujoco.mj_resetData(model, data)

    data.ctrl[:] = 0.0
    data.ctrl[actuator_id] = command

    # mj_forward provides the acceleration corresponding to this state.
    mujoco.mj_forward(model, data)
    qacc_before_step = data.qacc.copy()

    # mj_step integrates the state by model.opt.timestep.
    mujoco.mj_step(model, data)

    return data, qacc_before_step


def test_dynamic_response(
    model: mujoco.MjModel,
    actuator_id: int,
    target_dof_index: int,
    target_qpos_index: int,
    response_csv_path: Path,
) -> dict[str, Any]:
    """Test positive and negative one-joint dynamic response.

    Gravity is set to zero in memory to isolate the actuator contribution.
    A zero-command baseline is subtracted from positive and negative tests.
    """

    original_gravity = model.opt.gravity.copy()

    try:
        # Disable gravity only in this in-memory compiled model.
        model.opt.gravity[:] = 0.0

        zero_data, zero_qacc = one_step_result(
            model,
            actuator_id,
            0.0,
        )

        positive_data, positive_qacc = one_step_result(
            model,
            actuator_id,
            IN_RANGE_TEST_COMMAND,
        )

        negative_data, negative_qacc = one_step_result(
            model,
            actuator_id,
            -IN_RANGE_TEST_COMMAND,
        )

        positive_qacc_delta = float(
            positive_qacc[target_dof_index]
            - zero_qacc[target_dof_index]
        )

        negative_qacc_delta = float(
            negative_qacc[target_dof_index]
            - zero_qacc[target_dof_index]
        )

        positive_qvel_delta = float(
            positive_data.qvel[target_dof_index]
            - zero_data.qvel[target_dof_index]
        )

        negative_qvel_delta = float(
            negative_data.qvel[target_dof_index]
            - zero_data.qvel[target_dof_index]
        )

        # ------------------------------------------------------------
        # Record a short positive-command response.
        # ------------------------------------------------------------

        response_data = mujoco.MjData(model)
        mujoco.mj_resetData(model, response_data)

        response_rows: list[dict[str, Any]] = []

        for step_index in range(RESPONSE_STEP_COUNT + 1):
            # Reassign the control explicitly on each iteration.
            response_data.ctrl[:] = 0.0
            response_data.ctrl[actuator_id] = (
                IN_RANGE_TEST_COMMAND
            )

            mujoco.mj_forward(model, response_data)

            response_rows.append(
                {
                    "step": step_index,
                    "time_seconds": float(response_data.time),
                    "requested_control": (
                        IN_RANGE_TEST_COMMAND
                    ),
                    "joint_position_rad": float(
                        response_data.qpos[
                            target_qpos_index
                        ]
                    ),
                    "joint_velocity_rad_s": float(
                        response_data.qvel[
                            target_dof_index
                        ]
                    ),
                    "joint_acceleration_rad_s2": float(
                        response_data.qacc[
                            target_dof_index
                        ]
                    ),
                    "actuator_force_nm": float(
                        response_data.actuator_force[
                            actuator_id
                        ]
                    ),
                    "generalized_actuator_force_nm": float(
                        response_data.qfrc_actuator[
                            target_dof_index
                        ]
                    ),
                }
            )

            if step_index < RESPONSE_STEP_COUNT:
                mujoco.mj_step(model, response_data)

        response_csv_path.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        with response_csv_path.open(
            "w",
            encoding="utf-8",
            newline="",
        ) as stream:
            writer = csv.DictWriter(
                stream,
                fieldnames=list(response_rows[0].keys()),
            )

            writer.writeheader()
            writer.writerows(response_rows)

        final_position_change = float(
            response_rows[-1]["joint_position_rad"]
            - response_rows[0]["joint_position_rad"]
        )

        final_velocity = float(
            response_rows[-1]["joint_velocity_rad_s"]
        )

        return {
            "test_command": IN_RANGE_TEST_COMMAND,
            "timestep_seconds": float(
                model.opt.timestep
            ),
            "positive_qacc_delta": positive_qacc_delta,
            "negative_qacc_delta": negative_qacc_delta,
            "positive_qvel_delta": positive_qvel_delta,
            "negative_qvel_delta": negative_qvel_delta,
            "positive_acceleration_sign_correct": (
                positive_qacc_delta > 0.0
            ),
            "negative_acceleration_sign_correct": (
                negative_qacc_delta < 0.0
            ),
            "positive_velocity_sign_correct": (
                positive_qvel_delta > 0.0
            ),
            "negative_velocity_sign_correct": (
                negative_qvel_delta < 0.0
            ),
            "response_step_count": RESPONSE_STEP_COUNT,
            "response_final_position_change_rad": (
                final_position_change
            ),
            "response_final_velocity_rad_s": (
                final_velocity
            ),
            "positive_response_observed": (
                final_position_change > 0.0
                and final_velocity > 0.0
            ),
        }

    finally:
        # Restore the original in-memory gravity value.
        model.opt.gravity[:] = original_gravity


def test_reset_behavior(
    model: mujoco.MjModel,
    actuator_id: int,
    target_qpos_index: int,
    target_dof_index: int,
) -> dict[str, Any]:
    """Verify that mj_resetData restores state and clears inputs."""

    data = mujoco.MjData(model)

    # Deliberately alter multiple runtime-state and input fields.
    data.time = 0.123
    data.qpos[target_qpos_index] += 0.01
    data.qvel[target_dof_index] = 0.3
    data.ctrl[actuator_id] = 0.4
    data.qfrc_applied[target_dof_index] = 0.2
    data.xfrc_applied[1, 0] = 1.0

    # Reset all runtime data from the model's reference configuration.
    mujoco.mj_resetData(model, data)
    mujoco.mj_forward(model, data)

    checks = {
        "time_zero": bool(
            np.isclose(
                data.time,
                0.0,
                atol=ABSOLUTE_TOLERANCE,
                rtol=0.0,
            )
        ),
        "qpos_restored_to_qpos0": bool(
            np.allclose(
                data.qpos,
                model.qpos0,
                atol=ABSOLUTE_TOLERANCE,
                rtol=0.0,
            )
        ),
        "qvel_zero": bool(
            np.allclose(
                data.qvel,
                0.0,
                atol=ABSOLUTE_TOLERANCE,
                rtol=0.0,
            )
        ),
        "ctrl_zero": bool(
            np.allclose(
                data.ctrl,
                0.0,
                atol=ABSOLUTE_TOLERANCE,
                rtol=0.0,
            )
        ),
        "qfrc_applied_zero": bool(
            np.allclose(
                data.qfrc_applied,
                0.0,
                atol=ABSOLUTE_TOLERANCE,
                rtol=0.0,
            )
        ),
        "xfrc_applied_zero": bool(
            np.allclose(
                data.xfrc_applied,
                0.0,
                atol=ABSOLUTE_TOLERANCE,
                rtol=0.0,
            )
        ),
    }

    return {
        "checks": checks,
        "passed": all(checks.values()),
    }


def execute(args: argparse.Namespace) -> dict[str, Any]:
    """Execute all direct actuator tests."""

    mjcf_path = args.mjcf.expanduser().resolve()
    mapping_path = args.joint_map.expanduser().resolve()
    actuator_config_path = (
        args.actuator_config.expanduser().resolve()
    )
    report_path = args.report.expanduser().resolve()
    response_csv_path = (
        args.response_csv.expanduser().resolve()
    )

    print("=" * 76)
    print("Layer 00 — Component 00-06.12")
    print("Direct Python Native Actuator Tests")
    print("=" * 76)

    print("Python:", sys.executable)
    print("MuJoCo Python:", mujoco.__version__)
    print("MuJoCo native:", mujoco.mj_versionString())
    print("MJCF:", mjcf_path)

    # ------------------------------------------------------------
    # Validate runtime and input files.
    # ------------------------------------------------------------

    if mujoco.__version__ != EXPECTED_MUJOCO_VERSION:
        raise RuntimeError(
            f"Expected MuJoCo {EXPECTED_MUJOCO_VERSION}, "
            f"found {mujoco.__version__}"
        )

    if mujoco.mj_versionString() != EXPECTED_MUJOCO_VERSION:
        raise RuntimeError(
            f"Expected native MuJoCo {EXPECTED_MUJOCO_VERSION}, "
            f"found {mujoco.mj_versionString()}"
        )

    for path in (
        mjcf_path,
        mapping_path,
        actuator_config_path,
    ):
        if not path.is_file():
            raise FileNotFoundError(path)

    checksum_before = sha256_file(mjcf_path)

    mapping = load_json(mapping_path)
    actuator_config = load_json(actuator_config_path)

    if mapping.get("status") != "passed":
        raise RuntimeError("Joint map status is not passed.")

    if mapping.get("section") != "00-06.10":
        raise RuntimeError(
            "Joint map is not from Section 00-06.10."
        )

    if actuator_config.get("status") != "passed":
        raise RuntimeError(
            "Actuator configuration status is not passed."
        )

    if actuator_config.get("section") != "00-06.11":
        raise RuntimeError(
            "Actuator configuration is not from Section 00-06.11."
        )

    model = mujoco.MjModel.from_xml_path(str(mjcf_path))

    hardware_rows = get_hardware_mapping_rows(mapping)

    # ------------------------------------------------------------
    # Validate compiled actuator order and targets.
    # ------------------------------------------------------------

    actuator_mapping_records: list[dict[str, Any]] = []
    actuator_mapping_valid = True
    actuator_limits_valid = True

    for expected_actuator_id, mapping_row in enumerate(
        hardware_rows
    ):
        expected_joint_name = str(
            mapping_row["ros_joint_name"]
        )

        expected_actuator_name = (
            f"motor_{expected_joint_name}"
        )

        compiled_actuator_name = object_name(
            model,
            mujoco.mjtObj.mjOBJ_ACTUATOR,
            expected_actuator_id,
        )

        target_joint_id = int(
            model.actuator_trnid[expected_actuator_id][0]
        )

        target_joint_name = object_name(
            model,
            mujoco.mjtObj.mjOBJ_JOINT,
            target_joint_id,
        )

        transmission_type = int(
            model.actuator_trntype[expected_actuator_id]
        )

        control_range = (
            model.actuator_ctrlrange[
                expected_actuator_id
            ].astype(float)
        )

        force_range = (
            model.actuator_forcerange[
                expected_actuator_id
            ].astype(float)
        )

        gear = float(
            model.actuator_gear[
                expected_actuator_id
            ][0]
        )

        row_checks = {
            "actuator_name_correct": (
                compiled_actuator_name
                == expected_actuator_name
            ),
            "target_joint_correct": (
                target_joint_name
                == expected_joint_name
            ),
            "joint_transmission": (
                transmission_type
                == int(mujoco.mjtTrn.mjTRN_JOINT)
            ),
            "control_limited": bool(
                model.actuator_ctrllimited[
                    expected_actuator_id
                ]
            ),
            "force_limited": bool(
                model.actuator_forcelimited[
                    expected_actuator_id
                ]
            ),
            "control_range_correct": bool(
                np.allclose(
                    control_range,
                    [-1.0, 1.0],
                    atol=ABSOLUTE_TOLERANCE,
                    rtol=0.0,
                )
            ),
            "force_range_correct": bool(
                np.allclose(
                    force_range,
                    [-1.0, 1.0],
                    atol=ABSOLUTE_TOLERANCE,
                    rtol=0.0,
                )
            ),
            "gear_correct": bool(
                np.isclose(
                    gear,
                    1.0,
                    atol=ABSOLUTE_TOLERANCE,
                    rtol=0.0,
                )
            ),
        }

        actuator_mapping_valid = (
            actuator_mapping_valid
            and row_checks["actuator_name_correct"]
            and row_checks["target_joint_correct"]
            and row_checks["joint_transmission"]
        )

        actuator_limits_valid = (
            actuator_limits_valid
            and row_checks["control_limited"]
            and row_checks["force_limited"]
            and row_checks["control_range_correct"]
            and row_checks["force_range_correct"]
            and row_checks["gear_correct"]
        )

        actuator_mapping_records.append(
            {
                "actuator_id": expected_actuator_id,
                "actuator_name": compiled_actuator_name,
                "target_joint_id": target_joint_id,
                "target_joint_name": target_joint_name,
                "hardware_command_index": int(
                    mapping_row["hardware_command_index"]
                ),
                "control_range": control_range.tolist(),
                "force_range": force_range.tolist(),
                "gear": gear,
                "checks": row_checks,
            }
        )

    # ------------------------------------------------------------
    # Select the clean upper-body joint for direct tests.
    # ------------------------------------------------------------

    (
        test_actuator_id,
        test_joint_id,
        test_dof_index,
    ) = find_actuator_for_joint(
        model,
        TEST_JOINT_NAME,
    )

    test_qpos_index = int(
        model.jnt_qposadr[test_joint_id]
    )

    print("\nSelected test joint:")
    print("  Joint:", TEST_JOINT_NAME)
    print("  Joint ID:", test_joint_id)
    print("  Actuator ID:", test_actuator_id)
    print("  qpos index:", test_qpos_index)
    print("  qvel/DOF index:", test_dof_index)

    # ------------------------------------------------------------
    # Zero-control test.
    # ------------------------------------------------------------

    zero_data = mujoco.MjData(model)
    mujoco.mj_resetData(model, zero_data)
    zero_data.ctrl[:] = 0.0
    mujoco.mj_forward(model, zero_data)

    zero_control_test = {
        "actuator_force_zero": bool(
            np.allclose(
                zero_data.actuator_force,
                0.0,
                atol=ABSOLUTE_TOLERANCE,
                rtol=0.0,
            )
        ),
        "generalized_actuator_force_zero": bool(
            np.allclose(
                zero_data.qfrc_actuator,
                0.0,
                atol=ABSOLUTE_TOLERANCE,
                rtol=0.0,
            )
        ),
    }

    zero_control_test["passed"] = all(
        zero_control_test.values()
    )

    # ------------------------------------------------------------
    # Sign, linearity, and clipping tests.
    # ------------------------------------------------------------

    requested_commands = [
        -2.5,
        -1.0,
        -0.25,
        0.0,
        0.25,
        1.0,
        2.5,
    ]

    command_test_records = [
        evaluate_single_command(
            model,
            test_actuator_id,
            test_dof_index,
            command,
        )
        for command in requested_commands
    ]

    command_tests_passed = all(
        record["actuator_force_correct"]
        and record["generalized_force_correct"]
        and record["other_generalized_forces_zero"]
        for record in command_test_records
    )

    # ------------------------------------------------------------
    # Isolated dynamic-response test.
    # ------------------------------------------------------------

    dynamic_response = test_dynamic_response(
        model,
        test_actuator_id,
        test_dof_index,
        test_qpos_index,
        response_csv_path,
    )

    dynamic_response_passed = all(
        (
            dynamic_response[
                "positive_acceleration_sign_correct"
            ],
            dynamic_response[
                "negative_acceleration_sign_correct"
            ],
            dynamic_response[
                "positive_velocity_sign_correct"
            ],
            dynamic_response[
                "negative_velocity_sign_correct"
            ],
            dynamic_response[
                "positive_response_observed"
            ],
        )
    )

    # ------------------------------------------------------------
    # Reset test.
    # ------------------------------------------------------------

    reset_behavior = test_reset_behavior(
        model,
        test_actuator_id,
        test_qpos_index,
        test_dof_index,
    )

    checksum_after = sha256_file(mjcf_path)

    checks = {
        "mujoco_python_version_3_4_0": (
            mujoco.__version__ == EXPECTED_MUJOCO_VERSION
        ),
        "mujoco_native_version_3_4_0": (
            mujoco.mj_versionString()
            == EXPECTED_MUJOCO_VERSION
        ),
        "nq_34": model.nq == 34,
        "nv_33": model.nv == 33,
        "nu_23": model.nu == 23,
        "na_0": model.na == 0,
        "hardware_mapping_count_23": (
            len(hardware_rows) == 23
        ),
        "actuator_mapping_valid": (
            actuator_mapping_valid
        ),
        "actuator_limits_valid": (
            actuator_limits_valid
        ),
        "zero_control_test_passed": (
            zero_control_test["passed"]
        ),
        "command_sign_and_clipping_tests_passed": (
            command_tests_passed
        ),
        "dynamic_response_passed": (
            dynamic_response_passed
        ),
        "reset_behavior_passed": (
            reset_behavior["passed"]
        ),
        "canonical_mjcf_unchanged": (
            checksum_before == checksum_after
        ),
    }

    status = (
        "passed"
        if all(checks.values())
        else "failed"
    )

    report = {
        "status": status,
        "section": "00-06.12",
        "mujoco_python_version": mujoco.__version__,
        "mujoco_native_version": mujoco.mj_versionString(),
        "canonical_mjcf": str(mjcf_path),
        "checksum_before": checksum_before,
        "checksum_after": checksum_after,
        "model_dimensions": {
            "nq": int(model.nq),
            "nv": int(model.nv),
            "nu": int(model.nu),
            "na": int(model.na),
        },
        "selected_test_joint": {
            "joint_name": TEST_JOINT_NAME,
            "joint_id": int(test_joint_id),
            "actuator_id": int(test_actuator_id),
            "qpos_index": int(test_qpos_index),
            "qvel_dof_index": int(test_dof_index),
        },
        "actuator_mapping": actuator_mapping_records,
        "zero_control_test": zero_control_test,
        "command_tests": command_test_records,
        "dynamic_response": dynamic_response,
        "reset_behavior": reset_behavior,
        "response_csv": str(response_csv_path),
        "checks": checks,
    }

    report_path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    report_path.write_text(
        json.dumps(report, indent=2),
        encoding="utf-8",
    )

    # ------------------------------------------------------------
    # Print a concise terminal result.
    # ------------------------------------------------------------

    print("\nCommand tests:")

    for record in command_test_records:
        print(
            f"  requested={record['requested_control']:5.2f} "
            f"expected_force="
            f"{record['expected_actuator_force']:5.2f} "
            f"actual_force="
            f"{record['actual_actuator_force']:5.2f} "
            f"qfrc="
            f"{record['actual_generalized_force']:5.2f}"
        )

    print("\nDynamic response:")
    print(
        "  Positive qacc delta:",
        dynamic_response["positive_qacc_delta"],
    )
    print(
        "  Negative qacc delta:",
        dynamic_response["negative_qacc_delta"],
    )
    print(
        "  Positive qvel delta:",
        dynamic_response["positive_qvel_delta"],
    )
    print(
        "  Negative qvel delta:",
        dynamic_response["negative_qvel_delta"],
    )
    print(
        "  Final position change:",
        dynamic_response[
            "response_final_position_change_rad"
        ],
    )

    print("\nChecks:")

    for name, passed in checks.items():
        print(
            f"  {name:44s}: "
            f"{'PASS' if passed else 'FAIL'}"
        )

    print("\nReport:", report_path)
    print("Response CSV:", response_csv_path)

    if status != "passed":
        print("\nRESULT: Direct actuator tests FAILED.")
        return report

    print("\nRESULT: Direct actuator tests PASSED.")

    return report


def main() -> int:
    """Parse arguments and always create a failure report on exceptions."""

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--mjcf",
        required=True,
        type=Path,
    )

    parser.add_argument(
        "--joint-map",
        required=True,
        type=Path,
    )

    parser.add_argument(
        "--actuator-config",
        required=True,
        type=Path,
    )

    parser.add_argument(
        "--report",
        required=True,
        type=Path,
    )

    parser.add_argument(
        "--response-csv",
        required=True,
        type=Path,
    )

    args = parser.parse_args()
    report_path = args.report.expanduser().resolve()

    try:
        report = execute(args)

        return 0 if report.get("status") == "passed" else 1

    except Exception as exc:
        failure_report = {
            "status": "failed",
            "section": "00-06.12",
            "error_type": type(exc).__name__,
            "error": str(exc),
        }

        report_path.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        report_path.write_text(
            json.dumps(failure_report, indent=2),
            encoding="utf-8",
        )

        print("\nFAILED:", type(exc).__name__)
        print(str(exc))
        print("Failure report:", report_path)

        return 1


if __name__ == "__main__":
    raise SystemExit(main())
