#!/usr/bin/env python3

"""Perform final acceptance for Component 00-06 MuJoCo simulation.

This tool verifies:

- preserved original MJCF checksum;
- required source files;
- Python syntax;
- enhanced Xacro expansion;
- expanded URDF validity;
- prior section JSON reports;
- live ROS controller states;
- unclaimed effort interfaces;
- required ROS topics;
- state and sensor numerical validation;
- safety diagnostics;
- final documentation generation.

The tool creates:

1. component_00_06_final_acceptance.json
2. COMPONENT_00_06_FINAL_HANDOFF_2026-07-22.md

The component is marked passed only when every mandatory check passes.
"""

from __future__ import annotations

import hashlib
import json
import subprocess
from datetime import datetime
from pathlib import Path
from typing import Any


PROJECT_ROOT = Path(
    "/home/member1/robot_project/humanoid_robot"
)

PACKAGE_ROOT = (
    PROJECT_ROOT
    / "ros2_ws/src/humanoid_mujoco"
)

LOG_ROOT = (
    PROJECT_ROOT
    / "ros2_ws/logs/component_00_06"
)

FINAL_ROOT = (
    LOG_ROOT
    / "final_acceptance"
)

DOCS_ROOT = (
    PACKAGE_ROOT
    / "docs"
)

ORIGINAL_MJCF = (
    PACKAGE_ROOT
    / "models/asimo/xmls/asimov.xml"
)

CANONICAL_MJCF = (
    PACKAGE_ROOT
    / "models/asimo/xmls/asimov_integration.xml"
)

FIXED_MJCF = (
    PACKAGE_ROOT
    / "models/asimo/xmls/asimov_fixed_base_regression.xml"
)

ENHANCED_XACRO = (
    PACKAGE_ROOT
    / "urdf/asimov_mujoco_control_sensors.urdf.xacro"
)

EXPANDED_URDF = (
    FINAL_ROOT
    / "asimov_mujoco_control_sensors.final.urdf"
)

FINAL_REPORT = (
    FINAL_ROOT
    / "component_00_06_final_acceptance.json"
)

FINAL_HANDOFF = (
    DOCS_ROOT
    / "COMPONENT_00_06_FINAL_HANDOFF_2026-07-22.md"
)

EXPECTED_ORIGINAL_SHA256 = (
    "fb10028f0b4c8fd07fee2046fd6d70a98"
    "ae8405947d79a0ae7366f8a6b1dec0e"
)

EXPECTED_CONTROLLER_STATES = {
    "joint_state_broadcaster": "active",
    "safe_effort_controller": "inactive",
    "pelvis_imu_broadcaster": "active",
    "left_foot_ft_broadcaster": "active",
    "right_foot_ft_broadcaster": "active",
}

REQUIRED_TOPICS = {
    "/clock",
    "/joint_states",
    "/dynamic_joint_states",
    "/mujoco_actuators_states",
    "/simulator/floating_base_state",
    "/pelvis_imu_broadcaster/imu",
    "/left_foot_ft_broadcaster/wrench",
    "/right_foot_ft_broadcaster/wrench",
    "/left_foot/force_z",
    "/right_foot/force_z",
    "/left_foot/normal_force",
    "/right_foot/normal_force",
    "/left_foot/contact",
    "/right_foot/contact",
    "/foot_contact_state",
    "/diagnostics",
}

REQUIRED_REPORTS = {
    "sensor_preparation": (
        LOG_ROOT
        / "state_publication/sensor_preparation_report.json"
    ),
    "simulation_control": (
        LOG_ROOT
        / "simulation_control/simulation_control_synced_report.json"
    ),
    "safety_manifest": (
        LOG_ROOT
        / "safety/asimov_safety_manifest.json"
    ),
    "invalid_requests": (
        LOG_ROOT
        / "safety/invalid_request_report.json"
    ),
    "offline_base_regression": (
        LOG_ROOT
        / "base_mode_regression/offline_fixed_floating_report.json"
    ),
    "floating_runtime": (
        LOG_ROOT
        / "base_mode_regression/floating_runtime_signature.json"
    ),
    "fixed_runtime": (
        LOG_ROOT
        / "base_mode_regression/fixed_runtime_signature.json"
    ),
    "base_mode_final": (
        LOG_ROOT
        / "base_mode_regression/fixed_floating_final_report.json"
    ),
}

