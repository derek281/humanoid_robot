"""Pure continuity-safe support-anchor transition planning."""

from __future__ import annotations

from dataclasses import dataclass
from math import isfinite, sqrt
from typing import Optional, Tuple


SUPPORT_UNKNOWN = 0
SUPPORT_LEFT = 1
SUPPORT_RIGHT = 2
SUPPORT_DOUBLE = 3
SUPPORT_FLIGHT = 4

Matrix4 = Tuple[
    Tuple[float, float, float, float],
    Tuple[float, float, float, float],
    Tuple[float, float, float, float],
    Tuple[float, float, float, float],
]


@dataclass(frozen=True)
class SupportTransitionPlan:
    """One accepted support transition."""

    previous_mode: Optional[int]
    current_mode: int

    reference_foot: str
    entering_foot: Optional[str]

    mode_changed: bool
    rebase_entering_anchor: bool
    reset_velocity_baseline: bool

    transition_name: str


def support_mode_name(mode: Optional[int]) -> str:
    """Return a stable support-mode name."""

    if mode is None:
        return "uninitialized"

    names = {
        SUPPORT_UNKNOWN: "unknown",
        SUPPORT_LEFT: "left",
        SUPPORT_RIGHT: "right",
        SUPPORT_DOUBLE: "double",
        SUPPORT_FLIGHT: "flight",
    }

    if mode not in names:
        raise ValueError(
            f"Unsupported support mode {mode}."
        )

    return names[mode]


def plan_support_transition(
    *,
    previous_mode: Optional[int],
    current_mode: int,
    initial_support_foot: str,
    active_support_foot: Optional[str],
    require_double_support_transition: bool,
) -> SupportTransitionPlan:
    """Plan one continuity-safe operational support transition."""

    if initial_support_foot not in {
        "left",
        "right",
    }:
        raise ValueError(
            "initial_support_foot must be left or right."
        )

    if active_support_foot not in {
        None,
        "left",
        "right",
    }:
        raise ValueError(
            "active_support_foot is invalid."
        )

    if current_mode not in {
        SUPPORT_LEFT,
        SUPPORT_RIGHT,
        SUPPORT_DOUBLE,
    }:
        raise ValueError(
            "Only left, right and double support are "
            "operational for anchor reconstruction."
        )

    if previous_mode is None:
        if current_mode != SUPPORT_DOUBLE:
            raise ValueError(
                "Dynamic support-anchor initialization "
                "requires qualified double support."
            )

        return SupportTransitionPlan(
            previous_mode=None,
            current_mode=current_mode,
            reference_foot=initial_support_foot,
            entering_foot=None,
            mode_changed=True,
            rebase_entering_anchor=False,
            reset_velocity_baseline=True,
            transition_name=(
                "uninitialized->double"
            ),
        )

    if previous_mode not in {
        SUPPORT_LEFT,
        SUPPORT_RIGHT,
        SUPPORT_DOUBLE,
    }:
        raise ValueError(
            "Previous operational support mode is invalid."
        )

    mode_changed = (
        previous_mode != current_mode
    )

    transition_name = (
        f"{support_mode_name(previous_mode)}"
        f"->{support_mode_name(current_mode)}"
    )

    if (
        require_double_support_transition
        and previous_mode == SUPPORT_LEFT
        and current_mode == SUPPORT_RIGHT
    ):
        raise ValueError(
            "Direct left-to-right support transition rejected; "
            "qualified double support is required."
        )

    if (
        require_double_support_transition
        and previous_mode == SUPPORT_RIGHT
        and current_mode == SUPPORT_LEFT
    ):
        raise ValueError(
            "Direct right-to-left support transition rejected; "
            "qualified double support is required."
        )

    entering_foot: Optional[str] = None
    rebase_entering_anchor = False

    if current_mode == SUPPORT_LEFT:
        reference_foot = "left"

    elif current_mode == SUPPORT_RIGHT:
        reference_foot = "right"

    else:
        if previous_mode == SUPPORT_LEFT:
            reference_foot = "left"
            entering_foot = "right"
            rebase_entering_anchor = True

        elif previous_mode == SUPPORT_RIGHT:
            reference_foot = "right"
            entering_foot = "left"
            rebase_entering_anchor = True

        else:
            reference_foot = (
                active_support_foot
                if active_support_foot is not None
                else initial_support_foot
            )

    return SupportTransitionPlan(
        previous_mode=previous_mode,
        current_mode=current_mode,
        reference_foot=reference_foot,
        entering_foot=entering_foot,
        mode_changed=mode_changed,
        rebase_entering_anchor=rebase_entering_anchor,
        reset_velocity_baseline=mode_changed,
        transition_name=transition_name,
    )


def transform_translation(
    transform: Matrix4,
) -> Tuple[float, float, float]:
    """Extract one transform translation."""

    return (
        float(transform[0][3]),
        float(transform[1][3]),
        float(transform[2][3]),
    )


def transform_translation_distance(
    first: Matrix4,
    second: Matrix4,
) -> float:
    """Return translation distance between two rigid transforms."""

    first_translation = transform_translation(first)
    second_translation = transform_translation(second)

    distance = sqrt(
        sum(
            (
                first_translation[index]
                - second_translation[index]
            )
            ** 2
            for index in range(3)
        )
    )

    if not isfinite(distance):
        raise ValueError(
            "Calculated handover translation distance is not finite."
        )

    return distance
