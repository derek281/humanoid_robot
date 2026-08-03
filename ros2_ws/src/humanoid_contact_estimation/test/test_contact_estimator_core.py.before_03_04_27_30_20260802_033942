from __future__ import annotations

from math import pi
from types import SimpleNamespace
import unittest

import numpy as np

from humanoid_control_msgs.msg import ContactState
from humanoid_contact_estimation.contact_state_builder_node import (
    ContactStateBuilderNode,
    Evidence,
    FootMachine,
    FootState,
    FreeFallMachine,
    FreeFallState,
    UrdfKinematics,
    _quaternion_roll_pitch,
    _rotation_speed,
)


class _Parameter:
    def __init__(self, value):
        self.value = value


class _ClassifierHarness:
    def __init__(self) -> None:
        self.values = {
            "contact_position_enter_m": 0.005,
            "release_position_enter_m": 0.020,
            "linear_contact_max_mps": 0.020,
            "linear_release_min_mps": 0.080,
            "angular_contact_max_radps": 0.10,
            "angular_release_min_radps": 0.50,
        }

    def get_parameter(self, name: str) -> _Parameter:
        return _Parameter(self.values[name])


class ContactEstimatorCoreTests(unittest.TestCase):
    def test_contact_persistence_uses_source_time(self) -> None:
        machine = FootMachine()
        contact_ns = 40_000_000
        release_ns = 30_000_000

        machine.update(Evidence.CONTACT, 1_000_000_000, contact_ns, release_ns)
        self.assertEqual(machine.state, FootState.UNKNOWN)
        self.assertEqual(machine.candidate_samples, 1)

        machine.update(Evidence.CONTACT, 1_020_000_000, contact_ns, release_ns)
        self.assertEqual(machine.state, FootState.UNKNOWN)

        machine.update(Evidence.CONTACT, 1_040_000_000, contact_ns, release_ns)
        self.assertEqual(machine.state, FootState.CONTACT)
        self.assertIsNone(machine.candidate)

    def test_duplicate_time_cannot_complete_persistence(self) -> None:
        machine = FootMachine()
        for _ in range(20):
            machine.update(
                Evidence.CONTACT,
                5_000_000_000,
                40_000_000,
                30_000_000,
            )
        self.assertEqual(machine.state, FootState.UNKNOWN)

    def test_ambiguous_clears_candidate_without_changing_state(self) -> None:
        machine = FootMachine()
        machine.update(Evidence.CONTACT, 0, 40_000_000, 30_000_000)
        machine.update(Evidence.AMBIGUOUS, 10_000_000, 40_000_000, 30_000_000)
        self.assertEqual(machine.state, FootState.UNKNOWN)
        self.assertIsNone(machine.candidate)
        self.assertEqual(machine.candidate_samples, 0)

    def test_invalid_evidence_resets_committed_state(self) -> None:
        machine = FootMachine(state=FootState.CONTACT, state_start_ns=1)
        machine.update(Evidence.INVALID, 2, 40_000_000, 30_000_000)
        self.assertEqual(machine.state, FootState.UNKNOWN)
        self.assertIsNone(machine.state_start_ns)

    def test_free_fall_entry_and_exit_persistence(self) -> None:
        machine = FreeFallMachine()
        machine.update(0.2, 0, 2.0, 4.0, 20_000_000, 100_000_000)
        machine.update(0.2, 20_000_000, 2.0, 4.0, 20_000_000, 100_000_000)
        self.assertEqual(machine.state, FreeFallState.CONFIRMED)

        machine.update(9.81, 30_000_000, 2.0, 4.0, 20_000_000, 100_000_000)
        self.assertEqual(machine.state, FreeFallState.EXIT_CANDIDATE)
        machine.update(9.81, 130_000_000, 2.0, 4.0, 20_000_000, 100_000_000)
        self.assertEqual(machine.state, FreeFallState.INACTIVE)

    def test_nonfinite_free_fall_input_is_invalid(self) -> None:
        machine = FreeFallMachine()
        machine.update(float("nan"), 0, 2.0, 4.0, 20_000_000, 100_000_000)
        self.assertEqual(machine.state, FreeFallState.INVALID)

    def test_support_truth_table(self) -> None:
        cases = [
            (FootState.UNKNOWN, FootState.CONTACT, ContactState.SUPPORT_UNKNOWN, False),
            (FootState.CONTACT, FootState.UNKNOWN, ContactState.SUPPORT_UNKNOWN, False),
            (FootState.CONTACT, FootState.CONTACT, ContactState.SUPPORT_DOUBLE, True),
            (FootState.CONTACT, FootState.RELEASED, ContactState.SUPPORT_LEFT, True),
            (FootState.RELEASED, FootState.CONTACT, ContactState.SUPPORT_RIGHT, True),
            (FootState.RELEASED, FootState.RELEASED, ContactState.SUPPORT_FLIGHT, True),
        ]

        for left, right, expected_mode, expected_valid in cases:
            with self.subTest(left=left, right=right):
                harness = SimpleNamespace(
                    _left=SimpleNamespace(state=left),
                    _right=SimpleNamespace(state=right),
                )
                mode, valid = ContactStateBuilderNode._support_mode(harness)
                self.assertEqual(mode, expected_mode)
                self.assertEqual(valid, expected_valid)

    def test_classification_hysteresis(self) -> None:
        harness = _ClassifierHarness()
        classify = ContactStateBuilderNode._classify_foot

        self.assertEqual(classify(harness, 0.001, 0.005, 0.02), Evidence.CONTACT)
        self.assertEqual(classify(harness, 0.030, 0.000, 0.00), Evidence.RELEASE)
        self.assertEqual(classify(harness, 0.010, 0.000, 0.00), Evidence.AMBIGUOUS)
        self.assertEqual(classify(harness, None, 0.000, 0.00), Evidence.AMBIGUOUS)
        self.assertEqual(classify(harness, float("nan"), 0.0, 0.0), Evidence.INVALID)

    def test_invalid_threshold_order_fails_closed(self) -> None:
        harness = _ClassifierHarness()
        harness.values["contact_position_enter_m"] = 0.030
        self.assertEqual(
            ContactStateBuilderNode._classify_foot(harness, 0.0, 0.0, 0.0),
            Evidence.INVALID,
        )

    def test_quaternion_roll_pitch(self) -> None:
        half = pi / 8.0
        quaternion = SimpleNamespace(
            x=np.sin(half),
            y=0.0,
            z=0.0,
            w=np.cos(half),
        )
        roll, pitch = _quaternion_roll_pitch(quaternion)
        self.assertAlmostEqual(roll, pi / 4.0, places=7)
        self.assertAlmostEqual(pitch, 0.0, places=7)

    def test_rotation_speed(self) -> None:
        previous = np.eye(3)
        angle = 0.2
        current = np.array(
            [
                [np.cos(angle), -np.sin(angle), 0.0],
                [np.sin(angle), np.cos(angle), 0.0],
                [0.0, 0.0, 1.0],
            ]
        )
        self.assertAlmostEqual(_rotation_speed(previous, current, 0.1), 2.0, places=7)

    def test_urdf_fk(self) -> None:
        urdf = """
        <robot name="test">
          <link name="root"/>
          <link name="left"/>
          <link name="right"/>
          <joint name="left_joint" type="prismatic">
            <parent link="root"/>
            <child link="left"/>
            <origin xyz="0 0 -1" rpy="0 0 0"/>
            <axis xyz="0 0 1"/>
          </joint>
          <joint name="right_joint" type="fixed">
            <parent link="root"/>
            <child link="right"/>
            <origin xyz="0 0 -1" rpy="0 0 0"/>
          </joint>
        </robot>
        """
        model = UrdfKinematics(urdf, "root", "left", "right")
        left, right = model.sole_transforms({"left_joint": 0.25})
        self.assertTrue(np.allclose(left[:3, 3], [0.0, 0.0, -0.75]))
        self.assertTrue(np.allclose(right[:3, 3], [0.0, 0.0, -1.0]))


if __name__ == "__main__":
    unittest.main(verbosity=2)
