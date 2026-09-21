"""Atomic persistence for the authoritative ENCOS calibration YAML.

Layer 09-10.05 persistence sequence:

    candidate data
        -> validate in memory
        -> canonicalize
        -> write temp file in SAME directory
        -> flush
        -> fsync(temp file)
        -> re-read temp file
        -> validate temp file
        -> atomic os.replace(temp, target)
        -> fsync(parent directory)

The same-directory requirement is intentional: os.replace() is then an
atomic rename on the target filesystem rather than a cross-filesystem copy.

This module does not interact with ROS, controllers, CAN, or motors.
"""

from __future__ import annotations

import os
import stat
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Mapping

import yaml

from .calibration_yaml_validator import (
    COMMAND_JOINTS,
    CalibrationDatabase,
    CalibrationValidationError,
    load_calibration_file,
    validate_calibration_data,
)


DEFAULT_NEW_FILE_MODE = 0o644


class CalibrationAtomicWriteError(RuntimeError):
    """Raised when a validated calibration file cannot be persisted safely."""


@dataclass(frozen=True)
class AtomicWriteResult:
    """Metadata returned after a successful atomic replacement."""

    path: Path
    byte_count: int
    schema_version: int
    command_joint_count: int
    mapped_count: int
    calibrated_count: int
    calibrated_limit_count: int


def calibration_database_to_data(
    database: CalibrationDatabase,
) -> dict[str, Any]:
    """Convert validated dataclasses back to the canonical persistent shape."""

    joints: dict[str, dict[str, Any]] = {}

    for joint_name in COMMAND_JOINTS:
        record = database.joints[joint_name]

        joints[joint_name] = {
            "can_number": record.can_number,
            "motor_id": record.motor_id,
            "direction": record.direction,
            "adjust_rad": record.adjust_rad,
            "calibrated_limit_min_rad": (
                record.calibrated_limit_min_rad
            ),
            "calibrated_limit_max_rad": (
                record.calibrated_limit_max_rad
            ),
            "calibrated": record.calibrated,
        }

    return {
        "schema_version": database.schema_version,
        "joints": joints,
    }


def _target_mode(path: Path) -> int:
    """Preserve an existing regular file's permission bits."""

    if path.exists():
        if not path.is_file():
            raise CalibrationAtomicWriteError(
                f"target exists but is not a regular file: {path}"
            )

        return stat.S_IMODE(path.stat().st_mode)

    return DEFAULT_NEW_FILE_MODE


def _fsync_directory(directory: Path) -> None:
    """Durably commit the directory entry after os.replace()."""

    flags = os.O_RDONLY

    if hasattr(os, "O_DIRECTORY"):
        flags |= os.O_DIRECTORY

    fd = os.open(directory, flags)

    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def _serialize_canonical_yaml(
    database: CalibrationDatabase,
) -> str:
    """Serialize only the validated persistent schema."""

    data = calibration_database_to_data(database)

    return yaml.safe_dump(
        data,
        sort_keys=False,
        default_flow_style=False,
        allow_unicode=True,
        width=120,
    )


def write_calibration_data(
    path: str | Path,
    data: Mapping[str, Any],
) -> AtomicWriteResult:
    """Validate and atomically replace a calibration YAML file.

    Validation happens twice:
      1. before any filesystem mutation;
      2. after the temporary file has been flushed/fsynced.

    If validation fails before replacement, the target is unchanged.

    If os.replace() fails, the target is unchanged and the temporary file is
    removed in the cleanup path.

    Raises:
        CalibrationValidationError:
            Candidate data or re-read temporary YAML violates the schema.
        CalibrationAtomicWriteError:
            Filesystem/durability operation failed.
    """

    target = Path(path)

    # Reject symlink targets explicitly. The authoritative path should be a
    # normal file under data/calibration, never an indirect write target.
    if target.is_symlink():
        raise CalibrationAtomicWriteError(
            f"refusing to replace symlink target: {target}"
        )

    # First validation: no filesystem mutation has happened yet.
    database = validate_calibration_data(data)
    canonical_yaml = _serialize_canonical_yaml(database)

    parent = target.parent

    if not parent.exists():
        raise CalibrationAtomicWriteError(
            f"target directory does not exist: {parent}"
        )

    if not parent.is_dir():
        raise CalibrationAtomicWriteError(
            f"target parent is not a directory: {parent}"
        )

    mode = _target_mode(target)
    temp_path: Path | None = None
    replaced = False

    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            newline="\n",
            prefix=f".{target.name}.",
            suffix=".tmp",
            dir=parent,
            delete=False,
        ) as handle:
            temp_path = Path(handle.name)

            # Match the target's existing permissions, or use the safe
            # new-file default when the target does not exist.
            os.fchmod(handle.fileno(), mode)

            handle.write(canonical_yaml)
            handle.flush()
            os.fsync(handle.fileno())

        # Second validation: validate exactly what was durably written to the
        # temporary file before replacing the authoritative target.
        reread_database = load_calibration_file(temp_path)

        if calibration_database_to_data(reread_database) != (
            calibration_database_to_data(database)
        ):
            raise CalibrationAtomicWriteError(
                "temporary calibration YAML does not round-trip exactly"
            )

        os.replace(temp_path, target)
        replaced = True

        # fsync the parent so the replacement directory entry is durable.
        _fsync_directory(parent)

        byte_count = target.stat().st_size

        return AtomicWriteResult(
            path=target,
            byte_count=byte_count,
            schema_version=reread_database.schema_version,
            command_joint_count=len(reread_database.joints),
            mapped_count=reread_database.mapped_count(),
            calibrated_count=reread_database.calibrated_count(),
            calibrated_limit_count=(
                reread_database.calibrated_limit_count()
            ),
        )

    except CalibrationValidationError:
        raise
    except CalibrationAtomicWriteError:
        raise
    except OSError as exc:
        raise CalibrationAtomicWriteError(
            f"atomic calibration write failed for {target}: {exc}"
        ) from exc
    finally:
        # Before replacement, temp_path still exists and must not be left in
        # the project tree. After successful replace it no longer exists.
        if (
            not replaced
            and temp_path is not None
            and temp_path.exists()
        ):
            try:
                temp_path.unlink()
            except OSError:
                # Do not hide the original failure with a cleanup failure.
                pass


def write_calibration_database(
    path: str | Path,
    database: CalibrationDatabase,
) -> AtomicWriteResult:
    """Atomically persist an already validated CalibrationDatabase."""

    return write_calibration_data(
        path,
        calibration_database_to_data(database),
    )
