#!/usr/bin/env python3

from humanoid_control.humanoid_wbc_controller_readiness import (
    HumanoidWbcControllerReadiness,
)


def expect(
    condition,
    message,
):

    if not condition:
        raise AssertionError(
            message
        )

    print(
        "PASS:",
        message,
    )


print(
    "============================================================"
)

print(
    "HUMANOID WBC CONTROLLER READINESS SELF-TEST"
)

print(
    "Layer 05-05.12"
)

print(
    "============================================================"
)


authority = HumanoidWbcControllerReadiness(
    controller_name=(
        "position_trajectory_controller"
    ),
    status_timeout_sec=1.0,
)


decision = authority.evaluate(
    now_sec=0.0
)

expect(
    not decision.controller_ready,
    "startup without controller_manager data fails closed",
)


authority.update(
    controllers=[
        (
            "joint_state_broadcaster",
            "active",
        ),
        (
            "position_trajectory_controller",
            "inactive",
        ),
    ],
    receive_time_sec=1.0,
)

decision = authority.evaluate(
    now_sec=1.1
)

expect(
    not decision.controller_ready,
    "inactive position controller is NOT ready",
)

expect(
    decision.controller_state == "inactive",
    "inactive controller state is preserved",
)


authority.update(
    controllers=[
        (
            "joint_state_broadcaster",
            "active",
        ),
        (
            "position_trajectory_controller",
            "active",
        ),
    ],
    receive_time_sec=2.0,
)

decision = authority.evaluate(
    now_sec=2.1
)

expect(
    decision.controller_ready,
    "active position controller is ready",
)

expect(
    decision.reason == "READY",
    "active controller produces READY",
)


authority.update(
    controllers=[
        (
            "joint_state_broadcaster",
            "active",
        ),
    ],
    receive_time_sec=3.0,
)

decision = authority.evaluate(
    now_sec=3.1
)

expect(
    not decision.controller_ready,
    "missing position controller fails closed",
)


authority.update(
    controllers=[
        (
            "position_trajectory_controller",
            "active",
        ),
    ],
    receive_time_sec=4.0,
)

decision = authority.evaluate(
    now_sec=5.5
)

expect(
    not decision.controller_ready,
    "stale controller_manager status fails closed",
)


print()
print(
    "============================================================"
)

print(
    "05-05.12 CONTROLLER READINESS AUTHORITY: PASS"
)

print(
    "============================================================"
)

print(
    "required state       : active"
)

print(
    "inactive accepted    : NO"
)

print(
    "missing accepted     : NO"
)

print(
    "stale accepted       : NO"
)

print(
    "controller activation: NONE"
)

print(
    "actuator publication : NONE"
)
