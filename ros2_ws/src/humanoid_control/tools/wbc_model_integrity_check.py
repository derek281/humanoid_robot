#!/usr/bin/env python3

from __future__ import annotations

import argparse
import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

import yaml


EXPECTED_RAW_COUNT = 27
EXPECTED_HARDWARE_COUNT = 23
EXPECTED_PASSIVE_COUNT = 2
EXPECTED_RESERVED_COUNT = 2

EXPECTED_WBC_COUNT = 25

EXPECTED_NV = 31

EXPECTED_S_ROWS = 23
EXPECTED_S_COLUMNS = 31

EXPECTED_PASSIVE_JOINTS = {
    "left_toe_joint",
    "right_toe_joint",
}

EXPECTED_RESERVED_JOINTS = {
    "left_wrist_yaw_joint",
    "right_wrist_yaw_joint",
}


def require(
    condition: bool,
    message: str,
) -> None:

    if not condition:
        raise RuntimeError(message)


def load_yaml(
    path: Path,
) -> Any:

    require(
        path.is_file(),
        f"required file does not exist: {path}",
    )

    with path.open(
        "r",
        encoding="utf-8",
    ) as stream:

        return yaml.safe_load(stream)


def load_json(
    path: Path,
) -> Any:

    require(
        path.is_file(),
        f"required file does not exist: {path}",
    )

    with path.open(
        "r",
        encoding="utf-8",
    ) as stream:

        return json.load(stream)


def find_controller_joints(
    document: Any,
) -> list[str]:

    if isinstance(
        document,
        dict,
    ):

        if (
            "safe_effort_controller"
            in document
        ):

            block = document[
                "safe_effort_controller"
            ]

            if isinstance(
                block,
                dict,
            ):

                params = block.get(
                    "ros__parameters",
                    {},
                )

                if isinstance(
                    params,
                    dict,
                ):

                    joints = params.get(
                        "joints"
                    )

                    if isinstance(
                        joints,
                        list,
                    ):

                        return [
                            str(name)
                            for name in joints
                        ]

        for value in document.values():

            result = (
                find_controller_joints(
                    value
                )
            )

            if result:
                return result

    return []


def collect_mjcf_joint_names(
    model_file: Path,
) -> set[str]:

    require(
        model_file.is_file(),
        (
            "required file does not "
            f"exist: {model_file}"
        ),
    )

    tree = ET.parse(
        model_file
    )

    names: set[str] = set()

    for element in (
        tree.getroot().iter(
            "joint"
        )
    ):

        name = element.get(
            "name"
        )

        if name:

            names.add(
                str(name)
            )

    return names


