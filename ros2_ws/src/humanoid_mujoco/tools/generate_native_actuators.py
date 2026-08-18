#!/usr/bin/env python3

"""Generate native MuJoCo torque motors for the 23-DOF baseline.

Inputs
------
--source:
    Preserved original ASIMO MJCF. This file is read only.

--canonical:
    Canonical integration MJCF. The generated actuator block is inserted
    into this file only after a temporary candidate compiles successfully.

--joint-map:
    Section 00-06.10 MuJoCo-to-ROS joint mapping.

--config:
    Persistent actuator configuration JSON.

--report:
    Per-run actuator-generation report.

Actuator model
--------------
This generator creates MuJoCo <motor> actuators.

For the provisional configuration:

- gear = 1;
- ctrlrange = [-1, +1];
- forcerange = [-1, +1];
- control is interpreted as direct actuator force;
- for a hinge transmission with gear 1, the result is direct joint torque.

The provisional +/-1 N·m range is intentionally conservative. It validates
the interface without pretending that verified ENCOS motor limits are known.

Safety
------
1. The preserved source MJCF is never modified.
2. The canonical file is backed up before replacement.
3. A candidate file is compiled before replacing the canonical file.
4. Replacement uses an atomic rename.
5. Existing non-generated actuator sections cause an immediate failure.
6. The script writes a failure report when possible.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import sys
from datetime import datetime
from pathlib import Path
from typing import Any
from xml.sax.saxutils import quoteattr

import mujoco
import numpy as np


EXPECTED_MUJOCO_VERSION = "3.4.0"

# These markers make actuator generation repeatable.
# A later rerun replaces only the block managed by this script.
BEGIN_MARKER = (
    "<!-- BEGIN GENERATED ACTUATORS: COMPONENT 00-06.11 -->"
)
END_MARKER = (
    "<!-- END GENERATED ACTUATORS: COMPONENT 00-06.11 -->"
)

# Conservative temporary values for interface testing.
PROVISIONAL_CTRL_MIN = -1.0
PROVISIONAL_CTRL_MAX = 1.0
PROVISIONAL_FORCE_MIN = -1.0
PROVISIONAL_FORCE_MAX = 1.0
PROVISIONAL_GEAR = 1.0


def sha256_file(path: Path) -> str:
    """Return the SHA-256 checksum of one file."""

    digest = hashlib.sha256()

    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)

    return digest.hexdigest()


def object_name(
    model: mujoco.MjModel,
    object_type: mujoco.mjtObj,
    object_id: int,
) -> str:
    """Return a compiled MuJoCo object name."""

    if object_id < 0:
        return ""

    value = mujoco.mj_id2name(
        model,
        object_type,
        int(object_id),
    )

    return value or ""


def structural_dimensions(
    model: mujoco.MjModel,
) -> dict[str, int]:
    """Return dimensions that actuators must not change."""

    return {
        "nq": int(model.nq),
        "nv": int(model.nv),
        "nbody": int(model.nbody),
        "njnt": int(model.njnt),
        "ngeom": int(model.ngeom),
        "nmesh": int(model.nmesh),
        "nsite": int(model.nsite),
        "ncam": int(model.ncam),
        "nlight": int(model.nlight),
        "nsensor": int(model.nsensor),
        "nsensordata": int(model.nsensordata),
    }


def load_hardware_rows(
    joint_map_path: Path,
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Load and validate the ordered 23-joint baseline."""

    mapping = json.loads(
        joint_map_path.read_text(encoding="utf-8")
    )

    if mapping.get("status") != "passed":
        raise RuntimeError(
            "The Section 00-06.10 joint map did not pass."
        )

    if mapping.get("section") != "00-06.10":
        raise RuntimeError(
            "The supplied joint map is not from Section 00-06.10."
        )

    hardware_rows = [
        row
        for row in mapping.get("joints", [])
        if row.get("actuation_policy")
        == "hardware_baseline_23dof"
    ]

    # Sort by the command order selected in Section 00-06.10.
    hardware_rows.sort(
        key=lambda row: int(row["hardware_command_index"])
    )

    expected_indices = list(range(23))
    actual_indices = [
        int(row["hardware_command_index"])
        for row in hardware_rows
    ]

    if actual_indices != expected_indices:
        raise RuntimeError(
            "Hardware command indices are not contiguous 0 through 22."
        )

    if len(hardware_rows) != 23:
        raise RuntimeError(
            f"Expected 23 hardware joints, found {len(hardware_rows)}."
        )

    return mapping, hardware_rows


