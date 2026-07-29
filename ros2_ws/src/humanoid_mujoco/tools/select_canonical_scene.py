#!/usr/bin/env python3

"""Initialize and validate the canonical ASIMO integration scene.

Inputs
------
--source:
    Original preserved ASIMO MJCF. This file is never modified.

--canonical:
    Working MJCF used by later integration sections.

--manifest:
    JSON file recording the canonical-scene decision.

--report:
    Detailed JSON validation report for this execution.

Behavior
--------
1. Verify MuJoCo Python and native versions.
2. Compile the original source scene.
3. Back up an existing canonical scene without deleting it.
4. Copy the original source to the canonical path.
5. Compile the canonical scene.
6. Confirm the required floor and floating base.
7. Confirm that source and canonical compiled dimensions match.
8. Confirm that the original source checksum did not change.
9. Write the manifest and validation report.

This script deliberately initializes the integration scene as an exact copy.
Future sections may modify only the canonical integration file.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

import mujoco


EXPECTED_MUJOCO_VERSION = "3.4.0"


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
    """Return a compiled MuJoCo object name or an empty string."""

    if object_id < 0:
        return ""

    value = mujoco.mj_id2name(model, object_type, object_id)

    return value or ""


def compiled_dimensions(model: mujoco.MjModel) -> dict[str, int]:
    """Return the dimensions important to integration compatibility."""

    return {
        "nq": int(model.nq),
        "nv": int(model.nv),
        "nu": int(model.nu),
        "na": int(model.na),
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


def inspect_scene(model: mujoco.MjModel) -> dict[str, Any]:
    """Inspect capabilities required by the humanoid integration scene."""

    # Find the ground plane by its required stable name.
    floor_id = mujoco.mj_name2id(
        model,
        mujoco.mjtObj.mjOBJ_GEOM,
        "floor",
    )

    # Find the floating-base joint by its required stable name.
    floating_base_id = mujoco.mj_name2id(
        model,
        mujoco.mjtObj.mjOBJ_JOINT,
        "floating_base",
    )

    floor_is_plane = False

    if floor_id >= 0:
        floor_is_plane = (
            int(model.geom_type[floor_id])
            == int(mujoco.mjtGeom.mjGEOM_PLANE)
        )

    floating_base_is_free = False

    if floating_base_id >= 0:
        floating_base_is_free = (
            int(model.jnt_type[floating_base_id])
            == int(mujoco.mjtJoint.mjJNT_FREE)
        )

    return {
        "floor": {
            "id": int(floor_id),
            "exists": floor_id >= 0,
            "is_plane": floor_is_plane,
        },
        "floating_base": {
            "id": int(floating_base_id),
            "exists": floating_base_id >= 0,
            "is_free_joint": floating_base_is_free,
        },
        "light_count": int(model.nlight),
        "camera_count": int(model.ncam),
        "sensor_count": int(model.nsensor),
        "actuator_count": int(model.nu),
        "site_count": int(model.nsite),
        "body_names": [
            object_name(
                model,
                mujoco.mjtObj.mjOBJ_BODY,
                body_id,
            )
            for body_id in range(model.nbody)
        ],
    }


def main() -> int:
    """Run canonical-scene initialization and validation."""

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--source",
        required=True,
        type=Path,
        help="Preserved original ASIMO MJCF.",
    )

    parser.add_argument(
        "--canonical",
        required=True,
        type=Path,
        help="Canonical working MJCF to initialize.",
    )

    parser.add_argument(
        "--manifest",
        required=True,
        type=Path,
        help="Persistent canonical-scene JSON manifest.",
    )

    parser.add_argument(
        "--report",
        required=True,
        type=Path,
        help="Per-run validation JSON report.",
    )

    args = parser.parse_args()

    source_path = args.source.expanduser().resolve()
    canonical_path = args.canonical.expanduser().resolve()
    manifest_path = args.manifest.expanduser().resolve()
    report_path = args.report.expanduser().resolve()

    print("=" * 72)
    print("Layer 00 — Component 00-06.08")
    print("Canonical Integration Scene Initialization")
    print("=" * 72)

    print("Python:", sys.executable)
    print("MuJoCo Python:", mujoco.__version__)
    print("MuJoCo native:", mujoco.mj_versionString())
    print("Source:", source_path)
    print("Canonical:", canonical_path)

    # Reject an unexpected MuJoCo runtime before touching any project file.
    if mujoco.__version__ != EXPECTED_MUJOCO_VERSION:
        raise RuntimeError(
            f"Expected MuJoCo {EXPECTED_MUJOCO_VERSION}, "
            f"found Python package {mujoco.__version__}"
        )

    if mujoco.mj_versionString() != EXPECTED_MUJOCO_VERSION:
        raise RuntimeError(
            f"Expected native MuJoCo {EXPECTED_MUJOCO_VERSION}, "
            f"found {mujoco.mj_versionString()}"
        )

    if not source_path.is_file():
        raise FileNotFoundError(f"Source MJCF not found: {source_path}")

    if source_path == canonical_path:
        raise RuntimeError(
            "Source and canonical paths must not be the same."
        )

    # Record the source checksum before any file operation.
    source_sha_before = sha256_file(source_path)

    # Compile the preserved source before selecting it as the baseline.
    source_model = mujoco.MjModel.from_xml_path(str(source_path))
    source_dimensions = compiled_dimensions(source_model)
    source_capabilities = inspect_scene(source_model)

    # The source must provide the basic scene needed for locomotion work.
    if not source_capabilities["floor"]["exists"]:
        raise RuntimeError("Source scene has no geom named 'floor'.")

    if not source_capabilities["floor"]["is_plane"]:
        raise RuntimeError("The 'floor' geom is not a plane.")

    if not source_capabilities["floating_base"]["exists"]:
        raise RuntimeError(
            "Source scene has no joint named 'floating_base'."
        )

    if not source_capabilities["floating_base"]["is_free_joint"]:
        raise RuntimeError(
            "The 'floating_base' joint is not a MuJoCo free joint."
        )

    # Preserve an older canonical scene before initializing a fresh copy.
    backup_path: Path | None = None

    if canonical_path.exists():
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_path = canonical_path.with_name(
            f"{canonical_path.stem}_backup_{timestamp}"
            f"{canonical_path.suffix}"
        )

        shutil.copy2(canonical_path, backup_path)

        print("Existing canonical scene backed up:")
        print(backup_path)

    canonical_path.parent.mkdir(parents=True, exist_ok=True)

    # Create a byte-for-byte canonical baseline from the preserved source.
    shutil.copy2(source_path, canonical_path)

    source_sha_after_copy = sha256_file(source_path)
    canonical_sha = sha256_file(canonical_path)

    # Ensure the original source was not modified by the initialization.
    if source_sha_before != source_sha_after_copy:
        raise RuntimeError(
            "The original source checksum changed during initialization."
        )

    # Initial canonical scene must be identical to the preserved source.
    if canonical_sha != source_sha_before:
        raise RuntimeError(
            "Canonical copy is not identical to the source model."
        )

    # Compile the new canonical model independently.
    canonical_model = mujoco.MjModel.from_xml_path(
        str(canonical_path)
    )

    canonical_dimensions = compiled_dimensions(canonical_model)
    canonical_capabilities = inspect_scene(canonical_model)

    # A byte-identical canonical copy must compile to the same dimensions.
    if source_dimensions != canonical_dimensions:
        raise RuntimeError(
            "Canonical compiled dimensions differ from the source."
        )

    required_capabilities_pass = all(
        (
            canonical_capabilities["floor"]["exists"],
            canonical_capabilities["floor"]["is_plane"],
            canonical_capabilities["floating_base"]["exists"],
            canonical_capabilities["floating_base"][
                "is_free_joint"
            ],
        )
    )

    if not required_capabilities_pass:
        raise RuntimeError(
            "Canonical scene failed required capability checks."
        )

    # Zero actuators are allowed now. They are generated in Section 00-06.11.
    actuator_policy = (
        "allowed_before_section_00_06_11"
        if canonical_model.nu == 0
        else "existing_actuators_detected"
    )

    result = {
        "status": "passed",
        "section": "00-06.08",
        "mujoco_python_version": mujoco.__version__,
        "mujoco_native_version": mujoco.mj_versionString(),
        "source_scene": str(source_path),
        "canonical_scene": str(canonical_path),
        "backup_scene": str(backup_path) if backup_path else None,
        "source_sha256_before": source_sha_before,
        "source_sha256_after": source_sha_after_copy,
        "canonical_sha256": canonical_sha,
        "initially_identical": canonical_sha == source_sha_before,
        "source_unchanged": (
            source_sha_before == source_sha_after_copy
        ),
        "source_dimensions": source_dimensions,
        "canonical_dimensions": canonical_dimensions,
        "source_capabilities": source_capabilities,
        "canonical_capabilities": canonical_capabilities,
        "required_capabilities_pass": required_capabilities_pass,
        "actuator_policy": actuator_policy,
        "file_policy": {
            "source_scene": "read_only_preserved_source",
            "canonical_scene": "future_integration_edits_allowed",
        },
    }

    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.parent.mkdir(parents=True, exist_ok=True)

    manifest_path.write_text(
        json.dumps(result, indent=2),
        encoding="utf-8",
    )

    report_path.write_text(
        json.dumps(result, indent=2),
        encoding="utf-8",
    )

    print("\nCompiled dimensions:")

    for name, value in canonical_dimensions.items():
        print(f"  {name:14s}: {value}")

    print("\nScene capabilities:")
    print(
        "  Floor exists:",
        canonical_capabilities["floor"]["exists"],
    )
    print(
        "  Floor is plane:",
        canonical_capabilities["floor"]["is_plane"],
    )
    print(
        "  Floating base exists:",
        canonical_capabilities["floating_base"]["exists"],
    )
    print(
        "  Floating base is free joint:",
        canonical_capabilities["floating_base"][
            "is_free_joint"
        ],
    )
    print(
        "  Lights:",
        canonical_capabilities["light_count"],
    )
    print(
        "  Cameras:",
        canonical_capabilities["camera_count"],
    )
    print(
        "  Sensors:",
        canonical_capabilities["sensor_count"],
    )
    print(
        "  Actuators:",
        canonical_capabilities["actuator_count"],
    )

    print("\nOriginal source unchanged:", result["source_unchanged"])
    print("Canonical initially identical:", result["initially_identical"])
    print("Manifest:", manifest_path)
    print("Report:", report_path)

    print("\nRESULT: Canonical integration scene initialized.")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
