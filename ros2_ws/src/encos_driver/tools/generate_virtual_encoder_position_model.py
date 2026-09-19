#!/usr/bin/env python3

from pathlib import Path
import sys

try:
    import yaml
except Exception as exc:
    print(
        f"FAIL: PyYAML unavailable: {exc}"
    )
    raise SystemExit(2)


DEFAULT_COUNTS_PER_REVOLUTION = 65536


def main():
    if len(sys.argv) != 2:
        print(
            "Usage: "
            "generate_virtual_encoder_position_model.py "
            "<encos_driver_path>"
        )
        return 2

    package = Path(
        sys.argv[1]
    )

    source_path = (
        package /
        "config" /
        "virtual_encos_motor_backend.yaml"
    )

    output_path = (
        package /
        "config" /
        "virtual_encoder_position_model.yaml"
    )

    if not source_path.is_file():
        print(
            "FAIL: missing virtual motor backend:",
            source_path,
        )
        return 1

    source = yaml.safe_load(
        source_path.read_text(
            encoding="utf-8"
        )
    )

    motors = source.get(
        "motors",
        []
    )

    if len(motors) != 23:
        print(
            "FAIL: source motor count must equal 23"
        )
        return 1

    encoders = []

    identities = set()

    for motor in motors:

        joint_name = motor.get(
            "joint_name"
        )

        bus_name = motor.get(
            "bus_name"
        )

        motor_id = motor.get(
            "motor_id"
        )

        identity = (
            joint_name,
            bus_name,
            motor_id,
        )

        if identity in identities:
            print(
                "FAIL: duplicate source identity:",
                identity,
            )
            return 1

        identities.add(
            identity
        )

        encoders.append(
            {
                "joint_name":
                    joint_name,

                "bus_name":
                    bus_name,

                "motor_id":
                    motor_id,

                "counts_per_revolution":
                    DEFAULT_COUNTS_PER_REVOLUTION,

                "initial_position_rad":
                    0.0,

                "initial_unwrapped_count":
                    0,

                "valid":
                    True,
            }
        )

    output = {
        "schema_version": 1,

        "model_name":
            "virtual_encoder_position_model",

        "model_type":
            "quantized_multi_turn_absolute",

        "simulation_only":
            True,

        "hardware_encoder_resolution_claimed":
            False,

        "hardware_verified":
            False,

        "angle_unit":
            "rad",

        "count_unit":
            "virtual_encoder_count",

        "encoder_count":
            23,

        "default_counts_per_revolution":
            DEFAULT_COUNTS_PER_REVOLUTION,

        "quantization":
            {
                "method":
                    "nearest_integer_count",

                "decoded_position":
                    "unwrapped_count * "
                    "2*pi / counts_per_revolution",
            },

        "multi_turn_model":
            {
                "unwrapped_count":
                    "signed_integer",

                "wrapped_count":
                    "0_to_counts_per_revolution_minus_1",

                "turn_count":
                    "signed_integer",
            },

        "ros_transform_policy":
            {
                "direction_applied_here":
                    False,

                "zero_offset_applied_here":
                    False,

                "ros_joint_limits_applied_here":
                    False,

                "output_is_motor_side_position":
                    True,
            },

        "virtual_can_codec":
            {
                "format":
                    "SIMULATION_ONLY_NOT_ENCOS_PROTOCOL",

                "dlc":
                    8,

                "byte_0_3":
                    "signed_int32_unwrapped_count_little_endian",

                "byte_4":
                    "valid_flag",

                "byte_5_7":
                    "reserved_zero",

                "can_id":
                    "virtual_motor_id",
            },

        "encoders":
            encoders,
    }

    output_path.write_text(
        yaml.safe_dump(
            output,
            sort_keys=False,
        ),
        encoding="utf-8",
    )

    print(
        "PASS: virtual encoder configuration generated"
    )

    print(
        output_path
    )

    print()
    print(
        "ENCODER_COUNT=23"
    )

    print(
        "DEFAULT_COUNTS_PER_REVOLUTION=65536"
    )

    print(
        "SIMULATION_ONLY=true"
    )

    print(
        "HARDWARE_ENCODER_RESOLUTION_CLAIMED=false"
    )

    print(
        "HARDWARE_VERIFIED=false"
    )

    return 0


if __name__ == "__main__":
    raise SystemExit(
        main()
    )
