"""Service-level persistence regression; uses a private ROS domain and temporary files."""
import hashlib
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import time
import unittest

# No test services or calibration samples are sent to the robot's domain.
os.environ["ROS_DOMAIN_ID"] = "179"
os.environ["ROS_LOCALHOST_ONLY"] = "1"
import rclpy
from rclpy.qos import QoSProfile, DurabilityPolicy
from encos_calibration_msgs.msg import CalibrationDatabaseState
from encos_calibration_msgs.srv import (
    ApplyCalibrationStep, EndCalibrationSession, GetCalibrationDatabase,
    SaveCalibrationDatabase, StartCalibrationSession,
)
import yaml

EXECUTABLE = sys.argv.pop(1)
ZERO = 0.649843215942383


class PersistentDatabaseTest(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory(prefix="encos_persistence_")
        self.path = Path(self.directory.name) / "config" / "database.yaml"
        self.process = None
        self.log_path = Path(self.directory.name) / "runtime.log"
        rclpy.init()
        self.node = rclpy.create_node("persistent_database_test")
        self.snapshots = []
        self.subscription = self.node.create_subscription(
            CalibrationDatabaseState, "/humanoid/calibration/database",
            self.snapshots.append,
            QoSProfile(depth=10, durability=DurabilityPolicy.TRANSIENT_LOCAL))

    def tearDown(self):
        self.stop()
        self.node.destroy_node()
        rclpy.shutdown()
        self.directory.cleanup()

    def start(self):
        self.log = self.log_path.open("a")
        self.process = subprocess.Popen([
            EXECUTABLE, "--ros-args", "-p", f"calibration_database_path:={self.path}"],
            stdout=self.log, stderr=subprocess.STDOUT)
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            self.assertIsNone(self.process.poll(), self.log_path.read_text())
            if any("calibration_runtime_node" in name for name in self.node.get_node_names()):
                break
            rclpy.spin_once(self.node, timeout_sec=0.1)
        return self.database()

    def stop(self):
        if self.process is not None:
            self.process.send_signal(signal.SIGINT)
            try:
                self.process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait()
            self.process = None
            self.log.close()
            # Drain old heartbeat/discovery data before restarting the same service names.
            deadline = time.monotonic() + 0.6
            while time.monotonic() < deadline:
                rclpy.spin_once(self.node, timeout_sec=0.1)
            self.snapshots.clear()

    def call(self, service, suffix, **values):
        client = self.node.create_client(service, "/humanoid/calibration/" + suffix)
        try:
            self.assertTrue(client.wait_for_service(timeout_sec=10), suffix)
            future = client.call_async(service.Request(**values))
            rclpy.spin_until_future_complete(self.node, future, timeout_sec=10)
            self.assertTrue(future.done(), suffix + " timed out")
            return future.result()
        finally:
            self.node.destroy_client(client)

    def database(self):
        response = self.call(GetCalibrationDatabase, "get_database")
        self.assertTrue(response.success)
        self.assertEqual(response.database.database_type, "persistent_runtime_calibration")
        self.assertEqual(len(response.database.joints), 23)
        return response.database

    def knee(self, database):
        return next(joint for joint in database.joints if joint.joint_name == "left_knee_joint")

    def session(self):
        response = self.call(StartCalibrationSession, "session/start",
                             requested_mode="VIRTUAL", requested_joint="left_knee_joint")
        self.assertTrue(response.success, response.message)
        return response.session_id

    def step(self, session, operation, **values):
        return self.call(ApplyCalibrationStep, "apply_step", session_id=session,
                         joint_name="left_knee_joint", operation=operation, **values)

    def direction(self, session):
        return self.step(session, "CALIBRATE_DIRECTION",
                         ros_reference_deltas=[0.05, 0.04, -0.05],
                         motor_position_deltas=[0.04, 0.03, -0.04])

    def zero(self, session, value):
        return self.step(session, "CALIBRATE_ZERO", measured_motor_position_known=True,
                         measured_motor_position_rad=value, desired_ros_reference_known=True,
                         desired_ros_reference_rad=0.0)

    def test_restart_rezero_save_and_heartbeat(self):
        database = self.start()
        self.assertEqual(database.mapped_joint_count, 23)
        self.assertEqual(self.knee(database).calibration_state, "MAPPED")
        self.assertFalse(self.knee(database).direction_sign_known)
        self.assertTrue(self.path.parent.is_dir())
        session = self.session()
        self.assertTrue(self.direction(session).accepted)
        self.assertTrue(self.path.is_file())
        self.stop()
        database = self.start()
        self.assertEqual(database.direction_calibrated_joint_count, 1)
        self.assertEqual(self.knee(database).calibration_state, "DIRECTION_CALIBRATED")
        session = self.session()
        result = self.zero(session, ZERO)
        self.assertTrue(result.accepted, result.message)
        self.stop()
        database = self.start()
        record = self.knee(database)
        self.assertEqual(record.calibration_state, "ZERO_CALIBRATED")
        self.assertTrue(record.direction_sign_known)
        self.assertEqual(record.direction_sign, 1)
        self.assertTrue(record.encoder_zero_known)
        self.assertEqual(record.encoder_zero, ZERO)
        self.assertTrue(record.ros_zero_known)
        self.assertEqual(record.ros_zero, 0.0)
        self.assertTrue(record.zero_offset_known)
        self.assertEqual(record.zero_offset, -ZERO)
        self.assertFalse(record.hardware_verified)
        self.assertEqual(database.zero_calibrated_joint_count, 1)
        self.assertEqual(database.sha256, hashlib.sha256(self.path.read_bytes()).hexdigest())
        deadline = time.monotonic() + 2
        while len(self.snapshots) < 2 and time.monotonic() < deadline:
            rclpy.spin_once(self.node, timeout_sec=0.1)
        self.assertGreaterEqual(len(self.snapshots), 2)
        self.assertEqual(self.knee(self.snapshots[-1]).encoder_zero, ZERO)
        session = self.session()
        result = self.zero(session, 0.7)
        self.assertTrue(result.accepted, result.message)
        self.assertEqual(result.joint_record.encoder_zero, 0.7)
        result = self.zero(session, float("nan"))
        self.assertFalse(result.accepted)
        self.assertEqual(self.knee(self.database()).encoder_zero, 0.7)
        result = self.zero(session, ZERO)
        self.assertTrue(result.accepted, result.message)
        before = self.path.read_bytes()
        denied = self.call(SaveCalibrationDatabase, "save", session_id="foreign_session")
        self.assertFalse(denied.success)
        self.assertEqual(self.path.read_bytes(), before)
        saved = self.call(SaveCalibrationDatabase, "save", session_id=session)
        self.assertTrue(saved.success, saved.message)
        self.assertEqual(saved.database_path, str(self.path))
        self.assertEqual(saved.sha256, hashlib.sha256(self.path.read_bytes()).hexdigest())
        # Make the session dirty again and exercise save-before-close.
        self.assertTrue(self.zero(session, ZERO).accepted)
        ended = self.call(EndCalibrationSession, "session/end", session_id=session,
                          save_before_close=True)
        self.assertTrue(ended.success, ended.message)
        self.assertTrue(ended.saved)
        self.assertEqual(ended.final_state, "IDLE")
        self.stop()
        self.assertEqual(self.knee(self.start()).encoder_zero, ZERO)
        self.assertIn("Loaded persistent ENCOS calibration database", self.log_path.read_text())
        self.assertIn("Saved ENCOS calibration database", self.log_path.read_text())
        print("Verified restart: direction=1, encoder_zero=" + str(ZERO) + ", state=ZERO_CALIBRATED")

    def test_operator_selected_direction_and_zero(self):
        self.start()
        session = self.session()
        def selected(direction, raw=0.25):
            return self.step(session, "SET_DIRECTION_AND_ZERO",
                             ros_reference_deltas=[float(direction)],
                             measured_motor_position_known=True, measured_motor_position_rad=raw,
                             desired_ros_reference_known=True, desired_ros_reference_rad=0.0)
        for sign in (1, -1, 1):
            response = selected(sign)
            self.assertTrue(response.accepted, response.message)
            self.assertEqual(response.joint_record.direction_sign, sign)
            self.assertEqual(response.joint_record.zero_offset, -sign * 0.25)
            self.assertEqual(response.current_state, "ZERO_CALIBRATED")
            self.assertFalse(response.joint_record.hardware_verified)
        before = self.path.read_bytes()
        for sign in (0, 2, float("nan")):
            self.assertFalse(selected(sign).accepted)
            self.assertEqual(before, self.path.read_bytes())
        self.assertFalse(selected(-1, float("nan")).accepted)
        self.assertEqual(self.knee(self.database()).direction_sign, 1)
        self.path.unlink()
        self.path.mkdir()
        self.assertFalse(selected(-1).accepted)
        self.assertEqual(self.knee(self.database()).direction_sign, 1)
        self.path.rmdir()
        self.path.write_bytes(before)
        self.stop()
        record = self.knee(self.start())
        self.assertEqual(record.direction_sign, 1)
        self.assertEqual(record.zero_offset, -0.25)

    def test_dashboard_helper_selected_direction(self):
        self.start()
        helper = Path(__file__).resolve().parents[4] / "dashboard/backend/app/encos_calibration_runtime_client.py"
        for sign in (1, -1):
            completed = subprocess.run([
                sys.executable, str(helper), "set-zero", "--joint", "left_hip_yaw_joint",
                "--raw-position-rad", "0.25", "--direction", str(sign)],
                capture_output=True, text=True, timeout=25)
            self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)
            result = json.loads(completed.stdout.strip().splitlines()[-1])
            self.assertEqual(result["direction_sign"], sign)
            self.assertEqual(result["zero_offset"], -sign * 0.25)
            self.assertEqual(result["calibration_state"], "ZERO_CALIBRATED")
            self.assertTrue(result["session_end"]["success"])
        self.stop()
        database = self.start()
        record = next(j for j in database.joints if j.joint_name == "left_hip_yaw_joint")
        self.assertEqual(record.direction_sign, -1)
        self.assertEqual(record.zero_offset, 0.25)

    def test_load_failure_is_all_or_nothing(self):
        self.start()
        session = self.session()
        self.assertTrue(self.direction(session).accepted)
        self.assertTrue(self.zero(session, ZERO).accepted)
        self.stop()
        valid = yaml.safe_load(self.path.read_text())
        cases = []
        cases.append("not: [valid yaml")
        incomplete = dict(valid, joints=valid["joints"][:-1])
        cases.append(yaml.safe_dump(incomplete))
        duplicate = dict(valid, joints=valid["joints"][:-1] + [valid["joints"][0]])
        cases.append(yaml.safe_dump(duplicate))
        invalid = yaml.safe_load(yaml.safe_dump(valid))
        invalid["joints"][-1]["calibration_state"] = "BROKEN"
        cases.append(yaml.safe_dump(invalid))
        invalid = yaml.safe_load(yaml.safe_dump(valid))
        invalid["joints"][-1]["motor_id"] = 99
        cases.append(yaml.safe_dump(invalid))
        invalid = yaml.safe_load(yaml.safe_dump(valid))
        next(j for j in invalid["joints"] if j["joint_name"] == "left_knee_joint")["encoder_zero"] = float("nan")
        cases.append(yaml.safe_dump(invalid))
        for content in cases:
            with self.subTest(content=content[:50]):
                self.path.write_text(content)
                database = self.start()
                self.assertEqual(database.direction_calibrated_joint_count, 0)
                self.assertEqual(database.zero_calibrated_joint_count, 0)
                self.assertTrue(all(j.calibration_state == "MAPPED" for j in database.joints))
                self.assertEqual(self.path.read_text(), content)
                self.stop()
        self.assertIn("Failed to load calibration database, using bootstrap identity",
                      self.log_path.read_text())

    def test_save_failure_rolls_back_mutation(self):
        self.start()
        session = self.session()
        # A directory at the file path forces atomic rename to fail even as root.
        self.path.mkdir()
        response = self.direction(session)
        self.assertFalse(response.accepted)
        self.assertIn("rolled back", response.message)
        self.assertEqual(self.knee(self.database()).calibration_state, "MAPPED")
        self.assertFalse(self.knee(self.database()).direction_sign_known)
        self.assertFalse(list(self.path.parent.glob("*.tmp.*")))
        saved = self.call(SaveCalibrationDatabase, "save", session_id=session)
        self.assertFalse(saved.success)
        self.path.rmdir()
        self.assertTrue(self.direction(session).accepted)
        self.assertTrue(self.zero(session, ZERO).accepted)
        saved_bytes = self.path.read_bytes()
        self.path.unlink()
        self.path.mkdir()
        response = self.zero(session, 0.9)
        self.assertFalse(response.accepted)
        self.assertEqual(self.knee(self.database()).encoder_zero, ZERO)
        ended = self.call(EndCalibrationSession, "session/end", session_id=session,
                          save_before_close=True)
        self.assertFalse(ended.success)
        self.assertFalse(ended.saved)
        self.assertEqual(ended.final_state, "ACTIVE")
        self.path.rmdir()
        self.path.write_bytes(saved_bytes)
        ended = self.call(EndCalibrationSession, "session/end", session_id=session,
                          save_before_close=True)
        self.assertTrue(ended.success)
        self.assertTrue(ended.saved)


if __name__ == "__main__":
    unittest.main(verbosity=2)
