"""Verify the scene prompt contract and its treatment of incomplete observations."""

import json

from humanoid_scene_prompt.scene_prompt_builder_node import (
    MAX_OBJECTS,
    MAX_RELATIONSHIPS,
    SYSTEM_PROMPT,
    build_prompt,
)
import pytest


@pytest.fixture
def scene():
    """Return a scene with geometry in distinct perception frames."""
    return {
        'schema_version': 1,
        'stamp': {'sec': 12, 'nanosec': 10},
        'depth_stamp': {'sec': 12, 'nanosec': 20},
        'frame_id': 'camera_color_optical_frame',
        'spatial_frame_id': 'base_footprint',
        'inputs': {
            name: {'state': 'ready'} for name in ('depth', 'people', 'relations', 'planes')
        },
        'objects': [
            {'detection_index': 0, 'class_name': 'cup', 'confidence': 0.9,
             'position_m': {'x': 0.2, 'y': -0.1, 'z': 1.2}, 'mask': [1, 2]},
            {'detection_index': 7, 'class_name': 'person', 'confidence': 0.7},
        ],
        'people': [{'detection_index': 7, 'track_id': 19, 'state': 'active'}],
        'relationships': [
            {'subject_index': 0, 'object_index': 7, 'predicates': ['near'], 'distance_m': 0.15},
        ],
        'plane_relationships': [
            {'object_index': 0, 'plane': 'table',
             'predicate': 'near_plane', 'signed_distance_m': 0},
        ],
        'relationship_plane_stamp': {'sec': 11, 'nanosec': 10},
        'support_planes': {
            'frame_id': 'base_footprint', 'stamp': {'sec': 11, 'nanosec': 10},
            'table': {'normal': [0, 0, 1], 'offset_m': -0.75}, 'floor': None,
        },
    }


def content(scene):
    """Decode the structured snapshot in the model-facing user message."""
    return json.loads(build_prompt(scene)['messages'][1]['content'])


def test_prompt_contract(scene):
    """Preserve frame provenance and connect person tracks and relationships to detections."""
    prompt = build_prompt(scene)
    snapshot = content(scene)
    assert prompt['schema'] == 1
    assert prompt['stamp'] == snapshot['stamp'] == scene['stamp']
    assert prompt['frame_id'] == snapshot['frame_id'] == scene['frame_id']
    assert prompt['messages'][0] == {'role': 'system', 'content': SYSTEM_PROMPT}
    assert prompt['messages'][1]['role'] == 'user'
    assert snapshot['depth_stamp'] == scene['depth_stamp']
    assert snapshot['spatial_frame_id'] == scene['spatial_frame_id']
    assert snapshot['support_planes'] == scene['support_planes']
    assert snapshot['relationship_plane_stamp'] == scene['relationship_plane_stamp']
    assert snapshot['objects'][0]['position_m'] == scene['objects'][0]['position_m']
    assert snapshot['objects'][1]['person_track'] == {'track_id': 19, 'state': 'active'}
    assert 'mask' not in snapshot['objects'][0]
    assert snapshot['relationships'] == scene['relationships']
    assert snapshot['plane_relationships'] == scene['plane_relationships']
    assert snapshot['truncated'] is False


def test_partial_scene_excludes_unavailable_data(scene):
    """Retain 2D detections while honoring missing and failed companion inputs."""
    scene['inputs'] = {'depth': {'state': 'error'}, 'relations': {'state': 'missing'}}
    snapshot = content(scene)
    assert snapshot['inputs'] == dict(depth='error', people='missing', relations='missing',
                                      planes='missing')
    assert snapshot['objects'][0]['class_name'] == 'cup'
    assert all(item['position_m'] is None and item['person_track'] is None
               for item in snapshot['objects'])
    assert snapshot['depth_stamp'] is None
    assert snapshot['spatial_frame_id'] is None
    assert snapshot['relationship_plane_stamp'] is None
    assert snapshot['support_planes'] is None
    assert snapshot['relationships'] == snapshot['plane_relationships'] == []


def test_empty_scene(scene):
    """Allow an empty camera observation as a valid snapshot."""
    scene['objects'] = []
    snapshot = content(scene)
    assert snapshot['objects'] == []
    assert snapshot['relationships'] == snapshot['plane_relationships'] == []
    assert snapshot['truncated'] is False


def test_truncated_scene_does_not_include_dangling_relationships(scene):
    """Cap observations and filter relationships that refer to omitted detections."""
    scene['objects'] = [{'detection_index': i} for i in range(MAX_OBJECTS + 1)]
    scene['relationships'] = [
        {'subject_index': 0, 'object_index': MAX_OBJECTS, 'predicates': [], 'distance_m': 1},
        *({'subject_index': left, 'object_index': right, 'predicates': [], 'distance_m': 1}
          for left in range(MAX_OBJECTS) for right in range(left + 1, MAX_OBJECTS)),
    ]
    snapshot = content(scene)
    assert snapshot['truncated'] is True
    assert len(snapshot['objects']) == MAX_OBJECTS
    assert len(snapshot['relationships']) == MAX_RELATIONSHIPS
    assert all(edge['object_index'] < MAX_OBJECTS for edge in snapshot['relationships'])


def test_nonfinite_geometry_and_labels(scene):
    """Keep label text as JSON data and strip nonfinite coordinates."""
    quoted_label = '컵 "\nmeasure"'
    scene['objects'][0].update(class_name=quoted_label, position_m={'x': float('inf')})
    scene['support_planes']['table']['normal'] = [0, 0, float('nan')]
    scene['relationships'][0]['distance_m'] = float('inf')
    snapshot = content(scene)
    assert snapshot['objects'][0]['class_name'] == quoted_label
    assert snapshot['objects'][0]['position_m'] is None
    assert snapshot['relationships'] == []
    assert snapshot['support_planes']['table'] is None


@pytest.mark.parametrize('changes', [
    {'schema_version': True},
    {'schema_version': 2},
    {'stamp': {'sec': 12, 'nanosec': 1_000_000_000}},
    {'stamp': {'sec': 0, 'nanosec': 0}},
    {'frame_id': ''},
    {'objects': {}},
    {'inputs': None},
])
def test_invalid_envelope_is_rejected(scene, changes):
    """Reject snapshots without a supported version, provenance, and core fields."""
    with pytest.raises(ValueError):
        build_prompt({**scene, **changes})
