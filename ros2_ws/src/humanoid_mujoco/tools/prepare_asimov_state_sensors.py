#!/usr/bin/env python3

"""Prepare the ASIMOV MuJoCo state sensors for ros2_control.

Why this corrected script is necessary
---------------------------------------
The real compiled ASIMOV model contains five existing sensors:

1. imu_ang_vel    — gyro at imu_in_pelvis
2. imu_lin_vel    — velocimeter at imu_in_pelvis
3. imu_lin_acc    — accelerometer at imu_in_pelvis
4. imu_quat       — frame quaternion at imu_in_pelvis
5. root_angmom    — subtree angular momentum for pelvis_link

The model contains no force or torque sensors.

However, it already contains these suitable sites:

- left_foot
- right_foot

This script therefore:

1. preserves the existing velocimeter and angular-momentum sensors;
2. renames the three IMU sensors needed by mujoco_ros2_control;
3. adds force and torque sensors to each existing foot site;
4. validates a temporary MJCF before replacing the canonical model;
5. generates an enhanced ros2_control Xacro containing three sensor groups;
6. creates backups before modifying persistent project files;
7. writes a JSON report on both success and failure.

Expected final compiled dimensions
----------------------------------
Existing sensor elements: 5
New foot sensor elements:  4
Final nsensor:              9

Existing scalar data:       16
Four new three-axis sensors:12
Final nsensordata:          28

Files intentionally modified
----------------------------
- asimov_integration.xml
- asimov_mujoco_control_sensors.urdf.xacro

File that must never change
---------------------------
- asimov.xml
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import sys
import xml.etree.ElementTree as ET
from datetime import datetime
from pathlib import Path
from typing import Any

import mujoco


# ====================================================================
# Fixed integration expectations
# ====================================================================

EXPECTED_MUJOCO_VERSION = "3.4.0"

EXPECTED_FINAL_SENSOR_COUNT = 9
EXPECTED_FINAL_SENSOR_DATA_COUNT = 28

# Generated MJCF block markers make repeated execution safe.
MJCF_BEGIN_MARKER = (
    "<!-- BEGIN GENERATED FOOT FTS: COMPONENT 00-06.16 -->"
)

MJCF_END_MARKER = (
    "<!-- END GENERATED FOOT FTS: COMPONENT 00-06.16 -->"
)

# Generated Xacro block markers make repeated execution safe.
XACRO_BEGIN_MARKER = (
    "<!-- BEGIN GENERATED ROS2_CONTROL SENSORS: COMPONENT 00-06.16 -->"
)

XACRO_END_MARKER = (
    "<!-- END GENERATED ROS2_CONTROL SENSORS: COMPONENT 00-06.16 -->"
)


# ====================================================================
# Generic file and XML utilities
# ====================================================================

def sha256_file(path: Path) -> str:
    """Calculate one file's SHA-256 checksum.

    The file is read in blocks so large MJCF or mesh-related files do not
    need to be loaded into memory all at once.
    """

    digest = hashlib.sha256()

    with path.open("rb") as stream:
        for block in iter(
            lambda: stream.read(1024 * 1024),
            b"",
        ):
            digest.update(block)

    return digest.hexdigest()


def load_object_name(
    model: mujoco.MjModel,
    object_type: mujoco.mjtObj,
    object_id: int,
) -> str:
    """Return a compiled MuJoCo object's name.

    MuJoCo returns None for unnamed objects. This function converts that
    result into an empty string for easier validation.
    """

    if object_id < 0:
        return ""

    value = mujoco.mj_id2name(
        model,
        object_type,
        int(object_id),
    )

    return value or ""


def remove_generated_block(
    text: str,
    begin_marker: str,
    end_marker: str,
) -> str:
    """Remove exactly one previously generated text block.

    A mismatched or duplicated marker is treated as a failure rather than
    silently editing an ambiguous file.
    """

    begin_count = text.count(begin_marker)
    end_count = text.count(end_marker)

    if begin_count != end_count:
        raise RuntimeError(
            "Generated block markers are mismatched."
        )

    if begin_count > 1:
        raise RuntimeError(
            "More than one generated block exists."
        )

    if begin_count == 0:
        return text

    start_index = text.index(begin_marker)

    end_index = (
        text.index(end_marker)
        + len(end_marker)
    )

    return (
        text[:start_index]
        + text[end_index:]
    )


def replace_sensor_name(
    xml_text: str,
    original_name: str,
    canonical_name: str,
) -> tuple[str, bool]:
    """Rename one existing MuJoCo sensor safely.

    Returns
    -------
    tuple[str, bool]
        Updated XML text and whether a change was made.

    Repeatability
    -------------
    When the canonical name already exists, the function does nothing.

    Failure behavior
    ----------------
    When neither the original name nor the canonical name is present,
    the function stops rather than guessing.
    """

    canonical_token = (
        f'name="{canonical_name}"'
    )

    original_token = (
        f'name="{original_name}"'
    )

    if canonical_token in xml_text:
        return xml_text, False

    original_count = xml_text.count(
        original_token
    )

    if original_count != 1:
        raise RuntimeError(
            f"Expected exactly one sensor name "
            f"{original_name!r}, found {original_count}."
        )

    updated_text = xml_text.replace(
        original_token,
        canonical_token,
        1,
    )

    return updated_text, True


# ====================================================================
# Compiled MuJoCo sensor inspection
# ====================================================================

def sensor_records(
    model: mujoco.MjModel,
) -> list[dict[str, Any]]:
    """Return readable metadata for every compiled sensor."""

    records: list[dict[str, Any]] = []

    for sensor_id in range(model.nsensor):
        sensor_name = load_object_name(
            model,
            mujoco.mjtObj.mjOBJ_SENSOR,
            sensor_id,
        )

        sensor_type_value = int(
            model.sensor_type[sensor_id]
        )

        sensor_type_name = mujoco.mjtSensor(
            sensor_type_value
        ).name

        object_type_value = int(
            model.sensor_objtype[sensor_id]
        )

        object_id = int(
            model.sensor_objid[sensor_id]
        )

        referenced_object_name = ""

        if object_type_value == int(
            mujoco.mjtObj.mjOBJ_SITE
        ):
            referenced_object_name = (
                load_object_name(
                    model,
                    mujoco.mjtObj.mjOBJ_SITE,
                    object_id,
                )
            )

        elif object_type_value == int(
            mujoco.mjtObj.mjOBJ_BODY
        ):
            referenced_object_name = (
                load_object_name(
                    model,
                    mujoco.mjtObj.mjOBJ_BODY,
                    object_id,
                )
            )

        records.append(
            {
                "id": sensor_id,
                "name": sensor_name,
                "type": sensor_type_name,
                "dimension": int(
                    model.sensor_dim[sensor_id]
                ),
                "data_address": int(
                    model.sensor_adr[sensor_id]
                ),
                "object_type": object_type_value,
                "object_id": object_id,
                "object_name": referenced_object_name,
            }
        )

    return records


def record_by_name(
    records: list[dict[str, Any]],
    sensor_name: str,
) -> dict[str, Any]:
    """Return exactly one compiled sensor record by name."""

    matches = [
        record
        for record in records
        if record["name"] == sensor_name
    ]

    if len(matches) != 1:
        raise RuntimeError(
            f"Expected exactly one sensor named "
            f"{sensor_name!r}, found {len(matches)}."
        )

    return matches[0]


def validate_sensor(
    records: list[dict[str, Any]],
    *,
    name: str,
    expected_type: str,
    expected_object: str,
) -> None:
    """Validate one prepared sensor's type and referenced object."""

    record = record_by_name(
        records,
        name,
    )

    if record["type"] != expected_type:
        raise RuntimeError(
            f"Sensor {name!r} has type "
            f"{record['type']!r}, expected "
            f"{expected_type!r}."
        )

    if record["object_name"] != expected_object:
        raise RuntimeError(
            f"Sensor {name!r} references "
            f"{record['object_name']!r}, expected "
            f"{expected_object!r}."
        )


