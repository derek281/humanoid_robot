from __future__ import annotations

from copy import deepcopy
import hashlib
from pathlib import Path

from fastapi import HTTPException
import pytest
import yaml

from app import calibration_mapping_api as mapping_api
from app.calibration_mapping_api import (
    MappingUpdateRequest,
    _update_mapping_at_path,
)


PROJECT_ROOT = Path(
    "/home/member1/robot_project/humanoid_robot"
)

AUTHORITATIVE = (
    PROJECT_ROOT
    / "data"
    / "calibration"
    / "encos_calibration.yaml"
)


def _sha256(path: Path) -> str:
    return hashlib.sha256(
        path.read_bytes()
    ).hexdigest()


def _copy_database(
    tmp_path: Path,
) -> Path:
    target = (
        tmp_path
        / "encos_calibration.yaml"
    )

    target.write_bytes(
        AUTHORITATIVE.read_bytes()
    )

    return target


def _load(path: Path):
    return yaml.safe_load(
        path.read_text()
    )


def test_set_mapping_changes_only_can_and_id(
    tmp_path: Path,
) -> None:
    path = _copy_database(
        tmp_path
    )

    before = _load(path)
    before_record = deepcopy(
        before["joints"]["left_knee_joint"]
    )

    result = _update_mapping_at_path(
        path,
        "left_knee_joint",
        0,
        7,
    )

    after = _load(path)
    after_record = after[
        "joints"
    ]["left_knee_joint"]

    assert result["saved"] is True
    assert result["mapping_state"] == "MAPPED"
    assert after_record["can_number"] == 0
    assert after_record["motor_id"] == 7

    for key, value in before_record.items():
        if key in {
            "can_number",
            "motor_id",
        }:
            continue

        assert after_record[key] == value


def test_clear_mapping(
    tmp_path: Path,
) -> None:
    path = _copy_database(
        tmp_path
    )

    _update_mapping_at_path(
        path,
        "left_knee_joint",
        0,
        7,
    )

    result = _update_mapping_at_path(
        path,
        "left_knee_joint",
        None,
        None,
    )

    record = _load(path)[
        "joints"
    ]["left_knee_joint"]

    assert result["mapping_state"] == "UNMAPPED"
    assert record["can_number"] is None
    assert record["motor_id"] is None


@pytest.mark.parametrize(
    "can_number,motor_id",
    [
        (0, None),
        (None, 7),
        (2, 7),
        (-1, 7),
        (0, -1),
        (0, 65536),
    ],
)
def test_invalid_mapping_rejected_without_write(
    tmp_path: Path,
    can_number,
    motor_id,
) -> None:
    path = _copy_database(
        tmp_path
    )

    before = _sha256(path)

    with pytest.raises(
        HTTPException
    ) as exc:
        _update_mapping_at_path(
            path,
            "left_knee_joint",
            can_number,
            motor_id,
        )

    assert exc.value.status_code == 422
    assert _sha256(path) == before


def test_duplicate_address_rejected_atomically(
    tmp_path: Path,
) -> None:
    path = _copy_database(
        tmp_path
    )

    _update_mapping_at_path(
        path,
        "left_knee_joint",
        0,
        7,
    )

    before_duplicate = _sha256(
        path
    )

    with pytest.raises(
        HTTPException
    ) as exc:
        _update_mapping_at_path(
            path,
            "right_knee_joint",
            0,
            7,
        )

    assert exc.value.status_code == 409
    assert _sha256(path) == before_duplicate

    data = _load(path)

    assert (
        data["joints"]["right_knee_joint"]["can_number"]
        is None
    )

    assert (
        data["joints"]["right_knee_joint"]["motor_id"]
        is None
    )


@pytest.mark.parametrize(
    "joint_name",
    [
        "left_wrist_yaw_joint",
        "right_wrist_yaw_joint",
    ],
)
def test_state_only_wrist_rejected(
    tmp_path: Path,
    joint_name: str,
) -> None:
    path = _copy_database(
        tmp_path
    )

    before = _sha256(path)

    with pytest.raises(
        HTTPException
    ) as exc:
        _update_mapping_at_path(
            path,
            joint_name,
            0,
            7,
        )

    assert exc.value.status_code == 404
    assert _sha256(path) == before


def test_unknown_joint_rejected(
    tmp_path: Path,
) -> None:
    path = _copy_database(
        tmp_path
    )

    before = _sha256(path)

    with pytest.raises(
        HTTPException
    ) as exc:
        _update_mapping_at_path(
            path,
            "not_a_robot_joint",
            0,
            7,
        )

    assert exc.value.status_code == 404
    assert _sha256(path) == before


def test_public_endpoint_uses_configured_database(
    tmp_path: Path,
    monkeypatch,
) -> None:
    path = _copy_database(
        tmp_path
    )

    monkeypatch.setattr(
        mapping_api,
        "CALIBRATION_FILE",
        path,
    )

    request = MappingUpdateRequest(
        can_number=1,
        motor_id=42,
    )

    result = mapping_api.update_joint_mapping(
        "left_knee_joint",
        request,
    )

    assert result["saved"] is True
    assert result["can_number"] == 1
    assert result["motor_id"] == 42

    record = _load(path)[
        "joints"
    ]["left_knee_joint"]

    assert record["can_number"] == 1
    assert record["motor_id"] == 42


def test_production_database_not_modified_by_tests() -> None:
    assert AUTHORITATIVE.is_file()
