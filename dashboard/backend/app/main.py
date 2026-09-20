from __future__ import annotations

import math
from .calibration_api_v2 import router as calibration_v2_router
from app.speaker_api import router as speaker_router
from app.api_error_handlers import install_api_error_handlers
from app.fault_injection_api import router as fault_injection_router
from app.ops_store import log_command_event
from app.connection_api import router as connection_router, health_websocket
from app.runtime_config_api import router as runtime_config_router
from app.command_history_api import router as command_history_router
from app.faults_api import router as faults_router
from app.nanopc_compute_api import router as nanopc_compute_router
from app.distributed_health_api import router as distributed_health_router
from app.jetson_compute_api import router as jetson_compute_router
from app.bms_api import router as bms_router
from app.thermal_api import router as thermal_router
from app.microphone_api import router as microphone_router
from app.imu_api import router as imu_router
from app.lidar_api import router as lidar_router
from app.realsense_depth_api import router as realsense_depth_router
from app.realsense_rgb_api import router as realsense_rgb_router
from app.action_ros_control_api import router as action_ros_control_router
from app.action_ros_execution_api import router as action_ros_execution_router
from app.walking_ros_api import router as walking_ros_router
from app.pose_ros_execution_api import (
    pose_execution_status,
    execute_saved_pose,
)
from pydantic import BaseModel, Field
from .position_action_execution_api import (
    position_action_execution_status,
    execute_position_action,
    cancel_position_action,
)

import inspect

import asyncio
from pathlib import Path

from fastapi import (
    FastAPI,
    HTTPException,
    WebSocket,
    WebSocketDisconnect,
)
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from . import database as db
from . import motion_authoritative_view as motion_view
from .calibration_state import calibration_state
from .calibration_mode_coordinator import calibration_mode_coordinator
from .operating_mode import operating_mode
from .safety_state import safety_state
from .physical_estop_status import physical_estop_status
from .software_safety_bridge import software_safety_bridge
from .software_fault_bridge import software_fault_bridge
from .command_safety_interlock import command_safety_interlock
from .action_execution_mode import action_execution_mode_owner
from .walking_execution_mode import walking_execution_mode_owner
from .motion_ownership import motion_ownership_arbiter
from .motion_ownership_guard import motion_ownership_guard
from .safety_recovery_guard import safety_recovery_guard
from .safety_event_history import safety_event_history
from .safety_readiness_gate import safety_readiness_gate
from .safety_supervisor_snapshot import safety_supervisor_snapshot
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
from .distributed_system_contract import distributed_system_contract
from .distributed_ros2_contract import distributed_ros2_contract
from .distributed_health import distributed_health
from .virtual_jetson_perception import virtual_jetson_perception
from .perception_api import perception_status
from .perception_api import perception_debug_frame, perception_debug_status
from .distributed_data_policy import distributed_data_policy


# ==============================================================
# FastAPI application
# ==============================================================

from app.position_action_state_api import (
    get_position_action_execution_state,
    receive_position_action_state,
)

# BEGIN LAYER 09-10.30 CALIBRATION HANDLER IMPORTS
from .calibration_api import (
    bridge_status as layer09_10_30_bridge_status,
    get_runtime_status as layer09_10_30_get_runtime_status,
    get_database as layer09_10_30_get_database,
    get_joint_record as layer09_10_30_get_joint_record,
    get_event as layer09_10_30_get_event,
    get_supervisor as layer09_10_30_get_supervisor,
    get_diagnostics as layer09_10_30_get_diagnostics,
    start_session as layer09_10_30_start_session,
    end_session as layer09_10_30_end_session,
    apply_step as layer09_10_30_apply_step,
    save_database as layer09_10_30_save_database,
    backup_database as layer09_10_30_backup_database,
    restore_database as layer09_10_30_restore_database,
    rollback_database as layer09_10_30_rollback_database,
    reset_joint as layer09_10_30_reset_joint,
)
# END LAYER 09-10.30 CALIBRATION HANDLER IMPORTS
app = FastAPI(
    title="Humanoid Dashboard API",
    version="0.2.0",
)

# BEGIN LAYER 09-10.30 EXPLICIT CALIBRATION API ROUTES
#
# Direct registration is intentional. This dashboard already uses
# app.add_api_route() for multi-route API modules because the local
# FastAPI/Starlette include_router() path has not reliably preserved
# every APIRouter route.

app.add_api_route(
    "/api/calibration/bridge/status",
    layer09_10_30_bridge_status,
    methods=["GET"],
)

app.add_api_route(
    "/api/calibration/runtime/status",
    layer09_10_30_get_runtime_status,
    methods=["GET"],
)

app.add_api_route(
    "/api/calibration/database",
    layer09_10_30_get_database,
    methods=["GET"],
)

app.add_api_route(
    "/api/calibration/joint-record",
    layer09_10_30_get_joint_record,
    methods=["GET"],
)

app.add_api_route(
    "/api/calibration/event",
    layer09_10_30_get_event,
    methods=["GET"],
)

