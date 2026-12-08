#!/usr/bin/env python3

"""Validate joint state and hardware interface inventory for the humanoid robot.

This script checks expected joints and state/command interfaces exposed by
ROS 2 hardware interface discovery and by incoming /joint_states and
/dynamic_joint_states messages.
"""
import argparse
import math
import re
import subprocess
import sys
import time
from collections import Counter, defaultdict

import rclpy
from control_msgs.msg import DynamicJointState
from rclpy.node import Node
from rclpy.qos import (
    DurabilityPolicy,
    HistoryPolicy,
    QoSProfile,
    ReliabilityPolicy,
)
from sensor_msgs.msg import JointState


# Joints that are expected to appear in all state message sources.
EXPECTED_STATE_JOINTS = [
    # Left leg
    "left_hip_pitch_joint",
    "left_hip_roll_joint",
    "left_hip_yaw_joint",
    "left_knee_joint",
    "left_ankle_pitch_joint",
    "left_ankle_roll_joint",

    # Right leg
    "right_hip_pitch_joint",
    "right_hip_roll_joint",
    "right_hip_yaw_joint",
    "right_knee_joint",
    "right_ankle_pitch_joint",
    "right_ankle_roll_joint",

    # Waist
    "waist_yaw_joint",

    # Neck
    "neck_yaw_joint",
    "neck_pitch_joint",

    # Right arm
    "right_shoulder_pitch_joint",
    "right_shoulder_roll_joint",
    "right_shoulder_yaw_joint",
    "right_elbow_joint",
    "right_wrist_yaw_joint",

    # Left arm
    "left_shoulder_pitch_joint",
    "left_shoulder_roll_joint",
    "left_shoulder_yaw_joint",
    "left_elbow_joint",
    "left_wrist_yaw_joint",
]


# Joints that are expected to have the selected command interface available.
EXPECTED_COMMAND_JOINTS = [
    # Left leg
    "left_hip_pitch_joint",
    "left_hip_roll_joint",
    "left_hip_yaw_joint",
    "left_knee_joint",
    "left_ankle_pitch_joint",
    "left_ankle_roll_joint",

    # Right leg
    "right_hip_pitch_joint",
    "right_hip_roll_joint",
    "right_hip_yaw_joint",
    "right_knee_joint",
    "right_ankle_pitch_joint",
    "right_ankle_roll_joint",

    # Waist
    "waist_yaw_joint",

    # Neck
    "neck_yaw_joint",
    "neck_pitch_joint",

    # Right arm
    "right_shoulder_pitch_joint",
    "right_shoulder_roll_joint",
    "right_shoulder_yaw_joint",
    "right_elbow_joint",

    # Left arm
    "left_shoulder_pitch_joint",
    "left_shoulder_roll_joint",
    "left_shoulder_yaw_joint",
    "left_elbow_joint",
]


# Joints that are only expected in state reporting.
EXPECTED_STATE_ONLY_JOINTS = {
    "left_wrist_yaw_joint",
    "right_wrist_yaw_joint",
}

# Interfaces required for a complete joint state report.
REQUIRED_JOINT_STATE_INTERFACES = {
    "position",
    "velocity",
    "effort",
}


def is_finite_sequence(values):
    """Return True if all values in the sequence are finite floats."""
    return all(math.isfinite(float(value)) for value in values)


def run_hardware_interface_query():
    """Run ROS 2 control discovery and return the raw interface listing."""
    command = [
        "ros2",
        "control",
        "list_hardware_interfaces",
        "-c",
        "/controller_manager",
    ]

    result = subprocess.run(
        command,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        timeout=10.0,
        check=False,
    )

    if result.returncode != 0:
        raise RuntimeError(
            "ros2 control list_hardware_interfaces failed:\n"
            + result.stderr.strip()
        )

    return result.stdout

ANSI_ESCAPE_RE = re.compile(
    r"\x1B(?:[@-Z\\-_]|\[[0-?]*[ -/]*[@-~])"
)

JOINT_INTERFACE_RE = re.compile(
    r"([A-Za-z0-9_]+_joint)/(position|velocity|effort)"
)


def clean_cli_line(line):
    return ANSI_ESCAPE_RE.sub("", line).strip()

