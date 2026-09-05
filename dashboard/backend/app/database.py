from __future__ import annotations
import sqlite3
from pathlib import Path
from .models import ActionIn, PoseIn

DB = Path(__file__).resolve().parents[1] / "data" / "dashboard.db"
STATE_JOINTS = [
    "left_hip_yaw",
    "left_hip_roll",
    "left_hip_pitch",
    "left_knee",
    "left_ankle_pitch",
    "left_ankle_roll",

    "right_hip_yaw",
    "right_hip_roll",
    "right_hip_pitch",
    "right_knee",
    "right_ankle_pitch",
    "right_ankle_roll",

    "waist_yaw",

    "left_shoulder_pitch",
    "left_shoulder_roll",
    "left_shoulder_yaw",
    "left_elbow",
    "left_wrist_yaw",

    "right_shoulder_pitch",
    "right_shoulder_roll",
    "right_shoulder_yaw",
    "right_elbow",
    "right_wrist_yaw",

    "neck_yaw",
    "neck_pitch",
]


# Current command contract.
# This will be expanded separately from 20 -> 23.
JOINTS = [
    "left_hip_yaw",
    "left_hip_roll",
    "left_hip_pitch",
    "left_knee",
    "left_ankle_pitch",
    "left_ankle_roll",

    "right_hip_yaw",
    "right_hip_roll",
    "right_hip_pitch",
    "right_knee",
    "right_ankle_pitch",
    "right_ankle_roll",

    "left_shoulder_pitch",
    "left_shoulder_roll",
    "left_elbow",

    "right_shoulder_pitch",
    "right_shoulder_roll",
    "right_elbow",

    "neck_yaw",
    "neck_pitch",
]

def connect():
    DB.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys=ON")
    return con

def init_db():
    with connect() as con:
        con.executescript("""
        CREATE TABLE IF NOT EXISTS poses(id INTEGER PRIMARY KEY,name TEXT UNIQUE NOT NULL,description TEXT NOT NULL,category TEXT NOT NULL,default_duration REAL NOT NULL,version INTEGER NOT NULL DEFAULT 1);
        CREATE TABLE IF NOT EXISTS pose_joints(pose_id INTEGER NOT NULL,joint_name TEXT NOT NULL,position REAL NOT NULL,velocity REAL,kp REAL,kd REAL,tau_ff REAL,PRIMARY KEY(pose_id,joint_name),FOREIGN KEY(pose_id) REFERENCES poses(id) ON DELETE CASCADE);
        CREATE TABLE IF NOT EXISTS actions(id INTEGER PRIMARY KEY,name TEXT UNIQUE NOT NULL,description TEXT NOT NULL,category TEXT NOT NULL,action_type TEXT NOT NULL,loopable INTEGER NOT NULL,version INTEGER NOT NULL DEFAULT 1);
        CREATE TABLE IF NOT EXISTS action_steps(action_id INTEGER NOT NULL,sequence INTEGER NOT NULL,pose_id INTEGER NOT NULL,duration REAL NOT NULL,interpolation TEXT NOT NULL,support_state TEXT,PRIMARY KEY(action_id,sequence),FOREIGN KEY(action_id) REFERENCES actions(id) ON DELETE CASCADE,FOREIGN KEY(pose_id) REFERENCES poses(id));
        """)
    if not list_poses(): seed()

def pose_dict(row, con):
    js=con.execute("SELECT * FROM pose_joints WHERE pose_id=? ORDER BY joint_name",(row["id"],)).fetchall()
    return {**dict(row),"joints":[{k:j[k] for k in ("joint_name","position","velocity","kp","kd","tau_ff")} for j in js]}

def list_poses():
    with connect() as con:
        return [pose_dict(r,con) for r in con.execute("SELECT * FROM poses ORDER BY id")]

def upsert_pose(pose_id:int|None,p:PoseIn):
    with connect() as con:
        if pose_id is None:
            cur=con.execute("INSERT INTO poses(name,description,category,default_duration,version) VALUES(?,?,?,?,?)",(p.name,p.description,p.category,p.default_duration,p.version));pose_id=cur.lastrowid
        else:
            con.execute("UPDATE poses SET name=?,description=?,category=?,default_duration=?,version=version+1 WHERE id=?",(p.name,p.description,p.category,p.default_duration,pose_id));con.execute("DELETE FROM pose_joints WHERE pose_id=?",(pose_id,))
        for j in p.joints: con.execute("INSERT INTO pose_joints VALUES(?,?,?,?,?,?,?)",(pose_id,j.joint_name,j.position,j.velocity,j.kp,j.kd,j.tau_ff))
        row=con.execute("SELECT * FROM poses WHERE id=?",(pose_id,)).fetchone();return pose_dict(row,con)

