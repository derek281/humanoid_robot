from __future__ import annotations
import json, time
import rclpy
from rclpy.executors import ExternalShutdownException


def _safe_rclpy_spin(*args, **kwargs):
    """
    Spin until normal ROS shutdown.

    Ctrl+C may invalidate the rclpy context before spin()
    returns.  That is a normal shutdown condition and must
    not be printed as a traceback.
    """
    try:
        return rclpy.spin(
            *args,
            **kwargs,
        )

    except (
        KeyboardInterrupt,
        ExternalShutdownException,
    ):
        return None

from rclpy.node import Node
from diagnostic_msgs.msg import DiagnosticArray
from sensor_msgs.msg import BatteryState, Imu, JointState
from std_msgs.msg import String

class DashboardBridge(Node):
    def __init__(self):
        super().__init__('dashboard_bridge')
        self.declare_parameter('joint_states_topic','/joint_states');self.declare_parameter('battery_topic','/battery_state');self.declare_parameter('imu_topic','/pelvis_imu_broadcaster/imu');self.declare_parameter('diagnostics_topic','/diagnostics');self.declare_parameter('output_topic','/humanoid/dashboard/telemetry_json');self.declare_parameter('publish_rate_hz',20.0)
        self.joints={};self.battery={};self.imu_stamp=0.0;self.diag_stamp=0.0
        self.create_subscription(JointState,self.get_parameter('joint_states_topic').value,self.on_joints,20)
        self.create_subscription(BatteryState,self.get_parameter('battery_topic').value,self.on_battery,10)
        self.create_subscription(Imu,self.get_parameter('imu_topic').value,self.on_imu,50)
        self.create_subscription(DiagnosticArray,self.get_parameter('diagnostics_topic').value,self.on_diag,20)
        self.pub=self.create_publisher(String,self.get_parameter('output_topic').value,10)
        hz=float(self.get_parameter('publish_rate_hz').value);self.create_timer(1.0/max(1.0,hz),self.publish)
    def on_joints(self,msg):
        velocities=list(msg.velocity);efforts=list(msg.effort)
        self.joints={name:{'q':msg.position[i] if i<len(msg.position) else 0.0,'dq':velocities[i] if i<len(velocities) else 0.0,'effort':efforts[i] if i<len(efforts) else 0.0} for i,name in enumerate(msg.name)}
    def on_battery(self,msg): self.battery={'percentage':float(msg.percentage*100.0) if msg.percentage>=0 else None,'voltage':float(msg.voltage),'current':float(msg.current),'temperature':float(msg.temperature)}
    def on_imu(self,msg): self.imu_stamp=time.time()
    def on_diag(self,msg): self.diag_stamp=time.time()
    def publish(self):
        payload={'timestamp':time.time(),'joints':self.joints,'battery':self.battery,'ages':{'imu_sec':time.time()-self.imu_stamp if self.imu_stamp else None,'diagnostics_sec':time.time()-self.diag_stamp if self.diag_stamp else None}}
        out=String();out.data=json.dumps(payload,separators=(',',':'));self.pub.publish(out)
def main(args=None):
    rclpy.init(args=args);node=DashboardBridge()
    try:_safe_rclpy_spin(node)
    except KeyboardInterrupt:pass
    finally:node.destroy_node();rclpy.shutdown()
if __name__=='__main__':main()
