# humanoid_motion_library

Persistent pose/action storage and production motion-action execution for the Humanoid Robot ROS 2 stack.

## Overview

`humanoid_motion_library` owns the robot's motion-library database and the runtime action executor used by the NanoPC control stack.

The package provides two primary ROS 2 executables:

```text
motion_library_server
motion_action_executor
```

Their responsibilities are intentionally separated.

```text
                    humanoid_motion_library
                             |
              +--------------+--------------+
              |                             |
              v                             v
    motion_library_server          motion_action_executor
              |                             |
              v                             v
       SQLite motion DB                Start / Stop
       Pose CRUD                       resolve action
       Action CRUD                     build trajectory
       Action resolution               execute through gate
```

## Package Responsibilities

### `motion_library_server`

Responsible for:

* opening and initializing the SQLite motion database;
* storing poses;
* storing actions;
* storing ordered action steps;
* listing poses and actions;
* retrieving individual poses and actions;
* saving and updating records;
* deleting records;
* resolving actions into executable pose sequences;
* reporting motion-library status.

### `motion_action_executor`

Responsible for:

* receiving action start requests;
* receiving action stop requests;
* loading the requested action from the authoritative database;
* resolving ordered pose steps;
* validating the action before submission;
* constructing the ROS 2 joint trajectory;
* submitting the trajectory through the public safety-gated action;
* tracking downstream goal state;
* publishing execution state;
* reconciling successful, canceled, aborted, and failed terminal states.

The executor is not the JointTrajectoryController and does not own actuator hardware.

## Package Layout

A typical package layout is:

```text
humanoid_motion_library/
├── config/
│   ├── motion_command_interface_contract.yaml
│   ├── hardware_transition_contract.yaml
│   ├── encos_motor_calibration_contract.yaml
│   └── friction_compensation.yaml
├── humanoid_motion_library/
│   ├── motion_library_server.py
│   └── action_executor.py
├── scripts/
├── package.xml
├── setup.py
├── setup.cfg
└── README.md
```

## Executables

Verify installed executables with:

```bash
ros2 pkg executables \
  humanoid_motion_library
```

Expected:

```text
humanoid_motion_library motion_action_executor
humanoid_motion_library motion_library_server
```

## Authoritative Motion Database

The development database is:

```text
~/robot_project/humanoid_robot/data/motion_library.db
```

The database path is configurable through ROS parameters.

For deployed systems, the database should be placed in a persistent robot-data location and supplied through the `database_path` parameter.

The Dashboard's legacy `dashboard.db` must not be treated as the authoritative source for production robot poses/actions.

## Database Schema

Current schema identifier:

```text
humanoid.motion-library.v1
```

The core SQLite tables are:

```text
poses
actions
action_steps
```

Conceptually:

```text
poses
  |
  |  one pose may be referenced by multiple steps
  |
  v
action_steps
  ^
  |
  |
actions
```

### Pose

A pose stores a complete commanded robot configuration.

Typical logical fields include:

```text
id
name
description
transition_duration_sec
created_at_unix
updated_at_unix
joint_names[]
positions[]
```

The motion execution contract uses 23 commanded joints.

### Action

An action stores action-level metadata such as:

```text
id
name
description
action_type
category
loopable
is_default
is_protected
sort_order
version
created_at_unix
updated_at_unix
```

### Action Step

An action step associates an action with a pose and its ordered sequence.

Conceptually:

```text
Action
 |
 +-- sequence 1 -> Pose A
 |
 +-- sequence 2 -> Pose B
 |
 +-- sequence 3 -> Pose C
```

The resolver returns the pose data required to execute each step.

## Motion Library Services

`motion_library_server` provides:

```text
/humanoid/motion/library/list_poses
/humanoid/motion/library/get_pose
/humanoid/motion/library/save_pose
/humanoid/motion/library/delete_pose

/humanoid/motion/library/list_actions
/humanoid/motion/library/get_action
/humanoid/motion/library/save_action
/humanoid/motion/library/delete_action

/humanoid/motion/library/resolve_action
/humanoid/motion/library/status
```

The service types are provided by:

```text
humanoid_motion_interfaces
```

## Status Service

Query the library:

```bash
ros2 service call \
  /humanoid/motion/library/status \
  humanoid_motion_interfaces/srv/GetMotionLibraryStatus \
  "{}"
```

A successful response contains:

```text
ok
database_path
pose_count
action_count
schema_version
reason
```

Example conceptual response:

```text
ok: true
database_path: /home/member1/robot_project/humanoid_robot/data/motion_library.db
pose_count: <current count>
action_count: <current count>
schema_version: humanoid.motion-library.v1
reason: ""
```

## List Poses

