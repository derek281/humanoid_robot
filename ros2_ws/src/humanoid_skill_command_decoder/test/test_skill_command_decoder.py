"""Test the typed skill decoder contract and exact scene validation."""

import json

from humanoid_skill_command_decoder import skill_command_decoder_node as decoder
import pytest


KEY = ('camera_color_optical_frame', 8, 15)
STAMP = {'sec': KEY[1], 'nanosec': KEY[2]}


@pytest.fixture
def proposal():
    """Provide an object proposal matching a single indexed detection."""
    return {
        'schema': 1, 'request_id': 'fixture-1', 'status': 'proposed', 'intent': 'grasp_object',
        'arguments': {'object': 'blue cup'}, 'target': {'detection_index': 5, 'class_name': 'cup'},
        'frame_id': KEY[0], 'stamp': STAMP,
    }


@pytest.fixture
def history():
    """Remember the original and a later acquisition from the same camera."""
    history = decoder.SceneHistory(75)
    history.add(KEY, {5: 'cup'}, now=0)
    history.add((KEY[0], 12, 2), {5: 'bottle'}, now=16)
    return history


@pytest.mark.parametrize('skill,confirmation', [
    ('grasp_object', True), ('handover', True), ('look_at_object', False),
])
def test_vla_command_keeps_original_scene(proposal, history, skill, confirmation):
    """Retain the frame-local detection from the original scene after model inference."""
    command = decoder.decode_vla('fixture-1', {**proposal, 'intent': skill}, history, now=17)
    assert command.skill == skill
    assert command.request_id == 'fixture-1'
    assert command.source == 'vla'
    assert command.requires_confirmation == confirmation
    assert command.has_detection and command.detection_index == 5
    assert command.detection_class == 'cup'
    assert command.detection_header.frame_id == KEY[0]
    assert command.detection_header.stamp.sec == KEY[1]
    assert command.detection_header.stamp.nanosec == KEY[2]
    assert command.object_name == 'blue cup' and not command.destination


@pytest.mark.parametrize('changes,reason', [
    ({'status': 'rejected'}, 'upstream_rejected'),
    ({'intent': 'walk_to'}, 'unsupported_skill'),
    ({'arguments': {'object': 'cup', 'joint_position': 2.0}}, 'invalid_arguments'),
    ({'target': {'detection_index': True, 'class_name': 'cup'}}, 'invalid_detection'),
    ({'target': {'detection_index': 5, 'class_name': 'bottle'}}, 'detection_mismatch'),
    ({'target': {'detection_index': 6, 'class_name': 'cup'}}, 'detection_mismatch'),
    ({'frame_id': 'wrong_camera'}, 'scene_reference_unavailable'),
    ({'stamp': {'sec': 12, 'nanosec': 2}}, 'detection_mismatch'),
    ({'stamp': {'sec': 8, 'nanosec': 10**9}}, 'invalid_scene_reference'),
])
def test_vla_rejections(proposal, history, changes, reason):
    """Reject mismatched evidence and malformed or unsupported proposals."""
    with pytest.raises(ValueError, match=reason):
        decoder.decode_vla('fixture-1', {**proposal, **changes}, history, now=17)


def test_duplicate_scene_does_not_refresh_history(proposal, history):
    """Expire the original acquisition based on when it was first received."""
    history.add(KEY, {5: 'cup'}, now=74)
    with pytest.raises(ValueError, match='scene_reference_unavailable'):
        decoder.decode_vla('fixture-1', proposal, history, now=76)


def test_scene_index_validation():
    """Reject a scene that assigns two classes to one detection index."""
    payload = {
        'schema_version': 1, 'frame_id': KEY[0], 'stamp': STAMP,
        'objects': [
            {'detection_index': 0, 'class_name': 'cup'},
            {'detection_index': 0, 'class_name': 'bottle'},
        ],
    }
    with pytest.raises(ValueError, match='duplicate_detection_index'):
        decoder.scene_detections(payload)


def test_voice_command_provenance_and_stop():
    """Correlate an exact stop with the original voice utterance."""
    request_id = decoder.voice_request_id({
        'utterance_id': 4, 'source_frame_id': 'mic', 'language': 'ko',
        'start_stamp_ns': 100, 'end_stamp_ns': 200,
    })
    command = decoder.motion_command(request_id, 'voice', 'stop_motion', {})
    assert command.request_id == 'voice:mic:4:100'
    assert command.skill == 'stop_motion' and command.source == 'voice'
    assert not command.requires_confirmation and not command.has_detection


def test_llm_walk_command():
    """Require confirmation for an opted-in model's named walk candidate."""
    command = decoder.decode_llm('llm-walk', {
        'mode': 'skill_command', 'status': 'ok', 'finish_reason': 'stop',
        'text': json.dumps({'skill': 'walk_to', 'destination': '주방'}),
    })
    assert command.source == 'llm' and command.skill == 'walk_to'
    assert command.destination == '주방' and command.requires_confirmation
    assert not command.has_detection


@pytest.mark.parametrize('changes,reason', [
    ({'mode': 'text'}, 'invalid_model_mode'),
    ({'status': 'error'}, 'upstream_rejected'),
    ({'finish_reason': 'length'}, 'incomplete_model_response'),
    ({'text': 'Go to the kitchen'}, 'invalid_model_output'),
    ({'text': '{"skill":"walk_to","destination":""}'}, 'invalid_arguments'),
    ({'text': '{"skill":"none","destination":""}'}, 'no_skill'),
    ({'text': '{"skill":"stop_motion","destination":"room"}'}, 'invalid_arguments'),
    ({'text': '{"skill":"grasp_object","destination":""}'}, 'unsupported_skill'),
    ({'text': '{"skill":"walk_to","destination":"room","requires_confirmation":false}'},
     'invalid_model_output'),
])
def test_llm_rejections(changes, reason):
    """Reject free text and malformed, incomplete or unsupported model commands."""
    response = {'mode': 'skill_command', 'status': 'ok', 'finish_reason': 'stop',
                'text': '{"skill":"walk_to","destination":"room"}'}
    with pytest.raises(ValueError, match=reason):
        decoder.decode_llm('fixture-1', {**response, **changes})
