from __future__ import annotations

from copy import deepcopy
import hashlib
import math
from pathlib import Path

from fastapi import HTTPException
import pytest
import yaml

from app import calibration_calibrate_api as calibrate_api
from app.calibration_calibrate_api import (
    CalibrateAdjustmentRequest,
    _calibrate_adjustment_at_path,
    _initial_pose_joint_position,
    calculate_adjustment,
)
from app.calibration_mapping_api import (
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

MOTION_DB = (
    PROJECT_ROOT
    / "data"
    / "motion_library.db"
)


def _sha256(
    path: Path,
) -> str:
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

    # LAYER_09_10_24_TEST_FIXTURE_NEUTRALIZATION
    # Tests must not inherit commissioned production values.
    import yaml as _fixture_yaml
    _fixture_path = target
    _fixture_data = _fixture_yaml.safe_load(
        _fixture_path.read_text()
    )
    _fixture_joint = _fixture_data["joints"]["left_knee_joint"]
    _fixture_joint["can_number"] = None
    _fixture_joint["motor_id"] = None
    _fixture_joint["direction"] = 1
    _fixture_joint["adjust_rad"] = 0.0
    _fixture_joint["calibrated_limit_min_rad"] = None
    _fixture_joint["calibrated_limit_max_rad"] = None
    _fixture_joint["calibrated"] = False
    _fixture_path.write_text(
        _fixture_yaml.safe_dump(
            _fixture_data,
            sort_keys=False,
        )
    )

    return target


def _load(
    path: Path,
):
    return yaml.safe_load(
        path.read_text()
    )


def test_adjustment_formula_direction_positive() -> None:
    assert math.isclose(
        calculate_adjustment(
            0.1,
            1,
            0.4,
        ),
        -0.3,
        abs_tol=1e-12,
    )


def test_adjustment_formula_direction_negative() -> None:
    assert math.isclose(
        calculate_adjustment(
            0.1,
            -1,
            0.4,
        ),
        0.5,
        abs_tol=1e-12,
    )


@pytest.mark.parametrize(
    "q_initial,direction,q_raw",
    [
        (float("nan"), 1, 0.0),
        (0.0, 1, float("inf")),
        (0.0, 0, 0.0),
        (0.0, 2, 0.0),
    ],
)
def test_formula_rejects_invalid_inputs(
    q_initial,
    direction,
    q_raw,
) -> None:
    with pytest.raises(
        ValueError
    ):
        calculate_adjustment(
            q_initial,
            direction,
            q_raw,
        )


def test_initial_pose_source_is_canonical() -> None:
    q_initial, pose_name = (
        _initial_pose_joint_position(
            "left_knee_joint",
            database_path=MOTION_DB,
        )
    )

    assert math.isfinite(
        q_initial
    )

    assert pose_name


def test_unmapped_joint_rejected_without_write(
    tmp_path: Path,
) -> None:
    path = _copy_database(
        tmp_path
    )

    before = _sha256(
        path
    )

    with pytest.raises(
        HTTPException
    ) as exc:
        _calibrate_adjustment_at_path(
            path,
            "left_knee_joint",
            0.4,
            motion_database_path=MOTION_DB,
        )

    assert exc.value.status_code == 409
    assert _sha256(path) == before


def test_calibrate_positive_direction_changes_only_adjust_and_flag(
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

    before = _load(
        path
    )

    before_record = deepcopy(
        before["joints"]["left_knee_joint"]
    )

    q_initial, _ = (
        _initial_pose_joint_position(
            "left_knee_joint",
            database_path=MOTION_DB,
        )
    )

    result = _calibrate_adjustment_at_path(
        path,
        "left_knee_joint",
        0.4,
        motion_database_path=MOTION_DB,
    )

    after_record = _load(
        path
    )["joints"]["left_knee_joint"]

    expected = (
        q_initial
        - 1.0 * 0.4
    )

    assert result["saved"] is True
    assert result["calibrated"] is True
    assert math.isclose(
        result["adjust_rad"],
        expected,
        abs_tol=1e-12,
    )

    assert math.isclose(
        after_record["adjust_rad"],
        expected,
        abs_tol=1e-12,
    )

    assert after_record["calibrated"] is True

    for key, value in before_record.items():
        if key in {
            "adjust_rad",
            "calibrated",
        }:
            continue

        assert after_record[key] == value


def test_calibrate_negative_direction_formula(
    tmp_path: Path,
) -> None:
    path = _copy_database(
        tmp_path
    )

    data = _load(
        path
    )

    record = data[
        "joints"
    ][
        "left_knee_joint"
    ]

    record[
        "can_number"
    ] = 0

    record[
        "motor_id"
    ] = 7

    record[
        "direction"
    ] = -1

    from app.calibration_atomic_writer import (
        write_calibration_data,
    )

    write_calibration_data(
        path,
        data,
    )

    q_initial, _ = (
        _initial_pose_joint_position(
            "left_knee_joint",
            database_path=MOTION_DB,
        )
    )

    result = _calibrate_adjustment_at_path(
        path,
        "left_knee_joint",
        0.4,
        motion_database_path=MOTION_DB,
    )

    expected = (
        q_initial
        + 0.4
    )

    assert math.isclose(
        result["adjust_rad"],
        expected,
        abs_tol=1e-12,
    )


@pytest.mark.parametrize(
    "raw_position",
    [
        float("nan"),
        float("inf"),
        float("-inf"),
    ],
)
def test_nonfinite_raw_position_rejected_without_write(
    tmp_path: Path,
    raw_position: float,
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

    before = _sha256(
        path
    )

    with pytest.raises(
        HTTPException
    ) as exc:
        _calibrate_adjustment_at_path(
            path,
            "left_knee_joint",
            raw_position,
            motion_database_path=MOTION_DB,
        )

    assert exc.value.status_code == 422
    assert _sha256(path) == before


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

    before = _sha256(
        path
    )

    with pytest.raises(
        HTTPException
    ) as exc:
        _calibrate_adjustment_at_path(
            path,
            joint_name,
            0.0,
            motion_database_path=MOTION_DB,
        )

    assert exc.value.status_code == 404
    assert _sha256(path) == before


def test_public_endpoint_uses_configured_calibration_file(
    tmp_path: Path,
    monkeypatch,
) -> None:
    path = _copy_database(
        tmp_path
    )

    _update_mapping_at_path(
        path,
        "left_knee_joint",
        1,
        42,
    )

    monkeypatch.setattr(
        calibrate_api,
        "CALIBRATION_FILE",
        path,
    )

    monkeypatch.setattr(
        calibrate_api,
        "MOTION_LIBRARY_DB",
        MOTION_DB,
    )

    result = calibrate_api.calibrate_joint_adjustment(
        "left_knee_joint",
        CalibrateAdjustmentRequest(
            raw_position_rad=0.25,
        ),
    )

    assert result["saved"] is True
    assert result["calibrated"] is True
    assert result["can_number"] == 1
    assert result["motor_id"] == 42


def test_authoritative_files_exist() -> None:
    assert AUTHORITATIVE.is_file()
    assert MOTION_DB.is_file()
