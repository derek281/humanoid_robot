import json
from types import SimpleNamespace
from unittest.mock import Mock

from rclpy.action import GoalResponse
from humanoid_safety.position_trajectory_safety_gate_node import PositionTrajectorySafetyGate as Gate


def test_warning_still_rejects_and_reports_joint():
    node = SimpleNamespace(_joint_limit_message_count=0)
    payload = {
        'contract_valid': True, 'limit_status': 2,
        'warning_joint_count': 1, 'violation_joint_count': 0,
        'status_message': '1 joint(s) are near a limit.',
        'warning_joints': [{
            'joint_name': 'left_ankle_pitch_joint', 'position_rad': -0.25074,
            'lower_rad': -0.3, 'upper_rad': 0.4,
            'classification': 'NEAR_LOWER_LIMIT',
        }],
    }
    Gate._on_joint_limit_status(node, SimpleNamespace(data=json.dumps(payload)))
    assert node._joint_limit_ok is False
    assert 'left_ankle_pitch_joint' in node._joint_limit_reason
    assert '-0.25074' in node._joint_limit_reason
    node._effective_authorization = lambda: False
    node._joint_limit_gate_ok = lambda: (False, node._joint_limit_reason)
    node.get_logger = Mock(return_value=Mock())
    assert Gate._goal_callback(node, Mock()) == GoalResponse.REJECT
    assert node._last_goal_callback_decision == 'REJECT'
    assert node._last_goal_callback_reason == node._joint_limit_reason


def test_ok_state_recovers_after_warning():
    node = SimpleNamespace(_joint_limit_message_count=0, _joint_limit_ok=False)
    Gate._on_joint_limit_status(node, SimpleNamespace(data=json.dumps({
        'contract_valid': True, 'limit_status': 1,
        'warning_joint_count': 0, 'violation_joint_count': 0,
    })))
    assert node._joint_limit_ok is True
    assert node._joint_limit_reason == 'JOINT_LIMIT_OK'


def test_executor_delay_uses_persistent_timer_and_cleans_up():
    import threading
    import pytest
    from unittest.mock import patch
    node = SimpleNamespace(_sleep_lock=threading.Lock(), _sleep_waiters=[])
    # A minimal node with no create_timer/destroy_timer methods deliberately
    # proves that repeated waits do not mutate the executor's timer handles.
    with patch('humanoid_safety.position_trajectory_safety_gate_node.time.monotonic', return_value=10.0):
        wait = Gate._executor_sleep(node, 0.02)
        future = wait.send(None)
        Gate._wake_sleepers(node)
        assert not future.done()
    with patch('humanoid_safety.position_trajectory_safety_gate_node.time.monotonic', return_value=10.03):
        Gate._wake_sleepers(node)
        assert future.done()
        with pytest.raises(StopIteration):
            wait.send(None)
    assert node._sleep_waiters == []
    canceled = Gate._executor_sleep(node, 1.0)
    canceled.send(None)
    canceled.close()
    assert node._sleep_waiters == []


def test_safety_polling_continues_when_ros_clock_moves_backward():
    import time
    import rclpy
    from rclpy.clock import ClockType
    from rclpy.time import Time
    from rclpy.executors import SingleThreadedExecutor
    from humanoid_safety.joint_limit_checker_node import JointLimitCheckerNode
    rclpy.init()
    checker = JointLimitCheckerNode()
    gate = Gate()
    executor = SingleThreadedExecutor()
    try:
        executor.add_node(checker)
        executor.add_node(gate)
        assert checker._status_timer.clock.clock_type == ClockType.STEADY_TIME
        assert gate._sleep_timer.clock.clock_type == ClockType.STEADY_TIME
        assert gate._status_timer.clock.clock_type == ClockType.STEADY_TIME
        for node in (checker, gate):
            node.get_clock()._set_ros_time_is_active(True)
            node.get_clock().set_ros_time_override(Time(seconds=100))
            node.get_clock().set_ros_time_override(Time(seconds=10))
        before = checker._output_sequence
        delay = Gate._executor_sleep(gate, 0.02)
        future = delay.send(None)
        deadline = time.monotonic() + 1.0
        while time.monotonic() < deadline and (checker._output_sequence == before or not future.done()):
            executor.spin_once(timeout_sec=0.05)
        assert checker._output_sequence > before
        assert future.done()
        delay.close()
    finally:
        executor.shutdown()
        checker.destroy_node()
        gate.destroy_node()
        rclpy.shutdown()
