# Humanoid Robot Dashboard — Full Section Roadmap

> **Updated status — 2026-09-03**
>
> Current development environment: **Windows Dev PC + WSL2 (Ubuntu 22.04 / ROS 2 Humble)**  
> Real **NanoPC T6** and **Jetson Orin NX** hardware are **not yet available**.  
> Therefore, **Dashboard 02 is developed and validated entirely on WinDevPC + WSL2 using simulation, mocks, virtual fixtures, and software contracts**.  
> Real NanoPC T6 / Jetson Orin NX integration begins in **Dashboard 03**.
>
> Current Dashboard 02 progress: **02-01 through 02-39 complete/validated**  
> Next section: **02-40 — Virtual Jetson Perception Telemetry Contract**
>
> Current physical output state: `physical_output:false`

---

# Dashboard 01 — Requirements & System Architecture

| Section | Title | Purpose |
|---|---|---|
| **01-01** | Dashboard Project Scope | Define what the dashboard will and will not control |
| **01-02** | Functional Requirements | Monitoring, control, calibration, poses, actions, walking, logs |
| **01-03** | Non-Functional Requirements | Performance, reliability, offline operation, maintainability |
| **01-04** | User Interface Requirements | Tabs, screens, indicators, controls, warnings |
| **01-05** | Overall System Architecture | Browser ↔ backend ↔ ROS 2 ↔ robot architecture |
| **01-06** | NanoPC T6 Responsibility | Future dashboard backend, ROS bridge, control/supervision roles |
| **01-07** | Jetson Orin NX Responsibility | Future perception, AI, high-compute workloads |
| **01-08** | Windows Browser Responsibility | Human interface, visualization, MuJoCo rendering |
| **01-09** | Backend Architecture | FastAPI services, runtime, database, WebSocket |
| **01-10** | Frontend Architecture | React, TypeScript, Vite, UI structure |
| **01-11** | Database Architecture | Pose/action/configuration/history storage |
| **01-12** | MuJoCo Architecture | Robot model, mirror mode, preview mode |
| **01-13** | ROS 2 Interface Architecture | Topics, services, actions, diagnostics |
| **01-14** | Joint-Control Architecture | q/q_des, Kp, Kd, feedforward, state monitoring |
| **01-15** | Pose Architecture | Pose representation, versioning, persistence |
| **01-16** | Action Architecture | Action sequences, interpolation, execution |
| **01-17** | Walking-Control Architecture | vx/vy/wz command flow |
| **01-18** | Joystick Architecture | Joystick ownership and dashboard arbitration |
| **01-19** | Command Arbitration Architecture | Source priorities and ownership |
| **01-20** | Watchdog Architecture | Command expiry and safe zeroing |
| **01-21** | Software STOP Architecture | Operational STOP semantics |
| **01-22** | Physical E-Stop Architecture | Independent latched hardware safety system |
| **01-23** | Robot Mode Architecture | IDLE, CALIBRATION, ACTION, WALKING, FAULT, ESTOP |
| **01-24** | Sensor Monitoring Architecture | Camera, LiDAR, IMU, audio, BMS |
| **01-25** | Diagnostics Architecture | OK/WARN/ERROR/STALE aggregation |
| **01-26** | Compute Monitoring Architecture | NanoPC and Jetson CPU/RAM/GPU/temperature |
| **01-27** | Network Architecture | NanoPC ↔ Jetson ↔ browser ↔ ROS 2 |
| **01-28** | Offline Installation Architecture | Package caches, local dependencies, no internet |
| **01-29** | Security Architecture | Access control, CORS, network restrictions |
| **01-30** | Logging Architecture | Runtime logs, fault history, event history |
| **01-31** | Configuration Architecture | Parameter storage and validation |
| **01-32** | Failure-Recovery Architecture | Restart, reconnect, degraded operation |
| **01-33** | Safety Requirements | Hard safety boundaries and forbidden actions |
| **01-34** | Performance Requirements | Rates, latency, FPS, resource limits |
| **01-35** | Acceptance Criteria | Definition of software/hardware/project PASS |
| **01-36** | Architecture Baseline | Freeze approved architecture before production |

