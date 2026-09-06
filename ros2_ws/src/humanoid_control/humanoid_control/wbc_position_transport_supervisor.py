"""
Humanoid WBC position-transport supervisor.

Layer 05-05.11.

This is a pure command-source arbitration and WBC transport
authorization state machine.

It intentionally does NOT:
- publish ROS messages;
- send FollowJointTrajectory goals;
- claim ros2_control interfaces;
- activate or switch controllers;
- reset E-stop;
- reset the upstream WBC fault latch.

The existing WBC runtime supervisor remains authoritative for
QP/runtime fault latching.
"""

from dataclasses import dataclass
from enum import Enum


class CommandSource(str, Enum):

    NONE = "NONE"
    HOLD = "HOLD"
    POSE_ACTION = "POSE_ACTION"
    WBC = "WBC"


@dataclass(frozen=True)
class TransportHealth:

    # Common Layer-04 / hardware/controller gates.
    layer04_motion_permitted: bool
    estop_clear: bool
    controller_ready: bool

    # WBC-specific gates.
    synchronized_state_ready: bool
    wbc_supervisor_accepted: bool
    wbc_fault_latched: bool
    integrator_initialized: bool
    reference_valid: bool
    trajectory_valid: bool

    # External competing command-source state.
    pose_action_active: bool


@dataclass(frozen=True)
class TransportDecision:

    requested_source: CommandSource
    active_source: CommandSource

    wbc_transport_allowed: bool
    hold_required: bool

    status: str
    reason: str


def _parse_source(
    value,
) -> CommandSource:

    if isinstance(
        value,
        CommandSource,
    ):
        return value

    if not isinstance(
        value,
        str,
    ):
        raise ValueError(
            "requested source must be a CommandSource "
            "or string"
        )

    try:

        return CommandSource(
            value.strip().upper()
        )

    except ValueError as exc:

        raise ValueError(
            f"unsupported command source: {value!r}"
        ) from exc


