#!/usr/bin/env python3

from pathlib import Path
import sys

import yaml


WORKSPACE = Path(__file__).resolve().parents[3]

CONTROL_PACKAGE = WORKSPACE / "src" / "humanoid_control"
MUJOCO_PACKAGE = WORKSPACE / "src" / "humanoid_mujoco"

WBC_CONTRACT = (
    CONTROL_PACKAGE
    / "config"
    / "asimov_v1_whole_body_control_contract.yaml"
)

MODEL_MAPPING = (
    CONTROL_PACKAGE
    / "config"
    / "asimov_v1_wbc_model_mapping.yaml"
)

POSITION_CONTROLLERS = (
    MUJOCO_PACKAGE
    / "config"
    / "asimov_mujoco_position_controllers.yaml"
)

LAYER05_03_ACCEPTANCE = (
    MUJOCO_PACKAGE
    / "config"
    / "layer05_03_position_control"
    / "05-03.19_chapter_acceptance.md"
)


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def load_yaml(path):
    require(path.is_file(), f"missing file: {path}")

    with path.open("r", encoding="utf-8") as stream:
        data = yaml.safe_load(stream)

    require(
        isinstance(data, dict),
        f"YAML root must be a mapping: {path}",
    )

    return data


def find_key(data, target_key):
    """
    Recursively find a mapping entry by key.

    This is intentional because the existing Layer 05-05 YAML files
    contain their contracts beneath package/robot root mappings.
    """

    if isinstance(data, dict):
        if target_key in data:
            return data[target_key]

        for value in data.values():
            found = find_key(value, target_key)

            if found is not None:
                return found

    elif isinstance(data, list):
        for value in data:
            found = find_key(value, target_key)

            if found is not None:
                return found

    return None


def require_mapping(data, key_name):
    result = find_key(data, key_name)

    require(
        result is not None,
        f"required YAML key not found: {key_name}",
    )

    require(
        isinstance(result, dict),
        f"{key_name} must contain a mapping",
    )

    return result


