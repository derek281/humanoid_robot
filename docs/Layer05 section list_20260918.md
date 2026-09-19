We will continue with the **final Layer 05 architecture** that we agreed:

```text
Layer 05 — Low-Level Control

05-01 Controller Manager

05-02 Joint State Broadcaster

05-03 Joint Trajectory Controller

05-04 Hand Controller Node

05-05 Joint Position Control Foundation
      (Completed)

05-06 LIPM/DCM Balance Controller
      (NEXT)

05-07 Whole Body Position Controller (WBPC)

05-08 Walking Controller

05-09 MPC Controller
```

---

# Development Plan — Sections We Will Do

## Layer 05-06 — LIPM/DCM Balance Controller

### 05-06.01 — Balance Controller Architecture Definition

### 05-06.02 — ROS 2 Node and Interface Design

### 05-06.03 — Robot State Input Interface

### 05-06.04 — Coordinate Frame Definition

### 05-06.05 — Center of Mass (COM) Estimation

### 05-06.06 — Support Polygon and Contact State

### 05-06.07 — Linear Inverted Pendulum Model (LIPM)

### 05-06.08 — Dynamic Capture Point (DCM)

### 05-06.09 — DCM Error Calculation

### 05-06.10 — Balance Feedback Controller

### 05-06.11 — Standing Balance Controller

### 05-06.12 — Balance State Machine

### 05-06.13 — Disturbance Detection

### 05-06.14 — Disturbance Recovery Strategy

### 05-06.15 — Balance Output Interface for WBPC

### 05-06.16 — Parameter Configuration

### 05-06.17 — MuJoCo Standing Balance Validation

### 05-06.18 — Disturbance Recovery Validation

### 05-06.19 — Safety Interface Integration

### 05-06.20 — Layer 05-06 Qualification

---

# Layer 05-07 — Whole Body Position Controller (WBPC)

### 05-07.01 — WBPC Architecture Definition

### 05-07.02 — Task Definition

### 05-07.03 — Position IK Solver

### 05-07.04 — Task Priority Management

### 05-07.05 — COM Task Implementation

### 05-07.06 — Foot Task Implementation

### 05-07.07 — Pelvis Task Implementation

### 05-07.08 — Upper Body Posture Task

### 05-07.09 — Joint Limit Handling

### 05-07.10 — Joint Position Generation

### 05-07.11 — JTC Interface

### 05-07.12 — MuJoCo Validation

---

# Layer 05-08 — Walking Controller

### 05-08.01 — Walking Architecture Definition

### 05-08.02 — Walking State Machine

### 05-08.03 — Gait Phase Management

### 05-08.04 — Footstep Planner

### 05-08.05 — Swing Foot Trajectory

### 05-08.06 — Support Foot Management

### 05-08.07 — Walking Pattern Generator

### 05-08.08 — DCM Walking Reference

### 05-08.09 — Balance-Walking Integration

### 05-08.10 — Walking Validation

---

# Layer 05-09 — MPC Controller

### 05-09.01 — MPC Architecture Definition

### 05-09.02 — Dynamic Model Preparation

### 05-09.03 — Prediction Horizon Design

### 05-09.04 — Cost Function Design

### 05-09.05 — Constraint Definition

### 05-09.06 — LIPM/DCM MPC Implementation

### 05-09.07 — Walking MPC

### 05-09.08 — Fast Walking Optimization

### 05-09.09 — Disturbance Recovery MPC

### 05-09.10 — Running Preparation

---

# Actual Development Order

We will execute:

```text
05-05 Joint Position Control
        |
        |  Completed
        v

05-06 LIPM/DCM Balance
        |
        v

05-07 WBPC
        |
        v

05-08 Walking Controller
        |
        v

05-09 MPC Controller
```

Next section:

# 05-06.01 — Balance Controller Architecture Definition

We will start the LIPM/DCM balance development from this section.
