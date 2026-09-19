"""Layer 09-10.30 bridge construction/self-test.

No ROS service call is sent.
No motor/action command is possible in this test.
"""

from __future__ import annotations

import json

import rclpy

from encos_calibration_msgs.srv import (
    ApplyCalibrationStep,
)

from humanoid_dashboard_bridge.calibration_dashboard_bridge import (
    CalibrationDashboardBridge,
    SERVICE_SPECS,
    SOCKET_PATH,
)


def require(
    condition: bool,
    message: str,
) -> None:
    if not condition:
        raise AssertionError(
            message
        )

    print(
        "PASS:",
        message,
    )


def main(
    args=None,
):
    rclpy.init(
        args=args
    )

    node = (
        CalibrationDashboardBridge(
            start_socket_server=False
        )
    )

    try:
        require(
            node.service_action_count_for_test()
            == 10,
            "exactly 10 calibration service clients created",
        )

        require(
            node.subscription_count_for_test()
            == 6,
            "exactly 6 calibration observation subscriptions created",
        )

        require(
            len(SERVICE_SPECS)
            == 10,
            "service mapping count = 10",
        )

        require(
            SOCKET_PATH
            ==
            "/tmp/humanoid_dashboard/"
            "calibration_bridge.sock",
            "Unix socket path correct",
        )

        start = node._build_request(
            "start_session",
            {
                "requested_mode":
                    "VIRTUAL",
                "requested_joint":
                    "left_knee_joint",
            },
        )

        require(
            start.requested_mode
            == "VIRTUAL",
            "start-session mode mapped",
        )

        require(
            start.requested_joint
            == "left_knee_joint",
            "start-session joint mapped",
        )

        apply_request = (
            node._build_request(
                "apply_step",
                {
                    "session_id":
                        "cal_session_000001",
                    "operation":
                        "VALIDATE",
                    "joint_name":
                        "left_knee_joint",
                },
            )
        )

        require(
            isinstance(
                apply_request,
                ApplyCalibrationStep.Request,
            ),
            "apply-step request type mapped",
        )

        require(
            apply_request.session_id
            ==
            "cal_session_000001",
            "apply-step session mapped",
        )

        require(
            apply_request.operation
            ==
            "VALIDATE",
            "apply-step operation mapped",
        )

        require(
            apply_request.joint_name
            ==
            "left_knee_joint",
            "apply-step joint mapped",
        )

        restore = node._build_request(
            "restore",
            {
                "session_id":
                    "cal_session_000001",
                "backup_path":
                    "/tmp/test.yaml",
                "create_rollback_point":
                    True,
            },
        )

        require(
            restore.create_rollback_point,
            "restore rollback flag mapped",
        )

        reset = node._build_request(
            "reset_joint",
            {
                "session_id":
                    "cal_session_000001",
                "joint_name":
                    "left_knee_joint",
                "confirm_reset":
                    True,
            },
        )

        require(
            reset.confirm_reset,
            "reset confirmation mapped",
        )

        unknown = (
            node._handle_socket_request(
                {
                    "action":
                        "not_real",
                    "payload": {},
                }
            )
        )

        require(
            unknown["ok"]
            is False,
            "unknown bridge action rejected",
        )

        print(
            "============================================================"
        )

        print(
            " LAYER 09-10.30 DASHBOARD CALIBRATION BRIDGE SELF-TEST: PASS"
        )

        print(
            "============================================================"
        )

    finally:
        node.destroy_node()

        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
