#!/usr/bin/env python3

from __future__ import annotations

import shutil
import sys
from datetime import datetime
from pathlib import Path

WORKSPACE = (
    Path.home()
    / "robot_project"
    / "humanoid_robot"
    / "ros2_ws"
)

XACRO_FILE = (
    WORKSPACE
    / "src"
    / "humanoid_gazebo"
    / "urdf"
    / "humanoid_mobile_base.urdf.xacro"
)

REQUIRED_CLOSING_TAG = "</robot>"

DUPLICATE_MARKERS = (
    '<link name="imu_link">',
    'name="base_to_imu_joint"',
    'name="simulated_imu"',
    "libgazebo_ros_imu_sensor.so",
)

IMU_BLOCK = r'''

  <!-- ========================================================== -->
  <!-- Layer 06-08.65: simulated IMU                              -->
  <!-- ========================================================== -->

  <!--
    The IMU frame is rigidly mounted near the center of the robot.

    In the final humanoid robot, this frame will later be moved to
    the physical torso IMU mounting location while keeping the same
    ROS frame and topic interface.
  -->
  <link name="imu_link">

    <visual name="imu_visual">
      <origin xyz="0 0 0" rpy="0 0 0"/>

      <geometry>
        <box size="0.050 0.040 0.020"/>
      </geometry>

      <material name="lidar_copper_ring"/>
    </visual>

    <inertial>
      <origin xyz="0 0 0" rpy="0 0 0"/>

      <mass value="0.050"/>

      <inertia
        ixx="8.333333e-06"
        ixy="0.0"
        ixz="0.0"
        iyy="1.208333e-05"
        iyz="0.0"
        izz="1.708333e-05"/>
    </inertial>

  </link>

<!--
    Fixed IMU mounting joint.

    The IMU axes are aligned with base_link:

      IMU X = robot forward
      IMU Y = robot left
      IMU Z = robot upward
  -->
  <joint
    name="base_to_imu_joint"
    type="fixed">

    <parent link="base_link"/>
    <child link="imu_link"/>

    <origin
      xyz="-0.050 0.000 0.020"
      rpy="0.000 0.000 0.000"/>

  </joint>

<!--
    Prevent Gazebo fixed-joint reduction from removing imu_link.

    This preserves imu_link as the frame_id used by the IMU
    sensor_msgs/msg/Imu messages.
  -->
  <gazebo reference="base_to_imu_joint">
    <preserveFixedJoint>true</preserveFixedJoint>
  </gazebo>

<!--
    Gazebo Classic simulated IMU sensor.
  -->
  <gazebo reference="imu_link">

    <material>Gazebo/Orange</material>

    <sensor
      name="simulated_imu"
      type="imu">

      <!-- Sensor pose relative to imu_link -->
      <pose>0 0 0 0 0 0</pose>

      <!-- Keep the sensor enabled while simulation is running -->
      <always_on>true</always_on>

      <!-- IMU has no useful Gazebo ray visualization -->
      <visualize>false</visualize>

      <!-- Publish one hundred IMU samples per simulated second -->
      <update_rate>100.0</update_rate>

      <!--
        Gazebo IMU noise model.

        Angular velocity units:
          radians per second

        Linear acceleration units:
          metres per second squared
      -->
      <imu>

        <angular_velocity>

          <x>
            <noise type="gaussian">
              <mean>0.0</mean>
              <stddev>0.0002</stddev>
              <bias_mean>0.0000075</bias_mean>
              <bias_stddev>0.0000008</bias_stddev>
              <dynamic_bias_stddev>0.0000004</dynamic_bias_stddev>
              <dynamic_bias_correlation_time>1000.0</dynamic_bias_correlation_time>
              <precision>0.0000001</precision>
            </noise>
          </x>

          <y>
            <noise type="gaussian">
              <mean>0.0</mean>
              <stddev>0.0002</stddev>
              <bias_mean>0.0000075</bias_mean>
              <bias_stddev>0.0000008</bias_stddev>
              <dynamic_bias_stddev>0.0000004</dynamic_bias_stddev>
              <dynamic_bias_correlation_time>1000.0</dynamic_bias_correlation_time>
              <precision>0.0000001</precision>
            </noise>
          </y>

          <z>
            <noise type="gaussian">
              <mean>0.0</mean>
              <stddev>0.0002</stddev>
              <bias_mean>0.0000075</bias_mean>
              <bias_stddev>0.0000008</bias_stddev>
              <dynamic_bias_stddev>0.0000004</dynamic_bias_stddev>
              <dynamic_bias_correlation_time>1000.0</dynamic_bias_correlation_time>
              <precision>0.0000001</precision>
            </noise>
          </z>

        </angular_velocity>

<linear_acceleration>

          <x>
            <noise type="gaussian">
              <mean>0.0</mean>
              <stddev>0.017</stddev>
              <bias_mean>0.100</bias_mean>
              <bias_stddev>0.001</bias_stddev>
              <dynamic_bias_stddev>0.001</dynamic_bias_stddev>
              <dynamic_bias_correlation_time>300.0</dynamic_bias_correlation_time>
              <precision>0.001</precision>
            </noise>
          </x>

          <y>
            <noise type="gaussian">
              <mean>0.0</mean>
              <stddev>0.017</stddev>
              <bias_mean>0.100</bias_mean>
              <bias_stddev>0.001</bias_stddev>
              <dynamic_bias_stddev>0.001</dynamic_bias_stddev>
              <dynamic_bias_correlation_time>300.0</dynamic_bias_correlation_time>
              <precision>0.001</precision>
            </noise>
          </y>

          <z>
            <noise type="gaussian">
              <mean>0.0</mean>
              <stddev>0.017</stddev>
              <bias_mean>0.100</bias_mean>
              <bias_stddev>0.001</bias_stddev>
              <dynamic_bias_stddev>0.001</dynamic_bias_stddev>
              <dynamic_bias_correlation_time>300.0</dynamic_bias_correlation_time>
              <precision>0.001</precision>
            </noise>
          </z>

        </linear_acceleration>

      </imu>

<!--
        ROS 2 Gazebo IMU sensor plugin.
      -->
      <plugin
        name="gazebo_ros_imu_sensor"
        filename="libgazebo_ros_imu_sensor.so">

        <ros>

          <!--
            Plugin output is ~/out.

            Section 06-08.66 will formally verify that this
            remapping creates /imu/data.
          -->
          <remapping>~/out:=/imu/data</remapping>

        </ros>

        <!--
          false means orientation is measured relative to the
          Gazebo world reference orientation.
        -->
        <initial_orientation_as_reference>false</initial_orientation_as_reference>

        <!-- sensor_msgs/msg/Imu header.frame_id -->
        <frame_name>imu_link</frame_name>

      </plugin>

    </sensor>

  </gazebo>
'''

