"""Pure flight-mode suspension and landing-recovery contracts."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional


SUPPORT_LEFT = 1
SUPPORT_RIGHT = 2
SUPPORT_DOUBLE = 3
SUPPORT_FLIGHT = 4


@dataclass(frozen=True)
class FlightBoundaryDecision:
    """Propagation permissions for one qualified support mode."""

    flight_active: bool

    propagate_orientation: bool
    integrate_linear_acceleration: bool
    propagate_linear_velocity: bool
    propagate_position: bool

    suspend_support_translation: bool
    invalidate_support_anchors: bool

    reason: str


@dataclass(frozen=True)
class FlightLandingDecision:
    """Landing-recovery progression after flight."""

    recovered: bool
    next_sample_count: int
    counted_new_sample: bool
    reason: str


def evaluate_flight_boundary(
    *,
    support_mode: int,
    policy: str,
    invalidate_support_anchors: bool,
) -> FlightBoundaryDecision:
    """Define the estimator propagation boundary in flight."""

    if policy != "orientation_only_hold_translation":
        raise ValueError(
            f"Unsupported flight policy {policy!r}."
        )

    if support_mode == SUPPORT_FLIGHT:
        if not invalidate_support_anchors:
            raise ValueError(
                "Flight mode must invalidate support anchors."
            )

        return FlightBoundaryDecision(
            flight_active=True,
            propagate_orientation=True,
            integrate_linear_acceleration=False,
            propagate_linear_velocity=False,
            propagate_position=False,
            suspend_support_translation=True,
            invalidate_support_anchors=True,
            reason=(
                "flight mode permits orientation propagation "
                "but suspends linear state propagation"
            ),
        )

    if support_mode not in {
        SUPPORT_LEFT,
        SUPPORT_RIGHT,
        SUPPORT_DOUBLE,
    }:
        raise ValueError(
            f"Unsupported qualified support mode {support_mode}."
        )

    return FlightBoundaryDecision(
        flight_active=False,
        propagate_orientation=True,
        integrate_linear_acceleration=False,
        propagate_linear_velocity=True,
        propagate_position=True,
        suspend_support_translation=False,
        invalidate_support_anchors=False,
        reason="ground-support reconstruction is permitted",
    )


def evaluate_flight_landing_recovery(
    *,
    flight_active: bool,
    support_mode: int,
    contact_sequence: int,
    last_counted_sequence: Optional[int],
    current_sample_count: int,
    required_consecutive_samples: int,
    require_double_support: bool,
) -> FlightLandingDecision:
    """Advance landing recovery after a flight interval."""

    if required_consecutive_samples < 1:
        raise ValueError(
            "Required landing samples must be at least one."
        )

    if current_sample_count < 0:
        raise ValueError(
            "Current landing sample count is negative."
        )

    if not flight_active:
        return FlightLandingDecision(
            recovered=True,
            next_sample_count=0,
            counted_new_sample=False,
            reason="flight landing recovery is not active",
        )

    if support_mode == SUPPORT_FLIGHT:
        return FlightLandingDecision(
            recovered=False,
            next_sample_count=0,
            counted_new_sample=False,
            reason="robot remains in flight",
        )

    if (
        require_double_support
        and support_mode != SUPPORT_DOUBLE
    ):
        return FlightLandingDecision(
            recovered=False,
            next_sample_count=0,
            counted_new_sample=False,
            reason=(
                "flight landing recovery requires "
                "qualified double support"
            ),
        )

    if (
        last_counted_sequence is not None
        and contact_sequence < last_counted_sequence
    ):
        raise ValueError(
            "Flight landing sequence moved backward."
        )

    if contact_sequence == last_counted_sequence:
        return FlightLandingDecision(
            recovered=False,
            next_sample_count=current_sample_count,
            counted_new_sample=False,
            reason=(
                "waiting for a new ContactState sequence "
                "during landing recovery"
            ),
        )

    next_sample_count = current_sample_count + 1

    recovered = (
        next_sample_count
        >= required_consecutive_samples
    )

    return FlightLandingDecision(
        recovered=recovered,
        next_sample_count=next_sample_count,
        counted_new_sample=True,
        reason=(
            "flight landing recovery completed"
            if recovered
            else "flight landing recovery is accumulating samples"
        ),
    )