def list_actions():
    with connect() as con:
        out=[]
        for a in con.execute("SELECT * FROM actions ORDER BY id"):
            steps=con.execute("SELECT s.*,p.name pose_name FROM action_steps s JOIN poses p ON p.id=s.pose_id WHERE s.action_id=? ORDER BY s.sequence",(a["id"],)).fetchall()
            d=dict(a);d["loopable"]=bool(d["loopable"]);d["steps"]=[{k:s[k] for k in ("sequence","pose_id","pose_name","duration","interpolation","support_state")} for s in steps];out.append(d)
        return out

def upsert_action(action_id:int|None,a:ActionIn):
    with connect() as con:
        if action_id is None:
            cur=con.execute("INSERT INTO actions(name,description,category,action_type,loopable,version) VALUES(?,?,?,?,?,?)",(a.name,a.description,a.category,a.action_type,int(a.loopable),a.version));action_id=cur.lastrowid
        else:
            con.execute("UPDATE actions SET name=?,description=?,category=?,action_type=?,loopable=?,version=version+1 WHERE id=?",(a.name,a.description,a.category,a.action_type,int(a.loopable),action_id));con.execute("DELETE FROM action_steps WHERE action_id=?",(action_id,))
        for i,s in enumerate(a.steps,1): con.execute("INSERT INTO action_steps(action_id,sequence,pose_id,duration,interpolation,support_state) VALUES(?,?,?,?,?,?)",(action_id,i,s.pose_id,s.duration,s.interpolation,s.support_state))
    return next(x for x in list_actions() if x["id"]==action_id)

def seed():
    def target(**values):
        return [{"joint_name":name,"position":float(values.get(name,0.0)),"velocity":None,"kp":None,"kd":None,"tau_ff":0.0} for name in JOINTS]
    seeds=[
      ("stand_ready",.5,target(left_knee=.12,right_knee=.12,left_hip_pitch=-.06,right_hip_pitch=-.06)),
      ("walk_shift_left",.25,target(left_hip_roll=-.06,right_hip_roll=-.04,left_knee=.15,right_knee=.15)),
      ("walk_right_lift",.20,target(right_hip_pitch=-.15,right_knee=.55,right_ankle_pitch=-.25,left_knee=.18)),
      ("walk_right_forward",.30,target(right_hip_pitch=.16,right_knee=.38,right_ankle_pitch=-.12,left_hip_pitch=-.10)),
      ("walk_right_land",.20,target(right_hip_pitch=.10,right_knee=.16,left_knee=.20)),
      ("walk_shift_right",.25,target(left_hip_roll=.04,right_hip_roll=.06,left_knee=.15,right_knee=.15)),
      ("walk_left_lift",.20,target(left_hip_pitch=-.15,left_knee=.55,left_ankle_pitch=-.25,right_knee=.18)),
      ("walk_left_forward",.30,target(left_hip_pitch=.16,left_knee=.38,left_ankle_pitch=-.12,right_hip_pitch=-.10)),
      ("walk_left_land",.20,target(left_hip_pitch=.10,left_knee=.16,right_knee=.20)),
    ]
    ids={}
    for name,duration,js in seeds:
        pose=PoseIn(name=name,description="Seed walking keyframe",category="walking",default_duration=duration,joints=js)
        ids[name]=upsert_pose(None,pose)["id"]
    start=ActionIn(name="walk_forward_start",description="Enter forward gait",category="walking",action_type="gait_start",steps=[{"sequence":1,"pose_id":ids["stand_ready"],"duration":.5,"interpolation":"cubic","support_state":"DOUBLE"},{"sequence":2,"pose_id":ids["walk_shift_left"],"duration":.25,"interpolation":"cubic","support_state":"LEFT"}])
    cycle_names=["walk_right_lift","walk_right_forward","walk_right_land","walk_shift_right","walk_left_lift","walk_left_forward","walk_left_land","walk_shift_left"]
    cycle=ActionIn(name="walk_forward_cycle",description="One right+left forward gait cycle",category="walking",action_type="gait_cycle",loopable=True,steps=[{"sequence":i+1,"pose_id":ids[n],"duration":dict(seeds)[n] if False else next(x[1] for x in seeds if x[0]==n),"interpolation":"cubic","support_state":"LEFT" if "right" in n else "RIGHT"} for i,n in enumerate(cycle_names)])
    stop=ActionIn(name="walk_forward_stop",description="Return to stand",category="walking",action_type="gait_stop",steps=[{"sequence":1,"pose_id":ids["stand_ready"],"duration":.5,"interpolation":"cubic","support_state":"DOUBLE"}])
    upsert_action(None,start);upsert_action(None,cycle);upsert_action(None,stop)