class WbcPositionTransportSupervisor:

    def __init__(
        self,
    ):

        self._active_source = CommandSource.NONE


    @property
    def active_source(
        self,
    ) -> CommandSource:

        return self._active_source


    def reset(
        self,
    ) -> TransportDecision:
        """
        Reset only this transport/source state machine.

        This does NOT clear E-stop or reset the upstream WBC
        runtime supervisor fault latch.
        """

        self._active_source = CommandSource.NONE

        return self._decision(
            requested=CommandSource.NONE,
            allowed=False,
            hold_required=False,
            status="RESET_TO_NONE",
            reason=(
                "transport supervisor reset to NONE; "
                "no motion source authorized"
            ),
        )


    def _decision(
        self,
        *,
        requested: CommandSource,
        allowed: bool,
        hold_required: bool,
        status: str,
        reason: str,
    ) -> TransportDecision:

        return TransportDecision(
            requested_source=requested,
            active_source=self._active_source,
            wbc_transport_allowed=bool(
                allowed
            ),
            hold_required=bool(
                hold_required
            ),
            status=str(
                status
            ),
            reason=str(
                reason
            ),
        )


    def _enter_hold(
        self,
        *,
        requested: CommandSource,
        status: str,
        reason: str,
    ) -> TransportDecision:

        self._active_source = CommandSource.HOLD

        return self._decision(
            requested=requested,
            allowed=False,
            hold_required=True,
            status=status,
            reason=reason,
        )


    @staticmethod
    def _common_gate_failure(
        health: TransportHealth,
    ):

        if not health.layer04_motion_permitted:

            return (
                "LAYER04_MOTION_NOT_PERMITTED",
                "Layer 04 does not permit motion",
            )

        if not health.estop_clear:

            return (
                "ESTOP_NOT_CLEAR",
                "E-stop is asserted or not confirmed clear",
            )

        if not health.controller_ready:

            return (
                "CONTROLLER_NOT_READY",
                "position trajectory controller is not ready",
            )

        return None


    @staticmethod
    def _wbc_gate_failure(
        health: TransportHealth,
    ):

        if not health.synchronized_state_ready:

            return (
                "STATE_NOT_READY",
                "synchronized WBC state is not ready",
            )

        if health.wbc_fault_latched:

            return (
                "WBC_FAULT_LATCHED",
                "upstream WBC supervisor fault is latched",
            )

        if not health.wbc_supervisor_accepted:

            return (
                "WBC_NOT_ACCEPTED",
                "upstream WBC supervisor did not accept the cycle",
            )

        if not health.integrator_initialized:

            return (
                "INTEGRATOR_NOT_INITIALIZED",
                "position-reference integrator is not initialized",
            )

        if not health.reference_valid:

            return (
                "REFERENCE_INVALID",
                "canonical WBC position reference is invalid",
            )

        if not health.trajectory_valid:

            return (
                "TRAJECTORY_INVALID",
                "WBC trajectory adapter output is invalid",
            )

        if health.pose_action_active:

            return (
                "POSE_ACTION_CONFLICT",
                "pose/action source is active",
            )

        return None


    def evaluate(
        self,
        *,
        requested_source,
        health: TransportHealth,
        wbc_entry_reinitialized: bool = False,
    ) -> TransportDecision:

        if not isinstance(
            health,
            TransportHealth,
        ):
            raise TypeError(
                "health must be TransportHealth"
            )

        requested = _parse_source(
            requested_source
        )


        # ----------------------------------------------------
        # Common hard transport gates.
        #
        # Any missing safety/controller permission immediately
        # removes WBC transport authority and enters HOLD.
        # ----------------------------------------------------

        common_failure = (
            self._common_gate_failure(
                health
            )
        )

        if common_failure is not None:

            status, reason = common_failure

            return self._enter_hold(
                requested=requested,
                status=status,
                reason=reason,
            )


        # ----------------------------------------------------
        # Explicit NONE request.
        # ----------------------------------------------------

        if requested == CommandSource.NONE:

            self._active_source = (
                CommandSource.NONE
            )

            return self._decision(
                requested=requested,
                allowed=False,
                hold_required=False,
                status="NO_SOURCE_REQUESTED",
                reason=(
                    "no motion source is requested"
                ),
            )


        # ----------------------------------------------------
        # Explicit HOLD request.
        # ----------------------------------------------------

        if requested == CommandSource.HOLD:

            return self._enter_hold(
                requested=requested,
                status="HOLD_REQUESTED",
                reason=(
                    "explicit HOLD source requested"
                ),
            )


        # ----------------------------------------------------
        # Pose/action ownership.
        #
        # This supervisor never sends pose goals itself.
        # It only records source ownership so WBC cannot
        # simultaneously stream into the same controller.
        # ----------------------------------------------------

        if requested == CommandSource.POSE_ACTION:

            if self._active_source == CommandSource.WBC:

                return self._enter_hold(
                    requested=requested,
                    status="SOURCE_SWITCH_REQUIRES_HOLD",
                    reason=(
                        "direct WBC to POSE_ACTION "
                        "transition is prohibited"
                    ),
                )

            if self._active_source == CommandSource.NONE:

                return self._enter_hold(
                    requested=requested,
                    status="POSE_ENTRY_HOLD",
                    reason=(
                        "POSE_ACTION entry must pass "
                        "through HOLD"
                    ),
                )

            if self._active_source == CommandSource.HOLD:

                self._active_source = (
                    CommandSource.POSE_ACTION
                )

                return self._decision(
                    requested=requested,
                    allowed=False,
                    hold_required=False,
                    status="POSE_ACTION_ACTIVE",
                    reason=(
                        "pose/action owns motion source; "
                        "WBC transport remains disabled"
                    ),
                )

            # Already POSE_ACTION.
            return self._decision(
                requested=requested,
                allowed=False,
                hold_required=False,
                status="POSE_ACTION_ACTIVE",
                reason=(
                    "pose/action remains active; "
                    "WBC transport disabled"
                ),
            )


        # ----------------------------------------------------
        # WBC source request.
        # ----------------------------------------------------

        if requested == CommandSource.WBC:

            # Competing external action always fails closed,
            # even if source-state bookkeeping was inconsistent.
            if health.pose_action_active:

                return self._enter_hold(
                    requested=requested,
                    status="POSE_ACTION_CONFLICT",
                    reason=(
                        "pose/action is active; "
                        "WBC transport denied"
                    ),
                )


            # Direct motion-source transitions are forbidden.
            if (
                self._active_source
                == CommandSource.POSE_ACTION
            ):

                return self._enter_hold(
                    requested=requested,
                    status="SOURCE_SWITCH_REQUIRES_HOLD",
                    reason=(
                        "direct POSE_ACTION to WBC "
                        "transition is prohibited"
                    ),
                )


            # NONE must first become HOLD.
            if (
                self._active_source
                == CommandSource.NONE
            ):

                return self._enter_hold(
                    requested=requested,
                    status="WBC_ENTRY_HOLD",
                    reason=(
                        "WBC entry requires an "
                        "intermediate HOLD state"
                    ),
                )


            # Every WBC transport gate must be valid.
            wbc_failure = (
                self._wbc_gate_failure(
                    health
                )
            )

            if wbc_failure is not None:

                status, reason = wbc_failure

                return self._enter_hold(
                    requested=requested,
                    status=status,
                    reason=reason,
                )


            # Reinitialization is required only when ENTERING
            # WBC from HOLD. Once WBC is active, normal cycles
            # need only retain integrator_initialized=True.
            if (
                self._active_source
                == CommandSource.HOLD
                and
                not bool(
                    wbc_entry_reinitialized
                )
            ):

                return self._enter_hold(
                    requested=requested,
                    status="WBC_REINITIALIZATION_REQUIRED",
                    reason=(
                        "fresh measured-state integrator "
                        "reinitialization is required "
                        "before WBC entry"
                    ),
                )


            self._active_source = (
                CommandSource.WBC
            )

            return self._decision(
                requested=requested,
                allowed=True,
                hold_required=False,
                status="WBC_TRANSPORT_ALLOWED",
                reason=(
                    "all WBC transport gates are valid"
                ),
            )


        # Enum parsing makes this unreachable.
        raise RuntimeError(
            "unhandled command source"
        )
