"""Deterministic ENCOS calibration table.

Layer 09-10.07 combines two already-qualified persistent sources:

1. Authoritative calibration configuration:
   data/calibration/encos_calibration.yaml

2. Saved Asimov joint specification:
   ros2_ws/src/humanoid_hardware/config/asimov_v1_joint_map.yaml

The resulting table has exactly 23 command-joint entries in canonical order.

This module is NON-RT infrastructure. File loading and YAML parsing must never
be called from EncosSystemInterface::read() or any other real-time loop.

A future non-RT reload path may load/validate this table and then atomically
replace an in-memory table visible to the RT path.
"""

from __future__ import annotations

import argparse
import json
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType
from typing import Any, Mapping

try:
    from .calibration_yaml_validator import (
        COMMAND_JOINTS,
        CalibrationDatabase,
        JointCalibration,
        load_calibration_file,
    )
    from .engineering_joint_limits import (
        EngineeringJointLimit,
        compute_effective_limit,
        load_engineering_joint_limits,
    )
except ImportError:
    from app.calibration_yaml_validator import (
        COMMAND_JOINTS,
        CalibrationDatabase,
        JointCalibration,
        load_calibration_file,
    )
    from app.engineering_joint_limits import (
        EngineeringJointLimit,
        compute_effective_limit,
        load_engineering_joint_limits,
    )


class CalibrationTableError(ValueError):
    """Raised when qualified sources cannot form one safe runtime table."""


@dataclass(frozen=True)
class CalibrationTableEntry:
    """One immutable command-joint calibration/runtime configuration row."""

    index: int
    joint_name: str

    can_number: int | None
    motor_id: int | None

    direction: int
    adjust_rad: float
    calibrated: bool

    original_min_rad: float
    original_max_rad: float

    calibrated_min_rad: float | None
    calibrated_max_rad: float | None

    effective_min_rad: float
    effective_max_rad: float

    @property
    def mapped(self) -> bool:
        return self.can_number is not None and self.motor_id is not None

    @property
    def calibrated_limits_configured(self) -> bool:
        return (
            self.calibrated_min_rad is not None
            and self.calibrated_max_rad is not None
        )

    @property
    def address(self) -> tuple[int, int] | None:
        if not self.mapped:
            return None

        assert self.can_number is not None
        assert self.motor_id is not None

        return (self.can_number, self.motor_id)


@dataclass(frozen=True)
class EncosCalibrationTable:
    """Immutable 23-joint calibration table and lookup indexes."""

    entries: tuple[CalibrationTableEntry, ...]
    by_joint: Mapping[str, CalibrationTableEntry]
    by_address: Mapping[tuple[int, int], CalibrationTableEntry]

    def mapped_count(self) -> int:
        return sum(entry.mapped for entry in self.entries)

    def calibrated_count(self) -> int:
        return sum(entry.calibrated for entry in self.entries)

    def calibrated_limit_count(self) -> int:
        return sum(
            entry.calibrated_limits_configured
            for entry in self.entries
        )

    def joint(self, joint_name: str) -> CalibrationTableEntry:
        try:
            return self.by_joint[joint_name]
        except KeyError as exc:
            raise CalibrationTableError(
                f"unknown command joint: {joint_name}"
            ) from exc

    def address(
        self,
        can_number: int,
        motor_id: int,
    ) -> CalibrationTableEntry:
        key = (can_number, motor_id)

        try:
            return self.by_address[key]
        except KeyError as exc:
            raise CalibrationTableError(
                f"unmapped ENCOS address CAN={can_number}, ID={motor_id}"
            ) from exc


def _fail(message: str) -> None:
    raise CalibrationTableError(message)


