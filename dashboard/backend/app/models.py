from __future__ import annotations
from pydantic import BaseModel, Field

from .control_contract import (
    SIM_KD_MAX,
    SIM_KD_MIN,
    SIM_KP_MAX,
    SIM_KP_MIN,
    SIM_Q_DES_MAX,
    SIM_Q_DES_MIN,
    SIM_TAU_FF_MAX,
    SIM_TAU_FF_MIN,
)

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
    q_des: float = Field(
        ge=SIM_Q_DES_MIN,
        le=SIM_Q_DES_MAX,
    )
    kp: float = Field(
        ge=SIM_KP_MIN,
        le=SIM_KP_MAX,
    )
    kd: float = Field(
        ge=SIM_KD_MIN,
        le=SIM_KD_MAX,
    )
    tau_ff: float = Field(
        ge=SIM_TAU_FF_MIN,
        le=SIM_TAU_FF_MAX,
    )
