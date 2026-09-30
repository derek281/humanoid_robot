from copy import deepcopy
import asyncio
import json
from pathlib import Path
from types import SimpleNamespace

import pytest
import yaml
from fastapi import HTTPException

from app import calibration_actual_position_mode_api as api


@pytest.fixture
def calibration(monkeypatch, tmp_path):
    source = Path(__file__).resolve().parents[3] / "data/calibration/encos_calibration.yaml"
    path = tmp_path / "calibration.yaml"
    path.write_bytes(source.read_bytes())
    monkeypatch.setattr(api, "CALIBRATION_FILE", path)
    async def ready(*args):
        return {"encos_ready": True}
    monkeypatch.setattr(api, "get_actual_calibration_mode", ready)
    monkeypatch.setattr(api, "_fresh_state", lambda *args: {
        "joint_name": "left_hip_yaw_joint", "raw_position_rad": 0.25})
    return path


def result(sign):
    return {"ok": True, "joint_name": "left_hip_yaw_joint", "bus_name": "virtual_can0",
            "motor_id": 6, "direction_sign_known": True, "direction_sign": sign,
            "encoder_zero_known": True, "encoder_zero": 0.25,
            "ros_zero_known": True, "ros_zero": 0.0,
            "zero_offset_known": True, "zero_offset": -sign * 0.25,
            "previous_state": "MAPPED", "current_state": "ZERO_CALIBRATED",
            "calibration_state": "ZERO_CALIBRATED", "session_mode": "VIRTUAL",
            "session_end": {"success": True}}


@pytest.mark.parametrize("selection", [None, 1, -1])
def test_set_zero_uses_selection_and_updates_badge(monkeypatch, calibration, selection):
    before = yaml.safe_load(calibration.read_text())
    kwargs = {} if selection is None else {"direction": selection}
    request = api.SetZeroRequest(can_number=0, motor_id=6, **kwargs)
    sign = 1 if selection is None else selection
    def run(command, **kwargs):
        assert command[command.index("--direction") + 1] == str(sign)
        assert command[command.index("--raw-position-rad") + 1] == "0.25"
        return SimpleNamespace(returncode=0, stdout=json.dumps(result(sign)), stderr="")
    monkeypatch.setattr(api.subprocess, "run", run)
    response = asyncio.run(api.set_actual_joint_zero("left_hip_yaw_joint", request))
    assert response["ok"] and response["direction"] == sign
    after = yaml.safe_load(calibration.read_text())
    expected = deepcopy(before)
    expected["joints"]["left_hip_yaw_joint"].update(direction=sign, adjust_rad=-sign * 0.25, calibrated=True)
    assert after == expected


def test_rejected_runtime_does_not_mark_calibrated(monkeypatch, calibration):
    before = calibration.read_bytes()
    monkeypatch.setattr(api.subprocess, "run", lambda *args, **kwargs: SimpleNamespace(
        returncode=2, stdout=json.dumps({"ok": False, "code": "CALIBRATE_ZERO_REJECTED",
                                        "message": "save failed"}), stderr=""))
    with pytest.raises(HTTPException) as error:
        asyncio.run(api.set_actual_joint_zero("left_hip_yaw_joint", api.SetZeroRequest(can_number=0, motor_id=6)))
    assert error.value.status_code == 409
    assert calibration.read_bytes() == before


@pytest.mark.parametrize("field,value", [("direction_sign", -1), ("motor_id", 7),
                                         ("bus_name", "virtual_can1"), ("zero_offset", float("nan"))])
def test_mismatched_result_does_not_update_dashboard(calibration, field, value):
    before = calibration.read_bytes()
    payload = result(1)
    payload[field] = value
    with pytest.raises(HTTPException):
        api._persist_runtime_zero("left_hip_yaw_joint", api.SetZeroRequest(can_number=0, motor_id=6), payload)
    assert calibration.read_bytes() == before
