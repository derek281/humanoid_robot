"""
ASIMOV v1 WBC candidate-command output adapter.

Layer 05-05.14

Converts an accepted WBC supervisor result into the canonical
23-element Layer-04 candidate effort contract.

This module performs validation only.

It contains no ROS publisher and has no access to the final
safe controller command interface.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

import numpy as np


ACTUATED_TORQUE_DIM = 23


@dataclass(frozen=True)
class WbcCandidateOutputSettings:

    candidate_output_enabled: bool = False

    allow_nonzero_candidate: bool = False

    zero_tolerance_nm: float = 1.0e-12


@dataclass(frozen=True)
class WbcCandidateOutputDecision:

    publish_allowed: bool

    reason: str

    candidate_effort: Optional[np.ndarray]

    candidate_size: int

    nonzero_candidate: bool


def _validate_settings(
    settings: WbcCandidateOutputSettings,
) -> None:

    tolerance = float(
        settings.zero_tolerance_nm
    )

    if (
        not np.isfinite(tolerance)
        or tolerance < 0.0
    ):
        raise ValueError(
            "zero_tolerance_nm must be "
            "finite and non-negative"
        )


class WbcCandidateOutputAdapter:

    def __init__(
        self,
        *,
        settings: Optional[
            WbcCandidateOutputSettings
        ] = None,
    ) -> None:

        if settings is None:
            settings = (
                WbcCandidateOutputSettings()
            )

        _validate_settings(
            settings
        )

        self._settings = settings

    @property
    def settings(
        self,
    ) -> WbcCandidateOutputSettings:

        return self._settings

    def evaluate(
        self,
        supervisor_result,
    ) -> WbcCandidateOutputDecision:

        if not self._settings.candidate_output_enabled:

            return WbcCandidateOutputDecision(
                publish_allowed=False,
                reason="CANDIDATE_OUTPUT_DISABLED",
                candidate_effort=None,
                candidate_size=0,
                nonzero_candidate=False,
            )

        if not bool(
            supervisor_result.accepted
        ):

            return WbcCandidateOutputDecision(
                publish_allowed=False,
                reason="SUPERVISOR_RESULT_NOT_ACCEPTED",
                candidate_effort=None,
                candidate_size=0,
                nonzero_candidate=False,
            )

        if bool(
            supervisor_result.fault_latched
        ):

            return WbcCandidateOutputDecision(
                publish_allowed=False,
                reason="SUPERVISOR_FAULT_LATCHED",
                candidate_effort=None,
                candidate_size=0,
                nonzero_candidate=False,
            )

        if not bool(
            supervisor_result.mode_confirmed
        ):

            return WbcCandidateOutputDecision(
                publish_allowed=False,
                reason="CONTACT_MODE_NOT_CONFIRMED",
                candidate_effort=None,
                candidate_size=0,
                nonzero_candidate=False,
            )

        torque = getattr(
            supervisor_result,
            "dry_run_torque",
            None,
        )

        if torque is None:

            return WbcCandidateOutputDecision(
                publish_allowed=False,
                reason="NO_WBC_TORQUE",
                candidate_effort=None,
                candidate_size=0,
                nonzero_candidate=False,
            )

        effort = np.asarray(
            torque,
            dtype=float,
        ).reshape(-1)

        if effort.shape != (
            ACTUATED_TORQUE_DIM,
        ):

            return WbcCandidateOutputDecision(
                publish_allowed=False,
                reason="CANDIDATE_SIZE_INVALID",
                candidate_effort=None,
                candidate_size=int(
                    effort.size
                ),
                nonzero_candidate=False,
            )

        if not np.all(
            np.isfinite(effort)
        ):

            return WbcCandidateOutputDecision(
                publish_allowed=False,
                reason="CANDIDATE_NONFINITE",
                candidate_effort=None,
                candidate_size=(
                    ACTUATED_TORQUE_DIM
                ),
                nonzero_candidate=False,
            )

        nonzero = bool(
            np.any(
                np.abs(effort)
                >
                self._settings.zero_tolerance_nm
            )
        )

        if (
            nonzero
            and not
            self._settings.allow_nonzero_candidate
        ):

            return WbcCandidateOutputDecision(
                publish_allowed=False,
                reason="NONZERO_CANDIDATE_DISABLED",
                candidate_effort=None,
                candidate_size=(
                    ACTUATED_TORQUE_DIM
                ),
                nonzero_candidate=True,
            )

        return WbcCandidateOutputDecision(
            publish_allowed=True,
            reason="OK",
            candidate_effort=(
                effort.copy()
            ),
            candidate_size=(
                ACTUATED_TORQUE_DIM
            ),
            nonzero_candidate=nonzero,
        )
