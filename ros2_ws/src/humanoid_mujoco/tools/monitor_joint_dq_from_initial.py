#!/usr/bin/env python3

import rclpy
from rclpy.node import Node

from sensor_msgs.msg import JointState

import mujoco


MODEL_PATH = (
    "src/humanoid_mujoco/models/asimo/xmls/"
    "asimov_integration.xml"
)


class JointDQMonitor(Node):

    def __init__(self):
        super().__init__(
            "joint_dq_initial_monitor"
        )

        self.initial_q = {}

        self.load_initial_pose()

        self.sub = self.create_subscription(
            JointState,
            "/joint_states",
            self.joint_state_callback,
            10
        )

        self.received = False


    def load_initial_pose(self):

        model = mujoco.MjModel.from_xml_path(
            MODEL_PATH
        )

        data = mujoco.MjData(model)

        self.initial_q["floating_base"] = 0.0

        for i in range(1, model.njnt):

            joint = model.joint(i).name

            adr = model.jnt_qposadr[i]

            self.initial_q[joint] = data.qpos[adr]


        print("\n=== Initial MuJoCo qpos ===")

        for name, q in self.initial_q.items():
            print(
                f"{name:35s} {q:+.6f}"
            )

        print("===========================\n")



    def joint_state_callback(self, msg):

        if not self.received:
            print(
                "\n=== Runtime dq = current - initial ==="
            )

        self.received = True


        print("\033[2J\033[H", end="")


        print(
            "Joint                         "
            "Current       Initial       dq"
        )

        print("-"*75)


        for name, q in zip(
            msg.name,
            msg.position
        ):

            if name in self.initial_q:

                dq = (
                    q
                    -
                    self.initial_q[name]
                )

                print(
                    f"{name:30s}"
                    f"{q:+.6f}   "
                    f"{self.initial_q[name]:+.6f}   "
                    f"{dq:+.6f}"
                )


def main():

    rclpy.init()

    node = JointDQMonitor()

    try:
        rclpy.spin(node)

    except KeyboardInterrupt:
        pass

    node.destroy_node()

    rclpy.shutdown()


if __name__ == "__main__":
    main()