**Current status:** largely defined through development, but should later be formally frozen/documented.

---

# Dashboard 02 — Software Development on WinDevPC + WSL2

## Dashboard 02 development rule

Everything in Dashboard 02 must be developable without the real NanoPC T6 or Jetson Orin NX.

```text
Windows Dev PC
    │
    ├── Windows Browser
    │
    └── WSL2 Ubuntu 22.04
          ├── ROS 2 Humble
          ├── FastAPI backend
          ├── SQLite
          ├── React / Vite frontend
          ├── MuJoCo
          ├── virtual robot interfaces
          ├── virtual NanoPC role
          └── virtual Jetson role
```

Target deployment architecture remains:

```text
Browser / Windows PC
        │
        │ HTTP / WebSocket
        ▼
NanoPC T6
CONTROL + SOFTWARE SAFETY AUTHORITY
        │
        │ Ethernet / ROS 2 DDS
        ▼
Jetson Orin NX
PERCEPTION + AI COMPUTE
```

Authority boundary:

```text
Browser ───────────────X──> Motors
Jetson Orin NX ────────X──> Motors

Browser / autonomy / Jetson request
        ↓
NanoPC T6 command arbitration
        ↓
NanoPC T6 safety interlock
        ↓
NanoPC T6 operating mode / ownership
        ↓
ros2_control
        ↓
Actuator hardware
```

Current Dashboard 02 physical state:

```text
physical_output                      false
NanoPC T6 physical deployment        PENDING
Jetson Orin NX physical deployment   PENDING
NanoPC ↔ Jetson Ethernet             PENDING
ROS 2 DDS multi-computer validation  PENDING
Physical E-stop                      UNKNOWN / UNVALIDATED
Dashboard physical E-stop clear      FORBIDDEN
Dashboard physical E-stop reset      FORBIDDEN
```

