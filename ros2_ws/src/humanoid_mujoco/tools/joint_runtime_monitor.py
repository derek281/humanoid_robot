#!/usr/bin/env python3

import rclpy
from rclpy.node import Node

from sensor_msgs.msg import JointState

import subprocess
import time


MONITOR_JOINTS = [
    "left_hip_pitch_joint",
    "left_hip_roll_joint",
    "left_hip_yaw_joint",
    "left_knee_joint",
    "left_ankle_pitch_joint",

    "right_hip_pitch_joint",
    "right_hip_roll_joint",
    "right_hip_yaw_joint",
    "right_knee_joint",
    "right_ankle_pitch_joint",
]


INITIAL_Q = {
    "left_hip_pitch_joint": 0.0,
    "left_hip_roll_joint": 0.0,
    "left_hip_yaw_joint": 0.0,
    "left_knee_joint": 0.1,
    "left_ankle_pitch_joint": -0.05,

    "right_hip_pitch_joint": 0.05,
    "right_hip_roll_joint": 0.0,
    "right_hip_yaw_joint": 0.0,
    "right_knee_joint": -0.1,
    "right_ankle_pitch_joint": 0.05,
}


class JointRuntimeMonitor(Node):

    def __init__(self):

        super().__init__(
            "joint_runtime_monitor"
        )

        self.latest = None

        self.sub = self.create_subscription(
            JointState,
            "/joint_states",
            self.callback,
            10
        )

        self.timer = self.create_timer(
            1.0,
            self.display
        )


    def callback(self,msg):

        self.latest = msg


    def check_controller(self):

        try:

            result = subprocess.check_output(
                [
                    "ros2",
                    "control",
                    "list_controllers"
                ],
                stderr=subprocess.DEVNULL
            ).decode()

            safe = (
                "safe_effort_controller"
                in result
                and
                "active"
                in result
            )

            stand = (
                "stand"
                in result.lower()
            )

            return safe, stand

        except:

            return False, False



    def display(self):

        if self.latest is None:
            return


        msg = self.latest

        q = dict(
            zip(
                msg.name,
                msg.position
            )
        )

        effort = dict(
            zip(
                msg.name,
                msg.effort
            )
        )


        safe, stand = self.check_controller()


        print("\n================================================")
        print(" Humanoid Runtime Joint Monitor")
        print("================================================")

        print(
            f"Safe effort controller : "
            f"{'ACTIVE' if safe else 'OFF'}"
        )

        print(
            f"Stand posture holder  : "
            f"{'ACTIVE' if stand else 'OFF'}"
        )


        print("\nJoint                     q          q0          dq        effort")
        print("-----------------------------------------------------------------")


        for name in MONITOR_JOINTS:

            if name not in q:
                continue


            current = q[name]

            initial = INITIAL_Q[name]

            dq = current - initial

            e = effort.get(
                name,
                0.0
            )


            print(
                f"{name:25s}"
                f"{current:+.6f}  "
                f"{initial:+.6f}  "
                f"{dq:+.6f}  "
                f"{e:+.6f}"
            )



def main(args=None):

    rclpy.init(args=args)

    node = JointRuntimeMonitor()

    try:
        rclpy.spin(node)

    except KeyboardInterrupt:
        pass

    node.destroy_node()

    rclpy.shutdown()



if __name__ == "__main__":
    main()
