from __future__ import annotations

from copy import deepcopy
import hashlib
import math
from pathlib import Path

from fastapi import HTTPException
import pytest
import yaml

from app import calibration_limits_api as limits_api
from app.calibration_limits_api import (
    CalibratedLimitUpdateRequest,
    _update_limits_at_path,
)
from app.engineering_joint_limits import (
    load_engineering_joint_limits,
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

SPEC_FILE = (
    PROJECT_ROOT
    / "ros2_ws"
    / "src"
    / "humanoid_hardware"
    / "config"
    / "asimov_v1_joint_map.yaml"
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

    return target


def _load(
    path: Path,
):
    return yaml.safe_load(
        path.read_text()
    )


def _narrow_pair(
    joint_name: str,
) -> tuple[float, float, float, float]:
    limit = load_engineering_joint_limits(
        SPEC_FILE
    )[joint_name]

    span = (
        limit.upper_rad
        - limit.lower_rad
    )

    minimum = (
        limit.lower_rad
        + 0.10 * span
    )

    maximum = (
        limit.upper_rad
        - 0.10 * span
    )

    return (
        limit.lower_rad,
        limit.upper_rad,
        minimum,
        maximum,
    )


def test_narrow_limits_persist_only_limit_fields(
    tmp_path: Path,
) -> None:
    path = _copy_database(
        tmp_path
    )

    (
        original_min,
        original_max,
        calibrated_min,
        calibrated_max,
    ) = _narrow_pair(
        "left_knee_joint"
    )

    before = _load(
        path
    )

    before_record = deepcopy(
        before[
            "joints"
        ][
            "left_knee_joint"
        ]
    )

    result = _update_limits_at_path(
        path,
        "left_knee_joint",
        calibrated_min,
        calibrated_max,
        specification_path=SPEC_FILE,
    )

    after_record = _load(
        path
    )[
        "joints"
    ][
        "left_knee_joint"
    ]

    assert result["saved"] is True
    assert result["calibrated_limits_configured"] is True
    assert result["original_min_rad"] == original_min
    assert result["original_max_rad"] == original_max

    assert math.isclose(
        result["effective_min_rad"],
        calibrated_min,
        abs_tol=1e-12,
    )

    assert math.isclose(
        result["effective_max_rad"],
        calibrated_max,
        abs_tol=1e-12,
    )

    assert math.isclose(
        after_record[
            "calibrated_limit_min_rad"
        ],
        calibrated_min,
        abs_tol=1e-12,
    )

    assert math.isclose(
        after_record[
            "calibrated_limit_max_rad"
        ],
        calibrated_max,
        abs_tol=1e-12,
    )

    for key, value in before_record.items():
        if key in {
            "calibrated_limit_min_rad",
            "calibrated_limit_max_rad",
        }:
            continue

        assert (
            after_record[key]
            == value
        )


def test_clear_limits_restores_original_effective_envelope(
    tmp_path: Path,
) -> None:
    path = _copy_database(
        tmp_path
    )

    (
        original_min,
        original_max,
        calibrated_min,
        calibrated_max,
    ) = _narrow_pair(
        "left_knee_joint"
    )

    _update_limits_at_path(
        path,
        "left_knee_joint",
        calibrated_min,
        calibrated_max,
        specification_path=SPEC_FILE,
    )

    result = _update_limits_at_path(
        path,
        "left_knee_joint",
        None,
        None,
        specification_path=SPEC_FILE,
    )

    record = _load(
        path
    )[
        "joints"
    ][
        "left_knee_joint"
    ]

    assert result["calibrated_limits_configured"] is False
    assert result["effective_min_rad"] == original_min
    assert result["effective_max_rad"] == original_max
    assert record["calibrated_limit_min_rad"] is None
    assert record["calibrated_limit_max_rad"] is None


@pytest.mark.parametrize(
    "minimum,maximum",
    [
        (0.1, None),
        (None, 0.2),
        (float("nan"), 0.2),
        (0.1, float("inf")),
        (0.2, 0.2),
        (0.3, 0.2),
    ],
)
def test_invalid_pair_rejected_without_write(
    tmp_path: Path,
    minimum,
    maximum,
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
        _update_limits_at_path(
            path,
            "left_knee_joint",
            minimum,
            maximum,
            specification_path=SPEC_FILE,
        )

    assert exc.value.status_code == 422
    assert _sha256(path) == before


def test_min_cannot_expand_below_original(
    tmp_path: Path,
) -> None:
    path = _copy_database(
        tmp_path
    )

    limit = load_engineering_joint_limits(
        SPEC_FILE
    )[
        "left_knee_joint"
    ]

    before = _sha256(
        path
    )

    with pytest.raises(
        HTTPException
    ) as exc:
        _update_limits_at_path(
            path,
            "left_knee_joint",
            limit.lower_rad - 0.01,
            limit.upper_rad - 0.01,
            specification_path=SPEC_FILE,
        )

    assert exc.value.status_code == 422
    assert _sha256(path) == before


def test_max_cannot_expand_above_original(
    tmp_path: Path,
) -> None:
    path = _copy_database(
        tmp_path
    )

    limit = load_engineering_joint_limits(
        SPEC_FILE
    )[
        "left_knee_joint"
    ]

    before = _sha256(
        path
    )

    with pytest.raises(
        HTTPException
    ) as exc:
        _update_limits_at_path(
            path,
            "left_knee_joint",
            limit.lower_rad + 0.01,
            limit.upper_rad + 0.01,
            specification_path=SPEC_FILE,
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
        _update_limits_at_path(
            path,
            joint_name,
            -0.1,
            0.1,
            specification_path=SPEC_FILE,
        )

    assert exc.value.status_code == 404
    assert _sha256(path) == before


def test_unknown_joint_rejected(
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
        _update_limits_at_path(
            path,
            "not_a_joint",
            -0.1,
            0.1,
            specification_path=SPEC_FILE,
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

    (
        original_min,
        original_max,
        calibrated_min,
        calibrated_max,
    ) = _narrow_pair(
        "left_knee_joint"
    )

    monkeypatch.setattr(
        limits_api,
        "CALIBRATION_FILE",
        path,
    )

    monkeypatch.setattr(
        limits_api,
        "ASIMOV_SPEC_FILE",
        SPEC_FILE,
    )

    result = (
        limits_api.update_joint_calibrated_limits(
            "left_knee_joint",
            CalibratedLimitUpdateRequest(
                calibrated_limit_min_rad=calibrated_min,
                calibrated_limit_max_rad=calibrated_max,
            ),
        )
    )

    assert result["saved"] is True
    assert result["original_min_rad"] == original_min
    assert result["original_max_rad"] == original_max


def test_authoritative_sources_exist() -> None:
    assert AUTHORITATIVE.is_file()
    assert SPEC_FILE.is_file()
