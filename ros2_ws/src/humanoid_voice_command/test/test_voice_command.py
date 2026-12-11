"""Verify supported commands and reject ambiguous or incomplete transcripts."""

import unicodedata

from humanoid_voice_command.voice_command_node import parse_intent, transcript_error
import pytest


@pytest.mark.parametrize('language,text,intent,arguments', [
    ('en', 'Please STOP moving!', 'stop_motion', {}),
    ('ko', '정지하세요.', 'stop_motion', {}),
    ('en', 'Look at the red cup, please.', 'look_at_object', {'object': 'red cup'}),
    ('en', 'Look at the red cup please.', 'look_at_object', {'object': 'red cup'}),
    ('ko', '빨간 컵을 봐 주세요.', 'look_at_object', {'object': '빨간 컵'}),
    ('en', 'Pick up a cup.', 'grasp_object', {'object': 'cup'}),
    ('ko', '컵을 집어주세요.', 'grasp_object', {'object': '컵'}),
    ('en', 'Hand me the cup.', 'handover', {'object': 'cup'}),
    ('ko', '컵을 건네 줘.', 'handover', {'object': '컵'}),
    ('en', 'Go to the kitchen.', 'walk_to', {'destination': 'kitchen'}),
    ('ko', '주방으로 가세요.', 'walk_to', {'destination': '주방'}),
])
def test_supported_phrases(language, text, intent, arguments):
    """Handle both normalized and decomposed forms of the selected phrases."""
    assert parse_intent(unicodedata.normalize('NFD', text), language) == (intent, arguments)


@pytest.mark.parametrize('language,text', [
    ('en', 'Do not stop.'),
    ('en', 'Stop?'),
    ('en', 'I heard someone say stop.'),
    ('en', 'Look at the.'),
    ('en', 'Go to the kitchen and stop.'),
    ('en', 'Pick up the cup or the book.'),
    ('ko', '멈추지 마세요.'),
    ('ko', '컵을 집고 책을 건네줘.'),
    ('ko', '주방으로 가지 마세요.'),
    ('ko', 'Stop.'),
])
def test_rejects_noncommands(language, text):
    """Require a single complete command in its declared language."""
    assert parse_intent(text, language) is None


@pytest.mark.parametrize('changes,reason', [
    ({}, None),
    ({'schema': True}, 'invalid_schema'),
    ({'is_final': 1}, 'not_final'),
    ({'result_type': 'partial'}, 'not_final'),
    ({'duplicate': True}, 'duplicate'),
    ({'duplicate': 'false'}, 'invalid_transcript'),
    ({'language': []}, 'unsupported_language'),
    ({'utterance_id': False}, 'invalid_transcript'),
    ({'end_stamp_ns': 100}, 'invalid_transcript'),
])
def test_final_envelope(changes, reason):
    """Reject malformed, partial, and duplicate messages from the STT stream."""
    payload = dict(schema=2, result_type='final', is_final=True, duplicate=False,
                   language='en', text='Stop.', utterance_id=1, source_frame_id='pc',
                   start_stamp_ns=100, end_stamp_ns=200)
    assert transcript_error({**payload, **changes}) == reason
