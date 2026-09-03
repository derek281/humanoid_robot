"""Joint-limit source separation.

The dashboard currently has two conceptually different sources:

1. simulation
   - software command limits
   - available now
   - validated only for dashboard simulation

2. physical
   - real robot/mechanical/controller limits
   - NOT yet populated
   - NOT yet validated

The physical source must not become active until actual robot,
actuator, controller, and mechanical limits are established.
"""

from dataclasses import asdict, dataclass

from .joint_limits import (
    JOINT_LIMITS,
    JOINT_NAMES,
)


SIMULATION_SOURCE = "simulation"
PHYSICAL_SOURCE = "physical"


@dataclass(frozen=True)
class PhysicalJointLimits:
    name: str

    # Real mechanical position limits.
    q_min: float | None = None
    q_max: float | None = None

    # Real velocity and torque limits.
    dq_max: float | None = None
    tau_max: float | None = None

    # Real controller gain/feed-forward limits.
    kp_min: float | None = None
    kp_max: float | None = None
    kd_min: float | None = None
    kd_max: float | None = None
    tau_ff_min: float | None = None
    tau_ff_max: float | None = None

    # Physical values require evidence and validation before use.
    validated: bool = False
    evidence: str | None = None


PHYSICAL_JOINT_LIMITS = {
    name: PhysicalJointLimits(name=name)
    for name in JOINT_NAMES
}


def physical_joint_record_complete(
    record: PhysicalJointLimits,
) -> bool:
    """Return True only if all required physical limits exist."""

    required = (
        record.q_min,
        record.q_max,
        record.dq_max,
        record.tau_max,
        record.kp_min,
        record.kp_max,
        record.kd_min,
        record.kd_max,
        record.tau_ff_min,
        record.tau_ff_max,
    )

    return all(
        value is not None
        for value in required
    )


def physical_joint_ready(
    record: PhysicalJointLimits,
) -> bool:
    """Physical joint is usable only when complete and validated."""

    return (
        record.validated
        and physical_joint_record_complete(record)
        and bool(record.evidence)
    )


def physical_limits_ready() -> bool:
    """Return True only if all 20 physical joint records are ready."""

    return (
        len(PHYSICAL_JOINT_LIMITS) == len(JOINT_NAMES)
        and all(
            physical_joint_ready(record)
            for record in PHYSICAL_JOINT_LIMITS.values()
        )
    )


def physical_ready_count() -> int:
    return sum(
        1
        for record in PHYSICAL_JOINT_LIMITS.values()
        if physical_joint_ready(record)
    )


def resolve_limit_source(
    requested_source: str,
) -> tuple[bool, str]:
    """Validate whether a requested limit source may be used."""

    source = requested_source.strip().lower()

    if source == SIMULATION_SOURCE:
        return (
            True,
            "simulation joint-limit source available",
        )

    if source == PHYSICAL_SOURCE:
        if not physical_limits_ready():
            return (
                False,
                (
                    "physical joint-limit source is not validated; "
                    "physical limits cannot be activated"
                ),
            )

        return (
            True,
            "physical joint-limit source validated",
        )

    return (
        False,
        f"unsupported joint-limit source: {requested_source}",
    )


def joint_limit_source_payload() -> dict:
    """Return high-level source status for the dashboard."""

    physical_count = physical_ready_count()

    return {
        "active_source": SIMULATION_SOURCE,

        "simulation": {
            "available": True,
            "validated_for_simulation": True,
            "joint_count": len(JOINT_LIMITS),
            "physical_safety_validated": False,
        },

        "physical": {
            "available": True,
            "validated": physical_limits_ready(),
            "joint_count": len(PHYSICAL_JOINT_LIMITS),
            "ready_joint_count": physical_count,
            "pending_joint_count": (
                len(PHYSICAL_JOINT_LIMITS)
                - physical_count
            ),
        },

        "physical_activation_allowed": (
            physical_limits_ready()
        ),

        "warning": (
            "simulation limits are not physical safety limits; "
            "physical joint limits remain pending"
        ),
    }


def physical_limits_payload() -> list[dict]:
    """JSON-compatible physical-limit placeholders."""

    return [
        asdict(PHYSICAL_JOINT_LIMITS[name])
        for name in JOINT_NAMES
    ]