def main() -> None:

    parser = argparse.ArgumentParser(
        description=(
            "Layer 05-05.02 "
            "ASIMOV v1 WBC model "
            "integrity checker"
        )
    )

    parser.add_argument(
        "--mapping",
        required=True,
    )

    parser.add_argument(
        "--joint-map",
        required=True,
    )

    parser.add_argument(
        "--controller-config",
        required=True,
    )

    parser.add_argument(
        "--model-file",
        required=True,
    )

    args = parser.parse_args()

    mapping_path = (
        Path(args.mapping)
        .expanduser()
        .resolve()
    )

    joint_map_path = (
        Path(args.joint_map)
        .expanduser()
        .resolve()
    )

    controller_path = (
        Path(args.controller_config)
        .expanduser()
        .resolve()
    )

    model_path = (
        Path(args.model_file)
        .expanduser()
        .resolve()
    )

    mapping_document = (
        load_yaml(
            mapping_path
        )
    )

    require(
        isinstance(
            mapping_document,
            dict,
        ),
        (
            "WBC mapping root "
            "is not a YAML mapping"
        ),
    )

    require(
        "wbc_model_mapping"
        in mapping_document,
        (
            "missing top-level "
            "wbc_model_mapping"
        ),
    )

    mapping = (
        mapping_document[
            "wbc_model_mapping"
        ]
    )

    require(
        isinstance(
            mapping,
            dict,
        ),
        (
            "wbc_model_mapping "
            "is not a mapping"
        ),
    )

    joint_map = (
        load_json(
            joint_map_path
        )
    )

    require(
        isinstance(
            joint_map,
            dict,
        ),
        "joint map root is invalid",
    )

    raw_joints = (
        joint_map.get(
            "joints"
        )
    )

    require(
        isinstance(
            raw_joints,
            list,
        ),
        (
            "joint map does not "
            "contain a joints list"
        ),
    )

    require(
        len(raw_joints)
        == EXPECTED_RAW_COUNT,
        (
            "raw joint count "
            f"{len(raw_joints)} "
            f"!= {EXPECTED_RAW_COUNT}"
        ),
    )

    raw_names = [
        str(
            joint[
                "ros_joint_name"
            ]
        )
        for joint
        in raw_joints
    ]

    require(
        len(set(raw_names))
        == EXPECTED_RAW_COUNT,
        (
            "raw joint names are "
            "not unique"
        ),
    )

    print(
        "RAW MUJOCO 27-JOINT MAP: PASS"
    )

    hardware_joints = [
        joint
        for joint
        in raw_joints
        if joint.get(
            "hardware_command_index"
        )
        is not None
    ]

    require(
        len(hardware_joints)
        == EXPECTED_HARDWARE_COUNT,
        (
            "hardware baseline count "
            f"{len(hardware_joints)} "
            f"!= {EXPECTED_HARDWARE_COUNT}"
        ),
    )

    print(
        (
            "HARDWARE BASELINE "
            "23-DOF MAP: PASS"
        )
    )

    passive_joints = [
        joint
        for joint
        in raw_joints
        if str(
            joint.get(
                "actuation_policy",
                "",
            )
        )
        == "simulation_passive"
    ]

    passive_names = {
        str(
            joint[
                "ros_joint_name"
            ]
        )
        for joint
        in passive_joints
    }

    require(
        len(passive_joints)
        == EXPECTED_PASSIVE_COUNT,
        (
            "simulation passive count "
            f"{len(passive_joints)} "
            f"!= {EXPECTED_PASSIVE_COUNT}"
        ),
    )

    require(
        passive_names
        == EXPECTED_PASSIVE_JOINTS,
        (
            "simulation passive joint "
            f"set is {sorted(passive_names)}"
        ),
    )

    print(
        (
            "SIMULATION PASSIVE "
            "TOE COUNT: PASS"
        )
    )

    reserved_joints = [
        joint
        for joint
        in raw_joints
        if str(
            joint.get(
                "actuation_policy",
                "",
            )
        )
        == "optional_reserved"
    ]

    reserved_names = {
        str(
            joint[
                "ros_joint_name"
            ]
        )
        for joint
        in reserved_joints
    }

    require(
        len(reserved_joints)
        == EXPECTED_RESERVED_COUNT,
        (
            "optional reserved count "
            f"{len(reserved_joints)} "
            f"!= {EXPECTED_RESERVED_COUNT}"
        ),
    )

    require(
        reserved_names
        == EXPECTED_RESERVED_JOINTS,
        (
            "optional reserved joint "
            f"set is {sorted(reserved_names)}"
        ),
    )

    print(
        (
            "OPTIONAL RESERVED "
            "WRIST COUNT: PASS"
        )
    )

    hardware_joints = sorted(
        hardware_joints,
        key=lambda joint: int(
            joint[
                "hardware_command_index"
            ]
        ),
    )

    hardware_indices = [
        int(
            joint[
                "hardware_command_index"
            ]
        )
        for joint
        in hardware_joints
    ]

    require(
        hardware_indices
        == list(
            range(
                EXPECTED_HARDWARE_COUNT
            )
        ),
        (
            "hardware command indices "
            "are not contiguous 0..22"
        ),
    )

    print(
        (
            "HARDWARE COMMAND "
            "INDICES 0..22: PASS"
        )
    )

    command_order = [
        str(
            joint[
                "ros_joint_name"
            ]
        )
        for joint
        in hardware_joints
    ]

    canonical_order = mapping.get(
        "canonical_body_joint_order"
    )

    require(
        isinstance(
            canonical_order,
            list,
        ),
        (
            "canonical_body_joint_order "
            "is missing"
        ),
    )

    canonical_order = [
        str(name)
        for name
        in canonical_order
    ]

    require(
        len(canonical_order)
        == EXPECTED_WBC_COUNT,
        (
            "canonical WBC joint "
            f"count {len(canonical_order)} "
            f"!= {EXPECTED_WBC_COUNT}"
        ),
    )

    require(
        len(set(canonical_order))
        == EXPECTED_WBC_COUNT,
        (
            "canonical WBC joint "
            "names are not unique"
        ),
    )

    print(
        (
            "CANONICAL WBC "
            "25-JOINT SET: PASS"
        )
    )

    expected_reduced_set = (
        set(raw_names)
        - passive_names
    )

    require(
        set(canonical_order)
        == expected_reduced_set,
        (
            "canonical WBC set does "
            "not equal raw model "
            "minus passive toes"
        ),
    )

    print(
        (
            "RAW-MAP MINUS TOES "
            "= WBC STATE SET: PASS"
        )
    )

    noncommandable = mapping.get(
        "noncommandable_control_state_joints",
        [],
    )

    require(
        set(
            str(name)
            for name
            in noncommandable
        )
        == EXPECTED_RESERVED_JOINTS,
        (
            "noncommandable control "
            "state joints must be "
            "the two wrist-yaw joints"
        ),
    )

    generalized_velocity = (
        mapping.get(
            "generalized_velocity",
            {},
        )
    )

    require(
        isinstance(
            generalized_velocity,
            dict,
        ),
        (
            "generalized_velocity "
            "mapping missing"
        ),
    )

    nv = int(
        generalized_velocity.get(
            "dimension",
            -1,
        )
    )

    require(
        nv == EXPECTED_NV,
        (
            f"WBC nv={nv}, "
            f"expected {EXPECTED_NV}"
        ),
    )

    print(
        (
            "WBC GENERALIZED "
            "VELOCITY NV=31: PASS"
        )
    )

    #
    # Build S from the authoritative
    # hardware command order.
    #
    canonical_index = {
        joint_name: index
        for index, joint_name
        in enumerate(
            canonical_order
        )
    }

    selected_columns: list[int] = []

    for joint_name in command_order:

        require(
            joint_name
            in canonical_index,
            (
                "hardware command joint "
                "missing from canonical "
                f"WBC state: {joint_name}"
            ),
        )

        selected_columns.append(
            6
            + canonical_index[
                joint_name
            ]
        )

    require(
        len(selected_columns)
        == EXPECTED_S_ROWS,
        (
            "selection matrix row "
            "count is not 23"
        ),
    )

    require(
        all(
            0 <= column
            < EXPECTED_S_COLUMNS
            for column
            in selected_columns
        ),
        (
            "selection matrix column "
            "out of range"
        ),
    )

    print(
        (
            "WBC SELECTION MATRIX "
            "SHAPE 23x31: PASS"
        )
    )

    require(
        all(
            column >= 6
            for column
            in selected_columns
        ),
        (
            "floating-base column "
            "selected by actuator"
        ),
    )

    print(
        (
            "WBC FLOATING-BASE "
            "UNACTUATED: PASS"
        )
    )

    reserved_columns = {
        6
        + canonical_index[
            name
        ]
        for name
        in EXPECTED_RESERVED_JOINTS
    }

    require(
        not (
            set(selected_columns)
            & reserved_columns
        ),
        (
            "reserved wrist-yaw "
            "column selected by S"
        ),
    )

    print(
        (
            "WBC RESERVED WRISTS "
            "UNACTUATED: PASS"
        )
    )

    #
    # One-hot S rows plus unique
    # selected columns implies:
    #
    # S * S^T = I23
    #
    require(
        len(
            set(
                selected_columns
            )
        )
        == EXPECTED_S_ROWS,
        (
            "selection matrix contains "
            "duplicate selected columns"
        ),
    )

    print(
        "WBC S*S^T = I23: PASS"
    )

    controller_document = (
        load_yaml(
            controller_path
        )
    )

    controller_order = (
        find_controller_joints(
            controller_document
        )
    )

    require(
        len(controller_order)
        == EXPECTED_HARDWARE_COUNT,
        (
            "safe_effort_controller "
            "does not contain exactly "
            "23 joints"
        ),
    )

    if (
        controller_order
        != command_order
    ):

        print()
        print(
            (
                "ERROR: "
                "safe_effort_controller "
                "order mismatch"
            )
        )

        print()
        print(
            "Authoritative hardware order:"
        )

        for index, name in enumerate(
            command_order
        ):
            print(
                f"  {index:02d}: {name}"
            )

        print()
        print(
            "safe_effort_controller order:"
        )

        for index, name in enumerate(
            controller_order
        ):
            print(
                f"  {index:02d}: {name}"
            )

        raise RuntimeError(
            (
                "WBC actuator order does "
                "not exactly match "
                "safe_effort_controller"
            )
        )

    print(
        (
            "SAFE_EFFORT_CONTROLLER "
            "ORDER: PASS"
        )
    )

    mjcf_joint_names = (
        collect_mjcf_joint_names(
            model_path
        )
    )

    missing_model_joints = [
        name
        for name
        in raw_names
        if name
        not in mjcf_joint_names
    ]

    require(
        not missing_model_joints,
        (
            "canonical MuJoCo model "
            "is missing mapped joints: "
            f"{missing_model_joints}"
        ),
    )

    print(
        (
            "CANONICAL MUJOCO "
            "JOINT INTEGRITY: PASS"
        )
    )

    print()
    print(
        (
            "Authoritative 23-element "
            "WBC output order:"
        )
    )

    for index, name in enumerate(
        command_order
    ):

        print(
            f"  {index:02d}: {name}"
        )

    print()
    print(
        "=============================================="
    )

    print(
        (
            "LAYER 05-05.02 "
            "MODEL INTEGRITY: PASS"
        )
    )

    print(
        "=============================================="
    )


if __name__ == "__main__":

    try:

        main()

    except Exception as exc:

        print(
            (
                "WBC MODEL INTEGRITY: "
                f"FAIL: {exc}"
            ),
            file=sys.stderr,
        )

        sys.exit(1)
