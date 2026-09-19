#!/usr/bin/env python3

from pathlib import Path
import sys

import yaml


WORKSPACE = Path(
    __file__
).resolve().parents[3]

ENCOS = (
    WORKSPACE
    / "src"
    / "encos_driver"
)

MSG_PKG = (
    WORKSPACE
    / "src"
    / "encos_calibration_msgs"
)

failures = []


def check(condition, message):
    if condition:
        print(
            f"PASS: {message}"
        )
    else:
        print(
            f"FAIL: {message}"
        )
        failures.append(
            message
        )


def text(path):
    return path.read_text(
        encoding="utf-8"
    )


def main():
    print(
        "============================================================"
    )
    print(
        " LAYER 09-10.20 — CALIBRATION ROS SERVICES STATIC TEST"
    )
    print(
        "============================================================"
    )

    expected_services = {
        "GetCalibrationStatus.srv": [
            "---",
            "bool success",
            "encos_calibration_msgs/CalibrationStatus status",
            "string message",
        ],

        "GetCalibrationDatabase.srv": [
            "---",
            "bool success",
            "encos_calibration_msgs/CalibrationDatabaseState database",
            "string message",
        ],

        "StartCalibrationSession.srv": [
            "string requested_mode",
            "string requested_joint",
            "---",
            "bool success",
            "string session_id",
        ],

        "EndCalibrationSession.srv": [
            "string session_id",
            "bool save_before_close",
            "---",
            "bool success",
        ],

        "ApplyCalibrationStep.srv": [
            "string session_id",
            "string operation",
            "string joint_name",
            "float64[] ros_reference_deltas",
            "float64[] motor_position_deltas",
            "bool measured_motor_position_known",
            "float64 measured_motor_position_rad",
            "bool desired_ros_reference_known",
            "float64 desired_ros_reference_rad",
            "bool lower_margin_known",
            "float64 lower_margin_rad",
            "bool upper_margin_known",
            "float64 upper_margin_rad",
            "---",
            "bool accepted",
            "encos_calibration_msgs/CalibrationJointRecord joint_record",
        ],

        "SaveCalibrationDatabase.srv": [
            "string session_id",
            "---",
            "bool success",
            "string sha256",
        ],

        "CreateCalibrationBackup.srv": [
            "string session_id",
            "string label",
            "---",
            "bool success",
            "string backup_path",
            "string sha256",
        ],

        "RestoreCalibrationBackup.srv": [
            "string session_id",
            "string backup_path",
            "bool create_rollback_point",
            "---",
            "bool success",
            "string rollback_path",
        ],

        "RollbackCalibrationDatabase.srv": [
            "string session_id",
            "---",
            "bool success",
            "string rollback_path",
        ],

        "ResetCalibrationJoint.srv": [
            "string session_id",
            "string joint_name",
            "bool confirm_reset",
            "---",
            "bool success",
            "encos_calibration_msgs/CalibrationJointRecord joint_record",
        ],
    }

    for filename, required_tokens in expected_services.items():
        path = (
            MSG_PKG
            / "srv"
            / filename
        )

        check(
            path.is_file(),
            f"service file exists: {filename}",
        )

        if not path.is_file():
            continue

        content = text(
            path
        )

        for token in required_tokens:
            check(
                token in content,
                f"{filename} contains: {token}",
            )

    cmake = text(
        MSG_PKG
        / "CMakeLists.txt"
    )

    for filename in expected_services:
        token = (
            "srv/"
            + filename
        )

        check(
            token in cmake,
            f"CMake registers {token}",
        )

    config = yaml.safe_load(
        (
            ENCOS
            / "config"
            / "calibration_ros_services.yaml"
        ).read_text(
            encoding="utf-8"
        )
    )

    services = config[
        "services"
    ]

    check(
        len(services) == 10,
        "exactly 10 service endpoints defined",
    )

    names = [
        item["name"]
        for item in services.values()
    ]

    check(
        len(set(names)) == 10,
        "all service endpoint names are unique",
    )

    check(
        all(
            name.startswith(
                "/humanoid/calibration/"
            )
            for name in names
        ),
        "all services use /humanoid/calibration namespace",
    )

    motion = config[
        "motion_policy"
    ]

    check(
        motion[
            "service_directly_commands_motor"
        ] is False,
        "services cannot directly command motor",
    )

    check(
        motion[
            "service_directly_commands_encos"
        ] is False,
        "services cannot directly command ENCOS",
    )

    check(
        motion[
            "service_directly_sends_joint_trajectory"
        ] is False,
        "services cannot directly send trajectory in Layer 09-10.20",
    )

    check(
        config[
            "runtime_policy"
        ][
            "service_server_implemented_in_this_layer"
        ] is False,
        "service server remains deferred",
    )

    print(
        "============================================================"
    )

    if failures:
        print(
            " LAYER 09-10.20 CALIBRATION ROS SERVICES STATIC TEST: FAIL"
        )
        print(
            f" FAILURE_COUNT={len(failures)}"
        )
        print(
            "============================================================"
        )
        return 1

    print(
        " LAYER 09-10.20 CALIBRATION ROS SERVICES STATIC TEST: PASS"
    )
    print(
        "============================================================"
    )

    return 0


if __name__ == "__main__":
    raise SystemExit(
        main()
    )
