"""Layer 09-10.30 dashboard calibration bridge.

This node provides two functions:

1. Cache calibration observation topics under:
     /tmp/humanoid_dashboard/*.json

2. Expose the ten calibration ROS 2 services to FastAPI through a
   local Unix-domain socket:
     /tmp/humanoid_dashboard/calibration_bridge.sock

No motor, ENCOS, JointTrajectory, or ROS trajectory action interface
is created here.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import socket
import threading
import time
from typing import Any, Dict, Optional, Tuple, Type

import rclpy
from rclpy.node import Node
from rclpy.qos import (
    DurabilityPolicy,
    HistoryPolicy,
    QoSProfile,
    ReliabilityPolicy,
)

from diagnostic_msgs.msg import DiagnosticArray
from std_msgs.msg import String

from encos_calibration_msgs.msg import (
    CalibrationDatabaseState,
    CalibrationEvent,
    CalibrationJointRecord,
    CalibrationStatus,
)

from encos_calibration_msgs.srv import (
    ApplyCalibrationStep,
    CreateCalibrationBackup,
    EndCalibrationSession,
    GetCalibrationDatabase,
    GetCalibrationStatus,
    ResetCalibrationJoint,
    RestoreCalibrationBackup,
    RollbackCalibrationDatabase,
    SaveCalibrationDatabase,
    StartCalibrationSession,
)

from rosidl_runtime_py.convert import message_to_ordereddict


SOCKET_PATH = (
    "/tmp/humanoid_dashboard/"
    "calibration_bridge.sock"
)

SNAPSHOT_ROOT = Path(
    "/tmp/humanoid_dashboard"
)

SERVICE_TIMEOUT_SEC = 5.0


SERVICE_SPECS: Dict[
    str,
    Tuple[str, Type[Any]],
] = {
    "get_status": (
        "/humanoid/calibration/get_status",
        GetCalibrationStatus,
    ),
    "get_database": (
        "/humanoid/calibration/get_database",
        GetCalibrationDatabase,
    ),
    "start_session": (
        "/humanoid/calibration/session/start",
        StartCalibrationSession,
    ),
    "end_session": (
        "/humanoid/calibration/session/end",
        EndCalibrationSession,
    ),
    "apply_step": (
        "/humanoid/calibration/apply_step",
        ApplyCalibrationStep,
    ),
    "save": (
        "/humanoid/calibration/save",
        SaveCalibrationDatabase,
    ),
    "backup": (
        "/humanoid/calibration/backup",
        CreateCalibrationBackup,
    ),
    "restore": (
        "/humanoid/calibration/restore",
        RestoreCalibrationBackup,
    ),
    "rollback": (
        "/humanoid/calibration/rollback",
        RollbackCalibrationDatabase,
    ),
    "reset_joint": (
        "/humanoid/calibration/reset_joint",
        ResetCalibrationJoint,
    ),
}


class CalibrationDashboardBridge(Node):

    def __init__(
        self,
        *,
        start_socket_server: bool = True,
    ):
        super().__init__(
            "dashboard_calibration_bridge"
        )

        SNAPSHOT_ROOT.mkdir(
            parents=True,
            exist_ok=True,
        )

        snapshot_qos = QoSProfile(
            history=HistoryPolicy.KEEP_LAST,
            depth=25,
            reliability=ReliabilityPolicy.RELIABLE,
            durability=DurabilityPolicy.TRANSIENT_LOCAL,
        )

        event_qos = QoSProfile(
            history=HistoryPolicy.KEEP_LAST,
            depth=100,
            reliability=ReliabilityPolicy.RELIABLE,
            durability=DurabilityPolicy.VOLATILE,
        )

        diagnostics_qos = QoSProfile(
            history=HistoryPolicy.KEEP_LAST,
            depth=10,
            reliability=ReliabilityPolicy.RELIABLE,
            durability=DurabilityPolicy.VOLATILE,
        )

        self._calibration_subscriptions = []

        self._calibration_subscriptions.append(
            self.create_subscription(
                CalibrationStatus,
                "/humanoid/calibration/status",
                lambda msg: self._snapshot_message(
                    "calibration_status.json",
                    msg,
                ),
                snapshot_qos,
            )
        )

        self._calibration_subscriptions.append(
            self.create_subscription(
                CalibrationDatabaseState,
                "/humanoid/calibration/database",
                lambda msg: self._snapshot_message(
                    "calibration_database.json",
                    msg,
                ),
                snapshot_qos,
            )
        )

        self._calibration_subscriptions.append(
            self.create_subscription(
                CalibrationJointRecord,
                "/humanoid/calibration/joint_record",
                lambda msg: self._snapshot_message(
                    "calibration_joint_record.json",
                    msg,
                ),
                snapshot_qos,
            )
        )

        self._calibration_subscriptions.append(
            self.create_subscription(
                CalibrationEvent,
                "/humanoid/calibration/event",
                lambda msg: self._snapshot_message(
                    "calibration_event.json",
                    msg,
                ),
                event_qos,
            )
        )

        self._calibration_subscriptions.append(
            self.create_subscription(
                String,
                "/humanoid/calibration/supervisor_status",
                self._supervisor_callback,
                snapshot_qos,
            )
        )

        self._calibration_subscriptions.append(
            self.create_subscription(
                DiagnosticArray,
                "/diagnostics",
                self._diagnostics_callback,
                diagnostics_qos,
            )
        )

        self._service_clients: Dict[str, Any] = {}

        for action, (
            service_name,
            service_type,
        ) in SERVICE_SPECS.items():
            self._service_clients[action] = (
                self.create_client(
                    service_type,
                    service_name,
                )
            )

        self._stop_event = threading.Event()

        self._server_socket: Optional[
            socket.socket
        ] = None

        self._socket_thread: Optional[
            threading.Thread
        ] = None

        if start_socket_server:
            self._socket_thread = (
                threading.Thread(
                    target=self._socket_loop,
                    name=(
                        "dashboard_calibration_"
                        "unix_socket"
                    ),
                    daemon=True,
                )
            )

            self._socket_thread.start()

        self.get_logger().info(
            "Layer 09-10.30 dashboard "
            "calibration bridge initialized"
        )

        self.get_logger().info(
            f"unix_socket={SOCKET_PATH}"
        )

    def service_action_count_for_test(
        self,
    ) -> int:
        return len(
            self._service_clients
        )

    def subscription_count_for_test(
        self,
    ) -> int:
        return len(
            self._calibration_subscriptions
        )

    def _atomic_json_write(
        self,
        filename: str,
        payload: Dict[str, Any],
    ) -> None:
        target = (
            SNAPSHOT_ROOT /
            filename
        )

        temp = target.with_suffix(
            target.suffix + ".tmp"
        )

        envelope = {
            "schema": 1,
            "received_at_unix": time.time(),
            "data": payload,
        }

        temp.write_text(
            json.dumps(
                envelope,
                separators=(",", ":"),
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )

        os.replace(
            temp,
            target,
        )

    def _snapshot_message(
        self,
        filename: str,
        message: Any,
    ) -> None:
        payload = dict(
            message_to_ordereddict(
                message
            )
        )

        self._atomic_json_write(
            filename,
            payload,
        )

    def _supervisor_callback(
        self,
        message: String,
    ) -> None:
        try:
            payload = json.loads(
                message.data
            )
        except Exception:
            payload = {
                "raw": message.data,
                "parse_error": True,
            }

        self._atomic_json_write(
            "calibration_supervisor.json",
            payload,
        )

    def _diagnostics_callback(
        self,
        message: DiagnosticArray,
    ) -> None:
        payload = dict(
            message_to_ordereddict(
                message
            )
        )

        filtered = []

        for status in payload.get(
            "status",
            [],
        ):
            name = str(
                status.get(
                    "name",
                    "",
                )
            )

            if name.startswith(
                "Layer 09-10 / Calibration /"
            ):
                filtered.append(
                    status
                )

        payload["status"] = (
            filtered
        )

        self._atomic_json_write(
            "calibration_diagnostics.json",
            payload,
        )

    @staticmethod
    def _set_if_present(
        request: Any,
        payload: Dict[str, Any],
        field: str,
        default: Any,
    ) -> None:
        if hasattr(
            request,
            field,
        ):
            setattr(
                request,
                field,
                payload.get(
                    field,
                    default,
                ),
            )

    def _build_request(
        self,
        action: str,
        payload: Dict[str, Any],
    ) -> Any:
        if action not in SERVICE_SPECS:
            raise ValueError(
                f"unknown action: {action}"
            )

        service_type = (
            SERVICE_SPECS[
                action
            ][1]
        )

        request = (
            service_type.Request()
        )

        if action == "start_session":
            request.requested_mode = str(
                payload.get(
                    "requested_mode",
                    "",
                )
            )

            request.requested_joint = str(
                payload.get(
                    "requested_joint",
                    "",
                )
            )

        elif action == "end_session":
            request.session_id = str(
                payload.get(
                    "session_id",
                    "",
                )
            )

            request.save_before_close = bool(
                payload.get(
                    "save_before_close",
                    False,
                )
            )

        elif action == "apply_step":
            request.session_id = str(
                payload.get(
                    "session_id",
                    "",
                )
            )

            request.operation = str(
                payload.get(
                    "operation",
                    "",
                )
            )

            request.joint_name = str(
                payload.get(
                    "joint_name",
                    "",
                )
            )

            request.bus_name_known = bool(
                payload.get(
                    "bus_name_known",
                    False,
                )
            )

            request.bus_name = str(
                payload.get(
                    "bus_name",
                    "",
                )
            )

            request.motor_id_known = bool(
                payload.get(
                    "motor_id_known",
                    False,
                )
            )

            request.motor_id = int(
                payload.get(
                    "motor_id",
                    0,
                )
            )

            request.ros_reference_deltas = [
                float(value)
                for value in payload.get(
                    "ros_reference_deltas",
                    [],
                )
            ]

            request.motor_position_deltas = [
                float(value)
                for value in payload.get(
                    "motor_position_deltas",
                    [],
                )
            ]

            request.measured_motor_position_known = bool(
                payload.get(
                    "measured_motor_position_known",
                    False,
                )
            )

            request.measured_motor_position_rad = float(
                payload.get(
                    "measured_motor_position_rad",
                    0.0,
                )
            )

            request.desired_ros_reference_known = bool(
                payload.get(
                    "desired_ros_reference_known",
                    False,
                )
            )

            request.desired_ros_reference_rad = float(
                payload.get(
                    "desired_ros_reference_rad",
                    0.0,
                )
            )

            request.lower_margin_known = bool(
                payload.get(
                    "lower_margin_known",
                    False,
                )
            )

            request.lower_margin_rad = float(
                payload.get(
                    "lower_margin_rad",
                    0.0,
                )
            )

            request.upper_margin_known = bool(
                payload.get(
                    "upper_margin_known",
                    False,
                )
            )

            request.upper_margin_rad = float(
                payload.get(
                    "upper_margin_rad",
                    0.0,
                )
            )

        elif action == "save":
            request.session_id = str(
                payload.get(
                    "session_id",
                    "",
                )
            )

        elif action == "backup":
            request.session_id = str(
                payload.get(
                    "session_id",
                    "",
                )
            )

            request.label = str(
                payload.get(
                    "label",
                    "",
                )
            )

        elif action == "restore":
            request.session_id = str(
                payload.get(
                    "session_id",
                    "",
                )
            )

            request.backup_path = str(
                payload.get(
                    "backup_path",
                    "",
                )
            )

            request.create_rollback_point = bool(
                payload.get(
                    "create_rollback_point",
                    True,
                )
            )

        elif action == "rollback":
            request.session_id = str(
                payload.get(
                    "session_id",
                    "",
                )
            )

        elif action == "reset_joint":
            request.session_id = str(
                payload.get(
                    "session_id",
                    "",
                )
            )

            request.joint_name = str(
                payload.get(
                    "joint_name",
                    "",
                )
            )

            request.confirm_reset = bool(
                payload.get(
                    "confirm_reset",
                    False,
                )
            )

        return request

    def _call_service(
        self,
        action: str,
        payload: Dict[str, Any],
    ) -> Dict[str, Any]:
        if action not in self._service_clients:
            return {
                "ok": False,
                "error": (
                    "UNKNOWN_CALIBRATION_ACTION"
                ),
                "action": action,
            }

        client = (
            self._service_clients[
                action
            ]
        )

        if not client.wait_for_service(
            timeout_sec=0.75
        ):
            return {
                "ok": False,
                "error": (
                    "ROS_CALIBRATION_SERVICE_"
                    "UNAVAILABLE"
                ),
                "action": action,
                "service": (
                    SERVICE_SPECS[
                        action
                    ][0]
                ),
            }

        try:
            request = (
                self._build_request(
                    action,
                    payload,
                )
            )
        except Exception as exc:
            return {
                "ok": False,
                "error": (
                    "INVALID_BRIDGE_REQUEST"
                ),
                "action": action,
                "detail": str(exc),
            }

        future = (
            client.call_async(
                request
            )
        )

        deadline = (
            time.monotonic()
            + SERVICE_TIMEOUT_SEC
        )

        while (
            rclpy.ok()
            and not future.done()
            and time.monotonic()
            < deadline
        ):
            time.sleep(
                0.01
            )

        if not future.done():
            return {
                "ok": False,
                "error": (
                    "ROS_CALIBRATION_SERVICE_"
                    "TIMEOUT"
                ),
                "action": action,
            }

        try:
            response = future.result()
        except Exception as exc:
            return {
                "ok": False,
                "error": (
                    "ROS_CALIBRATION_SERVICE_"
                    "CALL_FAILED"
                ),
                "action": action,
                "detail": str(exc),
            }

        if response is None:
            return {
                "ok": False,
                "error": (
                    "ROS_CALIBRATION_SERVICE_"
                    "EMPTY_RESPONSE"
                ),
                "action": action,
            }

        return {
            "ok": True,
            "action": action,
            "response": dict(
                message_to_ordereddict(
                    response
                )
            ),
        }

    def _handle_socket_request(
        self,
        request: Dict[str, Any],
    ) -> Dict[str, Any]:
        action = str(
            request.get(
                "action",
                "",
            )
        )

        payload = request.get(
            "payload",
            {},
        )

        if not isinstance(
            payload,
            dict,
        ):
            return {
                "ok": False,
                "error": (
                    "PAYLOAD_MUST_BE_OBJECT"
                ),
            }

        return self._call_service(
            action,
            payload,
        )

    def _socket_loop(
        self,
    ) -> None:
        try:
            if os.path.exists(
                SOCKET_PATH
            ):
                os.unlink(
                    SOCKET_PATH
                )

            server = socket.socket(
                socket.AF_UNIX,
                socket.SOCK_STREAM,
            )

            self._server_socket = (
                server
            )

            server.bind(
                SOCKET_PATH
            )

            os.chmod(
                SOCKET_PATH,
                0o600,
            )

            server.listen(
                8
            )

            server.settimeout(
                0.5
            )

            while not self._stop_event.is_set():
                try:
                    connection, _ = (
                        server.accept()
                    )
                except socket.timeout:
                    continue
                except OSError:
                    break

                with connection:
                    connection.settimeout(
                        SERVICE_TIMEOUT_SEC
                        + 1.0
                    )

                    buffer = b""

                    try:
                        while (
                            b"\n" not in buffer
                            and len(buffer)
                            < 1024 * 1024
                        ):
                            chunk = (
                                connection.recv(
                                    65536
                                )
                            )

                            if not chunk:
                                break

                            buffer += chunk

                        if not buffer:
                            response = {
                                "ok": False,
                                "error": (
                                    "EMPTY_REQUEST"
                                ),
                            }
                        else:
                            line = (
                                buffer.split(
                                    b"\n",
                                    1,
                                )[0]
                            )

                            request = (
                                json.loads(
                                    line.decode(
                                        "utf-8"
                                    )
                                )
                            )

                            response = (
                                self._handle_socket_request(
                                    request
                                )
                            )

                    except Exception as exc:
                        response = {
                            "ok": False,
                            "error": (
                                "BRIDGE_SOCKET_ERROR"
                            ),
                            "detail": str(exc),
                        }

                    encoded = (
                        json.dumps(
                            response,
                            separators=(",", ":"),
                        ).encode(
                            "utf-8"
                        )
                        + b"\n"
                    )

                    try:
                        connection.sendall(
                            encoded
                        )
                    except OSError:
                        pass

        finally:
            server = self._server_socket

            if server is not None:
                try:
                    server.close()
                except OSError:
                    pass

            self._server_socket = None

            if os.path.exists(
                SOCKET_PATH
            ):
                try:
                    os.unlink(
                        SOCKET_PATH
                    )
                except OSError:
                    pass

    def destroy_node(
        self,
    ):
        self._stop_event.set()

        server = (
            self._server_socket
        )

        if server is not None:
            try:
                server.close()
            except OSError:
                pass

        if (
            self._socket_thread
            is not None
            and self._socket_thread.is_alive()
        ):
            self._socket_thread.join(
                timeout=1.0
            )

        if os.path.exists(
            SOCKET_PATH
        ):
            try:
                os.unlink(
                    SOCKET_PATH
                )
            except OSError:
                pass

        return super().destroy_node()


def main(
    args=None,
):
    rclpy.init(
        args=args
    )

    node = (
        CalibrationDashboardBridge()
    )

    try:
        rclpy.spin(
            node
        )
    finally:
        node.destroy_node()

        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