app.add_api_route(
    "/api/calibration/supervisor",
    layer09_10_30_get_supervisor,
    methods=["GET"],
)

app.add_api_route(
    "/api/calibration/diagnostics",
    layer09_10_30_get_diagnostics,
    methods=["GET"],
)

app.add_api_route(
    "/api/calibration/session/start",
    layer09_10_30_start_session,
    methods=["POST"],
)

app.add_api_route(
    "/api/calibration/session/end",
    layer09_10_30_end_session,
    methods=["POST"],
)

app.add_api_route(
    "/api/calibration/apply-step",
    layer09_10_30_apply_step,
    methods=["POST"],
)

app.add_api_route(
    "/api/calibration/save",
    layer09_10_30_save_database,
    methods=["POST"],
)

app.add_api_route(
    "/api/calibration/backup",
    layer09_10_30_backup_database,
    methods=["POST"],
)

app.add_api_route(
    "/api/calibration/restore",
    layer09_10_30_restore_database,
    methods=["POST"],
)

app.add_api_route(
    "/api/calibration/rollback",
    layer09_10_30_rollback_database,
    methods=["POST"],
)

app.add_api_route(
    "/api/calibration/reset-joint",
    layer09_10_30_reset_joint,
    methods=["POST"],
)

# END LAYER 09-10.30 EXPLICIT CALIBRATION API ROUTES

# Register Layer 09-10.30 immediately after the live FastAPI app is constructed.

app.add_api_route(
    "/api/motions/position/cancel-action",
    cancel_position_action,
    methods=["POST"],
)

# Dashboard 02-77 error handlers
install_api_error_handlers(app)

# Dashboard 02-77 standardized API errors
install_api_error_handlers(app)

# Dashboard 02-80 Speaker API
from app.motion_delete_api import (
    delete_motion_action,
    delete_motion_pose,
)

from .position_action_execution_api import (
    position_action_execution_status,
    execute_position_action,
)

from .position_pose_execution_api import (
    position_execution_status,
    execute_position_pose,
)

# Layer 05-03 position-pose execution.
#
# NOTE:
# In the current local FastAPI/Starlette environment,
# include_router() does not register every route from a
# multi-route APIRouter. Direct add_api_route() registration
# has been validated to preserve both routes.
app.add_api_route(
    "/api/motions/position-execution/status",
    position_execution_status,
    methods=["GET"],
)

app.add_api_route(
    "/api/motions/position/execute-pose",
    execute_position_pose,
    methods=["POST"],
)

# Layer 05-03 sequential multi-pose position action.
app.add_api_route(
    "/api/motions/position-action-execution/status",
    position_action_execution_status,
    methods=["GET"],
)

app.add_api_route(
    "/api/motions/position/execute-action",
    execute_position_action,
    methods=["POST"],
)

# Layer 05-03.17I — persistent latest position-action state.
app.add_api_route(
    "/api/ros/position_action_state",
    receive_position_action_state,
    methods=["POST"],
)

app.add_api_route(
    "/api/motions/position-action-execution/state",
    get_position_action_execution_state,
    methods=["GET"],
)

# Layer 05-03.17B3 — motion library delete operations.
app.add_api_route(
    "/api/motions/actions/{action_id}",
    motion_view.delete_action,
    methods=["DELETE"],
)

app.add_api_route(
    "/api/motions/poses/{pose_id}",
    motion_view.delete_pose,
    methods=["DELETE"],
)

app.include_router(
    speaker_router
)

app.include_router(
    walking_ros_router
)


# Historical Dashboard 02 saved-pose execution.
#
# Explicit registration is required in the current local
# FastAPI/Starlette environment because include_router()
# does not reliably preserve every APIRouter route.
app.add_api_route(
    "/api/motions/pose-execution/status",
    pose_execution_status,
    methods=["GET"],
)

app.add_api_route(
    "/api/motions/poses/{pose_id}/execute-ros",
    execute_saved_pose,
    methods=["POST"],
)



app.include_router(
    action_ros_execution_router
)


app.include_router(
    action_ros_control_router
)

app.include_router(
    realsense_rgb_router
)

app.include_router(
    realsense_depth_router
)

app.include_router(
    lidar_router
)

