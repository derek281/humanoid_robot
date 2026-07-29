#!/usr/bin/env python3

"""
Manage the reversible Section 05-06.19 foot-support alignment.

Purpose
-------
At the ASIMOV v1 nominal pose:

- toe collision capsules have a lowest world-z value of -1.079728 mm;
- foot collision capsules have a lowest world-z value of +1.652672 mm;
- only the toe capsules contact the floor;
- the robot COM projection is outside that toe-only footprint.

The source audit showed that every foot collision capsule uses an explicit
`fromto` representation and that the required parent-body translation is
purely local z:

    -2.732400 mm

This tool shifts both z coordinates of the 10 existing foot collision
capsules from:

    -0.0220000 m

to:

    -0.0247324 m

No toe collision geom is changed.

Modes
-----
--status
    Report whether the source is original, aligned, or mixed.

--apply
    Back up the exact original source, apply the alignment atomically,
    compile the model, and verify that all foot and toe support capsules
    share the same lowest world-z plane.

--remove
    Restore the exact pre-alignment source from the fixed backup and verify
    that the original foot-capsule z values have returned.

Safety
------
- The model must not be running while this tool is used.
- The original source is retained in a fixed backup.
- An unsuccessful compile or verification restores the original source.
- No ROS topic is published.
- No controller is activated.
- No F/T data is used.
"""

from __future__ import annotations

import argparse
import hashlib
import math
from pathlib import Path
import re
import shutil

import mujoco
import numpy as np


MODEL_PATH = Path(
    "/home/member1/robot_project/humanoid_robot/ros2_ws/src/"
    "humanoid_mujoco/models/asimo/xmls/asimov_integration.xml"
)

BACKUP_PATH = MODEL_PATH.with_name(
    MODEL_PATH.name
    + ".section_05_06_19_before_foot_support_alignment"
)

TEMPORARY_PATH = MODEL_PATH.with_name(
    MODEL_PATH.name
    + ".section_05_06_19_alignment_tmp"
)

ORIGINAL_FOOT_Z_M = -0.0220000
ALIGNED_FOOT_Z_M = -0.0247324

VALUE_TOLERANCE = 1.0e-9
SUPPORT_PLANE_TOLERANCE = 1.0e-8

FOOT_GEOM_NAMES = (
    "left_foot1_collision",
    "left_foot2_collision",
    "left_foot3_collision",
    "left_foot4_collision",
    "left_foot6_collision",
    "right_foot1_collision",
    "right_foot2_collision",
    "right_foot3_collision",
    "right_foot4_collision",
    "right_foot5_collision",
)

TOE_GEOM_NAMES = (
    "left_toe1_collision",
    "left_toe2_collision",
    "left_toe3_collision",
    "left_toe4_collision",
    "left_toe5_collision",
    "right_toe1_collision",
    "right_toe2_collision",
    "right_toe3_collision",
    "right_toe4_collision",
    "right_toe5_collision",
)


def sha256_file(
    path: Path,
) -> str:
    """Return one file's SHA-256 hash."""

    digest = hashlib.sha256()

    with path.open(
        "rb"
    ) as file_handle:
        while True:
            block = file_handle.read(
                1024 * 1024
            )

            if not block:
                break

            digest.update(
                block
            )

    return digest.hexdigest()


def find_unique_geom_tag(
    source_text: str,
    geom_name: str,
) -> tuple[int, int, str]:
    """Find exactly one named geom start tag while preserving source text."""

    pattern = re.compile(
        r"<geom\b"
        r"[^>]*"
        r"\bname\s*=\s*"
        r"[\"']"
        + re.escape(
            geom_name
        )
        + r"[\"']"
        r"[^>]*>",
        re.DOTALL,
    )

    matches = list(
        pattern.finditer(
            source_text
        )
    )

    if len(matches) != 1:
        raise RuntimeError(
            f"Expected exactly one geom tag for {geom_name}; "
            f"found {len(matches)}"
        )

    match = matches[0]

    return (
        int(
            match.start()
        ),
        int(
            match.end()
        ),
        str(
            match.group(0)
        ),
    )


