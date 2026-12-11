#!/usr/bin/env python3
"""Convert MuJoCo hinge positions to the canonical URDF joint coordinates."""

import json
import math
from pathlib import Path

from ament_index_python.packages import get_package_share_directory
import rclpy
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import JointState


class MujocoJointStateReference(Node):
    """Republish the measured joint state relative to the model's reference pose."""

    def __init__(self):
        """Load the same joint references used to generate the canonical URDF."""
        super().__init__('mujoco_joint_state_reference')
        description = Path(get_package_share_directory('humanoid_description'))
        contract_file = description / 'config' / 'asimov_urdf_joint_frame_contract.json'
        contract = json.loads(contract_file.read_text())
        self.references = {
            joint['joint_name']: joint['reference_position_rad']['value_rad']
            for joint in contract['joints']
        }
        self.publisher = self.create_publisher(JointState, 'joint_states_relative', 10)
        self.create_subscription(
            JointState, 'joint_states_absolute', self.publish_relative, qos_profile_sensor_data,
        )

    def publish_relative(self, message):
        """Offset positions while retaining the acquisition stamp and derivatives."""
        if (
            len(message.name) != len(message.position)
            or not all(map(math.isfinite, message.position))
        ):
            return
        message.position = [
            position - self.references.get(name, 0.0)
            for name, position in zip(message.name, message.position)
        ]
        self.publisher.publish(message)


def main():
    """Run the read-only adapter."""
    rclpy.init()
    node = MujocoJointStateReference()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == '__main__':
    main()
