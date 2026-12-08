#!/usr/bin/env python3

from __future__ import annotations

import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import yaml


COMMAND_JOINTS = [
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

STATE_ONLY_JOINTS = [
    "left_wrist_yaw_joint",
    "right_wrist_yaw_joint",
]

LOGICAL_JOINT_COUNT = 25
COMMAND_JOINT_COUNT = 23


def load_yaml(path: Path) -> dict:
    with path.open(
        "r",
        encoding="utf-8",
    ) as handle:

        value = yaml.safe_load(handle)

    if not isinstance(value, dict):
        raise RuntimeError(
            f"{path}: root must be a mapping."
        )

    return value


def fail(
    failures: list[str],
    message: str,
) -> None:
    failures.append(message)


def require_file(
    failures: list[str],
    path: Path,
) -> None:
    if not path.is_file():
        fail(
            failures,
            f"missing file: {path}",
        )


def main() -> None:

    workspace = Path.cwd().resolve()

    if workspace.name != "ros2_ws":
        raise SystemExit(
            "Run this audit from the ROS 2 workspace root."
        )

    package = (
        workspace
        / "src"
        / "humanoid_mujoco"
    )

    control_msgs = (
        workspace
        / "src"
        / "humanoid_control_msgs"
    )

    required_files = [
        package
        / "config"
        / "asimov_v1_mujoco_motor_control_contract.yaml",

        package
        / "config"
        / "asimov_v1_motor_joint_transmission_contract.yaml",

        package
        / "config"
        / "asimov_v1_actuator_dynamics_contract.yaml",

        package
        / "config"
        / "asimov_mujoco_impedance_servo.yaml",

        package
        / "humanoid_mujoco"
        / "asimov_v1_actuator_envelope.py",

        package
        / "humanoid_mujoco"
        / "mujoco_joint_impedance_servo_node.py",

        package
        / "tools"
        / "validate_actuator_dynamics_contract.py",

        package
        / "tools"
        / "publish_impedance_test_command.py",

        package
        / "tools"
        / "characterize_single_joint_motor.py",

        package
        / "tools"
        / "publish_synchronized_impedance_test_command.py",

        package
        / "models"
        / "asimo"
        / "xmls"
        / "asimov_integration.xml",

        package
        / "models"
        / "asimo"
        / "xmls"
        / "asimov_integration_position.xml",

        control_msgs
        / "msg"
        / "JointImpedanceCommand.msg",
    ]

    failures: list[str] = []

    for path in required_files:
        require_file(
            failures,
            path,
        )

    if failures:
        print(
            "LAYER 05-03 CLOSURE AUDIT: FAIL"
        )

        for item in failures:
            print(
                "FAIL:",
                item,
            )

        raise SystemExit(1)

    dynamics_path = (
        package
        / "config"
        / "asimov_v1_actuator_dynamics_contract.yaml"
    )

    dynamics = load_yaml(
        dynamics_path
    )

    if (
        dynamics.get(
            "logical_joint_count"
        )
        != LOGICAL_JOINT_COUNT
    ):
        fail(
            failures,
            "logical_joint_count != 25",
        )

    if (
        dynamics.get(
            "command_joint_count"
        )
        != COMMAND_JOINT_COUNT
    ):
        fail(
            failures,
            "command_joint_count != 23",
        )

    actual_order = dynamics.get(
        "command_joint_order"
    )

    if actual_order != COMMAND_JOINTS:
        fail(
            failures,
            "actuator contract command order mismatch",
        )

    actual_state_only = dynamics.get(
        "state_only_joints"
    )

    if actual_state_only != STATE_ONLY_JOINTS:
        fail(
            failures,
            "state-only wrist contract mismatch",
        )

    policy = dynamics.get(
        "policy",
        {},
    )

    if (
        policy.get(
            "runtime_torque_limit"
        )
        != "rated_only"
    ):
        fail(
            failures,
            "runtime torque policy is not rated_only",
        )

    peak_policy = policy.get(
        "peak_operation",
        {},
    )

    if bool(
        peak_policy.get(
            "allowed",
            True,
        )
    ):
        fail(
            failures,
            "peak operation is enabled",
        )

    joints = dynamics.get(
        "joints",
        {},
    )

    if len(joints) != 25:
        fail(
            failures,
            f"actuator joint map count={len(joints)}, expected=25",
        )

    for wrist in STATE_ONLY_JOINTS:
        if wrist not in joints:
            fail(
                failures,
                f"missing physical wrist mapping: {wrist}",
            )

    transmission_path = (
        package
        / "config"
        / "asimov_v1_motor_joint_transmission_contract.yaml"
    )

    transmission = load_yaml(
        transmission_path
    )

    transmission_text = (
        transmission_path.read_text(
            encoding="utf-8"
        )
    )

    required_transmission_terms = [
        "parallel_rsu",
        "12.0",
        "36.0",
        "145.4",
        "57.6",
    ]

    for term in required_transmission_terms:
        if term not in transmission_text:
            fail(
                failures,
                (
                    "transmission contract missing "
                    f"required term: {term}"
                ),
            )

    model_path = (
        package
        / "models"
        / "asimo"
        / "xmls"
        / "asimov_integration.xml"
    )

    root = ET.parse(
        model_path
    ).getroot()

    motors = root.findall(
        ".//actuator/motor"
    )

    motor_order = [
        motor.get("joint")
        for motor in motors
    ]

    # Wrist motors exist in the effort model, while both wrists are state-only
    # in the ROS position command contract.
    command_motor_order = [
        joint for joint in motor_order
        if joint not in STATE_ONLY_JOINTS
    ]
    wrist_motor_order = [
        joint for joint in motor_order
        if joint in STATE_ONLY_JOINTS
    ]
    if command_motor_order != COMMAND_JOINTS:
        fail(failures, "MuJoCo effort-model command motor order mismatch")
    if sorted(wrist_motor_order) != sorted(STATE_ONLY_JOINTS):
        fail(failures, "MuJoCo effort-model wrist motor inventory mismatch")

    position_model = ET.parse(model_path.with_name("asimov_integration_position.xml"))
    position_order = [
        actuator.get("joint")
        for actuator in position_model.findall("./actuator/position")
    ]
    if position_order != COMMAND_JOINTS:
        fail(failures, "MuJoCo position actuator order mismatch")

    joint_elements = {
        joint.get("name"): joint
        for joint
        in root.findall(
            ".//joint"
        )
        if joint.get("name")
    }

    all_expected_joints = (
        COMMAND_JOINTS
        + STATE_ONLY_JOINTS
    )

    for joint_name in all_expected_joints:

        joint = joint_elements.get(
            joint_name
        )

        if joint is None:
            fail(
                failures,
                f"MuJoCo joint missing: {joint_name}",
            )
            continue

        for attribute in (
            "armature",
            "frictionloss",
            "damping",
        ):
            if joint.get(
                attribute
            ) is None:
                fail(
                    failures,
                    (
                        f"{joint_name}: "
                        f"missing {attribute}"
                    ),
                )

    message_path = (
        control_msgs
        / "msg"
        / "JointImpedanceCommand.msg"
    )

    message_text = (
        message_path.read_text(
            encoding="utf-8"
        )
    )

    required_message_fields = [
        "string[] joint_names",
        "float64[] desired_position",
        "float64[] desired_velocity",
        "float64[] feedforward_torque",
        "float64[] kp",
        "float64[] kd",
        "bool[] enabled",
    ]

    for field in required_message_fields:
        if field not in message_text:
            fail(
                failures,
                (
                    "JointImpedanceCommand "
                    f"missing field: {field}"
                ),
            )

    servo_path = (
        package
        / "humanoid_mujoco"
        / "mujoco_joint_impedance_servo_node.py"
    )

    servo_text = servo_path.read_text(
        encoding="utf-8"
    )

    required_servo_terms = [
        "rated_only",
        "impedance_effort_dry_run",
        "_rated_effort_limits_nm",
        "peak_operation_allowed",
        "COMMAND_TIMEOUT",
        "NO_IMPEDANCE_COMMAND",
    ]

    for term in required_servo_terms:
        if term not in servo_text:
            fail(
                failures,
                (
                    "servo implementation "
                    f"missing required term: {term}"
                ),
            )

    forbidden_servo_terms = [
        "development_effort_limit_nm",
    ]

    for term in forbidden_servo_terms:
        if term in servo_text:
            fail(
                failures,
                (
                    "obsolete servo term remains: "
                    f"{term}"
                ),
            )

    evidence_dir = (
        package
        / "evidence"
        / "layer05_03_05"
    )

    evidence_files = [
        evidence_dir
        / "left_hip_pitch_joint_positive.json",

        evidence_dir
        / "left_hip_pitch_joint_negative.json",
    ]

    for evidence_path in evidence_files:

        if not evidence_path.is_file():
            fail(
                failures,
                f"missing evidence: {evidence_path}",
            )
            continue

        with evidence_path.open(
            "r",
            encoding="utf-8",
        ) as handle:

            evidence = json.load(
                handle
            )

        if evidence.get(
            "result"
        ) != "PASS":
            fail(
                failures,
                (
                    f"{evidence_path.name}: "
                    "result is not PASS"
                ),
            )

        gates = evidence.get(
            "development_gates",
            {},
        )

        if not gates:
            fail(
                failures,
                (
                    f"{evidence_path.name}: "
                    "missing development gates"
                ),
            )

        for gate_name, gate_value in gates.items():

            if gate_value is not True:
                fail(
                    failures,
                    (
                        f"{evidence_path.name}: "
                        f"{gate_name}=false"
                    ),
                )

        if evidence.get(
            "real_encos_firmware_dynamics_identified"
        ) is not False:
            fail(
                failures,
                (
                    f"{evidence_path.name}: "
                    "real ENCOS identification flag invalid"
                ),
            )

        if evidence.get(
            "actuator_lag_identified"
        ) is not False:
            fail(
                failures,
                (
                    f"{evidence_path.name}: "
                    "actuator lag identification flag invalid"
                ),
            )

    if failures:

        print()
        print(
            "LAYER 05-03 CLOSURE AUDIT: FAIL"
        )

        for item in failures:
            print(
                "FAIL:",
                item,
            )

        print()
        print(
            "FAILURE COUNT:",
            len(failures),
        )

        raise SystemExit(1)

    print()
    print(
        "LAYER 05-03 CLOSURE AUDIT: PASS"
    )

    print(
        "LOGICAL JOINTS:",
        25,
    )

    print(
        "COMMAND JOINTS:",
        23,
    )

    print(
        "STATE-ONLY JOINTS:",
        2,
    )

    print(
        "MUJOCO EFFORT-MODEL MOTORS:",
        len(motors),
    )

    print(
        "MUJOCO POSITION ACTUATORS:",
        len(position_order),
    )

    print(
        "RUNTIME TORQUE POLICY:",
        "RATED_ONLY",
    )

    print(
        "PEAK OPERATION:",
        "DISABLED",
    )

    print(
        "RSU REDUCED-ORDER CONTRACT:",
        "PRESENT",
    )

    print(
        "SINGLE-JOINT EVIDENCE:",
        "PASS",
    )

    print(
        "OBSOLETE 1-NM DEVELOPMENT LIMIT:",
        "ABSENT",
    )

    print(
        "SOURCE INTEGRITY:",
        "PASS",
    )


if __name__ == "__main__":
    main()
