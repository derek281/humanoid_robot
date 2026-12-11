"""Verify the dashboard's operator review API without commanding ROS."""

from types import SimpleNamespace
from unittest.mock import Mock

from fastapi.testclient import TestClient
import pytest

from app import database, ops_store, skill_review_api
from app.main import app


REVIEW_ID = 'a' * 32
DECISION_URL = f'/api/ai/confirmations/{REVIEW_ID}/decision'
LOCAL_ORIGIN = 'http://127.0.0.1:8002'


@pytest.fixture
def ros(monkeypatch, tmp_path):
    monkeypatch.setattr(database, 'DB', tmp_path / 'dashboard.db')
    monkeypatch.setattr(ops_store, 'DATABASE_PATH', tmp_path / 'dashboard.db')
    client = SimpleNamespace(
        pending=Mock(return_value=[{'confirmation_id': REVIEW_ID}]),
        history=Mock(return_value=[{'state': 'proposed'}]),
        decisions=Mock(return_value=[{'state': 'rejected'}]),
        decide=Mock(return_value={'accepted': True, 'reason': 'approval_submitted'}),
    )
    monkeypatch.setattr(skill_review_api, 'review_client', lambda: client)
    return client


def test_dashboard_status_uses_services_independently(ros):
    with TestClient(app, base_url=LOCAL_ORIGIN, client=('127.0.0.1', 4500)) as client:
        ros.history.side_effect = skill_review_api.ReviewUnavailable('ROS service unavailable')
        payload = client.get('/api/ai/skills').json()
    assert payload['pending']['items'] == [{'confirmation_id': REVIEW_ID}]
    assert payload['history'] == {
        'available': False, 'items': [], 'error': 'ROS service unavailable',
    }
    assert payload['decisions'] == [{'state': 'rejected'}]
    assert payload['operator_controls'] is True


@pytest.mark.parametrize('peer,origin', [
    ('192.0.2.1', LOCAL_ORIGIN),
    ('127.0.0.1', 'http://example.com'),
    ('127.0.0.1', None),
])
def test_decision_requires_local_peer_and_same_origin(ros, peer, origin):
    headers = {'Origin': origin} if origin else {}
    with TestClient(app, base_url=LOCAL_ORIGIN, client=(peer, 4500)) as client:
        response = client.post(DECISION_URL, json={'decision': 'approve'}, headers=headers)
    assert response.status_code == 403
    ros.decide.assert_not_called()


def test_local_decision_validates_and_forwards_token(ros):
    with TestClient(app, base_url=LOCAL_ORIGIN, client=('127.0.0.1', 4500)) as client:
        headers = {'Origin': LOCAL_ORIGIN}
        assert client.post(DECISION_URL, json={'decision': 'yes'}, headers=headers).status_code == 422
        assert client.post(
            DECISION_URL.replace(REVIEW_ID, 'invalid'),
            json={'decision': 'approve'}, headers=headers,
        ).status_code == 422
        response = client.post(DECISION_URL, json={'decision': 'approve'}, headers=headers)
    ros.decide.assert_called_once_with(REVIEW_ID, 'approve')
    assert response.json() == {'accepted': True, 'reason': 'approval_submitted'}