| Section | Title | Status |
|---|---|---|
| **02-01** | FastAPI Backend Foundation | ✅ Complete |
| **02-02** | SQLite Database & Motion Data Foundation | ✅ Complete |
| **02-03** | React/Vite Browser Runtime & MuJoCo Startup | ✅ Complete |
| **02-04** | Live MuJoCo Robot-State Mirror | ✅ Complete |
| **02-05** | Pose Library & Pose Editor | ✅ Complete |
| **02-06** | Action Library & Action Editor | ✅ Complete |
| **02-07** | Command Routing, Arbitration & Watchdog | ✅ Complete |
| **02-08** | Joint Control & Calibration Backend | ✅ Complete |
| **02-09** | Frontend Joint Control & Calibration | ✅ Software/Simulation Validated |
| **02-10** | Joint Gain Contract Alignment | ✅ Software/Simulation Validated |
| **02-11** | Joint Position / Velocity / Torque / Command Limits | ✅ Software/Simulation Validated |
| **02-12** | Simulation / Physical Joint-Limit Source Separation | ✅ Software/Simulation Validated |
| **02-13** | Calibration Backend Safety State Machine | ✅ Software/Simulation Validated |
| **02-14** | Calibration Frontend State Integration | ✅ Software/Simulation Validated |
| **02-15** | Robot Operating-Mode Manager | ✅ Software/Simulation Validated |
| **02-16** | Safety-State Data Model | ✅ Software/Simulation Validated |
| **02-17** | Dashboard Safety Status Panel | ✅ Software/Simulation Validated |
| **02-18** | Physical E-Stop Status Software Interface | ✅ Software Interface Validated / Physical Pending |
| **02-19** | Software STOP / Watchdog Safety-State Integration | ✅ Software/Simulation Validated |
| **02-20** | Fault-State / Operating-Mode Integration | ✅ Software/Simulation Validated |
| **02-21** | Command Safety Interlock | ✅ Software/Simulation Validated |
| **02-22** | Action Execution Operating-Mode Ownership | ✅ Software/Simulation Validated |
| **02-23** | Walking Operating-Mode Ownership | ✅ Software/Simulation Validated |
| **02-24** | Calibration Operating-Mode Ownership Hardening | ✅ Software/Simulation Validated |
| **02-25** | Unified Motion-Ownership Arbitration | ✅ Software/Simulation Validated |
| **02-26** | Motion-Ownership Violation Fault Escalation | ✅ Software/Simulation Validated |
| **02-27** | Safety Recovery Authorization & Fault Reset Hardening | ✅ Software/Simulation Validated |
| **02-28** | Safety-State Transition Audit & Event History | ✅ Software/Simulation Validated |
| **02-29** | Supervisory Safety Readiness Gate | ✅ Software/Simulation Validated |
| **02-30** | Canonical Safety Supervisor Snapshot | ✅ Software/Simulation Validated |
| **02-31** | Frontend Safety Supervisor API Contract | ✅ Software Validated |
| **02-32** | Frontend Unified Safety / Readiness / Ownership Panel | ✅ Software Validated |
| **02-33** | Frontend Safety Event History Viewer | ✅ Software Validated |
| **02-34** | Frontend Command Admission Policy | ✅ Software Validated |
| **02-35** | Frontend Software STOP / Fault-Recovery Controls | ✅ Software Validated |
| **02-36** | Frontend Safety Policy Integrated Acceptance | ✅ Software Validated |
| **02-37** | Future NanoPC T6 / Jetson Orin NX Distributed-System Contract | ✅ WSL2 Architecture Validated |
| **02-38** | Future ROS 2 Multi-Computer Node & Topic Ownership Map | ✅ WSL2 Architecture Validated |
| **02-39** | Virtual NanoPC ↔ Jetson Health / Heartbeat Interface | ✅ WSL2 Simulation Validated |
| **02-40** | **Virtual Jetson Perception Telemetry Contract** | ✅ passed |
| **02-41** | Virtual Distributed Stale-Data / Communication-Loss Policy | ✅ passed |
| **02-42** | Frontend Virtual NanoPC / Jetson Computer Status Panel | ✅ passed |
| **02-43** | ROS 2 Bridge Package Foundation | ✅ passed |
| **02-44** | ROS Topic Subscription Framework | ✅ passed |
| **02-45** | ROS Publisher Framework | ✅ passed |
| **02-46** | ROS Service Client Framework | Planned |
| **02-47** | ROS Action Client Framework | Planned |
| **02-48** | ROS Diagnostics Bridge | Planned |
| **02-49** | Virtual `/joint_states` Integration | Planned |
| **02-50** | Virtual ros2_control State Integration | Planned |
| **02-51** | Virtual ros2_control Command Interface | Planned |
| **02-52** | Safety-Gated Virtual Joint Command Path | Planned |
| **02-53** | Virtual Motion Command Arbitration | Planned |
| **02-54** | Walking Command ROS 2 Backend | Planned |
| **02-55** | Walking Control Frontend Integration | Planned |
| **02-56** | Virtual Joystick ROS 2 Integration | Planned |
| **02-57** | Pose Execution Through Virtual ROS 2 Path | Planned |
| **02-58** | Action Execution Through Virtual ROS 2 Path | Planned |
| **02-59** | Action Cancellation & STOP Integration | Planned |
| **02-60** | Virtual RealSense Telemetry Backend | Planned |
| **02-61** | RealSense RGB Browser View | Planned |
| **02-62** | RealSense Depth Browser View | Planned |
| **02-63** | Virtual LiDAR Telemetry & Browser Visualization | Planned |
| **02-64** | Virtual GX5-25 IMU Telemetry & Orientation Visualization | Planned |
| **02-65** | Virtual XVF3800 Microphone / VAD / DOA Visualization | Planned |
| **02-66** | Virtual Speaker Status & Control | Planned |
| **02-67** | Virtual BMS Telemetry & Battery Dashboard | Planned |
| **02-68** | Virtual NanoPC T6 Compute Monitoring | Planned |
| **02-69** | Virtual Jetson Orin NX Compute Monitoring | Planned |
| **02-70** | Virtual Network & Distributed Health Aggregation | Planned |
| **02-71** | Fault Summary / Fault Detail / Fault History | Planned |
| **02-72** | Command History & Extended Event Logging | Planned |
| **02-73** | Configuration Backend / Frontend / Validation / Versioning | Planned |
| **02-74** | WebSocket & Backend Reconnection Handling | Planned |
| **02-75** | Simulation Time-Loop Decoupling | Planned |
| **02-76** | Simulation Fault-Injection Framework Hardening | Planned |
| **02-77** | API / Frontend Error Handling Standardization | Planned |
| **02-78** | Backend / Frontend / API / WebSocket / Database Test Expansion | Planned |
| **02-79** | Performance Profiling / Optimization / Production Build Preparation | Planned |
| **02-80** | Dashboard Software Acceptance on WinDevPC + WSL2 | Future |

