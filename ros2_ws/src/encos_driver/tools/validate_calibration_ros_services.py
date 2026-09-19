#!/usr/bin/env python3

from pathlib import Path
import sys

import yaml


def main():
    if len(sys.argv) != 2:
        print(
            "Usage: "
            "validate_calibration_ros_services.py "
            "<calibration_ros_services.yaml>"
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
        config.get("layer") == "09-10.20",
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
        "interface package correct",
    )

    check(
        interface.get("service_count") == 10,
        "service count = 10",
    )

    services = config.get(
        "services",
        {},
    )

    expected = {
        "get_status": (
            "/humanoid/calibration/get_status",
            "encos_calibration_msgs/srv/GetCalibrationStatus",
            "query",
            False,
        ),
        "get_database": (
            "/humanoid/calibration/get_database",
            "encos_calibration_msgs/srv/GetCalibrationDatabase",
            "query",
            False,
        ),
        "start_session": (
            "/humanoid/calibration/session/start",
            "encos_calibration_msgs/srv/StartCalibrationSession",
            "session",
            False,
        ),
        "end_session": (
            "/humanoid/calibration/session/end",
            "encos_calibration_msgs/srv/EndCalibrationSession",
            "session",
            False,
        ),
        "apply_step": (
            "/humanoid/calibration/apply_step",
            "encos_calibration_msgs/srv/ApplyCalibrationStep",
            "calibration",
            True,
        ),
        "save": (
            "/humanoid/calibration/save",
            "encos_calibration_msgs/srv/SaveCalibrationDatabase",
            "persistence",
            False,
        ),
        "backup": (
            "/humanoid/calibration/backup",
            "encos_calibration_msgs/srv/CreateCalibrationBackup",
            "persistence",
            False,
        ),
        "restore": (
            "/humanoid/calibration/restore",
            "encos_calibration_msgs/srv/RestoreCalibrationBackup",
            "persistence",
            True,
        ),
        "rollback": (
            "/humanoid/calibration/rollback",
            "encos_calibration_msgs/srv/RollbackCalibrationDatabase",
            "persistence",
            True,
        ),
        "reset_joint": (
            "/humanoid/calibration/reset_joint",
            "encos_calibration_msgs/srv/ResetCalibrationJoint",
            "recovery",
            True,
        ),
    }

    check(
        set(services.keys()) ==
        set(expected.keys()),
        "exact 10 canonical services defined",
    )

    service_names = []

    for key, (
        expected_name,
        expected_type,
        expected_category,
        expected_mutates,
    ) in expected.items():
        item = services.get(
            key,
            {},
        )

        service_names.append(
            item.get("name")
        )

        check(
            item.get("name") ==
            expected_name,
            f"{key} service name correct",
        )

        check(
            item.get("type") ==
            expected_type,
            f"{key} service type correct",
        )

        check(
            item.get("category") ==
            expected_category,
            f"{key} category correct",
        )

        check(
            item.get("mutates_calibration")
            is expected_mutates,
            f"{key} mutation policy correct",
        )

    check(
        len(service_names) ==
        len(set(service_names)) ==
        10,
        "all service names unique",
    )

    operations = config.get(
        "apply_step_operations",
        [],
    )

    check(
        set(operations) ==
        {
            "MAP",
            "CALIBRATE_DIRECTION",
            "CALIBRATE_ZERO",
            "CAPTURE_MINIMUM_LIMIT",
            "CAPTURE_MAXIMUM_LIMIT",
            "GENERATE_OPERATING_LIMITS",
            "VALIDATE",
        },
        "apply_step operation set complete",
    )

    input_contract = config.get(
        "operation_input_contract",
        {},
    )

    check(
        set(input_contract.keys()) ==
        set(operations),
        "every operation has an input contract",
    )

    validation = config.get(
        "validation_policy",
        {},
    )

    check(
        validation.get(
            "implemented_in_this_layer"
        ) is False,
        "request validation deferred",
    )

    check(
        validation.get("planned_layer") ==
        "09-10.21",
        "request validation assigned to Layer 09-10.21",
    )

    session = config.get(
        "session_policy",
        {},
    )

    check(
        session.get(
            "implemented_in_this_layer"
        ) is False,
        "session manager deferred",
    )

    check(
        session.get("planned_layer") ==
        "09-10.22",
        "session manager assigned to Layer 09-10.22",
    )

    safety = config.get(
        "safety_policy",
        {},
    )

    check(
        safety.get(
            "software_command_authorization_policy"
        ) == "JOINT_LIMIT_ONLY",
        "software authorization remains JOINT_LIMIT_ONLY",
    )

    check(
        safety.get(
            "estop_used_as_software_authorization"
        ) is False,
        "E-stop excluded from software authorization",
    )

    check(
        safety.get(
            "fall_used_as_software_authorization"
        ) is False,
        "fall state excluded from software authorization",
    )

    check(
        safety.get(
            "thermal_used_as_software_authorization"
        ) is False,
        "thermal state excluded from software authorization",
    )

    motion = config.get(
        "motion_policy",
        {},
    )

    for key in (
        "service_directly_commands_motor",
        "service_directly_commands_encos",
        "service_directly_sends_joint_trajectory",
    ):
        check(
            motion.get(key) is False,
            f"{key}=false",
        )

    check(
        motion.get(
            "bumpless_initialization_layer"
        ) == "09-10.24",
        "bumpless initialization assigned to Layer 09-10.24",
    )

    check(
        motion.get(
            "trajectory_builder_layer"
        ) == "09-10.25",
        "trajectory builder assigned to Layer 09-10.25",
    )

    check(
        motion.get(
            "jtc_integration_layer"
        ) == "09-10.26",
        "JTC integration assigned to Layer 09-10.26",
    )

    runtime = config.get(
        "runtime_policy",
        {},
    )

    check(
        runtime.get(
            "service_server_implemented_in_this_layer"
        ) is False,
        "runtime service server deferred",
    )

    check(
        runtime.get(
            "service_server_layer"
        ) == "09-10.27",
        "service server assigned to Layer 09-10.27",
    )

    reset = config.get(
        "reset_policy",
        {},
    )

    check(
        reset.get(
            "explicit_confirmation_required"
        ) is True,
        "reset requires explicit confirmation",
    )

    check(
        reset.get(
            "reset_target_state"
        ) == "NOT_MAPPED",
        "reset target = NOT_MAPPED",
    )

    joint = config.get(
        "joint_contract",
        {},
    )

    check(
        joint.get("command_joint_count") == 23,
        "command joint count = 23",
    )

    check(
        joint.get("name_based") is True,
        "joint targeting is name-based",
    )

    check(
        joint.get(
            "state_only_service_target_allowed"
        ) is False,
        "state-only wrist service target prohibited",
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
            " LAYER 09-10.20 CALIBRATION ROS SERVICES CONTRACT: FAIL"
        )
        print(
            "============================================================"
        )
        print(
            f"FAILURE_COUNT={len(failures)}"
        )
        return 1

    print(
        " LAYER 09-10.20 CALIBRATION ROS SERVICES CONTRACT: PASS"
    )
    print(
        "============================================================"
    )

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