def _validate_source_contracts(
    calibration: CalibrationDatabase,
    engineering_limits: Mapping[str, EngineeringJointLimit],
) -> None:
    calibration_names = tuple(calibration.joints.keys())
    limit_names = tuple(engineering_limits.keys())

    if calibration_names != COMMAND_JOINTS:
        _fail(
            "calibration database does not match canonical 23-joint order"
        )

    if limit_names != COMMAND_JOINTS:
        _fail(
            "Asimov specification limits do not match canonical "
            "23-joint order"
        )

    if len(calibration.joints) != 23:
        _fail(
            f"calibration database joint count is "
            f"{len(calibration.joints)}, expected 23"
        )

    if len(engineering_limits) != 23:
        _fail(
            f"specification limit count is "
            f"{len(engineering_limits)}, expected 23"
        )


def _build_entry(
    index: int,
    joint_name: str,
    calibration: JointCalibration,
    engineering: EngineeringJointLimit,
) -> CalibrationTableEntry:
    effective = compute_effective_limit(
        engineering,
        calibration.calibrated_limit_min_rad,
        calibration.calibrated_limit_max_rad,
    )

    return CalibrationTableEntry(
        index=index,
        joint_name=joint_name,
        can_number=calibration.can_number,
        motor_id=calibration.motor_id,
        direction=calibration.direction,
        adjust_rad=calibration.adjust_rad,
        calibrated=calibration.calibrated,
        original_min_rad=engineering.lower_rad,
        original_max_rad=engineering.upper_rad,
        calibrated_min_rad=calibration.calibrated_limit_min_rad,
        calibrated_max_rad=calibration.calibrated_limit_max_rad,
        effective_min_rad=effective.lower_rad,
        effective_max_rad=effective.upper_rad,
    )


def build_calibration_table(
    calibration: CalibrationDatabase,
    engineering_limits: Mapping[str, EngineeringJointLimit],
) -> EncosCalibrationTable:
    """Build one deterministic immutable 23-joint table in memory."""

    _validate_source_contracts(
        calibration,
        engineering_limits,
    )

    entries: list[CalibrationTableEntry] = []
    by_joint: dict[str, CalibrationTableEntry] = {}
    by_address: dict[
        tuple[int, int],
        CalibrationTableEntry,
    ] = {}

    for index, joint_name in enumerate(COMMAND_JOINTS):
        entry = _build_entry(
            index=index,
            joint_name=joint_name,
            calibration=calibration.joints[joint_name],
            engineering=engineering_limits[joint_name],
        )

        if entry.joint_name in by_joint:
            _fail(
                f"duplicate command joint in runtime table: "
                f"{entry.joint_name}"
            )

        by_joint[entry.joint_name] = entry

        if entry.address is not None:
            if entry.address in by_address:
                previous = by_address[entry.address]
                _fail(
                    "duplicate ENCOS runtime address "
                    f"CAN={entry.address[0]}, ID={entry.address[1]} "
                    f"for {previous.joint_name} and {entry.joint_name}"
                )

            by_address[entry.address] = entry

        entries.append(entry)

    table = EncosCalibrationTable(
        entries=tuple(entries),
        by_joint=MappingProxyType(by_joint),
        by_address=MappingProxyType(by_address),
    )

    if len(table.entries) != 23:
        _fail(
            f"runtime table has {len(table.entries)} rows, expected 23"
        )

    if tuple(entry.joint_name for entry in table.entries) != COMMAND_JOINTS:
        _fail("runtime table ordering is not canonical")

    return table


def load_calibration_table(
    calibration_path: str | Path,
    specification_path: str | Path,
) -> EncosCalibrationTable:
    """Load both qualified persistent sources outside any RT loop."""

    calibration = load_calibration_file(calibration_path)
    engineering_limits = load_engineering_joint_limits(
        specification_path
    )

    return build_calibration_table(
        calibration,
        engineering_limits,
    )