def remove_previous_generated_block(xml_text: str) -> str:
    """Remove a previously generated actuator block.

    A manually authored actuator section outside the managed markers causes
    a failure rather than being overwritten.
    """

    begin_count = xml_text.count(BEGIN_MARKER)
    end_count = xml_text.count(END_MARKER)

    if begin_count != end_count:
        raise RuntimeError(
            "Generated actuator markers are incomplete or mismatched."
        )

    if begin_count > 1:
        raise RuntimeError(
            "More than one generated actuator block was found."
        )

    if begin_count == 1:
        begin_index = xml_text.index(BEGIN_MARKER)
        end_index = (
            xml_text.index(END_MARKER)
            + len(END_MARKER)
        )

        xml_text = (
            xml_text[:begin_index]
            + xml_text[end_index:]
        )

    # Refuse to overwrite any actuator section not owned by this script.
    if re.search(r"<actuator(?:\s|>)", xml_text):
        raise RuntimeError(
            "An unmanaged <actuator> section already exists. "
            "No file was modified."
        )

    return xml_text


def create_actuator_block(
    hardware_rows: list[dict[str, Any]],
) -> tuple[str, list[dict[str, Any]]]:
    """Create the generated XML block and its configuration records."""

    xml_lines = [
        "  " + BEGIN_MARKER,
        "  <!--",
        "    Native torque motors for the current 23-DOF baseline.",
        "",
        "    IMPORTANT:",
        "    The +/-1 N*m ranges are provisional validation limits.",
        "    Replace them with verified actuator and reducer limits",
        "    before standing, balancing, or walking experiments.",
        "  -->",
        "  <actuator>",
    ]

    records: list[dict[str, Any]] = []

    for row in hardware_rows:
        joint_name = str(row["ros_joint_name"])
        command_index = int(row["hardware_command_index"])
        actuator_name = f"motor_{joint_name}"

        # quoteattr safely creates an XML-quoted attribute value.
        xml_lines.append(
            "    <motor"
            f" name={quoteattr(actuator_name)}"
            f" joint={quoteattr(joint_name)}"
            ' gear="1"'
            ' ctrllimited="true"'
            ' ctrlrange="-1 1"'
            ' forcelimited="true"'
            ' forcerange="-1 1"'
            " />"
        )

        records.append(
            {
                "actuator_index_expected": command_index,
                "actuator_name": actuator_name,
                "joint_name": joint_name,
                "functional_group": row.get(
                    "functional_group"
                ),
                "hardware_command_index": command_index,
                "actuator_type": "motor",
                "gear": PROVISIONAL_GEAR,
                "control_unit": "N*m_with_gear_1",
                "control_range": [
                    PROVISIONAL_CTRL_MIN,
                    PROVISIONAL_CTRL_MAX,
                ],
                "force_range": [
                    PROVISIONAL_FORCE_MIN,
                    PROVISIONAL_FORCE_MAX,
                ],
                "limit_status": (
                    "provisional_interface_validation_only"
                ),
            }
        )

    xml_lines.extend(
        [
            "  </actuator>",
            "  " + END_MARKER,
        ]
    )

    return "\n".join(xml_lines), records


def insert_before_mujoco_close(
    xml_text: str,
    actuator_block: str,
) -> str:
    """Insert the generated block immediately before </mujoco>."""

    closing_tag = "</mujoco>"
    closing_index = xml_text.rfind(closing_tag)

    if closing_index < 0:
        raise RuntimeError(
            "Canonical MJCF has no closing </mujoco> tag."
        )

    prefix = xml_text[:closing_index].rstrip()
    suffix = xml_text[closing_index:]

    return (
        prefix
        + "\n\n"
        + actuator_block
        + "\n"
        + suffix
    )