REQUIRED_SOURCE_FILES = [
    CANONICAL_MJCF,
    FIXED_MJCF,
    ENHANCED_XACRO,
    PACKAGE_ROOT / "launch/asimov_mujoco_control.launch.py",
    PACKAGE_ROOT / "launch/asimov_mujoco_state_sensors.launch.py",
    PACKAGE_ROOT / "launch/asimov_mujoco_fixed_base_sensors.launch.py",
    PACKAGE_ROOT / "config/asimov_mujoco_controllers.yaml",
    PACKAGE_ROOT / "config/safe_effort_controller.yaml",
    PACKAGE_ROOT / "config/asimov_state_sensor_controller_types.yaml",
    PACKAGE_ROOT / "config/pelvis_imu_broadcaster.yaml",
    PACKAGE_ROOT / "config/left_foot_ft_broadcaster.yaml",
    PACKAGE_ROOT / "config/right_foot_ft_broadcaster.yaml",
    PACKAGE_ROOT / "tools/foot_contact_state_publisher.py",
    PACKAGE_ROOT / "tools/validate_state_sensor_runtime.py",
    PACKAGE_ROOT / "tools/validate_simulation_control_synced.py",
    PACKAGE_ROOT / "tools/generate_asimov_safety_manifest.py",
    PACKAGE_ROOT / "tools/validate_invalid_simulator_requests.py",
    PACKAGE_ROOT / "tools/asimov_sim_safety_watchdog.py",
    PACKAGE_ROOT / "tools/prepare_fixed_floating_regression.py",
    PACKAGE_ROOT / "tools/capture_base_mode_runtime.py",
    PACKAGE_ROOT / "tools/compare_base_mode_regression.py",
]


def sha256(path: Path) -> str:
    """Calculate one SHA-256 checksum."""

    return hashlib.sha256(
        path.read_bytes()
    ).hexdigest()


def run_command(
    command: list[str],
    timeout_seconds: float = 30.0,
) -> dict[str, Any]:
    """Run one bounded command and preserve its output."""

    try:
        result = subprocess.run(
            command,
            capture_output=True,
            text=True,
            check=False,
            timeout=timeout_seconds,
        )

        return {
            "completed": True,
            "return_code": result.returncode,
            "stdout": result.stdout,
            "stderr": result.stderr,
        }

    except Exception as error:
        return {
            "completed": False,
            "return_code": None,
            "stdout": "",
            "stderr": (
                f"{type(error).__name__}: {error}"
            ),
        }


def read_report_status(
    path: Path,
) -> dict[str, Any]:
    """Read one JSON acceptance report."""

    if not path.is_file():
        return {
            "exists": False,
            "status": "missing",
            "error": (
                f"Report does not exist: {path}"
            ),
        }

    try:
        content = json.loads(
            path.read_text(
                encoding="utf-8"
            )
        )

    except Exception as error:
        return {
            "exists": True,
            "status": "invalid",
            "error": (
                f"{type(error).__name__}: {error}"
            ),
        }

    return {
        "exists": True,
        "status": content.get(
            "status",
            "unknown",
        ),
        "content": content,
    }


def parse_controller_states(
    output: str,
) -> dict[str, str]:
    """Parse ros2 control list_controllers output."""

    states: dict[str, str] = {}

    for line in output.splitlines():
        fields = line.split()

        if len(fields) >= 3:
            states[fields[0]] = fields[-1]

    return states


FINAL_ROOT.mkdir(
    parents=True,
    exist_ok=True,
)

DOCS_ROOT.mkdir(
    parents=True,
    exist_ok=True,
)

checks: dict[str, bool] = {}
details: dict[str, Any] = {}

# ------------------------------------------------------------------
# Original and generated model integrity
# ------------------------------------------------------------------

checks["original_mjcf_exists"] = (
    ORIGINAL_MJCF.is_file()
)

if checks["original_mjcf_exists"]:
    original_checksum = sha256(
        ORIGINAL_MJCF
    )

else:
    original_checksum = "<missing>"

details["original_mjcf_sha256"] = (
    original_checksum
)

checks["original_mjcf_checksum_preserved"] = (
    original_checksum
    == EXPECTED_ORIGINAL_SHA256
)

checks["canonical_mjcf_exists"] = (
    CANONICAL_MJCF.is_file()
)

checks["fixed_regression_mjcf_exists"] = (
    FIXED_MJCF.is_file()
)

# ------------------------------------------------------------------
# Required source-file audit
# ------------------------------------------------------------------

missing_source_files = [
    str(path)
    for path in REQUIRED_SOURCE_FILES
    if not path.is_file()
]

details["missing_source_files"] = (
    missing_source_files
)

checks["all_required_source_files_exist"] = (
    not missing_source_files
)

# ------------------------------------------------------------------
# Python syntax audit
# ------------------------------------------------------------------

python_files = sorted(
    list(
        (PACKAGE_ROOT / "tools").glob(
            "*.py"
        )
    )
    + list(
        (PACKAGE_ROOT / "launch").glob(
            "*.py"
        )
    )
)

syntax_failures: list[dict[str, Any]] = []

