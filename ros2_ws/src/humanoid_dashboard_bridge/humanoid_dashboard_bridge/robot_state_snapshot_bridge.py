"""Read-only robot-state snapshot bridge for the dashboard Overview.

Inputs:
  /humanoid/state/contact
  /humanoid/state/fall
  /humanoid/state/floating_base

Output:
  /tmp/humanoid_dashboard/robot_state.json

Observation only:
- no trajectory commands
- no controller activation
- no actuator power authority
- no E-stop authority
- no safety-gate authorization
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import time

import rclpy
from rclpy.executors import ExternalShutdownException


def _safe_rclpy_spin(*args, **kwargs):
    """
    Spin until normal ROS shutdown.

    Ctrl+C may invalidate the rclpy context before spin()
    returns.  That is a normal shutdown condition and must
    not be printed as a traceback.
    """
    try:
        return rclpy.spin(
            *args,
            **kwargs,
        )

    except (
        KeyboardInterrupt,
        ExternalShutdownException,
    ):
        return None

from rclpy.node import Node
from rclpy.qos import (
    DurabilityPolicy,
    HistoryPolicy,
    QoSProfile,
    ReliabilityPolicy,
)

from humanoid_control_msgs.msg import (
    ContactState,
    FallState,
    FloatingBaseState,
)


CONTACT_TOPIC = "/humanoid/state/contact"
FALL_TOPIC = "/humanoid/state/fall"
FLOATING_BASE_TOPIC = "/humanoid/state/floating_base"

OUTPUT_DIR = Path(
    "/tmp/humanoid_dashboard"
)

SNAPSHOT_PATH = (
    OUTPUT_DIR
    /
    "robot_state.json"
)


def atomic_write(
    path: Path,
    payload: bytes,
) -> None:

    temporary = path.with_suffix(
        path.suffix + ".tmp"
    )

    with open(
        temporary,
        "wb",
    ) as handle:
        handle.write(payload)

    os.replace(
        temporary,
        path,
    )


def support_mode_name(
    left_contact: bool,
    right_contact: bool,
) -> str:

    if left_contact and right_contact:
        return "DOUBLE"

    if left_contact:
        return "LEFT"

    if right_contact:
        return "RIGHT"

    return "NONE"


def fall_state_name(
    state: int,
) -> str:

    mapping = {
        int(
            getattr(
                FallState,
                "STATE_UNKNOWN",
                0,
            )
        ):
            "UNKNOWN",

        int(
            getattr(
                FallState,
                "STATE_UPRIGHT",
                1,
            )
        ):
            "UPRIGHT",

        int(
            getattr(
                FallState,
                "STATE_TILTING",
                2,
            )
        ):
            "TILTING",

        int(
            getattr(
                FallState,
                "STATE_FALLING",
                3,
            )
        ):
            "FALLING",

        int(
            getattr(
                FallState,
                "STATE_FALLEN",
                4,
            )
        ):
            "FALLEN",

        int(
            getattr(
                FallState,
                "STATE_RECOVERING",
                5,
            )
        ):
            "RECOVERING",
    }

    return mapping.get(
        int(state),
        f"STATE_{int(state)}",
    )


class RobotStateSnapshotBridge(Node):

    SNAPSHOT_RATE_HZ = 10.0
    FRESH_SEC = 1.0

    def __init__(self) -> None:

        super().__init__(
            "dashboard_robot_state_snapshot_bridge"
        )

        OUTPUT_DIR.mkdir(
            parents=True,
            exist_ok=True,
        )

        self._contact = None
        self._fall = None
        self._floating = None

        self._contact_received_mono = None
        self._fall_received_mono = None
        self._floating_received_mono = None

        qos = QoSProfile(
            history=HistoryPolicy.KEEP_LAST,
            depth=10,
            reliability=ReliabilityPolicy.BEST_EFFORT,
            durability=DurabilityPolicy.VOLATILE,
        )

        self.create_subscription(
            ContactState,
            CONTACT_TOPIC,
            self._contact_callback,
            qos,
        )

        self.create_subscription(
            FallState,
            FALL_TOPIC,
            self._fall_callback,
            qos,
        )

        self.create_subscription(
            FloatingBaseState,
            FLOATING_BASE_TOPIC,
            self._floating_callback,
            qos,
        )

        self.create_timer(
            1.0 / self.SNAPSHOT_RATE_HZ,
            self._write_snapshot,
        )

        self.get_logger().info(
            "Robot-state dashboard snapshot bridge started"
        )

        self.get_logger().info(
            f"contact={CONTACT_TOPIC}"
        )

        self.get_logger().info(
            f"fall={FALL_TOPIC}"
        )

        self.get_logger().info(
            f"floating_base={FLOATING_BASE_TOPIC}"
        )

        self.get_logger().info(
            f"snapshot={SNAPSHOT_PATH}"
        )

        self.get_logger().info(
            "observation_only=true; "
            "motor_authority=false; "
            "trajectory_gate_authority=false"
        )

    def _contact_callback(
        self,
        msg: ContactState,
    ) -> None:

        self._contact = msg
        self._contact_received_mono = time.monotonic()

    def _fall_callback(
        self,
        msg: FallState,
    ) -> None:

        self._fall = msg
        self._fall_received_mono = time.monotonic()

    def _floating_callback(
        self,
        msg: FloatingBaseState,
    ) -> None:

        self._floating = msg
        self._floating_received_mono = time.monotonic()

    @staticmethod
    def _age(
        now_mono: float,
        received_mono,
    ):

        if received_mono is None:
            return None

        return max(
            0.0,
            now_mono - received_mono,
        )

    def _write_snapshot(self) -> None:

        now_mono = time.monotonic()

        contact_age = self._age(
            now_mono,
            self._contact_received_mono,
        )

        fall_age = self._age(
            now_mono,
            self._fall_received_mono,
        )

        floating_age = self._age(
            now_mono,
            self._floating_received_mono,
        )

        contact_fresh = (
            contact_age is not None
            and
            contact_age < self.FRESH_SEC
        )

        fall_fresh = (
            fall_age is not None
            and
            fall_age < self.FRESH_SEC
        )

        floating_fresh = (
            floating_age is not None
            and
            floating_age < self.FRESH_SEC
        )

        contact = self._contact
        fall = self._fall
        floating = self._floating

        if contact is not None:

            left_contact = bool(
                contact.left_contact
            )

            right_contact = bool(
                contact.right_contact
            )

            contact_payload = {
                "received":
                    True,

                "fresh":
                    contact_fresh,

                "age_sec":
                    contact_age,

                "support_mode_raw":
                    int(
                        contact.support_mode
                    ),

                "support_mode_name":
                    support_mode_name(
                        left_contact,
                        right_contact,
                    ),

                "left_contact":
                    left_contact,

                "right_contact":
                    right_contact,

                "left_contact_confidence":
                    float(
                        contact.left_contact_confidence
                    ),

                "right_contact_confidence":
                    float(
                        contact.right_contact_confidence
                    ),

                "synchronized_inputs":
                    bool(
                        contact.synchronized_inputs
                    ),

                "estimate_valid":
                    bool(
                        contact.estimate_valid
                    ),

                "status_message":
                    str(
                        contact.status_message
                    ),
            }

        else:

            contact_payload = {
                "received":
                    False,

                "fresh":
                    False,

                "age_sec":
                    None,

                "support_mode_raw":
                    None,

                "support_mode_name":
                    "UNKNOWN",

                "left_contact":
                    None,

                "right_contact":
                    None,

                "left_contact_confidence":
                    None,

                "right_contact_confidence":
                    None,

                "synchronized_inputs":
                    False,

                "estimate_valid":
                    False,

                "status_message":
                    "CONTACT_NOT_RECEIVED",
            }

        if fall is not None:

            fall_payload = {
                "received":
                    True,

                "fresh":
                    fall_fresh,

                "age_sec":
                    fall_age,

                "state_raw":
                    int(
                        fall.state
                    ),

                "state_name":
                    fall_state_name(
                        int(
                            fall.state
                        )
                    ),

                "left_contact":
                    bool(
                        fall.left_contact
                    ),

                "right_contact":
                    bool(
                        fall.right_contact
                    ),

                "floating_base_fresh":
                    bool(
                        fall.floating_base_fresh
                    ),

                "contact_fresh":
                    bool(
                        fall.contact_fresh
                    ),

                "inputs_synchronized":
                    bool(
                        fall.inputs_synchronized
                    ),

                "floating_base_valid":
                    bool(
                        fall.floating_base_valid
                    ),

                "contact_valid":
                    bool(
                        fall.contact_valid
                    ),

                "estimate_valid":
                    bool(
                        fall.estimate_valid
                    ),

                "status_message":
                    str(
                        fall.status_message
                    ),
            }

        else:

            fall_payload = {
                "received":
                    False,

                "fresh":
                    False,

                "age_sec":
                    None,

                "state_raw":
                    None,

                "state_name":
                    "UNKNOWN",

                "left_contact":
                    None,

                "right_contact":
                    None,

                "floating_base_fresh":
                    False,

                "contact_fresh":
                    False,

                "inputs_synchronized":
                    False,

                "floating_base_valid":
                    False,

                "contact_valid":
                    False,

                "estimate_valid":
                    False,

                "status_message":
                    "FALL_STATE_NOT_RECEIVED",
            }

        if floating is not None:

            floating_payload = {
                "received":
                    True,

                "fresh":
                    floating_fresh,

                "age_sec":
                    floating_age,

                "contact_state_present":
                    bool(
                        floating.contact_state_present
                    ),

                "support_mode_raw":
                    int(
                        floating.support_mode
                    ),

                "orientation_valid":
                    bool(
                        floating.orientation_valid
                    ),

                "linear_velocity_valid":
                    bool(
                        floating.linear_velocity_valid
                    ),

                "position_valid":
                    bool(
                        floating.position_valid
                    ),

                "height_valid":
                    bool(
                        floating.height_valid
                    ),

                "support_valid":
                    bool(
                        floating.support_valid
                    ),

                "timing_valid":
                    bool(
                        floating.timing_valid
                    ),

                "complete_state_valid":
                    bool(
                        floating.complete_state_valid
                    ),

                "status_reason":
                    str(
                        floating.status_reason
                    ),
            }

        else:

            floating_payload = {
                "received":
                    False,

                "fresh":
                    False,

                "age_sec":
                    None,

                "contact_state_present":
                    False,

                "support_mode_raw":
                    None,

                "orientation_valid":
                    False,

                "linear_velocity_valid":
                    False,

                "position_valid":
                    False,

                "height_valid":
                    False,

                "support_valid":
                    False,

                "timing_valid":
                    False,

                "complete_state_valid":
                    False,

                "status_reason":
                    "FLOATING_BASE_NOT_RECEIVED",
            }

        state_estimate_valid = (
            contact_fresh
            and
            fall_fresh
            and
            floating_fresh
            and
            bool(
                contact_payload[
                    "estimate_valid"
                ]
            )
            and
            bool(
                fall_payload[
                    "estimate_valid"
                ]
            )
            and
            bool(
                floating_payload[
                    "complete_state_valid"
                ]
            )
        )

        online = (
            contact_fresh
            and
            fall_fresh
        )

        snapshot = {
            "schema_version":
                "humanoid.dashboard.robot-state.v1",

            "timestamp_unix":
                time.time(),

            "online":
                online,

            "observation_only":
                True,

            "control_authority":
                False,

            "trajectory_gate_authority":
                False,

            "contact":
                contact_payload,

            "fall":
                fall_payload,

            "floating_base":
                floating_payload,

            "state_estimate_valid":
                state_estimate_valid,
        }

        atomic_write(
            SNAPSHOT_PATH,
            json.dumps(
                snapshot,
                separators=(
                    ",",
                    ":",
                ),
            ).encode(
                "utf-8"
            ),
        )


def main(
    args=None,
) -> None:

    rclpy.init(
        args=args
    )

    node = RobotStateSnapshotBridge()

    try:

        _safe_rclpy_spin(
            node
        )

    except KeyboardInterrupt:

        pass

    finally:

        node.destroy_node()

        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
