#!/usr/bin/env python3

from pathlib import Path
import sys

import yaml


WORKSPACE = Path(__file__).resolve().parents[3]

CONTROL_ROOT = (
    WORKSPACE
    / "src"
    / "humanoid_control"
)

MUJOCO_ROOT = (
    WORKSPACE
    / "src"
    / "humanoid_mujoco"
)

JOINT_CONTRACT_PATH = (
    CONTROL_ROOT
    / "config"
    / "asimov_v1_wbc_joint_contract.yaml"
)

WBC_MAPPING_PATH = (
    CONTROL_ROOT
    / "config"
    / "asimov_v1_wbc_model_mapping.yaml"
)

POSITION_CONTROLLER_PATH = (
    MUJOCO_ROOT
    / "config"
    / "layer05_03_position_control"
    / "position_trajectory_controller.yaml"
)


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def load_yaml(path):
    require(
        path.is_file(),
        f"missing file: {path}",
    )

    with path.open(
        "r",
        encoding="utf-8",
    ) as stream:
        data = yaml.safe_load(stream)

    require(
        isinstance(data, dict),
        f"YAML root must be mapping: {path}",
    )

    return data


def find_key(data, wanted):
    if isinstance(data, dict):
        if wanted in data:
            return data[wanted]

        for value in data.values():
            result = find_key(
                value,
                wanted,
            )

            if result is not None:
                return result

    elif isinstance(data, list):
        for value in data:
            result = find_key(
                value,
                wanted,
            )

            if result is not None:
                return result

    return None


