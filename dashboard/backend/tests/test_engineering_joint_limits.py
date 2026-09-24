from __future__ import annotations

import math
import tempfile
import unittest
from pathlib import Path

import yaml

from app.calibration_yaml_validator import COMMAND_JOINTS
from app.engineering_joint_limits import (
    EffectiveJointLimit,
    EngineeringJointLimit,
    EngineeringLimitError,
    compute_effective_limit,
    extract_engineering_limits_from_config_data,
    load_engineering_joint_limits,
)


def make_list_config():
    return {
        "joints": [
            {
                "joint_name": name,
                "reference_position_min_rad": -1.0 - index * 0.01,
                "reference_position_max_rad": 1.0 + index * 0.01,
            }
            for index, name in enumerate(COMMAND_JOINTS)
        ]
    }


def make_mapping_config():
    return {
        "joint_map": {
            name: {
                "reference_position_min_rad": -1.0 - index * 0.01,
                "reference_position_max_rad": 1.0 + index * 0.01,
            }
            for index, name in enumerate(COMMAND_JOINTS)
        }
    }


class EngineeringJointLimitConfigTest(unittest.TestCase):
    def test_list_record_shape(self):
        limits = extract_engineering_limits_from_config_data(
            make_list_config()
        )
        self.assertEqual(tuple(limits.keys()), COMMAND_JOINTS)
        self.assertEqual(len(limits), 23)

    def test_mapping_record_shape(self):
        limits = extract_engineering_limits_from_config_data(
            make_mapping_config()
        )
        self.assertEqual(tuple(limits.keys()), COMMAND_JOINTS)
        self.assertEqual(len(limits), 23)

    def test_missing_joint_rejected(self):
        data = make_list_config()
        data["joints"].pop()

        with self.assertRaises(EngineeringLimitError):
            extract_engineering_limits_from_config_data(data)

    def test_duplicate_record_rejected(self):
        data = make_list_config()
        data["duplicate"] = dict(data["joints"][0])

        with self.assertRaises(EngineeringLimitError):
            extract_engineering_limits_from_config_data(data)

    def test_missing_min_rejected(self):
        data = make_list_config()
        del data["joints"][0]["reference_position_min_rad"]

        with self.assertRaises(EngineeringLimitError):
            extract_engineering_limits_from_config_data(data)

    def test_missing_max_rejected(self):
        data = make_list_config()
        del data["joints"][0]["reference_position_max_rad"]

        with self.assertRaises(EngineeringLimitError):
            extract_engineering_limits_from_config_data(data)

    def test_nonfinite_rejected(self):
        data = make_list_config()
        data["joints"][0]["reference_position_min_rad"] = math.nan

        with self.assertRaises(EngineeringLimitError):
            extract_engineering_limits_from_config_data(data)

    def test_bool_rejected_as_number(self):
        data = make_list_config()
        data["joints"][0]["reference_position_min_rad"] = False

        with self.assertRaises(EngineeringLimitError):
            extract_engineering_limits_from_config_data(data)

    def test_reversed_range_rejected(self):
        data = make_list_config()
        data["joints"][0]["reference_position_min_rad"] = 2.0
        data["joints"][0]["reference_position_max_rad"] = 1.0

        with self.assertRaises(EngineeringLimitError):
            extract_engineering_limits_from_config_data(data)

    def test_yaml_file_loader(self):
        data = make_list_config()

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "asimov_v1_joint_map.yaml"
            path.write_text(yaml.safe_dump(data, sort_keys=False))

            limits = load_engineering_joint_limits(path)

        self.assertEqual(len(limits), 23)

    def test_no_calibrated_limits_preserves_original(self):
        engineering = EngineeringJointLimit(-2.0, 2.0)

        effective = compute_effective_limit(
            engineering,
            None,
            None,
        )

        self.assertEqual(
            effective,
            EffectiveJointLimit(-2.0, 2.0),
        )

    def test_calibrated_limits_narrow(self):
        engineering = EngineeringJointLimit(-2.0, 2.0)

        effective = compute_effective_limit(
            engineering,
            -1.0,
            1.25,
        )

        self.assertEqual(
            effective,
            EffectiveJointLimit(-1.0, 1.25),
        )

    def test_calibrated_limits_cannot_expand(self):
        engineering = EngineeringJointLimit(-2.0, 2.0)

        effective = compute_effective_limit(
            engineering,
            -10.0,
            10.0,
        )

        self.assertEqual(
            effective,
            EffectiveJointLimit(-2.0, 2.0),
        )

    def test_nonoverlap_rejected(self):
        engineering = EngineeringJointLimit(-2.0, 2.0)

        with self.assertRaises(EngineeringLimitError):
            compute_effective_limit(
                engineering,
                3.0,
                4.0,
            )

    def test_half_calibrated_pair_rejected(self):
        engineering = EngineeringJointLimit(-2.0, 2.0)

        with self.assertRaises(EngineeringLimitError):
            compute_effective_limit(
                engineering,
                -1.0,
                None,
            )


if __name__ == "__main__":
    unittest.main(verbosity=2)