```bash
ros2 service call \
  /humanoid/motion/library/list_poses \
  humanoid_motion_interfaces/srv/ListPoses \
  "{}"
```

The response contains a JSON representation of the available pose metadata.

## Get Pose

```bash
ros2 service call \
  /humanoid/motion/library/get_pose \
  humanoid_motion_interfaces/srv/GetPose \
  "{pose_id: 1}"
```

A resolved pose contains the stored joint names and corresponding positions.

## Save Pose

Use the actual current interface definition as the source of truth:

```bash
ros2 interface show \
  humanoid_motion_interfaces/srv/SavePose
```

The qualified interface accepts pose metadata together with:

```text
transition_duration_sec
joint_names[]
positions[]
```

`joint_names` and `positions` must describe the same set of joints.

## Action Resolution

Before execution, a stored action is resolved from database records into ordered pose-step data.

```text
action_id
   |
   v
actions
   |
   v
action_steps
   |
   +----> pose_id
   |        |
   |        v
   |      poses
   |
   v
ordered resolved action
```

The executor should never depend on Dashboard-local pose data for production execution.

## Action Execution Services

The executor exposes:

```text
/humanoid/motion/action/start
/humanoid/motion/action/stop
```

### Start

```bash
ros2 service call \
  /humanoid/motion/action/start \
  humanoid_motion_interfaces/srv/StartAction \
  "{action_id: 1, source: 'CLI'}"
```

Interface:

```text
int64 action_id
string source
---
bool accepted
string request_id
string reason
```

### Stop

```bash
ros2 service call \
  /humanoid/motion/action/stop \
  humanoid_motion_interfaces/srv/StopAction \
  "{source: 'CLI'}"
```

Interface:

```text
string source
---
bool accepted
string reason
```

If no motion is active, the qualified idle response is:

```text
accepted: false
reason: "no active trajectory goal"
```

## Execution-State Model

The production executor uses an explicit lifecycle.

The qualified normal-success path is:

```text
VALIDATED
    |
    v
SUBMITTING
    |
    v
RUNNING
    |
    v
SUCCEEDED
```

Additional terminal/transition states may include:

```text
CANCELING
CANCELED
REJECTED
ABORTED
FAILED
```

The executor reconciles its internal active-goal state when a downstream FollowJointTrajectory goal reaches a terminal state.

## Action State

Execution feedback is published on:

```text
/humanoid/motion/action/state
```

This state is consumed by the Dashboard feedback path so the GUI can display execution progress and terminal status.

## Trajectory Architecture

The executor must use the public trajectory interface:

```text
/motion_action_executor
        |
        | FollowJointTrajectory client
        v
/humanoid/control/follow_joint_trajectory
        |
        v
/position_trajectory_safety_gate_node
        |
        v
/position_trajectory_controller/follow_joint_trajectory
        |
        v
JointTrajectoryController
        |
        v
23 position command interfaces
```

The executor must not connect directly to:

```text
/position_trajectory_controller/follow_joint_trajectory
```

That internal action is owned by the safety gate.

## Software Authorization Contract

The production software motion authorization policy is:

```text
JOINT_LIMIT_ONLY
```

The trajectory gate uses joint-limit status as the software authorization/interlock condition.

The following are observation or independent hardware authorities and do not participate in the trajectory-gate software authorization decision:

```text
ROS E-stop status
fall status
thermal status
power status
shutdown status
```

The physical E-stop remains an independent hardware power-cut authority.

## Executor Parameters

The qualified executor exposes parameters including:

```text
database_path
public_action
use_sim_time

friction_compensation_enabled
friction_compensation_config_path
friction_compensation_joint
friction_compensation_bias_max_rad
friction_compensation_velocity_deadband_rad_s
friction_compensation_velocity_scale_rad_s
```

The normal public action is:

```text
/humanoid/control/follow_joint_trajectory
```

Inspect the current runtime configuration with:

```bash
ros2 param list \
  /motion_action_executor
```

or:

```bash
ros2 param dump \
  /motion_action_executor
```

## Friction Compensation

The package contains optional trajectory-side friction-compensation support.

Production qualification currently treats this feature conservatively.

It is parameter-controlled and should remain disabled unless a specific physical joint has been characterized and the corresponding compensation values have been validated.

Do not invent friction-compensation values from simulation.

## Build

Build both the interfaces and implementation:

```bash
cd ~/robot_project/humanoid_robot/ros2_ws

source /opt/ros/humble/setup.bash

colcon build \
  --packages-select \
  humanoid_motion_interfaces \
  humanoid_motion_library \
  --symlink-install

source install/setup.bash
```

## Package Discovery

```bash
ros2 pkg prefix \
  humanoid_motion_library
```

List executables:

```bash
ros2 pkg executables \
  humanoid_motion_library
```

## Run the Library Server Manually

