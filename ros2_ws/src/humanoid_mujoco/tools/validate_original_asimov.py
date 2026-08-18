#!/usr/bin/env python3

"""Compile the preserved original ASIMO MJCF without modifying it."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
import traceback
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

import mujoco
import numpy as np


EXPECTED_MUJOCO_VERSION = "3.4.0"


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()

    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)

    return digest.hexdigest()


def element_file_references(
    root: ET.Element,
    tag: str,
) -> list[str]:
    references: list[str] = []

    for element in root.iter(tag):
        file_value = element.get("file")

        if file_value:
            references.append(file_value)

    return references


def resolve_asset_candidate(
    xml_path: Path,
    file_reference: str,
    compiler_directory: str | None,
) -> Path:
    """Approximate MuJoCo path resolution for preflight reporting.

    MuJoCo compilation remains the authoritative path-resolution test.
    """

    reference = Path(file_reference)

    if reference.is_absolute():
        return reference.resolve()

    if compiler_directory:
        compiler_path = Path(compiler_directory)

        if compiler_path.is_absolute():
            return (compiler_path / reference).resolve()

        return (
            xml_path.parent
            / compiler_path
            / reference
        ).resolve()

    return (xml_path.parent / reference).resolve()


def finite_array(value: np.ndarray) -> bool:
    return bool(np.all(np.isfinite(value)))


def main() -> int:
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--mjcf",
        required=True,
        type=Path,
        help="Absolute or relative path to the preserved MJCF file.",
    )

    parser.add_argument(
        "--report",
        required=True,
        type=Path,
        help="Output JSON report path.",
    )

    args = parser.parse_args()

    mjcf_path = args.mjcf.expanduser().resolve()
    report_path = args.report.expanduser().resolve()

    report: dict[str, Any] = {
        "mjcf_path": str(mjcf_path),
        "expected_mujoco_version": EXPECTED_MUJOCO_VERSION,
        "python_executable": sys.executable,
        "status": "started",
    }

    print("=" * 72)
    print("Layer 00 — Component 00-06.06")
    print("Original ASIMO MJCF Compilation Test")
    print("=" * 72)

    print("Python executable:", sys.executable)
    print("MJCF:", mjcf_path)
    print("Report:", report_path)

    if not mjcf_path.is_file():
        report["status"] = "failed"
        report["failure_stage"] = "source_file_check"
        report["error"] = f"MJCF file does not exist: {mjcf_path}"

        report_path.parent.mkdir(parents=True, exist_ok=True)
        report_path.write_text(
            json.dumps(report, indent=2),
            encoding="utf-8",
        )

        print("FAILED:", report["error"])
        return 2

    xml_hash_before = sha256_file(mjcf_path)

    report["xml_sha256_before"] = xml_hash_before

    print("XML SHA-256 before:", xml_hash_before)

    try:
        tree = ET.parse(mjcf_path)
        root = tree.getroot()
    except Exception as exc:
        report["status"] = "failed"
        report["failure_stage"] = "python_xml_parse"
        report["error_type"] = type(exc).__name__
        report["error"] = str(exc)

        report_path.parent.mkdir(parents=True, exist_ok=True)
        report_path.write_text(
            json.dumps(report, indent=2),
            encoding="utf-8",
        )

        print("FAILED: XML is not well-formed.")
        print(type(exc).__name__ + ":", exc)
        return 3

    report["xml_root_tag"] = root.tag
    report["xml_model_name"] = root.get("model")

    print("XML root tag:", root.tag)
    print("XML model name:", root.get("model"))

    compiler = root.find("compiler")
    compiler_attributes: dict[str, str] = {}

    if compiler is not None:
        compiler_attributes = dict(compiler.attrib)

    report["compiler_attributes"] = compiler_attributes

    print("Compiler attributes:", compiler_attributes)

    meshdir = compiler_attributes.get("meshdir")
    assetdir = compiler_attributes.get("assetdir")
    texturedir = compiler_attributes.get("texturedir")

    effective_meshdir = meshdir or assetdir
    effective_texturedir = texturedir or assetdir

    mesh_references = element_file_references(root, "mesh")
    texture_references = element_file_references(root, "texture")
    include_references = element_file_references(root, "include")

    report["mesh_reference_count"] = len(mesh_references)
    report["texture_reference_count"] = len(texture_references)
    report["include_reference_count"] = len(include_references)

    report["mesh_references"] = mesh_references
    report["texture_references"] = texture_references
    report["include_references"] = include_references

    print("Mesh references:", len(mesh_references))
    print("Texture references:", len(texture_references))
    print("Include references:", len(include_references))

    mesh_candidates: list[dict[str, Any]] = []

    for reference in mesh_references:
        candidate = resolve_asset_candidate(
            mjcf_path,
            reference,
            effective_meshdir,
        )

        mesh_candidates.append(
            {
                "reference": reference,
                "candidate": str(candidate),
                "exists": candidate.is_file(),
            }
        )

    texture_candidates: list[dict[str, Any]] = []

    for reference in texture_references:
        candidate = resolve_asset_candidate(
            mjcf_path,
            reference,
            effective_texturedir,
        )

        texture_candidates.append(
            {
                "reference": reference,
                "candidate": str(candidate),
                "exists": candidate.is_file(),
            }
        )

    include_candidates: list[dict[str, Any]] = []

    for reference in include_references:
        candidate = (mjcf_path.parent / reference).resolve()

        include_candidates.append(
            {
                "reference": reference,
                "candidate": str(candidate),
                "exists": candidate.is_file(),
            }
        )

    report["mesh_candidates"] = mesh_candidates
    report["texture_candidates"] = texture_candidates
    report["include_candidates"] = include_candidates

    missing_mesh_candidates = [
        item for item in mesh_candidates if not item["exists"]
    ]

    missing_texture_candidates = [
        item for item in texture_candidates if not item["exists"]
    ]

    missing_include_candidates = [
        item for item in include_candidates if not item["exists"]
    ]

    print(
        "Missing preflight mesh candidates:",
        len(missing_mesh_candidates),
    )
    print(
        "Missing preflight texture candidates:",
        len(missing_texture_candidates),
    )
    print(
        "Missing preflight include candidates:",
        len(missing_include_candidates),
    )

    if missing_mesh_candidates:
        print("\nPreflight mesh candidates not found:")

        for item in missing_mesh_candidates:
            print(
                "  ",
                item["reference"],
                "->",
                item["candidate"],
            )

    print("\nMuJoCo Python version:", mujoco.__version__)
    print("MuJoCo native version:", mujoco.mj_versionString())

    report["mujoco_python_version"] = mujoco.__version__
    report["mujoco_native_version"] = mujoco.mj_versionString()

    if mujoco.__version__ != EXPECTED_MUJOCO_VERSION:
        raise RuntimeError(
            "Python MuJoCo version mismatch: "
            f"{mujoco.__version__} != {EXPECTED_MUJOCO_VERSION}"
        )

    if mujoco.mj_versionString() != EXPECTED_MUJOCO_VERSION:
        raise RuntimeError(
            "Native MuJoCo version mismatch: "
            f"{mujoco.mj_versionString()} "
            f"!= {EXPECTED_MUJOCO_VERSION}"
        )

    print("\nCompiling original MJCF...")

    try:
        model = mujoco.MjModel.from_xml_path(str(mjcf_path))
    except Exception as exc:
        report["status"] = "failed"
        report["failure_stage"] = "mujoco_model_compile"
        report["error_type"] = type(exc).__name__
        report["error"] = str(exc)
        report["traceback"] = traceback.format_exc()

        xml_hash_after = sha256_file(mjcf_path)
        report["xml_sha256_after"] = xml_hash_after
        report["xml_unchanged"] = (
            xml_hash_before == xml_hash_after
        )

        report_path.parent.mkdir(parents=True, exist_ok=True)
        report_path.write_text(
            json.dumps(report, indent=2),
            encoding="utf-8",
        )

        print("\nFAILED: MuJoCo could not compile the model.")
        print(type(exc).__name__ + ":", exc)
        print("XML unchanged:", report["xml_unchanged"])

        return 4

    print("RESULT: MuJoCo model compilation succeeded.")

    data = mujoco.MjData(model)
    mujoco.mj_forward(model, data)

    dimensions = {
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
        "nkey": int(model.nkey),
        "ntendon": int(model.ntendon),
        "neq": int(model.neq),
    }

    report["compiled_dimensions"] = dimensions
    report["model_timestep"] = float(model.opt.timestep)
    report["initial_time"] = float(data.time)

    print("\nCompiled model dimensions:")

    for name, value in dimensions.items():
        print(f"  {name:10s}: {value}")

    print("  timestep  :", model.opt.timestep)
    print("  data.time :", data.time)

    state_checks = {
        "qpos0_finite": finite_array(model.qpos0),
        "qpos_finite": finite_array(data.qpos),
        "qvel_finite": finite_array(data.qvel),
        "qacc_finite": finite_array(data.qacc),
        "xpos_finite": finite_array(data.xpos),
        "xquat_finite": finite_array(data.xquat),
    }

    report["state_checks"] = state_checks

    print("\nInitial-state checks:")

    for name, passed in state_checks.items():
        print(f"  {name:18s}: {passed}")

    if not all(state_checks.values()):
        raise RuntimeError(
            "One or more initial model-state arrays contain "
            "NaN or infinity."
        )

    if not math.isfinite(float(model.opt.timestep)):
        raise RuntimeError("Model timestep is not finite.")

    if float(model.opt.timestep) <= 0.0:
        raise RuntimeError("Model timestep is not positive.")

    xml_hash_after = sha256_file(mjcf_path)

    report["xml_sha256_after"] = xml_hash_after
    report["xml_unchanged"] = (
        xml_hash_before == xml_hash_after
    )

    print("\nXML SHA-256 after:", xml_hash_after)
    print("Original XML unchanged:", report["xml_unchanged"])

    if not report["xml_unchanged"]:
        raise RuntimeError(
            "The original MJCF checksum changed during validation."
        )

    report["status"] = "passed"

    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(
        json.dumps(report, indent=2),
        encoding="utf-8",
    )

    print("\nRESULT: Original ASIMO MJCF load validation passed.")
    print("Report written to:", report_path)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
