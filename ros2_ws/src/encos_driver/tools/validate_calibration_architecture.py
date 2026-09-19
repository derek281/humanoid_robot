#!/usr/bin/env python3

from pathlib import Path
import sys

try:
    import yaml
except Exception as exc:
    print(f"FAIL: PyYAML unavailable: {exc}")
    sys.exit(2)


REQUIRED_STATES = [
    "UNINITIALIZED",
    "NOT_MAPPED",
    "MAPPED",
    "DIRECTION_CALIBRATED",
    "ZERO_CALIBRATED",
    "MIN_LIMIT_CALIBRATED",
    "MAX_LIMIT_CALIBRATED",
    "VALIDATED",
    "VERIFIED",
    "ERROR",
]

STATE_ONLY_JOINTS = {
    "left_wrist_yaw_joint",
    "right_wrist_yaw_joint",
}

REQUIRED_RECORD_FIELDS = {
    "joint_name",
    "bus_name",
    "motor_id",
    "mapping_status",
    "direction_sign",
    "encoder_zero",
    "ros_zero",
    "zero_offset",
    "mechanical_min",
    "mechanical_max",
    "operating_min",
    "operating_max",
    "calibration_state",
    "validation_state",
    "verification_state",
    "timestamp",
    "schema_version",
}


def check(condition, message, failures):
    if condition:
        print(f"PASS: {message}")
    else:
        print(f"FAIL: {message}")
        failures.append(message)


