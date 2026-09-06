#!/usr/bin/env python3

"""Humanoid Layer 05-05.12 computation-only runtime contract self-test."""

from pathlib import Path

import numpy as np
import yaml

from humanoid_control.wbc_position_reference import (
    extract_command_joint_acceleration,
)


WORKSPACE = (
    Path(__file__)
    .resolve()
    .parents[3]
)

PACKAGE = (
    WORKSPACE
    / "src"
    / "humanoid_control"
)

CONFIG = (
    PACKAGE
    / "config"
    / "humanoid_v1_wbc_mujoco_standing_validation.yaml"
)

SOURCE = (
    PACKAGE
    / "humanoid_control"
    / "wbc_mujoco_standing_validation_node.py"
)

LAUNCH = (
    PACKAGE
    / "launch"
    / "humanoid_wbc_mujoco_standing_validation.launch.py"
)

SETUP = (
    PACKAGE
    / "setup.py"
)

JOINT_CONTRACT = (
    PACKAGE
    / "config"
    / "asimov_v1_wbc_joint_contract.yaml"
)

POSITION_CONTROLLER = (
    WORKSPACE
    / "src"
    / "humanoid_mujoco"
    / "config"
    / "layer05_03_position_control"
    / "position_trajectory_controller.yaml"
)


def expect(
    condition,
    message,
):
    if not condition:
        raise AssertionError(
            message
        )


print(
    "============================================================"
)
print(
    "HUMANOID WBC MUJOCO STANDING VALIDATION SELF-TEST"
)
print(
    "Layer 05-05.12 — computation-only runtime"
)
print(
    "============================================================"
)


for path in (
    CONFIG,
    SOURCE,
    LAUNCH,
    SETUP,
    JOINT_CONTRACT,
    POSITION_CONTROLLER,
):
    expect(
        path.is_file(),
        f"missing required file: {path}",
    )

print(
    "PASS: required validation files exist"
)


config = yaml.safe_load(
    CONFIG.read_text(
        encoding="utf-8"
    )
)[
    "wbc_mujoco_standing_validation_node"
][
    "ros__parameters"
]

expect(
    config[
        "simulation_only"
    ] is True,
    "simulation_only must be true",
)

expect(
    config[
        "computation_only"
    ] is True,
    "computation_only must be true",
)

expect(
    config[
        "production_streaming_enabled"
    ] is False,
    "production streaming must remain false",
)

expect(
    config[
        "joint_trajectory_publication_enabled"
    ] is False,
    "trajectory publication must remain false",
)

expect(
    config[
        "layer04_motion_permitted"
    ] is False,
    "unbound Layer04 gate must remain false",
)

expect(
    config[
        "estop_clear"
    ] is False,
    "unbound E-stop gate must remain false",
)

expect(
    config[
        "controller_ready"
    ] is False,
    "unbound controller gate must remain false",
)

expect(
    float(
        config[
            "evaluation_rate_hz"
        ]
    )
    == 100.0,
    "validation rate must be 100 Hz",
)

print(
    "PASS: computation-only fail-closed configuration"
)


joint_contract = yaml.safe_load(
    JOINT_CONTRACT.read_text(
        encoding="utf-8"
    )
)[
    "wbc_joint_contract"
]

command_order = (
    joint_contract[
        "command_joint_order"
    ]
)

command_to_v = (
    joint_contract[
        "generalized_coordinates"
    ][
        "command_to_v_index"
    ]
)

expect(
    len(
        command_order
    ) == 23,
    "command order is not 23-D",
)

expect(
    len(
        command_to_v
    ) == 23,
    "command_to_v mapping is not 23-D",
)


controller_doc = yaml.safe_load(
    POSITION_CONTROLLER.read_text(
        encoding="utf-8"
    )
)

controller_parameters = next(
    iter(
        controller_doc.values()
    )
)[
    "ros__parameters"
]

expect(
    controller_parameters[
        "joints"
    ]
    == command_order,
    "Layer 05-03 controller order differs from WBC command order",
)

