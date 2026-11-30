# Dashboard Architecture

## Data plane

```text
ROS 2 control (NanoPC) ── telemetry WebSocket ──► Windows Browser
                                                  ├─ React UI
                                                  └─ MuJoCo WASM + WebGL

Jetson Orin NX ── RGB/depth stream URLs ─────────► Windows Browser

Windows Browser ── REST command requests ────────► FastAPI (NanoPC)
FastAPI ── approved ROS service/action ───────────► Layer 04/05 (future physical integration)
```

## Motion data model

- Pose: reusable keyframe containing joint target(s), optional gain/feed-forward overrides and default duration.
- Action: ordered pose references with duration, interpolation and support-state metadata.
- Gait: start/cycle/stop actions plus feedback correction.

## Update rates

- Control loop: project-defined high rate (250/500/1000 Hz).
- Dashboard ROS summary: 20-50 Hz.
- WebSocket: default 20 Hz.
- Browser render: `requestAnimationFrame`, normally up to 60 FPS.

## MuJoCo mirror mode

1. Load MJCF once in the browser.
2. Resolve MuJoCo joint IDs to `jnt_qposadr`.
3. Write measured base/joint state into `MjData.qpos`.
4. Call `mj_forward()`.
5. Use `mjv_updateScene()` and Three.js to render.

Do not call `mj_step()` for real-robot mirror mode.
