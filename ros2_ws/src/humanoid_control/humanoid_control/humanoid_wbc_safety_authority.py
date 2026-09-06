"""Fail-closed developed-safety authority for Humanoid WBC position control.

Layer 05-05.12.

The existing humanoid_safety command_safety_gate_node remains the
historical impedance/effort command gate.  Its aggregate
authorization_preconditions_met intentionally includes effort-limit
and candidate-command requirements.

WBC joint-position transport does NOT use that legacy command
authorization result.

For WBC position mode, motion permission is derived from the developed
safety status using exactly these state gates:

    synchronized_state
    power_state
    joint_limit_status
    thermal_status
    estop_status

effort_limit_status is not a required WBC position-mode gate.

E-stop CLEAR is additionally checked independently from the developed
E-stop supervisory status topic.

Missing, stale, malformed, or incomplete safety data always fails closed.
This class never resets safety, activates controllers, or publishes
actuator commands.
"""

from __future__ import annotations

from dataclasses import dataclass
import json
import math
from typing import Any, Optional


POSITION_REQUIRED_STATE_GATES = (
    "synchronized_state",
    "power_state",
    "joint_limit_status",
    "thermal_status",
    "estop_status",
)


@dataclass(frozen=True)
class SafetyAuthorityDecision:
    layer04_motion_permitted: bool
    estop_clear: bool

    command_gate_fresh: bool
    estop_status_fresh: bool

    command_gate_valid: bool
    estop_status_valid: bool

    reason: str


