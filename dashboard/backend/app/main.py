from __future__ import annotations

import asyncio
from pathlib import Path

from fastapi import (
    FastAPI,
    HTTPException,
    WebSocket,
    WebSocketDisconnect,
)
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from . import database as db
from .calibration_state import calibration_state
from .operating_mode import operating_mode
from .safety_state import safety_state
from .physical_estop_status import physical_estop_status
from .joint_limits import limits_payload
from .joint_limit_sources import (
    joint_limit_source_payload,
    physical_limits_payload,
)
from .models import (
    ActionIn,
    CalibrationCommand,
    PoseIn,
    VelocityCommand,
)
from .runtime import runtime


# ==============================================================
# FastAPI application
# ==============================================================

app = FastAPI(
    title="Humanoid Dashboard API",
    version="0.2.0",
)


# ==============================================================
# CORS
#
# Development / engineering dashboard configuration.
# Tighten allow_origins before exposing outside the trusted LAN.
# ==============================================================

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ==============================================================
# Startup
# ==============================================================

@app.on_event("startup")
def startup() -> None:
    db.init_db()


# ==============================================================
# Health
# ==============================================================

@app.get("/api/health")
def health():
    return {
        "ok": True,
        "mode": "simulation",
        "physical_output": False,
    }


# ==============================================================
# Telemetry
# ==============================================================

@app.get("/api/telemetry")
def telemetry():
    return runtime.telemetry()


# ==============================================================
# Pose API
# ==============================================================

@app.get("/api/motions/poses")
def poses():
    return db.list_poses()


@app.post("/api/motions/poses")
def create_pose(p: PoseIn):
    try:
        return db.upsert_pose(
            None,
            p,
        )
    except Exception as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from exc


@app.put("/api/motions/poses/{pose_id}")
def update_pose(
    pose_id: int,
    p: PoseIn,
):
    try:
        return db.upsert_pose(
            pose_id,
            p,
        )
    except Exception as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from exc


# ==============================================================
# Action API
# ==============================================================

@app.get("/api/motions/actions")
def actions():
    return db.list_actions()


@app.post("/api/motions/actions")
def create_action(a: ActionIn):
    try:
        return db.upsert_action(
            None,
            a,
        )
    except Exception as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from exc


@app.put("/api/motions/actions/{action_id}")
def update_action(
    action_id: int,
    a: ActionIn,
):
    try:
        return db.upsert_action(
            action_id,
            a,
        )
    except Exception as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from exc


# ==============================================================
# Action validation
# ==============================================================

@app.post("/api/motions/actions/{action_id}/validate")
def validate_action(action_id: int):
    action = next(
        (
            a
            for a in db.list_actions()
            if a["id"] == action_id
        ),
        None,
    )

    if action is None:
        raise HTTPException(
            status_code=404,
            detail="action not found",
        )

    errors: list[str] = []

    steps = action.get(
        "steps",
        [],
    )

    if not steps:
        errors.append(
            "action has no steps"
        )

    supported_interpolations = {
        "linear",
        "cubic",
        "quintic",
        "minimum_jerk",
    }

    poses_by_id = {
        pose["id"]: pose
        for pose in db.list_poses()
    }

    sequences: list[int] = []

    for index, step in enumerate(
        steps,
        start=1,
    ):
        sequence = step.get(
            "sequence"
        )

        sequences.append(
            sequence
        )

        duration = float(
            step.get(
                "duration",
                0.0,
            )
        )

        interpolation = step.get(
            "interpolation",
            "cubic",
        )

        pose_id = step.get(
            "pose_id"
        )

        if duration < 0.05:
            errors.append(
                f"step {index}: duration too short"
            )

        if (
            interpolation
            not in supported_interpolations
        ):
            errors.append(
                f"step {index}: "
                "unsupported interpolation"
            )

        if pose_id not in poses_by_id:
            errors.append(
                f"step {index}: "
                f"pose_id {pose_id} not found"
            )

    if sequences:
        expected_sequences = list(
            range(
                1,
                len(sequences) + 1,
            )
        )

        if sequences != expected_sequences:
            errors.append(
                "step sequence must be "
                "continuous starting at 1"
            )

    return {
        "valid": not errors,
        "errors": errors,
        "mode": (
            "structural_simulation_only"
        ),
    }


# ==============================================================
# Action execution
#
# IMPORTANT:
# This executes only the dashboard simulation runtime.
# It does NOT send physical actuator commands.
# ==============================================================

