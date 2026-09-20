#!/usr/bin/env python3

from __future__ import annotations

import json
import time

import rclpy
from rclpy.node import Node

from diagnostic_msgs.msg import DiagnosticArray
from std_msgs.msg import String

from encos_calibration_msgs.msg import (
    CalibrationDatabaseState,
    CalibrationEvent,
    CalibrationStatus,
)

from encos_calibration_msgs.srv import (
    ApplyCalibrationStep,
    EndCalibrationSession,
    GetCalibrationDatabase,
    GetCalibrationStatus,
    StartCalibrationSession,
)


class IntegrationClient(Node):

    def __init__(self):
        super().__init__(
            "layer09_10_38_integration_client"
        )

        self.failures = []

        self.runtime_status_msg = None
        self.database_msg = None
        self.event_msg = None
        self.supervisor_msg = None

        # /diagnostics is shared by many robot nodes.
        # Keep the calibration-owned DiagnosticArray separately.
        self.calibration_diagnostics_msg = None
        self.all_diagnostic_arrays_seen = 0

        self.create_subscription(
            CalibrationStatus,
            "/humanoid/calibration/status",
            self._on_status,
            10,
        )

        self.create_subscription(
            CalibrationDatabaseState,
            "/humanoid/calibration/database",
            self._on_database,
            10,
        )

        self.create_subscription(
            CalibrationEvent,
            "/humanoid/calibration/event",
            self._on_event,
            10,
        )

        self.create_subscription(
            String,
            "/humanoid/calibration/supervisor_status",
            self._on_supervisor,
            10,
        )

        self.create_subscription(
            DiagnosticArray,
            "/diagnostics",
            self._on_diagnostics,
            10,
        )

        self.get_status = self.create_client(
            GetCalibrationStatus,
            "/humanoid/calibration/get_status",
        )

        self.get_database = self.create_client(
            GetCalibrationDatabase,
            "/humanoid/calibration/get_database",
        )

        self.start_session = self.create_client(
            StartCalibrationSession,
            "/humanoid/calibration/session/start",
        )

        self.end_session = self.create_client(
            EndCalibrationSession,
            "/humanoid/calibration/session/end",
        )

        self.apply_step = self.create_client(
            ApplyCalibrationStep,
            "/humanoid/calibration/apply_step",
        )

    def _on_status(self, message):
        self.runtime_status_msg = message

    def _on_database(self, message):
        self.database_msg = message

    def _on_event(self, message):
        self.event_msg = message

    def _on_supervisor(self, message):
        self.supervisor_msg = message

    @staticmethod
    def _looks_like_calibration_diagnostics(message):
        statuses = list(
            getattr(
                message,
                "status",
                [],
            )
        )

        if len(statuses) < 5:
            return False

        searchable = []

        for status in statuses:
            searchable.append(
                str(
                    getattr(
                        status,
                        "name",
                        "",
                    )
                )
            )

            searchable.append(
                str(
                    getattr(
                        status,
                        "hardware_id",
                        "",
                    )
                )
            )

            searchable.append(
                str(
                    getattr(
                        status,
                        "message",
                        "",
                    )
                )
            )

            for value in getattr(
                status,
                "values",
                [],
            ):
                searchable.append(
                    str(
                        getattr(
                            value,
                            "key",
                            "",
                        )
                    )
                )

                searchable.append(
                    str(
                        getattr(
                            value,
                            "value",
                            "",
                        )
                    )
                )

        text = " ".join(
            searchable
        ).lower()

        # The calibration diagnostics array contains the
        # authorization-policy entry and reports JOINT_LIMIT_ONLY.
        return (
            "joint_limit_only"
            in text
            or
            "encos_calibration"
            in text
            or
            "calibration supervisor"
            in text
        )

    def _on_diagnostics(self, message):
        self.all_diagnostic_arrays_seen += 1

        if self._looks_like_calibration_diagnostics(
            message
        ):
            self.calibration_diagnostics_msg = (
                message
            )

    def check(self, condition, message):
        if condition:
            print(
                "PASS:",
                message,
            )
        else:
            print(
                "FAIL:",
                message,
            )

            self.failures.append(
                message
            )

    def spin_until(
        self,
        predicate,
        timeout=8.0,
    ):
        deadline = (
            time.monotonic()
            + timeout
        )

        while (
            time.monotonic()
            < deadline
            and rclpy.ok()
        ):
            rclpy.spin_once(
                self,
                timeout_sec=0.1,
            )

            if predicate():
                return True

        return predicate()

    def call(
        self,
        client,
        request,
        label,
    ):
        available = client.wait_for_service(
            timeout_sec=5.0
        )

        self.check(
            available,
            label
            + " service available",
        )

        if not available:
            return None

        future = client.call_async(
            request
        )

        ready = self.spin_until(
            lambda:
                future.done(),
            timeout=6.0,
        )

        self.check(
            ready,
            label
            + " response received",
        )

        if not ready:
            return None

        try:
            return future.result()

        except Exception as exc:
            self.check(
                False,
                label
                + " response exception: "
                + str(exc),
            )

            return None


