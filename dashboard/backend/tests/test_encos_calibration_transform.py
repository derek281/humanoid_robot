from __future__ import annotations

import copy
import math
import unittest

from app.calibration_yaml_validator import (
    COMMAND_JOINTS,
    validate_calibration_data,
)
from app.encos_calibration_table import (
    build_calibration_table,
)
from app.encos_calibration_transform import (
    CalibrationTransformError,
    calibrate_joint_state,
    calibrate_position,
    calibrate_state_by_joint,
    calibrate_state_vectors,
    calibrate_velocity,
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
            lower_rad=-10.0,
            upper_rad=10.0,
        )
        for joint in COMMAND_JOINTS
    }


def make_table(data=None):
    if data is None:
        data = make_calibration_data()

    database = validate_calibration_data(data)

    return build_calibration_table(
        database,
        make_limits(),
    )


class EncosCalibrationTransformTest(unittest.TestCase):
    def test_positive_direction_position(self):
        table = make_table()
        entry = table.entries[0]

        self.assertAlmostEqual(
            calibrate_position(entry, 0.75),
            0.75,
        )

    def test_positive_direction_position_with_adjust(self):
        data = make_calibration_data()
        rec = data["joints"][COMMAND_JOINTS[0]]
        rec["adjust_rad"] = 0.25

        table = make_table(data)
        entry = table.entries[0]

        self.assertAlmostEqual(
            calibrate_position(entry, 0.75),
            1.00,
        )

    def test_negative_direction_position_with_adjust(self):
        data = make_calibration_data()
        rec = data["joints"][COMMAND_JOINTS[0]]
        rec["direction"] = -1
        rec["adjust_rad"] = 0.25

        table = make_table(data)
        entry = table.entries[0]

        self.assertAlmostEqual(
            calibrate_position(entry, 0.75),
            -0.50,
        )

    def test_positive_direction_velocity(self):
        table = make_table()
        entry = table.entries[0]

        self.assertAlmostEqual(
            calibrate_velocity(entry, 0.40),
            0.40,
        )

    def test_negative_direction_velocity(self):
        data = make_calibration_data()
        rec = data["joints"][COMMAND_JOINTS[0]]
        rec["direction"] = -1
        rec["adjust_rad"] = 123.456

        table = make_table(data)
        entry = table.entries[0]

        self.assertAlmostEqual(
            calibrate_velocity(entry, 0.40),
            -0.40,
        )

    def test_adjustment_never_affects_velocity(self):
        base = make_calibration_data()

        data_a = copy.deepcopy(base)
        data_b = copy.deepcopy(base)

        joint = COMMAND_JOINTS[0]

        data_a["joints"][joint]["direction"] = -1
        data_b["joints"][joint]["direction"] = -1

        data_a["joints"][joint]["adjust_rad"] = -1000.0
        data_b["joints"][joint]["adjust_rad"] = 1000.0

        entry_a = make_table(data_a).entries[0]
        entry_b = make_table(data_b).entries[0]

        velocity_a = calibrate_velocity(entry_a, 0.75)
        velocity_b = calibrate_velocity(entry_b, 0.75)

        self.assertEqual(velocity_a, -0.75)
        self.assertEqual(velocity_b, -0.75)
        self.assertEqual(velocity_a, velocity_b)

    def test_joint_state_keeps_raw_and_calibrated_values(self):
        data = make_calibration_data()
        joint = COMMAND_JOINTS[0]

        data["joints"][joint]["direction"] = -1
        data["joints"][joint]["adjust_rad"] = 0.5

        entry = make_table(data).entries[0]

        state = calibrate_joint_state(
            entry,
            raw_position_rad=0.25,
            raw_velocity_rad_s=-0.50,
        )

        self.assertEqual(state.joint_name, joint)
        self.assertEqual(state.raw_position_rad, 0.25)
        self.assertEqual(state.raw_velocity_rad_s, -0.50)
        self.assertEqual(state.position_rad, 0.25)
        self.assertEqual(state.velocity_rad_s, 0.50)

    def test_zero_raw_position_can_map_to_adjustment(self):
        data = make_calibration_data()
        joint = COMMAND_JOINTS[0]
        data["joints"][joint]["adjust_rad"] = 1.25

        entry = make_table(data).entries[0]

        self.assertEqual(
            calibrate_position(entry, 0.0),
            1.25,
        )

    def test_vector_transform_preserves_canonical_order(self):
        data = make_calibration_data()

        data["joints"][COMMAND_JOINTS[0]]["direction"] = -1
        data["joints"][COMMAND_JOINTS[0]]["adjust_rad"] = 0.5

        table = make_table(data)

        positions = tuple(float(i) for i in range(23))
        velocities = tuple(float(i) * 0.1 for i in range(23))

        q, v = calibrate_state_vectors(
            table,
            positions,
            velocities,
        )

        self.assertEqual(len(q), 23)
        self.assertEqual(len(v), 23)
        self.assertEqual(q[0], 0.5)
        self.assertEqual(v[0], 0.0)
        self.assertEqual(q[1], 1.0)
        self.assertEqual(v[1], 0.1)

    def test_mapping_transform_requires_exact_23_joint_contract(self):
        table = make_table()

        raw = {
            entry.joint_name: (0.0, 0.0)
            for entry in table.entries
        }

        raw.pop(COMMAND_JOINTS[-1])

        with self.assertRaises(CalibrationTransformError):
            calibrate_state_by_joint(table, raw)

    def test_mapping_transform_returns_canonical_order(self):
        table = make_table()

        raw = {
            entry.joint_name: (
                float(entry.index),
                float(entry.index) * 0.1,
            )
            for entry in reversed(table.entries)
        }

        states = calibrate_state_by_joint(
            table,
            raw,
        )

        self.assertEqual(
            tuple(state.joint_name for state in states),
            COMMAND_JOINTS,
        )

    def test_position_nan_rejected(self):
        entry = make_table().entries[0]

        with self.assertRaises(CalibrationTransformError):
            calibrate_position(entry, math.nan)

    def test_position_inf_rejected(self):
        entry = make_table().entries[0]

        with self.assertRaises(CalibrationTransformError):
            calibrate_position(entry, math.inf)

    def test_velocity_nan_rejected(self):
        entry = make_table().entries[0]

        with self.assertRaises(CalibrationTransformError):
            calibrate_velocity(entry, math.nan)

    def test_position_vector_length_rejected(self):
        table = make_table()

        with self.assertRaises(CalibrationTransformError):
            calibrate_state_vectors(
                table,
                [0.0] * 22,
                [0.0] * 23,
            )

    def test_velocity_vector_length_rejected(self):
        table = make_table()

        with self.assertRaises(CalibrationTransformError):
            calibrate_state_vectors(
                table,
                [0.0] * 23,
                [0.0] * 22,
            )


if __name__ == "__main__":
    unittest.main(verbosity=2)