def read_fromto_tokens(
    geom_tag: str,
    geom_name: str,
) -> tuple[
    re.Match[str],
    list[str],
]:
    """Read and validate one six-value fromto attribute."""

    pattern = re.compile(
        r"\bfromto\s*=\s*"
        r"([\"'])"
        r"([^\"']+)"
        r"\1"
    )

    matches = list(
        pattern.finditer(
            geom_tag
        )
    )

    if len(matches) != 1:
        raise RuntimeError(
            f"Expected one fromto attribute for {geom_name}; "
            f"found {len(matches)}"
        )

    match = matches[0]

    tokens = (
        match.group(2)
        .split()
    )

    if len(tokens) != 6:
        raise RuntimeError(
            f"Expected six fromto values for {geom_name}; "
            f"found {len(tokens)}"
        )

    for token in tokens:
        value = float(
            token
        )

        if not math.isfinite(
            value
        ):
            raise RuntimeError(
                f"Non-finite fromto value for {geom_name}"
            )

    return (
        match,
        tokens,
    )


def foot_z_values(
    source_text: str,
) -> dict[
    str,
    tuple[
        float,
        float,
    ],
]:
    """Return the two endpoint-z values for every managed foot geom."""

    values = {}

    for geom_name in FOOT_GEOM_NAMES:
        _, _, geom_tag = find_unique_geom_tag(
            source_text,
            geom_name,
        )

        _, tokens = read_fromto_tokens(
            geom_tag,
            geom_name,
        )

        values[
            geom_name
        ] = (
            float(
                tokens[2]
            ),
            float(
                tokens[5]
            ),
        )

    return values


def source_state(
    source_text: str,
) -> str:
    """Classify the managed source as original, aligned, or mixed."""

    values = foot_z_values(
        source_text
    )

    original = all(
        math.isclose(
            first_z,
            ORIGINAL_FOOT_Z_M,
            abs_tol=VALUE_TOLERANCE,
        )
        and math.isclose(
            second_z,
            ORIGINAL_FOOT_Z_M,
            abs_tol=VALUE_TOLERANCE,
        )
        for first_z, second_z
        in values.values()
    )

    aligned = all(
        math.isclose(
            first_z,
            ALIGNED_FOOT_Z_M,
            abs_tol=VALUE_TOLERANCE,
        )
        and math.isclose(
            second_z,
            ALIGNED_FOOT_Z_M,
            abs_tol=VALUE_TOLERANCE,
        )
        for first_z, second_z
        in values.values()
    )

    if original:
        return "original"

    if aligned:
        return "aligned"

    return "mixed"


def replace_one_geom_z(
    source_text: str,
    geom_name: str,
    expected_z: float,
    replacement_z_text: str,
) -> str:
    """Replace only the two z tokens in one named geom's fromto."""

    start, end, geom_tag = find_unique_geom_tag(
        source_text,
        geom_name,
    )

    fromto_match, tokens = read_fromto_tokens(
        geom_tag,
        geom_name,
    )

    first_z = float(
        tokens[2]
    )

    second_z = float(
        tokens[5]
    )

    if not (
        math.isclose(
            first_z,
            expected_z,
            abs_tol=VALUE_TOLERANCE,
        )
        and math.isclose(
            second_z,
            expected_z,
            abs_tol=VALUE_TOLERANCE,
        )
    ):
        raise RuntimeError(
            f"Unexpected source z values for {geom_name}: "
            f"{first_z}, {second_z}; expected {expected_z}"
        )

    # Preserve all original x/y token formatting and modify only z.
    tokens[2] = replacement_z_text
    tokens[5] = replacement_z_text

    quote = fromto_match.group(
        1
    )

    new_fromto_attribute = (
        "fromto="
        + quote
        + " ".join(
            tokens
        )
        + quote
    )

    new_geom_tag = (
        geom_tag[
            :fromto_match.start()
        ]
        + new_fromto_attribute
        + geom_tag[
            fromto_match.end():
        ]
    )

    return (
        source_text[
            :start
        ]
        + new_geom_tag
        + source_text[
            end:
        ]
    )


def write_atomic(
    destination: Path,
    text: str,
) -> None:
    """Write one source file atomically in its original directory."""

    TEMPORARY_PATH.write_text(
        text,
        encoding="utf-8",
    )

    TEMPORARY_PATH.replace(
        destination
    )


def compile_model() -> mujoco.MjModel:
    """Compile and structurally validate the canonical model."""

    model = mujoco.MjModel.from_xml_path(
        str(
            MODEL_PATH
        )
    )

    valid = bool(
        int(model.nq) == 34
        and int(model.nv) == 33
        and int(model.nu) == 23
        and int(model.neq) == 0
    )

    if not valid:
        raise RuntimeError(
            "Compiled model dimensions are incorrect: "
            f"nq={model.nq}, nv={model.nv}, "
            f"nu={model.nu}, neq={model.neq}"
        )

    return model


