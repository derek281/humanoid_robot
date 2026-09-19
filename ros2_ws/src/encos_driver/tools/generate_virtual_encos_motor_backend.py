#!/usr/bin/env python3

from pathlib import Path
import sys

try:
    import yaml
except Exception as exc:
    print(f"FAIL: PyYAML unavailable: {exc}")
    raise SystemExit(2)


EXPECTED_MOTOR_COUNT = 23
EXPECTED_BUSES = {
    "virtual_can0",
    "virtual_can1",
}


def load_yaml(path):
    return yaml.safe_load(
        path.read_text(
            encoding="utf-8"
        )
    )


def validate_source(database):
    failures = []

    if database.get(
        "database_type"
    ) != "virtual_test":
        failures.append(
            "source database must be virtual_test"
        )

    if database.get(
        "hardware_verified"
    ) is not False:
        failures.append(
            "source hardware_verified must be false"
        )

    records = database.get(
        "joints",
        []
    )

    if len(records) != EXPECTED_MOTOR_COUNT:
        failures.append(
            "source must contain exactly 23 motors"
        )

    names = []
    addresses = []

    for record in records:
        name = record.get(
            "joint_name"
        )

        bus = record.get(
            "bus_name"
        )

        motor_id = record.get(
            "motor_id"
        )

        mapping_status = record.get(
            "mapping_status"
        )

        if mapping_status != "MAPPED":
            failures.append(
                f"{name}: mapping_status is not MAPPED"
            )

        if not isinstance(
            name,
            str,
        ) or not name:
            failures.append(
                "invalid joint name"
            )

        if bus not in EXPECTED_BUSES:
            failures.append(
                f"{name}: unexpected virtual bus {bus}"
            )

        if (
            isinstance(motor_id, bool)
            or not isinstance(motor_id, int)
            or motor_id < 0
            or motor_id > 65535
        ):
            failures.append(
                f"{name}: invalid motor ID"
            )

        names.append(
            name
        )

        addresses.append(
            (
                bus,
                motor_id,
            )
        )

    if len(names) != len(set(names)):
        failures.append(
            "duplicate joint name"
        )

    if (
        len(addresses)
        != len(set(addresses))
    ):
        failures.append(
            "duplicate virtual motor address"
        )

    if failures:
        for failure in failures:
            print(
                "FAIL:",
                failure,
            )

        raise SystemExit(1)

    return records


def generate_backend_yaml(
    records,
):
    motors = []

    for record in records:
        motors.append(
            {
                "joint_name":
                    record["joint_name"],

                "bus_name":
                    record["bus_name"],

                "motor_id":
                    record["motor_id"],

                "initial_position_rad":
                    0.0,

                "initial_velocity_rad_s":
                    0.0,

                "initial_target_rad":
                    0.0,

                "max_velocity_rad_s":
                    1.0,

                "response_delay_sec":
                    0.0,

                "connected":
                    True,

                "enabled":
                    True,

                "fault":
                    "NONE",
            }
        )

    return {
        "schema_version": 1,

        "backend_name":
            "virtual_encos_motor_backend",

        "backend_type":
            "virtual",

        "real_motor_required":
            False,

        "real_usb_can_required":
            False,

        "motor_count":
            len(motors),

        "position_unit":
            "rad",

        "velocity_unit":
            "rad_per_sec",

        "simulation":
            {
                "recommended_update_rate_hz":
                    1000.0,

                "position_response":
                    "velocity_limited",

                "default_max_velocity_rad_s":
                    1.0,

                "default_response_delay_sec":
                    0.0,
            },

        "fault_modes":
            [
                "NONE",
                "DISCONNECTED",
                "STUCK",
                "ENCODER_INVALID",
            ],

        "hardware_verified":
            False,

        "motors":
            motors,
    }


def generate_cpp_manifest(
    records,
):
    lines = []

    lines.append(
        "#pragma once"
    )

    lines.append("")
    lines.append(
        "#include <array>"
    )
    lines.append(
        "#include <cstdint>"
    )
    lines.append("")

    lines.append(
        "namespace encos_driver"
    )
    lines.append("{")
    lines.append(
        "namespace virtual_backend"
    )
    lines.append("{")
    lines.append("")

    lines.append(
        "struct VirtualMotorManifestEntry"
    )
    lines.append("{")
    lines.append(
        "  const char * joint_name;"
    )
    lines.append(
        "  const char * bus_name;"
    )
    lines.append(
        "  std::uint16_t motor_id;"
    )
    lines.append("};")
    lines.append("")

    lines.append(
        "inline constexpr "
        "std::array<VirtualMotorManifestEntry, 23> "
        "kVirtualMotorManifest{{"
    )

    for record in records:
        lines.append(
            '  {"'
            + record["joint_name"]
            + '", "'
            + record["bus_name"]
            + '", '
            + str(record["motor_id"])
            + "},"
        )

    lines.append(
        "}};"
    )
    lines.append("")

    lines.append(
        "}  // namespace virtual_backend"
    )
    lines.append(
        "}  // namespace encos_driver"
    )
    lines.append("")

    return "\n".join(
        lines
    )


def main():
    if len(sys.argv) != 2:
        print(
            "Usage: "
            "generate_virtual_encos_motor_backend.py "
            "<encos_driver_path>"
        )
        return 2

    package = Path(
        sys.argv[1]
    )

    source_path = (
        package
        / "config"
        / "encos_calibration_virtual.yaml"
    )

    backend_path = (
        package
        / "config"
        / "virtual_encos_motor_backend.yaml"
    )

    header_path = (
        package
        / "include"
        / "encos_driver"
        / "generated_virtual_motor_manifest.hpp"
    )

    if not source_path.is_file():
        print(
            f"FAIL: missing source database: "
            f"{source_path}"
        )
        return 1

    database = load_yaml(
        source_path
    )

    records = validate_source(
        database
    )

    backend = generate_backend_yaml(
        records
    )

    backend_path.write_text(
        yaml.safe_dump(
            backend,
            sort_keys=False,
        ),
        encoding="utf-8",
    )

    header_path.write_text(
        generate_cpp_manifest(
            records
        ),
        encoding="utf-8",
    )

    print(
        "PASS: source virtual calibration database validated"
    )

    print(
        "PASS: generated virtual motor backend YAML"
    )

    print(
        backend_path
    )

    print(
        "PASS: generated C++ virtual motor manifest"
    )

    print(
        header_path
    )

    print()
    print(
        "VIRTUAL_MOTOR_COUNT=23"
    )

    print(
        "REAL_MOTOR_REQUIRED=false"
    )

    print(
        "REAL_USB_CAN_REQUIRED=false"
    )

    print(
        "HARDWARE_VERIFIED=false"
    )

    return 0


if __name__ == "__main__":
    raise SystemExit(
        main()
    )
