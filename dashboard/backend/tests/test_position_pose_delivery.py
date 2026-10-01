"""Pose submission must not succeed when DDS has no command receiver."""
from unittest.mock import Mock, patch

import pytest
from fastapi import HTTPException
from app import position_pose_execution_api as api


def test_missing_client_does_not_publish():
    publisher = Mock()
    publisher.get_subscription_count.return_value = 0
    with patch.object(api, "_get_ros_publisher", return_value=(Mock(), publisher, Mock())), patch.object(api.time, "monotonic", side_effect=[0.0, 2.1]):
        with pytest.raises(HTTPException) as exc:
            api._publish_ros_command({"request_id": "test"})
    assert exc.value.status_code == 503
    assert exc.value.detail["error"] == "position_trajectory_client_unavailable"
    publisher.publish.assert_not_called()


@pytest.mark.parametrize("counts", [[1], [0, 1]])
def test_ready_or_newly_discovered_client_publishes_once(counts):
    publisher = Mock()
    publisher.get_subscription_count.side_effect = counts
    message = Mock()
    with patch.object(api, "_get_ros_publisher", return_value=(Mock(), publisher, Mock(return_value=message))), patch.object(api.time, "sleep"):
        api._publish_ros_command({"request_id": "test"})
    publisher.publish.assert_called_once_with(message)
    assert message.data == '{"request_id":"test"}'


def test_execution_state_is_request_scoped_and_safety_expires():
    import json
    from types import SimpleNamespace
    with patch.object(api, '_POSE_STATES', {}), patch.object(api, '_SAFETY_STATE', {}), patch.object(api, '_get_ros_publisher'), patch.object(api.time, 'monotonic', return_value=10.0):
        api._receive_execution_state(SimpleNamespace(data=json.dumps({'request_id': 'one', 'stage': 'REJECTED'})), 'pose')
        api._receive_execution_state(SimpleNamespace(data=json.dumps({'request_id': 'two', 'stage': 'SUCCEEDED'})), 'pose')
        api._receive_execution_state(SimpleNamespace(data=json.dumps({'effective_authorization': False})), 'gate')
        assert api.position_execution_state('one')['state']['stage'] == 'REJECTED'
        assert api.position_execution_state('two')['state']['stage'] == 'SUCCEEDED'
        assert api.position_execution_state('missing')['state'] is None
        assert api.position_execution_state('one')['gate']['effective_authorization'] is False
        with patch.object(api.time, 'monotonic', return_value=13.0):
            assert api.position_execution_state('one')['gate'] is None


def test_execution_state_history_is_bounded():
    import json
    from types import SimpleNamespace
    with patch.object(api, '_POSE_STATES', {}):
        for i in range(150):
            api._receive_execution_state(SimpleNamespace(data=json.dumps({'request_id': str(i)})), 'pose')
        assert len(api._POSE_STATES) == 128
        assert '149' in api._POSE_STATES
        assert '0' not in api._POSE_STATES
