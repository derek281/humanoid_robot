#!/usr/bin/env python3

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Sequence

import math
import yaml


@dataclass(frozen=True)
class JointActuatorSpec:

    joint_name: str
    family: str
    actuator_model: str
    torque_domain: str

    rated_torque_nm: float
    peak_torque_nm: float

    velocity_limit_rad_s: float

    armature: float
    static_friction: float
    dynamic_friction: float


def _positive_finite(
    name: str,
    value: float,
) -> float:

    value = float(value)

    if (
        not math.isfinite(value)
        or value <= 0.0
    ):
        raise ValueError(
            f"{name} must be finite and positive."
        )

    return value


def _nonnegative_finite(
    name: str,
    value: float,
) -> float:

    value = float(value)

    if (
        not math.isfinite(value)
        or value < 0.0
    ):
        raise ValueError(
            f"{name} must be finite and non-negative."
        )

    return value


def load_actuator_contract(
    path: str | Path,
    expected_joint_order: Sequence[str],
) -> tuple[
    list[JointActuatorSpec],
    dict,
]:

    contract_path = Path(path)

    if not contract_path.is_file():
        raise FileNotFoundError(
            f"Actuator contract not found: "
            f"{contract_path}"
        )

    with contract_path.open(
        "r",
        encoding="utf-8",
    ) as stream:

        data = yaml.safe_load(stream)

    if not isinstance(data, dict):
        raise ValueError(
            "Actuator contract root must be a mapping."
        )

    if int(data.get("schema_version", -1)) != 1:
        raise ValueError(
            "Unsupported actuator contract schema."
        )

    contract_order = list(
        data.get(
            "command_joint_order",
            [],
        )
    )

    if (
        contract_order
        != list(expected_joint_order)
    ):
        raise ValueError(
            "Actuator contract command_joint_order "
            "does not match the servo joint order."
        )

    if len(contract_order) != 23:
        raise ValueError(
            "ASIMOV MuJoCo actuator contract must "
            "contain exactly 23 command joints."
        )

    families = data.get(
        "families",
        {},
    )

    joint_family_map = data.get(
        "joints",
        {},
    )

    if not isinstance(families, dict):
        raise ValueError(
            "families must be a mapping."
        )

    if not isinstance(joint_family_map, dict):
        raise ValueError(
            "joints must be a mapping."
        )

    specs: list[JointActuatorSpec] = []

    for joint_name in expected_joint_order:

        if joint_name not in joint_family_map:
            raise ValueError(
                f"Missing actuator mapping for "
                f"{joint_name}."
            )

        family_name = str(
            joint_family_map[joint_name]
        )

        if family_name not in families:
            raise ValueError(
                f"Unknown actuator family "
                f"{family_name} for {joint_name}."
            )

        row = families[family_name]

        rated = _positive_finite(
            f"{joint_name}.rated_torque_nm",
            row["rated_torque_nm"],
        )

        peak = _positive_finite(
            f"{joint_name}.peak_torque_nm",
            row["peak_torque_nm"],
        )

        if peak < rated:
            raise ValueError(
                f"{joint_name}: peak torque is "
                f"smaller than rated torque."
            )

        specs.append(
            JointActuatorSpec(
                joint_name=joint_name,

                family=family_name,

                actuator_model=str(
                    row["actuator_model"]
                ),

                torque_domain=str(
                    row["torque_domain"]
                ),

                rated_torque_nm=rated,

                peak_torque_nm=peak,

                velocity_limit_rad_s=(
                    _positive_finite(
                        (
                            f"{joint_name}."
                            "velocity_limit_rad_s"
                        ),
                        row[
                            "velocity_limit_rad_s"
                        ],
                    )
                ),

                armature=(
                    _nonnegative_finite(
                        f"{joint_name}.armature",
                        row["armature"],
                    )
                ),

                static_friction=(
                    _nonnegative_finite(
                        (
                            f"{joint_name}."
                            "static_friction"
                        ),
                        row["static_friction"],
                    )
                ),

                dynamic_friction=(
                    _nonnegative_finite(
                        (
                            f"{joint_name}."
                            "dynamic_friction"
                        ),
                        row["dynamic_friction"],
                    )
                ),
            )
        )

    policy = data.get(
        "policy",
        {},
    )

    if (
        policy.get(
            "runtime_torque_limit"
        )
        != "rated_only"
    ):
        raise ValueError(
            "05-03.04 requires runtime torque "
            "policy rated_only."
        )

    peak_policy = policy.get(
        "peak_operation",
        {},
    )

    if bool(
        peak_policy.get(
            "allowed",
            True,
        )
    ):
        raise ValueError(
            "Peak operation must remain disabled "
            "in Layer 05-03.04."
        )

    return specs, policy