for python_file in python_files:
    result = run_command(
        [
            "/usr/bin/python3",
            "-m",
            "py_compile",
            str(python_file),
        ],
        timeout_seconds=15.0,
    )

    if result["return_code"] != 0:
        syntax_failures.append(
            {
                "file": str(python_file),
                "stderr": result["stderr"],
            }
        )

details["python_file_count"] = (
    len(python_files)
)

details["python_syntax_failures"] = (
    syntax_failures
)

checks["all_python_syntax_valid"] = (
    not syntax_failures
)

# ------------------------------------------------------------------
# Enhanced Xacro expansion and URDF validation
# ------------------------------------------------------------------

xacro_result = run_command(
    [
        "xacro",
        str(ENHANCED_XACRO),
        (
            "mujoco_model="
            + str(CANONICAL_MJCF)
        ),
        "headless:=true",
        "sim_speed_factor:=-1.0",
        (
            "odom_topic:="
            "/simulator/floating_base_state"
        ),
        "-o",
        str(EXPANDED_URDF),
    ],
    timeout_seconds=30.0,
)

details["xacro_stderr"] = (
    xacro_result["stderr"]
)

checks["enhanced_xacro_expands"] = (
    xacro_result["return_code"] == 0
    and EXPANDED_URDF.is_file()
)

if checks["enhanced_xacro_expands"]:
    urdf_result = run_command(
        [
            "check_urdf",
            str(EXPANDED_URDF),
        ],
        timeout_seconds=30.0,
    )

else:
    urdf_result = {
        "return_code": None,
        "stdout": "",
        "stderr": (
            "Skipped because Xacro expansion failed."
        ),
    }

details["check_urdf_stdout"] = (
    urdf_result["stdout"]
)

details["check_urdf_stderr"] = (
    urdf_result["stderr"]
)

checks["expanded_urdf_valid"] = (
    urdf_result["return_code"] == 0
)

# ------------------------------------------------------------------
# Prior section report audit
# ------------------------------------------------------------------

report_results: dict[str, Any] = {}

for report_name, report_path in (
    REQUIRED_REPORTS.items()
):
    report_result = read_report_status(
        report_path
    )

    report_results[report_name] = {
        "path": str(report_path),
        "exists": report_result[
            "exists"
        ],
        "status": report_result[
            "status"
        ],
        "error": report_result.get(
            "error",
            "",
        ),
    }

    checks[
        f"report_{report_name}_passed"
    ] = (
        report_result["status"]
        == "passed"
    )

details["section_reports"] = (
    report_results
)

# ------------------------------------------------------------------
# Live numerical state and sensor audit
# ------------------------------------------------------------------

sensor_validator_result = run_command(
    [
        "/usr/bin/python3",
        str(
            PACKAGE_ROOT
            / "tools/validate_state_sensor_runtime.py"
        ),
    ],
    timeout_seconds=30.0,
)

details["sensor_validator_stdout"] = (
    sensor_validator_result["stdout"]
)

details["sensor_validator_stderr"] = (
    sensor_validator_result["stderr"]
)

checks["live_sensor_numerical_audit_passed"] = (
    sensor_validator_result[
        "completed"
    ]
    and (
        "RESULT: Sensor message numerical audit PASSED."
        in sensor_validator_result["stdout"]
    )
)

# ------------------------------------------------------------------
# Live controller and interface safety
# ------------------------------------------------------------------

controller_result = run_command(
    [
        "ros2",
        "control",
        "list_controllers",
        "--controller-manager",
        "/controller_manager",
    ],
    timeout_seconds=20.0,
)

controller_states = (
    parse_controller_states(
        controller_result["stdout"]
    )
)

details["controller_states"] = (
    controller_states
)

checks["controller_states_expected"] = (
    controller_states
    == EXPECTED_CONTROLLER_STATES
)

hardware_result = run_command(
    [
        "ros2",
        "control",
        "list_hardware_interfaces",
        "--controller-manager",
        "/controller_manager",
    ],
    timeout_seconds=20.0,
)

unclaimed_effort_count = sum(
    1
    for line
    in hardware_result["stdout"].splitlines()
    if (
        "/effort" in line
        and "[unclaimed]" in line
    )
)

details["unclaimed_effort_count"] = (
    unclaimed_effort_count
)

checks["unclaimed_effort_interfaces_23"] = (
    unclaimed_effort_count == 23
)

# ------------------------------------------------------------------
# Live ROS topic audit
# ------------------------------------------------------------------

topic_result = run_command(
    [
        "ros2",
        "topic",
        "list",
    ],
    timeout_seconds=20.0,
)

available_topics = set(
    topic_result["stdout"].splitlines()
)

missing_topics = sorted(
    REQUIRED_TOPICS
    - available_topics
)

