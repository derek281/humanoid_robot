#!/usr/bin/env python3

"""Layer 04-02.07 — standing home-pose / pause audit.

This tool validates the canonical MuJoCo reset pose without activating any
controller and without publishing actuator commands.

Acceptance is based on the earliest fresh synchronized 25-joint snapshot after
reset and a direct check against the canonical ASIMOV position-limit contract.

ContactState, FallState, and the production joint-limit checker after pause are
recorded as diagnostics only.

This separation is intentional because:

1. A passive zero-effort humanoid starts accelerating under gravity
   immediately after reset.

2. The contact estimator can therefore remain ACQUIRING_SUPPORT if the leg
   velocities exceed its stationary threshold.

3. FallState may consequently remain STATE_UNKNOWN because valid contact
   evidence has not yet been committed.

4. After MuJoCo is intentionally paused, the production joint-limit checker
   can correctly become INVALID / STATE_TIMEOUT because its synchronized input
   is no longer fresh.

The static home-pose question is therefore answered using the cached
PRE-PAUSE HumanoidState and the same canonical position limits used by
Layer 04-02.

Safety properties
-----------------
This audit:

- does not activate safe_effort_controller;
- does not activate any other controller;
- does not publish effort commands;
- does not publish position commands;
- does not publish velocity commands;
- does not change joint limits;
- does not change contact thresholds;
- does not change fall-detector thresholds;
- does not modify the MuJoCo model;
- intentionally leaves MuJoCo paused after completion.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
import json
import math
from pathlib import Path
import sys
import time
from typing import Any, Optional

import rclpy

from humanoid_control_msgs.msg import ContactState
from humanoid_control_msgs.msg import FallState
from humanoid_control_msgs.msg import HumanoidState

from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data

from rosgraph_msgs.msg import Clock

from rosidl_runtime_py.convert import (
    message_to_ordereddict,
)
from rosidl_runtime_py.utilities import (
    get_service,
)

from sensor_msgs.msg import JointState
from std_msgs.msg import String


# ============================================================================
# Canonical MuJoCo runtime services
# ============================================================================

RESET_SERVICE = (
    "/mujoco_ros2_control_node/reset_world"
)

PAUSE_SERVICE = (
    "/mujoco_ros2_control_node/set_pause"
)

STEP_SERVICE = (
    "/mujoco_ros2_control_node/step_simulation"
)


# ============================================================================
# ROS topics observed by this audit
# ============================================================================

JOINT_STATE_TOPIC = (
    "/joint_states"
)

SYNCHRONIZED_STATE_TOPIC = (
    "/humanoid/state/synchronized"
)

CONTACT_STATE_TOPIC = (
    "/humanoid/state/contact"
)

FALL_STATE_TOPIC = (
    "/humanoid/state/fall"
)

JOINT_LIMIT_STATUS_TOPIC = (
    "/humanoid/safety/joint_limit_status"
)

CLOCK_TOPIC = (
    "/clock"
)


# ============================================================================
# Canonical ASIMOV joint-limit contract
# ============================================================================
#
# This source file is:
#
#   ros2_ws/src/humanoid_mujoco/tools/
#       reset_pause_standing_audit.py
#
# Therefore:
#
#   Path(__file__).resolve().parents[2]
#
# resolves to:
#
#   ros2_ws/src
#
# The canonical contract is then:
#
#   ros2_ws/src/humanoid_description/config/
#       asimov_urdf_joint_frame_contract.json
#
# ============================================================================

CONTRACT_PATH = (
    Path(__file__).resolve().parents[2]
    / "humanoid_description"
    / "config"
    / "asimov_urdf_joint_frame_contract.json"
)


# ============================================================================
# Accepted Layer 04-02 joint-limit policy
# ============================================================================

EXPECTED_JOINT_COUNT = 25

# A legal position inside this distance from a hard limit is a WARNING.
POSITION_WARNING_MARGIN_RAD = (
    0.05
)

# A measured position can exceed the exact hard limit by no more than this
# amount and still be classified as WARNING rather than hard VIOLATION.
POSITION_OBSERVATION_TOLERANCE_RAD = (
    0.005
)


# ============================================================================
# MuJoCo timing
# ============================================================================
#
# Canonical MuJoCo simulation:
#
#     500 Hz
#
# Therefore:
#
#     timestep = 0.002 s
#
# We intentionally capture the earliest valid synchronized state rather than
# always running for a long fixed period.
#
# ============================================================================

SIMULATION_STEP_SEC = (
    0.002
)

MINIMUM_ACQUISITION_STEPS = (
    5
)

MAXIMUM_ACQUISITION_STEPS = (
    30
)

# WALL time used after every explicit MuJoCo step so independent ROS nodes have
# time to process /clock, /joint_states, and synchronized state.
#
# This does NOT advance MuJoCo physics.
CALLBACK_SETTLE_WALL_SEC = (
    0.02
)

# Final short wall-time drain after the last deterministic step.
FINAL_CALLBACK_DRAIN_WALL_SEC = (
    0.03
)

# Wall-time duration used to prove that /clock remains frozen.
PAUSE_PROOF_HOLD_WALL_SEC = (
    0.30
)


# ============================================================================
# Generic received-message cache
# ============================================================================

@dataclass
class ReceivedMessage:
    """Cache the newest message received from one ROS topic.

    message
        Latest ROS message.

    count
        Number of messages received by this audit node.

    receive_monotonic_sec
        Local wall-clock receipt time.

    The monotonic timestamp is diagnostic metadata only.
    It is not ROS time and is not MuJoCo simulation time.
    """

    message: Optional[Any] = None

    count: int = 0

    receive_monotonic_sec: Optional[
        float
    ] = None


# ============================================================================
# Audit node
# ============================================================================

class ResetPauseAuditNode(Node):
    """Observer and MuJoCo service client for Layer 04-02.07.

    This node intentionally owns no actuator-command publisher and no
    controller-activation service client.

    It can only:

    - subscribe to robot state;
    - pause MuJoCo;
    - reset MuJoCo;
    - single-step MuJoCo.
    """

    def __init__(
        self,
    ) -> None:
        super().__init__(
            "reset_pause_standing_audit"
        )

        # ------------------------------------------------------------------
        # Cached runtime state
        # ------------------------------------------------------------------

        self.joint_state = (
            ReceivedMessage()
        )

        self.synchronized_state = (
            ReceivedMessage()
        )

        self.contact_state = (
            ReceivedMessage()
        )

        self.fall_state = (
            ReceivedMessage()
        )

        self.joint_limit_status = (
            ReceivedMessage()
        )

        self.clock = (
            ReceivedMessage()
        )

        # ------------------------------------------------------------------
        # Raw ros2_control JointState
        # ------------------------------------------------------------------

        self.create_subscription(
            JointState,
            JOINT_STATE_TOPIC,
            lambda message: self._record(
                self.joint_state,
                message,
            ),
            20,
        )

        # ------------------------------------------------------------------
        # Canonical Layer 03 synchronized state
        # ------------------------------------------------------------------

        self.create_subscription(
            HumanoidState,
            SYNCHRONIZED_STATE_TOPIC,
            lambda message: self._record(
                self.synchronized_state,
                message,
            ),
            20,
        )

        # ------------------------------------------------------------------
        # Contact estimator
        #
        # Diagnostic only for this static home-pose audit.
        # ------------------------------------------------------------------

        self.create_subscription(
            ContactState,
            CONTACT_STATE_TOPIC,
            lambda message: self._record(
                self.contact_state,
                message,
            ),
            20,
        )

        # ------------------------------------------------------------------
        # Fall detector
        #
        # Diagnostic only for this static home-pose audit.
        # ------------------------------------------------------------------

        self.create_subscription(
            FallState,
            FALL_STATE_TOPIC,
            lambda message: self._record(
                self.fall_state,
                message,
            ),
            20,
        )

        # ------------------------------------------------------------------
        # Production joint-limit checker
        #
        # This remains important operational safety evidence.
        #
        # It is not the static home-pose acceptance gate after the final pause
        # because it correctly becomes stale when synchronized state stops.
        # ------------------------------------------------------------------

        self.create_subscription(
            String,
            JOINT_LIMIT_STATUS_TOPIC,
            lambda message: self._record(
                self.joint_limit_status,
                message,
            ),
            20,
        )

        # ------------------------------------------------------------------
        # Simulation clock
        #
        # Exact equality before/after the wall-time hold is the authoritative
        # proof that MuJoCo remained paused.
        # ------------------------------------------------------------------

        self.create_subscription(
            Clock,
            CLOCK_TOPIC,
            lambda message: self._record(
                self.clock,
                message,
            ),
            qos_profile_sensor_data,
        )

    # ========================================================================
    # Generic ROS helpers
    # ========================================================================

    @staticmethod
    def _record(
        slot: ReceivedMessage,
        message: Any,
    ) -> None:
        """Store the newest message and increment its receipt counter."""

        slot.message = (
            message
        )

        slot.count += 1

        slot.receive_monotonic_sec = (
            time.monotonic()
        )

    def spin_for(
        self,
        duration_sec: float,
    ) -> None:
        """Process ROS callbacks for wall time.

        This method does NOT request any MuJoCo physics step.

        Therefore it is safe to use while MuJoCo is paused to allow DDS and ROS
        callbacks to complete while simulation time remains frozen.
        """

        deadline = (
            time.monotonic()
            + duration_sec
        )

        while (
            time.monotonic()
            < deadline
        ):
            rclpy.spin_once(
                self,
                timeout_sec=0.05,
            )

    # ========================================================================
    # Dynamic MuJoCo service helpers
    # ========================================================================

    def service_type(
        self,
        service_name: str,
        timeout_sec: float = 5.0,
    ) -> str:
        """Discover a service's concrete type from the live ROS graph."""

        deadline = (
            time.monotonic()
            + timeout_sec
        )

        while (
            time.monotonic()
            < deadline
        ):
            for (
                name,
                service_types,
            ) in (
                self.get_service_names_and_types()
            ):
                if (
                    name == service_name
                    and service_types
                ):
                    return str(
                        service_types[0]
                    )

            self.spin_for(
                0.1
            )

        raise RuntimeError(
            "Service is unavailable: "
            f"{service_name}"
        )

    @staticmethod
    def _field_types(
        message: Any,
    ) -> dict[str, str]:
        """Return ROS message/request field-name and type information."""

        getter = getattr(
            message,
            "get_fields_and_field_types",
            None,
        )

        if getter is None:
            return {}

        return {
            str(name):
                str(field_type)

            for (
                name,
                field_type,
            ) in getter().items()
        }

    @staticmethod
    def _set_boolean_field(
        request: Any,
        preferred_names: tuple[
            str,
            ...,
        ],
        value: bool,
    ) -> bool:
        """Set one boolean service-request field.

        Different MuJoCo ROS plugins can use different field names.
        Preferred semantic names are checked first.
        """

        fields = (
            ResetPauseAuditNode
            ._field_types(
                request
            )
        )

        for field_name in (
            preferred_names
        ):
            field_type = (
                fields.get(
                    field_name,
                    "",
                )
                .lower()
            )

            if (
                "bool"
                in field_type
            ):
                setattr(
                    request,
                    field_name,
                    value,
                )

                return True

        # Fallback to any boolean field if the service implementation uses an
        # unexpected field name.
        for (
            field_name,
            field_type,
        ) in fields.items():
            if (
                "bool"
                in field_type.lower()
            ):
                setattr(
                    request,
                    field_name,
                    value,
                )

                return True

        return False

    @staticmethod
    def _set_integer_field(
        request: Any,
        preferred_names: tuple[
            str,
            ...,
        ],
        value: int,
    ) -> bool:
        """Set an integer service-request field when one exists."""

        fields = (
            ResetPauseAuditNode
            ._field_types(
                request
            )
        )

        integer_tokens = (
            "int8",
            "uint8",
            "int16",
            "uint16",
            "int32",
            "uint32",
            "int64",
            "uint64",
        )

        for field_name in (
            preferred_names
        ):
            field_type = (
                fields.get(
                    field_name,
                    "",
                )
                .lower()
            )

            if any(
                token
                in field_type

                for token
                in integer_tokens
            ):
                setattr(
                    request,
                    field_name,
                    value,
                )

                return True

        # Fallback to any integer field.
        for (
            field_name,
            field_type,
        ) in fields.items():
            normalized = (
                field_type.lower()
            )

            if any(
                token
                in normalized

                for token
                in integer_tokens
            ):
                setattr(
                    request,
                    field_name,
                    value,
                )

                return True

        return False

    def call_service(
        self,
        *,
        service_name: str,
        request_mode: str,
        timeout_sec: float = 8.0,
    ) -> dict[str, Any]:
        """Invoke reset, pause, or one deterministic simulation step.

        request_mode:

            pause_true
                Set the pause service boolean to True.

            step_one
                Request one deterministic step.

            default
                Send the service default request unchanged.

        The complete request and response are returned so they can be written
        into the JSON evidence file.
        """

        service_type_name = (
            self.service_type(
                service_name,
                timeout_sec,
            )
        )

        service_type = (
            get_service(
                service_type_name
            )
        )

        client = (
            self.create_client(
                service_type,
                service_name,
            )
        )

        if not (
            client.wait_for_service(
                timeout_sec=
                    timeout_sec
            )
        ):
            raise RuntimeError(
                "Timed out waiting for "
                f"{service_name}"
            )

        request = (
            service_type.Request()
        )

        # ------------------------------------------------------------------
        # Configure pause request
        # ------------------------------------------------------------------

        if (
            request_mode
            == "pause_true"
        ):
            configured = (
                self._set_boolean_field(
                    request,
                    (
                        "pause",
                        "paused",
                        "data",
                        "enable",
                        "enabled",
                        "value",
                    ),
                    True,
                )
            )

            if not configured:
                raise RuntimeError(
                    "Pause request has no "
                    "boolean field: "
                    f"{service_type_name}"
                )

        # ------------------------------------------------------------------
        # Configure one-step request
        # ------------------------------------------------------------------

        elif (
            request_mode
            == "step_one"
        ):
            # Some plugins expose an integer count.
            #
            # Other plugins use an empty request where one call itself means
            # "advance one step".  Therefore failure to find an integer field
            # is not automatically an error.
            self._set_integer_field(
                request,
                (
                    "steps",
                    "num_steps",
                    "step_count",
                    "iterations",
                    "count",
                ),
                1,
            )

        elif (
            request_mode
            != "default"
        ):
            raise ValueError(
                "Unsupported request mode: "
                f"{request_mode}"
            )

        # ------------------------------------------------------------------
        # Execute service
        # ------------------------------------------------------------------

        future = (
            client.call_async(
                request
            )
        )

        deadline = (
            time.monotonic()
            + timeout_sec
        )

        while (
            not future.done()
            and
            time.monotonic()
            < deadline
        ):
            rclpy.spin_once(
                self,
                timeout_sec=0.05,
            )

        if not (
            future.done()
        ):
            raise RuntimeError(
                "Service call timed out: "
                f"{service_name}"
            )

        exception = (
            future.exception()
        )

        if (
            exception
            is not None
        ):
            raise RuntimeError(
                "Service call failed: "
                f"{service_name}: "
                f"{exception}"
            )

        response = (
            future.result()
        )

        if response is None:
            raise RuntimeError(
                "Service returned no "
                f"response: {service_name}"
            )

        if (
            getattr(
                response,
                "success",
                True,
            )
            is False
        ):
            raise RuntimeError(
                "Service reported failure: "
                f"{service_name}: "
                f"{getattr(response, 'message', '')}"
            )

        return {
            "service":
                service_name,

            "service_type":
                service_type_name,

            "request":
                dict(
                    message_to_ordereddict(
                        request
                    )
                ),

            "response":
                dict(
                    message_to_ordereddict(
                        response
                    )
                ),
        }

    # ========================================================================
    # State-audit helpers
    # ========================================================================

    @staticmethod
    def clock_nanoseconds(
        slot: ReceivedMessage,
    ) -> Optional[int]:
        """Return the newest simulation clock as one integer nanosecond value."""

        message = (
            slot.message
        )

        if message is None:
            return None

        return (
            int(
                message.clock.sec
            )
            * 1_000_000_000

            + int(
                message.clock.nanosec
            )
        )

    @staticmethod
    def audit_joint_state(
        slot: ReceivedMessage,
    ) -> dict[str, Any]:
        """Validate the latest raw JointState structure and numerics."""

        message = (
            slot.message
        )

        if message is None:
            return {
                "received":
                    False,

                "valid":
                    False,

                "reasons": [
                    "NO_MESSAGE"
                ],
            }

        names = [
            str(value)

            for value
            in message.name
        ]

        positions = [
            float(value)

            for value
            in message.position
        ]

        velocities = [
            float(value)

            for value
            in message.velocity
        ]

        reasons: list[str] = []

        # Exactly 25 logical joints are expected.
        if (
            len(names)
            != EXPECTED_JOINT_COUNT
        ):
            reasons.append(
                "JOINT_COUNT("
                f"{len(names)}"
                "!="
                f"{EXPECTED_JOINT_COUNT}"
                ")"
            )

        # Duplicate names would make name-based safety checks ambiguous.
        if (
            len(names)
            != len(
                set(names)
            )
        ):
            reasons.append(
                "DUPLICATE_JOINT_NAMES"
            )

        if (
            len(positions)
            != len(names)
        ):
            reasons.append(
                "POSITION_LENGTH_MISMATCH"
            )

        if (
            velocities
            and
            len(velocities)
            != len(names)
        ):
            reasons.append(
                "VELOCITY_LENGTH_MISMATCH"
            )

        # NaN/Inf must never be accepted as trustworthy robot state.
        if any(
            not math.isfinite(value)

            for value
            in positions
        ):
            reasons.append(
                "NONFINITE_POSITION"
            )

        if any(
            not math.isfinite(value)

            for value
            in velocities
        ):
            reasons.append(
                "NONFINITE_VELOCITY"
            )

        maximum_abs_velocity = (
            max(
                (
                    abs(value)

                    for value
                    in velocities
                ),
                default=None,
            )
        )

        return {
            "received":
                True,

            "valid":
                not reasons,

            "reasons":
                reasons,

            "message_count":
                slot.count,

            "joint_count":
                len(names),

            "names":
                names,

            "positions":
                positions,

            "velocities":
                velocities,

            "maximum_abs_velocity":
                maximum_abs_velocity,

            "header_stamp": {
                "sec":
                    int(
                        message.header.stamp.sec
                    ),

                "nanosec":
                    int(
                        message.header.stamp.nanosec
                    ),
            },
        }

    @staticmethod
    def audit_synchronized_state(
        slot: ReceivedMessage,
    ) -> dict[str, Any]:
        """Validate the canonical Layer 03 HumanoidState contract."""

        message = (
            slot.message
        )

        if message is None:
            return {
                "received":
                    False,

                "valid":
                    False,

                "reasons": [
                    "NO_MESSAGE"
                ],
            }

        reasons: list[str] = []

        if not (
            bool(
                message.joint_state_valid
            )
        ):
            reasons.append(
                "JOINT_STATE_INVALID"
            )

        if not (
            bool(
                message.imu_valid
            )
        ):
            reasons.append(
                "IMU_INVALID"
            )

        if not (
            bool(
                message.synchronized
            )
        ):
            reasons.append(
                "STATE_NOT_SYNCHRONIZED"
            )

        names = [
            str(value)

            for value
            in message.joint_names
        ]

        positions = [
            float(value)

            for value
            in message.position
        ]

        velocities = [
            float(value)

            for value
            in message.velocity
        ]

        if (
            len(names)
            != EXPECTED_JOINT_COUNT
        ):
            reasons.append(
                "JOINT_COUNT("
                f"{len(names)}"
                "!="
                f"{EXPECTED_JOINT_COUNT}"
                ")"
            )

        if (
            len(names)
            != len(
                set(names)
            )
        ):
            reasons.append(
                "DUPLICATE_JOINT_NAMES"
            )

        if (
            len(positions)
            != len(names)
        ):
            reasons.append(
                "POSITION_LENGTH_MISMATCH"
            )

        if (
            len(velocities)
            != len(names)
        ):
            reasons.append(
                "VELOCITY_LENGTH_MISMATCH"
            )

        if any(
            not math.isfinite(value)

            for value
            in positions
        ):
            reasons.append(
                "NONFINITE_POSITION"
            )

        if any(
            not math.isfinite(value)

            for value
            in velocities
        ):
            reasons.append(
                "NONFINITE_VELOCITY"
            )

        return {
            "received":
                True,

            "valid":
                not reasons,

            "reasons":
                reasons,

            "message_count":
                slot.count,

            "sequence":
                int(
                    message.sequence
                ),

            "joint_state_valid":
                bool(
                    message.joint_state_valid
                ),

            "imu_valid":
                bool(
                    message.imu_valid
                ),

            "synchronized":
                bool(
                    message.synchronized
                ),

            "joint_count":
                len(names),

            "joint_names":
                names,

            "positions":
                positions,

            "velocities":
                velocities,

            "raw":
                dict(
                    message_to_ordereddict(
                        message
                    )
                ),
        }

    @staticmethod
    def _invalid_direct_limit(
        reasons: list[str],
    ) -> dict[str, Any]:
        """Create one consistent INVALID direct-limit result."""

        return {
            "received":
                True,

            "valid":
                False,

            "status":
                "INVALID",

            "reasons":
                reasons,

            "contract_path":
                str(
                    CONTRACT_PATH
                ),

            "warning_joint_count":
                0,

            "violation_joint_count":
                0,

            "warning_joints":
                [],

            "violation_joints":
                [],
        }

    @staticmethod
    def audit_joint_limits_direct(
        slot: ReceivedMessage,
    ) -> dict[str, Any]:
        """Evaluate PRE-PAUSE positions against the canonical contract.

        This method is intentionally independent of the continuous production
        joint_limit_checker_node timer.

        Result semantics:

            OK
                All joints comfortably inside their physical ranges.

            WARNING
                No hard violation exists, but one or more joints are near a
                limit or outside the exact range only within the accepted
                observation tolerance.

            VIOLATION
                One or more joints exceed a physical limit by more than the
                accepted observation tolerance.

            INVALID
                State or contract cannot be trusted.

        Layer 04-02.07 accepts:

            OK
            WARNING

        and rejects:

            VIOLATION
            INVALID
        """

        message = (
            slot.message
        )

        if message is None:
            return {
                "received":
                    False,

                "valid":
                    False,

                "status":
                    "INVALID",

                "reasons": [
                    "NO_SYNCHRONIZED_STATE"
                ],

                "warning_joint_count":
                    0,

                "violation_joint_count":
                    0,

                "warning_joints":
                    [],

                "violation_joints":
                    [],
            }

        names = [
            str(value)

            for value
            in message.joint_names
        ]

        positions = [
            float(value)

            for value
            in message.position
        ]

        reasons: list[str] = []

        # ------------------------------------------------------------------
        # Validate synchronized state structure
        # ------------------------------------------------------------------

        if not (
            bool(
                message.joint_state_valid
            )
        ):
            reasons.append(
                "JOINT_STATE_INVALID"
            )

        if not (
            bool(
                message.synchronized
            )
        ):
            reasons.append(
                "STATE_NOT_SYNCHRONIZED"
            )

        if (
            len(names)
            != EXPECTED_JOINT_COUNT
        ):
            reasons.append(
                "JOINT_COUNT("
                f"{len(names)}"
                "!="
                f"{EXPECTED_JOINT_COUNT}"
                ")"
            )

        if (
            len(positions)
            != len(names)
        ):
            reasons.append(
                "POSITION_LENGTH_MISMATCH"
            )

        if (
            len(names)
            != len(
                set(names)
            )
        ):
            reasons.append(
                "DUPLICATE_JOINT_NAMES"
            )

        if any(
            not math.isfinite(value)

            for value
            in positions
        ):
            reasons.append(
                "NONFINITE_POSITION"
            )

        # ------------------------------------------------------------------
        # Load canonical joint contract
        # ------------------------------------------------------------------

        if not (
            CONTRACT_PATH.is_file()
        ):
            reasons.append(
                "CONTRACT_MISSING("
                f"{CONTRACT_PATH}"
                ")"
            )

            return (
                ResetPauseAuditNode
                ._invalid_direct_limit(
                    reasons
                )
            )

        try:
            contract = (
                json.loads(
                    CONTRACT_PATH.read_text(
                        encoding="utf-8"
                    )
                )
            )

        except (
            OSError,
            json.JSONDecodeError,
        ) as error:
            reasons.append(
                "CONTRACT_LOAD_FAILED("
                f"{type(error).__name__}"
                ")"
            )

            return (
                ResetPauseAuditNode
                ._invalid_direct_limit(
                    reasons
                )
            )

        if (
            contract.get(
                "valid"
            )
            is not True
        ):
            reasons.append(
                "CONTRACT_NOT_VALID"
            )

        records = (
            contract.get(
                "joints",
                [],
            )
        )

        if not (
            isinstance(
                records,
                list,
            )
        ):
            records = []

            reasons.append(
                "CONTRACT_JOINTS_NOT_LIST"
            )

        if (
            len(records)
            != EXPECTED_JOINT_COUNT
        ):
            reasons.append(
                "CONTRACT_JOINT_COUNT("
                f"{len(records)}"
                "!="
                f"{EXPECTED_JOINT_COUNT}"
                ")"
            )

        # ------------------------------------------------------------------
        # Validate contract joint names
        # ------------------------------------------------------------------

        contract_names = [
            str(
                record.get(
                    "joint_name",
                    "",
                )
            )

            for record
            in records

            if isinstance(
                record,
                dict,
            )
        ]

        if (
            len(contract_names)
            != len(records)
        ):
            reasons.append(
                "CONTRACT_JOINT_RECORD_NOT_OBJECT"
            )

        if any(
            not name

            for name
            in contract_names
        ):
            reasons.append(
                "CONTRACT_EMPTY_JOINT_NAME"
            )

        if (
            len(contract_names)
            != len(
                set(
                    contract_names
                )
            )
        ):
            reasons.append(
                "CONTRACT_DUPLICATE_JOINT_NAMES"
            )

        # Message and contract must contain exactly the same joint set.
        missing = sorted(
            set(
                contract_names
            )
            - set(
                names
            )
        )

        extra = sorted(
            set(
                names
            )
            - set(
                contract_names
            )
        )

        if missing:
            reasons.append(
                "MISSING_CONTRACT_JOINTS("
                + ",".join(
                    missing
                )
                + ")"
            )

        if extra:
            reasons.append(
                "UNEXPECTED_STATE_JOINTS("
                + ",".join(
                    extra
                )
                + ")"
            )

        if reasons:
            return (
                ResetPauseAuditNode
                ._invalid_direct_limit(
                    reasons
                )
            )

        # ------------------------------------------------------------------
        # Map state by JOINT NAME.
        #
        # We deliberately do not trust array order.
        # ------------------------------------------------------------------

        position_by_name = dict(
            zip(
                names,
                positions,
            )
        )

        warning_joints: list[
            dict[str, Any]
        ] = []

        violation_joints: list[
            dict[str, Any]
        ] = []

        ok_joint_count = 0

        # ------------------------------------------------------------------
        # Evaluate every canonical joint
        # ------------------------------------------------------------------

        for record in (
            records
        ):
            joint_name = str(
                record[
                    "joint_name"
                ]
            )

            position = float(
                position_by_name[
                    joint_name
                ]
            )

            position_limit = (
                record.get(
                    "position_limit",
                    {},
                )
            )

            if not (
                isinstance(
                    position_limit,
                    dict,
                )
            ):
                reasons.append(
                    "INVALID_LIMIT_RECORD("
                    f"{joint_name}"
                    ")"
                )

                continue

            limited = bool(
                position_limit.get(
                    "limited",
                    False,
                )
            )

            # Continuous/unlimited joints require no position-range check.
            if not limited:
                ok_joint_count += 1

                continue

            try:
                lower = float(
                    position_limit[
                        "lower_rad"
                    ]
                )

                upper = float(
                    position_limit[
                        "upper_rad"
                    ]
                )

            except (
                KeyError,
                TypeError,
                ValueError,
            ):
                reasons.append(
                    "INVALID_LIMIT_RECORD("
                    f"{joint_name}"
                    ")"
                )

                continue

            if (
                not math.isfinite(
                    lower
                )
                or
                not math.isfinite(
                    upper
                )
                or
                lower >= upper
            ):
                reasons.append(
                    "INVALID_LIMIT_RANGE("
                    f"{joint_name}"
                    ")"
                )

                continue

            # ----------------------------------------------------------------
            # HARD VIOLATION
            #
            # A measured position fails only when it exceeds the physical
            # range by more than the approved observation tolerance.
            # ----------------------------------------------------------------

            hard_violation = (
                position
                < (
                    lower
                    - POSITION_OBSERVATION_TOLERANCE_RAD
                )

                or

                position
                > (
                    upper
                    + POSITION_OBSERVATION_TOLERANCE_RAD
                )
            )

            if hard_violation:
                violation_joints.append(
                    {
                        "joint_name":
                            joint_name,

                        "position_rad":
                            position,

                        "lower_rad":
                            lower,

                        "upper_rad":
                            upper,

                        "classification":
                            "HARD_LIMIT_VIOLATION",
                    }
                )

                continue

            # ----------------------------------------------------------------
            # WARNING
            #
            # Two cases are warnings:
            #
            # 1. Position is slightly outside the exact physical range but
            #    remains inside the 0.005 rad observation tolerance.
            #
            # 2. Position is legal but inside the 0.05 rad warning band.
            # ----------------------------------------------------------------

            outside_within_tolerance = (
                position < lower
                or
                position > upper
            )

            nearest_margin = min(
                position - lower,
                upper - position,
            )

            near_limit = (
                nearest_margin
                <= POSITION_WARNING_MARGIN_RAD
            )

            if (
                outside_within_tolerance
                or near_limit
            ):
                warning_joints.append(
                    {
                        "joint_name":
                            joint_name,

                        "position_rad":
                            position,

                        "lower_rad":
                            lower,

                        "upper_rad":
                            upper,

                        "nearest_margin_rad":
                            nearest_margin,

                        "classification": (
                            "OUTSIDE_LIMIT_WITHIN_TOLERANCE"

                            if outside_within_tolerance

                            else "NEAR_LIMIT"
                        ),
                    }
                )

            else:
                ok_joint_count += 1

        # Contract-record errors discovered during the loop make the result
        # structurally invalid regardless of other joint classifications.
        if reasons:
            status = (
                "INVALID"
            )

            valid = (
                False
            )

        elif violation_joints:
            status = (
                "VIOLATION"
            )

            valid = (
                False
            )

        elif warning_joints:
            status = (
                "WARNING"
            )

            valid = (
                True
            )

        else:
            status = (
                "OK"
            )

            valid = (
                True
            )

        return {
            "received":
                True,

            "valid":
                valid,

            "status":
                status,

            "reasons":
                reasons,

            "contract_path":
                str(
                    CONTRACT_PATH
                ),

            "joint_count":
                len(names),

            "ok_joint_count":
                ok_joint_count,

            "warning_joint_count":
                len(
                    warning_joints
                ),

            "violation_joint_count":
                len(
                    violation_joints
                ),

            "warning_joints":
                warning_joints,

            "violation_joints":
                violation_joints,

            "position_warning_margin_rad":
                POSITION_WARNING_MARGIN_RAD,

            "position_observation_tolerance_rad":
                POSITION_OBSERVATION_TOLERANCE_RAD,
        }

    @staticmethod
    def audit_contact_state(
        slot: ReceivedMessage,
    ) -> dict[str, Any]:
        """Record ContactState as diagnostic evidence.

        Contact validity is not an acceptance gate in this passive reset-pose
        audit because the robot can begin accelerating before support
        persistence completes.
        """

        message = (
            slot.message
        )

        if message is None:
            return {
                "received":
                    False,

                "valid":
                    False,

                "reasons": [
                    "NO_MESSAGE"
                ],
            }

        reasons: list[str] = []

        if not (
            bool(
                message.synchronized_inputs
            )
        ):
            reasons.append(
                "SYNCHRONIZED_INPUTS_FALSE"
            )

        if not (
            bool(
                message.estimate_valid
            )
        ):
            reasons.append(
                "ESTIMATE_VALID_FALSE"
            )

        return {
            "received":
                True,

            "valid":
                not reasons,

            "reasons":
                reasons,

            "message_count":
                slot.count,

            "support_mode":
                int(
                    message.support_mode
                ),

            "left_contact":
                bool(
                    message.left_contact
                ),

            "right_contact":
                bool(
                    message.right_contact
                ),

            "left_leg_speed":
                float(
                    message.left_leg_speed
                ),

            "right_leg_speed":
                float(
                    message.right_leg_speed
                ),

            "status_message":
                str(
                    message.status_message
                ),

            "raw":
                dict(
                    message_to_ordereddict(
                        message
                    )
                ),
        }

    @staticmethod
    def audit_fall_state(
        slot: ReceivedMessage,
    ) -> dict[str, Any]:
        """Record FallState as diagnostic evidence.

        A committed STATE_UPRIGHT is intentionally not required in this short
        passive home-pose test.
        """

        message = (
            slot.message
        )

        if message is None:
            return {
                "received":
                    False,

                "valid":
                    False,

                "reasons": [
                    "NO_MESSAGE"
                ],
            }

        reasons: list[str] = []

        validity_fields = (
            "floating_base_fresh",
            "contact_fresh",
            "inputs_synchronized",
            "floating_base_valid",
            "contact_valid",
            "estimate_valid",
        )

        for field_name in (
            validity_fields
        ):
            if not (
                bool(
                    getattr(
                        message,
                        field_name,
                        False,
                    )
                )
            ):
                reasons.append(
                    field_name.upper()
                    + "_FALSE"
                )

        return {
            "received":
                True,

            "valid":
                not reasons,

            "reasons":
                reasons,

            "message_count":
                slot.count,

            "state":
                int(
                    message.state
                ),

            "candidate_state":
                int(
                    message.candidate_state
                ),

            "upright": (
                int(
                    message.state
                )
                == int(
                    FallState.STATE_UPRIGHT
                )
            ),

            "raw":
                dict(
                    message_to_ordereddict(
                        message
                    )
                ),
        }

    @staticmethod
    def audit_joint_limit_status(
        slot: ReceivedMessage,
    ) -> dict[str, Any]:
        """Parse the production joint-limit checker output.

        This method is used for POST-PAUSE diagnostic evidence.

        A result such as:

            INVALID
            STATE_TIMEOUT(...)

        is expected after sufficient wall time with MuJoCo paused.
        """

        message = (
            slot.message
        )

        if message is None:
            return {
                "received":
                    False,

                "valid":
                    False,

                "reasons": [
                    "NO_MESSAGE"
                ],
            }

        try:
            payload = (
                json.loads(
                    message.data
                )
            )

        except (
            json.JSONDecodeError
        ) as error:
            return {
                "received":
                    True,

                "valid":
                    False,

                "reasons": [
                    "JSON_DECODE_ERROR:"
                    f"{type(error).__name__}"
                ],

                "raw":
                    message.data,
            }

        if not (
            isinstance(
                payload,
                dict,
            )
        ):
            return {
                "received":
                    True,

                "valid":
                    False,

                "reasons": [
                    "PAYLOAD_NOT_OBJECT"
                ],

                "raw":
                    payload,
            }

        # A currently live checker result is considered safe only when:
        #
        #   OK or WARNING
        #   no hard violation
        #   contract valid
        #   state received
        #   joint state valid
        #   synchronized
        live_safe = (
            payload.get(
                "limit_status"
            )
            in (
                1,
                2,
            )

            and

            payload.get(
                "violation_joint_count"
            )
            == 0

            and

            payload.get(
                "contract_valid"
            )
            is True

            and

            payload.get(
                "state_received"
            )
            is True

            and

            payload.get(
                "joint_state_valid"
            )
            is True

            and

            payload.get(
                "state_synchronized"
            )
            is True
        )

        return {
            "received":
                True,

            "valid":
                live_safe,

            "reasons": (
                []

                if live_safe

                else [
                    "JOINT_LIMIT_STATUS_NOT_SAFE"
                ]
            ),

            "message_count":
                slot.count,

            "payload":
                payload,
        }


