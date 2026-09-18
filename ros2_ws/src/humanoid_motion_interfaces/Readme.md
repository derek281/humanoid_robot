# humanoid_motion_interfaces

ROS 2 service interfaces for the Humanoid Robot motion-library and motion-execution subsystem.

## Overview

`humanoid_motion_interfaces` defines the ROS 2 service contracts shared by:

* `humanoid_motion_library`
* `motion_library_server`
* `motion_action_executor`
* NanoPC T6 bringup
* Dashboard motion services
* development and qualification tools

The package contains interface definitions only. It does not own the motion database, execute trajectories, or command actuators.

```text
Dashboard / CLI / other ROS nodes
              |
              v
   humanoid_motion_interfaces
              |
       +------+------+
       |             |
       v             v
motion_library   motion_action
   server          executor
```

## Package Type

```text
Build system: ament_cmake
Interface generator: rosidl
ROS distribution: ROS 2 Humble
Package version: 0.1.0
```

The package is a member of:

```text
rosidl_interface_packages
```

## Directory Layout

```text
humanoid_motion_interfaces/
├── CMakeLists.txt
├── package.xml
├── README.md
└── srv/
    ├── ListPoses.srv
    ├── GetPose.srv
    ├── SavePose.srv
    ├── DeletePose.srv
    ├── ListActions.srv
    ├── GetAction.srv
    ├── SaveAction.srv
    ├── DeleteAction.srv
    ├── ResolveAction.srv
    ├── GetMotionLibraryStatus.srv
    ├── StartAction.srv
    └── StopAction.srv
```

## Interface Groups

### Pose-library services

```text
ListPoses.srv
GetPose.srv
SavePose.srv
DeletePose.srv
```

These interfaces provide CRUD access to stored robot poses.

A pose represents a set of commanded humanoid joint positions together with metadata such as:

```text
pose ID
name
description
transition duration
joint names
joint positions
```

The current Humanoid Robot motion contract uses 23 command joints.

### Action-library services

```text
ListActions.srv
GetAction.srv
SaveAction.srv
DeleteAction.srv
```

An action is an ordered sequence of pose references and transition information.

Conceptually:

```text
Action
 |
 +-- Step 1 -> Pose A
 |
 +-- Step 2 -> Pose B
 |
 +-- Step 3 -> Pose C
 |
 +-- ...
```

### Resolution and status services

```text
ResolveAction.srv
GetMotionLibraryStatus.srv
```

`ResolveAction` converts a stored action into the complete ordered pose-step representation required by the execution layer.

`GetMotionLibraryStatus` reports the active database and basic library state.

A qualified status response includes fields such as:

```text
ok
database_path
pose_count
action_count
schema_version
reason
```

The current database schema identifier is:

```text
humanoid.motion-library.v1
```

### Runtime execution services

```text
StartAction.srv
StopAction.srv
```

These services belong to the motion execution control plane rather than the database CRUD plane.

## StartAction

Current service definition:

```text
int64 action_id
string source
---
bool accepted
string request_id
string reason
```

### Request fields

`action_id`

ID of the stored action to execute.

`source`

Human-readable identifier for the component requesting execution.

Examples:

```text
DASHBOARD_MOTIONS_UI
CLI
SYSTEM_TEST
```

### Response fields

`accepted`

Indicates whether the executor accepted the request.

`request_id`

Unique identifier assigned to an accepted request.

`reason`

Human-readable acceptance or rejection reason.

Example:

```bash
ros2 service call \
  /humanoid/motion/action/start \
  humanoid_motion_interfaces/srv/StartAction \
  "{action_id: 1, source: 'CLI'}"
```

Example accepted response:

```text
accepted: true
request_id: "<generated-request-id>"
reason: ""
```

An invalid action is rejected without generating motor motion.

For example:

```text
accepted: false
request_id: ""
reason: "action 999999 not found"
```

## StopAction

Current service definition:

```text
string source
---
bool accepted
string reason
```

The service requests cancellation of the currently active motion action.

Example:

```bash
ros2 service call \
  /humanoid/motion/action/stop \
  humanoid_motion_interfaces/srv/StopAction \
  "{source: 'CLI'}"
```

