#!/usr/bin/env python3

from pathlib import Path
import sys

import yaml


def main():
    if len(sys.argv) != 2:
        print(
            "Usage: "
            "validate_calibration_ros_topics.py "
            "<calibration_ros_topics.yaml>"
        )
        return 2

    config = yaml.safe_load(
        Path(sys.argv[1]).read_text(
            encoding="utf-8"
        )
    )

    failures = []

    def check(condition, message):
        if condition:
            print(f"PASS: {message}")
        else:
            print(f"FAIL: {message}")
            failures.append(message)

    check(
        config.get("schema_version") == 1,
        "schema_version == 1",
    )

    check(
        config.get("layer") == "09-10.19",
        "layer identifier correct",
    )

    check(
        config.get("mode") == "software_only",
        "mode = software_only",
    )

    interface = config.get(
        "interface_package",
        {},
    )

    check(
        interface.get("name") ==
        "encos_calibration_msgs",
        "interface package name correct",
    )

    check(
        interface.get(
            "rosidl_interface_package"
        ) is True,
        "package is a rosidl interface package",
    )

    messages = config.get(
        "messages",
        {},
    )

    expected_messages = {
        "CalibrationJointRecord":
            "msg/CalibrationJointRecord.msg",

        "CalibrationDatabaseState":
            "msg/CalibrationDatabaseState.msg",

        "CalibrationStatus":
            "msg/CalibrationStatus.msg",

        "CalibrationEvent":
            "msg/CalibrationEvent.msg",
    }

    check(
        set(messages.keys()) ==
        set(expected_messages.keys()),
        "exact four Layer 09-10.19 messages defined",
    )

    for name, file_name in expected_messages.items():
        check(
            messages.get(
                name,
                {},
            ).get(
                "file"
            ) == file_name,
            f"{name} file mapping correct",
        )

    topics = config.get(
        "topics",
        {},
    )

    expected_topics = {
        "status": (
            "/humanoid/calibration/status",
            "encos_calibration_msgs/msg/CalibrationStatus",
            "transient_local",
            1,
        ),
        "database": (
            "/humanoid/calibration/database",
            "encos_calibration_msgs/msg/CalibrationDatabaseState",
            "transient_local",
            1,
        ),
        "joint_record": (
            "/humanoid/calibration/joint_record",
            "encos_calibration_msgs/msg/CalibrationJointRecord",
            "transient_local",
            25,
        ),
        "event": (
            "/humanoid/calibration/event",
            "encos_calibration_msgs/msg/CalibrationEvent",
            "volatile",
            100,
        ),
    }

    check(
        set(topics.keys()) ==
        set(expected_topics.keys()),
        "exact four observation topics defined",
    )

    topic_names = []

    for key, (
        expected_name,
        expected_type,
        expected_durability,
        expected_depth,
    ) in expected_topics.items():
        topic = topics.get(
            key,
            {},
        )

        topic_names.append(
            topic.get("name")
        )

        check(
            topic.get("name") ==
            expected_name,
            f"{key} topic name correct",
        )

        check(
            topic.get("type") ==
            expected_type,
            f"{key} topic type correct",
        )

        check(
            topic.get("direction") ==
            "publish_only",
            f"{key} topic is observation publish-only",
        )

        qos = topic.get(
            "qos",
            {},
        )

        check(
            qos.get("reliability") ==
            "reliable",
            f"{key} reliability = reliable",
        )

        check(
            qos.get("durability") ==
            expected_durability,
            f"{key} durability correct",
        )

        check(
            qos.get("history") ==
            "keep_last",
            f"{key} history = keep_last",
        )

        check(
            qos.get("depth") ==
            expected_depth,
            f"{key} QoS depth correct",
        )

    check(
        len(set(topic_names)) ==
        4,
        "topic names are unique",
    )

    joint_semantics = config.get(
        "joint_record_semantics",
        {},
    )

    check(
        joint_semantics.get(
            "canonical_persisted_field_count"
        ) == 17,
        "17 persisted calibration fields represented",
    )

    check(
        joint_semantics.get(
            "unknown_optional_values_use_known_flags"
        ) is True,
        "unknown numeric/identity values use explicit known flags",
    )

    check(
        joint_semantics.get(
            "hardware_verified_is_not_an_18th_persisted_field"
        ) is True,
        "hardware_verified remains derived telemetry",
    )

    database = config.get(
        "database_semantics",
        {},
    )

    check(
        database.get(
            "complete_command_joint_snapshot"
        ) is True,
        "database topic carries complete snapshot",
    )

    check(
        database.get(
            "command_joint_count"
        ) == 23,
        "database command_joint_count = 23",
    )

    check(
        database.get(
            "state_only_wrist_records_allowed"
        ) is False,
        "state-only wrists prohibited from calibration DB topic",
    )

    event = config.get(
        "event_semantics",
        {},
    )

    check(
        event.get(
            "event_topic_is_command_channel"
        ) is False,
        "event topic is not a command channel",
    )

    check(
        event.get(
            "event_topic_is_request_channel"
        ) is False,
        "event topic is not a request channel",
    )

    command = config.get(
        "command_policy",
        {},
    )

    check(
        command.get(
            "calibration_command_topic_created"
        ) is False,
        "no calibration command topic created",
    )

    check(
        command.get(
            "calibration_request_topic_created"
        ) is False,
        "no calibration request topic created",
    )

    check(
        command.get(
            "service_commands_begin_layer"
        ) == "09-10.20",
        "service command layer = 09-10.20",
    )

    publisher = config.get(
        "publisher_policy",
        {},
    )

    check(
        publisher.get(
            "publisher_implemented_in_this_layer"
        ) is False,
        "runtime publisher deferred",
    )

    check(
        publisher.get(
            "runtime_publisher_layer"
        ) == "09-10.27",
        "runtime publisher assigned to Layer 09-10.27",
    )

    control = config.get(
        "control_policy",
        {},
    )

    for key in (
        "direct_motor_command",
        "direct_encos_command",
        "motor_enable",
        "send_joint_trajectory",
        "modify_system_interface",
    ):
        check(
            control.get(key) is False,
            f"{key}=false",
        )

    real = config.get(
        "real_hardware",
        {},
    )

    check(
        real.get("required") is False,
        "real hardware not required",
    )

    check(
        real.get(
            "hardware_verification_claimed"
        ) is False,
        "hardware verification not claimed",
    )

    print()
    print(
        "============================================================"
    )

    if failures:
        print(
            " LAYER 09-10.19 CALIBRATION ROS TOPIC CONTRACT: FAIL"
        )
        print(
            "============================================================"
        )
        print(
            f"FAILURE_COUNT={len(failures)}"
        )
        return 1

    print(
        " LAYER 09-10.19 CALIBRATION ROS TOPIC CONTRACT: PASS"
    )
    print(
        "============================================================"
    )

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