# ====================================================================
# Generated MJCF and ros2_control XML blocks
# ====================================================================

def create_foot_sensor_mjcf_block() -> str:
    """Create four MuJoCo foot wrench sensor elements.

    The force and torque pairs use the suffixes required by the
    mujoco_ros2_control FTS mapping.

    These sensors are attached to the existing left_foot and right_foot
    sites discovered in the compiled model inventory.
    """

    return f"""    {MJCF_BEGIN_MARKER}
    <!--
      Left-foot transmitted wrench.

      The site belongs to left_ankle_roll_link. Therefore, this is a
      foot/ankle transmitted wrench measurement. It is not yet a direct
      decomposition of individual ground-contact points.
    -->
    <force
      name="left_foot_ft_force"
      site="left_foot"/>

    <torque
      name="left_foot_ft_torque"
      site="left_foot"/>

    <!--
      Right-foot transmitted wrench.

      The same interpretation and limitation apply to the right side.
    -->
    <force
      name="right_foot_ft_force"
      site="right_foot"/>

    <torque
      name="right_foot_ft_torque"
      site="right_foot"/>
    {MJCF_END_MARKER}
"""


def create_ros2_control_sensor_block() -> str:
    """Create the three ros2_control sensor groups.

    Groups
    ------
    pelvis_imu:
        Combines framequat, gyro and accelerometer.

    left_foot_ft:
        Combines left_foot_ft_force and left_foot_ft_torque.

    right_foot_ft:
        Combines right_foot_ft_force and right_foot_ft_torque.
    """

    return f"""    {XACRO_BEGIN_MARKER}
    <!--
      Pelvis IMU ros2_control sensor.

      MuJoCo sensor names:
        pelvis_imu_quat
        pelvis_imu_gyro
        pelvis_imu_accel
    -->
    <sensor name="pelvis_imu">
      <param name="mujoco_type">imu</param>
      <param name="mujoco_sensor_name">pelvis_imu</param>

      <param name="orientation_mjcf_suffix">_quat</param>
      <param name="angular_velocity_mjcf_suffix">_gyro</param>
      <param name="linear_acceleration_mjcf_suffix">_accel</param>

      <state_interface name="orientation.x"/>
      <state_interface name="orientation.y"/>
      <state_interface name="orientation.z"/>
      <state_interface name="orientation.w"/>

      <state_interface name="angular_velocity.x"/>
      <state_interface name="angular_velocity.y"/>
      <state_interface name="angular_velocity.z"/>

      <state_interface name="linear_acceleration.x"/>
      <state_interface name="linear_acceleration.y"/>
      <state_interface name="linear_acceleration.z"/>
    </sensor>

    <!-- Left-foot six-axis transmitted wrench. -->
    <sensor name="left_foot_ft">
      <param name="mujoco_type">fts</param>
      <param name="mujoco_sensor_name">left_foot_ft</param>

      <param name="force_mjcf_suffix">_force</param>
      <param name="torque_mjcf_suffix">_torque</param>

      <state_interface name="force.x"/>
      <state_interface name="force.y"/>
      <state_interface name="force.z"/>
      <state_interface name="torque.x"/>
      <state_interface name="torque.y"/>
      <state_interface name="torque.z"/>
    </sensor>

    <!-- Right-foot six-axis transmitted wrench. -->
    <sensor name="right_foot_ft">
      <param name="mujoco_type">fts</param>
      <param name="mujoco_sensor_name">right_foot_ft</param>

      <param name="force_mjcf_suffix">_force</param>
      <param name="torque_mjcf_suffix">_torque</param>

      <state_interface name="force.x"/>
      <state_interface name="force.y"/>
      <state_interface name="force.z"/>
      <state_interface name="torque.x"/>
      <state_interface name="torque.y"/>
      <state_interface name="torque.z"/>
    </sensor>
    {XACRO_END_MARKER}
"""