def main():
    print("============================================================")
    print("Layer 05-05.01 Position Architecture Contract Self-Test")
    print("============================================================")

    contract = load_yaml(WBC_CONTRACT)
    mapping = load_yaml(MODEL_MAPPING)

    print()
    print("Contract YAML root keys:")
    print(" ", list(contract.keys()))

    print()
    print("Model mapping YAML root keys:")
    print(" ", list(mapping.keys()))

    # ---------------------------------------------------------
    # WBC output architecture
    # ---------------------------------------------------------

    output = require_mapping(
        contract,
        "output_contract",
    )

    require(
        "primary_motion_output" in output,
        "primary_motion_output missing from output_contract",
    )

    motion = output["primary_motion_output"]

    require(
        motion["type"] == "joint_position_reference",
        "primary WBC output must be joint_position_reference",
    )

    require(
        motion["command_joint_count"] == 23,
        "primary WBC output must contain exactly 23 command joints",
    )

    require(
        motion["joint_order_source"]
        == "layer_05_03_authoritative_command_joint_contract",
        "WBC does not inherit Layer 05-03 command-joint order",
    )

    require(
        motion["target_controller"]
        == "position_trajectory_controller",
        "unexpected Layer 05-03 target controller",
    )

    require(
        motion["target_action"]
        == "/position_trajectory_controller/follow_joint_trajectory",
        "unexpected trajectory-controller action",
    )

    require(
        motion["direct_controller_action_permitted"] is False,
        "WBC must not directly own FollowJointTrajectory",
    )

    # ---------------------------------------------------------
    # Legacy effort path
    # ---------------------------------------------------------

    require(
        "legacy_effort_candidate" in output,
        "legacy_effort_candidate definition missing",
    )

    legacy = output["legacy_effort_candidate"]

    require(
        legacy["name"]
        == "/humanoid/control/effort_candidate",
        "legacy effort topic unexpectedly changed",
    )

    require(
        legacy["element_count"] == 23,
        "legacy effort-vector size unexpectedly changed",
    )

    require(
        legacy["publication_enabled"] is False,
        "legacy effort publication must remain disabled",
    )

    require(
        legacy["actuator_command_use_permitted"] is False,
        "legacy effort output must not become an actuator command",
    )

    # ---------------------------------------------------------
    # Internal WBC dynamics
    # ---------------------------------------------------------

    require(
        "internal_dynamics_outputs" in output,
        "internal_dynamics_outputs missing",
    )

    dynamics = output["internal_dynamics_outputs"]

    require(
        dynamics[
            "generalized_acceleration_solution_permitted"
        ] is True,
        "WBC must remain allowed to solve generalized acceleration",
    )

    require(
        dynamics[
            "actuator_effort_solution_permitted"
        ] is True,
        "WBC must remain allowed to solve actuator effort internally",
    )

    require(
        dynamics[
            "contact_force_solution_permitted"
        ] is True,
        "WBC must remain allowed to solve contact forces",
    )

    require(
        dynamics[
            "actuator_effort_is_actuator_command"
        ] is False,
        "internal QP torque must NOT be an actuator command",
    )

    # ---------------------------------------------------------
    # Safety ownership
    # ---------------------------------------------------------

    safety_ownership = require_mapping(
        contract,
        "safety_ownership",
    )

    require(
        safety_ownership[
            "layer_04_retains_final_command_authority"
        ] is True,
        "Layer 04 must retain final safety authority",
    )

    require(
        safety_ownership[
            "layer_05_03_position_contract_must_be_satisfied"
        ] is True,
        "Layer 05-03 position contract must remain mandatory",
    )

    require(
        safety_ownership[
            "wbc_may_activate_effort_controller"
        ] is False,
        "WBC must not activate effort controller",
    )

    require(
        safety_ownership[
            "wbc_may_activate_position_controller"
        ] is False,
        "WBC must not activate position controller",
    )

    # ---------------------------------------------------------
    # Controller ownership
    # ---------------------------------------------------------

    controller_ownership = require_mapping(
        contract,
        "controller_ownership",
    )

    require(
        "whole_body_mode" in controller_ownership,
        "whole_body_mode missing",
    )

    whole_body_mode = controller_ownership["whole_body_mode"]

    require(
        whole_body_mode[
            "wbc_direct_controller_claim_permitted"
        ] is False,
        "WBC direct ros2_control ownership must be prohibited",
    )

    require(
        whole_body_mode[
            "position_reference_adapter_required"
        ] is True,
        "Layer 05-05 position-reference adapter must be required",
    )

    require(
        whole_body_mode[
            "legacy_effort_candidate_path_enabled"
        ] is False,
        "legacy effort candidate path must remain disabled",
    )

    # ---------------------------------------------------------
    # Runtime
    # ---------------------------------------------------------

    runtime = require_mapping(
        contract,
        "runtime",
    )

    require(
        runtime[
            "nonzero_runtime_effort_enabled"
        ] is False,
        "runtime effort actuation must remain disabled",
    )

    require(
        runtime[
            "position_reference_runtime_enabled"
        ] is False,
        "position-reference runtime must remain disabled "
        "until later Layer 05-05 sections",
    )

    require(
        runtime[
            "legacy_effort_output_enabled"
        ] is False,
        "legacy effort runtime must remain disabled",
    )

    # ---------------------------------------------------------
    # Model mapping safety
    # ---------------------------------------------------------

    model_safety = require_mapping(
        mapping,
        "safety",
    )

    require(
        model_safety[
            "effort_candidate_publication_enabled"
        ] is False,
        "model mapping enables effort-candidate publication",
    )

    require(
        model_safety[
            "effort_solution_is_internal_diagnostic_only"
        ] is True,
        "effort solution must be internal/diagnostic only",
    )

    require(
        model_safety[
            "position_reference_generation_enabled"
        ] is False,
        "position generation must not be enabled in 05-05.01",
    )

    require(
        model_safety[
            "position_reference_publication_enabled"
        ] is False,
        "position publication must not be enabled in 05-05.01",
    )

    require(
        model_safety[
            "direct_position_controller_claim_enabled"
        ] is False,
        "WBC must not directly claim position controller",
    )

    # ---------------------------------------------------------
    # Layer 05-03 authority verification
    # ---------------------------------------------------------

    require(
        POSITION_CONTROLLERS.is_file(),
        f"missing controller config: {POSITION_CONTROLLERS}",
    )

    controller_text = POSITION_CONTROLLERS.read_text(
        encoding="utf-8"
    )

    require(
        "position_trajectory_controller" in controller_text,
        "Layer 05-03 position_trajectory_controller missing",
    )

    require(
        "joint_trajectory_controller/JointTrajectoryController"
        in controller_text,
        "Layer 05-03 controller is not JointTrajectoryController",
    )

    require(
        LAYER05_03_ACCEPTANCE.is_file(),
        f"missing Layer 05-03 acceptance record: "
        f"{LAYER05_03_ACCEPTANCE}",
    )

    acceptance_text = LAYER05_03_ACCEPTANCE.read_text(
        encoding="utf-8"
    )

    require(
        "23-joint safety contract" in acceptance_text,
        "Layer 05-03 accepted 23-joint contract not found",
    )

    require(
        "FollowJointTrajectory" in acceptance_text,
        "Layer 05-03 accepted FollowJointTrajectory path not found",
    )

    # ---------------------------------------------------------
    # PASS
    # ---------------------------------------------------------

    print()
    print("PASS: Layer 05-05.01 architecture contract")
    print("PASS: primary WBC output = joint position reference")
    print("PASS: command joint count = 23")
    print("PASS: Layer 05-03 joint order is authoritative")
    print("PASS: target = position_trajectory_controller")
    print("PASS: WBC direct controller ownership prohibited")
    print("PASS: Layer 04 retains final safety authority")
    print("PASS: legacy effort output disabled")
    print("PASS: QP torque remains an internal dynamics result")
    print("PASS: QP torque is NOT an actuator command")
    print("PASS: contact-force solution remains permitted")
    print("PASS: position-reference adapter required")
    print("PASS: position runtime remains disabled")
    print("PASS: Layer 05-03 accepted control path verified")

    return 0


if __name__ == "__main__":
    try:
        rc = main()
        raise SystemExit(rc)

    except Exception as exc:
        print()
        print(f"FAIL: {exc}", file=sys.stderr)
        raise
