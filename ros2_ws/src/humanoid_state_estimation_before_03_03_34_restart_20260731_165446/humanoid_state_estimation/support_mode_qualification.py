"""Pure ContactState qualification mathematics and contracts."""

from __future__ import annotations

from dataclasses import dataclass
from math import isfinite


SUPPORT_UNKNOWN = 0
SUPPORT_LEFT = 1
SUPPORT_RIGHT = 2
SUPPORT_DOUBLE = 3
SUPPORT_FLIGHT = 4

EVIDENCE_NONE = 0


@dataclass(frozen=True)
class QualifiedSupportMode:
    """Validated support-mode result."""

    mode: int
    name: str
    left_contact: bool
    right_contact: bool
    left_confidence: float
    right_confidence: float
    source_skew_sec: float
    source_age_sec: float
    candidate_sample_count: int


def support_mode_name(mode: int) -> str:
    """Return the canonical mode name."""

    names = {
        SUPPORT_UNKNOWN: "unknown",
        SUPPORT_LEFT: "left",
        SUPPORT_RIGHT: "right",
        SUPPORT_DOUBLE: "double",
        SUPPORT_FLIGHT: "flight",
    }

    if mode not in names:
        raise ValueError(
            f"Unsupported contact support mode {mode}."
        )

    return names[mode]


def qualify_contact_state(
    *,
    support_mode: int,
    left_contact: bool,
    right_contact: bool,
    left_confidence: float,
    right_confidence: float,
    synchronized_inputs: bool,
    estimate_valid: bool,
    evidence_mode: int,
    candidate_sample_count: int,
    source_age_sec: float,
    source_skew_sec: float,
    maximum_source_age_sec: float,
    maximum_source_skew_sec: float,
    minimum_contact_confidence: float,
    required_candidate_samples: int,
) -> QualifiedSupportMode:
    """Validate and qualify one external ContactState sample."""

    mode_name = support_mode_name(
        int(support_mode)
    )

    numeric_values = (
        left_confidence,
        right_confidence,
        source_age_sec,
        source_skew_sec,
        maximum_source_age_sec,
        maximum_source_skew_sec,
        minimum_contact_confidence,
    )

    if not all(
        isfinite(float(value))
        for value in numeric_values
    ):
        raise ValueError(
            "Contact-state qualification contains "
            "a non-finite numeric value."
        )

    if maximum_source_age_sec <= 0.0:
        raise ValueError(
            "Maximum source age must be positive."
        )

    if maximum_source_skew_sec < 0.0:
        raise ValueError(
            "Maximum source skew must be nonnegative."
        )

    if not (
        0.0
        <= minimum_contact_confidence
        <= 1.0
    ):
        raise ValueError(
            "Minimum contact confidence must lie in [0, 1]."
        )

    if required_candidate_samples < 1:
        raise ValueError(
            "Required candidate samples must be at least one."
        )

    for name, confidence in (
        ("left", left_confidence),
        ("right", right_confidence),
    ):
        if not 0.0 <= confidence <= 1.0:
            raise ValueError(
                f"{name} contact confidence lies outside [0, 1]."
            )

    if not synchronized_inputs:
        raise ValueError(
            "ContactState synchronized_inputs is false."
        )

    if not estimate_valid:
        raise ValueError(
            "ContactState estimate_valid is false."
        )

    if (
        evidence_mode == EVIDENCE_NONE
        and support_mode != SUPPORT_FLIGHT
    ):
        raise ValueError(
            "ContactState has no qualifying evidence."
        )

    if source_age_sec < 0.0:
        raise ValueError(
            "ContactState source_age_sec is negative."
        )

    if source_age_sec > maximum_source_age_sec:
        raise ValueError(
            "ContactState source age exceeds the limit: "
            f"age={source_age_sec:.9f} sec "
            f"limit={maximum_source_age_sec:.9f} sec."
        )

    if abs(source_skew_sec) > maximum_source_skew_sec:
        raise ValueError(
            "ContactState source timestamp skew exceeds "
            "the limit: "
            f"skew={source_skew_sec:.9f} sec "
            f"limit={maximum_source_skew_sec:.9f} sec."
        )

    if candidate_sample_count < required_candidate_samples:
        raise ValueError(
            "ContactState candidate persistence is insufficient: "
            f"samples={candidate_sample_count} "
            f"required={required_candidate_samples}."
        )

    if support_mode == SUPPORT_UNKNOWN:
        raise ValueError(
            "ContactState support mode is unknown."
        )

    if support_mode == SUPPORT_LEFT:
        if not left_contact or right_contact:
            raise ValueError(
                "SUPPORT_LEFT requires left_contact=true "
                "and right_contact=false."
            )

        if left_confidence < minimum_contact_confidence:
            raise ValueError(
                "Left support confidence is below the limit."
            )

    elif support_mode == SUPPORT_RIGHT:
        if left_contact or not right_contact:
            raise ValueError(
                "SUPPORT_RIGHT requires left_contact=false "
                "and right_contact=true."
            )

        if right_confidence < minimum_contact_confidence:
            raise ValueError(
                "Right support confidence is below the limit."
            )

    elif support_mode == SUPPORT_DOUBLE:
        if not left_contact or not right_contact:
            raise ValueError(
                "SUPPORT_DOUBLE requires both contacts true."
            )

        if (
            left_confidence < minimum_contact_confidence
            or right_confidence < minimum_contact_confidence
        ):
            raise ValueError(
                "Double-support confidence is below the limit."
            )

    elif support_mode == SUPPORT_FLIGHT:
        if left_contact or right_contact:
            raise ValueError(
                "SUPPORT_FLIGHT requires both contacts false."
            )

    return QualifiedSupportMode(
        mode=int(support_mode),
        name=mode_name,
        left_contact=bool(left_contact),
        right_contact=bool(right_contact),
        left_confidence=float(left_confidence),
        right_confidence=float(right_confidence),
        source_skew_sec=float(source_skew_sec),
        source_age_sec=float(source_age_sec),
        candidate_sample_count=int(candidate_sample_count),
    )