def parse_hardware_interfaces(text):
    state_interfaces = []
    command_interfaces = []

    section = None

    for raw_line in text.splitlines():
        line = clean_cli_line(raw_line)

        if line == "command interfaces":
            section = "command"
            continue

        if line == "state interfaces":
            section = "state"
            continue

        if not line:
            continue

        if section == "command":
            match = JOINT_INTERFACE_RE.search(line)

            if match is None:
                continue

            resource_name = match.group(1)
            interface_type = match.group(2)

            interface_name = (
                f"{resource_name}/{interface_type}"
            )

            command_interfaces.append(
                {
                    "name": interface_name,
                    "available": "[available]" in line,
                    "claimed": (
                        "[claimed]" in line
                        and "[unclaimed]" not in line
                    ),
                    "raw": line,
                }
            )

        elif section == "state":
            # State section contains both joint and sensor resources.
            # Normalize terminal formatting first, then preserve the
            # complete resource/interface token.
            tokens = line.split()

            if not tokens:
                continue

            interface_name = tokens[0]

            state_interfaces.append(interface_name)

    return state_interfaces, command_interfaces


def audit_hardware_interfaces(text, command_interface="effort"):
    """Audit hardware interfaces and return any inventory validation errors."""
    errors = []

    state_interfaces, command_interfaces = parse_hardware_interfaces(text)

    joint_state_map = defaultdict(set)

    for interface in state_interfaces:
        if "/" not in interface:
            continue

        resource_name, interface_name = interface.split("/", 1)

        if resource_name.endswith("_joint"):
            joint_state_map[resource_name].add(interface_name)

    actual_state_joints = set(joint_state_map.keys())
    expected_state_joints = set(EXPECTED_STATE_JOINTS)

    missing_state_joints = sorted(
        expected_state_joints - actual_state_joints
    )

    extra_state_joints = sorted(
        actual_state_joints - expected_state_joints
    )

    if missing_state_joints:
        errors.append(
            "Missing hardware state joints: "
            + ", ".join(missing_state_joints)
        )

    if extra_state_joints:
        errors.append(
            "Unexpected hardware state joints: "
            + ", ".join(extra_state_joints)
        )

    for joint in EXPECTED_STATE_JOINTS:
        actual_interfaces = joint_state_map.get(joint, set())

        missing_interfaces = sorted(
            REQUIRED_JOINT_STATE_INTERFACES - actual_interfaces
        )

        if missing_interfaces:
            errors.append(
                f"{joint}: missing state interfaces: "
                + ", ".join(missing_interfaces)
            )

    selected_commands = [
        entry
        for entry in command_interfaces
        if entry["name"].endswith(f"/{command_interface}")
    ]

    actual_command_joints = {
        entry["name"].rsplit("/", 1)[0]
        for entry in selected_commands
    }

    if len(actual_command_joints) != 23:
        errors.append(
            f"Expected 23 {command_interface} command joints, "
            f"got {len(actual_command_joints)}"
        )

    expected_command_joints = set(EXPECTED_COMMAND_JOINTS)

    missing_command_joints = sorted(
        expected_command_joints - actual_command_joints
    )

    extra_command_joints = sorted(
        actual_command_joints - expected_command_joints
    )

    if missing_command_joints:
        errors.append(
            f"Missing expected {command_interface} command joints: "
            + ", ".join(missing_command_joints)
        )

    if extra_command_joints:
        errors.append(
            f"Unexpected {command_interface} command joints: "
            + ", ".join(extra_command_joints)
        )

    for entry in selected_commands:
        if not entry["available"]:
            errors.append(
                f"Command interface is not available: {entry['name']}"
            )

    joints_with_commands = {
        entry["name"].rsplit("/", 1)[0]
        for entry in command_interfaces
    }
    actual_state_only = actual_state_joints - joints_with_commands

    if actual_state_only != EXPECTED_STATE_ONLY_JOINTS:
        errors.append(
            "State-only joint set mismatch. "
            f"Expected={sorted(EXPECTED_STATE_ONLY_JOINTS)}, "
            f"actual={sorted(actual_state_only)}"
        )

    return {
        "errors": errors,
        "state_joint_count": len(actual_state_joints),
        "state_interface_count": sum(
            len(value)
            for value in joint_state_map.values()
        ),
        "command_joint_count": len(actual_command_joints),
        "state_only_joints": sorted(actual_state_only),
    }


