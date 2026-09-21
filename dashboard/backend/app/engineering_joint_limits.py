"""Engineering joint limits from the saved Asimov joint specification.

Canonical source:
    ros2_ws/src/humanoid_hardware/config/asimov_v1_joint_map.yaml

Required specification fields:
    reference_position_min_rad
    reference_position_max_rad

This module deliberately does NOT read URDF/Xacro joint limits.

For calibration:
    original_min = reference_position_min_rad
    original_max = reference_position_max_rad

Optional calibrated limits may only narrow this saved specification envelope:

    effective_min = max(original_min, calibrated_min)
    effective_max = min(original_max, calibrated_max)
"""

from __future__ import annotations

import argparse
import json
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Mapping, Sequence

import yaml

try:
    from .calibration_yaml_validator import (
        COMMAND_JOINTS,
        STATE_ONLY_JOINTS,
    )
except ImportError:
    from app.calibration_yaml_validator import (
        COMMAND_JOINTS,
        STATE_ONLY_JOINTS,
    )


SPEC_MIN_FIELD = "reference_position_min_rad"
SPEC_MAX_FIELD = "reference_position_max_rad"


class EngineeringLimitError(ValueError):
    """Raised when Asimov specification limits are missing or invalid."""


@dataclass(frozen=True)
class EngineeringJointLimit:
    """Original Asimov specification position envelope."""

    lower_rad: float
    upper_rad: float

    def contains(self, position_rad: float) -> bool:
        return self.lower_rad <= position_rad <= self.upper_rad


@dataclass(frozen=True)
class EffectiveJointLimit:
    """Specification envelope after optional calibrated narrowing."""

    lower_rad: float
    upper_rad: float


def _fail(message: str) -> None:
    raise EngineeringLimitError(message)


