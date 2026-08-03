"""Pure contact-stream liveness and recovery contracts."""

from __future__ import annotations

from dataclasses import dataclass
from math import isfinite
from typing import Optional


SUPPORT_DOUBLE = 3


@dataclass(frozen=True)
class ContactLiveness:
    """Liveness result for one cached ContactState."""

    live: bool
    receipt_age_sec: float
    source_skew_sec: float
    reason: str


@dataclass(frozen=True)
class ContactRecoveryDecision:
    """Recovery progression after a detected contact dropout."""

    recovered: bool
    next_sample_count: int
    counted_new_sample: bool
    reason: str


def evaluate_contact_liveness(
    *,
    now_ns: int,
    receipt_ns: int,
    humanoid_state_header_ns: int,
    contact_source_ns: int,
    maximum_receipt_age_sec: float,
    maximum_source_skew_sec: float,
) -> ContactLiveness:
    """Evaluate local receipt age and source timestamp skew."""

    if maximum_receipt_age_sec <= 0.0:
        raise ValueError(
            "Maximum contact receipt age must be positive."
        )

    if maximum_source_skew_sec < 0.0:
        raise ValueError(
            "Maximum contact source skew must be nonnegative."
        )

    receipt_age_sec = (
        now_ns - receipt_ns
    ) * 1.0e-9

    source_skew_sec = (
        humanoid_state_header_ns - contact_source_ns
    ) * 1.0e-9

    if not (
        isfinite(receipt_age_sec)
        and isfinite(source_skew_sec)
    ):
        raise ValueError(
            "Contact-stream liveness contains a non-finite value."
        )

    if receipt_age_sec < 0.0:
        raise ValueError(
            "ContactState receipt time lies in the future."
        )

    if receipt_age_sec > maximum_receipt_age_sec:
        return ContactLiveness(
            live=False,
            receipt_age_sec=receipt_age_sec,
            source_skew_sec=source_skew_sec,
            reason=(
                "cached ContactState receipt age exceeds "
                "the configured limit"
            ),
        )

    if abs(source_skew_sec) > maximum_source_skew_sec:
        return ContactLiveness(
            live=False,
            receipt_age_sec=receipt_age_sec,
            source_skew_sec=source_skew_sec,
            reason=(
                "ContactState/HumanoidState source skew exceeds "
                "the configured limit"
            ),
        )

    return ContactLiveness(
        live=True,
        receipt_age_sec=receipt_age_sec,
        source_skew_sec=source_skew_sec,
        reason="contact stream is live",
    )


def evaluate_contact_recovery(
    *,
    in_dropout: bool,
    contact_sequence: int,
    last_counted_sequence: Optional[int],
    current_sample_count: int,
    support_mode: int,
    required_consecutive_samples: int,
    require_double_support: bool,
) -> ContactRecoveryDecision:
    """Advance a contact-stream recovery candidate."""

    if required_consecutive_samples < 1:
        raise ValueError(
            "Required recovery samples must be at least one."
        )

    if current_sample_count < 0:
        raise ValueError(
            "Current recovery sample count is negative."
        )

    if not in_dropout:
        return ContactRecoveryDecision(
            recovered=True,
            next_sample_count=0,
            counted_new_sample=False,
            reason="contact stream is not in dropout",
        )

    if (
        require_double_support
        and support_mode != SUPPORT_DOUBLE
    ):
        return ContactRecoveryDecision(
            recovered=False,
            next_sample_count=0,
            counted_new_sample=False,
            reason=(
                "contact recovery requires qualified "
                "double support"
            ),
        )

    if (
        last_counted_sequence is not None
        and contact_sequence < last_counted_sequence
    ):
        raise ValueError(
            "Contact recovery sequence moved backward."
        )

    if contact_sequence == last_counted_sequence:
        return ContactRecoveryDecision(
            recovered=False,
            next_sample_count=current_sample_count,
            counted_new_sample=False,
            reason=(
                "waiting for a new ContactState sequence "
                "during recovery"
            ),
        )

    next_sample_count = current_sample_count + 1

    recovered = (
        next_sample_count
        >= required_consecutive_samples
    )

    return ContactRecoveryDecision(
        recovered=recovered,
        next_sample_count=next_sample_count,
        counted_new_sample=True,
        reason=(
            "contact-stream recovery completed"
            if recovered
            else "contact-stream recovery is accumulating samples"
        ),
    )


def should_reset_support_anchors(
    *,
    dropout_duration_sec: float,
    anchor_reset_sec: float,
    already_reset: bool,
) -> bool:
    """Return whether a prolonged dropout must invalidate anchors."""

    if dropout_duration_sec < 0.0:
        raise ValueError(
            "Contact dropout duration is negative."
        )

    if anchor_reset_sec <= 0.0:
        raise ValueError(
            "Anchor reset duration must be positive."
        )

    return (
        not already_reset
        and dropout_duration_sec >= anchor_reset_sec
    )
