#!/usr/bin/env python3

from pathlib import Path
from collections import Counter
import sys

import yaml


STATE_ONLY = {
    "left_wrist_yaw_joint",
    "right_wrist_yaw_joint",
}


def main():
    if len(sys.argv) != 3:
        print(
            "Usage: "
            "validate_virtual_encoder_position_model.py "
            "<encoder-config.yaml> "
            "<motor-backend.yaml>"
        )
        return 2

    encoder_path = Path(
        sys.argv[1]
    )

    motor_path = Path(
        sys.argv[2]
    )

    encoder_config = yaml.safe_load(
        encoder_path.read_text(
            encoding="utf-8"
        )
    )

    motor_config = yaml.safe_load(
        motor_path.read_text(
            encoding="utf-8"
        )
    )

    failures = []


    def check(
        condition,
        message,
    ):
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


    check(
        encoder_config.get(
            "schema_version"
        ) == 1,
        "schema_version == 1",
    )


    check(
        encoder_config.get(
            "model_type"
        ) ==
        "quantized_multi_turn_absolute",
        "encoder model type correct",
    )


    check(
        encoder_config.get(
            "simulation_only"
        ) is True,
        "encoder model marked simulation-only",
    )


    check(
        encoder_config.get(
            "hardware_encoder_resolution_claimed"
        ) is False,
        "no physical encoder-resolution claim",
    )


    check(
        encoder_config.get(
            "hardware_verified"
        ) is False,
        "hardware_verified remains false",
    )


    check(
        encoder_config.get(
            "encoder_count"
        ) == 23,
        "encoder_count == 23",
    )


    cpr = encoder_config.get(
        "default_counts_per_revolution"
    )


    check(
        isinstance(
            cpr,
            int,
        )
        and not isinstance(
            cpr,
            bool,
        )
        and cpr > 0,
        "virtual counts-per-revolution valid",
    )


    encoders = encoder_config.get(
        "encoders",
        []
    )


    check(
        len(encoders) == 23,
        "exactly 23 encoder records",
    )


    encoder_names = [
        encoder.get(
            "joint_name"
        )
        for encoder in encoders
    ]


    check(
        len(set(
            encoder_names
        )) == 23,
        "23 unique encoder joint names",
    )


    check(
        not (
            set(
                encoder_names
            )
            &
            STATE_ONLY
        ),
        "state-only wrists excluded",
    )


    encoder_addresses = [
        (
            encoder.get(
                "bus_name"
            ),
            encoder.get(
                "motor_id"
            ),
        )
        for encoder in encoders
    ]


    check(
        len(set(
            encoder_addresses
        )) == 23,
        "23 unique encoder addresses",
    )


    bus_counts = Counter(
        encoder.get(
            "bus_name"
        )
        for encoder in encoders
    )


    check(
        bus_counts.get(
            "virtual_can0",
            0
        ) == 12,
        "virtual_can0 encoder count = 12",
    )


    check(
        bus_counts.get(
            "virtual_can1",
            0
        ) == 11,
        "virtual_can1 encoder count = 11",
    )


    motor_identity = {
        (
            motor.get(
                "joint_name"
            ),
            motor.get(
                "bus_name"
            ),
            motor.get(
                "motor_id"
            ),
        )
        for motor in motor_config.get(
            "motors",
            []
        )
    }


    encoder_identity = {
        (
            encoder.get(
                "joint_name"
            ),
            encoder.get(
                "bus_name"
            ),
            encoder.get(
                "motor_id"
            ),
        )
        for encoder in encoders
    }


    check(
        encoder_identity ==
        motor_identity,
        "encoder identities exactly match virtual motor identities",
    )


    for encoder in encoders:

        name = encoder.get(
            "joint_name"
        )

        check(
            encoder.get(
                "counts_per_revolution"
            ) == cpr,
            f"{name}: encoder resolution matches virtual contract",
        )


    transform_policy = encoder_config.get(
        "ros_transform_policy",
        {},
    )


    check(
        transform_policy.get(
            "direction_applied_here"
        ) is False,
        "direction transform not applied at encoder layer",
    )


    check(
        transform_policy.get(
            "zero_offset_applied_here"
        ) is False,
        "zero transform not applied at encoder layer",
    )


    check(
        transform_policy.get(
            "output_is_motor_side_position"
        ) is True,
        "encoder output remains motor-side position",
    )


    codec = encoder_config.get(
        "virtual_can_codec",
        {},
    )


    check(
        codec.get(
            "format"
        ) ==
        "SIMULATION_ONLY_NOT_ENCOS_PROTOCOL",
        "CAN codec explicitly marked simulation-only",
    )


    print()
    print(
        "============================================================"
    )


    if failures:
        print(
            " LAYER 09-10.08 VIRTUAL ENCODER CONTRACT: FAIL"
        )

        print(
            "============================================================"
        )

        print(
            f"FAILURE_COUNT={len(failures)}"
        )

        return 1


    print(
        " LAYER 09-10.08 VIRTUAL ENCODER CONTRACT: PASS"
    )

    print(
        "============================================================"
    )

    return 0


if __name__ == "__main__":
    raise SystemExit(
        main()
    )