def fail(message: str) -> int:
    """Print a failure message and return a nonzero status."""

    print()
    print("[FAIL]")
    print(message)
    print()

    return 1

def main() -> int:
    """Add the complete simulated IMU block to the robot Xacro."""

    print("=" * 72)
    print("Layer 06-08.65 - Add simulated IMU")
    print("=" * 72)
    print(f"Target Xacro: {XACRO_FILE}")
    print()

    if not XACRO_FILE.is_file():
        return fail(
            "The mobile-base Xacro file does not exist:\n"
            f"{XACRO_FILE}"
        )

    original_text = XACRO_FILE.read_text(
        encoding="utf-8"
    )

    for marker in DUPLICATE_MARKERS:
        if marker in original_text:
            return fail(
                "An IMU definition already appears to exist.\n"
                f"Duplicate marker: {marker}\n\n"
                "The Xacro file was not modified."
            )

    closing_tag_count = original_text.count(
        REQUIRED_CLOSING_TAG
    )

    if closing_tag_count != 1:
        return fail(
            "Expected exactly one </robot> closing tag.\n"
            f"Found: {closing_tag_count}\n\n"
            "The Xacro file was not modified."
        )

    timestamp = datetime.now().strftime(
        "%Y%m%d_%H%M%S"
    )

    backup_file = Path(
        f"/tmp/"
        f"humanoid_mobile_base_before_imu_{timestamp}.xacro"
    )

    shutil.copy2(
        XACRO_FILE,
        backup_file,
    )

    updated_text = original_text.replace(
        REQUIRED_CLOSING_TAG,
        IMU_BLOCK + "\n\n" + REQUIRED_CLOSING_TAG,
        1,
    )

    XACRO_FILE.write_text(
        updated_text,
        encoding="utf-8",
    )

    verification_text = XACRO_FILE.read_text(
        encoding="utf-8"
    )

    missing_markers = [
        marker
        for marker in DUPLICATE_MARKERS
        if marker not in verification_text
    ]

    if missing_markers:
        shutil.copy2(
            backup_file,
            XACRO_FILE,
        )

        return fail(
            "Post-write verification failed.\n"
            f"Missing markers: {missing_markers}\n\n"
            "The original Xacro was restored from backup."
        )

    print("[PASS] Existing Xacro read successfully.")
    print(f"[PASS] Backup created: {backup_file}")
    print("[PASS] imu_link added.")
    print("[PASS] base_to_imu_joint added.")
    print("[PASS] simulated_imu sensor added.")
    print("[PASS] Gazebo ROS IMU plugin added.")
    print("[PASS] Future topic remapping set to /imu/data.")
    print()
    print("Layer 06-08.65 IMU insertion completed.")
    print()

    return 0

if __name__ == "__main__":
    sys.exit(main())
