from __future__ import annotations

import copy
import unittest

from app.calibration_yaml_validator import (
    COMMAND_JOINTS,
    CalibrationValidationError,
    validate_calibration_data,
)
from app.encos_calibration_table import (
    CalibrationTableError,
    build_calibration_table,
)
from app.engineering_joint_limits import (
    EngineeringJointLimit,
)


def make_calibration_data():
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


def make_limits():
    return {
        joint: EngineeringJointLimit(
            lower_rad=-2.0 - index * 0.01,
            upper_rad=2.0 + index * 0.01,
        )
        for index, joint in enumerate(COMMAND_JOINTS)
    }


class EncosCalibrationTableTest(unittest.TestCase):
    def test_bootstrap_table_has_23_rows(self):
        db = validate_calibration_data(
            make_calibration_data()
        )
        table = build_calibration_table(
            db,
            make_limits(),
        )

        self.assertEqual(len(table.entries), 23)
        self.assertEqual(table.mapped_count(), 0)
        self.assertEqual(table.calibrated_count(), 0)
        self.assertEqual(table.calibrated_limit_count(), 0)
        self.assertEqual(len(table.by_address), 0)

    def test_canonical_order_and_indexes(self):
        db = validate_calibration_data(
            make_calibration_data()
        )
        table = build_calibration_table(
            db,
            make_limits(),
        )

        self.assertEqual(
            tuple(entry.joint_name for entry in table.entries),
            COMMAND_JOINTS,
        )
        self.assertEqual(
            tuple(entry.index for entry in table.entries),
            tuple(range(23)),
        )

    def test_original_limits_are_copied_from_specification(self):
        db = validate_calibration_data(
            make_calibration_data()
        )
        limits = make_limits()

        table = build_calibration_table(
            db,
            limits,
        )

        for entry in table.entries:
            expected = limits[entry.joint_name]
            self.assertEqual(
                entry.original_min_rad,
                expected.lower_rad,
            )
            self.assertEqual(
                entry.original_max_rad,
                expected.upper_rad,
            )

    def test_null_calibrated_limits_use_original_limits(self):
        db = validate_calibration_data(
            make_calibration_data()
        )
        table = build_calibration_table(
            db,
            make_limits(),
        )

        for entry in table.entries:
            self.assertEqual(
                entry.effective_min_rad,
                entry.original_min_rad,
            )
            self.assertEqual(
                entry.effective_max_rad,
                entry.original_max_rad,
            )

    def test_mapped_address_lookup(self):
        data = make_calibration_data()
        knee = data["joints"]["left_knee_joint"]
        knee["can_number"] = 0
        knee["motor_id"] = 7

        db = validate_calibration_data(data)

        table = build_calibration_table(
            db,
            make_limits(),
        )

        by_joint = table.joint("left_knee_joint")
        by_address = table.address(0, 7)

        self.assertIs(by_joint, by_address)
        self.assertEqual(table.mapped_count(), 1)
        self.assertEqual(len(table.by_address), 1)

    def test_direction_adjust_and_calibrated_are_preserved(self):
        data = make_calibration_data()
        knee = data["joints"]["left_knee_joint"]
        knee["can_number"] = 0
        knee["motor_id"] = 7
        knee["direction"] = -1
        knee["adjust_rad"] = 0.25
        knee["calibrated"] = True

        db = validate_calibration_data(data)

        table = build_calibration_table(
            db,
            make_limits(),
        )

        entry = table.joint("left_knee_joint")

        self.assertEqual(entry.direction, -1)
        self.assertAlmostEqual(entry.adjust_rad, 0.25)
        self.assertTrue(entry.calibrated)

    def test_calibrated_limits_narrow_effective_limits(self):
        data = make_calibration_data()
        knee = data["joints"]["left_knee_joint"]
        knee["calibrated_limit_min_rad"] = -1.0
        knee["calibrated_limit_max_rad"] = 1.25

        db = validate_calibration_data(data)

        table = build_calibration_table(
            db,
            make_limits(),
        )

        entry = table.joint("left_knee_joint")

        self.assertEqual(entry.effective_min_rad, -1.0)
        self.assertEqual(entry.effective_max_rad, 1.25)
        self.assertTrue(entry.calibrated_limits_configured)

    def test_wider_calibrated_limits_cannot_expand(self):
        data = make_calibration_data()
        knee = data["joints"]["left_knee_joint"]
        knee["calibrated_limit_min_rad"] = -100.0
        knee["calibrated_limit_max_rad"] = 100.0

        db = validate_calibration_data(data)
        limits = make_limits()

        table = build_calibration_table(
            db,
            limits,
        )

        entry = table.joint("left_knee_joint")
        expected = limits["left_knee_joint"]

        self.assertEqual(
            entry.effective_min_rad,
            expected.lower_rad,
        )
        self.assertEqual(
            entry.effective_max_rad,
            expected.upper_rad,
        )

    def test_unknown_joint_lookup_rejected(self):
        db = validate_calibration_data(
            make_calibration_data()
        )
        table = build_calibration_table(
            db,
            make_limits(),
        )

        with self.assertRaises(CalibrationTableError):
            table.joint("not_a_joint")

    def test_unknown_address_lookup_rejected(self):
        db = validate_calibration_data(
            make_calibration_data()
        )
        table = build_calibration_table(
            db,
            make_limits(),
        )

        with self.assertRaises(CalibrationTableError):
            table.address(0, 99)

    def test_mapping_proxy_rejects_mutation(self):
        db = validate_calibration_data(
            make_calibration_data()
        )
        table = build_calibration_table(
            db,
            make_limits(),
        )

        with self.assertRaises(TypeError):
            table.by_joint["bad"] = table.entries[0]

    def test_missing_limit_joint_rejected(self):
        db = validate_calibration_data(
            make_calibration_data()
        )
        limits = make_limits()
        del limits[COMMAND_JOINTS[-1]]

        with self.assertRaises(CalibrationTableError):
            build_calibration_table(
                db,
                limits,
            )

    def test_validator_rejects_duplicate_address_before_table(self):
        data = make_calibration_data()

        for joint in COMMAND_JOINTS[:2]:
            data["joints"][joint]["can_number"] = 0
            data["joints"][joint]["motor_id"] = 7

        with self.assertRaises(CalibrationValidationError):
            validate_calibration_data(data)


if __name__ == "__main__":
    unittest.main(verbosity=2)
