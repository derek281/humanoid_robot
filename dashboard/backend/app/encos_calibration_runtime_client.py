#!/usr/bin/env python3

from __future__ import annotations

import argparse
import json
import math
import sys
from typing import Any, Iterable

import rclpy

from rclpy.context import Context
from rclpy.node import Node

from encos_calibration_msgs.srv import (
    ApplyCalibrationStep,
    EndCalibrationSession,
    GetCalibrationDatabase,
    StartCalibrationSession,
)


SERVICE_TIMEOUT_SEC = 5.0


class CalibrationClientError(RuntimeError):

    def __init__(
        self,
        code: str,
        message: str,
    ) -> None:

        super().__init__(message)

        self.code = code
        self.message = message


def _message_fields(
    message: Any,
) -> Iterable[str]:

    getter = getattr(
        message,
        "get_fields_and_field_types",
        None,
    )

    if callable(getter):
        return getter().keys()

    return []


def _find_joint_record(
    database: Any,
    joint_name: str,
) -> Any | None:

    # Keep this independent of the exact CalibrationDatabaseState
    # sequence-field name. Search every ROS message sequence for
    # objects exposing joint_name.

    for field_name in _message_fields(database):

        value = getattr(
            database,
            field_name,
            None,
        )

        if not isinstance(
            value,
            (list, tuple),
        ):
            continue

        for item in value:

            if (
                getattr(
                    item,
                    "joint_name",
                    None,
                )
                == joint_name
            ):
                return item

    return None