def set_if(
    obj,
    name,
    value,
):
    if hasattr(
        obj,
        name,
    ):
        setattr(
            obj,
            name,
            value,
        )


def make_step(
    session_id,
    operation,
):
    request = (
        ApplyCalibrationStep.Request()
    )

    request.session_id = (
        session_id
    )

    request.operation = (
        operation
    )

    request.joint_name = (
        "left_knee_joint"
    )

    if operation == "MAP":
        set_if(
            request,
            "bus_name_known",
            True,
        )

        set_if(
            request,
            "bus_name",
            "virtual_can0",
        )

        set_if(
            request,
            "motor_id_known",
            True,
        )

        set_if(
            request,
            "motor_id",
            7,
        )

    elif operation == "CALIBRATE_DIRECTION":
        request.ros_reference_deltas = [
            0.05,
            0.04,
            -0.05,
        ]

        request.motor_position_deltas = [
            0.04,
            0.03,
            -0.04,
        ]

    elif operation == "CALIBRATE_ZERO":
        request.measured_motor_position_known = True
        request.measured_motor_position_rad = 0.25

        request.desired_ros_reference_known = True
        request.desired_ros_reference_rad = 0.0

    elif operation == "CAPTURE_MINIMUM_LIMIT":
        request.measured_motor_position_known = True
        request.measured_motor_position_rad = -0.75

    elif operation == "CAPTURE_MAXIMUM_LIMIT":
        request.measured_motor_position_known = True
        request.measured_motor_position_rad = 1.25

    elif operation == "GENERATE_OPERATING_LIMITS":
        request.lower_margin_known = True
        request.lower_margin_rad = 0.05

        request.upper_margin_known = True
        request.upper_margin_rad = 0.05

    return request