For development:

```bash
ros2 run \
  humanoid_motion_library \
  motion_library_server \
  --ros-args \
  -p database_path:=$HOME/robot_project/humanoid_robot/data/motion_library.db
```

Normally the node should be started by the canonical NanoPC bringup rather than launched manually.

## Run the Action Executor Manually

For controlled development only:

```bash
ros2 run \
  humanoid_motion_library \
  motion_action_executor \
  --ros-args \
  -p database_path:=$HOME/robot_project/humanoid_robot/data/motion_library.db \
  -p public_action:=/humanoid/control/follow_joint_trajectory
```

For the normal robot stack, use the canonical bringup launch so that the safety gate, controller, state pipeline, and motion nodes are created consistently.

## Canonical Bringup

The NanoPC bringup owns both motion nodes:

```text
/motion_library_server
/motion_action_executor
```

The intended topology requires exactly one instance of each.

Check:

```bash
ros2 node list \
  | grep -E \
  '^/motion_library_server$|^/motion_action_executor$'
```

## Runtime Verification

### Services

```bash
ros2 service list \
  | grep '/humanoid/motion/' \
  | sort
```

### Public action topology

```bash
ros2 action info \
  /humanoid/control/follow_joint_trajectory
```

Expected ownership:

```text
Client:
    /motion_action_executor

Server:
    /position_trajectory_safety_gate_node
```

### Internal JTC topology

```bash
ros2 action info \
  /position_trajectory_controller/follow_joint_trajectory
```

Expected ownership:

```text
Client:
    /position_trajectory_safety_gate_node

Server:
    /position_trajectory_controller
```

## Database Verification

SQLite integrity:

```bash
sqlite3 \
  ~/robot_project/humanoid_robot/data/motion_library.db \
  "PRAGMA integrity_check;"
```

Expected:

```text
ok
```

Foreign-key validation:

```bash
sqlite3 \
  ~/robot_project/humanoid_robot/data/motion_library.db \
  "PRAGMA foreign_key_check;"
```

A valid database produces no foreign-key error rows.

## Backups

Before schema changes, migrations, or large motion edits:

```bash
mkdir -p \
  ~/robot_project/humanoid_robot/data/backups

STAMP="$(date +%Y%m%d_%H%M%S)"

cp -a \
  ~/robot_project/humanoid_robot/data/motion_library.db \
  ~/robot_project/humanoid_robot/data/backups/motion_library_${STAMP}.db
```

Do not manually copy an active SQLite WAL database without considering its `-wal` and `-shm` state. Prefer a SQLite-aware backup operation when the database is actively being written.

## 23-Joint Command Contract

The production motion path controls 23 joints.

The two wrist-yaw joints are state-only in the current robot architecture and are not part of the 23-joint trajectory command set.

The motion database, resolved action, and generated trajectory must agree on the command-joint contract.

## Design Rules

1. `motion_library.db` is the authoritative pose/action database.
2. Dashboard-local storage must not become a second production authority.
3. Actions reference poses; they do not bypass the motion library.
4. The executor is the production owner of stored action execution.
5. The executor uses the public safety-gated FollowJointTrajectory interface.
6. The safety gate is the only client of the internal JTC action.
7. Joint-limit status is the software trajectory authorization condition.
8. Physical E-stop remains independent hardware authority.
9. No node may bypass the executor/gate path to run Dashboard actions directly.
10. Unknown actions are rejected.
11. A second start request must not create multiple simultaneous trajectory owners.
12. Stop requests must cancel the currently active downstream trajectory when one exists.
13. Terminal downstream results must return the executor to an idle state.
14. Database migrations must preserve foreign-key integrity.
15. Physical ENCOS calibration values must not be inferred from MuJoCo.

## Qualified Software State

The Layer 09 qualification established the following software behavior:

```text
motion library database integrity          PASS
pose/action resolution                     PASS
23-joint command contract                  PASS
Dashboard -> StartAction path              PASS
non-motion rejection                       PASS
natural trajectory completion              PASS
Stop/cancel                                PASS
joint-limit-only gate enforcement          PASS
Dashboard live execution feedback          PASS
executor terminal-state reconciliation     PASS
public safety-gate ownership               PASS
internal JTC ownership                     PASS
MuJoCo software execution                  PASS / CLOSED
```

Real ENCOS physical commissioning remains a separate hardware acceptance activity.

## Related Packages

```text
humanoid_motion_interfaces
        |
        v
humanoid_motion_library
        |
        +------------------------+
        |                        |
        v                        v
motion_library_server     motion_action_executor
                                  |
                                  v
                         humanoid_safety
                                  |
                                  v
                   position_trajectory_controller
```

## License

Proprietary — Humanoid Robot Project / Robot Development Team.