def main():
    print(
        "============================================================"
    )
    print(
        "Layer 05-05.02 WBC Joint Contract Self-Test"
    )
    print(
        "============================================================"
    )

    joint_doc = load_yaml(
        JOINT_CONTRACT_PATH
    )

    mapping_doc = load_yaml(
        WBC_MAPPING_PATH
    )

    controller_doc = load_yaml(
        POSITION_CONTROLLER_PATH
    )

    contract = joint_doc.get(
        "wbc_joint_contract"
    )

    require(
        isinstance(contract, dict),
        "wbc_joint_contract mapping missing",
    )

    state_order = contract[
        "state_joint_order"
    ]

    command_order = contract[
        "command_joint_order"
    ]

    state_only = contract[
        "state_only_joints"
    ]

    dimensions = contract[
        "dimensions"
    ]

    index_mapping = contract[
        "mapping"
    ]

    generalized = contract[
        "generalized_coordinates"
    ]

    # ---------------------------------------------------------
    # Basic dimensions
    # ---------------------------------------------------------

    require(
        len(state_order) == 25,
        f"state order count={len(state_order)}, expected 25",
    )

    require(
        len(command_order) == 23,
        f"command order count={len(command_order)}, expected 23",
    )

    require(
        len(state_only) == 2,
        f"state-only count={len(state_only)}, expected 2",
    )

    require(
        dimensions[
            "logical_state_joint_count"
        ] == 25,
        "logical_state_joint_count must be 25",
    )

    require(
        dimensions[
            "command_joint_count"
        ] == 23,
        "command_joint_count must be 23",
    )

    require(
        dimensions[
            "pinocchio_nq"
        ] == 32,
        "Pinocchio nq must be 32",
    )

    require(
        dimensions[
            "pinocchio_nv"
        ] == 31,
        "Pinocchio nv must be 31",
    )

    # ---------------------------------------------------------
    # Uniqueness / sets
    # ---------------------------------------------------------

    require(
        len(set(state_order))
        == len(state_order),
        "duplicate joint in 25-state order",
    )

    require(
        len(set(command_order))
        == len(command_order),
        "duplicate joint in 23-command order",
    )

    expected_state_only = [
        "left_wrist_yaw_joint",
        "right_wrist_yaw_joint",
    ]

    require(
        state_only == expected_state_only,
        "state-only joint list changed unexpectedly",
    )

    require(
        set(command_order).issubset(
            set(state_order)
        ),
        "command joint is absent from state order",
    )

    require(
        set(state_order)
        - set(command_order)
        == set(state_only),
        "state minus command set must equal "
        "the two wrist-yaw joints",
    )

    for joint in state_only:
        require(
            joint not in command_order,
            f"state-only joint became commandable: {joint}",
        )

    # ---------------------------------------------------------
    # Match existing WBC canonical state order
    # ---------------------------------------------------------

    existing_state_order = find_key(
        mapping_doc,
        "canonical_body_joint_order",
    )

    require(
        existing_state_order is not None,
        "canonical_body_joint_order missing "
        "from WBC model mapping",
    )

    require(
        state_order == existing_state_order,
        "05-05.02 state order does not exactly "
        "match WBC model mapping",
    )

    existing_noncommandable = find_key(
        mapping_doc,
        "noncommandable_control_state_joints",
    )

    require(
        existing_noncommandable
        == state_only,
        "WBC model mapping noncommandable "
        "joint list differs from joint contract",
    )

    # ---------------------------------------------------------
    # Match Layer 05-03 authoritative command order
    # ---------------------------------------------------------

    controller_joints = find_key(
        controller_doc,
        "joints",
    )

    require(
        controller_joints is not None,
        "Layer 05-03 controller joints missing",
    )

    require(
        command_order == controller_joints,
        "05-05.02 command order does not exactly "
        "match Layer 05-03 controller order",
    )

    # ---------------------------------------------------------
    # Explicit command -> state mapping
    # ---------------------------------------------------------

    command_to_state = index_mapping[
        "command_to_state_index"
    ]

    require(
        len(command_to_state) == 23,
        "command_to_state_index must contain 23 values",
    )

    require(
        len(set(command_to_state)) == 23,
        "command_to_state_index contains duplicate "
        "state indices",
    )

    for command_index, state_index in enumerate(
        command_to_state
    ):
        require(
            0 <= state_index < 25,
            f"invalid state index: {state_index}",
        )

        expected_name = command_order[
            command_index
        ]

        actual_name = state_order[
            state_index
        ]

        require(
            actual_name == expected_name,
            "command->state mapping mismatch at "
            f"command index {command_index}: "
            f"expected {expected_name}, "
            f"got {actual_name}",
        )

    # ---------------------------------------------------------
    # Explicit state -> command mapping
    # ---------------------------------------------------------

    state_to_command = index_mapping[
        "state_to_command_index"
    ]

    require(
        len(state_to_command) == 25,
        "state_to_command_index must contain 25 values",
    )

    for state_index, command_index in enumerate(
        state_to_command
    ):
        state_name = state_order[
            state_index
        ]

        if state_name in state_only:
            require(
                command_index is None,
                f"{state_name} must map to null",
            )

            continue

        require(
            isinstance(command_index, int),
            f"{state_name} must map to command index",
        )

        require(
            0 <= command_index < 23,
            f"invalid command index for {state_name}",
        )

        require(
            command_order[
                command_index
            ] == state_name,
            f"state->command mismatch for {state_name}",
        )

    # Verify inverse mapping.
    for command_index, state_index in enumerate(
        command_to_state
    ):
        require(
            state_to_command[
                state_index
            ] == command_index,
            "command/state mappings are not inverses",
        )

    # ---------------------------------------------------------
    # Generalized q/v index mapping
    # ---------------------------------------------------------

    q_offset = generalized[
        "q_body_offset"
    ]

    v_offset = generalized[
        "v_body_offset"
    ]

    require(
        q_offset == 7,
        "q body offset must be 7",
    )

    require(
        v_offset == 6,
        "v body offset must be 6",
    )

    command_to_q = generalized[
        "command_to_q_index"
    ]

    command_to_v = generalized[
        "command_to_v_index"
    ]

    require(
        len(command_to_q) == 23,
        "command_to_q_index must contain 23 values",
    )

    require(
        len(command_to_v) == 23,
        "command_to_v_index must contain 23 values",
    )

    for command_index, state_index in enumerate(
        command_to_state
    ):
        expected_q = q_offset + state_index
        expected_v = v_offset + state_index

        require(
            command_to_q[
                command_index
            ] == expected_q,
            "command q-index mismatch at "
            f"{command_index}",
        )

        require(
            command_to_v[
                command_index
            ] == expected_v,
            "command v-index mismatch at "
            f"{command_index}",
        )

    wrist_q = generalized[
        "state_only_q_indices"
    ]

    wrist_v = generalized[
        "state_only_v_indices"
    ]

    for joint in state_only:
        state_index = state_order.index(
            joint
        )

        require(
            wrist_q[joint]
            == q_offset + state_index,
            f"wrong q index for {joint}",
        )

        require(
            wrist_v[joint]
            == v_offset + state_index,
            f"wrong v index for {joint}",
        )

    # ---------------------------------------------------------
    # Simulation-only toe exclusion
    # ---------------------------------------------------------

    excluded = contract[
        "simulation_only_excluded_joints"
    ]

    require(
        excluded == [
            "left_toe_joint",
            "right_toe_joint",
        ],
        "simulation-only excluded-joint contract changed",
    )

    for toe in excluded:
        require(
            toe not in state_order,
            f"{toe} leaked into WBC state order",
        )

        require(
            toe not in command_order,
            f"{toe} leaked into WBC command order",
        )

    # ---------------------------------------------------------
    # PASS report
    # ---------------------------------------------------------

    print()
    print("PASS: WBC state joint count = 25")
    print("PASS: Layer 05-03 command joint count = 23")
    print("PASS: state-only joint count = 2")
    print("PASS: nq = 32")
    print("PASS: nv = 31")
    print("PASS: WBC state order exactly preserved")
    print("PASS: Layer 05-03 command order exactly preserved")
    print("PASS: command set = state set - wrist-yaw joints")
    print("PASS: left wrist yaw remains state-only")
    print("PASS: right wrist yaw remains state-only")
    print("PASS: command->state mapping valid")
    print("PASS: state->command mapping valid")
    print("PASS: mappings are exact inverses")
    print("PASS: q-index mapping valid")
    print("PASS: v-index mapping valid")
    print("PASS: passive toe joints excluded")
    print()
    print(
        "PASS: Layer 05-05.02 canonical joint contract"
    )

    return 0


if __name__ == "__main__":
    try:
        result = main()
        raise SystemExit(result)

    except Exception as exc:
        print()
        print(
            f"FAIL: {exc}",
            file=sys.stderr,
        )
        raise