@app.post("/api/motions/actions/{action_id}/run")
async def run_action(action_id: int):
    action = next(
        (
            a
            for a in db.list_actions()
            if a["id"] == action_id
        ),
        None,
    )

    if action is None:
        raise HTTPException(
            status_code=404,
            detail="action not found",
        )

    check = validate_action(
        action_id
    )

    if not check["valid"]:
        raise HTTPException(
            status_code=400,
            detail=check,
        )

    # Cancel any currently running
    # simulation action.
    if (
        runtime.action_task
        and not runtime.action_task.done()
    ):
        runtime.action_task.cancel()

    runtime.action_task = asyncio.create_task(
        runtime.play(
            action
        )
    )

    return {
        "accepted": True,
        "message": (
            "SIMULATION started: "
            f"{action['name']}"
        ),
        "physical_output": False,
    }


# ==============================================================
# Velocity command
#
# Routed through Runtime command arbitration.
# ==============================================================

@app.post("/api/commands/velocity")
def velocity(c: VelocityCommand):
    result = runtime.set_velocity_command(
        source=c.source,
        vx=c.vx,
        vy=c.vy,
        wz=c.wz,
    )

    return {
        **result,
        "physical_output": False,
        "command": c.model_dump(),
        "active_source": (
            runtime.command_source
        ),
    }


# ==============================================================
# Software STOP
#
# Stops velocity and cancels the current simulated action.
#
# This is NOT the Layer 02-13 physical E-stop.
# ==============================================================

@app.post("/api/commands/stop")
def stop():
    runtime.stop_command()

    if (
        runtime.action_task
        and not runtime.action_task.done()
    ):
        runtime.action_task.cancel()

    return {
        "accepted": True,
        "physical_output": False,
        "active_source": (
            runtime.command_source
        ),
    }


# ==============================================================
# Joint calibration command
#
# Simulation only.
#
# q_des / kp / kd / tau_ff are applied to Runtime's simulated
# joint-control state. Nothing is sent to hardware.
# ==============================================================

@app.get("/api/control/joint-limit-sources")
def get_joint_limit_sources():
    """Report simulation vs physical limit-source readiness."""

    return joint_limit_source_payload()


@app.get("/api/control/physical-joint-limits")
def get_physical_joint_limits():
    """Return physical-limit records.

    Values remain unset until validated against real hardware,
    mechanical design, actuator data, and controller constraints.
    """

    return {
        "source": "physical",
        "validated": False,
        "activation_allowed": False,
        "joint_count": 20,
        "joints": physical_limits_payload(),
        "warning": (
            "physical joint limits are not yet validated"
        ),
    }


@app.get("/api/control/joint-limits")
def get_control_joint_limits():
    """Return the current dashboard software joint-limit contract."""

    return {
        "mode": "simulation",
        "physical_limits_validated": False,
        "joint_count": 20,
        "joints": limits_payload(),
        "warning": (
            "software/simulation limits only; "
            "physical dq/tau/mechanical limits pending"
        ),
    }


@app.get("/api/safety/physical-estop")
def dashboard_physical_estop_status():
    """Return read-only Layer 02-13 physical E-stop status.

    No physical reset, clear, motor-enable, or safety-gate
    command is exposed through this API.
    """

    return {
        "mode": "simulation",
        "physical_output": False,

        **physical_estop_status.status(),

        "warning": (
            "Layer 02-13 physical E-stop feedback is "
            "not connected or physically validated"
        ),
    }


@app.get("/api/safety/status")
def dashboard_safety_status():
    """Return canonical dashboard safety state.

    Physical fields come from the dedicated Layer 02-13
    read-only physical E-stop status provider.
    """

    canonical = safety_state.status()

    physical_estop = (
        physical_estop_status.status()
    )

    canonical["physical"] = (
        physical_estop["physical"]
    )

    canonical["dashboard_authority"].update(
        physical_estop[
            "dashboard_authority"
        ]
    )

    # Physical safety cannot be claimed until real feedback
    # is available and validated.
    canonical["summary"]["physical_safe"] = None
    canonical["summary"]["overall_safe"] = None

    return {
        "mode": "simulation",
        "physical_output": False,

        "robot_mode":
            operating_mode.status()["mode"],

        **canonical,

        "physical_source":
            physical_estop["source"],

        "physical_quality":
            physical_estop["quality"],

        "warning": (
            "software safety state is available; "
            "Layer 02-13 physical E-stop and motor-safety "
            "feedback remain unconnected and unvalidated"
        ),
    }





