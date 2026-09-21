from __future__ import annotations

import copy
import math
import unittest

from app.calibration_yaml_validator import (
    COMMAND_JOINTS,
    CalibrationValidationError,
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


class CalibrationYamlValidatorTest(unittest.TestCase):
    def assert_invalid(self, data):
        with self.assertRaises(CalibrationValidationError):
            validate_calibration_data(data)

    def test_valid_bootstrap(self):
        db = validate_calibration_data(make_valid_bootstrap())
        self.assertEqual(len(db.joints), 23)
        self.assertEqual(db.mapped_count(), 0)
        self.assertEqual(db.calibrated_count(), 0)

    def test_missing_joint_rejected(self):
        data = make_valid_bootstrap()
        del data["joints"][COMMAND_JOINTS[-1]]
        self.assert_invalid(data)

    def test_extra_joint_rejected(self):
        data = make_valid_bootstrap()
        data["joints"]["left_wrist_yaw_joint"] = copy.deepcopy(
            data["joints"][COMMAND_JOINTS[0]]
        )
        self.assert_invalid(data)

    def test_wrong_joint_order_rejected(self):
        data = make_valid_bootstrap()
        items = list(data["joints"].items())
        items[0], items[1] = items[1], items[0]
        data["joints"] = dict(items)
        self.assert_invalid(data)

    def test_extra_record_field_rejected(self):
        data = make_valid_bootstrap()
        data["joints"][COMMAND_JOINTS[0]]["unexpected"] = 1
        self.assert_invalid(data)

    def test_transient_field_rejected(self):
        data = make_valid_bootstrap()
        data["joints"][COMMAND_JOINTS[0]]["raw_position_rad"] = 1.0
        self.assert_invalid(data)

    def test_half_mapping_rejected(self):
        data = make_valid_bootstrap()
        rec = data["joints"][COMMAND_JOINTS[0]]
        rec["can_number"] = 0
        rec["motor_id"] = None
        self.assert_invalid(data)

    def test_duplicate_address_rejected(self):
        data = make_valid_bootstrap()
        for joint in COMMAND_JOINTS[:2]:
            rec = data["joints"][joint]
            rec["can_number"] = 0
            rec["motor_id"] = 7
        self.assert_invalid(data)

    def test_invalid_can_number_rejected(self):
        data = make_valid_bootstrap()
        rec = data["joints"][COMMAND_JOINTS[0]]
        rec["can_number"] = 2
        rec["motor_id"] = 1
        self.assert_invalid(data)

    def test_bool_is_not_valid_integer_address(self):
        data = make_valid_bootstrap()
        rec = data["joints"][COMMAND_JOINTS[0]]
        rec["can_number"] = True
        rec["motor_id"] = 1
        self.assert_invalid(data)

    def test_invalid_direction_rejected(self):
        data = make_valid_bootstrap()
        data["joints"][COMMAND_JOINTS[0]]["direction"] = 0
        self.assert_invalid(data)

    def test_nonfinite_adjust_rejected(self):
        data = make_valid_bootstrap()
        data["joints"][COMMAND_JOINTS[0]]["adjust_rad"] = math.nan
        self.assert_invalid(data)

    def test_one_sided_limits_rejected(self):
        data = make_valid_bootstrap()
        rec = data["joints"][COMMAND_JOINTS[0]]
        rec["calibrated_limit_min_rad"] = -1.0
        rec["calibrated_limit_max_rad"] = None
        self.assert_invalid(data)

    def test_reversed_limits_rejected(self):
        data = make_valid_bootstrap()
        rec = data["joints"][COMMAND_JOINTS[0]]
        rec["calibrated_limit_min_rad"] = 1.0
        rec["calibrated_limit_max_rad"] = -1.0
        self.assert_invalid(data)

    def test_calibrated_unmapped_rejected(self):
        data = make_valid_bootstrap()
        data["joints"][COMMAND_JOINTS[0]]["calibrated"] = True
        self.assert_invalid(data)

    def test_calibrated_without_calibrated_limits_is_valid(self):
        data = make_valid_bootstrap()
        rec = data["joints"][COMMAND_JOINTS[0]]
        rec["can_number"] = 0
        rec["motor_id"] = 7
        rec["direction"] = -1
        rec["adjust_rad"] = 0.25
        rec["calibrated"] = True

        db = validate_calibration_data(data)

        validated = db.joints[COMMAND_JOINTS[0]]
        self.assertTrue(validated.calibrated)
        self.assertFalse(validated.calibrated_limits_configured)

    def test_valid_two_bus_unique_mapping(self):
        data = make_valid_bootstrap()

        for index, joint in enumerate(COMMAND_JOINTS):
            rec = data["joints"][joint]
            rec["can_number"] = 0 if index < 12 else 1
            rec["motor_id"] = index + 1

        db = validate_calibration_data(data)
        self.assertEqual(db.mapped_count(), 23)


if __name__ == "__main__":
    unittest.main(verbosity=2)
