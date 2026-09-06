#!/usr/bin/env python3

import json

from humanoid_control.humanoid_wbc_safety_authority import (
    HumanoidWbcSafetyAuthority,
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


def make_gate(
    *,
    effort_passed=None,
    thermal_passed=True,
    fault_latched=False,
    aggregate=False,
):

    results = {
        "synchronized_state": {
            "passed": True,
            "reasons": [],
        },
        "power_state": {
            "passed": True,
            "reasons": [],
        },
        "joint_limit_status": {
            "passed": True,
            "reasons": [],
        },
        "thermal_status": {
            "passed": thermal_passed,
            "reasons": (
                []
                if thermal_passed
                else ["TEST_THERMAL_FAULT"]
            ),
        },
        "estop_status": {
            "passed": True,
            "reasons": [],
        },
    }

    if effort_passed is not None:

        results[
            "effort_limit_status"
        ] = {
            "passed": effort_passed,
            "reasons": (
                []
                if effort_passed
                else ["RECEIVE_TIMEOUT"]
            ),
        }


    return {
        "authorization_preconditions_met":
            aggregate,

        "candidate_ready_for_authorization":
            False,

        "command_authorized":
            False,

        "fault_latched":
            fault_latched,

        "state_gate_results":
            results,
    }


def make_estop(
    *,
    clear=True,
):

    return {
        "passes_estop_gate":
            clear,

        "estop_status_name":
            (
                "CLEAR"
                if clear
                else "ACTIVE"
            ),
    }


print(
    "============================================================"
)

print(
    "HUMANOID WBC POSITION-MODE SAFETY AUTHORITY SELF-TEST"
)

print(
    "Layer 05-05.12"
)

print(
    "============================================================"
)


authority = HumanoidWbcSafetyAuthority(
    command_gate_timeout_sec=1.0,
    estop_status_timeout_sec=1.0,
)


decision = authority.evaluate(
    now_sec=0.0
)

expect(
    not decision.layer04_motion_permitted,
    "startup without safety data fails closed",
)


# ------------------------------------------------------------
# Healthy five position-mode gates.
# Legacy aggregate deliberately FALSE.
# effort_limit_status deliberately ABSENT.
# ------------------------------------------------------------

authority.update_command_gate_status(
    json_text=json.dumps(
        make_gate(
            effort_passed=None,
            aggregate=False,
        )
    ),
    receive_time_sec=1.0,
)

authority.update_estop_status(
    json_text=json.dumps(
        make_estop(
            clear=True
        )
    ),
    receive_time_sec=1.0,
)

decision = authority.evaluate(
    now_sec=1.1
)

expect(
    decision.layer04_motion_permitted,
    "five developed position-mode safety gates permit motion",
)

expect(
    decision.estop_clear,
    "developed E-stop CLEAR passes independently",
)

expect(
    decision.reason == "READY",
    "healthy position-mode safety produces READY",
)

expect(
    decision.layer04_motion_permitted,
    "legacy aggregate authorization is not WBC authority",
)


# ------------------------------------------------------------
# Explicit failed effort gate must still NOT block position mode.
# ------------------------------------------------------------

authority.update_command_gate_status(
    json_text=json.dumps(
        make_gate(
            effort_passed=False,
            aggregate=False,
        )
    ),
    receive_time_sec=2.0,
)

authority.update_estop_status(
    json_text=json.dumps(
        make_estop(
            clear=True
        )
    ),
    receive_time_sec=2.0,
)

decision = authority.evaluate(
    now_sec=2.1
)

expect(
    decision.layer04_motion_permitted,
    "failed effort_limit_status is ignored in WBC position mode",
)

expect(
    decision.reason == "READY",
    "position mode remains READY without effort-limit permission",
)


# ------------------------------------------------------------
# Real position-mode safety failure still blocks.
# ------------------------------------------------------------

authority.update_command_gate_status(
    json_text=json.dumps(
        make_gate(
            effort_passed=False,
            thermal_passed=False,
            aggregate=False,
        )
    ),
    receive_time_sec=3.0,
)

decision = authority.evaluate(
    now_sec=3.1
)

expect(
    not decision.layer04_motion_permitted,
    "failed thermal gate removes position-mode motion permission",
)


# ------------------------------------------------------------
# Safety fault latch remains authoritative.
# ------------------------------------------------------------

authority.update_command_gate_status(
    json_text=json.dumps(
        make_gate(
            effort_passed=None,
            fault_latched=True,
            aggregate=False,
        )
    ),
    receive_time_sec=4.0,
)

decision = authority.evaluate(
    now_sec=4.1
)

expect(
    not decision.layer04_motion_permitted,
    "developed safety fault latch removes motion permission",
)


# ------------------------------------------------------------
# Active E-stop independently denies.
# ------------------------------------------------------------

authority.update_command_gate_status(
    json_text=json.dumps(
        make_gate(
            effort_passed=None,
            aggregate=False,
        )
    ),
    receive_time_sec=5.0,
)

authority.update_estop_status(
    json_text=json.dumps(
        make_estop(
            clear=False
        )
    ),
    receive_time_sec=5.0,
)

decision = authority.evaluate(
    now_sec=5.1
)

expect(
    decision.layer04_motion_permitted,
    "non-E-stop position safety remains permitted",
)

expect(
    not decision.estop_clear,
    "active E-stop removes E-stop-clear authority",
)


# ------------------------------------------------------------
# Malformed data.
# ------------------------------------------------------------

authority.update_command_gate_status(
    json_text="{not-json",
    receive_time_sec=6.0,
)

decision = authority.evaluate(
    now_sec=6.1
)

expect(
    not decision.layer04_motion_permitted,
    "malformed developed safety status fails closed",
)


# ------------------------------------------------------------
# Stale data.
# ------------------------------------------------------------

authority.update_command_gate_status(
    json_text=json.dumps(
        make_gate()
    ),
    receive_time_sec=7.0,
)

authority.update_estop_status(
    json_text=json.dumps(
        make_estop()
    ),
    receive_time_sec=7.0,
)

decision = authority.evaluate(
    now_sec=8.5
)

expect(
    not decision.layer04_motion_permitted,
    "stale developed safety data fails closed",
)


print()
print(
    "============================================================"
)

print(
    "05-05.12 WBC POSITION-MODE SAFETY AUTHORITY: PASS"
)

print(
    "============================================================"
)

print(
    "required state gates : 5"
)

print(
    "synchronized state   : REQUIRED"
)

print(
    "power state          : REQUIRED"
)

print(
    "joint limits         : REQUIRED"
)

print(
    "thermal safety       : REQUIRED"
)

print(
    "E-stop safety        : REQUIRED"
)

print(
    "effort-limit gate    : NOT REQUIRED"
)

print(
    "legacy candidate     : NOT REQUIRED"
)

print(
    "legacy command auth  : NOT REQUIRED"
)

print(
    "stale-data reuse     : NONE"
)

print(
    "controller activation: NONE"
)

print(
    "actuator publication : NONE"
)
