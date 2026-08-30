from __future__ import annotations
import asyncio
from pathlib import Path
from fastapi import FastAPI, HTTPException, WebSocket
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from . import database as db
from .models import ActionIn, CalibrationCommand, PoseIn, VelocityCommand
from .runtime import runtime

app=FastAPI(title="Humanoid Dashboard API",version="0.2.0")
app.add_middleware(CORSMiddleware,allow_origins=["*"],allow_credentials=False,allow_methods=["*"],allow_headers=["*"])

@app.on_event("startup")
def startup(): db.init_db()
@app.get("/api/health")
def health(): return {"ok":True,"mode":"simulation","physical_output":False}
@app.get("/api/telemetry")
def telemetry(): return runtime.telemetry()
@app.get("/api/motions/poses")
def poses(): return db.list_poses()
@app.post("/api/motions/poses")
def create_pose(p:PoseIn): return db.upsert_pose(None,p)
@app.put("/api/motions/poses/{pose_id}")
def update_pose(pose_id:int,p:PoseIn):
    try:return db.upsert_pose(pose_id,p)
    except Exception as e:raise HTTPException(400,str(e))
@app.get("/api/motions/actions")
def actions(): return db.list_actions()
@app.post("/api/motions/actions")
def create_action(a:ActionIn): return db.upsert_action(None,a)
@app.put("/api/motions/actions/{action_id}")
def update_action(action_id:int,a:ActionIn):
    try:return db.upsert_action(action_id,a)
    except Exception as e:raise HTTPException(400,str(e))
@app.post("/api/motions/actions/{action_id}/validate")
def validate_action(action_id:int):
    action=next((a for a in db.list_actions() if a["id"]==action_id),None)
    if not action:raise HTTPException(404,"action not found")
    errors=[]
    if not action["steps"]:errors.append("action has no steps")
    for i,s in enumerate(action["steps"]):
        if s["duration"]<.05:errors.append(f"step {i+1}: duration too short")
        if s["interpolation"] not in {"linear","cubic","quintic","minimum_jerk"}:errors.append(f"step {i+1}: unsupported interpolation")
    return {"valid":not errors,"errors":errors,"mode":"structural_simulation_only"}
@app.post("/api/motions/actions/{action_id}/run")
async def run_action(action_id:int):
    action=next((a for a in db.list_actions() if a["id"]==action_id),None)
    if not action:raise HTTPException(404,"action not found")
    check=validate_action(action_id)
    if not check["valid"]:raise HTTPException(400,detail=check)
    if runtime.action_task and not runtime.action_task.done():runtime.action_task.cancel()
    runtime.action_task=asyncio.create_task(runtime.play(action))
    return {"accepted":True,"message":f"SIMULATION started: {action['name']}","physical_output":False}
@app.post("/api/commands/velocity")
def velocity(c:VelocityCommand):
    runtime.command_source=c.source;runtime.vx=c.vx;runtime.vy=c.vy;runtime.wz=c.wz
    return {"accepted":True,"physical_output":False,"command":c.model_dump()}
@app.post("/api/commands/stop")
def stop():
    runtime.vx=runtime.vy=runtime.wz=0
    if runtime.action_task and not runtime.action_task.done():runtime.action_task.cancel()
    return {"accepted":True,"physical_output":False}
@app.post("/api/calibration/command")
def calibration(c:CalibrationCommand):
    return {"accepted":True,"physical_output":False,"command":c.model_dump(),"warning":"simulation only; connect Layer 04/05 safety interface before enabling hardware"}
@app.websocket("/ws/telemetry")
async def ws_telemetry(ws:WebSocket):
    await ws.accept()
    try:
        while True:
            await ws.send_json(runtime.telemetry());await asyncio.sleep(.05)
    except Exception:pass

FRONTEND=Path(__file__).resolve().parents[2]/"frontend"/"dist"
if FRONTEND.exists():
    app.mount("/assets",StaticFiles(directory=FRONTEND/"assets"),name="assets")
    @app.get("/{path:path}")
    def spa(path:str):
        requested=FRONTEND/path
        if path and requested.is_file():return FileResponse(requested)
        return FileResponse(FRONTEND/"index.html")
