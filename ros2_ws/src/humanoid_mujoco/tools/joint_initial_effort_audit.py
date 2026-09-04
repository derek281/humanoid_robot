#!/usr/bin/env python3

import rclpy
from rclpy.node import Node

from sensor_msgs.msg import JointState

import time


INITIAL_Q = {
    "left_hip_pitch_joint": 0.0,
    "left_hip_roll_joint": 0.0,
    "left_hip_yaw_joint": 0.0,
    "left_knee_joint": 0.1,
    "left_ankle_pitch_joint": -0.05,
    "left_ankle_roll_joint": 0.0,

    "right_hip_pitch_joint": 0.05,
    "right_hip_roll_joint": 0.0,
    "right_hip_yaw_joint": 0.0,
    "right_knee_joint": -0.1,
    "right_ankle_pitch_joint": 0.05,
    "right_ankle_roll_joint": 0.0,

    "waist_yaw_joint":0.0,

    "right_elbow_joint": -0.785398,
    "left_elbow_joint": 0.785398,

    "right_shoulder_roll_joint":0.1,
    "left_shoulder_roll_joint":-0.1
}


# Peak torque from AIMOV v1 table
PEAK_TORQUE = {

    "left_knee_joint":75.0,
    "right_knee_joint":75.0,

    "left_ankle_pitch_joint":145.4,
    "right_ankle_pitch_joint":145.4,

    "left_ankle_roll_joint":57.6,
    "right_ankle_roll_joint":57.6,

    "left_hip_pitch_joint":120.0,
    "right_hip_pitch_joint":120.0,

    "left_hip_roll_joint":90.0,
    "right_hip_roll_joint":90.0,

    "left_hip_yaw_joint":60.0,
    "right_hip_yaw_joint":60.0,
}


WATCH_JOINTS = [
    "left_hip_pitch_joint",
    "left_knee_joint",
    "left_ankle_pitch_joint",

    "right_hip_pitch_joint",
    "right_knee_joint",
    "right_ankle_pitch_joint"
]


class JointAudit(Node):

    def __init__(self):

        super().__init__(
            "joint_initial_effort_audit"
        )

        self.sub = self.create_subscription(
            JointState,
            "/joint_states",
            self.callback,
            10
        )

        self.last_print = 0


    def callback(self,msg):

        now=time.time()

        if now-self.last_print < 1.0:
            return

        self.last_print=now


        data={}

        for i,name in enumerate(msg.name):

            data[name]={
                "q":msg.position[i],
                "effort":msg.effort[i]
            }


        print("\n==============================")
        print(" Joint Initial / Effort Audit")
        print("==============================")

        for j in WATCH_JOINTS:

            if j not in data:
                continue


            q=data[j]["q"]

            q0=INITIAL_Q.get(j,0.0)

            dq=q-q0

            effort=data[j]["effort"]

            limit=PEAK_TORQUE.get(
                j,
                0.0
            )


            print(
                f"{j:28s}"
                f" q={q:+.5f} "
                f"q0={q0:+.5f} "
                f"dq={dq:+.5f} "
                f"eff={effort:+.3f} "
                f"limit={limit:.1f}"
            )


            if abs(dq)>0.01:

                print(
                    "  WARNING: initial position mismatch"
                )


            if abs(effort)>limit:

                print(
                    "  ERROR: effort exceeds peak torque"
                )


        print("==============================")



def main():

    rclpy.init()

    node=JointAudit()

    try:
        rclpy.spin(node)

    except KeyboardInterrupt:
        pass

    node.destroy_node()

    rclpy.shutdown()



if __name__=="__main__":
    main()
