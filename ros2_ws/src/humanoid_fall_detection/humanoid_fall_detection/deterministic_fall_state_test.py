#!/usr/bin/env python3

"""Deterministic transition test for fall_state_detector_node."""

from __future__ import annotations

from dataclasses import dataclass
from json import dumps
from math import cos
from math import radians
from math import sin
from pathlib import Path
from typing import Callable
from typing import Optional

import rclpy
from builtin_interfaces.msg import Time
from humanoid_control_msgs.msg import ContactState
from humanoid_control_msgs.msg import FallState
from humanoid_control_msgs.msg import FloatingBaseState
from rclpy.node import Node
from rclpy.qos import DurabilityPolicy
from rclpy.qos import HistoryPolicy
from rclpy.qos import QoSProfile
from rclpy.qos import ReliabilityPolicy


REPORT_PATH = Path(
    '/tmp/layer_03_06_06_transition_report.json'
)


@dataclass(frozen=True)
class Scenario:
    """One deterministic input stage."""

    name: str
    duration_sec: float
    publish_inputs: bool
    pitch_function: Callable[[float, float], float]
    pitch_rate_rad_s: float
    expected_state: int
    expected_valid: bool
    contact_skew_sec: float = 0.0
    invalid_quaternion: bool = False


def constant_pitch(
    degrees: float,
) -> Callable[[float, float], float]:
    """Return a stage pitch function with a constant value."""

    value = radians(degrees)

    def evaluate(
        elapsed_sec: float,
        duration_sec: float,
    ) -> float:
        del elapsed_sec
        del duration_sec
        return value

    return evaluate


def recovery_pitch(
    elapsed_sec: float,
    duration_sec: float,
) -> float:
    """Decrease continuously from 50 degrees to 5 degrees."""

    if duration_sec <= 0.0:
        return radians(5.0)

    progress = max(
        0.0,
        min(1.0, elapsed_sec / duration_sec),
    )

    angle_deg = 50.0 - 45.0 * progress
    return radians(angle_deg)


def nanoseconds_to_time(
    nanoseconds: int,
) -> Time:
    """Convert nonnegative nanoseconds into builtin_interfaces/Time."""

    nanoseconds = max(0, int(nanoseconds))

    message = Time()
    message.sec = nanoseconds // 1_000_000_000
    message.nanosec = nanoseconds % 1_000_000_000
    return message


