#!/usr/bin/env python3

"""
Apply or remove the temporary Section 05-06.16 floating-base fixture.

The fixture is an MJCF weld equality between the floating pelvis body and
the MuJoCo world. It preserves the original free joint and therefore does
not change nq, nv, ros2_control interfaces, sensor indexing or joint order.

The fixture exists only to validate the audited static startup geometry.
It is not used for autonomous standing or walking.

Usage
-----
Apply:
    python3 manage_section_05_06_16_static_fixture.py --apply

Remove and restore the exact original MJCF:
    python3 manage_section_05_06_16_static_fixture.py --remove
"""

from __future__ import annotations

import argparse
from datetime import datetime
import json
from pathlib import Path
import shutil
import xml.etree.ElementTree as ET

import mujoco


MODEL_PATH = Path(
    "/home/member1/robot_project/humanoid_robot/ros2_ws/src/"
    "humanoid_mujoco/models/asimo/xmls/asimov_integration.xml"
)

STATE_PATH = MODEL_PATH.with_name(
    ".section_05_06_16_static_fixture_state.json"
)

FIXTURE_NAME = (
    "section_05_06_16_world_to_floating_base_fixture"
)


def local_tag(element: ET.Element) -> str:
    """Return an XML element tag without an optional namespace."""

    return element.tag.split("}")[-1]


def compile_model() -> mujoco.MjModel:
    """Compile and return the canonical integration model."""

    return mujoco.MjModel.from_xml_path(
        str(MODEL_PATH)
    )


def find_floating_base_body(
    model: mujoco.MjModel,
) -> str:
    """Find the body that owns the model's single free joint."""

    free_joint_ids = [
        joint_id
        for joint_id in range(int(model.njnt))
        if int(model.jnt_type[joint_id])
        == int(mujoco.mjtJoint.mjJNT_FREE)
    ]

    if len(free_joint_ids) != 1:
        raise RuntimeError(
            "Expected exactly one floating-base free joint, "
            f"found {free_joint_ids}"
        )

    free_joint_id = int(
        free_joint_ids[0]
    )

    body_id = int(
        model.jnt_bodyid[
            free_joint_id
        ]
    )

    body_name = mujoco.mj_id2name(
        model,
        mujoco.mjtObj.mjOBJ_BODY,
        body_id,
    )

    if not body_name:
        raise RuntimeError(
            "The floating-base body has no MJCF name"
        )

    return str(body_name)


def fixture_exists_in_source() -> bool:
    """Check whether the named fixture is already in the source file."""

    return FIXTURE_NAME in MODEL_PATH.read_text(
        encoding="utf-8"
    )