def exact_capsule_lowest_world_z(
    model: mujoco.MjModel,
    data: mujoco.MjData,
    geom_name: str,
) -> float:
    """Calculate the exact lowest world-z point of one capsule geom."""

    geom_id = mujoco.mj_name2id(
        model,
        mujoco.mjtObj.mjOBJ_GEOM,
        geom_name,
    )

    if geom_id < 0:
        raise RuntimeError(
            f"Compiled geom is missing: {geom_name}"
        )

    geom_type = int(
        model.geom_type[
            geom_id
        ]
    )

    if geom_type != int(
        mujoco.mjtGeom.mjGEOM_CAPSULE
    ):
        raise RuntimeError(
            f"Managed geom is not a capsule: {geom_name}"
        )

    center = np.asarray(
        data.geom_xpos[
            geom_id
        ],
        dtype=float,
    )

    rotation = np.asarray(
        data.geom_xmat[
            geom_id
        ],
        dtype=float,
    ).reshape(
        3,
        3,
    )

    radius = float(
        model.geom_size[
            geom_id,
            0,
        ]
    )

    half_length = float(
        model.geom_size[
            geom_id,
            1,
        ]
    )

    capsule_axis = rotation[
        :,
        2
    ]

    return float(
        center[2]
        - abs(
            float(
                capsule_axis[2]
            )
        )
        * half_length
        - radius
    )


def verify_support_alignment(
    expected_source_state: str,
) -> None:
    """Compile and verify source state and support-plane consistency."""

    source_text = MODEL_PATH.read_text(
        encoding="utf-8"
    )

    actual_source_state = source_state(
        source_text
    )

    if actual_source_state != expected_source_state:
        raise RuntimeError(
            "Source state verification failed: "
            f"expected {expected_source_state}, "
            f"found {actual_source_state}"
        )

    model = compile_model()

    data = mujoco.MjData(
        model
    )

    mujoco.mj_resetData(
        model,
        data,
    )

    data.qpos[:] = model.qpos0
    data.qvel[:] = 0.0
    data.ctrl[:] = 0.0

    mujoco.mj_forward(
        model,
        data,
    )

    toe_lowest_values = [
        exact_capsule_lowest_world_z(
            model,
            data,
            geom_name,
        )
        for geom_name in TOE_GEOM_NAMES
    ]

    foot_lowest_values = [
        exact_capsule_lowest_world_z(
            model,
            data,
            geom_name,
        )
        for geom_name in FOOT_GEOM_NAMES
    ]

    toe_minimum = min(
        toe_lowest_values
    )

    toe_maximum = max(
        toe_lowest_values
    )

    foot_minimum = min(
        foot_lowest_values
    )

    foot_maximum = max(
        foot_lowest_values
    )

    print(
        f"Toe support-plane range:  "
        f"[{toe_minimum:+.9f}, "
        f"{toe_maximum:+.9f}] m"
    )

    print(
        f"Foot support-plane range: "
        f"[{foot_minimum:+.9f}, "
        f"{foot_maximum:+.9f}] m"
    )

    if (
        toe_maximum
        - toe_minimum
        > SUPPORT_PLANE_TOLERANCE
    ):
        raise RuntimeError(
            "Toe support capsules are not coplanar"
        )

    if (
        foot_maximum
        - foot_minimum
        > SUPPORT_PLANE_TOLERANCE
    ):
        raise RuntimeError(
            "Foot support capsules are not coplanar"
        )

    if expected_source_state == "aligned":
        maximum_plane_difference = max(
            abs(
                foot_value
                - toe_value
            )
            for foot_value
            in foot_lowest_values
            for toe_value
            in toe_lowest_values
        )

        print(
            "Maximum foot/toe support-plane difference: "
            f"{maximum_plane_difference:.12f} m"
        )

        if (
            maximum_plane_difference
            > SUPPORT_PLANE_TOLERANCE
        ):
            raise RuntimeError(
                "Foot capsules are not aligned with the toe plane"
            )


