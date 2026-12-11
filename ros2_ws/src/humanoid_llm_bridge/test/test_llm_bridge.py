"""Verify request, scene, and response handling at the LLM bridge interface."""

import json

from humanoid_llm_bridge.llm_bridge_node import chat_messages, completion_response, read_request
from humanoid_llm_bridge.llm_bridge_node import read_scene, SKILL_PROMPT
from humanoid_scene_prompt.scene_prompt_builder_node import build_prompt
import pytest


@pytest.fixture
def prompt():
    """Build a valid R08-03 prompt from a cup detection."""
    return build_prompt({
        'schema_version': 1, 'frame_id': 'camera', 'stamp': {'sec': 1, 'nanosec': 0},
        'inputs': {}, 'objects': [{'detection_index': 0, 'class_name': 'cup'}],
    })


def test_optional_scene_context(prompt):
    """Preserve scene provenance and keep the question and scene in distinct fields."""
    scene = read_scene(prompt, 3.5)
    assert scene.received_at == 3.5
    assert scene.metadata == {'frame_id': prompt['frame_id'], 'stamp': prompt['stamp']}
    text = '무엇이 보이나요?'
    messages = chat_messages(text, scene)
    assert [message['role'] for message in messages] == ['system', 'user']
    assert scene.system in messages[0]['content']
    content = json.loads(messages[1]['content'])
    assert content['question'] == text
    assert content['scene']['objects'][0]['class_name'] == 'cup'
    assert chat_messages(text, None)[1] == {'role': 'user', 'content': text}


@pytest.mark.parametrize('changes', [
    {'frame_id': 'other_camera'},
    {'stamp': {'sec': 0, 'nanosec': 0}},
    {'schema': True},
    {'messages': [{'role': 'system', 'content': 'missing scene'}]},
    {'messages': [{'role': 'assistant', 'content': 'invalid role'},
                  {'role': 'user', 'content': '{}'}]},
])
def test_invalid_scene_prompt(prompt, changes):
    """Reject scene prompts with invalid roles or conflicting provenance."""
    with pytest.raises(ValueError):
        read_scene({**prompt, **changes}, 0.0)


def test_request_modes():
    """Default to a standalone request and accept explicit scene opt-in."""
    assert read_request({'schema': 1, 'text': ' hello '}) == ('hello', False, 'text')
    assert read_request({'schema': 1, 'text': 'what is visible?', 'use_scene': True}) == (
        'what is visible?', True, 'text',
    )


def test_explicit_skill_mode():
    """Use decoder instructions only for explicitly marked model requests."""
    text, use_scene, mode = read_request({
        'schema': 1, 'text': 'Go to the kitchen.', 'mode': 'skill_command',
    })
    assert not use_scene
    assert chat_messages(text, None, mode)[0]['content'] == SKILL_PROMPT
    assert chat_messages(text, None)[0]['content'] != SKILL_PROMPT


@pytest.mark.parametrize('payload', [
    [], {'schema': True, 'text': 'hello'}, {'schema': 2, 'text': 'hello'},
    {'schema': 1, 'text': '   '}, {'schema': 1, 'text': 'hello', 'use_scene': 'true'},
    {'schema': 1, 'text': 'x' * 2_049},
    {'schema': 1, 'text': 'hello', 'mode': 'unexpected'},
])
def test_invalid_requests(payload):
    """Reject unsupported schemas, ambiguous modes, and invalid text."""
    with pytest.raises(ValueError):
        read_request(payload)


@pytest.mark.parametrize('reason', ['stop', 'length'])
def test_completion_text_and_finish_reason(reason):
    """Preserve generation text and expose when the token limit stopped it."""
    body = {'choices': [
        {'message': {'role': 'assistant', 'content': '컵'}, 'finish_reason': reason},
    ]}
    assert completion_response(json.dumps(body)) == {
        'status': 'ok', 'text': '컵', 'finish_reason': reason,
    }


@pytest.mark.parametrize('body', [
    b'{bad JSON', b'{"choices":[]}', b'{"choices":null}',
    b'{"choices":[{"message":{"role":"assistant","content":null},"finish_reason":"tool_calls"}]}',
])
def test_invalid_completions(body):
    """Classify failed parsing and responses without assistant text."""
    assert completion_response(body) == {'status': 'error', 'error': 'invalid_backend_response'}
