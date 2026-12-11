"""Verify command review policy and fail-closed approval handling."""

from types import SimpleNamespace
from unittest.mock import Mock

from humanoid_human_confirmation import human_confirmation_node as confirmation
from humanoid_skill_interfaces.msg import SkillCommand, SkillConfirmation
from humanoid_skill_interfaces.srv import DecideSkillConfirmation
import pytest


@pytest.mark.parametrize('skill,flag,expected', [
    ('walk_to', False, True),
    ('grasp_object', False, True),
    ('handover', False, True),
    ('stop_motion', False, False),
    ('look_at_object', True, True),
    ('look_at_object', False, False),
])
def test_confirmation_policy(skill, flag, expected):
    """Require review on flagged or inherently risky skills."""
    command = SkillCommand(skill=skill, requires_confirmation=flag)
    assert confirmation.needs_confirmation(command) == expected


def test_camera_reference_and_skill_arguments():
    """Accept a grounded grasp with a real acquisition and reject malformed skill arguments."""
    command = SkillCommand(
        source='vla', request_id='test', skill='grasp_object', object_name='red cup',
        has_detection=True, detection_class='cup',
    )
    command.detection_header.frame_id = 'camera_color_optical_frame'
    assert not confirmation.valid_candidate(command)
    command.detection_header.stamp.sec = 20
    assert confirmation.valid_candidate(command)
    command.destination = 'kitchen'
    assert not confirmation.valid_candidate(command)
    assert not confirmation.valid_candidate(SkillCommand(
        source='llm', request_id='test', skill='unknown',
    ))


@pytest.mark.parametrize('accepted,reason,expected_state', [
    (True, 'updated', SkillConfirmation.APPROVED),
    (True, 'duplicate', SkillConfirmation.FAILED),
    (False, 'candidate_mismatch', SkillConfirmation.FAILED),
    (False, 'task_not_proposed', SkillConfirmation.FAILED),
])
def test_release_requires_new_persisted_approval(monkeypatch, accepted, reason, expected_state):
    """Release only the original command after a new matching persisted approval."""
    monkeypatch.setattr(confirmation, 'time', SimpleNamespace(monotonic=lambda: 1.0))
    command = SkillCommand(
        source='voice', request_id='one', skill='walk_to', destination='kitchen',
    )
    future = Mock()
    future.result.return_value = SimpleNamespace(accepted=accepted, reason=reason)
    entry = confirmation.PendingConfirmation(SkillConfirmation(command=command), 2.0, future)
    node = Mock()
    confirmation.HumanConfirmationNode.complete_approval(node, entry)
    if expected_state == SkillConfirmation.APPROVED:
        node.ready.publish.assert_called_once_with(command)
        node.finish.assert_called_once_with(entry, expected_state, 'operator_approved')
    else:
        node.ready.publish.assert_not_called()
        node.finish.assert_called_once_with(entry, expected_state, reason)


def test_late_memory_ack_cannot_release(monkeypatch):
    """Ignore a successful memory response once the review deadline has passed."""
    monkeypatch.setattr(confirmation, 'time', SimpleNamespace(monotonic=lambda: 3.0))
    entry = confirmation.PendingConfirmation(SkillConfirmation(), 2.0, Mock())
    node = Mock()
    confirmation.HumanConfirmationNode.complete_approval(node, entry)
    node.expire.assert_called_once_with(entry)
    node.ready.publish.assert_not_called()


def test_reject_can_close_review_without_task_memory(monkeypatch):
    """Honor the operator's decline even when the audit record is unavailable."""
    monkeypatch.setattr(confirmation, 'time', SimpleNamespace(monotonic=lambda: 1.0))
    entry = confirmation.PendingConfirmation(SkillConfirmation(confirmation_id='token'), 2.0)
    node = Mock()
    node.pending = {'token': entry}
    response = confirmation.HumanConfirmationNode.on_decision(
        node, DecideSkillConfirmation.Request(confirmation_id='token', decision='reject'),
        DecideSkillConfirmation.Response(),
    )
    assert response.accepted and response.reason == 'rejected'
    node.finish.assert_called_once_with(entry, SkillConfirmation.REJECTED, 'operator_rejected')
    node.record_rejection.assert_called_once_with(entry.event.command, 'operator_rejected')
    node.ready.publish.assert_not_called()