## Current Dashboard 02 position

```text
02-01 ─────────── 02-39   COMPLETE / VALIDATED
02-40                     ← CURRENT / NEXT
02-41 ─────────── 02-80   REMAINING
```

---

# Dashboard 03 — Physical Robot Integration

This phase begins only when the real NanoPC T6 / Jetson Orin NX and associated robot hardware are available.

| Section | Title |
|---|---|
| **03-01** | NanoPC T6 Base-System Preparation |
| **03-02** | NanoPC Dashboard Backend Installation |
| **03-03** | NanoPC Production Frontend Installation |
| **03-04** | Jetson Orin NX Base-System / Network Preparation |
| **03-05** | NanoPC ↔ Jetson Ethernet Configuration |
| **03-06** | ROS_DOMAIN_ID / DDS Configuration |
| **03-07** | Distributed ROS 2 Discovery Test |
| **03-08** | Clock / Timestamp Synchronization |
| **03-09** | Real Joint-State Connection |
| **03-10** | Motor Controller Communication |
| **03-11** | ros2_control Hardware Interface Connection |
| **03-12** | Motor Enable Feedback Integration |
| **03-13** | Real Joint Limit Configuration |
| **03-14** | Real Encoder Feedback |
| **03-15** | Real Motor Temperature Feedback |
| **03-16** | Real Torque / Current Feedback |
| **03-17** | Real Calibration Integration |
| **03-18** | Real Pose Execution |
| **03-19** | Real Action Execution |
| **03-20** | Walking Controller Integration |
| **03-21** | Joystick Physical Integration |
| **03-22** | RealSense D435i Integration |
| **03-23** | RealSense RGB Validation |
| **03-24** | RealSense Depth Validation |
| **03-25** | SLAMTEC LPX-T1 Integration |
| **03-26** | LiDAR Real Scan Validation |
| **03-27** | MicroStrain GX5-25 Integration |
| **03-28** | IMU Physical Validation |
| **03-29** | XVF3800 Microphone Integration |
| **03-30** | Microphone Physical Validation |
| **03-31** | Speaker Hardware Integration |
| **03-32** | Speaker Physical Validation |
| **03-33** | BMS Physical Integration |
| **03-34** | BMS Voltage / Current / SOC Validation |
| **03-35** | Physical E-Stop Input Integration |
| **03-36** | Physical E-Stop Latched-State Feedback |
| **03-37** | Motor Safety Gate Integration |
| **03-38** | Physical Reset-Permission Feedback |
| **03-39** | NanoPC Compute Telemetry Validation |
| **03-40** | Jetson Compute Telemetry Validation |
| **03-41** | Network Loss / Recovery Integration |
| **03-42** | Sensor Disconnect / Recovery |
| **03-43** | Controller Disconnect / Recovery |
| **03-44** | Hardware Integration Checkpoint |
| **03-45** | Physical Robot Integration Acceptance |

Critical rule:

