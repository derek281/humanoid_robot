#!/usr/bin/env python3

"""
Humanoid WBC position-transport supervisor self-test.

Layer 05-05.11.
"""

from pathlib import Path

import yaml

from humanoid_control.wbc_position_transport_supervisor import (
    CommandSource,
    TransportHealth,
    WbcPositionTransportSupervisor,
)


WORKSPACE = Path(
    __file__
).resolve().parents[3]


CONTRACT_PATH = (
    WORKSPACE
    / "src"
    / "humanoid_control"
    / "config"
    / "humanoid_v1_wbc_position_transport_supervisor_contract.yaml"
)


MODULE_PATH = (
    WORKSPACE
    / "src"
    / "humanoid_control"
    / "humanoid_control"
    / "wbc_position_transport_supervisor.py"
)


def expect(
    condition,
    message,
):

    if not condition:
        raise AssertionError(
            message
        )


def healthy(
    **overrides,
):

    values = dict(
        layer04_motion_permitted=True,
        estop_clear=True,
        controller_ready=True,
        synchronized_state_ready=True,
        wbc_supervisor_accepted=True,
        wbc_fault_latched=False,
        integrator_initialized=True,
        reference_valid=True,
        trajectory_valid=True,
        pose_action_active=False,
    )

    values.update(
        overrides
    )

    return TransportHealth(
        **values
    )


def expect_hold(
    decision,
    status,
):

    expect(
        decision.active_source
        == CommandSource.HOLD,
        f"{status}: active source is not HOLD",
    )

    expect(
        decision.wbc_transport_allowed
        is False,
        f"{status}: WBC transport unexpectedly allowed",
    )

    expect(
        decision.hold_required
        is True,
        f"{status}: hold_required not asserted",
    )

    expect(
        decision.status
        == status,
        (
            f"expected status {status}, "
            f"got {decision.status}"
        ),
    )