def main():
    if len(sys.argv) != 2:
        print(
            "Usage: validate_calibration_architecture.py "
            "<calibration_architecture.yaml>"
        )
        return 2

    path = Path(sys.argv[1])

    if not path.is_file():
        print(f"FAIL: file does not exist: {path}")
        return 2

    with path.open("r", encoding="utf-8") as stream:
        data = yaml.safe_load(stream)

    failures = []

    check(
        data.get("schema_version") == 1,
        "schema_version == 1",
        failures,
    )

    layer = data.get("layer", {})

    check(
        layer.get("id") == "09-10",
        "layer id is 09-10",
        failures,
    )

    check(
        layer.get("qualification_mode") == "software_only",
        "qualification mode is software_only",
        failures,
    )

    check(
        layer.get("real_motor_required") is False,
        "real motor is not required",
        failures,
    )

    check(
        layer.get("real_usb_can_required") is False,
        "real USB-CAN adapter is not required",
        failures,
    )

    joints = data.get("joint_contract", {})

    check(
        joints.get("state_joint_count") == 25,
        "state joint count == 25",
        failures,
    )

    check(
        joints.get("command_joint_count") == 23,
        "command joint count == 23",
        failures,
    )

    check(
        set(joints.get("state_only_joints", []))
        == STATE_ONLY_JOINTS,
        "exactly two wrist-yaw joints are state-only",
        failures,
    )

    check(
        joints.get(
            "state_only_joint_calibration_allowed"
        ) is False,
        "state-only wrist calibration is prohibited",
        failures,
    )

    backend = data.get("backend_contract", {})
    layer_backend = backend.get("layer_09_10", {})

    check(
        backend.get("default_backend") == "virtual",
        "default backend is virtual",
        failures,
    )

    check(
        layer_backend.get("virtual_backend_enabled") is True,
        "Layer 09-10 virtual backend is enabled",
        failures,
    )

    check(
        layer_backend.get("real_backend_enabled") is False,
        "Layer 09-10 real backend is disabled",
        failures,
    )

    check(
        backend.get("virtual_can_buses")
        == ["virtual_can0", "virtual_can1"],
        "virtual dual-CAN contract is correct",
        failures,
    )

    check(
        data.get("calibration_states") == REQUIRED_STATES,
        "calibration state-machine contract is complete",
        failures,
    )

    record = data.get("calibration_record_contract", {})

    check(
        set(record.get("required_fields", []))
        == REQUIRED_RECORD_FIELDS,
        "calibration record fields are complete",
        failures,
    )

    production = record.get(
        "production_uncommissioned_policy",
        {},
    )

    unknown_keys = [
        "direction_sign",
        "encoder_zero",
        "ros_zero",
        "zero_offset",
        "mechanical_min",
        "mechanical_max",
        "operating_min",
        "operating_max",
    ]

    check(
        all(production.get(key) is None for key in unknown_keys),
        "uncommissioned physical calibration values remain UNKNOWN/null",
        failures,
    )

    check(
        production.get("hardware_verified") is False,
        "uncommissioned hardware_verified == false",
        failures,
    )

    transform = data.get("transform_contract", {})

    check(
        set(transform.get("direction_sign_values", []))
        == {-1, 1},
        "direction_sign domain is {-1,+1}",
        failures,
    )

    ros_control = data.get("ros2_control_contract", {})
    motion = ros_control.get("calibration_motion", {})

    check(
        ros_control.get("command_interface") == "position",
        "ros2_control command interface remains position",
        failures,
    )

    check(
        ros_control.get("controller", {}).get("type")
        == "JointTrajectoryController",
        "JointTrajectoryController remains the controller",
        failures,
    )

    check(
        ros_control.get("action", {}).get("type")
        == "control_msgs/action/FollowJointTrajectory",
        "FollowJointTrajectory remains the command action",
        failures,
    )

    check(
        motion.get("direct_motor_command_allowed") is False,
        "calibration direct motor command path is prohibited",
        failures,
    )

    check(
        motion.get("use_existing_jtc_path") is True,
        "calibration must use existing JTC path",
        failures,
    )

    check(
        motion.get("full_command_joint_trajectory_required") is True
        and motion.get("command_joint_count") == 23,
        "calibration trajectory must contain all 23 command joints",
        failures,
    )

    check(
        motion.get("initialize_q_ref_from_q_actual") is True,
        "bumpless q_ref = q_actual initialization is required",
        failures,
    )

    safety = data.get("safety_contract", {})

    check(
        safety.get("trajectory_authorization_policy")
        == "JOINT_LIMIT_ONLY",
        "trajectory authorization remains JOINT_LIMIT_ONLY",
        failures,
    )

    check(
        safety.get("trajectory_gate_inputs")
        == ["joint_limit_status"],
        "joint-limit status is the only software trajectory gate input",
        failures,
    )

    check(
        safety.get(
            "calibration_must_not_modify_trajectory_gate_policy"
        ) is True,
        "calibration cannot redefine the existing trajectory gate policy",
        failures,
    )

    hw = data.get("hardware_verification_contract", {})

    check(
        hw.get(
            "virtual_verification_is_not_hardware_verification"
        ) is True,
        "virtual verification cannot claim hardware verification",
        failures,
    )

    check(
        hw.get("default_hardware_verified") is False,
        "hardware verification defaults to false",
        failures,
    )

    print()
    print("============================================================")

    if failures:
        print(" LAYER 09-10.01 ARCHITECTURE CONTRACT: FAIL")
        print("============================================================")
        print()
        print(f"Failure count: {len(failures)}")
        return 1

    print(" LAYER 09-10.01 ARCHITECTURE CONTRACT: PASS")
    print("============================================================")
    print()
    print("ENCOS_CALIBRATION_ARCHITECTURE = DEFINED")
    print("BACKEND                       = VIRTUAL")
    print("REAL_MOTOR_REQUIRED            = FALSE")
    print("COMMAND_JOINT_COUNT            = 23")
    print("STATE_JOINT_COUNT              = 25")
    print("TRAJECTORY_GATE_POLICY         = JOINT_LIMIT_ONLY")
    print("DIRECT_CALIBRATION_MOTOR_PATH  = DISABLED")
    print("HARDWARE_VERIFIED              = FALSE")
    print()
    print("READY_FOR_LAYER_09_10_02       = TRUE")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
