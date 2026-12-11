"""Test scene pairing, image crops and conservative target selection."""

from array import array
import base64
from collections import deque
from types import SimpleNamespace
import time

import cv2
from humanoid_vla import vla_node
import numpy as np
import pytest


def test_read_scene():
    """Retain indexed detections with valid image-space boxes."""
    key, size, candidates = vla_node.read_scene({
        'schema_version': 1, 'frame_id': 'camera', 'stamp': {'sec': 10, 'nanosec': 5},
        'image_width': 640, 'image_height': 480,
        'objects': [
            {'detection_index': 7, 'class_name': 'cup',
             'bbox_xyxy': {'x1': 5, 'y1': 6, 'x2': 30, 'y2': 35}},
            {'detection_index': 8, 'class_name': 'person',
             'bbox_xyxy': {'x1': 9, 'y1': 8, 'x2': 1, 'y2': 28}},
        ],
    })
    assert key == ('camera', 10, 5)
    assert size == (640, 480)
    assert candidates == (vla_node.Candidate(7, 'cup', (5, 6, 30, 35)),)


def test_exact_pair_and_latest_match():
    """Require matching frame, acquisition timestamp and image dimensions."""
    now = time.monotonic()
    image = SimpleNamespace(width=10, height=8)
    keys = [('camera', 1, index) for index in range(3)]
    node = SimpleNamespace(
        frames=deque([(key, now, image) for key in keys]), frame_age=2.0,
        scenes=deque([(keys[0], ((10, 8), ())), (keys[1], ((10, 9), ())),
                      (('other', 1, 2), ((10, 8), ()))]),
    )
    key, selected, _ = vla_node.VlaNode.latest_pair(node)
    assert key == keys[0] and selected is image
    node.frames[0] = (keys[0], now - 5, image)
    assert vla_node.VlaNode.latest_pair(node) is None


@pytest.mark.parametrize('encoding,packed', [('rgb8', [240, 30, 10]), ('bgr8', [10, 30, 240])])
def test_crop_with_unaligned_row_padding(encoding, packed):
    """Handle channel order, row padding and clipping to the image bounds."""
    image = SimpleNamespace(width=20, height=20, step=62, encoding=encoding,
                            data=array('B', (packed * 20 + [0, 0]) * 20))
    candidate = vla_node.Candidate(0, 'cup', (-5, 5, 15, 40))
    data_url = vla_node.candidate_image(image, candidate)
    assert data_url.startswith('data:image/jpeg;base64,')
    data = np.frombuffer(base64.b64decode(data_url.split(',', 1)[1]), dtype=np.uint8)
    crop = cv2.imdecode(data, cv2.IMREAD_COLOR)
    assert crop.shape == (15, 15, 3)
    assert crop[:, :, 2].min() >= 235
    assert crop[:, :, 0].max() <= 15


def test_class_selection():
    """Keep both cups when the language requests a cup of a particular color."""
    rows = tuple(vla_node.Candidate(i, label, ()) for i, label in enumerate(
        ('cup', 'cup', 'bottle'),
    ))
    assert list(vla_node.relevant_candidates(rows, 'red CUP')) == list(rows[:2])
    assert vla_node.relevant_candidates(rows, 'a cupboard') == rows


@pytest.mark.parametrize('decisions,selected,reason', [
    (['no', 'yes'], 1, None),
    (['yes', 'yes'], None, 'ambiguous_target'),
    (['no', 'no'], None, 'no_target'),
    (['yes', 'unsure'], None, 'uncertain_target'),
    (['no', 'unsure'], None, 'uncertain_target'),
    (['no', 'backend_timeout'], None, 'backend_timeout'),
])
def test_ground_target(decisions, selected, reason):
    """Select only a unique affirmative match with every alternative ruled out."""
    candidates = tuple(vla_node.Candidate(i, 'cup', ()) for i in range(2))

    def judge(_image, candidate, _query):
        decision = decisions[candidate.detection_index]
        return (None, decision) if decision.startswith('backend_') else (decision, None)

    result, rejection = vla_node.ground_target(None, candidates, 'red cup', judge)
    assert result == (None if selected is None else candidates[selected])
    assert rejection == reason


@pytest.mark.parametrize('text,finish,expected', [
    ('{"match":"yes"}', 'stop', ('yes', None)),
    ('{"match":"yes"}', 'length', (None, 'invalid_model_decision')),
    ('{"match":true}', 'stop', (None, 'invalid_model_decision')),
    ('{"match":"yes","id":9}', 'stop', (None, 'invalid_model_decision')),
    ('yes', 'stop', (None, 'invalid_model_decision')),
])
def test_model_contract(monkeypatch, text, finish, expected):
    """Send image plus language and accept only a completed constrained decision."""
    def complete(_port, _timeout, _model, _max_tokens, messages, **options):
        content = messages[0]['content']
        assert content[0]['image_url']['url'] == 'data:image/jpeg;base64,AAAA'
        assert 'red cup' in content[1]['text']
        assert options == {'response_format': vla_node.MATCH_FORMAT, 'cache_prompt': False}
        return {'status': 'ok', 'text': text, 'finish_reason': finish}

    monkeypatch.setattr(vla_node, 'complete', complete)
    monkeypatch.setattr(vla_node, 'candidate_image', lambda *_: 'data:image/jpeg;base64,AAAA')
    candidate = vla_node.Candidate(0, 'cup', ())
    assert vla_node.model_match(8081, 2.0, 'model', None, candidate, 'red cup') == expected