# ====================================================================
# Candidate generation
# ====================================================================

def prepare_mjcf_text(
    canonical_text: str,
) -> tuple[str, list[str]]:
    """Create the corrected canonical MJCF text in memory."""

    changes: list[str] = []

    # Remove a prior generated foot block when rerunning the script.
    updated_text = remove_generated_block(
        canonical_text,
        MJCF_BEGIN_MARKER,
        MJCF_END_MARKER,
    )

    if updated_text != canonical_text:
        changes.append(
            "removed_previous_generated_foot_sensor_block"
        )

    # Rename only the three sensor elements used by the ROS IMU.
    #
    # The existing velocimeter and subtree-angular-momentum sensor remain
    # untouched and continue to be available to direct MuJoCo consumers.
    for original_name, canonical_name in (
        (
            "imu_ang_vel",
            "pelvis_imu_gyro",
        ),
        (
            "imu_lin_acc",
            "pelvis_imu_accel",
        ),
        (
            "imu_quat",
            "pelvis_imu_quat",
        ),
    ):
        updated_text, changed = (
            replace_sensor_name(
                updated_text,
                original_name,
                canonical_name,
            )
        )

        if changed:
            changes.append(
                f"renamed_{original_name}_to_{canonical_name}"
            )

    # Refuse unmanaged duplicate names.
    #
    # After the generated block was removed, none of these names should
    # remain elsewhere in the MJCF.
    for generated_sensor_name in (
        "left_foot_ft_force",
        "left_foot_ft_torque",
        "right_foot_ft_force",
        "right_foot_ft_torque",
    ):
        token = (
            f'name="{generated_sensor_name}"'
        )

        if token in updated_text:
            raise RuntimeError(
                f"Unmanaged sensor already exists: "
                f"{generated_sensor_name}"
            )

    # Insert the generated foot sensor block into the existing top-level
    # <sensor> section.
    closing_sensor_tag = "</sensor>"

    closing_index = updated_text.rfind(
        closing_sensor_tag
    )

    if closing_index < 0:
        raise RuntimeError(
            "Canonical MJCF has no closing </sensor> tag."
        )

    generated_block = (
        create_foot_sensor_mjcf_block()
    )

    updated_text = (
        updated_text[:closing_index].rstrip()
        + "\n\n"
        + generated_block
        + "\n  "
        + updated_text[closing_index:]
    )

    changes.append(
        "added_left_and_right_foot_force_torque_sensors"
    )

    return updated_text, changes


