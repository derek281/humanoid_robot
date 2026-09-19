#!/usr/bin/env python3

from pathlib import Path
import re
import sys
import xml.etree.ElementTree as ET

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


def non_comment_lines(path):
    result = []

    for raw in path.read_text(
        encoding="utf-8"
    ).splitlines():
        line = raw.strip()

        if not line:
            continue

        if line.startswith("#"):
            continue

        result.append(
            line
        )

    return result


def main():
    print(
        "============================================================"
    )
    print(
        " LAYER 09-10.19 — CALIBRATION ROS INTERFACE STATIC TEST"
    )
    print(
        "============================================================"
    )

    joint_file = (
        MSG_PKG
        / "msg"
        / "CalibrationJointRecord.msg"
    )

    database_file = (
        MSG_PKG
        / "msg"
        / "CalibrationDatabaseState.msg"
    )

    status_file = (
        MSG_PKG
        / "msg"
        / "CalibrationStatus.msg"
    )

    event_file = (
        MSG_PKG
        / "msg"
        / "CalibrationEvent.msg"
    )

    for path in (
        joint_file,
        database_file,
        status_file,
        event_file,
    ):
        check(
            path.is_file(),
            f"message file exists: {path.name}",
        )

    joint_text = "\n".join(
        non_comment_lines(
            joint_file
        )
    )

    required_joint_tokens = (
        "string joint_name",
        "bool bus_name_known",
        "string bus_name",
        "bool motor_id_known",
        "uint16 motor_id",
        "string mapping_status",
        "bool direction_sign_known",
        "int8 direction_sign",
        "bool encoder_zero_known",
        "float64 encoder_zero",
        "bool ros_zero_known",
        "float64 ros_zero",
        "bool zero_offset_known",
        "float64 zero_offset",
        "bool mechanical_min_known",
        "float64 mechanical_min",
        "bool mechanical_max_known",
        "float64 mechanical_max",
        "bool operating_min_known",
        "float64 operating_min",
        "bool operating_max_known",
        "float64 operating_max",
        "string calibration_state",
        "string validation_state",
        "string verification_state",
        "string timestamp",
        "uint32 schema_version",
        "bool hardware_verified",
    )

    for token in required_joint_tokens:
        check(
            token in joint_text,
            f"CalibrationJointRecord contains: {token}",
        )

    database_text = "\n".join(
        non_comment_lines(
            database_file
        )
    )

    check(
        "encos_calibration_msgs/CalibrationJointRecord[] joints"
        in database_text,
        "database message contains CalibrationJointRecord[]",
    )

    check(
        "string sha256"
        in database_text,
        "database message exposes persistence SHA-256",
    )

    status_text = "\n".join(
        non_comment_lines(
            status_file
        )
    )

    check(
        "bool runtime_active"
        in status_text,
        "status message exposes runtime_active",
    )

    check(
        "bool hardware_verified"
        in status_text,
        "status message exposes hardware_verified telemetry",
    )

    event_text = "\n".join(
        non_comment_lines(
            event_file
        )
    )

    check(
        "uint64 sequence"
        in event_text,
        "event message exposes event sequence",
    )

    check(
        "bool success"
        in event_text,
        "event message exposes success result",
    )

    cmake = (
        MSG_PKG
        / "CMakeLists.txt"
    ).read_text(
        encoding="utf-8"
    )

    for interface in (
        "msg/CalibrationJointRecord.msg",
        "msg/CalibrationDatabaseState.msg",
        "msg/CalibrationStatus.msg",
        "msg/CalibrationEvent.msg",
    ):
        check(
            interface in cmake,
            f"CMake registers {interface}",
        )

    check(
        "rosidl_generate_interfaces"
        in cmake,
        "CMake uses rosidl_generate_interfaces",
    )

    check(
        "find_package(std_msgs REQUIRED)"
        in cmake,
        "CMake finds std_msgs",
    )

    package_xml = (
        MSG_PKG
        / "package.xml"
    )

    try:
        root = ET.parse(
            package_xml
        ).getroot()

        xml_ok = (
            root.findtext("name")
            == "encos_calibration_msgs"
        )

    except Exception:
        xml_ok = False

    check(
        xml_ok,
        "package.xml parses and package name is correct",
    )

    topic_contract = yaml.safe_load(
        (
            ENCOS
            / "config"
            / "calibration_ros_topics.yaml"
        ).read_text(
            encoding="utf-8"
        )
    )

    topic_names = [
        entry["name"]
        for entry in topic_contract[
            "topics"
        ].values()
    ]

    check(
        len(topic_names) == 4
        and len(set(topic_names)) == 4,
        "four unique canonical calibration topics defined",
    )

    forbidden_topic_words = (
        "/command",
        "/request",
        "/trajectory",
        "/motor_command",
    )

    command_like = [
        name
        for name in topic_names
        if any(
            token in name
            for token in forbidden_topic_words
        )
    ]

    check(
        not command_like,
        "no command/request/trajectory calibration topic defined",
    )

    print(
        "============================================================"
    )

    if failures:
        print(
            " LAYER 09-10.19 CALIBRATION ROS INTERFACE STATIC TEST: FAIL"
        )
        print(
            f" FAILURE_COUNT={len(failures)}"
        )
        print(
            "============================================================"
        )
        return 1

    print(
        " LAYER 09-10.19 CALIBRATION ROS INTERFACE STATIC TEST: PASS"
    )
    print(
        "============================================================"
    )

    return 0


if __name__ == "__main__":
    raise SystemExit(
        main()
    )
