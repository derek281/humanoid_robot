from __future__ import annotations
from pydantic import BaseModel, Field

class JointCommand(BaseModel):
    joint_name: str
    position: float
    velocity: float | None = None
    kp: float | None = None
    kd: float | None = None
    tau_ff: float | None = None

class PoseIn(BaseModel):
    id: int | None = None
    name: str
    description: str = ""
    category: str = "custom"
    default_duration: float = Field(default=0.4, gt=0.02, le=10)
    version: int = 1
    joints: list[JointCommand]

class ActionStep(BaseModel):
    sequence: int
    pose_id: int
    pose_name: str | None = None
    duration: float = Field(gt=0.02, le=20)
    interpolation: str = "cubic"
    support_state: str | None = None

class ActionIn(BaseModel):
    id: int | None = None
    name: str
    description: str = ""
    category: str = "custom"
    action_type: str = "sequence"
    loopable: bool = False
    version: int = 1
    steps: list[ActionStep]

class VelocityCommand(BaseModel):
    vx: float = Field(ge=-0.6, le=0.6)
    vy: float = Field(ge=-0.4, le=0.4)
    wz: float = Field(ge=-0.8, le=0.8)
    source: str = "DASHBOARD"

class CalibrationCommand(BaseModel):
    joint: str
    q_des: float = Field(ge=-3.2, le=3.2)
    kp: float = Field(ge=0, le=30)
    kd: float = Field(ge=0, le=5)
    tau_ff: float = Field(ge=-5, le=5)
