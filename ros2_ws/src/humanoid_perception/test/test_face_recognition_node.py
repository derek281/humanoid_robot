"""ROS wrapper regression tests for face_recognition_node (needs rclpy + models).

Covers: readiness state changes must never crash the node (rclpy logger
severity regression found in live validation), and service handlers must
fail the call, not the node.
"""

from pathlib import Path

import pytest

rclpy = pytest.importorskip('rclpy')
pytest.importorskip('humanoid_perception_msgs')

from humanoid_perception.face_readiness import (  # noqa: E402
    evaluate_readiness, ReadinessInputs)

ARCFACE = Path('/home/member1/robot_project/offline_packages/models/face_recognition/production/'
               'arcface.onnx')


@pytest.fixture
def node(tmp_path):
    if not ARCFACE.is_file():
        pytest.skip('ArcFace model not installed')
    from humanoid_perception.face_identity_db import FaceIdentityDB
    from humanoid_perception.face_recognition_node import FaceRecognitionNode
    db_path = tmp_path / 'face_identity.db'
    FaceIdentityDB(str(db_path)).close()
    rclpy.init(args=['--ros-args', '-p', f'database_path:={db_path}',
                     '-p', 'expected_arcface_sha256:=""'])
    instance = FaceRecognitionNode()
    yield instance
    instance.destroy_node()
    rclpy.shutdown()


GOOD = ReadinessInputs(model_loaded=True, model_file_ok=True, model_hash_ok=True,
                       database_ok=True, schema_ok=True, integrity_ok=True,
                       revision_ok=True, input_ok=True, input_error='')


def test_readiness_transitions_do_not_crash(node):
    for change in ({}, {'database_ok': False}, {}, {'input_ok': False},
                   {'duplicate_person_ids': ('psn_x',)}, {}):
        status = evaluate_readiness(ReadinessInputs(**{**GOOD.__dict__, **change}))
        node._publish_readiness(status)
        node._publish_readiness(status, periodic=True)
    node._readiness_timer()


def test_service_handlers_fail_calls_not_node(node):
    from humanoid_perception_msgs.srv import CreateFacePerson, EnrollFace, GetFaceDatabaseInfo
    create = node._safe(node._srv_create_person)
    for bad in ('[1, 2]', '{bad'):
        response = create(CreateFacePerson.Request(display_name='Ann', metadata_json=bad),
                          CreateFacePerson.Response())
        assert response.success is False
    response = create(CreateFacePerson.Request(display_name='Ann'), CreateFacePerson.Response())
    assert response.success and response.person_id.startswith('psn_')

    enroll = node._safe(node._srv_enroll_face)
    result = enroll(EnrollFace.Request(person_id=response.person_id), EnrollFace.Response())
    assert result.success is False and result.result_code == 'NO_FACE'

    info = node._safe(node._srv_get_database_info)(
        GetFaceDatabaseInfo.Request(), GetFaceDatabaseInfo.Response())
    assert info.success and info.person_count == 1 and info.runtime_model_id == 'w600k_r50'

    def explode(request, response):
        raise RuntimeError('boom')
    failed = node._safe(explode)(GetFaceDatabaseInfo.Request(), GetFaceDatabaseInfo.Response())
    assert failed.success is False and 'boom' in failed.message