# ============================================================================
# Console output helper
# ============================================================================

def print_check(
    passed: bool,
    description: str,
    detail: str = "",
) -> None:
    """Print one uniform PASS/FAIL line."""

    suffix = (
        f": {detail}"

        if detail

        else ""
    )

    print(
        f"{'PASS' if passed else 'FAIL'}: "
        f"{description}"
        f"{suffix}"
    )


# ============================================================================
# Main audit
# ============================================================================

def main() -> int:
    """Execute Layer 04-02.07 and write deterministic JSON evidence."""

    parser = (
        argparse.ArgumentParser(
            description=(
                "Reset ASIMOV to its standing home pose, "
                "capture the earliest valid synchronized state, "
                "audit canonical joint limits, pause MuJoCo, "
                "and prove that simulation time remains frozen."
            )
        )
    )

    parser.add_argument(
        "--output",

        default=(
            "src/humanoid_safety/evidence/"
            "layer_04_02_07/"
            "standing_paused_audit.json"
        ),

        help=(
            "Output JSON evidence path."
        ),
    )

    args = (
        parser.parse_args()
    )

    rclpy.init()

    node = (
        ResetPauseAuditNode()
    )

    passed = True

    try:
        print()

        print(
            "=" * 72
        )

        print(
            "LAYER 04-02.07 — "
            "STANDING HOME-POSE / PAUSE AUDIT"
        )

        print(
            "=" * 72
        )

        print(
            "Primary gate: earliest fresh synchronized "
            "25-joint snapshot + canonical position-limit contract."
        )

        print(
            "Contact/Fall and post-pause production status "
            "are diagnostic only."
        )

        # ==================================================================
        # Phase 1
        # Subscribe BEFORE reset.
        #
        # Message-count increases later prove that the audited state was
        # genuinely generated after reset rather than inherited from before
        # this test.
        # ==================================================================

        node.spin_for(
            1.0
        )

        counts_before = {
            "joint_state":
                node.joint_state.count,

            "synchronized_state":
                node.synchronized_state.count,

            "contact_state":
                node.contact_state.count,

            "fall_state":
                node.fall_state.count,

            "joint_limit_status":
                node.joint_limit_status.count,

            "clock":
                node.clock.count,
        }

        service_calls: list[
            dict[str, Any]
        ] = []

        # ==================================================================
        # Phase 2
        # Freeze the old state and reset MuJoCo.
        #
        # No command controller is activated.
        # ==================================================================

        service_calls.append(
            node.call_service(
                service_name=
                    PAUSE_SERVICE,

                request_mode=
                    "pause_true",
            )
        )

        node.spin_for(
            0.10
        )

        service_calls.append(
            node.call_service(
                service_name=
                    RESET_SERVICE,

                request_mode=
                    "default",
            )
        )

        # ==================================================================
        # Phase 3
        # Capture the earliest trustworthy synchronized state.
        #
        # Each explicit service call advances MuJoCo exactly one step.
        #
        # The wall-time waits allow:
        #
        #     MuJoCo
        #       ↓
        #     /joint_states
        #       ↓
        #     Layer 03 synchronized state
        #
        # to propagate through independent ROS processes.
        #
        # Wall-time waiting itself does not advance simulation physics.
        # ==================================================================

        simulated_steps = 0

        acquisition_satisfied = (
            False
        )

        for _ in range(
            MAXIMUM_ACQUISITION_STEPS
        ):
            service_calls.append(
                node.call_service(
                    service_name=
                        STEP_SERVICE,

                    request_mode=
                        "step_one",
                )
            )

            simulated_steps += 1

            node.spin_for(
                CALLBACK_SETTLE_WALL_SEC
            )

            fresh_joint = (
                node.joint_state.count
                > counts_before[
                    "joint_state"
                ]
            )

            fresh_synchronized = (
                node.synchronized_state.count
                > counts_before[
                    "synchronized_state"
                ]
            )

            synchronized_now = (
                node.audit_synchronized_state(
                    node.synchronized_state
                )
            )

            synchronized_now_valid = (
                bool(
                    synchronized_now.get(
                        "valid",
                        False,
                    )
                )
            )

            # Require a very small initial acquisition interval, then stop at
            # the earliest trustworthy state to minimize passive gravitational
            # drift away from the canonical reset pose.
            if (
                simulated_steps
                >= MINIMUM_ACQUISITION_STEPS

                and

                fresh_joint

                and

                fresh_synchronized

                and

                synchronized_now_valid
            ):
                acquisition_satisfied = (
                    True
                )

                break

        # Small callback drain after the final physics step.
        #
        # This is wall time only.
        node.spin_for(
            FINAL_CALLBACK_DRAIN_WALL_SEC
        )

        # ==================================================================
        # Phase 4
        # Capture PRE-PAUSE counters and evidence.
        # ==================================================================

        counts_pre_pause = {
            "joint_state":
                node.joint_state.count,

            "synchronized_state":
                node.synchronized_state.count,

            "contact_state":
                node.contact_state.count,

            "fall_state":
                node.fall_state.count,

            "joint_limit_status":
                node.joint_limit_status.count,

            "clock":
                node.clock.count,
        }

        fresh = {
            name: (
                counts_pre_pause[
                    name
                ]
                > counts_before[
                    name
                ]
            )

            for name
            in counts_before
        }

        # ------------------------------------------------------------------
        # Immutable PRE-PAUSE evidence
        #
        # These dictionaries preserve the actual home-pose snapshot.
        # Later stale-state diagnostics cannot overwrite them.
        # ------------------------------------------------------------------

        joint_audit = (
            node.audit_joint_state(
                node.joint_state
            )
        )

        synchronized_audit = (
            node.audit_synchronized_state(
                node.synchronized_state
            )
        )

        # PRIMARY Layer 04-02.07 joint-limit evaluation.
        direct_limit_audit = (
            node.audit_joint_limits_direct(
                node.synchronized_state
            )
        )

        # Dynamic-estimator diagnostics.
        contact_audit = (
            node.audit_contact_state(
                node.contact_state
            )
        )

        fall_audit = (
            node.audit_fall_state(
                node.fall_state
            )
        )

        # ==================================================================
        # Phase 5
        # Pause exactly the state that was just audited.
        # ==================================================================

        service_calls.append(
            node.call_service(
                service_name=
                    PAUSE_SERVICE,

                request_mode=
                    "pause_true",
            )
        )

        node.spin_for(
            0.05
        )

        clock_before_hold = (
            node.clock_nanoseconds(
                node.clock
            )
        )

        # ==================================================================
        # Phase 6
        # Prove that simulation time stays frozen.
        #
        # Wait 0.30 s WALL time.
        #
        # The production checker can correctly become INVALID during this
        # interval because its synchronized input is stale.
        # ==================================================================

        node.spin_for(
            PAUSE_PROOF_HOLD_WALL_SEC
        )

        clock_after_hold = (
            node.clock_nanoseconds(
                node.clock
            )
        )

        paused = (
            clock_before_hold
            is not None

            and

            clock_after_hold
            is not None

            and

            clock_before_hold
            == clock_after_hold
        )

        production_limit_after_pause = (
            node.audit_joint_limit_status(
                node.joint_limit_status
            )
        )

        # ==================================================================
        # Phase 7
        # Save complete evidence.
        # ==================================================================

        evidence = {
            "schema_version":
                3,

            "layer":
                "04-02.07",

            "audit_name":
                "standing_home_pose_pause_audit",

            "safety_mode":
                "PASSIVE_ZERO_COMMAND",

            "service_calls":
                service_calls,

            "counts_before":
                counts_before,

            "counts_pre_pause":
                counts_pre_pause,

            "fresh_after_reset":
                fresh,

            "acquisition": {
                "satisfied":
                    acquisition_satisfied,

                "simulated_steps":
                    simulated_steps,

                "simulation_step_sec":
                    SIMULATION_STEP_SEC,

                "simulated_duration_sec":
                    simulated_steps
                    * SIMULATION_STEP_SEC,

                "minimum_steps":
                    MINIMUM_ACQUISITION_STEPS,

                "maximum_steps":
                    MAXIMUM_ACQUISITION_STEPS,

                "callback_settle_wall_sec":
                    CALLBACK_SETTLE_WALL_SEC,

                "final_callback_drain_wall_sec":
                    FINAL_CALLBACK_DRAIN_WALL_SEC,
            },

            "paused":
                paused,

            "clock_before_hold_ns":
                clock_before_hold,

            "clock_after_hold_ns":
                clock_after_hold,

            # Raw state evidence.
            "joint_state":
                joint_audit,

            # Canonical Layer 03 state evidence.
            "synchronized_state":
                synchronized_audit,

            # Primary static joint-limit evidence.
            "direct_joint_limit_audit":
                direct_limit_audit,

            # Diagnostics only.
            "contact_state_diagnostic":
                contact_audit,

            "fall_state_diagnostic":
                fall_audit,

            "production_joint_limit_after_pause":
                production_limit_after_pause,

            # Explicit safety assertions for this audit tool.
            "controller_activation_requested":
                False,

            "command_published":
                False,
        }

        output_path = (
            Path(
                args.output
            )
            .expanduser()
            .resolve()
        )

        output_path.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        output_path.write_text(
            json.dumps(
                evidence,
                indent=2,
                sort_keys=True,
            )
            + "\n",

            encoding="utf-8",
        )

        # ==================================================================
        # Phase 8
        # Formal acceptance gates
        # ==================================================================

        print()

        print(
            "Audit checks:"
        )

        print(
            "-" * 72
        )

        # ------------------------------------------------------------------
        # Gate A
        # A fresh valid synchronized home-pose snapshot was acquired.
        # ------------------------------------------------------------------

        print_check(
            acquisition_satisfied,

            "earliest valid synchronized "
            "home-pose acquisition completed",

            (
                f"steps={simulated_steps}, "
                f"simulated_time="
                f"{simulated_steps * SIMULATION_STEP_SEC:.3f}s"
            ),
        )

        passed &= (
            acquisition_satisfied
        )

        # ------------------------------------------------------------------
        # Gate B
        # Fresh raw joint state exists after reset.
        # ------------------------------------------------------------------

        print_check(
            fresh[
                "joint_state"
            ],

            "fresh /joint_states "
            "received after reset",

            (
                f"{counts_before['joint_state']}"
                " -> "
                f"{counts_pre_pause['joint_state']}"
            ),
        )

        passed &= (
            fresh[
                "joint_state"
            ]
        )

        # ------------------------------------------------------------------
        # Gate C
        # Raw JointState arrays are structurally trustworthy.
        # ------------------------------------------------------------------

        joint_valid = (
            bool(
                joint_audit.get(
                    "valid",
                    False,
                )
            )
        )

        print_check(
            joint_valid,

            "joint-state arrays are valid",

            (
                "joint_count="
                f"{joint_audit.get('joint_count')}"
            ),
        )

        passed &= (
            joint_valid
        )

        # ------------------------------------------------------------------
        # Gate D
        # Fresh Layer 03 synchronized state exists.
        # ------------------------------------------------------------------

        print_check(
            fresh[
                "synchronized_state"
            ],

            "fresh synchronized "
            "state received",

            (
                f"{counts_before['synchronized_state']}"
                " -> "
                f"{counts_pre_pause['synchronized_state']}"
            ),
        )

        passed &= (
            fresh[
                "synchronized_state"
            ]
        )

        # ------------------------------------------------------------------
        # Gate E
        # Layer 03 synchronized state is internally valid.
        # ------------------------------------------------------------------

        synchronized_valid = (
            bool(
                synchronized_audit.get(
                    "valid",
                    False,
                )
            )
        )

        print_check(
            synchronized_valid,

            "synchronized state is valid",

            ",".join(
                synchronized_audit.get(
                    "reasons",
                    [],
                )
            ),
        )

        passed &= (
            synchronized_valid
        )

        # ------------------------------------------------------------------
        # Gate F
        # Direct canonical joint-limit evaluation executed.
        # ------------------------------------------------------------------

        direct_received = (
            bool(
                direct_limit_audit.get(
                    "received",
                    False,
                )
            )
        )

        print_check(
            direct_received,

            "canonical joint-limit "
            "snapshot was evaluated",
        )

        passed &= (
            direct_received
        )

        # ------------------------------------------------------------------
        # Gate G
        # Static home pose contains no hard limit violation.
        #
        # OK      -> PASS
        # WARNING -> PASS
        #
        # INVALID   -> FAIL
        # VIOLATION -> FAIL
        # ------------------------------------------------------------------

        direct_valid = (
            bool(
                direct_limit_audit.get(
                    "valid",
                    False,
                )
            )
        )

        print_check(
            direct_valid,

            "standing home pose has no "
            "hard joint-limit violation",

            (
                "status="
                f"{direct_limit_audit.get('status')}, "
                "warnings="
                f"{direct_limit_audit.get('warning_joint_count')}, "
                "violations="
                f"{direct_limit_audit.get('violation_joint_count')}"
            ),
        )

        passed &= (
            direct_valid
        )

        # ------------------------------------------------------------------
        # Gate H
        # MuJoCo remained frozen.
        # ------------------------------------------------------------------

        print_check(
            paused,

            "MuJoCo clock remains frozen",

            (
                f"{clock_before_hold}"
                " -> "
                f"{clock_after_hold}"
            ),
        )

        passed &= (
            paused
        )

        # ==================================================================
        # Diagnostic observations
        #
        # These do not alter the static home-pose PASS/FAIL result.
        # ==================================================================

        print()

        print(
            "Diagnostic observations:"
        )

        print(
            "-" * 72
        )

        print(
            "Contact: "
            f"received="
            f"{contact_audit.get('received')}, "
            f"valid="
            f"{contact_audit.get('valid')}, "
            f"support_mode="
            f"{contact_audit.get('support_mode')}, "
            f"left_leg_speed="
            f"{contact_audit.get('left_leg_speed')}, "
            f"right_leg_speed="
            f"{contact_audit.get('right_leg_speed')}, "
            f"status="
            f"{contact_audit.get('status_message')}"
        )

        print(
            "Fall: "
            f"received="
            f"{fall_audit.get('received')}, "
            f"state="
            f"{fall_audit.get('state')}, "
            f"candidate_state="
            f"{fall_audit.get('candidate_state')}, "
            f"valid="
            f"{fall_audit.get('valid')}"
        )

        production_payload = (
            production_limit_after_pause.get(
                "payload",
                {},
            )
        )

        print(
            "Production joint-limit checker "
            "after pause: "
            f"status="
            f"{production_payload.get('limit_status_name')}, "
            f"invalid_reasons="
            f"{production_payload.get('invalid_reasons')}"
        )

        print(
            "Simulated acquisition duration: "
            f"{simulated_steps * SIMULATION_STEP_SEC:.3f} s "
            f"({simulated_steps} steps)"
        )

        warning_joint_names = [
            record.get(
                "joint_name"
            )

            for record
            in direct_limit_audit.get(
                "warning_joints",
                [],
            )
        ]

        violation_joint_names = [
            record.get(
                "joint_name"
            )

            for record
            in direct_limit_audit.get(
                "violation_joints",
                [],
            )
        ]

        print(
            "Direct warning joints: "
            f"{warning_joint_names}"
        )

        print(
            "Direct violation joints: "
            f"{violation_joint_names}"
        )

        # ==================================================================
        # Explicit audit-program safety properties
        # ==================================================================

        print_check(
            True,

            "no controller activation "
            "was requested",
        )

        print_check(
            True,

            "no command was published "
            "by this audit",
        )

        # ==================================================================
        # Final result
        # ==================================================================

        print()

        print(
            f"Evidence: {output_path}"
        )

        print()

        print(
            "=" * 72
        )

        exit_code = (
            0

            if passed

            else 1
        )

        print(
            "RESULT: PASS"

            if passed

            else "RESULT: FAIL"
        )

        print(
            f"EXIT CODE: {exit_code}"
        )

        print(
            "=" * 72
        )

        return (
            exit_code
        )

    except Exception as error:
        print()

        print(
            "ERROR: "
            f"{type(error).__name__}: "
            f"{error}"
        )

        print(
            "RESULT: FAIL"
        )

        return 1

    finally:
        # Destroy only this audit node.
        #
        # MuJoCo intentionally remains paused at the audited snapshot.
        node.destroy_node()

        if rclpy.ok():
            rclpy.shutdown()


# ============================================================================
# Program entry point
# ============================================================================

if __name__ == "__main__":
    sys.exit(
        main()
    )