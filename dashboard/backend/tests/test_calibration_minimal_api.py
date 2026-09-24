from __future__ import annotations

import ast
import hashlib
from pathlib import Path

from fastapi import FastAPI, HTTPException
import yaml

from app.calibration_minimal_api import (
    ASIMOV_SPEC_FILE,
    CALIBRATION_FILE,
    COMMAND_JOINTS,
    calibration_contract,
    calibration_joint,
    calibration_table,
    router,
    validate_calibration_candidate,
)


def _sha256(path: Path) -> str:
    return hashlib.sha256(
        path.read_bytes()
    ).hexdigest()


def test_contract() -> None:
    data = calibration_contract()

    assert data["schema_version"] == 1
    assert data["architecture"] == "simplified_encos_calibration"
    assert data["command_joint_count"] == 23
    assert data["command_joints"] == list(COMMAND_JOINTS)

    assert data["state_only_joints"] == [
        "left_wrist_yaw_joint",
        "right_wrist_yaw_joint",
    ]

    assert data["mutation_enabled"] is True
    assert data["enabled_mutations"] == [
        "mapping",
        "calibrate_adjustment",
        "calibrated_limits",
    ]
    assert data["mapping_edit_enabled"] is True
    assert data["calibrate_adjustment_enabled"] is True
    assert data["calibrated_limit_edit_enabled"] is True
    assert (
        data["calibrated_limit_edit_endpoint"]
        == "/api/calibration/joints/{joint_name}/limits"
    )
    assert data["calibrated_limits_may_expand_specification"] is False
    assert (
        data["calibrate_adjustment_endpoint"]
        == "/api/calibration/joints/{joint_name}/calibrate"
    )
    assert data["generic_record_mutation_enabled"] is False
    assert data["motor_command_enabled"] is False
    assert data["trajectory_command_enabled"] is False
    assert data["controller_switch_enabled"] is False
    assert data["direct_can_command_enabled"] is False
    assert data["joint_state_publication_enabled"] is False

    assert data["authorization_policy"] == "JOINT_LIMIT_ONLY"


def test_table() -> None:
    response = calibration_table()

    assert response["schema_version"] == 1
    assert response["joint_count"] == 23

    rows = response["rows"]

    assert [
        row["joint_name"]
        for row in rows
    ] == list(COMMAND_JOINTS)

    assert all(
        row["joint_name"]
        not in {
            "left_wrist_yaw_joint",
            "right_wrist_yaw_joint",
        }
        for row in rows
    )


def test_joint_lookup() -> None:
    row = calibration_joint(
        "left_knee_joint"
    )

    assert row["joint_name"] == "left_knee_joint"
    assert "direction" in row
    assert "adjust_rad" in row
    assert "original_min_rad" in row
    assert "original_max_rad" in row
    assert "effective_min_rad" in row
    assert "effective_max_rad" in row

    try:
        calibration_joint(
            "left_wrist_yaw_joint"
        )
    except HTTPException as exc:
        assert exc.status_code == 404
        assert exc.detail == "UNKNOWN_COMMAND_JOINT"
    else:
        raise AssertionError(
            "state-only wrist must be rejected"
        )


def test_validate_does_not_save() -> None:
    before = _sha256(
        CALIBRATION_FILE
    )

    candidate = yaml.safe_load(
        CALIBRATION_FILE.read_text()
    )

    result = validate_calibration_candidate(
        candidate
    )

    after = _sha256(
        CALIBRATION_FILE
    )

    assert result["valid"] is True
    assert result["saved"] is False
    assert before == after


def test_router_surface() -> None:
    methods_by_path = {}

    for route in router.routes:
        path = getattr(
            route,
            "path",
            None,
        )

        methods = getattr(
            route,
            "methods",
            None,
        )

        if path and methods:
            methods_by_path[path] = set(methods)

    assert "/api/calibration/contract" in methods_by_path
    assert "/api/calibration/table" in methods_by_path
    assert "/api/calibration/joints/{joint_name}" in methods_by_path
    assert "/api/calibration/validate" in methods_by_path

    expected = {
        "/api/calibration/contract": {"GET"},
        "/api/calibration/table": {"GET"},
        "/api/calibration/joints/{joint_name}": {"GET"},
        "/api/calibration/validate": {"POST"},
    }

    for path, methods in expected.items():
        assert methods_by_path[path] == methods

    for path, methods in methods_by_path.items():
        assert path.startswith("/api/calibration")
        assert "PUT" not in methods
        assert "PATCH" not in methods
        assert "DELETE" not in methods

    retired_fragments = (
        "/enter",
        "/exit",
        "/select",
        "/command",
        "/session",
        "/ownership",
        "/status",
    )

    for path in methods_by_path:
        for fragment in retired_fragments:
            assert fragment not in path


def test_api_has_no_actuator_dependencies() -> None:
    source = Path(
        __file__
    ).parents[1] / "app" / "calibration_minimal_api.py"

    tree = ast.parse(
        source.read_text()
    )

    imported_roots = set()

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                imported_roots.add(
                    alias.name.split(".")[0]
                )

        elif isinstance(node, ast.ImportFrom):
            if node.module:
                imported_roots.add(
                    node.module.split(".")[0]
                )

    forbidden = {
        "rclpy",
        "can",
        "socketcan",
        "subprocess",
    }

    assert imported_roots.isdisjoint(
        forbidden
    )


def test_authoritative_sources_exist() -> None:
    assert CALIBRATION_FILE.is_file()
    assert ASIMOV_SPEC_FILE.is_file()
