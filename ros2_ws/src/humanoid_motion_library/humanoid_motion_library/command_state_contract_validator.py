from __future__ import annotations

import math
import sys
import threading

import rclpy
from rclpy.node import Node
from sensor_msgs.msg import JointState

from humanoid_motion_library.motion_library_db import (
    COMMAND_JOINTS,
    EXPECTED_STATE_JOINTS,
    STATE_ONLY_JOINTS,
)


class ContractValidationError(RuntimeError):
    pass


class CommandStateContractValidator(Node):

    def __init__(self) -> None:
        super().__init__(
            "command_state_contract_validator"
        )

        self._message: JointState | None = None
        self._received = threading.Event()

        self.create_subscription(
            JointState,
            "/joint_states",
            self._callback,
            10,
        )

    def _callback(
        self,
        msg: JointState,
    ) -> None:

        if self._message is None:
            self._message = msg
            self._received.set()


def validate_joint_state(
    msg: JointState,
) -> dict:

    names = list(msg.name)

    if len(names) != len(set(names)):
        raise ContractValidationError(
            "duplicate joint names detected in /joint_states"
        )

    state_set = set(names)
    command_set = set(COMMAND_JOINTS)
    state_only_set = set(STATE_ONLY_JOINTS)

    missing_command = sorted(
        command_set - state_set
    )

    missing_state_only = sorted(
        state_only_set - state_set
    )

    unexpected = sorted(
        state_set - set(EXPECTED_STATE_JOINTS)
    )

    if missing_command:
        raise ContractValidationError(
            "missing command joints in /joint_states: "
            + ", ".join(missing_command)
        )

    if missing_state_only:
        raise ContractValidationError(
            "missing state-only joints: "
            + ", ".join(missing_state_only)
        )

    if unexpected:
        raise ContractValidationError(
            "unexpected state joints: "
            + ", ".join(unexpected)
        )

    if len(names) != 25:
        raise ContractValidationError(
            f"expected 25 state joints, got {len(names)}"
        )

    if len(msg.position) != len(names):
        raise ContractValidationError(
            "position array length does not match joint names"
        )

    if msg.velocity and len(msg.velocity) != len(names):
        raise ContractValidationError(
            "velocity array length does not match joint names"
        )

    nonfinite_positions = []

    for index, value in enumerate(
        msg.position
    ):
        if not math.isfinite(float(value)):
            nonfinite_positions.append(
                names[index]
            )

    if nonfinite_positions:
        raise ContractValidationError(
            "non-finite positions: "
            + ", ".join(nonfinite_positions)
        )

    nonfinite_velocities = []

    if msg.velocity:
        for index, value in enumerate(
            msg.velocity
        ):
            if not math.isfinite(float(value)):
                nonfinite_velocities.append(
                    names[index]
                )

    if nonfinite_velocities:
        raise ContractValidationError(
            "non-finite velocities: "
            + ", ".join(nonfinite_velocities)
        )

    if command_set & state_only_set:
        raise ContractValidationError(
            "command and state-only joint sets overlap"
        )

    return {
        "state_joint_count": len(names),
        "command_joint_count": len(COMMAND_JOINTS),
        "state_only_joint_count": len(STATE_ONLY_JOINTS),
        "state_only_joints": STATE_ONLY_JOINTS,
        "missing_command_joints": missing_command,
        "missing_state_only_joints": missing_state_only,
        "unexpected_state_joints": unexpected,
    }


def main() -> None:

    rclpy.init()

    node = CommandStateContractValidator()

    deadline_ns = (
        node.get_clock().now().nanoseconds
        + int(5.0e9)
    )

    try:

        while (
            rclpy.ok()
            and not node._received.is_set()
            and node.get_clock().now().nanoseconds
            < deadline_ns
        ):
            rclpy.spin_once(
                node,
                timeout_sec=0.1,
            )

        if node._message is None:
            print(
                "FAIL: no /joint_states message received"
            )
            return

        try:
            result = validate_joint_state(
                node._message
            )

        except ContractValidationError as exc:
            print("FAIL:", exc)
            return

        print()
        print(
            "============================================"
            "================"
        )
        print(
            " 23-COMMAND / 25-STATE CONTRACT"
        )
        print(
            "============================================"
            "================"
        )

        for key, value in result.items():
            print(
                f"{key} = {value}"
            )

        print()
        print(
            "PASS: live command/state contract valid"
        )

    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == "__main__":
    main()
