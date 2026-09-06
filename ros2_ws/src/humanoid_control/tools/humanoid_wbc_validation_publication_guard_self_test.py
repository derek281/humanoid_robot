#!/usr/bin/env python3

from humanoid_control.humanoid_wbc_validation_publication_guard import (
    HumanoidWbcValidationPublicationGuard,
)


def expect(
    condition,
    description,
):

    if not condition:
        raise AssertionError(
            description
        )

    print(
        "PASS:",
        description,
    )


guard = (
    HumanoidWbcValidationPublicationGuard()
)


BASE = {
    "simulation_only": True,
    "validation_publication_enabled": True,
    "production_streaming_enabled": False,
    "controller_ready": True,
    "transport_allowed": True,
    "trajectory_valid": True,
}


print(
    "============================================================"
)
print(
    "HUMANOID WBC VALIDATION PUBLICATION GUARD SELF-TEST"
)
print(
    "Layer 05-05.12"
)
print(
    "============================================================"
)


decision = guard.evaluate(
    **BASE
)

expect(
    decision.allowed,
    "all validation publication gates permit publication",
)

expect(
    decision.status
    == "VALIDATION_PUBLICATION_ALLOWED",
    "healthy decision reports validation publication allowed",
)


cases = (
    (
        "simulation_only",
        False,
        "NOT_SIMULATION_ONLY",
    ),
    (
        "validation_publication_enabled",
        False,
        "VALIDATION_PUBLICATION_DISABLED",
    ),
    (
        "production_streaming_enabled",
        True,
        "PRODUCTION_STREAMING_CONFLICT",
    ),
    (
        "controller_ready",
        False,
        "CONTROLLER_NOT_READY",
    ),
    (
        "transport_allowed",
        False,
        "WBC_TRANSPORT_NOT_AUTHORIZED",
    ),
    (
        "trajectory_valid",
        False,
        "TRAJECTORY_INVALID",
    ),
)


for (
    field,
    value,
    expected_status,
) in cases:

    arguments = dict(
        BASE
    )

    arguments[field] = value

    decision = guard.evaluate(
        **arguments
    )

    expect(
        not decision.allowed,
        f"{field} failure blocks publication",
    )

    expect(
        decision.status
        == expected_status,
        f"{field} produces {expected_status}",
    )


#
# Explicitly prove internal WBC authorization by itself does
# not publish if validation publication is disabled.
#
arguments = dict(
    BASE
)

arguments[
    "validation_publication_enabled"
] = False

arguments[
    "transport_allowed"
] = True

decision = guard.evaluate(
    **arguments
)

expect(
    not decision.allowed,
    "internal WBC authority alone cannot enable actuator publication",
)


#
# Explicitly prove validation enable cannot bypass transport
# authority.
#
arguments = dict(
    BASE
)

arguments[
    "validation_publication_enabled"
] = True

arguments[
    "transport_allowed"
] = False

decision = guard.evaluate(
    **arguments
)

expect(
    not decision.allowed,
    "validation enable cannot bypass WBC transport supervisor",
)


print()
print(
    "============================================================"
)
print(
    "05-05.12 VALIDATION PUBLICATION GUARD: PASS"
)
print(
    "============================================================"
)
print(
    "simulation-only runtime : REQUIRED"
)
print(
    "explicit enable         : REQUIRED"
)
print(
    "production streaming    : FORBIDDEN"
)
print(
    "controller ready        : REQUIRED"
)
print(
    "WBC transport authority : REQUIRED"
)
print(
    "trajectory valid        : REQUIRED"
)
print(
    "controller activation   : NONE"
)
print(
    "ROS publisher           : NONE"
)