```text
Dashboard UI
    ↓
software command request
    ↓
NanoPC control / arbitration
    ↓
safety gate
    ↓
ros2_control
    ↓
hardware
```

The browser and Jetson must never directly bypass the NanoPC safety/control layer.

---

# Dashboard 04 — Integrated System Verification & Validation

| Section | Title |
|---|---|
| **04-01** | Cold Power-On Test |
| **04-02** | Warm Restart Test |
| **04-03** | Dashboard Startup Test |
| **04-04** | ROS 2 Startup Test |
| **04-05** | NanoPC / Jetson Connectivity Test |
| **04-06** | Sensor Startup Validation |
| **04-07** | Joint-State Validation |
| **04-08** | MuJoCo vs Real Joint-State Validation |
| **04-09** | Calibration Workflow Validation |
| **04-10** | Pose Execution Validation |
| **04-11** | Action Execution Validation |
| **04-12** | Walking Forward Validation |
| **04-13** | Walking Backward Validation |
| **04-14** | Lateral Walking Validation |
| **04-15** | Turning Validation |
| **04-16** | Dashboard Velocity Command Validation |
| **04-17** | Joystick Command Validation |
| **04-18** | Joystick Takeover Validation |
| **04-19** | Command Arbitration Validation |
| **04-20** | Command Watchdog Validation |
| **04-21** | Software STOP Validation |
| **04-22** | Action Cancellation Validation |
| **04-23** | Physical E-Stop Validation |
| **04-24** | E-Stop Latching Validation |
| **04-25** | E-Stop Reset-Permission Validation |
| **04-26** | Motor Enable / Gate Validation |
| **04-27** | Camera Failure Test |
| **04-28** | LiDAR Failure Test |
| **04-29** | IMU Failure Test |
| **04-30** | Microphone Failure Test |
| **04-31** | Speaker Failure Test |
| **04-32** | BMS Failure Test |
| **04-33** | Motor Controller Failure Test |
| **04-34** | NanoPC Failure Test |
| **04-35** | Jetson Failure Test |
| **04-36** | Ethernet Disconnect Test |
| **04-37** | ROS DDS Loss Test |
| **04-38** | Browser Disconnect Test |
| **04-39** | WebSocket Disconnect Test |
| **04-40** | Backend Restart Test |
| **04-41** | Database Failure Test |
| **04-42** | High CPU Load Test |
| **04-43** | High GPU Load Test |
| **04-44** | Thermal Warning Test |
| **04-45** | Low Battery Test |
| **04-46** | Fault Aggregation Validation |
| **04-47** | Fault History Validation |
| **04-48** | Recovery Procedure Validation |
| **04-49** | Long-Duration / Endurance Test |
| **04-50** | Integrated System Validation Gate |

---

# Dashboard 05 — Production Deployment & Operations

| Section | Title |
|---|---|
| **05-01** | Production Deployment Architecture |
| **05-02** | Frontend Production Build |
| **05-03** | Backend Production Packaging |
| **05-04** | Python Offline Wheel Bundle |
| **05-05** | Node / npm Offline Dependency Bundle |
| **05-06** | ROS 2 Offline Package Bundle |
| **05-07** | MuJoCo Runtime Asset Bundle |
| **05-08** | Dashboard Configuration Bundle |
| **05-09** | Database Initialization Package |
| **05-10** | NanoPC Offline Installation Script |
| **05-11** | Jetson Required Support Package |
| **05-12** | Offline Fresh-Install Validation |
| **05-13** | Backend systemd Service |
| **05-14** | ROS Bridge systemd Service |
| **05-15** | Dashboard Startup Ordering |
| **05-16** | Automatic Restart Policy |
| **05-17** | Service Failure Handling |
| **05-18** | Graceful Shutdown |
| **05-19** | Production IP Configuration |
| **05-20** | Hostname Configuration |
| **05-21** | ROS 2 Network Configuration |
| **05-22** | Firewall Rules |
| **05-23** | CORS / API Network Policy |
| **05-24** | Dashboard Access Restrictions |
| **05-25** | Operator Access Model |
| **05-26** | Configuration Backup |
| **05-27** | SQLite Backup |
| **05-28** | Restore Procedure |
| **05-29** | Log Directory Structure |
| **05-30** | Log Rotation |
| **05-31** | Fault Log Retention |
| **05-32** | Disk Space Monitoring |
| **05-33** | Production Health Check |
| **05-34** | Startup Self-Test |
| **05-35** | Service Diagnostics |
| **05-36** | Offline Software Update Process |
| **05-37** | Rollback Procedure |
| **05-38** | Configuration Migration |
| **05-39** | Maintenance Procedure |
| **05-40** | Production Deployment Acceptance |