def apply_alignment() -> None:
    """Back up, apply, compile, and verify the foot alignment."""

    source_text = MODEL_PATH.read_text(
        encoding="utf-8"
    )

    state = source_state(
        source_text
    )

    if state == "aligned":
        print(
            "PASS: Foot-support alignment is already applied"
        )

        verify_support_alignment(
            "aligned"
        )

        return

    if state != "original":
        raise RuntimeError(
            "Source is mixed or manually modified; "
            "automatic alignment is not safe"
        )

    if BACKUP_PATH.exists():
        raise RuntimeError(
            "A fixed alignment backup already exists while "
            "the source is original. Inspect before continuing: "
            f"{BACKUP_PATH}"
        )

    shutil.copy2(
        MODEL_PATH,
        BACKUP_PATH,
    )

    original_hash = sha256_file(
        BACKUP_PATH
    )

    print(
        f"PASS: Exact pre-alignment backup created: "
        f"{BACKUP_PATH}"
    )

    print(
        f"Pre-alignment SHA-256: {original_hash}"
    )

    modified_text = source_text

    for geom_name in FOOT_GEOM_NAMES:
        modified_text = replace_one_geom_z(
            modified_text,
            geom_name,
            ORIGINAL_FOOT_Z_M,
            "-0.0247324",
        )

    try:
        write_atomic(
            MODEL_PATH,
            modified_text,
        )

        verify_support_alignment(
            "aligned"
        )

    except Exception:
        shutil.copy2(
            BACKUP_PATH,
            MODEL_PATH,
        )

        if TEMPORARY_PATH.exists():
            TEMPORARY_PATH.unlink()

        print(
            "STOP: Alignment failed; exact original model restored"
        )

        raise

    print(
        "PASS: Ten existing foot collision capsules were "
        "aligned with the toe support plane"
    )

    print(
        "PASS: Floating-base model remains unconstrained with neq=0"
    )

    print(
        f"Aligned model SHA-256: {sha256_file(MODEL_PATH)}"
    )


def remove_alignment() -> None:
    """Restore the exact source retained before alignment."""

    if not BACKUP_PATH.is_file():
        raise RuntimeError(
            f"Alignment backup is missing: {BACKUP_PATH}"
        )

    backup_hash = sha256_file(
        BACKUP_PATH
    )

    current_state = source_state(
        MODEL_PATH.read_text(
            encoding="utf-8"
        )
    )

    print(
        f"Current alignment state: {current_state}"
    )

    shutil.copy2(
        BACKUP_PATH,
        MODEL_PATH,
    )

    try:
        verify_support_alignment(
            "original"
        )

    except Exception:
        print(
            "STOP: Restored source did not pass verification; "
            "the fixed backup has been retained"
        )

        raise

    restored_hash = sha256_file(
        MODEL_PATH
    )

    if restored_hash != backup_hash:
        raise RuntimeError(
            "Restored source hash does not match the fixed backup"
        )

    BACKUP_PATH.unlink()

    if TEMPORARY_PATH.exists():
        TEMPORARY_PATH.unlink()

    print(
        "PASS: Exact pre-alignment model restored"
    )

    print(
        f"Restored SHA-256: {restored_hash}"
    )


def report_status() -> None:
    """Report current source and backup status."""

    source_text = MODEL_PATH.read_text(
        encoding="utf-8"
    )

    state = source_state(
        source_text
    )

    print(
        f"Foot-support alignment state: {state}"
    )

    print(
        f"Canonical model: {MODEL_PATH}"
    )

    print(
        f"Canonical SHA-256: {sha256_file(MODEL_PATH)}"
    )

    print(
        f"Fixed backup exists: {BACKUP_PATH.is_file()}"
    )

    if BACKUP_PATH.is_file():
        print(
            f"Backup path: {BACKUP_PATH}"
        )

        print(
            f"Backup SHA-256: {sha256_file(BACKUP_PATH)}"
        )

    values = foot_z_values(
        source_text
    )

    for geom_name in FOOT_GEOM_NAMES:
        first_z, second_z = values[
            geom_name
        ]

        print(
            f"{geom_name:<34} "
            f"z1={first_z:+.7f}, "
            f"z2={second_z:+.7f}"
        )


def main() -> None:
    """Parse the requested management mode."""

    parser = argparse.ArgumentParser(
        description=(
            "Manage the reversible Section 05-06.19 "
            "foot-support alignment."
        )
    )

    mode_group = parser.add_mutually_exclusive_group(
        required=True
    )

    mode_group.add_argument(
        "--status",
        action="store_true",
        help="Report the current alignment state.",
    )

    mode_group.add_argument(
        "--apply",
        action="store_true",
        help="Apply and verify the reversible alignment.",
    )

    mode_group.add_argument(
        "--remove",
        action="store_true",
        help="Restore the exact pre-alignment model.",
    )

    arguments = parser.parse_args()

    if arguments.status:
        report_status()

    elif arguments.apply:
        apply_alignment()

    elif arguments.remove:
        remove_alignment()


if __name__ == "__main__":
    main()