@app.get("/api/robot/mode")
def robot_operating_mode():
    """Return authoritative dashboard operating mode."""

    return {
        **operating_mode.status(),
        "simulation": True,
        "physical_output": False,
        "warning": (
            "software operating-mode manager only; "
            "physical E-stop remains independent"
        ),
    }


@app.get("/api/calibration/status")
def calibration_status():
    """Return backend-enforced calibration state."""

    return {
        "mode": "simulation",
        "physical_output": False,
        **calibration_state.status(),
        "warning": (
            "software calibration state machine only; "
            "no physical actuator output"
        ),
    }


@app.post("/api/calibration/enter")
def calibration_enter():
    """Transition robot IDLE -> CALIBRATION -> READY."""

    mode_result = operating_mode.enter_calibration()

    if not mode_result["accepted"]:
        raise HTTPException(
            status_code=409,
            detail=mode_result,
        )

    result = calibration_state.enter()

    if not result["accepted"]:
        operating_mode.leave_calibration()

        raise HTTPException(
            status_code=409,
            detail=result,
        )

    return {
        **result,
        "robot_mode": operating_mode.status()["mode"],
        "physical_output": False,
    }




@app.post("/api/calibration/select/{joint}")
def calibration_select_joint(
    joint: str,
):
    """Transition READY -> CALIBRATING."""

    result = calibration_state.select_joint(
        joint
    )

    if not result["accepted"]:

        status_code = (
            404
            if "unknown joint" in result["reason"]
            else 409
        )

        raise HTTPException(
            status_code=status_code,
            detail=result,
        )

    return {
        **result,
        "physical_output": False,
    }


@app.post("/api/calibration/exit")
def calibration_exit():
    """Reset calibration state without clearing FAULT/ESTOP."""

    current = calibration_state.status()

    selected_joint = (
        current["selected_joint"]
        if current["state"] == "CALIBRATING"
        else None
    )

    reset_result = None

    if selected_joint is not None:

        reset_result = runtime.reset_calibration_joint(
            selected_joint
        )

        if not reset_result["accepted"]:
            raise HTTPException(
                status_code=500,
                detail={
                    "accepted": False,
                    "reason": (
                        "failed to reset simulated "
                        "calibration joint"
                    ),
                    "reset": reset_result,
                },
            )

    result = calibration_state.exit()

    mode_result = (
        operating_mode.leave_calibration()
    )

    return {
        **result,
        "reset": reset_result,
        "robot_mode":
            operating_mode.status()["mode"],
        "mode_transition":
            mode_result,
        "physical_output": False,
    }




@app.post("/api/calibration/command")
def calibration(
    c: CalibrationCommand,
):
    result = runtime.apply_calibration(
        joint=c.joint,
        q_des=c.q_des,
        kp=c.kp,
        kd=c.kd,
        tau_ff=c.tau_ff,
    )

    if not result["accepted"]:
        raise HTTPException(
            status_code=400,
            detail=result,
        )

    return {
        **result,
        "physical_output": False,
        "command": c.model_dump(),
        "warning": (
            "simulation only; "
            "no physical actuator output"
        ),
    }


# ==============================================================
# WebSocket telemetry
# ==============================================================

@app.websocket("/ws/telemetry")
async def ws_telemetry(
    ws: WebSocket,
):
    await ws.accept()

    try:
        while True:
            await ws.send_json(
                runtime.telemetry()
            )

            # Approximately 20 Hz
            await asyncio.sleep(
                0.05
            )

    except WebSocketDisconnect:
        pass


# ==============================================================
# Built frontend
#
# main.py:
# dashboard/backend/app/main.py
#
# parents[2]:
# dashboard/
#
# Therefore:
# dashboard/frontend/dist
# ==============================================================

FRONTEND = (
    Path(__file__)
    .resolve()
    .parents[2]
    / "frontend"
    / "dist"
)


if FRONTEND.exists():
    app.mount(
        "/assets",
        StaticFiles(
            directory=(
                FRONTEND
                / "assets"
            )
        ),
        name="assets",
    )

    @app.get("/{path:path}")
    def spa(path: str):
        requested = (
            FRONTEND
            / path
        )

        if (
            path
            and requested.is_file()
        ):
            return FileResponse(
                requested
            )

        return FileResponse(
            FRONTEND
            / "index.html"
        )