class HumanoidWbcSafetyAuthority:
    """Interpret developed humanoid_safety outputs for WBC position mode."""

    def __init__(
        self,
        *,
        command_gate_timeout_sec: float,
        estop_status_timeout_sec: float,
    ) -> None:

        self._command_gate_timeout_sec = self._validate_timeout(
            command_gate_timeout_sec,
            "command_gate_timeout_sec",
        )

        self._estop_status_timeout_sec = self._validate_timeout(
            estop_status_timeout_sec,
            "estop_status_timeout_sec",
        )

        self._command_gate_payload: Optional[dict[str, Any]] = None
        self._command_gate_receive_time_sec: Optional[float] = None
        self._command_gate_parse_valid = False

        self._estop_payload: Optional[dict[str, Any]] = None
        self._estop_receive_time_sec: Optional[float] = None
        self._estop_parse_valid = False


    @staticmethod
    def _validate_timeout(
        value: float,
        name: str,
    ) -> float:

        result = float(value)

        if (
            not math.isfinite(result)
            or result <= 0.0
        ):
            raise ValueError(
                f"{name} must be finite and > 0"
            )

        return result


    @staticmethod
    def _validate_time(
        value: float,
    ) -> float:

        result = float(value)

        if not math.isfinite(result):
            raise ValueError(
                "receive/evaluation time must be finite"
            )

        return result


    @staticmethod
    def _decode_json_object(
        json_text: str,
    ) -> dict[str, Any]:

        payload = json.loads(
            str(json_text)
        )

        if not isinstance(
            payload,
            dict,
        ):
            raise ValueError(
                "safety JSON payload must be an object"
            )

        return payload


    def update_command_gate_status(
        self,
        *,
        json_text: str,
        receive_time_sec: float,
    ) -> None:

        receive_time = self._validate_time(
            receive_time_sec
        )

        self._command_gate_receive_time_sec = receive_time

        try:

            self._command_gate_payload = (
                self._decode_json_object(
                    json_text
                )
            )

            self._command_gate_parse_valid = True

        except Exception:

            self._command_gate_payload = None
            self._command_gate_parse_valid = False


    def update_estop_status(
        self,
        *,
        json_text: str,
        receive_time_sec: float,
    ) -> None:

        receive_time = self._validate_time(
            receive_time_sec
        )

        self._estop_receive_time_sec = receive_time

        try:

            self._estop_payload = (
                self._decode_json_object(
                    json_text
                )
            )

            self._estop_parse_valid = True

        except Exception:

            self._estop_payload = None
            self._estop_parse_valid = False


    @staticmethod
    def _is_fresh(
        *,
        receive_time_sec: Optional[float],
        now_sec: float,
        timeout_sec: float,
    ) -> bool:

        if receive_time_sec is None:
            return False

        age = (
            now_sec
            - receive_time_sec
        )

        return (
            math.isfinite(age)
            and age >= 0.0
            and age <= timeout_sec
        )


    @staticmethod
    def _position_state_gates_valid(
        payload: dict[str, Any],
    ) -> tuple[bool, bool]:

        #
        # The legacy aggregate field
        #
        #   authorization_preconditions_met
        #
        # is deliberately NOT used here because the legacy impedance
        # command gate includes effort_limit_status in that aggregate.
        #

        fault_latched = payload.get(
            "fault_latched"
        )

        if not isinstance(
            fault_latched,
            bool,
        ):
            return False, False


        results = payload.get(
            "state_gate_results"
        )

        if not isinstance(
            results,
            dict,
        ):
            return False, False


        #
        # Structural validity requires every position-control safety
        # gate to exist and contain a boolean "passed" field.
        #
        for name in POSITION_REQUIRED_STATE_GATES:

            gate = results.get(
                name
            )

            if not isinstance(
                gate,
                dict,
            ):
                return False, False

            if not isinstance(
                gate.get("passed"),
                bool,
            ):
                return False, False


        #
        # Structurally valid, but safety may still deny motion.
        #
        permitted = (
            fault_latched is False
            and all(
                results[name]["passed"] is True
                for name in POSITION_REQUIRED_STATE_GATES
            )
        )

        return True, permitted


    @staticmethod
    def _estop_valid_and_clear(
        payload: dict[str, Any],
    ) -> tuple[bool, bool]:

        passes_gate = payload.get(
            "passes_estop_gate"
        )

        status_name = payload.get(
            "estop_status_name"
        )

        if not isinstance(
            passes_gate,
            bool,
        ):
            return False, False

        if not isinstance(
            status_name,
            str,
        ):
            return False, False


        clear = (
            passes_gate is True
            and status_name == "CLEAR"
        )

        return True, clear


    def evaluate(
        self,
        *,
        now_sec: float,
    ) -> SafetyAuthorityDecision:

        now = self._validate_time(
            now_sec
        )


        # --------------------------------------------------------
        # Developed command-gate status freshness/structure.
        # --------------------------------------------------------

        if self._command_gate_receive_time_sec is None:

            return SafetyAuthorityDecision(
                layer04_motion_permitted=False,
                estop_clear=False,
                command_gate_fresh=False,
                estop_status_fresh=False,
                command_gate_valid=False,
                estop_status_valid=False,
                reason="NO_COMMAND_GATE_STATUS",
            )


        command_fresh = self._is_fresh(
            receive_time_sec=(
                self._command_gate_receive_time_sec
            ),
            now_sec=now,
            timeout_sec=(
                self._command_gate_timeout_sec
            ),
        )

        if not command_fresh:

            return SafetyAuthorityDecision(
                layer04_motion_permitted=False,
                estop_clear=False,
                command_gate_fresh=False,
                estop_status_fresh=False,
                command_gate_valid=False,
                estop_status_valid=False,
                reason="COMMAND_GATE_STATUS_STALE",
            )


        if (
            not self._command_gate_parse_valid
            or self._command_gate_payload is None
        ):

            return SafetyAuthorityDecision(
                layer04_motion_permitted=False,
                estop_clear=False,
                command_gate_fresh=True,
                estop_status_fresh=False,
                command_gate_valid=False,
                estop_status_valid=False,
                reason="COMMAND_GATE_STATUS_INVALID",
            )


        (
            command_valid,
            layer04_motion_permitted,
        ) = self._position_state_gates_valid(
            self._command_gate_payload
        )

        if not command_valid:

            return SafetyAuthorityDecision(
                layer04_motion_permitted=False,
                estop_clear=False,
                command_gate_fresh=True,
                estop_status_fresh=False,
                command_gate_valid=False,
                estop_status_valid=False,
                reason="COMMAND_GATE_STATUS_INVALID",
            )


        if not layer04_motion_permitted:

            return SafetyAuthorityDecision(
                layer04_motion_permitted=False,
                estop_clear=False,
                command_gate_fresh=True,
                estop_status_fresh=False,
                command_gate_valid=True,
                estop_status_valid=False,
                reason="SAFETY_PRECONDITIONS_NOT_MET",
            )


        # --------------------------------------------------------
        # Independent authoritative E-stop supervisory status.
        # --------------------------------------------------------

        if self._estop_receive_time_sec is None:

            return SafetyAuthorityDecision(
                layer04_motion_permitted=True,
                estop_clear=False,
                command_gate_fresh=True,
                estop_status_fresh=False,
                command_gate_valid=True,
                estop_status_valid=False,
                reason="NO_ESTOP_STATUS",
            )


        estop_fresh = self._is_fresh(
            receive_time_sec=(
                self._estop_receive_time_sec
            ),
            now_sec=now,
            timeout_sec=(
                self._estop_status_timeout_sec
            ),
        )

        if not estop_fresh:

            return SafetyAuthorityDecision(
                layer04_motion_permitted=True,
                estop_clear=False,
                command_gate_fresh=True,
                estop_status_fresh=False,
                command_gate_valid=True,
                estop_status_valid=False,
                reason="ESTOP_STATUS_STALE",
            )


        if (
            not self._estop_parse_valid
            or self._estop_payload is None
        ):

            return SafetyAuthorityDecision(
                layer04_motion_permitted=True,
                estop_clear=False,
                command_gate_fresh=True,
                estop_status_fresh=True,
                command_gate_valid=True,
                estop_status_valid=False,
                reason="ESTOP_STATUS_INVALID",
            )


        (
            estop_valid,
            estop_clear,
        ) = self._estop_valid_and_clear(
            self._estop_payload
        )

        if not estop_valid:

            return SafetyAuthorityDecision(
                layer04_motion_permitted=True,
                estop_clear=False,
                command_gate_fresh=True,
                estop_status_fresh=True,
                command_gate_valid=True,
                estop_status_valid=False,
                reason="ESTOP_STATUS_INVALID",
            )


        if not estop_clear:

            return SafetyAuthorityDecision(
                layer04_motion_permitted=True,
                estop_clear=False,
                command_gate_fresh=True,
                estop_status_fresh=True,
                command_gate_valid=True,
                estop_status_valid=True,
                reason="ESTOP_NOT_CLEAR",
            )


        return SafetyAuthorityDecision(
            layer04_motion_permitted=True,
            estop_clear=True,
            command_gate_fresh=True,
            estop_status_fresh=True,
            command_gate_valid=True,
            estop_status_valid=True,
            reason="READY",
        )
