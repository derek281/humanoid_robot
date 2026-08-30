from __future__ import annotations
import asyncio, math, time
from .database import JOINTS, list_poses

class Runtime:
    def __init__(self):
        self.vx=self.vy=self.wz=0.0; self.command_source="JOYSTICK"; self.robot_mode="STANDING"; self.action_task=None
        self.action_state={"state":"IDLE","action_name":None,"step_index":0,"step_count":0,"progress":0.0}
        self.q={name:0.0 for name in JOINTS}; self.q_des=dict(self.q); self.start=time.monotonic()
    def telemetry(self):
        t=time.monotonic()-self.start
        rows=[]
        for i,name in enumerate(JOINTS):
            # small simulated measured tracking response
            self.q[name]+=0.15*(self.q_des[name]-self.q[name])
            dq=(self.q_des[name]-self.q[name])*2
            kp=180.0 if "knee" in name else 100.0; kd=5.0 if "knee" in name else 3.0; ff=0.0; tau=kp*(self.q_des[name]-self.q[name])-kd*dq+ff
            rows.append({"name":name,"q":self.q[name],"q_des":self.q_des[name],"dq":dq,"dq_des":0.0,"kp":kp,"kd":kd,"tau_ff":ff,"tau_cmd":tau,"tau_measured":tau*.96,"temperature":39+(i%5)})
        return {"connected":True,"timestamp":time.time(),"robot_mode":self.robot_mode,"command_source":self.command_source,"command":{"vx":self.vx,"vy":self.vy,"wz":self.wz},"base":{"position":[0,0,.92+0.003*math.sin(t)],"quaternion":[1,0,0,0]},"battery":{"percentage":78,"voltage":47.6,"current":8.2,"temperature":34,"state":"DISCHARGING","bms_ok":True},"safety":{"safe":True,"estop_ok":True,"watchdog_ok":True,"fall_detector_ok":True},"sensors":{"imu_hz":249.9,"lidar_hz":10.0,"rgb_fps":30.0,"depth_fps":30.0},"compute":{"nanopc_cpu":38,"nanopc_ram":42,"nanopc_temp":57,"jetson_cpu":44,"jetson_gpu":71,"jetson_temp":62},"joints":rows,"action_player":dict(self.action_state)}
    async def play(self, action):
        poses={p["id"]:p for p in list_poses()};self.action_state={"state":"RUNNING","action_name":action["name"],"step_index":0,"step_count":len(action["steps"]),"progress":0.0};self.robot_mode="ACTION"
        try:
            for idx,step in enumerate(action["steps"],1):
                pose=poses[step["pose_id"]];start=dict(self.q_des);target={j["joint_name"]:j["position"] for j in pose["joints"]};duration=max(.05,float(step["duration"]));ticks=max(2,int(duration*50))
                for k in range(ticks):
                    u=(k+1)/ticks;s=u*u*(3-2*u)
                    for name in JOINTS:self.q_des[name]=start.get(name,0)*(1-s)+target.get(name,start.get(name,0))*s
                    self.action_state.update(step_index=idx,progress=(idx-1+(k+1)/ticks)/len(action["steps"]));await asyncio.sleep(duration/ticks)
            self.action_state.update(state="COMPLETED",progress=1.0)
        except asyncio.CancelledError:self.action_state.update(state="ABORTED");raise
        finally:self.robot_mode="STANDING"
runtime=Runtime()