class AuthoritativeCalibrationClient:

    def __init__(self) -> None:

        self.context = Context()

        rclpy.init(
            args=None,
            context=self.context,
        )

        self.node = Node(
            "dashboard_encos_calibration_service_client",
            context=self.context,
        )

        self.database_client = (
            self.node.create_client(
                GetCalibrationDatabase,
                "/humanoid/calibration/get_database",
            )
        )

        self.start_client = (
            self.node.create_client(
                StartCalibrationSession,
                "/humanoid/calibration/session/start",
            )
        )

        self.apply_client = (
            self.node.create_client(
                ApplyCalibrationStep,
                "/humanoid/calibration/apply_step",
            )
        )

        self.end_client = (
            self.node.create_client(
                EndCalibrationSession,
                "/humanoid/calibration/session/end",
            )
        )

    def close(self) -> None:

        try:
            self.node.destroy_node()
        finally:

            if self.context.ok():
                self.context.shutdown()

    def _call(
        self,
        client: Any,
        request: Any,
        service_name: str,
    ) -> Any:

        if not client.wait_for_service(
            timeout_sec=SERVICE_TIMEOUT_SEC
        ):
            raise CalibrationClientError(
                "CALIBRATION_SERVICE_UNAVAILABLE",
                (
                    "Calibration service unavailable: "
                    + service_name
                ),
            )

        future = client.call_async(
            request
        )

        executor = rclpy.executors.SingleThreadedExecutor(
            context=self.node.context
        )

        executor.add_node(
            self.node
        )

        try:

            executor.spin_until_future_complete(
                future,
                timeout_sec=SERVICE_TIMEOUT_SEC,
            )

        finally:

            executor.remove_node(
                self.node
            )

            executor.shutdown()

        if not future.done():

            raise CalibrationClientError(
                "CALIBRATION_SERVICE_TIMEOUT",
                (
                    "Calibration service timeout: "
                    + service_name
                ),
            )

        exception = future.exception()

        if exception is not None:

            raise CalibrationClientError(
                "CALIBRATION_SERVICE_EXCEPTION",
                (
                    service_name
                    + ": "
                    + str(exception)
                ),
            )

        response = future.result()

        if response is None:

            raise CalibrationClientError(
                "CALIBRATION_EMPTY_RESPONSE",
                (
                    "Empty response from "
                    + service_name
                ),
            )

        return response

    def get_record(
        self,
        joint_name: str,
    ) -> Any:

        response = self._call(
            self.database_client,
            GetCalibrationDatabase.Request(),
            "/humanoid/calibration/get_database",
        )

        if not response.success:

            raise CalibrationClientError(
                "CALIBRATION_DATABASE_REJECTED",
                response.message,
            )

        record = _find_joint_record(
            response.database,
            joint_name,
        )

        if record is None:

            raise CalibrationClientError(
                "CALIBRATION_RECORD_NOT_FOUND",
                (
                    "Authoritative calibration record "
                    "not found for "
                    + joint_name
                ),
            )

        return record

    def start_session(
        self,
        joint_name: str,
        mode: str,
    ) -> str:

        request = (
            StartCalibrationSession.Request()
        )

        request.requested_mode = mode
        request.requested_joint = joint_name

        response = self._call(
            self.start_client,
            request,
            "/humanoid/calibration/session/start",
        )

        if not response.success:

            raise CalibrationClientError(
                "CALIBRATION_SESSION_START_REJECTED",
                response.message,
            )

        if not response.session_id:

            raise CalibrationClientError(
                "CALIBRATION_SESSION_ID_EMPTY",
                "Calibration runtime returned empty session ID",
            )

        return response.session_id

    def end_session(
        self,
        session_id: str,
    ) -> dict[str, Any]:

        request = (
            EndCalibrationSession.Request()
        )

        request.session_id = session_id

        # Successful runtime mutations are already persisted atomically.
        request.save_before_close = False

        response = self._call(
            self.end_client,
            request,
            "/humanoid/calibration/session/end",
        )

        return {
            "success": bool(
                response.success
            ),
            "saved": bool(
                response.saved
            ),
            "final_state": str(
                response.final_state
            ),
            "message": str(
                response.message
            ),
        }

    def calibrate_zero(
        self,
        joint_name: str,
        measured_motor_position_rad: float,
        selected_direction: int | None = None,
    ) -> dict[str, Any]:

        if not math.isfinite(
            measured_motor_position_rad
        ):
            raise CalibrationClientError(
                "RAW_POSITION_NOT_FINITE",
                "Raw motor position must be finite",
            )

        record_before = self.get_record(
            joint_name
        )

        if selected_direction is not None:
            if selected_direction not in (-1, 1):
                raise CalibrationClientError("INVALID_SELECTED_DIRECTION", "Direction must be +1 or -1")
            allowed_states = ("MAPPED", "DIRECTION_CALIBRATED", "ZERO_CALIBRATED")
        else:
            if not record_before.direction_sign_known:
                raise CalibrationClientError(
                    "DIRECTION_NOT_CALIBRATED", joint_name + " direction calibration is required before Set Zero")
            if int(record_before.direction_sign) not in (-1, 1):
                raise CalibrationClientError("INVALID_AUTHORITATIVE_DIRECTION", "Invalid runtime direction")
            allowed_states = ("DIRECTION_CALIBRATED", "ZERO_CALIBRATED")
        if str(record_before.calibration_state) not in allowed_states:
            raise CalibrationClientError(
                "ZERO_PRECONDITION_FAILED", "Set Zero requires " + ", ".join(allowed_states) +
                "; current state=" + str(record_before.calibration_state))

        bus_name = (
            str(record_before.bus_name)
            if record_before.bus_name_known
            else ""
        )

        # CalibrationSessionManager supports VIRTUAL/HARDWARE.
        #
        # Current VCAN authoritative records use:
        #   virtual_can0
        #   virtual_can1
        #
        # Physical mapped records use the hardware identity and
        # therefore select HARDWARE.
        session_mode = (
            "VIRTUAL"
            if bus_name.startswith("virtual_")
            else "HARDWARE"
        )

        session_id = ""

        apply_response = None
        end_result = None

        try:

            session_id = self.start_session(
                joint_name,
                session_mode,
            )

            request = (
                ApplyCalibrationStep.Request()
            )

            request.session_id = session_id
            request.operation = (
                "SET_DIRECTION_AND_ZERO" if selected_direction is not None else "CALIBRATE_ZERO"
            )
            request.joint_name = joint_name

            # SET_DIRECTION_AND_ZERO carries an explicit operator sign in the
            # existing reference array, not fabricated motion samples.
            request.bus_name_known = False
            request.bus_name = ""

            request.motor_id_known = False
            request.motor_id = 0

            request.ros_reference_deltas = (
                [float(selected_direction)] if selected_direction is not None else []
            )
            request.motor_position_deltas = []

            request.measured_motor_position_known = True
            request.measured_motor_position_rad = (
                float(
                    measured_motor_position_rad
                )
            )

            request.desired_ros_reference_known = True

            # SET ZERO means current physical position corresponds
            # to ROS zero.
            request.desired_ros_reference_rad = 0.0

            request.lower_margin_known = False
            request.lower_margin_rad = 0.0

            request.upper_margin_known = False
            request.upper_margin_rad = 0.0

            apply_response = self._call(
                self.apply_client,
                request,
                "/humanoid/calibration/apply_step",
            )

            if not apply_response.accepted:

                raise CalibrationClientError(
                    "CALIBRATE_ZERO_REJECTED",
                    apply_response.message,
                )

            if (
                str(
                    apply_response.current_state
                )
                != "ZERO_CALIBRATED"
            ):
                raise CalibrationClientError(
                    "CALIBRATE_ZERO_STATE_MISMATCH",
                    (
                        "CALIBRATE_ZERO accepted but current_state="
                        + str(
                            apply_response.current_state
                        )
                    ),
                )

            result_record = (
                apply_response.joint_record
            )

            if not (
                result_record.encoder_zero_known
                and result_record.ros_zero_known
                and result_record.zero_offset_known
            ):
                raise CalibrationClientError(
                    "ZERO_RECORD_INCOMPLETE",
                    (
                        "ZERO_CALIBRATED record is missing "
                        "encoder_zero/ros_zero/zero_offset"
                    ),
                )

            result = {
                "ok": True,
                "joint_name": joint_name,
                "session_mode": session_mode,
                "session_id": session_id,
                "previous_state": str(
                    apply_response.previous_state
                ),
                "current_state": str(
                    apply_response.current_state
                ),
                "message": str(
                    apply_response.message
                ),
                "direction_sign_known": bool(
                    result_record.direction_sign_known
                ),
                "direction_sign": int(
                    result_record.direction_sign
                ),
                "encoder_zero_known": bool(
                    result_record.encoder_zero_known
                ),
                "encoder_zero": float(
                    result_record.encoder_zero
                ),
                "ros_zero_known": bool(
                    result_record.ros_zero_known
                ),
                "ros_zero": float(
                    result_record.ros_zero
                ),
                "zero_offset_known": bool(
                    result_record.zero_offset_known
                ),
                "zero_offset": float(
                    result_record.zero_offset
                ),
                "calibration_state": str(
                    result_record.calibration_state
                ),
                "mapping_status": str(
                    result_record.mapping_status
                ),
                "bus_name": str(
                    result_record.bus_name
                ),
                "motor_id": int(
                    result_record.motor_id
                ),
            }

        finally:

            if session_id:

                try:

                    end_result = (
                        self.end_session(
                            session_id
                        )
                    )

                except Exception as exc:

                    end_result = {
                        "success": False,
                        "saved": False,
                        "final_state": "",
                        "message": (
                            "session close failed: "
                            + str(exc)
                        ),
                    }

        if apply_response is None:
            raise CalibrationClientError(
                "CALIBRATE_ZERO_NO_RESPONSE",
                "No CALIBRATE_ZERO response",
            )

        result["session_end"] = end_result

        if not (
            isinstance(end_result, dict)
            and end_result.get("success") is True
        ):
            raise CalibrationClientError(
                "CALIBRATION_SESSION_CLOSE_FAILED",
                str(end_result),
            )

        return result