def _finite_number(value: Any, path: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        _fail(f"{path} must be numeric")

    result = float(value)

    if not math.isfinite(result):
        _fail(f"{path} must be finite")

    return result


def _has_limit_fields(record: Any) -> bool:
    return (
        isinstance(record, Mapping)
        and SPEC_MIN_FIELD in record
        and SPEC_MAX_FIELD in record
    )


def _discover_joint_records(
    node: Any,
    found: dict[str, Mapping[str, Any]],
    location: str = "root",
) -> None:
    """Discover joint records without assuming one specific YAML container.

    Supported forms include:

        joints:
          - joint_name: left_knee_joint
            reference_position_min_rad: ...
            reference_position_max_rad: ...

    and:

        joints:
          left_knee_joint:
            reference_position_min_rad: ...
            reference_position_max_rad: ...

    The canonical command-joint contract still has to resolve exactly once
    for every one of the 23 command joints.
    """

    if isinstance(node, Mapping):
        joint_name = node.get("joint_name")

        if (
            isinstance(joint_name, str)
            and joint_name in COMMAND_JOINTS
            and _has_limit_fields(node)
        ):
            if joint_name in found:
                _fail(
                    f"duplicate specification record for {joint_name}"
                )
            found[joint_name] = node

        for key, value in node.items():
            if (
                isinstance(key, str)
                and key in COMMAND_JOINTS
                and _has_limit_fields(value)
            ):
                if key in found:
                    # A keyed record may also include joint_name. If it is
                    # literally the same record already discovered above,
                    # do not count it twice.
                    if found[key] is not value:
                        _fail(
                            f"duplicate specification record for {key}"
                        )
                else:
                    found[key] = value

            _discover_joint_records(
                value,
                found,
                f"{location}.{key}",
            )

    elif isinstance(node, Sequence) and not isinstance(
        node,
        (str, bytes, bytearray),
    ):
        for index, value in enumerate(node):
            _discover_joint_records(
                value,
                found,
                f"{location}[{index}]",
            )


def extract_engineering_limits_from_config_data(
    data: Any,
) -> dict[str, EngineeringJointLimit]:
    """Extract the canonical 23 joint limits from parsed specification YAML."""

    if not isinstance(data, Mapping):
        _fail("Asimov joint specification root must be a mapping")

    discovered: dict[str, Mapping[str, Any]] = {}
    _discover_joint_records(data, discovered)

    missing = [
        name
        for name in COMMAND_JOINTS
        if name not in discovered
    ]

    if missing:
        _fail(
            "Asimov specification is missing command-joint limit records: "
            + ", ".join(missing)
        )

    limits: dict[str, EngineeringJointLimit] = {}

    for joint_name in COMMAND_JOINTS:
        record = discovered[joint_name]

        lower = _finite_number(
            record.get(SPEC_MIN_FIELD),
            f"{joint_name}.{SPEC_MIN_FIELD}",
        )
        upper = _finite_number(
            record.get(SPEC_MAX_FIELD),
            f"{joint_name}.{SPEC_MAX_FIELD}",
        )

        if lower >= upper:
            _fail(
                f"{joint_name} specification min must be < max; "
                f"got {lower} >= {upper}"
            )

        limits[joint_name] = EngineeringJointLimit(
            lower_rad=lower,
            upper_rad=upper,
        )

    if len(limits) != 23:
        _fail(
            f"expected 23 command-joint limits; got {len(limits)}"
        )

    if set(limits).intersection(STATE_ONLY_JOINTS):
        _fail("state-only wrist joints entered command limit table")

    if tuple(limits.keys()) != COMMAND_JOINTS:
        _fail("engineering-limit output order is not canonical")

    return limits


def load_engineering_joint_limits(
    path: str | Path,
) -> dict[str, EngineeringJointLimit]:
    """Load Asimov specification limits from asimov_v1_joint_map.yaml."""

    source = Path(path)

    if not source.is_file():
        _fail(f"Asimov joint specification not found: {source}")

    try:
        data = yaml.safe_load(source.read_text())
    except yaml.YAMLError as exc:
        raise EngineeringLimitError(
            f"invalid YAML in Asimov joint specification: {exc}"
        ) from exc

    return extract_engineering_limits_from_config_data(data)


def compute_effective_limit(
    engineering: EngineeringJointLimit,
    calibrated_min_rad: float | None,
    calibrated_max_rad: float | None,
) -> EffectiveJointLimit:
    """Apply optional calibrated limits without expanding the specification."""

    if (calibrated_min_rad is None) != (calibrated_max_rad is None):
        _fail(
            "calibrated min/max must both be null or both be provided"
        )

    if calibrated_min_rad is None:
        return EffectiveJointLimit(
            lower_rad=engineering.lower_rad,
            upper_rad=engineering.upper_rad,
        )

    calibrated_min = _finite_number(
        calibrated_min_rad,
        "calibrated_limit_min_rad",
    )
    calibrated_max = _finite_number(
        calibrated_max_rad,
        "calibrated_limit_max_rad",
    )

    if calibrated_min >= calibrated_max:
        _fail("calibrated min must be < calibrated max")

    effective_min = max(
        engineering.lower_rad,
        calibrated_min,
    )
    effective_max = min(
        engineering.upper_rad,
        calibrated_max,
    )

    if effective_min >= effective_max:
        _fail(
            "calibrated limits do not overlap the Asimov specification "
            "envelope"
        )

    return EffectiveJointLimit(
        lower_rad=effective_min,
        upper_rad=effective_max,
    )


def limits_to_jsonable(
    limits: Mapping[str, EngineeringJointLimit],
) -> dict[str, dict[str, float]]:
    return {
        name: {
            "original_min_rad": limit.lower_rad,
            "original_max_rad": limit.upper_rad,
        }
        for name, limit in limits.items()
    }


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Load the canonical 23 command-joint limits from the saved "
            "Asimov joint specification config."
        )
    )
    parser.add_argument(
        "path",
        type=Path,
        help="Path to asimov_v1_joint_map.yaml",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Print a JSON limit table.",
    )
    return parser


def main() -> int:
    args = _build_parser().parse_args()

    try:
        limits = load_engineering_joint_limits(args.path)
    except EngineeringLimitError as exc:
        if args.json:
            print(
                json.dumps(
                    {
                        "valid": False,
                        "source": str(args.path),
                        "error": str(exc),
                    },
                    sort_keys=True,
                )
            )
        else:
            print(f"[FAIL] {exc}")
        return 2

    if args.json:
        print(
            json.dumps(
                {
                    "valid": True,
                    "source": str(args.path),
                    "source_type": "asimov_joint_specification_config",
                    "min_field": SPEC_MIN_FIELD,
                    "max_field": SPEC_MAX_FIELD,
                    "command_joint_count": len(limits),
                    "limits": limits_to_jsonable(limits),
                },
                sort_keys=False,
            )
        )
    else:
        print("[PASS] Asimov specification joint limits loaded")
        print(f"[PASS] command_joint_count={len(limits)}")
        print(f"[INFO] min_field={SPEC_MIN_FIELD}")
        print(f"[INFO] max_field={SPEC_MAX_FIELD}")
        print()
        print(
            f"{'joint':34s} "
            f"{'original_min_rad':>18s} "
            f"{'original_max_rad':>18s}"
        )
        print("-" * 74)

        for name, limit in limits.items():
            print(
                f"{name:34s} "
                f"{limit.lower_rad:18.6f} "
                f"{limit.upper_rad:18.6f}"
            )

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