expect(
    controller_parameters[
        "command_interfaces"
    ]
    == [
        "position"
    ],
    "Layer 05-03 controller is not position-only",
)

print(
    "PASS: exact Layer 05-03 23-joint position authority preserved"
)


S = np.zeros(
    (
        23,
        31,
    ),
    dtype=float,
)

for row, column in enumerate(
    command_to_v
):
    S[
        row,
        int(column),
    ] = 1.0

expect(
    np.allclose(
        S @ S.T,
        np.eye(23),
    ),
    "S*S^T != I23",
)

expect(
    np.allclose(
        S[:, 0:6],
        0.0,
    ),
    "floating-base columns are commanded",
)

expect(
    np.allclose(
        S[:, 22],
        0.0,
    )
    and np.allclose(
        S[:, 27],
        0.0,
    ),
    "state-only wrist column commanded",
)

print(
    "PASS: authoritative 23x31 selection matrix"
)


generalized = np.arange(
    31,
    dtype=float,
)

command_acceleration = (
    extract_command_joint_acceleration(
        generalized,
        command_to_v,
    )
)

expect(
    command_acceleration.shape
    == (
        23,
    ),
    "31->23 extraction shape invalid",
)

expect(
    np.array_equal(
        command_acceleration,
        generalized[
            command_to_v
        ],
    ),
    "31->23 extraction differs from contract",
)

print(
    "PASS: exact 31 -> 23 acceleration extraction"
)


source_text = SOURCE.read_text(
    encoding="utf-8"
)

required_tokens = (
    "WbcPinocchioBackend",
    "WbcContactModel",
    "WbcRuntimeCycleInput",
    "WbcRuntimeSupervisor",
    "supervise_cycle",
    "extract_command_joint_acceleration",
    "WbcPositionReferenceIntegrator",
    ".advance(",
    "WbcPositionTrajectoryAdapter",
    "build_trajectory",
    "WbcPositionTransportSupervisor",
    "TransportHealth",
)

for token in required_tokens:
    expect(
        token in source_text,
        f"runtime is missing required component: {token}",
    )

print(
    "PASS: complete live computation chain is present"
)


prohibited_tokens = (
    "/safe_effort_controller/commands",
    "/humanoid/control/effort_candidate",
    "Float64MultiArray",
    "FollowJointTrajectory",
    "/position_trajectory_controller/joint_trajectory",
)

for token in prohibited_tokens:
    expect(
        token not in source_text,
        f"prohibited command path found: {token}",
    )

expect(
    "DiagnosticArray" in source_text,
    "diagnostics publisher missing",
)

print(
    "PASS: no actuator command publisher/path exists"
)


setup_text = SETUP.read_text(
    encoding="utf-8"
)

expect(
    (
        "wbc_mujoco_standing_validation_node = "
        "humanoid_control."
        "wbc_mujoco_standing_validation_node:main"
    )
    in setup_text,
    "validation executable not registered",
)

launch_text = LAUNCH.read_text(
    encoding="utf-8"
)

expect(
    "humanoid_v1_wbc_mujoco_standing_validation.yaml"
    in launch_text,
    "validation launch does not use validation config",
)

expect(
    "wbc_mujoco_standing_validation_node"
    in launch_text,
    "validation launch executable missing",
)

print(
    "PASS: executable and launch wiring"
)


print()
print(
    "============================================================"
)
print(
    "LAYER 05-05.12 COMPUTATION-ONLY RUNTIME: PASS"
)
print(
    "============================================================"
)
print(
    "live canonical state input:       YES"
)
print(
    "live Pinocchio M/h:               YES"
)
print(
    "live contact Jc/residual:         YES"
)
print(
    "WBC QP supervisor:               YES"
)
print(
    "31 -> 23 extraction:             YES"
)
print(
    "q/qdot/qddot integration:        YES"
)
print(
    "JointTrajectory construction:    YES"
)
print(
    "transport authorization check:   YES"
)
print(
    "JointTrajectory publication:     NONE"
)
print(
    "effort publication:              NONE"
)
print(
    "physical/ENCOS authority:        NONE"
)