def _emit(
    payload: dict[str, Any],
) -> None:

    print(
        json.dumps(
            payload,
            separators=(",", ":"),
            sort_keys=True,
        )
    )


def main() -> int:

    parser = argparse.ArgumentParser()

    subparsers = parser.add_subparsers(
        dest="command",
        required=True,
    )

    set_zero = subparsers.add_parser(
        "set-zero"
    )

    set_zero.add_argument(
        "--joint",
        required=True,
    )

    set_zero.add_argument(
        "--raw-position-rad",
        required=True,
        type=float,
    )

    set_zero.add_argument("--direction", type=int, choices=(-1, 1))

    args = parser.parse_args()

    client = None

    try:

        client = (
            AuthoritativeCalibrationClient()
        )

        if args.command == "set-zero":

            result = client.calibrate_zero(
                args.joint,
                args.raw_position_rad,
                args.direction,
            )

            _emit(result)

            return 0

        raise CalibrationClientError(
            "UNSUPPORTED_COMMAND",
            args.command,
        )

    except CalibrationClientError as exc:

        _emit(
            {
                "ok": False,
                "code": exc.code,
                "message": exc.message,
            }
        )

        return 2

    except Exception as exc:

        import traceback

        traceback.print_exc()

        _emit(
            {
                "ok": False,
                "code": "CALIBRATION_CLIENT_EXCEPTION",
                "message": (
                    type(exc).__name__
                    + ": "
                    + str(exc)
                ),
            }
        )

        return 3

    finally:

        if client is not None:

            try:
                client.close()
            except Exception:
                pass


if __name__ == "__main__":
    sys.exit(main())



if rclpy.ok():
    rclpy.shutdown()