class JointInventoryValidator(Node):
    """ROS 2 node that subscribes to joint state topics for inventory validation."""

    def __init__(self):
        super().__init__("layer_05_02_03_joint_inventory_validator")

        qos = QoSProfile(
            history=HistoryPolicy.KEEP_LAST,
            depth=10,
            reliability=ReliabilityPolicy.RELIABLE,
            durability=DurabilityPolicy.VOLATILE,
        )

        self.joint_state_msg = None
        self.dynamic_joint_state_msg = None

        self.create_subscription(
            JointState,
            "/joint_states",
            self._joint_state_callback,
            qos,
        )

        self.create_subscription(
            DynamicJointState,
            "/dynamic_joint_states",
            self._dynamic_joint_state_callback,
            qos,
        )

    def _joint_state_callback(self, msg):
        """Store the first received /joint_states message for later validation."""
        if self.joint_state_msg is None:
            self.joint_state_msg = msg

    def _dynamic_joint_state_callback(self, msg):
        """Store the first received /dynamic_joint_states message for later validation."""
        if self.dynamic_joint_state_msg is None:
            self.dynamic_joint_state_msg = msg


def audit_joint_state_message(msg):
    """Validate a JointState message and return any joint inventory errors."""
    errors = []

    names = list(msg.name)
    positions = list(msg.position)
    velocities = list(msg.velocity)
    efforts = list(msg.effort)

    expected_set = set(EXPECTED_STATE_JOINTS)
    actual_set = set(names)

    duplicates = sorted(
        name
        for name, count in Counter(names).items()
        if count > 1
    )

    if duplicates:
        errors.append(
            "Duplicate /joint_states names: "
            + ", ".join(duplicates)
        )

    if len(names) != 25:
        errors.append(
            f"/joint_states name length is {len(names)}, expected 25"
        )

    if len(positions) != len(names):
        errors.append(
            f"position length {len(positions)} != name length {len(names)}"
        )

    if len(velocities) != len(names):
        errors.append(
            f"velocity length {len(velocities)} != name length {len(names)}"
        )

    if len(efforts) != len(names):
        errors.append(
            f"effort length {len(efforts)} != name length {len(names)}"
        )

    missing = sorted(expected_set - actual_set)
    extra = sorted(actual_set - expected_set)

    if missing:
        errors.append(
            "Missing /joint_states joints: "
            + ", ".join(missing)
        )

    if extra:
        errors.append(
            "Unexpected /joint_states joints: "
            + ", ".join(extra)
        )

    if positions and not is_finite_sequence(positions):
        errors.append(
            "Non-finite value detected in position[]"
        )

    if velocities and not is_finite_sequence(velocities):
        errors.append(
            "Non-finite value detected in velocity[]"
        )

    if efforts and not is_finite_sequence(efforts):
        errors.append(
            "Non-finite value detected in effort[]"
        )

    mapping = {}

    if (
        len(names) == len(positions)
        and len(names) == len(velocities)
        and len(names) == len(efforts)
    ):
        for index, name in enumerate(names):
            mapping[name] = {
                "position": positions[index],
                "velocity": velocities[index],
                "effort": efforts[index],
            }

    return {
        "errors": errors,
        "count": len(names),
        "mapping": mapping,
    }