def main():
    rclpy.init()

    node = IntegrationClient()

    try:
        print(
            "============================================================"
        )

        print(
            " LAYER 09-10.38 — LIVE ROS 2 INTEGRATION CLIENT"
        )

        print(
            "============================================================"
        )

        # Supervisor and diagnostics are expected to publish
        # periodically. Runtime status/database may have emitted
        # before this volatile subscriber joined, so those are
        # verified again after live workflow mutations.
        observation_ready = (
            node.spin_until(
                lambda:
                    node.supervisor_msg
                    is not None
                    and
                    node.calibration_diagnostics_msg
                    is not None,
                timeout=12.0,
            )
        )

        node.check(
            observation_ready,
            "supervisor and calibration diagnostics streams received",
        )

        node.check(
            node.all_diagnostic_arrays_seen
            >
            0,
            "/diagnostics traffic received",
        )

        status_response = node.call(
            node.get_status,
            GetCalibrationStatus.Request(),
            "get_status",
        )

        if status_response is not None:
            node.check(
                bool(
                    getattr(
                        status_response,
                        "success",
                        False,
                    )
                ),
                "get_status success=true",
            )

            status = getattr(
                status_response,
                "status",
                None,
            )

            if status is not None:
                node.check(
                    getattr(
                        status,
                        "runtime_active",
                        False,
                    )
                    is True,
                    "runtime_active=true",
                )

                node.check(
                    getattr(
                        status,
                        "command_joint_count",
                        0,
                    )
                    ==
                    23,
                    "runtime command_joint_count=23",
                )

                node.check(
                    getattr(
                        status,
                        "hardware_verified",
                        False,
                    )
                    is False,
                    "runtime hardware_verified=false",
                )

        start = (
            StartCalibrationSession.Request()
        )

        start.requested_mode = (
            "VIRTUAL"
        )

        start.requested_joint = (
            "left_knee_joint"
        )

        start_response = node.call(
            node.start_session,
            start,
            "start_session",
        )

        session_id = ""

        if start_response is not None:
            node.check(
                bool(
                    getattr(
                        start_response,
                        "success",
                        False,
                    )
                ),
                "VIRTUAL pinned session accepted",
            )

            session_id = getattr(
                start_response,
                "session_id",
                "",
            )

            node.check(
                bool(
                    session_id
                ),
                "session ID generated",
            )

            node.check(
                getattr(
                    start_response,
                    "selected_joint",
                    "left_knee_joint",
                )
                ==
                "left_knee_joint",
                "session pinned to left_knee_joint",
            )

        expected_states = [
            (
                "MAP",
                "MAPPED",
            ),
            (
                "CALIBRATE_DIRECTION",
                "DIRECTION_CALIBRATED",
            ),
            (
                "CALIBRATE_ZERO",
                "ZERO_CALIBRATED",
            ),
            (
                "CAPTURE_MINIMUM_LIMIT",
                "MIN_LIMIT_CALIBRATED",
            ),
            (
                "CAPTURE_MAXIMUM_LIMIT",
                "MAX_LIMIT_CALIBRATED",
            ),
            (
                "GENERATE_OPERATING_LIMITS",
                "VALIDATED",
            ),
            (
                "VALIDATE",
                "VERIFIED",
            ),
        ]

        if session_id:
            for operation, expected_state in expected_states:
                response = node.call(
                    node.apply_step,
                    make_step(
                        session_id,
                        operation,
                    ),
                    operation,
                )

                if response is None:
                    continue

                node.check(
                    bool(
                        getattr(
                            response,
                            "accepted",
                            False,
                        )
                    ),
                    operation
                    + " accepted",
                )

                node.check(
                    getattr(
                        response,
                        "current_state",
                        "",
                    )
                    ==
                    expected_state,
                    operation
                    + " state="
                    + expected_state,
                )

        # Workflow mutations must produce fresh topic traffic.
        runtime_topics_after_workflow = (
            node.spin_until(
                lambda:
                    node.runtime_status_msg
                    is not None
                    and
                    node.database_msg
                    is not None,
                timeout=5.0,
            )
        )

        node.check(
            runtime_topics_after_workflow,
            "fresh runtime status/database topic samples received after workflow",
        )

        database_response = node.call(
            node.get_database,
            GetCalibrationDatabase.Request(),
            "get_database",
        )

        if database_response is not None:
            node.check(
                bool(
                    getattr(
                        database_response,
                        "success",
                        False,
                    )
                ),
                "get_database success=true",
            )

            database = getattr(
                database_response,
                "database",
                None,
            )

            if database is not None:
                node.check(
                    getattr(
                        database,
                        "command_joint_count",
                        0,
                    )
                    ==
                    23,
                    "database command_joint_count=23",
                )

                joints = list(
                    getattr(
                        database,
                        "joints",
                        [],
                    )
                )

                node.check(
                    len(
                        joints
                    )
                    ==
                    23,
                    "database record count=23",
                )

                names = [
                    getattr(
                        item,
                        "joint_name",
                        "",
                    )
                    for item
                    in joints
                ]

                node.check(
                    "left_wrist_yaw_joint"
                    not in names,
                    "left state-only wrist excluded",
                )

                node.check(
                    "right_wrist_yaw_joint"
                    not in names,
                    "right state-only wrist excluded",
                )

                selected = next(
                    (
                        item
                        for item
                        in joints
                        if getattr(
                            item,
                            "joint_name",
                            "",
                        )
                        ==
                        "left_knee_joint"
                    ),
                    None,
                )

                node.check(
                    selected
                    is not None,
                    "left_knee_joint database record exists",
                )

                if selected is not None:
                    node.check(
                        getattr(
                            selected,
                            "calibration_state",
                            "",
                        )
                        ==
                        "VERIFIED",
                        "left_knee calibration_state=VERIFIED",
                    )

                    node.check(
                        getattr(
                            selected,
                            "validation_state",
                            "",
                        )
                        ==
                        "VALID",
                        "left_knee validation_state=VALID",
                    )

                    node.check(
                        getattr(
                            selected,
                            "verification_state",
                            "",
                        )
                        ==
                        "VIRTUAL_VERIFIED",
                        "left_knee verification_state=VIRTUAL_VERIFIED",
                    )

                    node.check(
                        getattr(
                            selected,
                            "hardware_verified",
                            False,
                        )
                        is False,
                        "left_knee hardware_verified=false",
                    )

                node.check(
                    getattr(
                        database,
                        "hardware_verified",
                        False,
                    )
                    is False,
                    "database hardware_verified=false",
                )

        node.spin_until(
            lambda:
                node.event_msg
                is not None,
            timeout=3.0,
        )

        node.check(
            node.event_msg
            is not None,
            "runtime calibration event received",
        )

        node.spin_until(
            lambda:
                node.supervisor_msg
                is not None,
            timeout=3.0,
        )

        supervisor_ok = False

        if node.supervisor_msg is not None:
            try:
                payload = json.loads(
                    node.supervisor_msg.data
                )

                flattened = json.dumps(
                    payload,
                    sort_keys=True,
                )

                supervisor_ok = (
                    "HEALTHY"
                    in flattened
                    and
                    "JOINT_LIMIT_ONLY"
                    in flattened
                )

            except Exception:
                supervisor_ok = False

        node.check(
            supervisor_ok,
            "supervisor reports HEALTHY and JOINT_LIMIT_ONLY",
        )

        diagnostic_ready = (
            node.spin_until(
                lambda:
                    node.calibration_diagnostics_msg
                    is not None,
                timeout=5.0,
            )
        )

        node.check(
            diagnostic_ready,
            "calibration-owned DiagnosticArray received from shared /diagnostics",
        )

        calibration_diagnostics = (
            []
            if node.calibration_diagnostics_msg
            is None
            else list(
                node.calibration_diagnostics_msg.status
            )
        )

        node.check(
            len(
                calibration_diagnostics
            )
            >=
            5,
            "at least five calibration diagnostic entries received",
        )

        if calibration_diagnostics:
            text = " ".join(
                (
                    str(
                        getattr(
                            item,
                            "name",
                            "",
                        )
                    )
                    + " "
                    + str(
                        getattr(
                            item,
                            "message",
                            "",
                        )
                    )
                    + " "
                    + " ".join(
                        str(
                            getattr(
                                value,
                                "value",
                                "",
                            )
                        )
                        for value
                        in getattr(
                            item,
                            "values",
                            [],
                        )
                    )
                )
                for item
                in calibration_diagnostics
            )

            node.check(
                "JOINT_LIMIT_ONLY"
                in text,
                "calibration diagnostics report JOINT_LIMIT_ONLY",
            )

        if session_id:
            end = (
                EndCalibrationSession.Request()
            )

            end.session_id = (
                session_id
            )

            end.save_before_close = (
                False
            )

            end_response = node.call(
                node.end_session,
                end,
                "end_session",
            )

            if end_response is not None:
                node.check(
                    bool(
                        getattr(
                            end_response,
                            "success",
                            False,
                        )
                    ),
                    "session closes cleanly",
                )

        print()
        print(
            "============================================================"
        )

        if node.failures:
            print(
                " LAYER 09-10.38 LIVE ROS 2 INTEGRATION: FAIL"
            )

            print(
                "============================================================"
            )

            print(
                "FAILED_CHECKS="
                +
                ",".join(
                    node.failures
                )
            )

            return 1

        print(
            " LAYER 09-10.38 LIVE ROS 2 INTEGRATION: PASS"
        )

        print(
            "============================================================"
        )

        return 0

    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == "__main__":
    raise SystemExit(
        main()
    )