def apply_fixture() -> None:
    """Back up the model and add one active world weld."""

    if not MODEL_PATH.is_file():
        raise FileNotFoundError(
            f"Canonical MJCF is missing: {MODEL_PATH}"
        )

    if STATE_PATH.exists():
        if fixture_exists_in_source():
            print(
                "PASS: Section 05-06.16 static fixture "
                "is already applied."
            )
            return

        raise RuntimeError(
            "Fixture state file exists but the fixture is absent "
            "from the MJCF. Inspect the state before continuing."
        )

    if fixture_exists_in_source():
        raise RuntimeError(
            "Fixture exists in the MJCF without a fixture state file"
        )

    original_model = compile_model()

    original_dimensions = (
        int(original_model.nq),
        int(original_model.nv),
        int(original_model.nu),
        int(original_model.neq),
    )

    floating_body_name = find_floating_base_body(
        original_model
    )

    timestamp = datetime.now().strftime(
        "%Y%m%d_%H%M%S"
    )

    backup_path = MODEL_PATH.with_name(
        MODEL_PATH.name
        + ".before_section_05_06_16_static_fixture_"
        + timestamp
    )

    shutil.copy2(
        MODEL_PATH,
        backup_path,
    )

    tree = ET.parse(
        MODEL_PATH
    )

    root = tree.getroot()

    if local_tag(root) != "mujoco":
        raise RuntimeError(
            "The canonical file root is not <mujoco>"
        )

    equality_section = None

    for child in list(root):
        if local_tag(child) == "equality":
            equality_section = child
            break

    if equality_section is None:
        equality_section = ET.SubElement(
            root,
            "equality",
        )

    ET.SubElement(
        equality_section,
        "weld",
        {
            "name": FIXTURE_NAME,
            "body1": floating_body_name,
        },
    )

    ET.indent(
        tree,
        space="  ",
    )

    try:
        tree.write(
            MODEL_PATH,
            encoding="utf-8",
            xml_declaration=True,
        )

        fixture_model = compile_model()

        fixture_dimensions = (
            int(fixture_model.nq),
            int(fixture_model.nv),
            int(fixture_model.nu),
            int(fixture_model.neq),
        )

        if fixture_dimensions[:3] != original_dimensions[:3]:
            raise RuntimeError(
                "The fixture changed nq, nv or nu: "
                f"before={original_dimensions[:3]}, "
                f"after={fixture_dimensions[:3]}"
            )

        if (
            fixture_dimensions[3]
            != original_dimensions[3] + 1
        ):
            raise RuntimeError(
                "Expected exactly one new equality constraint: "
                f"before neq={original_dimensions[3]}, "
                f"after neq={fixture_dimensions[3]}"
            )

        if not fixture_exists_in_source():
            raise RuntimeError(
                "The fixture name was not retained in the MJCF source"
            )

        state = {
            "fixture_name": FIXTURE_NAME,
            "floating_body_name": floating_body_name,
            "backup_path": str(backup_path),
            "original_nq": original_dimensions[0],
            "original_nv": original_dimensions[1],
            "original_nu": original_dimensions[2],
            "original_neq": original_dimensions[3],
            "fixture_neq": fixture_dimensions[3],
        }

        STATE_PATH.write_text(
            json.dumps(
                state,
                indent=2,
                sort_keys=True,
            )
            + "\n",
            encoding="utf-8",
        )

    except Exception:
        shutil.copy2(
            backup_path,
            MODEL_PATH,
        )

        if STATE_PATH.exists():
            STATE_PATH.unlink()

        print(
            "STOP: Fixture verification failed; "
            "the original MJCF was restored."
        )

        raise

    print(
        f"PASS: Floating-base body: {floating_body_name}"
    )

    print(
        f"PASS: Backup created: {backup_path}"
    )

    print(
        "PASS: Added one active world-weld equality fixture."
    )

    print(
        "PASS: nq, nv and nu are unchanged."
    )

    print(
        f"PASS: neq increased from "
        f"{original_dimensions[3]} to {fixture_dimensions[3]}."
    )


def remove_fixture() -> None:
    """Restore the exact pre-fixture source file."""

    if not STATE_PATH.is_file():
        if fixture_exists_in_source():
            raise RuntimeError(
                "The fixture exists but its state file is missing"
            )

        print(
            "PASS: No Section 05-06.16 fixture is applied."
        )
        return

    state = json.loads(
        STATE_PATH.read_text(
            encoding="utf-8"
        )
    )

    backup_path = Path(
        state["backup_path"]
    )

    if not backup_path.is_file():
        raise FileNotFoundError(
            f"Fixture backup is missing: {backup_path}"
        )

    shutil.copy2(
        backup_path,
        MODEL_PATH,
    )

    restored_model = compile_model()

    expected_dimensions = (
        int(state["original_nq"]),
        int(state["original_nv"]),
        int(state["original_nu"]),
        int(state["original_neq"]),
    )

    restored_dimensions = (
        int(restored_model.nq),
        int(restored_model.nv),
        int(restored_model.nu),
        int(restored_model.neq),
    )

    if restored_dimensions != expected_dimensions:
        raise RuntimeError(
            "Restored model dimensions do not match the "
            f"pre-fixture model: expected={expected_dimensions}, "
            f"actual={restored_dimensions}"
        )

    if fixture_exists_in_source():
        raise RuntimeError(
            "The fixture name remains after restoration"
        )

    STATE_PATH.unlink()

    print(
        "PASS: Exact pre-fixture MJCF source restored."
    )

    print(
        "PASS: The temporary world weld was removed."
    )

    print(
        f"PASS: Restored dimensions: "
        f"nq={restored_dimensions[0]}, "
        f"nv={restored_dimensions[1]}, "
        f"nu={restored_dimensions[2]}, "
        f"neq={restored_dimensions[3]}."
    )


def main() -> None:
    """Parse the requested fixture action."""

    parser = argparse.ArgumentParser()

    action_group = parser.add_mutually_exclusive_group(
        required=True
    )

    action_group.add_argument(
        "--apply",
        action="store_true",
    )

    action_group.add_argument(
        "--remove",
        action="store_true",
    )

    arguments = parser.parse_args()

    if arguments.apply:
        apply_fixture()
    else:
        remove_fixture()


if __name__ == "__main__":
    main()