def entry_to_jsonable(
    entry: CalibrationTableEntry,
) -> dict[str, Any]:
    return {
        "index": entry.index,
        "joint_name": entry.joint_name,
        "can_number": entry.can_number,
        "motor_id": entry.motor_id,
        "mapped": entry.mapped,
        "direction": entry.direction,
        "adjust_rad": entry.adjust_rad,
        "calibrated": entry.calibrated,
        "original_min_rad": entry.original_min_rad,
        "original_max_rad": entry.original_max_rad,
        "calibrated_min_rad": entry.calibrated_min_rad,
        "calibrated_max_rad": entry.calibrated_max_rad,
        "effective_min_rad": entry.effective_min_rad,
        "effective_max_rad": entry.effective_max_rad,
    }


def table_summary(
    table: EncosCalibrationTable,
) -> dict[str, Any]:
    return {
        "valid": True,
        "command_joint_count": len(table.entries),
        "mapped_count": table.mapped_count(),
        "calibrated_count": table.calibrated_count(),
        "calibrated_limit_count": table.calibrated_limit_count(),
        "address_lookup_count": len(table.by_address),
    }


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Load the Humanoid Robot 23-joint ENCOS calibration table."
        )
    )

    parser.add_argument(
        "calibration_path",
        type=Path,
        help="Path to data/calibration/encos_calibration.yaml",
    )

    parser.add_argument(
        "specification_path",
        type=Path,
        help="Path to humanoid_hardware/config/asimov_v1_joint_map.yaml",
    )

    parser.add_argument(
        "--json",
        action="store_true",
        help="Print the entire runtime table as JSON.",
    )

    return parser


def main() -> int:
    args = _build_parser().parse_args()

    try:
        table = load_calibration_table(
            args.calibration_path,
            args.specification_path,
        )
    except Exception as exc:
        if args.json:
            print(
                json.dumps(
                    {
                        "valid": False,
                        "error": str(exc),
                    },
                    sort_keys=True,
                )
            )
        else:
            print(f"[FAIL] {exc}")
        return 2

    summary = table_summary(table)

    if args.json:
        print(
            json.dumps(
                {
                    **summary,
                    "entries": [
                        entry_to_jsonable(entry)
                        for entry in table.entries
                    ],
                },
                sort_keys=False,
            )
        )
        return 0

    print("[PASS] ENCOS calibration table loaded")
    print(
        f"[PASS] command_joint_count="
        f"{summary['command_joint_count']}"
    )
    print(f"[INFO] mapped_count={summary['mapped_count']}")
    print(
        f"[INFO] calibrated_count="
        f"{summary['calibrated_count']}"
    )
    print(
        f"[INFO] calibrated_limit_count="
        f"{summary['calibrated_limit_count']}"
    )
    print(
        f"[INFO] address_lookup_count="
        f"{summary['address_lookup_count']}"
    )
    print()
    print(
        f"{'#':>2s} "
        f"{'joint':34s} "
        f"{'CAN':>4s} "
        f"{'ID':>5s} "
        f"{'dir':>4s} "
        f"{'adjust':>10s} "
        f"{'orig_min':>10s} "
        f"{'orig_max':>10s} "
        f"{'eff_min':>10s} "
        f"{'eff_max':>10s} "
        f"{'cal':>5s}"
    )
    print("-" * 124)

    for entry in table.entries:
        can_text = (
            "-"
            if entry.can_number is None
            else str(entry.can_number)
        )
        id_text = (
            "-"
            if entry.motor_id is None
            else str(entry.motor_id)
        )

        print(
            f"{entry.index:2d} "
            f"{entry.joint_name:34s} "
            f"{can_text:>4s} "
            f"{id_text:>5s} "
            f"{entry.direction:4d} "
            f"{entry.adjust_rad:10.6f} "
            f"{entry.original_min_rad:10.6f} "
            f"{entry.original_max_rad:10.6f} "
            f"{entry.effective_min_rad:10.6f} "
            f"{entry.effective_max_rad:10.6f} "
            f"{str(entry.calibrated):>5s}"
        )

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