def audit_dynamic_joint_state_message(msg):
    """Validate a DynamicJointState message and return any inventory errors."""
    errors = []

    if len(msg.joint_names) != len(msg.interface_values):
        errors.append(
            "/dynamic_joint_states joint_names/interface_values "
            "length mismatch"
        )
        return {
            "errors": errors,
            "joint_count": 0,
        }

    dynamic_map = {}

    for resource_name, interface_value in zip(
        msg.joint_names,
        msg.interface_values,
    ):
        if resource_name in dynamic_map:
            errors.append(f"Duplicate dynamic state resource: {resource_name}")
        interface_names = interface_value.interface_names
        if len(interface_names) != len(interface_value.values):
            errors.append(f"{resource_name}: interface name/value length mismatch")
        if len(set(interface_names)) != len(interface_names):
            errors.append(f"{resource_name}: duplicate dynamic state interface")
        dynamic_map[resource_name] = dict(
            zip(
                interface_value.interface_names,
                interface_value.values,
            )
        )

    dynamic_joint_names = {
        name
        for name in dynamic_map
        if name.endswith("_joint")
    }

    expected_joint_names = set(EXPECTED_STATE_JOINTS)

    missing = sorted(
        expected_joint_names - dynamic_joint_names
    )

    extra = sorted(
        dynamic_joint_names - expected_joint_names
    )

    if missing:
        errors.append(
            "Missing dynamic joint resources: "
            + ", ".join(missing)
        )

    if extra:
        errors.append(
            "Unexpected dynamic joint resources: "
            + ", ".join(extra)
        )

    for joint in EXPECTED_STATE_JOINTS:
        interface_map = dynamic_map.get(joint)

        if interface_map is None:
            continue

        interfaces = set(interface_map.keys())

        missing_interfaces = sorted(
            REQUIRED_JOINT_STATE_INTERFACES - interfaces
        )

        if missing_interfaces:
            errors.append(
                f"{joint}: dynamic state missing interfaces: "
                + ", ".join(missing_interfaces)
            )

        for interface_name in REQUIRED_JOINT_STATE_INTERFACES:
            if interface_name not in interface_map:
                continue

            value = interface_map[interface_name]

            if not math.isfinite(float(value)):
                errors.append(
                    f"{joint}/{interface_name}: non-finite value"
                )

    return {
        "errors": errors,
        "joint_count": len(dynamic_joint_names),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--command-interface",
        choices=("effort", "position"),
        default="effort",
        help="expected command interface for the 23 actuated joints (default: effort)",
    )
    args = parser.parse_args()

    print("=" * 68)
    print("LAYER 05-02.03 — ASIMOV JOINT STATE INVENTORY VALIDATION")
    print("=" * 68)

    all_errors = []

    try:
        hardware_text = run_hardware_interface_query()
    except Exception as exc:
        print(f"HARDWARE INTERFACE QUERY: FAIL — {exc}")
        return 1

    hardware_result = audit_hardware_interfaces(hardware_text, args.command_interface)

    print(
        "Hardware state joints:      "
        f"{hardware_result['state_joint_count']} / 25"
    )

    print(
        "Joint state interfaces:     "
        f"{hardware_result['state_interface_count']} / 75"
    )

    print(
        f"Command joints ({args.command_interface}): "
        f"{hardware_result['command_joint_count']} / 23"
    )

    print(
        "State-only joints:          "
        + ", ".join(hardware_result["state_only_joints"])
    )

    all_errors.extend(hardware_result["errors"])

    rclpy.init()

    node = JointInventoryValidator()

    deadline = time.monotonic() + 8.0

    try:
        while time.monotonic() < deadline:
            if (
                node.joint_state_msg is not None
                and node.dynamic_joint_state_msg is not None
            ):
                break

            rclpy.spin_once(
                node,
                timeout_sec=0.2,
            )

        if node.joint_state_msg is None:
            all_errors.append(
                "No fresh /joint_states message received"
            )
        else:
            result = audit_joint_state_message(
                node.joint_state_msg
            )

            print(
                "/joint_states joints:       "
                f"{result['count']} / 25"
            )

            all_errors.extend(result["errors"])

        if node.dynamic_joint_state_msg is None:
            all_errors.append(
                "No fresh /dynamic_joint_states message received"
            )
        else:
            result = audit_dynamic_joint_state_message(
                node.dynamic_joint_state_msg
            )

            print(
                "/dynamic_joint_states:      "
                f"{result['joint_count']} joint resources"
            )

            all_errors.extend(result["errors"])

    finally:
        node.destroy_node()
        rclpy.shutdown()

    print("-" * 68)

    if all_errors:
        print("RESULT: FAIL")

        for error in all_errors:
            print(f"  FAIL: {error}")

        print("=" * 68)
        return 1

    print("CANONICAL 25-JOINT SET:            PASS")
    print("POSITION INTERFACES:               PASS")
    print("VELOCITY INTERFACES:               PASS")
    print("EFFORT STATE INTERFACES:           PASS")
    print("23-JOINT COMMAND SET:              PASS")
    print("2 STATE-ONLY WRIST JOINTS:         PASS")
    print("/joint_states STRUCTURE:           PASS")
    print("/dynamic_joint_states STRUCTURE:   PASS")
    print("DUPLICATE JOINT CHECK:             PASS")
    print("FINITE VALUE CHECK:                PASS")
    print("RESULT: PASS")
    print("=" * 68)

    return 0


if __name__ == "__main__":
    sys.exit(main())