class DeterministicFallStateTest(Node):
    """Publish canonical test inputs and verify committed states."""

    def __init__(self) -> None:
        super().__init__('deterministic_fall_state_test')

        input_qos = QoSProfile(
            history=HistoryPolicy.KEEP_LAST,
            depth=20,
            reliability=ReliabilityPolicy.RELIABLE,
            durability=DurabilityPolicy.VOLATILE,
        )

        output_qos = QoSProfile(
            history=HistoryPolicy.KEEP_LAST,
            depth=1,
            reliability=ReliabilityPolicy.RELIABLE,
            durability=DurabilityPolicy.TRANSIENT_LOCAL,
        )

        self._floating_publisher = self.create_publisher(
            FloatingBaseState,
            '/test/humanoid/state/floating_base',
            input_qos,
        )

        self._contact_publisher = self.create_publisher(
            ContactState,
            '/test/humanoid/state/contact',
            input_qos,
        )

        self.create_subscription(
            FallState,
            '/test/humanoid/state/fall',
            self._fall_callback,
            output_qos,
        )

        self._scenarios = self._build_scenarios()
        self._scenario_index = 0

        now_ns = self.get_clock().now().nanoseconds
        self._scenario_start_ns = now_ns

        self._latest_fall: Optional[FallState] = None
        self._results = []
        self._failed = False
        self.exit_code = 1

        # Do not begin scenario timing until ROS 2 discovery has had
        # enough time to connect the canonical publishers/subscribers.
        self._finished = False
        self._preflight_complete = False
        self._preflight_start_ns = now_ns
        self._preflight_min_duration_sec = 1.0
        self._preflight_timeout_sec = 5.0

        self._timer = self.create_timer(
            0.01,
            self._timer_callback,
        )

        self.get_logger().info(
            'Layer 03-06.06 deterministic transition test started.'
        )

    @staticmethod
    def _build_scenarios():
        return [
            Scenario(
                name='STARTUP_UNKNOWN',
                duration_sec=0.25,
                publish_inputs=False,
                pitch_function=constant_pitch(0.0),
                pitch_rate_rad_s=0.0,
                expected_state=FallState.STATE_UNKNOWN,
                expected_valid=False,
            ),
            Scenario(
                name='UPRIGHT_STARTUP',
                duration_sec=0.80,
                publish_inputs=True,
                pitch_function=constant_pitch(0.0),
                pitch_rate_rad_s=0.0,
                expected_state=FallState.STATE_UPRIGHT,
                expected_valid=True,
            ),
            Scenario(
                name='SHORT_TILT_SPIKE',
                duration_sec=0.05,
                publish_inputs=True,
                pitch_function=constant_pitch(20.0),
                pitch_rate_rad_s=0.0,
                expected_state=FallState.STATE_UPRIGHT,
                expected_valid=True,
            ),
            Scenario(
                name='UPRIGHT_AFTER_SPIKE',
                duration_sec=0.25,
                publish_inputs=True,
                pitch_function=constant_pitch(0.0),
                pitch_rate_rad_s=0.0,
                expected_state=FallState.STATE_UPRIGHT,
                expected_valid=True,
            ),
            Scenario(
                name='PERSISTENT_TILTING',
                duration_sec=0.25,
                publish_inputs=True,
                pitch_function=constant_pitch(20.0),
                pitch_rate_rad_s=0.0,
                expected_state=FallState.STATE_TILTING,
                expected_valid=True,
            ),
            Scenario(
                name='ACTIVE_FALLING',
                duration_sec=0.15,
                publish_inputs=True,
                pitch_function=constant_pitch(40.0),
                pitch_rate_rad_s=1.40,
                expected_state=FallState.STATE_FALLING,
                expected_valid=True,
            ),
            Scenario(
                name='SETTLED_FALLEN',
                duration_sec=0.55,
                publish_inputs=True,
                pitch_function=constant_pitch(80.0),
                pitch_rate_rad_s=0.0,
                expected_state=FallState.STATE_FALLEN,
                expected_valid=True,
            ),
            Scenario(
                name='FORBIDDEN_DIRECT_UPRIGHT',
                duration_sec=0.40,
                publish_inputs=True,
                pitch_function=constant_pitch(0.0),
                pitch_rate_rad_s=0.0,
                expected_state=FallState.STATE_FALLEN,
                expected_valid=True,
            ),
            Scenario(
                name='RESTORE_FALLEN_POSE',
                duration_sec=0.20,
                publish_inputs=True,
                pitch_function=constant_pitch(80.0),
                pitch_rate_rad_s=0.0,
                expected_state=FallState.STATE_FALLEN,
                expected_valid=True,
            ),
            Scenario(
                name='RECOVERY_TRAJECTORY',
                duration_sec=0.55,
                publish_inputs=True,
                pitch_function=recovery_pitch,
                pitch_rate_rad_s=0.0,
                expected_state=FallState.STATE_RECOVERING,
                expected_valid=True,
            ),
            Scenario(
                name='UPRIGHT_REENTRY',
                duration_sec=0.75,
                publish_inputs=True,
                pitch_function=constant_pitch(5.0),
                pitch_rate_rad_s=0.0,
                expected_state=FallState.STATE_UPRIGHT,
                expected_valid=True,
            ),
            Scenario(
                name='STALE_INPUT',
                duration_sec=0.30,
                publish_inputs=False,
                pitch_function=constant_pitch(5.0),
                pitch_rate_rad_s=0.0,
                expected_state=FallState.STATE_UNKNOWN,
                expected_valid=False,
            ),
            Scenario(
                name='UPRIGHT_AFTER_STALE',
                duration_sec=0.75,
                publish_inputs=True,
                pitch_function=constant_pitch(0.0),
                pitch_rate_rad_s=0.0,
                expected_state=FallState.STATE_UPRIGHT,
                expected_valid=True,
            ),
            Scenario(
                name='TIMESTAMP_SKEW',
                duration_sec=0.20,
                publish_inputs=True,
                pitch_function=constant_pitch(0.0),
                pitch_rate_rad_s=0.0,
                expected_state=FallState.STATE_UNKNOWN,
                expected_valid=False,
                contact_skew_sec=0.20,
            ),
            Scenario(
                name='UPRIGHT_AFTER_SKEW',
                duration_sec=0.75,
                publish_inputs=True,
                pitch_function=constant_pitch(0.0),
                pitch_rate_rad_s=0.0,
                expected_state=FallState.STATE_UPRIGHT,
                expected_valid=True,
            ),
            Scenario(
                name='INVALID_QUATERNION',
                duration_sec=0.20,
                publish_inputs=True,
                pitch_function=constant_pitch(0.0),
                pitch_rate_rad_s=0.0,
                expected_state=FallState.STATE_UNKNOWN,
                expected_valid=False,
                invalid_quaternion=True,
            ),
            Scenario(
                name='FINAL_UPRIGHT',
                duration_sec=0.75,
                publish_inputs=True,
                pitch_function=constant_pitch(0.0),
                pitch_rate_rad_s=0.0,
                expected_state=FallState.STATE_UPRIGHT,
                expected_valid=True,
            ),
        ]

    def _fall_callback(
        self,
        message: FallState,
    ) -> None:
        self._latest_fall = message

    def _publish_inputs(
        self,
        *,
        scenario: Scenario,
        elapsed_sec: float,
    ) -> None:
        now = self.get_clock().now()
        now_ns = now.nanoseconds

        pitch_rad = scenario.pitch_function(
            elapsed_sec,
            scenario.duration_sec,
        )

        floating = FloatingBaseState()
        floating.header.stamp = nanoseconds_to_time(now_ns)
        floating.header.frame_id = 'odom'

        floating.estimator_mode = (
            FloatingBaseState.MODE_READY
        )
        floating.status_code = (
            FloatingBaseState.STATUS_OK
        )

        floating.orientation_valid = True
        floating.angular_velocity_valid = True
        floating.linear_velocity_valid = True
        floating.position_valid = True
        floating.timing_valid = True
        floating.complete_state_valid = True

        if hasattr(floating, 'height_valid'):
            floating.height_valid = True

        base_pose = (
            floating
            .base_footprint_pose_in_odom
            .pose
        )

        base_pose.position.x = 0.0
        base_pose.position.y = 0.0
        base_pose.position.z = 0.0

        base_pose.orientation.x = 0.0
        base_pose.orientation.y = 0.0
        base_pose.orientation.z = 0.0
        base_pose.orientation.w = 1.0

        pelvis_pose = (
            floating
            .pelvis_pose_in_base_footprint
            .pose
        )

        pelvis_pose.position.x = 0.0
        pelvis_pose.position.y = 0.0
        pelvis_pose.position.z = 0.596

        if scenario.invalid_quaternion:
            pelvis_pose.orientation.x = 0.0
            pelvis_pose.orientation.y = 0.0
            pelvis_pose.orientation.z = 0.0
            pelvis_pose.orientation.w = 0.0
        else:
            pelvis_pose.orientation.x = 0.0
            pelvis_pose.orientation.y = sin(
                pitch_rad / 2.0
            )
            pelvis_pose.orientation.z = 0.0
            pelvis_pose.orientation.w = cos(
                pitch_rad / 2.0
            )

        pelvis_twist = (
            floating
            .pelvis_twist_in_pelvis
            .twist
        )

        pelvis_twist.linear.x = 0.0
        pelvis_twist.linear.y = 0.0
        pelvis_twist.linear.z = 0.0

        pelvis_twist.angular.x = 0.0
        pelvis_twist.angular.y = (
            scenario.pitch_rate_rad_s
        )
        pelvis_twist.angular.z = 0.0

        contact = ContactState()

        contact_stamp_ns = now_ns - int(
            scenario.contact_skew_sec
            * 1_000_000_000
        )

        contact.source_stamp = nanoseconds_to_time(
            contact_stamp_ns
        )

        contact.support_mode = (
            ContactState.SUPPORT_DOUBLE
        )
        contact.left_contact = True
        contact.right_contact = True
        contact.synchronized_inputs = True
        contact.estimate_valid = True

        self._floating_publisher.publish(floating)
        self._contact_publisher.publish(contact)

    @staticmethod
    def _state_name(
        state: int,
    ) -> str:
        names = {
            FallState.STATE_UNKNOWN: 'UNKNOWN',
            FallState.STATE_UPRIGHT: 'UPRIGHT',
            FallState.STATE_TILTING: 'TILTING',
            FallState.STATE_FALLING: 'FALLING',
            FallState.STATE_FALLEN: 'FALLEN',
            FallState.STATE_RECOVERING: 'RECOVERING',
        }

        return names.get(
            state,
            f'INVALID_{state}',
        )

    def _complete_current_scenario(
        self,
        scenario: Scenario,
    ) -> None:
        latest = self._latest_fall

        if latest is None:
            result = {
                'scenario': scenario.name,
                'passed': False,
                'error': 'No FallState message received.',
            }
            self._failed = True
            self._results.append(result)

            self.get_logger().error(
                f'FAIL {scenario.name}: '
                'no FallState message received'
            )
            return

        state_pass = (
            latest.state
            == scenario.expected_state
        )
        valid_pass = (
            bool(latest.estimate_valid)
            == scenario.expected_valid
        )

        passed = state_pass and valid_pass

        result = {
            'scenario': scenario.name,
            'passed': passed,
            'expected_state': self._state_name(
                scenario.expected_state
            ),
            'observed_state': self._state_name(
                latest.state
            ),
            'expected_valid': scenario.expected_valid,
            'observed_valid': bool(
                latest.estimate_valid
            ),
            'candidate_state': self._state_name(
                latest.candidate_state
            ),
            'state_age_sec': float(
                latest.state_age_sec
            ),
            'candidate_age_sec': float(
                latest.candidate_age_sec
            ),
            'pelvis_tilt_rad': float(
                latest.pelvis_tilt_rad
            ),
            'tilt_rate_rad_s': float(
                latest.tilt_rate_rad_s
            ),
            'input_skew_sec': float(
                latest.input_skew_sec
            ),
            'status_message': latest.status_message,
        }

        self._results.append(result)

        if passed:
            self.get_logger().info(
                f'PASS {scenario.name}: '
                f'state={self._state_name(latest.state)}, '
                f'valid={latest.estimate_valid}'
            )
        else:
            self._failed = True

            self.get_logger().error(
                f'FAIL {scenario.name}: '
                f'expected='
                f'{self._state_name(scenario.expected_state)}'
                f'/{scenario.expected_valid}, '
                f'observed='
                f'{self._state_name(latest.state)}'
                f'/{latest.estimate_valid}, '
                f'reason={latest.status_message}'
            )

    @property
    def finished(self) -> bool:
        """Return true after the report has been finalized."""

        return self._finished

    def _finish(self) -> None:
        """Write the final report and request normal process exit."""

        if self._finished:
            return

        report = {
            'test': 'Layer 03-06.06 deterministic transitions',
            'passed': not self._failed,
            'scenario_count': len(self._results),
            'results': self._results,
        }

        REPORT_PATH.write_text(
            dumps(
                report,
                indent=2,
                sort_keys=True,
            )
            + '\n',
            encoding='utf-8',
        )

        if self._failed:
            self.exit_code = 1
            self.get_logger().error(
                'LAYER 03-06.06 RESULT: FAIL'
            )
        else:
            self.exit_code = 0
            self.get_logger().info(
                'LAYER 03-06.06 RESULT: PASS'
            )

        self.get_logger().info(
            f'Report: {REPORT_PATH}'
        )

        # Do not call rclpy.shutdown() from this timer callback.
        # main() observes this flag and exits its spin loop cleanly.
        self._finished = True
        self._timer.cancel()

    def _timer_callback(self) -> None:
        if self._finished:
            return

        now_ns = self.get_clock().now().nanoseconds

        # ----------------------------------------------------------
        # ROS discovery preflight
        # ----------------------------------------------------------
        #
        # Wait for the detector output subscription to become active
        # and allow at least one second for all input/output endpoints
        # to discover one another. Scenario timing starts only after
        # this gate passes.
        if not self._preflight_complete:
            preflight_age_sec = max(
                0.0,
                (
                    now_ns - self._preflight_start_ns
                ) * 1.0e-9,
            )

            if (
                self._latest_fall is not None
                and preflight_age_sec
                >= self._preflight_min_duration_sec
            ):
                self._preflight_complete = True
                self._scenario_start_ns = now_ns

                self.get_logger().info(
                    'PASS PRECHECK_DISCOVERY: '
                    'FallState received and ROS endpoint '
                    'warmup completed'
                )
                self.get_logger().info(
                    f'START '
                    f'{self._scenarios[0].name}'
                )
                return

            if (
                preflight_age_sec
                >= self._preflight_timeout_sec
            ):
                self._failed = True
                self._results.append({
                    'scenario': 'PRECHECK_DISCOVERY',
                    'passed': False,
                    'error': (
                        'No FallState message received before '
                        'the discovery timeout.'
                    ),
                })

                self.get_logger().error(
                    'FAIL PRECHECK_DISCOVERY: '
                    'no FallState received within '
                    f'{self._preflight_timeout_sec:.1f} seconds'
                )

                self._finish()

            return

        if self._scenario_index >= len(
            self._scenarios
        ):
            self._finish()
            return

        scenario = self._scenarios[
            self._scenario_index
        ]

        elapsed_sec = max(
            0.0,
            (
                now_ns - self._scenario_start_ns
            ) * 1.0e-9,
        )

        if scenario.publish_inputs:
            self._publish_inputs(
                scenario=scenario,
                elapsed_sec=elapsed_sec,
            )

        if elapsed_sec < scenario.duration_sec:
            return

        self._complete_current_scenario(
            scenario
        )

        self._scenario_index += 1
        self._scenario_start_ns = now_ns

        if self._scenario_index < len(
            self._scenarios
        ):
            next_scenario = self._scenarios[
                self._scenario_index
            ]

            self.get_logger().info(
                f'START {next_scenario.name}'
            )

def main(args=None) -> None:
    rclpy.init(args=args)

    node = DeterministicFallStateTest()

    try:
        while rclpy.ok() and not node.finished:
            rclpy.spin_once(
                node,
                timeout_sec=0.10,
            )
    except KeyboardInterrupt:
        node.exit_code = 130
    finally:
        node.destroy_node()

        if rclpy.ok():
            rclpy.shutdown()

    raise SystemExit(node.exit_code)


if __name__ == '__main__':
    main()