def validate_compiled_actuators(
    model: mujoco.MjModel,
    records: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Validate compiled actuator order, targets, limits, and gear."""

    if model.nu != len(records):
        raise RuntimeError(
            f"Expected nu={len(records)}, found nu={model.nu}."
        )

    if model.na != 0:
        raise RuntimeError(
            f"Torque motors should be stateless, but na={model.na}."
        )

    compiled_records: list[dict[str, Any]] = []

    for actuator_id, expected in enumerate(records):
        actuator_name = object_name(
            model,
            mujoco.mjtObj.mjOBJ_ACTUATOR,
            actuator_id,
        )

        transmission_type = int(
            model.actuator_trntype[actuator_id]
        )

        target_joint_id = int(
            model.actuator_trnid[actuator_id][0]
        )

        target_joint_name = object_name(
            model,
            mujoco.mjtObj.mjOBJ_JOINT,
            target_joint_id,
        )

        control_range = np.asarray(
            model.actuator_ctrlrange[actuator_id],
            dtype=float,
        )

        force_range = np.asarray(
            model.actuator_forcerange[actuator_id],
            dtype=float,
        )

        gear = float(
            model.actuator_gear[actuator_id][0]
        )

        checks = {
            "actuator_name": (
                actuator_name
                == expected["actuator_name"]
            ),
            "target_joint": (
                target_joint_name
                == expected["joint_name"]
            ),
            "joint_transmission": (
                transmission_type
                == int(mujoco.mjtTrn.mjTRN_JOINT)
            ),
            "control_limited": bool(
                model.actuator_ctrllimited[actuator_id]
            ),
            "force_limited": bool(
                model.actuator_forcelimited[actuator_id]
            ),
            "control_range": bool(
                np.allclose(
                    control_range,
                    [-1.0, 1.0],
                    atol=1e-12,
                    rtol=0.0,
                )
            ),
            "force_range": bool(
                np.allclose(
                    force_range,
                    [-1.0, 1.0],
                    atol=1e-12,
                    rtol=0.0,
                )
            ),
            "gear": bool(
                np.isclose(
                    gear,
                    1.0,
                    atol=1e-12,
                    rtol=0.0,
                )
            ),
        }

        if not all(checks.values()):
            raise RuntimeError(
                "Compiled actuator validation failed for "
                f"actuator ID {actuator_id}: {checks}"
            )

        compiled_records.append(
            {
                "actuator_id": actuator_id,
                "actuator_name": actuator_name,
                "target_joint_id": target_joint_id,
                "target_joint_name": target_joint_name,
                "control_range": control_range.tolist(),
                "force_range": force_range.tolist(),
                "gear": gear,
                "checks": checks,
            }
        )

    return compiled_records


def execute(args: argparse.Namespace) -> dict[str, Any]:
    """Generate, install, compile, and validate the actuators."""

    source_path = args.source.expanduser().resolve()
    canonical_path = args.canonical.expanduser().resolve()
    joint_map_path = args.joint_map.expanduser().resolve()
    config_path = args.config.expanduser().resolve()
    report_path = args.report.expanduser().resolve()

    print("=" * 76)
    print("Layer 00 — Component 00-06.11")
    print("Native MuJoCo Torque Actuator Generation")
    print("=" * 76)

    print("Python:", sys.executable)
    print("MuJoCo Python:", mujoco.__version__)
    print("MuJoCo native:", mujoco.mj_versionString())
    print("Source:", source_path)
    print("Canonical:", canonical_path)
    print("Joint map:", joint_map_path)

    # --------------------------------------------------------
    # Runtime and input validation
    # --------------------------------------------------------

    if mujoco.__version__ != EXPECTED_MUJOCO_VERSION:
        raise RuntimeError(
            f"Expected MuJoCo {EXPECTED_MUJOCO_VERSION}, "
            f"found {mujoco.__version__}."
        )

    if mujoco.mj_versionString() != EXPECTED_MUJOCO_VERSION:
        raise RuntimeError(
            f"Expected native MuJoCo {EXPECTED_MUJOCO_VERSION}, "
            f"found {mujoco.mj_versionString()}."
        )

    for path in (
        source_path,
        canonical_path,
        joint_map_path,
    ):
        if not path.is_file():
            raise FileNotFoundError(path)

    if source_path == canonical_path:
        raise RuntimeError(
            "Preserved source and canonical paths must differ."
        )

    source_sha_before = sha256_file(source_path)
    canonical_sha_before = sha256_file(canonical_path)

    mapping, hardware_rows = load_hardware_rows(
        joint_map_path
    )

    # Compile the pre-actuator canonical scene.
    pre_model = mujoco.MjModel.from_xml_path(
        str(canonical_path)
    )

    pre_structural_dimensions = structural_dimensions(
        pre_model
    )

    # Either zero actuators or an earlier block generated by this script
    # is acceptable. An unmanaged actuator section is rejected below.
    original_text = canonical_path.read_text(
        encoding="utf-8"
    )

    base_text = remove_previous_generated_block(
        original_text
    )

    actuator_block, actuator_records = (
        create_actuator_block(hardware_rows)
    )

    candidate_text = insert_before_mujoco_close(
        base_text,
        actuator_block,
    )

    # --------------------------------------------------------
    # Compile a temporary candidate before touching the active file.
    # The candidate is placed in the same directory so relative mesh
    # paths resolve exactly as they do for the canonical model.
    # --------------------------------------------------------

    candidate_path = canonical_path.with_name(
        f".{canonical_path.stem}"
        ".section_00_06_11_candidate.xml"
    )

    candidate_path.write_text(
        candidate_text,
        encoding="utf-8",
    )

    try:
        candidate_model = mujoco.MjModel.from_xml_path(
            str(candidate_path)
        )

        compiled_records = validate_compiled_actuators(
            candidate_model,
            actuator_records,
        )

        post_structural_dimensions = (
            structural_dimensions(candidate_model)
        )

        if (
            pre_structural_dimensions
            != post_structural_dimensions
        ):
            raise RuntimeError(
                "Adding actuators changed non-actuator "
                "model dimensions."
            )

        # ----------------------------------------------------
        # Create a permanent backup, then atomically replace
        # the canonical file with the validated candidate.
        # ----------------------------------------------------

        timestamp = datetime.now().strftime(
            "%Y%m%d_%H%M%S"
        )

        backup_path = canonical_path.with_name(
            f"{canonical_path.stem}"
            f"_pre_actuators_{timestamp}"
            f"{canonical_path.suffix}"
        )

        shutil.copy2(canonical_path, backup_path)
        os.replace(candidate_path, canonical_path)

    finally:
        # Remove a leftover candidate after any failure.
        if candidate_path.exists():
            candidate_path.unlink()

    # Compile the installed canonical file independently.
    final_model = mujoco.MjModel.from_xml_path(
        str(canonical_path)
    )

    final_compiled_records = validate_compiled_actuators(
        final_model,
        actuator_records,
    )

    source_sha_after = sha256_file(source_path)
    canonical_sha_after = sha256_file(canonical_path)

    if source_sha_before != source_sha_after:
        raise RuntimeError(
            "The preserved source MJCF checksum changed."
        )

    if canonical_sha_before == canonical_sha_after:
        raise RuntimeError(
            "Canonical checksum did not change after actuator insertion."
        )

    config = {
        "schema_version": 1,
        "status": "passed",
        "section": "00-06.11",
        "mujoco_version": EXPECTED_MUJOCO_VERSION,
        "source_mjcf": str(source_path),
        "canonical_mjcf": str(canonical_path),
        "backup_mjcf": str(backup_path),
        "source_sha256": source_sha_after,
        "canonical_sha256_before": canonical_sha_before,
        "canonical_sha256_after": canonical_sha_after,
        "actuator_count": int(final_model.nu),
        "activation_state_count": int(final_model.na),
        "actuator_model": {
            "type": "motor",
            "gear": PROVISIONAL_GEAR,
            "control_range": [
                PROVISIONAL_CTRL_MIN,
                PROVISIONAL_CTRL_MAX,
            ],
            "force_range": [
                PROVISIONAL_FORCE_MIN,
                PROVISIONAL_FORCE_MAX,
            ],
            "control_interpretation": (
                "direct_joint_torque_with_gear_1"
            ),
            "limit_status": (
                "provisional_interface_validation_only"
            ),
            "standing_or_walking_approved": False,
        },
        "actuators": actuator_records,
    }

    report = {
        "status": "passed",
        "section": "00-06.11",
        "source_checksum_before": source_sha_before,
        "source_checksum_after": source_sha_after,
        "source_unchanged": (
            source_sha_before == source_sha_after
        ),
        "canonical_checksum_before": canonical_sha_before,
        "canonical_checksum_after": canonical_sha_after,
        "canonical_changed": (
            canonical_sha_before != canonical_sha_after
        ),
        "backup_mjcf": str(backup_path),
        "pre_structural_dimensions": (
            pre_structural_dimensions
        ),
        "post_structural_dimensions": (
            structural_dimensions(final_model)
        ),
        "nu": int(final_model.nu),
        "na": int(final_model.na),
        "compiled_actuators": final_compiled_records,
        "checks": {
            "source_unchanged": (
                source_sha_before == source_sha_after
            ),
            "canonical_changed": (
                canonical_sha_before != canonical_sha_after
            ),
            "actuator_count_23": (
                final_model.nu == 23
            ),
            "activation_state_count_zero": (
                final_model.na == 0
            ),
            "structural_dimensions_unchanged": (
                pre_structural_dimensions
                == structural_dimensions(final_model)
            ),
            "all_actuators_validated": (
                len(final_compiled_records) == 23
            ),
        },
    }

    if not all(report["checks"].values()):
        raise RuntimeError(
            f"Final actuator checks failed: {report['checks']}"
        )

    config_path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    report_path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    config_path.write_text(
        json.dumps(config, indent=2),
        encoding="utf-8",
    )

    report_path.write_text(
        json.dumps(report, indent=2),
        encoding="utf-8",
    )

    print("\nActuator summary:")
    print("  nu:", final_model.nu)
    print("  na:", final_model.na)
    print("  Provisional torque range: [-1, 1] N*m")
    print("  Backup:", backup_path)

    print("\nCompiled actuator order:")

    for record in final_compiled_records:
        print(
            f"  {record['actuator_id']:2d}: "
            f"{record['actuator_name']} -> "
            f"{record['target_joint_name']}"
        )

    print("\nChecks:")

    for name, passed in report["checks"].items():
        print(
            f"  {name:38s}: "
            f"{'PASS' if passed else 'FAIL'}"
        )

    print("\nConfiguration:", config_path)
    print("Report:", report_path)
    print("\nRESULT: Native actuator generation PASSED.")

    return report


def main() -> int:
    """Parse arguments and create a failure report on errors."""

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--source",
        required=True,
        type=Path,
    )

    parser.add_argument(
        "--canonical",
        required=True,
        type=Path,
    )

    parser.add_argument(
        "--joint-map",
        required=True,
        type=Path,
    )

    parser.add_argument(
        "--config",
        required=True,
        type=Path,
    )

    parser.add_argument(
        "--report",
        required=True,
        type=Path,
    )

    args = parser.parse_args()
    report_path = args.report.expanduser().resolve()

    try:
        execute(args)
        return 0

    except Exception as exc:
        failure_report = {
            "status": "failed",
            "section": "00-06.11",
            "error_type": type(exc).__name__,
            "error": str(exc),
        }

        report_path.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        report_path.write_text(
            json.dumps(failure_report, indent=2),
            encoding="utf-8",
        )

        print("\nFAILED:", type(exc).__name__)
        print(str(exc))
        print("Failure report:", report_path)

        return 1


if __name__ == "__main__":
    raise SystemExit(main())