---

# Dashboard 06 — Final Acceptance, Documentation & Release

| Section | Title |
|---|---|
| **06-01** | Requirements Traceability Review |
| **06-02** | Architecture Review |
| **06-03** | Source-Code Review |
| **06-04** | Software Test Review |
| **06-05** | ROS 2 Integration Review |
| **06-06** | Hardware Integration Review |
| **06-07** | Sensor Acceptance Review |
| **06-08** | Joint-Control Acceptance Review |
| **06-09** | Walking-Control Acceptance Review |
| **06-10** | Joystick Acceptance Review |
| **06-11** | Command Arbitration Acceptance |
| **06-12** | Watchdog Acceptance |
| **06-13** | Software STOP Acceptance |
| **06-14** | Physical E-Stop Acceptance |
| **06-15** | Safety-Gate Acceptance |
| **06-16** | BMS / Power Acceptance |
| **06-17** | Network Acceptance |
| **06-18** | NanoPC Acceptance |
| **06-19** | Jetson Acceptance |
| **06-20** | Performance Acceptance |
| **06-21** | Reliability Acceptance |
| **06-22** | Endurance Acceptance |
| **06-23** | Failure-Recovery Acceptance |
| **06-24** | Offline Installation Acceptance |
| **06-25** | Production Startup Acceptance |
| **06-26** | Security Review |
| **06-27** | Operator Manual |
| **06-28** | Installation Manual |
| **06-29** | Offline Installation Manual |
| **06-30** | Network Configuration Manual |
| **06-31** | Calibration Manual |
| **06-32** | Pose / Action Editor Manual |
| **06-33** | Fault-Recovery Manual |
| **06-34** | Maintenance Manual |
| **06-35** | Developer Architecture Document |
| **06-36** | ROS 2 Interface Document |
| **06-37** | API Specification |
| **06-38** | Database Schema Document |
| **06-39** | Safety Interface Document |
| **06-40** | Final Configuration Baseline |
| **06-41** | Final Source Baseline |
| **06-42** | Offline Package Baseline |
| **06-43** | Git Commit / Tag |
| **06-44** | Release Notes |
| **06-45** | Final Project Archive |
| **06-46** | Final Acceptance Report |
| **06-47** | Dashboard Project Release |

---

# Overall Project Flow

```text
Dashboard 01
Requirements & Architecture
        ↓
Dashboard 02
Software Development
Windows Dev PC + WSL2
        ↓
Dashboard 03
Physical NanoPC T6 / Jetson Orin NX Integration
        ↓
Dashboard 04
Integrated Verification & Validation
        ↓
Dashboard 05
Production Deployment
        ↓
Dashboard 06
Final Acceptance & Release
```

# Current Position

```text
Dashboard 01     largely defined
       ↓
Dashboard 02
   02-01 ... 02-39   COMPLETE / VALIDATED
   02-40             ← CURRENT / NEXT
   02-41 ... 02-80   REMAINING
       ↓
Dashboard 03         FUTURE — real NanoPC T6 / Jetson Orin NX
       ↓
Dashboard 04         FUTURE
       ↓
Dashboard 05         FUTURE
       ↓
Dashboard 06         FUTURE
```

**Active next work:**  
**Dashboard 02-40 — Virtual Jetson Perception Telemetry Contract**