def prepare_enhanced_xacro_text(
    base_xacro_text: str,
) -> str:
    """Create the joint-and-sensor ros2_control Xacro in memory."""

    cleaned_text = remove_generated_block(
        base_xacro_text,
        XACRO_BEGIN_MARKER,
        XACRO_END_MARKER,
    )

    closing_tag = "</ros2_control>"

    closing_index = cleaned_text.rfind(
        closing_tag
    )

    if closing_index < 0:
        raise RuntimeError(
            "Base Xacro has no closing </ros2_control> tag."
        )

    return (
        cleaned_text[:closing_index].rstrip()
        + "\n\n"
        + create_ros2_control_sensor_block()
        + "\n  "
        + cleaned_text[closing_index:]
    )


# ====================================================================
# Main transaction
# ====================================================================

def execute(
    args: argparse.Namespace,
) -> dict[str, Any]:
    """Prepare, validate, back up and install both resource files."""

    source_path = (
        args.source_mjcf.expanduser().resolve()
    )

    canonical_path = (
        args.canonical_mjcf.expanduser().resolve()
    )

    base_xacro_path = (
        args.base_xacro.expanduser().resolve()
    )

    enhanced_xacro_path = (
        args.enhanced_xacro.expanduser().resolve()
    )

    report_path = (
        args.report.expanduser().resolve()
    )

    print("=" * 76)
    print("Layer 00 — Component 00-06.16")
    print("Corrected ASIMOV State-Sensor Preparation")
    print("=" * 76)

    print("Python:", sys.executable)
    print("MuJoCo Python:", mujoco.__version__)
    print("MuJoCo native:", mujoco.mj_versionString())

    # ------------------------------------------------------------
    # Validate runtime and input resources.
    # ------------------------------------------------------------

    if mujoco.__version__ != EXPECTED_MUJOCO_VERSION:
        raise RuntimeError(
            f"Expected MuJoCo Python "
            f"{EXPECTED_MUJOCO_VERSION}, found "
            f"{mujoco.__version__}."
        )

    if (
        mujoco.mj_versionString()
        != EXPECTED_MUJOCO_VERSION
    ):
        raise RuntimeError(
            f"Expected native MuJoCo "
            f"{EXPECTED_MUJOCO_VERSION}, found "
            f"{mujoco.mj_versionString()}."
        )

    for required_path in (
        source_path,
        canonical_path,
        base_xacro_path,
    ):
        if not required_path.is_file():
            raise FileNotFoundError(
                required_path
            )

    source_sha_before = sha256_file(
        source_path
    )

    canonical_sha_before = sha256_file(
        canonical_path
    )

    # ------------------------------------------------------------
    # Compile the current canonical model.
    # ------------------------------------------------------------

    original_model = (
        mujoco.MjModel.from_xml_path(
            str(canonical_path)
        )
    )

    original_dimensions = {
        "nq": int(original_model.nq),
        "nv": int(original_model.nv),
        "nu": int(original_model.nu),
        "nsensor": int(
            original_model.nsensor
        ),
        "nsensordata": int(
            original_model.nsensordata
        ),
    }

    # Validate that the discovered sites still exist.
    for required_site in (
        "imu_in_pelvis",
        "left_foot",
        "right_foot",
    ):
        site_id = mujoco.mj_name2id(
            original_model,
            mujoco.mjtObj.mjOBJ_SITE,
            required_site,
        )

        if site_id < 0:
            raise RuntimeError(
                f"Required site is missing: "
                f"{required_site}"
            )

    # ------------------------------------------------------------
    # Generate both candidate files in memory.
    # ------------------------------------------------------------

    canonical_text = (
        canonical_path.read_text(
            encoding="utf-8"
        )
    )

    prepared_mjcf_text, changes = (
        prepare_mjcf_text(
            canonical_text
        )
    )

    base_xacro_text = (
        base_xacro_path.read_text(
            encoding="utf-8"
        )
    )

    prepared_xacro_text = (
        prepare_enhanced_xacro_text(
            base_xacro_text
        )
    )

    # ------------------------------------------------------------
    # Write hidden candidate files beside the real resources.
    #
    # Keeping the MJCF candidate beside the canonical XML preserves all
    # relative mesh and asset paths during compilation.
    # ------------------------------------------------------------

    mjcf_candidate_path = (
        canonical_path.with_name(
            ".asimov_integration."
            "section_00_06_16_candidate.xml"
        )
    )

    xacro_candidate_path = (
        enhanced_xacro_path.with_name(
            ".asimov_mujoco_control_sensors."
            "section_00_06_16_candidate."
            "urdf.xacro"
        )
    )

    mjcf_candidate_path.write_text(
        prepared_mjcf_text,
        encoding="utf-8",
    )

    xacro_candidate_path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    xacro_candidate_path.write_text(
        prepared_xacro_text,
        encoding="utf-8",
    )

    # ------------------------------------------------------------
    # Validate the MJCF candidate through the MuJoCo compiler.
    # ------------------------------------------------------------

    candidate_model = (
        mujoco.MjModel.from_xml_path(
            str(mjcf_candidate_path)
        )
    )

    candidate_records = sensor_records(
        candidate_model
    )

    if (
        candidate_model.nsensor
        != EXPECTED_FINAL_SENSOR_COUNT
    ):
        raise RuntimeError(
            f"Expected nsensor="
            f"{EXPECTED_FINAL_SENSOR_COUNT}, found "
            f"{candidate_model.nsensor}."
        )

    if (
        candidate_model.nsensordata
        != EXPECTED_FINAL_SENSOR_DATA_COUNT
    ):
        raise RuntimeError(
            f"Expected nsensordata="
            f"{EXPECTED_FINAL_SENSOR_DATA_COUNT}, "
            f"found "
            f"{candidate_model.nsensordata}."
        )

    # Structural robot and actuator dimensions must not change.
    if candidate_model.nq != original_model.nq:
        raise RuntimeError(
            "Sensor preparation changed nq."
        )

    if candidate_model.nv != original_model.nv:
        raise RuntimeError(
            "Sensor preparation changed nv."
        )

    if candidate_model.nu != original_model.nu:
        raise RuntimeError(
            "Sensor preparation changed nu."
        )

    # Validate the three ROS-facing IMU elements.
    validate_sensor(
        candidate_records,
        name="pelvis_imu_gyro",
        expected_type="mjSENS_GYRO",
        expected_object="imu_in_pelvis",
    )

    validate_sensor(
        candidate_records,
        name="pelvis_imu_accel",
        expected_type="mjSENS_ACCELEROMETER",
        expected_object="imu_in_pelvis",
    )

    validate_sensor(
        candidate_records,
        name="pelvis_imu_quat",
        expected_type="mjSENS_FRAMEQUAT",
        expected_object="imu_in_pelvis",
    )

    # Validate all four newly generated foot sensors.
    validate_sensor(
        candidate_records,
        name="left_foot_ft_force",
        expected_type="mjSENS_FORCE",
        expected_object="left_foot",
    )

    validate_sensor(
        candidate_records,
        name="left_foot_ft_torque",
        expected_type="mjSENS_TORQUE",
        expected_object="left_foot",
    )

    validate_sensor(
        candidate_records,
        name="right_foot_ft_force",
        expected_type="mjSENS_FORCE",
        expected_object="right_foot",
    )

    validate_sensor(
        candidate_records,
        name="right_foot_ft_torque",
        expected_type="mjSENS_TORQUE",
        expected_object="right_foot",
    )

    # The two original extra sensors must remain available.
    record_by_name(
        candidate_records,
        "imu_lin_vel",
    )

    record_by_name(
        candidate_records,
        "root_angmom",
    )

    # ------------------------------------------------------------
    # Validate that the enhanced Xacro is well-formed XML.
    #
    # Full xacro expansion is performed later using the ROS 2 command.
    # ------------------------------------------------------------

    ET.fromstring(
        prepared_xacro_text
    )

    # ------------------------------------------------------------
    # Create backups before replacing persistent project files.
    # ------------------------------------------------------------

    timestamp = datetime.now().strftime(
        "%Y%m%d_%H%M%S"
    )

    canonical_backup_path = (
        canonical_path.with_name(
            canonical_path.stem
            + f"_pre_state_sensors_{timestamp}"
            + canonical_path.suffix
        )
    )

    shutil.copy2(
        canonical_path,
        canonical_backup_path,
    )

    enhanced_xacro_backup_path: Path | None = None

    if enhanced_xacro_path.exists():
        enhanced_xacro_backup_path = (
            enhanced_xacro_path.with_name(
                enhanced_xacro_path.name
                + f".backup_{timestamp}"
            )
        )

        shutil.copy2(
            enhanced_xacro_path,
            enhanced_xacro_backup_path,
        )

    # ------------------------------------------------------------
    # Atomically replace the canonical MJCF.
    # ------------------------------------------------------------

    os.replace(
        mjcf_candidate_path,
        canonical_path,
    )

    # Install the enhanced Xacro.
    os.replace(
        xacro_candidate_path,
        enhanced_xacro_path,
    )

    # ------------------------------------------------------------
    # Independently compile the installed canonical model.
    # ------------------------------------------------------------

    final_model = (
        mujoco.MjModel.from_xml_path(
            str(canonical_path)
        )
    )

    final_records = sensor_records(
        final_model
    )

    source_sha_after = sha256_file(
        source_path
    )

    canonical_sha_after = sha256_file(
        canonical_path
    )

    checks = {
        "source_mjcf_unchanged": (
            source_sha_before
            == source_sha_after
        ),
        "canonical_model_compiles": True,
        "nq_unchanged": (
            final_model.nq
            == original_model.nq
        ),
        "nv_unchanged": (
            final_model.nv
            == original_model.nv
        ),
        "nu_unchanged": (
            final_model.nu
            == original_model.nu
        ),
        "final_nsensor_9": (
            final_model.nsensor == 9
        ),
        "final_nsensordata_28": (
            final_model.nsensordata == 28
        ),
        "enhanced_xacro_exists": (
            enhanced_xacro_path.is_file()
        ),
        "canonical_checksum_changed": (
            canonical_sha_after
            != canonical_sha_before
        ),
    }

    status = (
        "passed"
        if all(checks.values())
        else "failed"
    )

    report = {
        "status": status,
        "section": "00-06.16",
        "source_mjcf": str(source_path),
        "canonical_mjcf": str(
            canonical_path
        ),
        "base_xacro": str(
            base_xacro_path
        ),
        "enhanced_xacro": str(
            enhanced_xacro_path
        ),
        "canonical_backup": str(
            canonical_backup_path
        ),
        "enhanced_xacro_backup": (
            str(enhanced_xacro_backup_path)
            if enhanced_xacro_backup_path
            else None
        ),
        "source_sha_before": (
            source_sha_before
        ),
        "source_sha_after": (
            source_sha_after
        ),
        "canonical_sha_before": (
            canonical_sha_before
        ),
        "canonical_sha_after": (
            canonical_sha_after
        ),
        "original_dimensions": (
            original_dimensions
        ),
        "final_dimensions": {
            "nq": int(final_model.nq),
            "nv": int(final_model.nv),
            "nu": int(final_model.nu),
            "nsensor": int(
                final_model.nsensor
            ),
            "nsensordata": int(
                final_model.nsensordata
            ),
        },
        "changes": changes,
        "prepared_sensors": final_records,
        "checks": checks,
    }

    report_path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    report_path.write_text(
        json.dumps(report, indent=2),
        encoding="utf-8",
    )

    print("\nPrepared sensors:")

    for record in final_records:
        print(
            f"  {record['id']:2d}: "
            f"{record['name']:<28} "
            f"{record['type']:<24} "
            f"dim={record['dimension']} "
            f"object={record['object_name']}"
        )

    print("\nFinal dimensions:")
    print("  nq:", final_model.nq)
    print("  nv:", final_model.nv)
    print("  nu:", final_model.nu)
    print("  nsensor:", final_model.nsensor)
    print(
        "  nsensordata:",
        final_model.nsensordata,
    )

    print("\nChecks:")

    for check_name, passed in checks.items():
        print(
            f"  {check_name:38s}: "
            f"{'PASS' if passed else 'FAIL'}"
        )

    print("\nReport:", report_path)

    if status != "passed":
        print(
            "\nRESULT: Corrected sensor preparation FAILED."
        )
        return report

    print(
        "\nRESULT: Corrected sensor preparation PASSED."
    )

    return report


def main() -> int:
    """Parse arguments and always write a failure report."""

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--source-mjcf",
        required=True,
        type=Path,
    )

    parser.add_argument(
        "--canonical-mjcf",
        required=True,
        type=Path,
    )

    parser.add_argument(
        "--base-xacro",
        required=True,
        type=Path,
    )

    parser.add_argument(
        "--enhanced-xacro",
        required=True,
        type=Path,
    )

    parser.add_argument(
        "--report",
        required=True,
        type=Path,
    )

    args = parser.parse_args()

    report_path = (
        args.report.expanduser().resolve()
    )

    try:
        report = execute(args)

        return (
            0
            if report.get("status") == "passed"
            else 1
        )

    except Exception as error:
        failure_report = {
            "status": "failed",
            "section": "00-06.16",
            "error_type": type(error).__name__,
            "error": str(error),
        }

        report_path.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        report_path.write_text(
            json.dumps(
                failure_report,
                indent=2,
            ),
            encoding="utf-8",
        )

        print()
        print(
            "FAILED:",
            type(error).__name__,
        )
        print(str(error))
        print("Failure report:", report_path)

        return 1


if __name__ == "__main__":
    raise SystemExit(main())