app.include_router(
    imu_router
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

app.include_router(
    microphone_router
)

app.include_router(
    bms_router
)

app.include_router(
    thermal_router
)

app.include_router(
    jetson_compute_router
)

app.include_router(
    distributed_health_router
)

app.include_router(
    nanopc_compute_router
)

# Dashboard 02-71~02-74 routers
app.include_router(
    faults_router
)

app.include_router(
    command_history_router
)

app.include_router(
    runtime_config_router
)

app.include_router(
    connection_router
)

class RosJointStatesIn(BaseModel):
    name: list[str]
    position: list[float]
    velocity: list[float] = Field(
        default_factory=list
    )
    effort: list[float] = Field(
        default_factory=list
    )


class RosDynamicJointStatesIn(BaseModel):
    name: list[str]

    current: list[float | None] = Field(
        default_factory=list
    )

    estimated_torque: list[float | None] = Field(
        default_factory=list
    )

    motor_temperature: list[float | None] = Field(
        default_factory=list
    )

    mos_temperature: list[float | None] = Field(
        default_factory=list
    )


# Dashboard 02-74 direct WebSocket route
if not any(
    getattr(route, "path", None) == "/ws/health"
    for route in app.routes
):
    app.add_api_websocket_route(
        "/ws/health",
        health_websocket,
    )

# Dashboard 02-72 command audit middleware
app.include_router(
    fault_injection_router
)

@app.post("/api/ros/joint_states")
async def ros_joint_states(
    msg: RosJointStatesIn,
):
    accepted = runtime.update_joint_states(
        names=msg.name,
        positions=msg.position,
        velocities=msg.velocity,
        efforts=msg.effort,
    )

    return {
        "accepted": True,
        "joint_count": accepted,
        "source": "/joint_states",
    }


@app.post("/api/ros/dynamic_joint_states")
async def ros_dynamic_joint_states(
    msg: RosDynamicJointStatesIn,
):
    accepted = runtime.update_joint_aux_states(
        names=msg.name,
        currents=msg.current,
        estimated_torques=msg.estimated_torque,
        motor_temperatures=msg.motor_temperature,
        mos_temperatures=msg.mos_temperature,
    )

    return {
        "accepted": True,
        "joint_count": accepted,
        "source": "/dynamic_joint_states",
        "torque_physical_validity": "UNVERIFIED",
    }

@app.middleware("http")
async def dashboard_command_audit_middleware(
    request,
    call_next,
):

    method = request.method.upper()
    path = request.url.path

    # High-rate telemetry ingestion is not a dashboard command.
    # Never write these samples into the command-audit database.
    audit_exempt_paths = {
        "/api/ros/joint_states",
        "/api/ros/dynamic_joint_states",
    }

    should_log = (
        method in {
            "POST",
            "PUT",
            "PATCH",
            "DELETE",
        }
        and path not in audit_exempt_paths
    )


    try:

        response = await call_next(
            request
        )

    except Exception:

        if should_log:

            try:

                log_command_event(
                    method=method,
                    path=request.url.path,
                    status_code=500,
                )

            except Exception:

                pass


        raise


    if should_log:

        try:

            log_command_event(
                method=method,
                path=request.url.path,
                status_code=response.status_code,
            )

        except Exception:

            pass


    return response


@app.on_event("startup")
def startup() -> None:
    db.init_db()


# ==============================================================
# Health
# ==============================================================

@app.get("/api/distributed/data-readiness")
def dashboard_distributed_data_readiness():
    """Read-only virtual distributed-data safety policy."""

    return distributed_data_policy.status()


@app.get("/api/distributed/perception")
def dashboard_perception():
    """Read-only ROS 2 YOLO perception status."""

    return perception_status()


@app.post(
    "/api/distributed/simulation/"
    "perception/{subsystem}/update"
)
def dashboard_virtual_perception_update(
    subsystem: str,
):
    """Inject one WSL2 virtual Jetson perception sample."""

    result=(
        virtual_jetson_perception.update(
            subsystem
        )
    )


    if not result["accepted"]:

        raise HTTPException(
            status_code=400,
            detail=result,
        )


    heartbeat=(
        distributed_health
        .inject_simulation_heartbeat(
            "JETSON_ORIN_NX"
        )
    )


    return {
        **result,
        "virtual_jetson_heartbeat":
            heartbeat,
    }


@app.post(
    "/api/distributed/simulation/"
    "perception/reset"
)
def dashboard_virtual_perception_reset():
    """Reset WSL2 virtual Jetson perception telemetry."""

    return (
        virtual_jetson_perception
        .reset()
    )


@app.get("/api/distributed/health")
def dashboard_distributed_health():
    """Read-only NanoPC/Jetson distributed health."""

    return distributed_health.status()


@app.post(
    "/api/distributed/simulation/"
    "heartbeat/{computer}"
)
def dashboard_simulation_computer_heartbeat(
    computer: str,
):
    """SIMULATION ONLY remote-computer heartbeat."""

    result=(
        distributed_health
        .inject_simulation_heartbeat(
            computer
        )
    )


    if not result["accepted"]:

        raise HTTPException(
            status_code=400,
            detail=result,
        )


    return result


@app.get("/api/distributed/ros2-map")
def dashboard_distributed_ros2_map():
    """Read-only target NanoPC/Jetson ROS 2 ownership map."""

    return distributed_ros2_contract.status()


@app.get("/api/distributed/architecture")
def dashboard_distributed_architecture():
    """Read-only NanoPC/Jetson distributed-system contract."""

    return distributed_system_contract.status()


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


def _json_safe_telemetry_value(value):
    """
    Convert telemetry into strict JSON-compatible values.

    Non-finite floating-point measurements such as ENCOS
    effort=NaN represent unavailable sensor data. Preserve
    that semantic as JSON null rather than inventing 0.0.
    """
    if isinstance(value, float):
        if not math.isfinite(value):
            return None
        return value

    if isinstance(value, dict):
        return {
            key: _json_safe_telemetry_value(item)
            for key, item in value.items()
        }

    if isinstance(value, list):
        return [
            _json_safe_telemetry_value(item)
            for item in value
        ]

    if isinstance(value, tuple):
        return [
            _json_safe_telemetry_value(item)
            for item in value
        ]

    return value


@app.get("/api/telemetry")
def telemetry():
    return _json_safe_telemetry_value(
        runtime.telemetry()
    )



@app.get("/api/motions/database-source")
def motion_database_source():
    return motion_view.source_status()


# ==============================================================
# Pose API
# ==============================================================

@app.get("/api/motions/poses")
def poses():
    return motion_view.list_poses()


@app.post("/api/motions/poses")
def create_pose(p: PoseIn):
    try:
        return motion_view.save_pose(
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
        return motion_view.save_pose(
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
    return motion_view.list_actions()


@app.post("/api/motions/actions")
def create_action(a: ActionIn):
    try:
        return motion_view.save_action(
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
        return motion_view.save_action(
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

        # semantic velocity rejection
    _velocity_result = {**result, 'physical_output': False, 'command': c.model_dump(), 'active_source': runtime.command_source}

    if (
        isinstance(_velocity_result, dict)
        and
        _velocity_result.get('accepted') is False
    ):
        return JSONResponse(
            status_code=409,
            content={
                'detail': _velocity_result,
            },
        )

    return _velocity_result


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



async def _sync_runtime_watchdog():
    """Read the existing runtime telemetry watchdog.

    This directly invokes the existing GET /api/telemetry
    endpoint function rather than implementing a second
    independent watchdog timer.
    """

    telemetry_endpoint = None

    for route in app.routes:

        if (
            getattr(route, "path", "")
            == "/api/telemetry"
            and
            "GET"
            in getattr(
                route,
                "methods",
                set(),
            )
        ):
            telemetry_endpoint = (
                route.endpoint
            )
            break


    if telemetry_endpoint is None:

        return software_safety_bridge.watchdog_probe_failed(
            "GET /api/telemetry endpoint not found"
        )


    signature = inspect.signature(
        telemetry_endpoint
    )


    required = [
        parameter
        for parameter
        in signature.parameters.values()
        if (
            parameter.default
            is inspect.Parameter.empty
            and
            parameter.kind
            not in (
                inspect.Parameter.VAR_POSITIONAL,
                inspect.Parameter.VAR_KEYWORD,
            )
        )
    ]


    if required:

        return software_safety_bridge.watchdog_probe_failed(
            "telemetry endpoint requires arguments"
        )


    try:
        result = telemetry_endpoint()

        if inspect.isawaitable(
            result
        ):
            result = await result

    except Exception as exc:

        return software_safety_bridge.watchdog_probe_failed(
            "runtime telemetry watchdog probe failed: "
            + str(exc)
        )


    return software_safety_bridge.sync_watchdog_from_telemetry(
        result
    )


@app.middleware("http")
async def software_stop_safety_bridge(
    request,
    call_next,
):
    """Observe accepted software motion commands.

    This does not change existing command endpoint behavior.
    """

    response = await call_next(
        request
    )

    if (
        request.method == "POST"
        and
        response.status_code < 400
    ):

        path = request.url.path

        if path == "/api/commands/stop":

            software_safety_bridge.mark_stop()
            calibration_mode_coordinator.release_for_stop()
            walking_execution_mode_owner.release_for_stop()
            action_execution_mode_owner.release_for_stop("software STOP")

        elif path == "/api/commands/velocity":

            software_safety_bridge.mark_motion_resume(
                "velocity"
            )


    return response


@app.middleware("http")
async def centralized_command_safety_interlock(
    request,
    call_next,
):
    """Centralized software command safety gate."""

    command_class = (
        command_safety_interlock.classify(
            request.method,
            request.url.path,
        )
    )


    if command_class is not None:

        decision = (
            command_safety_interlock.evaluate(
                command_class
            )
        )


        if not decision["allowed"]:

            return JSONResponse(
                status_code=423,
                content={
                    "detail": {
                        "accepted": False,
                        **decision,
                    }
                },
            )


    return await call_next(
        request
    )


@app.middleware("http")
async def action_execution_operating_mode_ownership(
    request,
    call_next,
):
    """Own ACTION mode for an action-run request lifetime."""

    path = request.url.path


    is_action_run = (
        request.method == "POST"
        and
        path.startswith(
            "/api/motions/actions/"
        )
        and
        path.endswith(
            "/run"
        )
    )


    if not is_action_run:

        return await call_next(
            request
        )


    parts = [
        part
        for part in path.split("/")
        if part
    ]


    try:
        action_id = int(
            parts[-2]
        )

    except (
        ValueError,
        IndexError,
    ):

        return JSONResponse(
            status_code=400,
            content={
                "detail": {
                    "accepted": False,
                    "reason":
                        "invalid action ID",
                }
            },
        )


    ownership = (
        action_execution_mode_owner.acquire(
            action_id
        )
    )


    if not ownership[
        "accepted"
    ]:

        return JSONResponse(
            status_code=409,
            content={
                "detail": ownership
            },
        )


    release_reason = (
        "normal completion"
    )


    try:

        response = await call_next(
            request
        )


        if response.status_code >= 400:

            release_reason = (
                "HTTP "
                + str(
                    response.status_code
                )
            )


        return response


    except Exception:

        release_reason = (
            "action execution exception"
        )

        raise


    finally:

        action_execution_mode_owner.release(
            action_id,
            reason=release_reason,
        )


@app.middleware("http")
async def walking_execution_operating_mode_ownership(
    request,
    call_next,
):
    """Own WALKING mode for accepted velocity-control traffic."""

    is_velocity=(
        request.method=="POST"
        and
        request.url.path
        =="/api/commands/velocity"
    )


    if not is_velocity:

        return await call_next(
            request
        )


    preparation=(
        walking_execution_mode_owner.prepare_velocity()
    )


    if not preparation["accepted"]:

        return JSONResponse(
            status_code=409,
            content={
                "detail": {
                    "accepted": False,
                    **preparation,
                }
            },
        )


    newly_acquired=(
        preparation["newly_acquired"]
    )


    try:

        response=await call_next(
            request
        )


        if response.status_code < 400:

            walking_execution_mode_owner.mark_velocity_accepted()


        elif newly_acquired:

            walking_execution_mode_owner.rollback_failed_request()


        return response


    except Exception:

        if newly_acquired:

            walking_execution_mode_owner.rollback_failed_request()

        raise


@app.get("/api/motions/ownership")
async def dashboard_unified_motion_ownership():
    """Canonical CALIBRATION/ACTION/WALKING ownership view."""

    watchdog_sync=(
        await _sync_runtime_watchdog()
    )


    walking_execution_mode_owner.sync_watchdog(
        watchdog_sync
    )


    calibration_mode_coordinator.reconcile()


    ownership=(
        motion_ownership_arbiter.status()
    )


    return {
        "mode":"simulation",
        "physical_output":False,

        **ownership,

        "watchdog_sync":
            watchdog_sync,

        "warning":(
            "software motion-ownership arbitration only; "
            "physical actuator output remains disabled"
        ),
    }


@app.get("/api/calibration/ownership")
def dashboard_calibration_ownership_status():
    """Read-only calibration ownership consistency status."""

    return {
        "mode":"simulation",
        "physical_output":False,

        **calibration_mode_coordinator.status(),

        "warning":(
            "calibration ownership is software/simulation "
            "coordination only; physical motor output "
            "remains disabled"
        ),
    }


@app.get("/api/motions/walking-ownership")
async def dashboard_walking_mode_ownership_status():
    """Read-only walking/velocity ownership status."""

    watchdog_sync=(
        await _sync_runtime_watchdog()
    )

    walking_execution_mode_owner.sync_watchdog(
        watchdog_sync
    )

    walking_execution_mode_owner.reconcile()


    return {
        "mode":"simulation",
        "physical_output":False,

        **walking_execution_mode_owner.status(),

        "watchdog_sync":
            watchdog_sync,

        "warning":(
            "WALKING indicates software velocity-control "
            "ownership; physical motor output remains disabled"
        ),
    }


@app.get("/api/motions/action-ownership")
def dashboard_action_mode_ownership_status():
    """Read-only action operating-mode ownership status."""

    return {
        "mode": "simulation",
        "physical_output": False,

        **action_execution_mode_owner.status(),

        "warning": (
            "ACTION mode ownership is a software "
            "coordination mechanism; physical motor "
            "output remains disabled"
        ),
    }


@app.get("/api/safety/command-interlock")
def dashboard_command_safety_interlock():
    """Read-only centralized command-interlock status."""

    return {
        "mode": "simulation",
        "physical_output": False,

        "decisions":
            command_safety_interlock.status(),

        "warning": (
            "software command interlock only; "
            "physical actuator safety remains independent"
        ),
    }


@app.middleware("http")
async def software_fault_recovery_authorization(
    request,
    call_next,
):
    """Authorize software FAULT -> IDLE recovery."""

    is_fault_clear=(
        request.method=="POST"
        and
        request.url.path
        =="/api/safety/simulation/fault/clear"
    )


    if not is_fault_clear:

        return await call_next(
            request
        )


    authorization=(
        safety_recovery_guard.authorize()
    )


    if not authorization["allowed"]:

        return JSONResponse(
            status_code=423,
            content={
                "detail": {
                    "accepted":
                        False,

                    "recovery_authorization":
                        authorization,
                }
            },
        )


    return await call_next(
        request
    )


@app.middleware("http")
async def safety_event_audit_middleware(
    request,
    call_next,
):
    """Record software safety state changes after HTTP requests."""

    response = await call_next(
        request
    )

    try:
        safety_event_history.capture(
            source=(
                request.method
                + " "
                + request.url.path
            )
        )

    except Exception:
        # Audit collection must not break the request path.
        pass

    return response


@app.get("/api/safety/supervisor")
async def dashboard_safety_supervisor():
    """Canonical read-only safety supervisor snapshot."""

    watchdog_sync=(
        await _sync_runtime_watchdog()
    )

    walking_execution_mode_owner.sync_watchdog(
        watchdog_sync
    )

    calibration_mode_coordinator.reconcile()

    result=(
        safety_supervisor_snapshot.snapshot()
    )

    return {
        **result,
        "watchdog_sync":
            watchdog_sync,
    }


@app.get("/api/safety/readiness")
async def dashboard_safety_readiness():
    """Canonical supervisory software readiness."""

    watchdog_sync=(
        await _sync_runtime_watchdog()
    )

    walking_execution_mode_owner.sync_watchdog(
        watchdog_sync
    )

    calibration_mode_coordinator.reconcile()

    result=(
        safety_readiness_gate.status()
    )

    return {
        "mode":"simulation",
        "physical_output":False,
        **result,
        "watchdog_sync":
            watchdog_sync,
        "warning":(
            "software supervisory readiness only; "
            "physical safety remains unvalidated"
        ),
    }


@app.get("/api/safety/events")
def dashboard_safety_events(
    limit: int = 50,
):
    """Read-only bounded software safety event history."""

    return {
        "mode":"simulation",
        "physical_output":False,
        **safety_event_history.events(
            limit=limit
        ),
    }


@app.get("/api/safety/recovery-authorization")
def dashboard_safety_recovery_authorization():
    """Read-only current software-fault recovery authorization."""

    authorization=(
        safety_recovery_guard.authorize()
    )


    return {
        "mode":"simulation",
        "physical_output":False,

        "authorization":
            authorization,

        "guard":
            safety_recovery_guard.status(),

        "warning":(
            "software FAULT recovery authorization only; "
            "physical E-stop reset remains forbidden"
        ),
    }


@app.post("/api/safety/simulation/fall/{state}")
def simulation_fall_state(
    state: str,
):
    """SIMULATION ONLY fall-state injection for recovery tests."""

    value=state.lower()


    if value in (
        "true",
        "1",
        "on",
        "detected",
    ):

        fall=True


    elif value in (
        "false",
        "0",
        "off",
        "clear",
    ):

        fall=False


    else:

        raise HTTPException(
            status_code=400,
            detail=(
                "state must be true/false"
            ),
        )


    safety_state.set_fall_detected(
        fall
    )


    return {
        "accepted":
            True,

        "fall_detected":
            fall,

        "simulation_only":
            True,

        "physical_output":
            False,

        "physical_estop_affected":
            False,
    }


@app.get("/api/safety/motion-ownership-guard")
def dashboard_motion_ownership_guard_status():
    """Check and expose motion-ownership safety guard."""

    result=(
        motion_ownership_guard.check()
    )


    return {
        "mode":"simulation",
        "physical_output":False,

        **result,

        "guard":
            motion_ownership_guard.status(),

        "warning":(
            "software ownership safety guard only; "
            "physical E-stop remains independent"
        ),
    }


@app.post(
    "/api/safety/simulation/"
    "motion-ownership-violation/{kind}"
)
def simulation_motion_ownership_violation(
    kind: str,
):
    """SIMULATION ONLY ownership-invariant violation injection."""

    kind=kind.upper()


    if kind=="MULTIPLE":

        snapshot={
            "robot_mode":
                "WALKING",

            "active_owners":
                [
                    "ACTION",
                    "WALKING",
                ],

            "active_count":
                2,

            "exclusive":
                False,

            "owner_matches_mode":
                False,

            "fault_estop_owner_free":
                True,

            "invariant_ok":
                False,
        }


    elif kind=="MODE_MISMATCH":

        snapshot={
            "robot_mode":
                "WALKING",

            "active_owners":
                [
                    "ACTION",
                ],

            "active_count":
                1,

            "exclusive":
                True,

            "owner_matches_mode":
                False,

            "fault_estop_owner_free":
                True,

            "invariant_ok":
                False,
        }


    elif kind=="FAULT_OWNER":

        snapshot={
            "robot_mode":
                "FAULT",

            "active_owners":
                [
                    "ACTION",
                ],

            "active_count":
                1,

            "exclusive":
                True,

            "owner_matches_mode":
                False,

            "fault_estop_owner_free":
                False,

            "invariant_ok":
                False,
        }


    else:

        raise HTTPException(
            status_code=400,
            detail={
                "accepted":
                    False,

                "reason":(
                    "kind must be MULTIPLE, "
                    "MODE_MISMATCH, or FAULT_OWNER"
                ),
            },
        )


    result=(
        motion_ownership_guard.evaluate(
            snapshot,
            source="SIMULATION",
        )
    )


    return {
        **result,

        "simulation_only":
            True,

        "physical_output":
            False,
    }


@app.get("/api/safety/software-fault")
def dashboard_software_fault_status():
    """Return canonical software fault / operating-mode state."""

    return {
        "mode": "simulation",
        "physical_output": False,

        **software_fault_bridge.status(),

        "warning": (
            "software fault state only; physical "
            "E-stop remains independent"
        ),
    }


@app.post("/api/safety/simulation/fault/clear")
def simulation_clear_software_fault():
    """SIMULATION ONLY: explicit software fault recovery."""

    result = (
        software_fault_bridge.clear_fault()
    )

    if not result["accepted"]:

        raise HTTPException(
            status_code=409,
            detail=result,
        )

    return {
        **result,
        "simulation_only": True,
        "physical_output": False,
    }


@app.post("/api/safety/simulation/fault/{severity}")
def simulation_inject_software_fault(
    severity: str,
):
    """SIMULATION ONLY software fault injection."""

    severity = (
        severity.upper()
    )

    if severity not in (
        "WARN",
        "ERROR",
        "CRITICAL",
    ):

        raise HTTPException(
            status_code=400,
            detail={
                "accepted": False,
                "reason": (
                    "severity must be WARN, "
                    "ERROR, or CRITICAL"
                ),
            },
        )


    result = (
        software_fault_bridge.set_fault(
            severity,
            code=(
                "DASHBOARD_SIM_"
                + severity
            ),
            message=(
                "Dashboard 02-20 "
                + severity
                + " simulation fault"
            ),
        )
    )


    if not result["accepted"]:

        raise HTTPException(
            status_code=409,
            detail=result,
        )


    return {
        **result,
        "simulation_only": True,
        "physical_output": False,
    }


@app.get("/api/safety/software-runtime")
async def dashboard_software_runtime_safety():
    """Read-only software STOP/watchdog bridge state."""

    watchdog_sync = (
        await _sync_runtime_watchdog()
    )

    canonical = (
        safety_state.status()
    )

    return {
        "mode": "simulation",
        "physical_output": False,

        "software":
            canonical["software"],

        "bridge":
            software_safety_bridge.status(),

        "watchdog_sync":
            watchdog_sync,

        "warning": (
            "software STOP/watchdog only; "
            "physical E-stop remains independent"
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
async def dashboard_safety_status():
    """Return synchronized canonical dashboard safety state."""

    watchdog_sync = (
        await _sync_runtime_watchdog()
    )

    walking_execution_mode_owner.sync_watchdog(
        watchdog_sync
    )

    motion_ownership_guard.check()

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

    # Real physical safety is still unavailable.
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

        "software_runtime_bridge":
            software_safety_bridge.status(),

        "watchdog_sync":
            watchdog_sync,

        "warning": (
            "software STOP and runtime watchdog are "
            "integrated; physical E-stop remains "
            "independent and unvalidated"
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






@app.get("/api/motions/position/joint-limits")
def get_motions_position_joint_limits():
    """Return the exact Layer 05-03 23-joint position limits.

    The source of truth is:

        ros2_ws/src/humanoid_dashboard_bridge/
        humanoid_dashboard_bridge/
        position_trajectory_contract.py

    This endpoint intentionally does NOT use the historical
    generic Dashboard joint-limit table.
    """

    import importlib.util
    from pathlib import Path

    project_root = (
        Path(__file__)
        .resolve()
        .parents[3]
    )

    contract_path = (
        project_root
        /
        "ros2_ws"
        /
        "src"
        /
        "humanoid_dashboard_bridge"
        /
        "humanoid_dashboard_bridge"
        /
        "position_trajectory_contract.py"
    )

    POSITION_COMMAND_JOINTS = None
    POSITION_LIMITS_RAD = None

    source_name = None

    # ---------------------------------------------------------
    # Prefer the source-tree contract.
    #
    # Loading it fresh for every request means that if the
    # contract file changes while the backend is running,
    # the next dashboard poll sees the new values.
    # ---------------------------------------------------------

    if contract_path.is_file():

        spec = importlib.util.spec_from_file_location(
            "_dashboard_live_position_trajectory_contract",
            contract_path,
        )

        if (
            spec is None
            or
            spec.loader is None
        ):
            raise RuntimeError(
                "unable to load Layer 05-03 position contract"
            )

        module = importlib.util.module_from_spec(
            spec
        )

        spec.loader.exec_module(
            module
        )

        POSITION_COMMAND_JOINTS = (
            module.POSITION_COMMAND_JOINTS
        )

        POSITION_LIMITS_RAD = (
            module.POSITION_LIMITS_RAD
        )

        source_name = str(
            contract_path
        )

    else:

        # Fallback for an installed/deployed environment
        # where the source tree is not mounted.

        from humanoid_dashboard_bridge.position_trajectory_contract import (
            POSITION_COMMAND_JOINTS,
            POSITION_LIMITS_RAD,
        )

        source_name = (
            "installed:"
            "humanoid_dashboard_bridge."
            "position_trajectory_contract"
        )


    if len(POSITION_COMMAND_JOINTS) != 23:
        raise RuntimeError(
            "Layer 05-03 command-joint count is not 23"
        )


    if len(POSITION_LIMITS_RAD) != 23:
        raise RuntimeError(
            "Layer 05-03 position-limit count is not 23"
        )


    joints = []


    for joint_name in POSITION_COMMAND_JOINTS:

        if joint_name not in POSITION_LIMITS_RAD:
            raise RuntimeError(
                f"missing position limit for {joint_name}"
            )


        raw_limit = (
            POSITION_LIMITS_RAD[
                joint_name
            ]
        )


        # Expected contract representation:
        #
        #     joint_name: (minimum, maximum)
        #
        # The dictionary form is also accepted defensively.

        if isinstance(
            raw_limit,
            dict,
        ):

            lower = (
                raw_limit.get(
                    "min"
                )
                if
                "min"
                in
                raw_limit
                else
                raw_limit.get(
                    "lower"
                )
            )

            upper = (
                raw_limit.get(
                    "max"
                )
                if
                "max"
                in
                raw_limit
                else
                raw_limit.get(
                    "upper"
                )
            )

        else:

            if (
                not hasattr(
                    raw_limit,
                    "__len__",
                )
                or
                len(raw_limit) != 2
            ):
                raise RuntimeError(
                    f"invalid position-limit structure for "
                    f"{joint_name}: {raw_limit!r}"
                )

            lower = raw_limit[0]
            upper = raw_limit[1]


        lower = float(
            lower
        )

        upper = float(
            upper
        )


        joints.append({
            "joint_name":
                joint_name,

            "q_min":
                lower,

            "q_max":
                upper,
        })


    return {
        "schema_version":
            "humanoid.dashboard."
            "position-joint-limits.v1",

        "source":
            source_name,

        "contract":
            "Layer 05-03",

        "joint_count":
            len(joints),

        "joints":
            joints,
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



@app.get("/api/perception/debug/status")
def dashboard_perception_debug_status():
    """Status of the real ROS 2 YOLO debug-image feed."""

    return perception_debug_status()


@app.get("/api/perception/debug/frame")
def dashboard_perception_debug_frame():
    """Latest image received from /perception/debug_image."""

    return perception_debug_frame()



# Dashboard observed ROS publish-rate API
from app.publish_rate_api import publish_rate_status


@app.get("/api/publish-rates")
def dashboard_publish_rate_status():
    return publish_rate_status()

# Layer 09-07.07.10.06.02C production motion-action routes
from .motion_action_service_api import (
    motion_action_service_status,
    start_saved_motion_action,
    stop_saved_motion_action,
)

app.add_api_route(
    "/api/motions/executor/status",
    motion_action_service_status,
    methods=["GET"],
)

app.add_api_route(
    "/api/motions/actions/{action_id}/start",
    start_saved_motion_action,
    methods=["POST"],
)

app.add_api_route(
    "/api/motions/actions/stop",
    stop_saved_motion_action,
    methods=["POST"],
)


# OVERVIEW_PASS16H_ROBOT_STATE_BEFORE_SPA
# IMPORTANT:
# Register this API before the SPA catch-all route
# @app.get("/{path:path}"), otherwise the SPA index.html
# intercepts /api/robot/state.
#
# Read-only / observation-only endpoint.
from .robot_state_api import (
    robot_state as _robot_state_endpoint_pass16h,
)

if not any(
    getattr(
        route,
        "path",
        None,
    )
    == "/api/robot/state"
    for route in app.routes
):
    app.add_api_route(
        "/api/robot/state",
        _robot_state_endpoint_pass16h,
        methods=[
            "GET",
        ],
        name="robot_state",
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

# OVERVIEW_PASS16_ROBOT_STATE_API
# Read-only whole-body state observation.
# This route has no motion/safety-gate authority.
from .robot_state_api import (
    router as robot_state_router,
)

app.include_router(
    robot_state_router
)

# OVERVIEW_PASS16E_FINAL_ROBOT_STATE_ROUTE
# Final registration guard for the read-only Robot State API.
# Placed at the literal end of main.py so it runs after the
# final FastAPI app object has been constructed.
from .robot_state_api import (
    router as _robot_state_router_pass16e,
)

if not any(
    getattr(
        route,
        "path",
        None,
    )
    == "/api/robot/state"
    for route in app.routes
):
    app.include_router(
        _robot_state_router_pass16e
    )

# OVERVIEW_PASS16F_DIRECT_ROBOT_STATE_ROUTE
# Direct registration is required in this local FastAPI/Starlette
# environment because include_router() has previously been observed
# to omit routes. This endpoint is read-only / observation-only.
from .robot_state_api import (
    robot_state as _robot_state_endpoint_pass16f,
)

if not any(
    getattr(
        route,
        "path",
        None,
    )
    == "/api/robot/state"
    for route in app.routes
):
    app.add_api_route(
        "/api/robot/state",
        _robot_state_endpoint_pass16f,
        methods=[
            "GET",
        ],
        name="robot_state",
    )

# LAYER 09-08.07 CALIBRATION V2 ROUTER
app.include_router(calibration_v2_router)