details["missing_required_topics"] = (
    missing_topics
)

checks["all_required_topics_present"] = (
    not missing_topics
)

# ------------------------------------------------------------------
# Diagnostics audit
# ------------------------------------------------------------------

diagnostic_result = run_command(
    [
        "ros2",
        "topic",
        "echo",
        "/diagnostics",
        "--once",
    ],
    timeout_seconds=15.0,
)

details["diagnostics_stdout"] = (
    diagnostic_result["stdout"]
)

details["diagnostics_stderr"] = (
    diagnostic_result["stderr"]
)

checks["diagnostics_message_received"] = (
    diagnostic_result["return_code"] == 0
    and "status:" in diagnostic_result[
        "stdout"
    ]
)

# A level 2 DiagnosticStatus means ERROR.
checks["diagnostics_have_no_error_level"] = (
    checks["diagnostics_message_received"]
    and "\n    level: 2\n"
    not in diagnostic_result["stdout"]
    and "\n  level: 2\n"
    not in diagnostic_result["stdout"]
)

# ------------------------------------------------------------------
# Final result
# ------------------------------------------------------------------

component_passed = all(
    checks.values()
)

timestamp = datetime.now().isoformat(
    timespec="seconds"
)

final_report = {
    "component": "00-06",
    "title": "MuJoCo Humanoid Simulation",
    "timestamp": timestamp,
    "status": (
        "passed"
        if component_passed
        else "failed"
    ),
    "checks": checks,
    "details": details,
}

FINAL_REPORT.write_text(
    json.dumps(
        final_report,
        indent=2,
    ),
    encoding="utf-8",
)

failed_checks = [
    name
    for name, passed in checks.items()
    if not passed
]

layer_00_registry = """\
Layer 00 — Development Foundation
├── 00-01 — Humanoid Project Structure
├── 00-02 — Common Configuration and Utilities
├── 00-03 — Humanoid Description
├── 00-04 — Humanoid Bringup
├── 00-05 — Logging, Bags, and Dataset Foundation
├── 00-06 — MuJoCo Humanoid Simulation
├── 00-07 — Common Simulation Interface
├── 00-08 — Gazebo Humanoid Simulation
├── 00-09 — Isaac Sim Humanoid Simulation
└── 00-10 — Docker and Reproducible Development Environment
"""

handoff_text = f"""\
# Component 00-06 Final Handoff

**Component:** 00-06 — MuJoCo Humanoid Simulation  
**Generated:** {timestamp}  
**Status:** {final_report["status"].upper()}

## Final result

{"Component 00-06 passed all mandatory acceptance checks." if component_passed else "Component 00-06 remains incomplete because one or more mandatory checks failed."}

## Failed checks

{chr(10).join(f"- {name}" for name in failed_checks) if failed_checks else "- None"}

## Validated architecture

- MuJoCo 3.4.0 canonical model
- ROS 2 Humble
- mujoco_ros2_control
- 23 effort-controlled joints
- floating-base ground-truth odometry
- pelvis IMU
- left and right force-torque interfaces
- provisional foot-contact state
- pause, reset and deterministic stepping
- fixed-base and floating-base regression modes
- read-only safety diagnostics

## Safety state

- `safe_effort_controller` must remain inactive at Component 00-06 completion.
- All 23 effort command interfaces must remain unclaimed.
- Component 00-06 does not implement standing or walking control.
- Standing belongs to Component 05-06.
- Walking and `/cmd_vel` interpretation belong to Component 05-07.

## Simulator responsibility

- MuJoCo: dynamics, balance, standing and walking development
- Gazebo: LiDAR, camera, perception, SLAM and navigation
- Isaac Sim: photorealism, synthetic data, reinforcement learning and advanced AI

## Updated Layer 00 registry

```text
{layer_00_registry}```

## Next component

Component 00-07 — Common Simulation Interface

The upper humanoid software must consume a simulator-independent ROS 2
contract instead of importing MuJoCo, Gazebo or Isaac Sim APIs directly.

## Acceptance report

`{FINAL_REPORT}`
"""

FINAL_HANDOFF.write_text(
    handoff_text,
    encoding="utf-8",
)

print("=" * 80)
print("COMPONENT 00-06 FINAL ACCEPTANCE")
print("=" * 80)

for check_name, passed in checks.items():
    print(
        f"{check_name:52s}: "
        f"{'PASS' if passed else 'FAIL'}"
    )

print()
print("Failed checks:", failed_checks)
print("Final report:", FINAL_REPORT)
print("Final handoff:", FINAL_HANDOFF)

if component_passed:
    print()
    print(
        "RESULT: Component 00-06 final acceptance PASSED."
    )

else:
    print()
    print(
        "RESULT: Component 00-06 final acceptance FAILED."
    )
