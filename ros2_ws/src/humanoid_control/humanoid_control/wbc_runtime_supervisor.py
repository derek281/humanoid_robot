"""
ASIMOV v1 WBC runtime contact-mode and failure supervisor.

Layer 05-05.13

Responsibilities:

- validate requested contact-mode transitions,
- debounce contact-mode changes,
- block WBC during unconfirmed transitions,
- preserve fail-closed behavior,
- count repeated runtime/QP failures,
- latch faults after repeated failures,
- require explicit fault reset.

This module wraps the Layer 05-05.12 dry-run pipeline.

It does not create middleware nodes or physical actuator output.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

import numpy as np

from humanoid_control.wbc_runtime_dry_run import (
    WbcRuntimeCycleInput,
    WbcRuntimeDryRunPipeline,
)


VALID_CONTACT_MODES = (
    "FLIGHT",
    "LEFT",
    "RIGHT",
    "DOUBLE",
)


ALLOWED_TRANSITIONS = {
    "FLIGHT": {
        "LEFT",
        "RIGHT",
        "DOUBLE",
    },

    "LEFT": {
        "DOUBLE",
        "FLIGHT",
    },

    "RIGHT": {
        "DOUBLE",
        "FLIGHT",
    },

    "DOUBLE": {
        "LEFT",
        "RIGHT",
        "FLIGHT",
    },
}


@dataclass(frozen=True)
class WbcRuntimeSupervisorSettings:

    transition_confirmation_cycles: int = 2

    fault_latch_failure_count: int = 3


@dataclass(frozen=True)
class WbcRuntimeSupervisorResult:

    accepted: bool

    input_ready: bool
    qp_attempted: bool

    requested_mode: str

    active_mode: Optional[str]

    candidate_mode: Optional[str]
    candidate_count: int

    mode_confirmed: bool

    fault_latched: bool
    consecutive_failures: int

    status: str
    reason: str

    generalized_acceleration: Optional[np.ndarray]
    dry_run_torque: Optional[np.ndarray]
    contact_wrench: Optional[np.ndarray]

    solver_iterations: Optional[int]


def _normalize_mode(
    mode: str,
) -> str:

    return str(
        mode
    ).strip().upper()


def _validate_settings(
    settings: WbcRuntimeSupervisorSettings,
) -> None:

    if (
        settings.transition_confirmation_cycles
        <= 0
    ):
        raise ValueError(
            "transition_confirmation_cycles "
            "must be positive"
        )

    if (
        settings.fault_latch_failure_count
        <= 0
    ):
        raise ValueError(
            "fault_latch_failure_count "
            "must be positive"
        )


class WbcRuntimeSupervisor:

    def __init__(
        self,
        *,
        pipeline=None,
        settings: Optional[
            WbcRuntimeSupervisorSettings
        ] = None,
    ) -> None:

        if settings is None:

            settings = (
                WbcRuntimeSupervisorSettings()
            )

        _validate_settings(
            settings
        )

        if pipeline is None:

            pipeline = (
                WbcRuntimeDryRunPipeline()
            )

        self._pipeline = pipeline

        self._settings = settings

        self._active_mode = None

        self._candidate_mode = None
        self._candidate_count = 0

        self._consecutive_failures = 0

        self._fault_latched = False

    @property
    def active_mode(
        self,
    ) -> Optional[str]:

        return self._active_mode

    @property
    def candidate_mode(
        self,
    ) -> Optional[str]:

        return self._candidate_mode

    @property
    def candidate_count(
        self,
    ) -> int:

        return self._candidate_count

    @property
    def consecutive_failures(
        self,
    ) -> int:

        return self._consecutive_failures

    @property
    def fault_latched(
        self,
    ) -> bool:

        return self._fault_latched

    def reset_fault(
        self,
    ) -> None:
        """
        Explicit conservative reset.

        After a latched fault, contact mode must be
        re-qualified again from an uninitialized state.
        """

        self._fault_latched = False

        self._consecutive_failures = 0

        self._active_mode = None

        self._candidate_mode = None
        self._candidate_count = 0

    def _result(
        self,
        *,
        accepted: bool,
        input_ready: bool,
        qp_attempted: bool,
        requested_mode: str,
        mode_confirmed: bool,
        status: str,
        reason: str,
        generalized_acceleration=None,
        dry_run_torque=None,
        contact_wrench=None,
        solver_iterations=None,
    ) -> WbcRuntimeSupervisorResult:

        return WbcRuntimeSupervisorResult(
            accepted=accepted,

            input_ready=input_ready,
            qp_attempted=qp_attempted,

            requested_mode=requested_mode,

            active_mode=self._active_mode,

            candidate_mode=(
                self._candidate_mode
            ),
            candidate_count=(
                self._candidate_count
            ),

            mode_confirmed=mode_confirmed,

            fault_latched=(
                self._fault_latched
            ),

            consecutive_failures=(
                self._consecutive_failures
            ),

            status=status,
            reason=reason,

            generalized_acceleration=(
                generalized_acceleration
            ),

            dry_run_torque=(
                dry_run_torque
            ),

            contact_wrench=(
                contact_wrench
            ),

            solver_iterations=(
                solver_iterations
            ),
        )

    def _clear_candidate(
        self,
    ) -> None:

        self._candidate_mode = None
        self._candidate_count = 0

    def _register_failure(
        self,
    ) -> None:

        self._consecutive_failures += 1

        if (
            self._consecutive_failures
            >=
            self._settings
            .fault_latch_failure_count
        ):

            self._fault_latched = True

    def _clear_failures(
        self,
    ) -> None:

        self._consecutive_failures = 0

    def _transition_allowed(
        self,
        source: str,
        destination: str,
    ) -> bool:

        if source == destination:
            return True

        return (
            destination
            in ALLOWED_TRANSITIONS[
                source
            ]
        )

    def _advance_candidate(
        self,
        requested_mode: str,
    ) -> bool:
        """
        Returns True when the candidate has accumulated
        enough consecutive observations to become active.
        """

        if (
            self._candidate_mode
            != requested_mode
        ):

            self._candidate_mode = (
                requested_mode
            )

            self._candidate_count = 1

        else:

            self._candidate_count += 1

        if (
            self._candidate_count
            <
            self._settings
            .transition_confirmation_cycles
        ):

            return False

        self._active_mode = (
            requested_mode
        )

        self._clear_candidate()

        return True

    def _run_pipeline(
        self,
        cycle: WbcRuntimeCycleInput,
        requested_mode: str,
    ) -> WbcRuntimeSupervisorResult:

        result = (
            self._pipeline.run_cycle(
                cycle
            )
        )

        if not result.accepted:

            # INPUT_NOT_READY is treated as blocking but
            # non-latching. Other runtime failures count
            # toward the fault latch.
            if (
                result.status
                != "INPUT_NOT_READY"
            ):

                self._register_failure()

            if self._fault_latched:

                status = "FAULT_LATCHED"

                reason = (
                    "failure threshold reached; "
                    f"last failure: "
                    f"{result.status}: "
                    f"{result.reason}"
                )

            else:

                status = result.status
                reason = result.reason

            return self._result(
                accepted=False,
                input_ready=(
                    result.input_ready
                ),
                qp_attempted=(
                    result.qp_attempted
                ),
                requested_mode=(
                    requested_mode
                ),
                mode_confirmed=True,
                status=status,
                reason=reason,
            )

        self._clear_failures()

        return self._result(
            accepted=True,
            input_ready=True,
            qp_attempted=True,
            requested_mode=(
                requested_mode
            ),
            mode_confirmed=True,
            status=result.status,
            reason="OK",
            generalized_acceleration=(
                result.generalized_acceleration
                .copy()
            ),
            dry_run_torque=(
                result.dry_run_torque.copy()
            ),
            contact_wrench=(
                result.contact_wrench.copy()
            ),
            solver_iterations=(
                result.solver_iterations
            ),
        )

    def supervise_cycle(
        self,
        cycle: WbcRuntimeCycleInput,
    ) -> WbcRuntimeSupervisorResult:

        requested_mode = (
            _normalize_mode(
                cycle.contact_mode
            )
        )

        # ------------------------------------------------
        # Latched fault has highest priority.
        # ------------------------------------------------

        if self._fault_latched:

            return self._result(
                accepted=False,
                input_ready=bool(
                    cycle.input_ready
                ),
                qp_attempted=False,
                requested_mode=(
                    requested_mode
                ),
                mode_confirmed=False,
                status="FAULT_LATCHED",
                reason=(
                    "supervisor fault is latched; "
                    "explicit reset required"
                ),
            )

        # ------------------------------------------------
        # Contact-mode validity.
        # ------------------------------------------------

        if (
            requested_mode
            not in VALID_CONTACT_MODES
        ):

            self._clear_candidate()

            self._register_failure()

            status = (
                "FAULT_LATCHED"
                if self._fault_latched
                else "INVALID_CONTACT_MODE"
            )

            return self._result(
                accepted=False,
                input_ready=bool(
                    cycle.input_ready
                ),
                qp_attempted=False,
                requested_mode=(
                    requested_mode
                ),
                mode_confirmed=False,
                status=status,
                reason=(
                    "unsupported requested "
                    "contact mode"
                ),
            )

        # ------------------------------------------------
        # Readiness gate.
        #
        # Do not accumulate transition observations from
        # an invalid/stale state sample.
        # ------------------------------------------------

        if not cycle.input_ready:

            self._clear_candidate()

            return self._result(
                accepted=False,
                input_ready=False,
                qp_attempted=False,
                requested_mode=(
                    requested_mode
                ),
                mode_confirmed=False,
                status="INPUT_NOT_READY",
                reason=(
                    str(
                        cycle.invalid_reason
                    ).strip()
                    or
                    "runtime input not ready"
                ),
            )

        # ------------------------------------------------
        # Initial contact-mode qualification.
        # ------------------------------------------------

        if self._active_mode is None:

            confirmed = (
                self._advance_candidate(
                    requested_mode
                )
            )

            if not confirmed:

                return self._result(
                    accepted=False,
                    input_ready=True,
                    qp_attempted=False,
                    requested_mode=(
                        requested_mode
                    ),
                    mode_confirmed=False,
                    status=(
                        "MODE_INITIALIZATION_PENDING"
                    ),
                    reason=(
                        "waiting for stable initial "
                        "contact mode"
                    ),
                )

            return self._run_pipeline(
                cycle,
                requested_mode,
            )

        # ------------------------------------------------
        # No transition.
        # ------------------------------------------------

        if (
            requested_mode
            == self._active_mode
        ):

            self._clear_candidate()

            return self._run_pipeline(
                cycle,
                requested_mode,
            )

        # ------------------------------------------------
        # Validate transition graph.
        # ------------------------------------------------

        if not self._transition_allowed(
            self._active_mode,
            requested_mode,
        ):

            self._clear_candidate()

            self._register_failure()

            if self._fault_latched:

                status = "FAULT_LATCHED"

            else:

                status = "INVALID_TRANSITION"

            return self._result(
                accepted=False,
                input_ready=True,
                qp_attempted=False,
                requested_mode=(
                    requested_mode
                ),
                mode_confirmed=False,
                status=status,
                reason=(
                    "contact transition not allowed: "
                    f"{self._active_mode}"
                    " -> "
                    f"{requested_mode}"
                ),
            )

        # ------------------------------------------------
        # Allowed but not yet confirmed transition.
        # ------------------------------------------------

        confirmed = (
            self._advance_candidate(
                requested_mode
            )
        )

        if not confirmed:

            return self._result(
                accepted=False,
                input_ready=True,
                qp_attempted=False,
                requested_mode=(
                    requested_mode
                ),
                mode_confirmed=False,
                status="MODE_TRANSITION_PENDING",
                reason=(
                    "waiting for contact-mode "
                    "confirmation"
                ),
            )

        # ------------------------------------------------
        # New mode confirmed.
        # ------------------------------------------------

        return self._run_pipeline(
            cycle,
            requested_mode,
        )