When no trajectory is active, the expected idle response is:

```text
accepted: false
reason: "no active trajectory goal"
```

That response represents a healthy idle executor and is not an execution failure.

## Runtime Service Ownership

The interfaces are separated by responsibility.

```text
/motion_library_server
    |
    +-- /humanoid/motion/library/list_poses
    +-- /humanoid/motion/library/get_pose
    +-- /humanoid/motion/library/save_pose
    +-- /humanoid/motion/library/delete_pose
    |
    +-- /humanoid/motion/library/list_actions
    +-- /humanoid/motion/library/get_action
    +-- /humanoid/motion/library/save_action
    +-- /humanoid/motion/library/delete_action
    |
    +-- /humanoid/motion/library/resolve_action
    +-- /humanoid/motion/library/status


/motion_action_executor
    |
    +-- /humanoid/motion/action/start
    +-- /humanoid/motion/action/stop
```

## Motion Execution Boundary

`StartAction` does not provide direct access to the JointTrajectoryController.

The qualified execution architecture is:

```text
StartAction
    |
    v
/motion_action_executor
    |
    v
/humanoid/control/follow_joint_trajectory
    |
    v
/position_trajectory_safety_gate_node
    |
    |  JOINT_LIMIT_ONLY
    v
/position_trajectory_controller/follow_joint_trajectory
    |
    v
JointTrajectoryController
    |
    v
23 position command interfaces
```

No Dashboard, CLI, or application using these service interfaces should bypass this path.

## Building

From the ROS 2 workspace:

```bash
cd ~/robot_project/humanoid_robot/ros2_ws

source /opt/ros/humble/setup.bash

colcon build \
  --packages-select \
  humanoid_motion_interfaces

source install/setup.bash
```

## Verify Package Discovery

```bash
ros2 pkg prefix \
  humanoid_motion_interfaces
```

Expected form:

```text
.../ros2_ws/install/humanoid_motion_interfaces
```

## List Interfaces

```bash
ros2 interface package \
  humanoid_motion_interfaces
```

To inspect an individual service:

```bash
ros2 interface show \
  humanoid_motion_interfaces/srv/SavePose
```

or:

```bash
ros2 interface show \
  humanoid_motion_interfaces/srv/ResolveAction
```

## Build Dependencies

The interface package requires:

```text
ament_cmake
rosidl_default_generators
rosidl_default_runtime
```

Consumers should declare a dependency on:

```xml
<depend>humanoid_motion_interfaces</depend>
```

or an appropriate build/runtime dependency depending on the consuming package.

## Design Rules

The package follows these project rules:

1. Interfaces contain no actuator-control implementation.
2. Pose/action persistence belongs to `humanoid_motion_library`.
3. Motion execution belongs to `motion_action_executor`.
4. Dashboard applications must use the public motion services.
5. The executor must not bypass the public trajectory safety gate.
6. Software trajectory authorization is based on the joint-limit gate.
7. Physical E-stop authority is independent of these ROS services.
8. Service changes must remain synchronized with all consuming nodes.

## Interface Compatibility

Changing a `.srv` definition changes the generated ROS 2 API.

When modifying an interface:

```bash
cd ~/robot_project/humanoid_robot/ros2_ws

source /opt/ros/humble/setup.bash

colcon build \
  --packages-select \
  humanoid_motion_interfaces \
  humanoid_motion_library \
  humanoid_bringup \
  --symlink-install

source install/setup.bash
```

Then verify:

```bash
ros2 interface package \
  humanoid_motion_interfaces
```

## Project Status

The motion-interface package has been qualified as part of the Humanoid Robot Layer 09 motion execution stack.

```text
ROS 2 interface generation      PASS
ament package discovery         PASS
motion-library integration      PASS
StartAction integration         PASS
StopAction integration          PASS
MuJoCo execution integration    PASS
real-hardware commissioning     separate physical acceptance
```

## Related Packages

```text
humanoid_motion_interfaces
        |
        v
humanoid_motion_library
        |
        +-- motion_library_server
        |
        +-- motion_action_executor
                 |
                 v
humanoid_safety
                 |
                 v
position_trajectory_controller
```

## License

Proprietary — Humanoid Robot Project / Robot Development Team.
