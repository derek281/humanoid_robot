#!/usr/bin/env python3

import rclpy
from rclpy.node import Node

from sensor_msgs.msg import JointState

from controller_manager_msgs.srv import ListControllers

import mujoco


MODEL_PATH = (
    "src/humanoid_mujoco/models/asimo/xmls/"
    "asimov_integration.xml"
)


MONITOR_JOINTS = [

    "left_hip_pitch_joint",
    "left_hip_roll_joint",
    "left_hip_yaw_joint",
    "left_knee_joint",
    "left_ankle_pitch_joint",
    "left_ankle_roll_joint",

    "right_hip_pitch_joint",
    "right_hip_roll_joint",
    "right_hip_yaw_joint",
    "right_knee_joint",
    "right_ankle_pitch_joint",
    "right_ankle_roll_joint",
]


class LowerBodyMonitor(Node):

    def __init__(self):

        super().__init__(
            "lower_body_impedance_monitor"
        )


        self.initial_q = {}

        self.safe_effort_state = "UNKNOWN"

        self.holder_state = "UNKNOWN"


        self.load_initial_state()


        self.create_subscription(
            JointState,
            "/joint_states",
            self.joint_callback,
            10
        )


        self.controller_client = self.create_client(
            ListControllers,
            "/controller_manager/list_controllers"
        )


        self.create_timer(
            1.0,
            self.status_update
        )



    def load_initial_state(self):

        model = mujoco.MjModel.from_xml_path(
            MODEL_PATH
        )

        data = mujoco.MjData(model)


        for i in range(1, model.njnt):

            name = model.joint(i).name

            if name in MONITOR_JOINTS:

                adr = model.jnt_qposadr[i]

                self.initial_q[name] = data.qpos[adr]



    def status_update(self):

        if self.controller_client.service_is_ready():

            req = ListControllers.Request()

            future = self.controller_client.call_async(req)

            future.add_done_callback(
                self.controller_response
            )


        # node existence check
        nodes = self.get_node_names()

        if (
            "simulation_startup_posture_hold"
            in nodes
        ):
            self.holder_state = (
                "RUNNING"
            )
        else:
            self.holder_state = (
                "NOT RUNNING"
            )



    def controller_response(self,future):

        try:

            response = future.result()

            for c in response.controller:

                if c.name == "safe_effort_controller":

                    self.safe_effort_state = (
                        c.state.upper()
                    )


        except Exception:

            pass



    def joint_callback(self,msg):

        state={}


        for name,q,e in zip(
            msg.name,
            msg.position,
            msg.effort
        ):

            if name in MONITOR_JOINTS:

                state[name]=(q,e)



        print("\033[2J\033[H",end="")


        print("="*70)
        print("Controller Status")
        print("-"*70)

        print(
            f"safe_effort_controller        : "
            f"{self.safe_effort_state}"
        )

        print(
            f"simulation_startup_posture_hold: "
            f"{self.holder_state}"
        )

        print("="*70)


        print()

        print(
            "Joint                         "
            "Current       Initial       dq          Effort"
        )

        print("-"*95)



        for name in MONITOR_JOINTS:

            if name not in state:
                continue


            q,e = state[name]

            q0=self.initial_q[name]

            dq=q-q0


            print(
                f"{name:30s}"
                f"{q:+.6f}   "
                f"{q0:+.6f}   "
                f"{dq:+.6f}   "
                f"{e:+.6f}"
            )



def main():

    rclpy.init()

    node=LowerBodyMonitor()

    try:
        rclpy.spin(node)

    except KeyboardInterrupt:
        pass


    node.destroy_node()

    rclpy.shutdown()



if __name__=="__main__":

    main()