def main():

    print(
        "============================================================"
    )
    print(
        "HUMANOID WBC POSITION-TRANSPORT SUPERVISOR SELF-TEST"
    )
    print(
        "Layer 05-05.11"
    )
    print(
        "============================================================"
    )


    contract = yaml.safe_load(
        CONTRACT_PATH.read_text(
            encoding="utf-8"
        )
    )[
        "humanoid_wbc_position_transport_supervisor_contract"
    ]


    supervisor = (
        WbcPositionTransportSupervisor()
    )


    # --------------------------------------------------------
    # Safe default.
    # --------------------------------------------------------

    expect(
        supervisor.active_source
        == CommandSource.NONE,
        "initial source must be NONE",
    )

    print(
        "PASS: safe default source = NONE"
    )


    # --------------------------------------------------------
    # NONE -> WBC must first enter HOLD.
    # --------------------------------------------------------

    first = supervisor.evaluate(
        requested_source=CommandSource.WBC,
        health=healthy(),
        wbc_entry_reinitialized=True,
    )

    expect_hold(
        first,
        "WBC_ENTRY_HOLD",
    )

    print(
        "PASS: NONE -> WBC direct entry rejected to HOLD"
    )


    # --------------------------------------------------------
    # HOLD -> WBC still requires fresh integrator reset.
    # --------------------------------------------------------

    no_reset = supervisor.evaluate(
        requested_source=CommandSource.WBC,
        health=healthy(),
        wbc_entry_reinitialized=False,
    )

    expect_hold(
        no_reset,
        "WBC_REINITIALIZATION_REQUIRED",
    )

    print(
        "PASS: WBC entry requires fresh measured-state reset"
    )


    # --------------------------------------------------------
    # Valid WBC entry.
    # --------------------------------------------------------

    entered = supervisor.evaluate(
        requested_source=CommandSource.WBC,
        health=healthy(),
        wbc_entry_reinitialized=True,
    )

    expect(
        entered.active_source
        == CommandSource.WBC,
        "WBC did not become active",
    )

    expect(
        entered.wbc_transport_allowed
        is True,
        "healthy WBC transport not allowed",
    )

    expect(
        entered.status
        == "WBC_TRANSPORT_ALLOWED",
        "unexpected WBC allow status",
    )

    print(
        "PASS: all healthy gates permit WBC transport"
    )


    # --------------------------------------------------------
    # Once active, fresh reinitialization is not needed every
    # cycle.
    # --------------------------------------------------------

    continued = supervisor.evaluate(
        requested_source=CommandSource.WBC,
        health=healthy(),
        wbc_entry_reinitialized=False,
    )

    expect(
        continued.active_source
        == CommandSource.WBC,
        "healthy WBC did not remain active",
    )

    expect(
        continued.wbc_transport_allowed
        is True,
        "healthy continuing WBC cycle denied",
    )

    print(
        "PASS: active WBC continues without repeated reset"
    )


    # --------------------------------------------------------
    # Every common safety gate fails closed.
    # --------------------------------------------------------

    for field, expected_status in (
        (
            "layer04_motion_permitted",
            "LAYER04_MOTION_NOT_PERMITTED",
        ),
        (
            "estop_clear",
            "ESTOP_NOT_CLEAR",
        ),
        (
            "controller_ready",
            "CONTROLLER_NOT_READY",
        ),
    ):

        supervisor.reset()

        supervisor.evaluate(
            requested_source="WBC",
            health=healthy(),
        )

        decision = supervisor.evaluate(
            requested_source="WBC",
            health=healthy(
                **{
                    field: False,
                }
            ),
            wbc_entry_reinitialized=True,
        )

        expect_hold(
            decision,
            expected_status,
        )

    print(
        "PASS: Layer04 / E-stop / controller gates fail closed"
    )


    # --------------------------------------------------------
    # Every WBC-specific gate fails closed.
    # --------------------------------------------------------

    cases = (
        (
            {
                "synchronized_state_ready": False,
            },
            "STATE_NOT_READY",
        ),
        (
            {
                "wbc_supervisor_accepted": False,
            },
            "WBC_NOT_ACCEPTED",
        ),
        (
            {
                "wbc_fault_latched": True,
            },
            "WBC_FAULT_LATCHED",
        ),
        (
            {
                "integrator_initialized": False,
            },
            "INTEGRATOR_NOT_INITIALIZED",
        ),
        (
            {
                "reference_valid": False,
            },
            "REFERENCE_INVALID",
        ),
        (
            {
                "trajectory_valid": False,
            },
            "TRAJECTORY_INVALID",
        ),
    )


    for overrides, expected_status in cases:

        supervisor.reset()

        supervisor.evaluate(
            requested_source="WBC",
            health=healthy(),
        )

        decision = supervisor.evaluate(
            requested_source="WBC",
            health=healthy(
                **overrides
            ),
            wbc_entry_reinitialized=True,
        )

        expect_hold(
            decision,
            expected_status,
        )


    print(
        "PASS: all WBC health/reference gates fail closed"
    )


    # --------------------------------------------------------
    # POSE_ACTION -> WBC requires HOLD.
    # --------------------------------------------------------

    supervisor.reset()

    pose_entry_hold = supervisor.evaluate(
        requested_source="POSE_ACTION",
        health=healthy(),
    )

    expect_hold(
        pose_entry_hold,
        "POSE_ENTRY_HOLD",
    )


    pose_active = supervisor.evaluate(
        requested_source="POSE_ACTION",
        health=healthy(
            pose_action_active=True,
        ),
    )

    expect(
        pose_active.active_source
        == CommandSource.POSE_ACTION,
        "POSE_ACTION did not become source owner",
    )

    expect(
        pose_active.wbc_transport_allowed
        is False,
        "WBC transport allowed during pose ownership",
    )


    switch_to_wbc = supervisor.evaluate(
        requested_source="WBC",
        health=healthy(
            pose_action_active=False,
        ),
        wbc_entry_reinitialized=True,
    )

    expect_hold(
        switch_to_wbc,
        "SOURCE_SWITCH_REQUIRES_HOLD",
    )


    wbc_after_hold = supervisor.evaluate(
        requested_source="WBC",
        health=healthy(),
        wbc_entry_reinitialized=True,
    )

    expect(
        wbc_after_hold.active_source
        == CommandSource.WBC,
        "WBC did not activate after HOLD",
    )

    expect(
        wbc_after_hold.wbc_transport_allowed
        is True,
        "WBC transport denied after valid HOLD transition",
    )

    print(
        "PASS: POSE_ACTION -> HOLD -> WBC arbitration"
    )


    # --------------------------------------------------------
    # WBC -> POSE_ACTION also requires HOLD.
    # --------------------------------------------------------

    to_pose = supervisor.evaluate(
        requested_source="POSE_ACTION",
        health=healthy(),
    )

    expect_hold(
        to_pose,
        "SOURCE_SWITCH_REQUIRES_HOLD",
    )


    pose_after_hold = supervisor.evaluate(
        requested_source="POSE_ACTION",
        health=healthy(
            pose_action_active=True,
        ),
    )

    expect(
        pose_after_hold.active_source
        == CommandSource.POSE_ACTION,
        "POSE_ACTION did not activate after HOLD",
    )

    expect(
        pose_after_hold.wbc_transport_allowed
        is False,
        "WBC transport remained enabled in POSE_ACTION",
    )

    print(
        "PASS: WBC -> HOLD -> POSE_ACTION arbitration"
    )


    # --------------------------------------------------------
    # External source conflict fails closed.
    # --------------------------------------------------------

    supervisor.reset()

    supervisor.evaluate(
        requested_source="WBC",
        health=healthy(),
    )

    supervisor.evaluate(
        requested_source="WBC",
        health=healthy(),
        wbc_entry_reinitialized=True,
    )


    conflict = supervisor.evaluate(
        requested_source="WBC",
        health=healthy(
            pose_action_active=True,
        ),
    )

    expect_hold(
        conflict,
        "POSE_ACTION_CONFLICT",
    )

    print(
        "PASS: simultaneous pose/WBC conflict fails closed"
    )


    # --------------------------------------------------------
    # Valid reference alone cannot grant transport.
    # --------------------------------------------------------

    supervisor.reset()

    valid_but_not_authorized = (
        supervisor.evaluate(
            requested_source="HOLD",
            health=healthy(
                reference_valid=True,
                trajectory_valid=True,
            ),
        )
    )

    expect(
        valid_but_not_authorized.wbc_transport_allowed
        is False,
        "valid reference incorrectly granted authority",
    )

    print(
        "PASS: valid reference != command authority"
    )


    # --------------------------------------------------------
    # Upstream fault clear does not itself bypass entry policy.
    #
    # After a latched fault the upstream supervisor must first
    # be explicitly reset elsewhere. When its latch input later
    # becomes false, this transport supervisor is still in HOLD
    # and still requires fresh WBC entry initialization.
    # --------------------------------------------------------

    supervisor.reset()

    supervisor.evaluate(
        requested_source="WBC",
        health=healthy(),
    )

    supervisor.evaluate(
        requested_source="WBC",
        health=healthy(),
        wbc_entry_reinitialized=True,
    )


    faulted = supervisor.evaluate(
        requested_source="WBC",
        health=healthy(
            wbc_fault_latched=True,
        ),
    )

    expect_hold(
        faulted,
        "WBC_FAULT_LATCHED",
    )


    no_auto_restart = supervisor.evaluate(
        requested_source="WBC",
        health=healthy(
            wbc_fault_latched=False,
        ),
        wbc_entry_reinitialized=False,
    )

    expect_hold(
        no_auto_restart,
        "WBC_REINITIALIZATION_REQUIRED",
    )

    print(
        "PASS: no automatic WBC restart after fault clear"
    )


    # --------------------------------------------------------
    # Explicit local reset.
    # --------------------------------------------------------

    reset_result = supervisor.reset()

    expect(
        reset_result.active_source
        == CommandSource.NONE,
        "local reset did not return to NONE",
    )

    expect(
        reset_result.wbc_transport_allowed
        is False,
        "local reset unexpectedly authorized WBC",
    )

    print(
        "PASS: transport reset returns to NONE"
    )


    # --------------------------------------------------------
    # Contract checks.
    # --------------------------------------------------------

    expect(
        contract[
            "architecture"
        ][
            "upstream_wbc_runtime_supervisor_reused"
        ]
        is True,
        "upstream WBC supervisor not reused",
    )

    expect(
        contract[
            "architecture"
        ][
            "duplicate_qp_fault_state_machine_permitted"
        ]
        is False,
        "duplicate WBC/QP fault state machine permitted",
    )

    expect(
        contract[
            "sources"
        ][
            "hold_required_between_motion_sources"
        ][
            "value"
        ]
        is True,
        "HOLD not required between sources",
    )

    expect(
        contract[
            "runtime"
        ][
            "wbc_trajectory_publication_enabled"
        ][
            "value"
        ]
        is False,
        "WBC publication enabled prematurely",
    )

    expect(
        contract[
            "runtime"
        ][
            "ros_publisher_implemented_in_this_section"
        ][
            "value"
        ]
        is False,
        "ROS publisher unexpectedly enabled",
    )


    authority = contract[
        "control_authority"
    ]

    for key in (
        "may_publish_effort",
        "may_claim_ros2_control",
        "may_activate_controller",
        "may_switch_controller",
        "may_clear_estop",
        "may_reset_upstream_wbc_fault",
        "may_bypass_layer04",
    ):

        expect(
            authority[
                key
            ][
                "value"
            ]
            is False,
            f"forbidden authority enabled: {key}",
        )


    print(
        "PASS: existing WBC fault supervisor remains authoritative"
    )

    print(
        "PASS: production trajectory publication remains disabled"
    )

    print(
        "PASS: no safety/controller reset authority"
    )


    # --------------------------------------------------------
    # Pure logic module: no ROS transport.
    # --------------------------------------------------------

    source = MODULE_PATH.read_text(
        encoding="utf-8"
    )

    for forbidden in (
        "import rclpy",
        "from rclpy",
        "create_publisher(",
        "ActionClient(",
        "trajectory_msgs",
        "control_msgs",
    ):

        expect(
            forbidden not in source,
            (
                "transport supervisor contains "
                f"forbidden runtime transport code: {forbidden}"
            ),
        )


    print(
        "PASS: supervisor is transport-policy logic only"
    )


    print()
    print(
        "============================================================"
    )
    print(
        "LAYER 05-05.11 TRANSPORT SUPERVISOR: PASS"
    )
    print(
        "============================================================"
    )

    print(
        "default source:                 NONE"
    )

    print(
        "motion-source handoff:          VIA HOLD"
    )

    print(
        "WBC entry reinitialization:     REQUIRED"
    )

    print(
        "Layer 04 permission:            REQUIRED"
    )

    print(
        "E-stop clear:                   REQUIRED"
    )

    print(
        "upstream WBC acceptance:        REQUIRED"
    )

    print(
        "pose/WBC simultaneous control:  FORBIDDEN"
    )

    print(
        "automatic WBC restart:          FORBIDDEN"
    )

    print(
        "runtime WBC publication:        DISABLED"
    )

    print(
        "actuator publication:           NONE"
    )

    return 0


if __name__ == "__main__":
    raise SystemExit(
        main()
    )
