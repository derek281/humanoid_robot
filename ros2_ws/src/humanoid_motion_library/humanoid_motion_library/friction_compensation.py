#!/usr/bin/env python3

import math
from dataclasses import dataclass


@dataclass(frozen=True)
class FrictionCompensationConfig:
    enabled: bool = False

    # Maximum additional position bias.
    bias_max_rad: float = 0.0

    # Controls how quickly compensation reaches bias_max_rad.
    velocity_scale_rad_s: float = 0.01

    # True-hold region.
    velocity_deadband_rad_s: float = 0.0005
    position_deadband_rad: float = 0.0005


@dataclass(frozen=True)
class FrictionCompensationResult:
    q_des_rad: float
    dq_des_rad_s: float
    q_actual_rad: float

    bias_rad: float
    q_compensated_rad: float

    active: bool
    reason: str


def compensate_position(
    q_des_rad: float,
    dq_des_rad_s: float,
    q_actual_rad: float,
    config: FrictionCompensationConfig,
) -> FrictionCompensationResult:

    values = (
        q_des_rad,
        dq_des_rad_s,
        q_actual_rad,
        config.bias_max_rad,
        config.velocity_scale_rad_s,
        config.velocity_deadband_rad_s,
        config.position_deadband_rad,
    )

    if not all(math.isfinite(v) for v in values):
        raise ValueError(
            "nonfinite friction compensation input"
        )

    if config.bias_max_rad < 0.0:
        raise ValueError(
            "bias_max_rad must be >= 0"
        )

    if config.velocity_scale_rad_s <= 0.0:
        raise ValueError(
            "velocity_scale_rad_s must be > 0"
        )

    if config.velocity_deadband_rad_s < 0.0:
        raise ValueError(
            "velocity_deadband_rad_s must be >= 0"
        )

    if config.position_deadband_rad < 0.0:
        raise ValueError(
            "position_deadband_rad must be >= 0"
        )

    if not config.enabled:
        return FrictionCompensationResult(
            q_des_rad=q_des_rad,
            dq_des_rad_s=dq_des_rad_s,
            q_actual_rad=q_actual_rad,
            bias_rad=0.0,
            q_compensated_rad=q_des_rad,
            active=False,
            reason="DISABLED",
        )

    position_error = (
        q_des_rad
        - q_actual_rad
    )

    # True hold:
    # do not create artificial motor push around zero motion.
    if (
        abs(dq_des_rad_s)
        <= config.velocity_deadband_rad_s
        and
        abs(position_error)
        <= config.position_deadband_rad
    ):
        return FrictionCompensationResult(
            q_des_rad=q_des_rad,
            dq_des_rad_s=dq_des_rad_s,
            q_actual_rad=q_actual_rad,
            bias_rad=0.0,
            q_compensated_rad=q_des_rad,
            active=False,
            reason="HOLD_DEADBAND",
        )

    # For this first version, compensation is driven only
    # by requested velocity.
    if (
        abs(dq_des_rad_s)
        <= config.velocity_deadband_rad_s
    ):
        return FrictionCompensationResult(
            q_des_rad=q_des_rad,
            dq_des_rad_s=dq_des_rad_s,
            q_actual_rad=q_actual_rad,
            bias_rad=0.0,
            q_compensated_rad=q_des_rad,
            active=False,
            reason="NO_DIRECTION_COMMAND",
        )

    bias_rad = (
        config.bias_max_rad
        * math.tanh(
            dq_des_rad_s
            / config.velocity_scale_rad_s
        )
    )

    # Numerical guard.
    bias_rad = max(
        -config.bias_max_rad,
        min(
            config.bias_max_rad,
            bias_rad,
        ),
    )

    return FrictionCompensationResult(
        q_des_rad=q_des_rad,
        dq_des_rad_s=dq_des_rad_s,
        q_actual_rad=q_actual_rad,
        bias_rad=bias_rad,
        q_compensated_rad=(
            q_des_rad
            + bias_rad
        ),
        active=True,
        reason="LOW_SPEED_COMPENSATION",
    )


def compensate_position_velocity_only(
    q_des_rad: float,
    dq_des_rad_s: float,
    config: FrictionCompensationConfig,
) -> FrictionCompensationResult:
    """
    Open-loop friction compensation for trajectory generation.

    No measured q_actual is available here, so q_actual is intentionally
    set equal to q_des. Compensation therefore depends only on desired
    motion velocity and remains zero around commanded hold.
    """

    return compensate_position(
        q_des_rad=q_des_rad,
        dq_des_rad_s=dq_des_rad_s,
        q_actual_rad=q_des_rad,
        config=config,
    )
