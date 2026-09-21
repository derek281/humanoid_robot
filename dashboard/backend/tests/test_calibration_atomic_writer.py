from __future__ import annotations

import copy
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import yaml

from app.calibration_atomic_writer import (
    CalibrationAtomicWriteError,
    calibration_database_to_data,
    write_calibration_data,
)
from app.calibration_yaml_validator import (
    COMMAND_JOINTS,
    CalibrationValidationError,
    load_calibration_file,
    validate_calibration_data,
)


def make_valid_bootstrap():
    return {
        "schema_version": 1,
        "joints": {
            joint: {
                "can_number": None,
                "motor_id": None,
                "direction": 1,
                "adjust_rad": 0.0,
                "calibrated_limit_min_rad": None,
                "calibrated_limit_max_rad": None,
                "calibrated": False,
            }
            for joint in COMMAND_JOINTS
        },
    }


class CalibrationAtomicWriterTest(unittest.TestCase):
    def setUp(self):
        self.temp_dir_context = tempfile.TemporaryDirectory(
            prefix="layer09_10_05_"
        )
        self.root = Path(self.temp_dir_context.name)
        self.target = self.root / "encos_calibration.yaml"

    def tearDown(self):
        self.temp_dir_context.cleanup()

    def write_plain_yaml(self, data):
        self.target.write_text(
            yaml.safe_dump(
                data,
                sort_keys=False,
            )
        )

    def temp_artifacts(self):
        return sorted(
            self.root.glob(
                f".{self.target.name}.*.tmp"
            )
        )

    def test_successful_new_file_write(self):
        data = make_valid_bootstrap()

        result = write_calibration_data(
            self.target,
            data,
        )

        self.assertTrue(self.target.is_file())
        self.assertEqual(result.path, self.target)
        self.assertEqual(result.command_joint_count, 23)
        self.assertEqual(result.mapped_count, 0)
        self.assertGreater(result.byte_count, 0)
        self.assertEqual(self.temp_artifacts(), [])

        db = load_calibration_file(self.target)
        self.assertEqual(len(db.joints), 23)

    def test_successful_replacement_changes_target(self):
        original = make_valid_bootstrap()
        self.write_plain_yaml(original)

        changed = copy.deepcopy(original)
        rec = changed["joints"]["left_knee_joint"]
        rec["can_number"] = 0
        rec["motor_id"] = 7
        rec["direction"] = -1
        rec["adjust_rad"] = 0.25
        rec["calibrated"] = True

        result = write_calibration_data(
            self.target,
            changed,
        )

        self.assertEqual(result.mapped_count, 1)
        self.assertEqual(result.calibrated_count, 1)

        db = load_calibration_file(self.target)
        knee = db.joints["left_knee_joint"]

        self.assertEqual(knee.can_number, 0)
        self.assertEqual(knee.motor_id, 7)
        self.assertEqual(knee.direction, -1)
        self.assertAlmostEqual(knee.adjust_rad, 0.25)
        self.assertTrue(knee.calibrated)

    def test_invalid_candidate_does_not_modify_target(self):
        original = make_valid_bootstrap()
        self.write_plain_yaml(original)
        before = self.target.read_bytes()

        invalid = copy.deepcopy(original)
        invalid["joints"]["left_knee_joint"]["direction"] = 0

        with self.assertRaises(CalibrationValidationError):
            write_calibration_data(
                self.target,
                invalid,
            )

        self.assertEqual(self.target.read_bytes(), before)
        self.assertEqual(self.temp_artifacts(), [])

    def test_duplicate_can_id_does_not_modify_target(self):
        original = make_valid_bootstrap()
        self.write_plain_yaml(original)
        before = self.target.read_bytes()

        invalid = copy.deepcopy(original)

        for joint in (
            "left_hip_pitch_joint",
            "left_hip_roll_joint",
        ):
            invalid["joints"][joint]["can_number"] = 0
            invalid["joints"][joint]["motor_id"] = 4

        with self.assertRaises(CalibrationValidationError):
            write_calibration_data(
                self.target,
                invalid,
            )

        self.assertEqual(self.target.read_bytes(), before)
        self.assertEqual(self.temp_artifacts(), [])

    def test_os_replace_failure_preserves_target_and_cleans_temp(self):
        original = make_valid_bootstrap()
        self.write_plain_yaml(original)
        before = self.target.read_bytes()

        changed = copy.deepcopy(original)
        changed["joints"]["left_knee_joint"]["can_number"] = 0
        changed["joints"]["left_knee_joint"]["motor_id"] = 7

        with mock.patch(
            "app.calibration_atomic_writer.os.replace",
            side_effect=OSError("injected replace failure"),
        ):
            with self.assertRaises(CalibrationAtomicWriteError):
                write_calibration_data(
                    self.target,
                    changed,
                )

        self.assertEqual(self.target.read_bytes(), before)
        self.assertEqual(self.temp_artifacts(), [])

    def test_directory_fsync_called_after_replace(self):
        data = make_valid_bootstrap()

        with mock.patch(
            "app.calibration_atomic_writer._fsync_directory"
        ) as fsync_directory:
            write_calibration_data(
                self.target,
                data,
            )

        fsync_directory.assert_called_once_with(self.root)

    def test_existing_permission_bits_are_preserved(self):
        data = make_valid_bootstrap()
        self.write_plain_yaml(data)
        os.chmod(self.target, 0o640)

        changed = copy.deepcopy(data)
        changed["joints"]["left_knee_joint"]["can_number"] = 0
        changed["joints"]["left_knee_joint"]["motor_id"] = 7

        write_calibration_data(
            self.target,
            changed,
        )

        self.assertEqual(
            self.target.stat().st_mode & 0o777,
            0o640,
        )

    def test_new_file_mode_is_0644(self):
        data = make_valid_bootstrap()

        write_calibration_data(
            self.target,
            data,
        )

        self.assertEqual(
            self.target.stat().st_mode & 0o777,
            0o644,
        )

    def test_missing_parent_is_rejected(self):
        data = make_valid_bootstrap()
        target = self.root / "missing" / "encos_calibration.yaml"

        with self.assertRaises(CalibrationAtomicWriteError):
            write_calibration_data(
                target,
                data,
            )

    def test_symlink_target_is_rejected(self):
        data = make_valid_bootstrap()
        real = self.root / "real.yaml"
        real.write_text("sentinel\n")
        self.target.symlink_to(real)

        with self.assertRaises(CalibrationAtomicWriteError):
            write_calibration_data(
                self.target,
                data,
            )

        self.assertEqual(
            real.read_text(),
            "sentinel\n",
        )

    def test_round_trip_canonical_shape(self):
        data = make_valid_bootstrap()
        database = validate_calibration_data(data)

        canonical = calibration_database_to_data(database)

        self.assertEqual(canonical, data)


if __name__ == "__main__":
    unittest.main(verbosity=2)
