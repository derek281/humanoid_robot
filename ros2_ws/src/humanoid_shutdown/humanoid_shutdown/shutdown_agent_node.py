import json
import time
from pathlib import Path

import rclpy
from rclpy.node import Node

from std_msgs.msg import Bool
from std_msgs.msg import String


VALID_TARGET_ROLES = (
    'jetson_orin_nx',
    'nanopc_t6',
)


class ShutdownAgentNode(Node):

    def __init__(self):
        super().__init__('shutdown_agent_node')

        self.declare_parameter(
            'target_role',
            'unknown',
        )

        self.declare_parameter(
            'role_file',
            '/etc/humanoid/target_role',
        )

        self.declare_parameter(
            'request_topic',
            '/unused/shutdown_request',
        )

        self.declare_parameter(
            'ack_topic',
            '/unused/shutdown_ack',
        )

        self.declare_parameter(
            'status_topic',
            '/unused/shutdown_status',
        )

        self.declare_parameter(
            'request_timeout_sec',
            1.0,
        )

        self.declare_parameter(
            'publish_rate_hz',
            10.0,
        )

        self.declare_parameter(
            'dry_run',
            True,
        )

        self.declare_parameter(
            'execution_enabled',
            False,
        )

        self._target_role = str(
            self.get_parameter(
                'target_role'
            ).value
        )

        self._role_file = str(
            self.get_parameter(
                'role_file'
            ).value
        )

        self._request_topic = str(
            self.get_parameter(
                'request_topic'
            ).value
        )

        self._ack_topic = str(
            self.get_parameter(
                'ack_topic'
            ).value
        )

        self._status_topic = str(
            self.get_parameter(
                'status_topic'
            ).value
        )

        self._request_timeout_sec = float(
            self.get_parameter(
                'request_timeout_sec'
            ).value
        )

        self._dry_run = bool(
            self.get_parameter(
                'dry_run'
            ).value
        )

        self._execution_enabled = bool(
            self.get_parameter(
                'execution_enabled'
            ).value
        )

        self._request_received = False
        self._request_active = False
        self._request_time = None

        self._acknowledged = False

        self._state = 'WAITING_FOR_REQUEST'
        self._sequence = 0

        self._observed_role = None
        self._role_valid = False
        self._role_error = ''

        self._request_sub = self.create_subscription(
            Bool,
            self._request_topic,
            self._on_request,
            10,
        )

        self._ack_pub = self.create_publisher(
            Bool,
            self._ack_topic,
            10,
        )

        self._status_pub = self.create_publisher(
            String,
            self._status_topic,
            10,
        )

        publish_rate_hz = float(
            self.get_parameter(
                'publish_rate_hz'
            ).value
        )

        self._timer = self.create_timer(
            1.0 / publish_rate_hz,
            self._update,
        )

        self.get_logger().info(
            'Layer 02-13 shutdown agent started'
        )

        self.get_logger().info(
            f'Target role: {self._target_role}'
        )

        self.get_logger().info(
            f'Role file: {self._role_file}'
        )

        self.get_logger().info(
            'REAL OS SHUTDOWN IS NOT IMPLEMENTED '
            'IN 02-13.11.01'
        )

    def _on_request(
        self,
        message: Bool,
    ) -> None:

        self._request_received = True
        self._request_active = bool(
            message.data
        )

        self._request_time = time.monotonic()

        if not self._request_active:
            self._acknowledged = False
            self._state = 'IDLE'

    def _read_role(
        self,
    ) -> None:

        self._observed_role = None
        self._role_valid = False
        self._role_error = ''

        if (
            self._target_role
            not in VALID_TARGET_ROLES
        ):
            self._role_error = (
                'TARGET_ROLE_UNSUPPORTED'
            )
            return

        path = Path(
            self._role_file
        )

        if not path.is_file():
            self._role_error = (
                'ROLE_FILE_MISSING'
            )
            return

        try:
            observed = (
                path.read_text()
                .strip()
            )

        except OSError as error:
            self._role_error = (
                'ROLE_FILE_READ_ERROR'
                f'({type(error).__name__})'
            )
            return

        self._observed_role = observed

        if observed != self._target_role:
            self._role_error = (
                'TARGET_ROLE_MISMATCH'
            )
            return

        self._role_valid = True

    def _request_age(
        self,
        now,
    ):

        if self._request_time is None:
            return None

        return max(
            0.0,
            now - self._request_time,
        )

    def _evaluate(
        self,
        now,
    ) -> None:

        self._read_role()

        age = self._request_age(
            now
        )

        if not self._request_received:
            self._acknowledged = False
            self._state = (
                'WAITING_FOR_REQUEST'
            )
            return

        # A received FALSE request means the shutdown request is
        # explicitly clear.  Treat that as IDLE immediately, regardless
        # of how old the last FALSE sample becomes.
        #
        # Timeout/stale evaluation only applies while a TRUE shutdown
        # request is active.
        if not self._request_active:
            self._acknowledged = False
            self._state = 'IDLE'
            return

        if age is None:
            self._acknowledged = False
            self._state = (
                'REQUEST_TIME_INVALID'
            )
            return

        if age > self._request_timeout_sec:
            self._acknowledged = False
            self._state = (
                'REQUEST_STALE'
            )
            return

        if not self._role_valid:
            self._acknowledged = False

            if self._role_error:
                self._state = (
                    self._role_error
                )
            else:
                self._state = (
                    'ROLE_NOT_VALID'
                )

            return

        # --------------------------------------------------
        # 02-13.11.01:
        #
        # Dry-run mode deliberately acknowledges that the
        # target-role validation and request path succeeded,
        # but performs NO operating-system shutdown.
        # --------------------------------------------------

        if self._dry_run:
            self._acknowledged = True
            self._state = (
                'DRY_RUN_ACKNOWLEDGED'
            )
            return

        if not self._execution_enabled:
            self._acknowledged = False
            self._state = (
                'EXECUTION_DISABLED'
            )
            return

        # Real systemctl poweroff is intentionally NOT
        # implemented in this subsection.
        self._acknowledged = False
        self._state = (
            'REAL_EXECUTION_NOT_IMPLEMENTED'
        )

    def _update(
        self,
    ) -> None:

        now = time.monotonic()

        self._evaluate(
            now
        )

        ack = Bool()
        ack.data = self._acknowledged

        self._ack_pub.publish(
            ack
        )

        self._sequence += 1

        payload = {
            'schema_version': 1,

            'sequence':
                self._sequence,

            'node':
                self.get_fully_qualified_name(),

            'target_role':
                self._target_role,

            'role_file':
                self._role_file,

            'observed_role':
                self._observed_role,

            'role_valid':
                self._role_valid,

            'role_error':
                self._role_error,

            'state':
                self._state,

            'request_received':
                self._request_received,

            'request_active':
                self._request_active,

            'request_age_sec':
                self._request_age(
                    now
                ),

            'request_timeout_sec':
                self._request_timeout_sec,

            'shutdown_acknowledged':
                self._acknowledged,

            'dry_run':
                self._dry_run,

            'execution_enabled':
                self._execution_enabled,

            'planned_poweroff_command':
                'systemctl poweroff',

            'poweroff_command_dispatched':
                False,

            'os_shutdown_executed':
                False,
        }

        message = String()

        message.data = json.dumps(
            payload,
            separators=(',', ':'),
        )

        self._status_pub.publish(
            message
        )


def main(args=None):

    rclpy.init(args=args)

    node = ShutdownAgentNode()

    try:
        rclpy.spin(node)

    except KeyboardInterrupt:
        pass

    finally:
        node.destroy_node()

        if rclpy.ok():
            rclpy.shutdown()


if __name__ == '__main__':
    main()
