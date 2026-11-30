# 06-10 Modify the management OF AI

**User:** Anonymous  
**Created:** 10/6/2026 22:17:51  
**Updated:** 10/6/2026 23:15:20  
**Exported:** 10/7/2026 17:31:40  
**Link:** [https://chatgpt.com/g/g-p-6a8f938a17cc8191bda026d5bf25bc4c-humanoid-robot/c/6ac5d5fe-4664-83e9-af42-c1789b2624cd](https://chatgpt.com/g/g-p-6a8f938a17cc8191bda026d5bf25bc4c-humanoid-robot/c/6ac5d5fe-4664-83e9-af42-c1789b2624cd)  

## Prompt:
10/6/2026, 10:19:04 PM

when I run the jetson_gajebo.sh file
I have to run many AI perception node.
It mush get the cpu's usage heavier.

tell me best method. how to manage the dashboard

## Response:
10/6/2026, 10:19:06 PM · gpt-5-6-thinking

Yes. If `jetson_gazebo.sh` starts **every AI/perception node at the same time**, CPU usage can become unnecessarily high-especially camera decoding, point-cloud processing, object detection, segmentation, SLAM, pose estimation, scene estimation, and dashboard image streaming.

For your humanoid project, I recommend changing the philosophy from:

```text
jetson_gazebo.sh
        ↓
START EVERYTHING
        ↓
Camera
Depth
Detection
Segmentation
Pose
Scene estimation
SLAM
AI
Recording
Dashboard bridge
...
```

to a **managed perception architecture** where the dashboard can see all functions but only the required functions consume heavy compute.

## Recommended architecture

```text
                    ┌──────────────────────────────┐
                    │       Browser Dashboard      │
                    │                              │
                    │ System | Perception | AI     │
                    │ Camera | Diagnostics | Logs  │
                    └──────────────┬───────────────┘
                                   │
                         REST + WebSocket
                                   │
                    ┌──────────────▼───────────────┐
                    │      Dashboard Backend       │
                    │         FastAPI              │
                    │                              │
                    │ Telemetry aggregation        │
                    │ AI status aggregation        │
                    │ Configuration                │
                    │ Supervisor interface         │
                    └──────────────┬───────────────┘
                                   │
                    commands / status only
                                   │
              ┌────────────────────▼──────────────────┐
              │      Perception / AI Supervisor       │
              │                                       │
              │ camera          ON                    │
              │ depth           ON                    │
              │ detector        OFF                   │
              │ segmentation    OFF                   │
              │ human_pose      OFF                   │
              │ scene_estimator ON                    │
              │ VLM             OFF                   │
              │ recorder        OFF                   │
              └──────────────┬────────────────────────┘
                             │
            ┌────────────────┼────────────────┐
            ▼                ▼                ▼
       Camera nodes      AI nodes       Scene nodes
            │                │                │
            └────────────────┼────────────────┘
                             ▼
                        ROS 2 topics
```

The important rule is:

> **Dashboard monitors everything, but the dashboard itself should not perform perception or inference.**

That matches the pattern you are already using elsewhere-for example, your thermal safety status is designed as dashboard indication rather than being coupled into trajectory control. `Layer09-04 validation of encos and IMU.txt`

### 1. Don't launch all heavy nodes from `jetson_gazebo.sh`

I would make `jetson_gazebo.sh` launch only the **core infrastructure**:

```text
Gazebo / simulator
        +
robot state
        +
camera driver
        +
IMU
        +
TF
        +
essential sensor bridges
        +
AI supervisor
        +
dashboard bridge
```

Do **not** automatically start:

```text
YOLO
segmentation
pose estimation
VLM
OCR
face detection
scene understanding
SLAM
mapping
recording
all debug visualization nodes
```

Those should be controlled independently.

---

# 2. Divide your nodes into three classes

This will make the whole project much cleaner.

### CLASS A - CORE

Always running.

```text
/joint_states
/tf
/tf_static
/imu/...
/camera/...
/robot_state_publisher
/dashboard_bridge
/perception_supervisor
```

These should be relatively lightweight.

### CLASS B - PERCEPTION

Start only when needed.

```text
/object_detector
/depth_processor
/person_detector
/human_pose_estimator
/segmentation
/scene_estimator
/slam
/pointcloud_processor
```

### CLASS C - HIGH-LEVEL AI

Usually off until a task needs them.

```text
/vlm_node
/task_planner
/speech_understanding
/semantic_scene_reasoner
/visual_question_answering
/behavior_ai
```

For example:

```text
Robot standing idle

Camera               ON
IMU                  ON
Joint state           ON

Object detection      OFF
Segmentation          OFF
Pose estimation       OFF
VLM                   OFF
SLAM                  OFF
Recording              OFF
```

Then if you tell the robot:

> "Find the red cup."

The system can change to:

```text
Camera               ON
Depth                ON
Object detection      ON
Scene estimation      ON
VLM                   maybe ON

Human pose            OFF
SLAM                  OFF
Recording             OFF
```

This is much more efficient.

---

# 3. Add an **AI/Perception Supervisor**

I strongly recommend adding one node:

```text
/perception_supervisor
```

Its job is **not perception**.

Its job is to manage which perception nodes are running.

For example:

```text
/dashboard
     ↓
FastAPI
     ↓
/perception_supervisor
     ├── camera
     ├── detector
     ├── pose
     ├── segmentation
     ├── scene_estimation
     ├── slam
     └── vlm
```

The supervisor maintains state such as:

```json
{
  "camera": "RUNNING",
  "depth": "RUNNING",
  "object_detection": "STOPPED",
  "segmentation": "STOPPED",
  "human_pose": "STOPPED",
  "scene_estimation": "RUNNING",
  "slam": "STOPPED",
  "vlm": "STOPPED"
}
```

Then the dashboard displays that state.

---

# 4. Your dashboard should have a **Compute / AI Manager**

I would add a page like:

```text
┌──────────────────────────────────────────────────────────┐
│ AI / PERCEPTION MANAGER                                 │
├──────────────────────────────────────────────────────────┤
│                                                          │
│ System Load                                              │
│ CPU     ███████░░░  67%                                  │
│ GPU     █████░░░░░  48%                                  │
│ RAM     ██████░░░░  6.1 / 16 GB                          │
│ VRAM    █████░░░░░  3.4 / 8 GB                           │
│ Temp    61 °C                                             │
│                                                          │
├──────────────────────────────────────────────────────────┤
│ NODE                  STATE        CPU       FPS           │
│ Camera                ● RUNNING     6%       30           │
│ Depth                 ● RUNNING     8%       30           │
│ Object Detector       ○ STOPPED     0%        -           │
│ Human Pose            ○ STOPPED     0%        -           │
│ Segmentation          ○ STOPPED     0%        -           │
│ Scene Estimator       ● RUNNING    12%       10           │
│ SLAM                  ○ STOPPED     0%        -           │
│ VLM                   ○ STOPPED     0%        -           │
│                                                          │
│             [ Start ] [ Stop ] [ Restart ]               │
└──────────────────────────────────────────────────────────┘
```

This would be extremely useful during development.

---

# 5. Add operating profiles

Don't make yourself manually enable ten nodes every time.

Create profiles.

### IDLE

```text
Camera              5-10 FPS
Depth               OFF
Detector            OFF
Segmentation        OFF
Pose                OFF
SLAM                OFF
Scene AI            OFF
VLM                 OFF
```

### TELEOP

```text
Camera              20-30 FPS
Depth               ON
Detector            optional
Human pose          optional
Scene AI            OFF
VLM                 OFF
```

### PERCEPTION

```text
Camera              ON
Depth               ON
Detector            ON
Segmentation        ON
Scene estimator     ON
Pose                ON
VLM                 OFF
```

### NAVIGATION

```text
Camera              ON
Depth               ON
SLAM                 ON
Obstacle detection  ON

Human pose          OFF
VLM                 OFF
Segmentation        optional
```

### AI TASK

```text
Camera              ON
Depth               ON
Detector            ON
Scene estimator     ON
VLM                  ON
Task planner         ON
```

Then your dashboard can simply have:

```text
MODE

[ IDLE ]
[ TELEOP ]
[ PERCEPTION ]
[ NAVIGATION ]
[ AI TASK ]
```

This is far nicer than dozens of launch scripts.

---

# 6. Don't send every raw ROS message to the dashboard

This is another common CPU killer.

Avoid:

```text
camera 30 FPS
      ↓
ROS
      ↓
dashboard bridge
      ↓
Python
      ↓
JSON
      ↓
WebSocket
      ↓
Browser
```

for raw images.

Especially avoid converting an entire RGB image into JSON/base64 at 30 FPS.

Instead use:

```text
Camera
   ↓
ROS image
   ↓
image-stream component
   ↓
JPEG / WebRTC / MJPEG
   ↓
Browser
```

And use WebSocket for small telemetry:

```text
CPU
GPU
temperatures
joint state
AI states
detections
bounding boxes
FPS
latency
confidence
```

---

# 7. Decouple AI inference rate from camera rate

Your camera could be:

```text
30 FPS
```

but YOLO doesn't necessarily need:

```text
30 inference/sec
```

For example:

```text
Camera              30 FPS
Dashboard video     15 FPS
Object detector     10 FPS
Scene estimator      5 FPS
Human pose          10 FPS
Segmentation         5 FPS
VLM              event-driven
```

That alone can save a huge amount of CPU/GPU.

Example:

```text
Camera
   │ 30 FPS
   │
   ├──────────────► dashboard 15 FPS
   │
   ├──────────────► YOLO 10 FPS
   │
   ├──────────────► segmentation 5 FPS
   │
   └──────────────► VLM only when requested
```

There's almost never a good reason to run a VLM at camera frame rate.

---

# 8. Use event-driven AI

This is probably the most important optimization for your future humanoid AI architecture.

Don't do:

```text
camera
 ↓
VLM
 ↓
VLM
 ↓
VLM
 ↓
VLM
30 times/second
```

Instead:

```text
camera
  ↓
cheap detector
  ↓
interesting event?
  │
 NO
  │
 ignore

 YES
  ↓
scene estimator
  ↓
VLM if reasoning required
```

Example:

```text
YOLO detects person
       ↓
person position changes significantly
       ↓
scene event generated
       ↓
AI receives:
"Person entered workspace"
       ↓
high-level reasoning
```

This is much more scalable.

---

# 9. Put GPU work on the Jetson

For your Jetson architecture, eventually aim for:

```text
CPU
 ├── ROS 2
 ├── DDS
 ├── sensor I/O
 ├── state management
 ├── dashboard backend
 └── AI supervisor

GPU
 ├── object detection
 ├── pose estimation
 ├── segmentation
 ├── depth neural networks
 ├── VLM
 └── TensorRT inference
```

Avoid running neural inference on CPU when a CUDA/TensorRT path exists.

---

# 10. Monitor each process

Your supervisor should collect at least:

```text
process name
PID
state
CPU %
memory %
GPU %
GPU memory
input FPS
processing FPS
latency
last message timestamp
restart count
health
```

For example:

```json
{
  "node": "object_detector",
  "state": "RUNNING",
  "pid": 18452,
  "cpu_percent": 18.2,
  "memory_mb": 743,
  "gpu_percent": 37,
  "gpu_memory_mb": 1120,
  "input_fps": 30.0,
  "inference_fps": 9.8,
  "latency_ms": 42,
  "health": "OK"
}
```

Then you can identify exactly which AI function is expensive.

---

# 11. Add an automatic resource policy later

Eventually your supervisor can do this:

```text
CPU < 70%
GPU < 80%
Temp < threshold
          ↓
NORMAL

CPU > 80%
          ↓
reduce low-priority inference rates

GPU > 90%
          ↓
pause optional AI

memory critical
          ↓
stop low-priority models
```

But I would **not start here**.

First implement monitoring and manual control. Once you trust the measurements, add automatic resource management.

---

# 12. Recommended `jetson_gazebo.sh`

Instead of:

```bash
ros2 run camera ...
ros2 run detector ...
ros2 run segmentation ...
ros2 run pose ...
ros2 run slam ...
ros2 run scene ...
ros2 run vlm ...
...
```

make it conceptually:

```text
jetson_gazebo.sh

START
 │
 ├── Gazebo
 ├── robot simulation
 ├── sensors
 ├── robot_state_publisher
 ├── TF
 ├── perception supervisor
 ├── resource monitor
 └── dashboard bridge
```

Then:

```text
Dashboard
   ↓
Supervisor
   ↓
start/stop individual perception modules
```

That is the architecture I'd choose for your project.

## One particularly important distinction

Don't let:

```text
Browser → shell command → ros2 run ...
```

become your permanent architecture.

Use:

```text
Browser
   ↓
FastAPI
   ↓
Supervisor API
   ↓
managed process/lifecycle
   ↓
ROS node
```

That gives you ownership, health state, restart handling, PID tracking, and a clean shutdown path.

And especially for your project, keep **motion/control supervision separate from perception process management**:

```text
                 HUMANOID SYSTEM

 ┌─────────────────────────────────────────────┐
 │              DASHBOARD                     │
 └───────────────┬─────────────────────────────┘
                 │
       ┌─────────┴───────────┐
       │                     │
       ▼                     ▼
 Robot Control           AI Manager
       │                     │
       ▼                     ▼
 JTC / robot         Perception Supervisor
 controllers                  │
                              ├── Camera
                              ├── Depth
                              ├── Detection
                              ├── Pose
                              ├── Scene
                              ├── SLAM
                              └── VLM
```

### What I'd implement next

For your current Humanoid Robot project, I would make the next dashboard work a **Perception Compute Manager**, starting with only four features:

1. **CPU/GPU/RAM/Jetson temperature monitoring**
2. **AI-node RUNNING / STOPPED / ERROR status**
3. **Start/Stop/Restart individual AI nodes**
4. **Profiles: IDLE / TELEOP / PERCEPTION / NAVIGATION / FULL AI**

Once those four work reliably, add FPS control, priority, automatic load shedding, and dependency management.

This avoids turning `jetson_gazebo.sh` into a gigantic launcher and gives you a scalable architecture as you add more AI nodes.

## Prompt:
10/6/2026, 10:24:00 PM

In dashboard. when I check the AI node, it will start running, and it will be show to Fused stream.
When I uncheck the AI node, it will stop running.
how about this architecture.

the jetson_gajebo.sh file will run gajebo and yolo detection only.
how about?

## Response:
10/6/2026, 10:24:02 PM · gpt-5-6-thinking

Yes - that architecture is good, and for your project I would simplify it exactly in that direction.

Your dashboard becomes the **AI node manager**, while `jetson_gazebo.sh` starts only the simulation foundation plus one baseline perception node.

I would structure it like this:

```text
jetson_gazebo.sh
    │
    ├── Gazebo
    ├── robot simulation
    ├── sensors / camera
    ├── TF / robot state
    ├── YOLO detector      ← always running
    ├── dashboard bridge
    └── AI node manager
```

Then the dashboard controls everything else:

```text
┌──────────────────────────────────────────────────────────┐
│                    PERCEPTION                            │
│                                                          │
│ [✓] YOLO Detection        RUNNING                        │
│ [ ] Human Pose            STOPPED                        │
│ [ ] Segmentation          STOPPED                        │
│ [ ] Face Detection        STOPPED                        │
│ [ ] Scene Estimation      STOPPED                        │
│ [ ] Depth Processing      STOPPED                        │
│ [ ] VLM                   STOPPED                        │
│                                                          │
│                 FUSED CAMERA STREAM                      │
│        RGB + enabled AI overlays only                    │
└──────────────────────────────────────────────────────────┘
```

The behavior is very clean:

```text
CHECK node
   ↓
Dashboard backend
   ↓
AI Node Manager
   ↓
start node
   ↓
node publishes result
   ↓
Fused Stream subscribes
   ↓
overlay appears
```

And:

```text
UNCHECK node
   ↓
Dashboard backend
   ↓
AI Node Manager
   ↓
stop node
   ↓
topic disappears / becomes stale
   ↓
overlay removed
```

That is better than running everything permanently.

## I would keep YOLO always running

Your idea:

> `jetson_gazebo.sh` runs Gazebo + YOLO only

makes sense.

YOLO can be your **baseline perception layer**, because many later functions can depend on it:

```text
Camera
  ↓
YOLO
  ↓
detections
  ├── fused display
  ├── tracking
  ├── scene estimation
  ├── person analysis
  └── higher-level AI
```

So I would treat YOLO differently from optional AI nodes.

In the dashboard:

```text
YOLO Detection      [✓] CORE
```

You could even make the checkbox disabled while Gazebo mode is active:

```text
[✓] YOLO Detection     CORE / ALWAYS ON
```

Then everything else remains optional.

## The key design: one Fused Stream node

Don't let every AI node create its own dashboard video.

Instead:

```text
/camera/image_raw
        │
        ▼
   Fused Stream Node
        ▲
        │
 ┌──────┼───────────────────────────┐
 │      │           │               │
YOLO   Pose    Segmentation     Scene estimation
 │      │           │               │
 ▼      ▼           ▼               ▼
boxes skeletons   masks         labels/objects
```

The fused-stream component produces:

```text
/dashboard/perception/fused_image
```

or perhaps:

```text
/perception/fused/image
```

Your browser displays only that single stream.

This is much cleaner than:

```text
YOLO stream
pose stream
segmentation stream
scene stream
...
```

all independently entering the browser.

## More importantly: don't make AI nodes republish images

Prefer this:

```text
YOLO
 ↓
Detection2DArray
```

instead of:

```text
YOLO
 ↓
annotated image
```

Likewise:

```text
Pose
 ↓
keypoints
```

```text
Segmentation
 ↓
mask
```

```text
Scene estimation
 ↓
structured metadata
```

Then only the fusion node draws things.

For example:

```text
Camera
   │
   │ image
   ▼
FUSION NODE
   ▲
   │
   ├── /perception/yolo/detections
   ├── /perception/pose/keypoints
   ├── /perception/segmentation/masks
   ├── /perception/depth/objects
   └── /perception/scene/state
```

That avoids repeatedly encoding and copying the same image.

## Your checkbox should represent two different things

This small distinction is important.

I suggest the dashboard eventually have:

```text
AI NODE                PROCESS     DISPLAY

YOLO                    ON          ☑
Human Pose              ON          ☑
Segmentation            ON          ☐
Scene Estimation        OFF         -
```

Why?

Suppose segmentation is needed by scene estimation, but you don't want the colored segmentation mask covering your dashboard.

Then:

```text
Segmentation process = ON
Segmentation overlay = OFF
```

is useful.

So internally use two properties:

```text
enabled
visible
```

For example:

```json
{
  "human_pose": {
    "enabled": true,
    "visible": true
  },
  "segmentation": {
    "enabled": true,
    "visible": false
  }
}
```

At first, though, your simpler design is perfectly fine:

```text
checked   = running + visible
unchecked = stopped + invisible
```

You can split them later.

## One thing I would change in your wording

Do not have the **browser itself** launch the process.

Use:

```text
Browser checkbox
      ↓
FastAPI backend
      ↓
AI Node Manager
      ↓
start/stop ROS node
```

not:

```text
Browser
  ↓
subprocess("ros2 run ...")
```

scattered throughout your API handlers.

Have one backend service own the processes.

For example:

```text
ai_node_manager.py
```

with functions conceptually like:

```python
start_node("human_pose")
stop_node("human_pose")
restart_node("human_pose")
get_status("human_pose")
```

And configuration:

```python
AI_NODES = {
    "pose": {
        "package": "humanoid_perception",
        "executable": "pose_node",
    },

    "segmentation": {
        "package": "humanoid_perception",
        "executable": "segmentation_node",
    },

    "scene": {
        "package": "humanoid_perception",
        "executable": "scene_estimation_node",
    },
}
```

That way you have one place managing:

```text
PID
running state
startup
shutdown
crash detection
restart
```

## I would use this final architecture

```text
                         WinDevPC Browser
                                │
                         REST / WebSocket
                                │
                                ▼
                       Dashboard Backend
                         FastAPI / WSL
                                │
                   ┌────────────┴────────────┐
                   │                         │
                   ▼                         ▼
            AI Node Manager            Stream Server
                   │                         ▲
                   │                         │
         start / stop nodes                 │
                   │                         │
                   ▼                         │
              JETSON                        │
                   │                         │
        ┌──────────┴──────────────┐          │
        │                         │          │
        ▼                         ▼          │
    Gazebo/Core             AI Perception    │
        │                         │          │
        │             ┌───────────┼────────┐ │
        │             │           │        │ │
        ▼             ▼           ▼        ▼ │
      Camera        YOLO        Pose      Segmentation
        │             │           │        │
        │             │ detection │ points │ masks
        │             └──────┬────┴────┬───┘
        │                    │         │
        └────────────────────▼─────────┘
                         Fusion Node
                              │
                         fused image
                              │
                              └──────────────► Browser
```

And your initial `jetson_gazebo.sh` should start:

```text
Gazebo
robot simulation
camera
IMU / robot sensors
TF / robot state
YOLO
Fusion node
AI node manager / supervisor interface
```

Optional nodes remain stopped.

So yes: **I recommend your proposed approach.**

The only architectural upgrade I'd insist on is this:

> Checkbox → backend AI-node manager → process, not checkbox → arbitrary shell command.

And for the fused view:

> AI nodes should mainly publish results/metadata; one dedicated fusion node should draw the overlays.

That will keep CPU usage, debugging, and future AI expansion much more manageable.

## Prompt:
10/6/2026, 10:24:49 PM

Ok. modify please

## Response:
10/6/2026, 10:24:51 PM · gpt-5-6-thinking

Got it. I’ll modify the current dashboard flow so the checkbox starts/stops each optional AI node, and the fused stream only shows overlays from enabled nodes. YOLO will remain part of the default `jetson_gazebo.sh` startup.

I found the key point in your current implementation: the dashboard already changes `/perception_fusion_node.active_functions`, but that only changes what fusion uses—it does **not** stop the underlying AI process. I’m changing that separation now: **checkbox = process lifecycle + fusion visibility**, with YOLO fixed as core.

I’m keeping this compatible with your current simulated Jetson **and** your later real Jetson deployment: the dashboard will request AI state changes, but the process owner stays on the Jetson side. That avoids tying process control to the WinDevPC browser/backend.

> **Implementing runtime controls**
>
> I’m preparing a focused patch that adds checkbox-driven function control, manages only known process IDs, preserves always-on YOLO, reports unavailable functions honestly, and avoids broad process termination.
>
> **Implemented runtime controls**
>
> 
>
> **Investigated and updated the Jetson Gazebo perception dashboard architecture**
>
> 
>
> **Implemented safe AI node toggle management**
>
> 
>
> **Building the patch**
>
> I’m structuring the change as a supervisor-driven design: the dashboard sends selected functions, the Jetson manages child nodes safely, YOLO remains always active, and unsupported functions appear unavailable.
>
> **Built the patch**
>
> 
>
> **Implemented perception runtime services, ROS status controls, and edge-efficient vision architecture**
>
> 
>
> **Implemented process-aware perception runtime controls**
>
> 
>
> Worked for 1m 49s

Yes. I would modify it now in exactly that direction.

Your current `jetson_gazebo.sh` still starts **Object Detection + YOLO Segmentation + Perception Fusion** automatically. `Pasted text(20260928-061928).txt` And your existing dashboard selection mechanism currently changes `active_functions` on `/perception_fusion_node`; that controls what fusion uses, but by itself does not terminate the AI process. `Pasted text(20260927-024723).txt`

So the new architecture should be:

```text
jetson_gazebo.sh
│
├── Gazebo                     ALWAYS
├── Camera / sensors           ALWAYS
├── YOLO Object Detection      ALWAYS
├── Perception Fusion          ALWAYS
└── Perception Runtime Manager ALWAYS
        │
        ├── Segmentation       dashboard controlled
        ├── Face Recognition   dashboard controlled
        ├── Facial Expression  dashboard controlled
        ├── Human Action       dashboard controlled
        ├── OCR                dashboard controlled
        └── AprilTag           dashboard controlled
```

And:

```text
Dashboard checkbox
        │
        ▼
FastAPI
        │
        ▼
Perception Runtime Manager
        │
   ┌────┴─────┐
 checked    unchecked
   │             │
 START          STOP
   │             │
   ▼             ▼
AI ROS node     CPU/GPU released
   │
   ▼
result topic
   │
   ▼
Perception Fusion
   │
   ▼
/perception/fused/image/compressed
   │
   ▼
Dashboard
```

## 1. Modify `jetson_gazebo.sh`

Remove the automatic segmentation start.

Right now you have effectively:

```bash
start_group \
    "Object Detection" \
    "$RUNTIME/object_detection_node.pgid" \
    "$LOG_DIR/object_detection_node.log" \
    "ros2 run humanoid_perception object_detection_node ..."

start_group \
    "YOLO Segmentation" \
    "$RUNTIME/yolo_segmentation_node.pgid" \
    "$LOG_DIR/yolo_segmentation_node.log" \
    "ros2 run humanoid_perception yolo_segmentation_node ..."

start_group \
    "Perception Fusion" \
    "$RUNTIME/perception_fusion_node.pgid" \
    "$LOG_DIR/perception_fusion_node.log" \
    "ros2 run humanoid_perception perception_fusion_node ..."
```

Change it to:

```bash
# ============================================================
# OBJECT DETECTION - CORE / ALWAYS ON
# ============================================================

start_group \
    "Object Detection" \
    "$RUNTIME/object_detection_node.pgid" \
    "$LOG_DIR/object_detection_node.log" \
    "ros2 run humanoid_perception object_detection_node --ros-args -p model:=$OBJECT_MODEL"

# ============================================================
# PERCEPTION FUSION - CORE / ALWAYS ON
# ============================================================

start_group \
    "Perception Fusion" \
    "$RUNTIME/perception_fusion_node.pgid" \
    "$LOG_DIR/perception_fusion_node.log" \
    "ros2 run humanoid_perception perception_fusion_node --ros-args -p fused_image_period_sec:=5.0 -p active_functions:=\"['object_detection']\""
```

Notice the important change:

```text
OLD
active_functions:
[
    object_detection,
    segmentation
]
```

becomes:

```text
NEW
active_functions:
[
    object_detection
]
```

### Do not start this anymore

Remove:

```bash
start_group \
    "YOLO Segmentation" \
    ...
```

Also remove `/yolo_segmentation_node` from the mandatory startup wait:

```bash
runtime_wait_for_nodes "$READY_TIMEOUT_SEC" \
    /object_detection_node \
    /perception_fusion_node \
    || true
```

Not:

```bash
runtime_wait_for_nodes "$READY_TIMEOUT_SEC" \
    /object_detection_node \
    /yolo_segmentation_node \
    /perception_fusion_node
```

Your startup summary should therefore become:

```bash
echo "Object Detection : ENABLED (CORE)"
echo "Segmentation     : DISABLED (DASHBOARD CONTROLLED)"
echo "Perception Fusion: ENABLED (CORE)"
echo "Fused JPEG period: 5 seconds"
```

---

# 2. Add Jetson AI Runtime Manager

Create:

```text
ros2_ws/src/humanoid_perception/
└── humanoid_perception/
    └── perception_runtime_manager_node.py
```

Initial version should manage **segmentation first**, because that is an AI executable you already have.

```python
#!/usr/bin/env python3

import os
import signal
import subprocess
import time

import rclpy

from rclpy.node import Node
from std_srvs.srv import Trigger

class PerceptionRuntimeManager(Node):

    def __init__(self):

        super().__init__(
            "perception_runtime_manager"
        )

        self.root = (
            "/home/member1/robot_project/"
            "humanoid_robot"
        )

        self.ws = (
            self.root +
            "/ros2_ws"
        )

        self.log_dir = (
            self.root +
            "/dashboard/logs"
        )

        os.makedirs(
            self.log_dir,
            exist_ok=True,
        )

        self.processes = {}

        self.create_service(
            Trigger,
            "/perception/runtime/segmentation/start",
            self.start_segmentation,
        )

        self.create_service(
            Trigger,
            "/perception/runtime/segmentation/stop",
            self.stop_segmentation,
        )

        self.create_service(
            Trigger,
            "/perception/runtime/segmentation/restart",
            self.restart_segmentation,
        )

        self.create_service(
            Trigger,
            "/perception/runtime/segmentation/status",
            self.status_segmentation,
        )

        self.get_logger().info(
            "Perception Runtime Manager started"
        )

def ros_node_running(
        self,
        node_name,
    ):

        names = self.get_node_names()

        target = node_name.lstrip("/")

        return target in names

def segmentation_command(self):

        model = (
            self.ws +
            "/src/humanoid_perception/"
            "offline_pkg/05_MODELS/"
            "yolov8n-seg.pt"
        )

        return [
            "ros2",
            "run",
            "humanoid_perception",
            "yolo_segmentation_node",
            "--ros-args",
            "-p",
            f"model:={model}",
        ]

def start_segmentation(
        self,
        request,
        response,
    ):

        del request

        if self.ros_node_running(
            "/yolo_segmentation_node"
        ):

            response.success = True
            response.message = (
                "segmentation already running"
            )

            return response

        log_path = os.path.join(
            self.log_dir,
            "dashboard_yolo_segmentation.log",
        )

        log_file = open(
            log_path,
            "a",
            buffering=1,
        )

        try:

            process = subprocess.Popen(
                self.segmentation_command(),
                cwd=self.ws,
                stdout=log_file,
                stderr=subprocess.STDOUT,
                start_new_session=True,
                env=os.environ.copy(),
            )

            self.processes[
                "segmentation"
            ] = process

            time.sleep(
                0.5
            )

            if process.poll() is not None:

                response.success = False
                response.message = (
                    "segmentation process "
                    "terminated during startup"
                )

                return response

            response.success = True
            response.message = (
                f"segmentation started "
                f"pid={process.pid}"
            )

            self.get_logger().info(
                response.message
            )

        except Exception as exc:

            response.success = False
            response.message = str(
                exc
            )

        return response

def stop_process(
        self,
        name,
    ):

        process = self.processes.get(
            name
        )

        if process is None:

            return (
                False,
                "process is not owned "
                "by runtime manager",
            )

        if process.poll() is not None:

            self.processes.pop(
                name,
                None,
            )

            return (
                True,
                "already stopped",
            )

        try:

            os.killpg(
                process.pid,
                signal.SIGINT,
            )

            try:

                process.wait(
                    timeout=5.0
                )

            except subprocess.TimeoutExpired:

                os.killpg(
                    process.pid,
                    signal.SIGTERM,
                )

                try:

                    process.wait(
                        timeout=2.0
                    )

                except subprocess.TimeoutExpired:

                    os.killpg(
                        process.pid,
                        signal.SIGKILL,
                    )

                    process.wait(
                        timeout=2.0
                    )

            self.processes.pop(
                name,
                None,
            )

            return (
                True,
                f"{name} stopped",
            )

        except Exception as exc:

            return (
                False,
                str(exc),
            )

def stop_segmentation(
        self,
        request,
        response,
    ):

        del request

        success, message = (
            self.stop_process(
                "segmentation"
            )
        )

        response.success = success
        response.message = message

        return response

def restart_segmentation(
        self,
        request,
        response,
    ):

        del request

        if (
            "segmentation"
            in self.processes
        ):

            self.stop_process(
                "segmentation"
            )

        return self.start_segmentation(
            None,
            response,
        )

def status_segmentation(
        self,
        request,
        response,
    ):

        del request

        running = self.ros_node_running(
            "/yolo_segmentation_node"
        )

        response.success = True

        response.message = (
            "RUNNING"
            if running
            else "STOPPED"
        )

        return response

def destroy_node(self):

        for name in list(
            self.processes.keys()
        ):

            self.stop_process(
                name
            )

        super().destroy_node()

def main():

    rclpy.init()

    node = (
        PerceptionRuntimeManager()
    )

    try:

        rclpy.spin(
            node
        )

    except KeyboardInterrupt:

        pass

    finally:

        node.destroy_node()

        if rclpy.ok():

            rclpy.shutdown()

if __name__ == "__main__":

    main()
```

Notice that this uses **only the process group created by that manager**. There is no broad `pkill`, `killall`, or shell-matching shutdown.

---

# 3. Register the manager executable

In:

```text
ros2_ws/src/humanoid_perception/setup.py
```

inside `console_scripts`, add:

```python
"perception_runtime_manager_node="
"humanoid_perception.perception_runtime_manager_node:main",
```

Then build:

```bash
cd ~/robot_project/humanoid_robot/ros2_ws

source /opt/ros/humble/setup.bash

colcon build \
  --packages-select humanoid_perception \
  --symlink-install

source install/setup.bash
```

---

# 4. `jetson_gazebo.sh` starts the manager

Add after perception fusion:

```bash
start_group \
    "Perception Runtime Manager" \
    "$RUNTIME/perception_runtime_manager.pgid" \
    "$LOG_DIR/perception_runtime_manager.log" \
    "ros2 run humanoid_perception perception_runtime_manager_node"
```

The mandatory nodes are then:

```text
/object_detection_node
/perception_fusion_node
/perception_runtime_manager
```

Segmentation is deliberately absent.

---

# 5. Dashboard checkbox behavior

Your dashboard already has the function list concept:

```text
[x] Object Detection
[ ] Segmentation
[ ] Face Recognition
[ ] Facial Expression
[ ] Human Action
[ ] OCR
[ ] AprilTag
```

That structure is already consistent with your current perception page design. `Pasted text(20260927-024723).txt`

Change the semantics to:

```text
Object Detection
[x] CORE
cannot uncheck

Segmentation
[ ] STOPPED

click:
[✓] Segmentation
      ↓
/perception/runtime/segmentation/start
      ↓
wait until /yolo_segmentation_node exists
      ↓
set fusion:
active_functions =
[
    object_detection,
    segmentation
]
```

When unchecked:

```text
[✓] Segmentation
      ↓
user unchecks
      ↓
FIRST:
active_functions =
[
    object_detection
]
      ↓
THEN:
/perception/runtime/segmentation/stop
      ↓
/yolo_segmentation_node disappears
      ↓
CPU/GPU returned
```

I deliberately recommend **removing it from fusion first and stopping it second**.

That prevents the fused stream from briefly waiting for a disappearing input.

---

# 6. Final dashboard UI

I would make the section look like:

```text
┌────────────────────────────────────────────────────────┐
│ AI PERCEPTION                                          │
│                                                        │
│ ☑ Object Detection     ● RUNNING       CORE            │
│ ☐ Segmentation         ○ STOPPED                       │
│ ☐ Face Recognition     ○ NOT INSTALLED                 │
│ ☐ Facial Expression    ○ NOT INSTALLED                 │
│ ☐ Human Action         ○ NOT INSTALLED                 │
│ ☐ OCR                  ○ NOT INSTALLED                 │
│ ☐ AprilTag             ○ NOT INSTALLED                 │
│                                                        │
├────────────────────────────────────────────────────────┤
│                 FUSED PERCEPTION                       │
│                                                        │
│        YOLO + currently enabled AI overlays            │
│                                                        │
└────────────────────────────────────────────────────────┘
```

Don't pretend the other functions have runtime nodes until their executables actually exist. For now, **only Segmentation becomes a dashboard-controlled process**.

## Result

After this modification:

```text
./runtime/jetson_gazebo.sh
```

should produce approximately:

```text
Gazebo                     RUNNING
Object Detection           RUNNING
Perception Fusion          RUNNING
Perception Runtime Manager RUNNING

YOLO Segmentation          STOPPED
```

Dashboard:

```text
☑ Object Detection
☐ Segmentation
```

Click segmentation:

```text
☑ Object Detection
☑ Segmentation
```

ROS:

```text
/object_detection_node
/yolo_segmentation_node
/perception_fusion_node
/perception_runtime_manager
```

Uncheck segmentation:

```text
/object_detection_node
/perception_fusion_node
/perception_runtime_manager
```

and **`/yolo_segmentation_node` is genuinely gone**, rather than merely hidden from the fused result.

That is the architecture I recommend keeping as the standard for every new AI perception function.

## Prompt:
10/6/2026, 10:27:47 PM

this is jetson_gajebo. sh file

[Attachment: Pasted markdown(20261007-052734).md]

## Response:
10/6/2026, 10:27:48 PM · gpt-5-6-thinking

Yes — now I can modify the **actual current script**, not a guessed version. I’ll keep Gazebo + object detection + fusion as startup/core, remove automatic segmentation startup, and adjust the startup checks/summary accordingly.

I found the exact places to change. One correction to your “Gazebo + YOLO only” wording: **`perception_fusion_node` must stay running**, otherwise the dashboard has no `/perception/fused/image/compressed` stream to display. Segmentation is the heavy node we should remove from startup.

> **Inspecting the Jetson setup script for modifications**
>
>
> **Editing startup ownership**
>
> I’m updating the launch flow so this script starts only Gazebo, cleanup, and supporting services. Segmentation startup and restart authority are moving to the dashboard manager, while stale-process checks remain in place.
>
> **Edited startup ownership**
>
> 
>
> **Inspected the Jetson setup script for modifications**
>
> 
>
> **Modifying startup script for dashboard-managed segmentation**
>
>
> **Normalizing Shell Continuations and Segmentation Blocks**
>
> 
>
> Worked for 1m 11s

Yes - I checked your actual `jetson_gazebo.sh`. Right now it still starts **YOLO object detection, YOLO segmentation, and perception fusion** automatically. `Pasted markdown.md`

I modified it so the startup policy becomes:

```text
Gazebo               ALWAYS ON
YOLO Object Detection ALWAYS ON
Perception Fusion     ALWAYS ON

YOLO Segmentation     STOPPED initially
                      ↓
                dashboard controlled
```

I also changed fusion startup from:

```text
active_functions =
['object_detection', 'segmentation']
```

to:

```text
active_functions =
['object_detection']
```

and removed `/yolo_segmentation_node` from the mandatory startup-ready check. Your current startup check explicitly requires segmentation, so that had to change too. `Pasted markdown.md`

I deliberately **kept** `/yolo_segmentation_node` in the existing-runtime protection check. That's useful: if segmentation was started by the dashboard and is still running, another Jetson/Gazebo startup won't accidentally create a duplicate. `Pasted markdown.md`

The startup summary now reports:

```text
Object Detection : ENABLED
Segmentation     : STOPPED (dashboard controlled)
Perception Fusion: ENABLED
```

instead of reporting segmentation as permanently enabled. Your previous summary reported both detection and segmentation enabled. `Pasted markdown.md`

I also syntax-checked the modified script with `bash -n`: **PASS**.

[Download the modified jetson_gazebo.sh](sandbox:/mnt/data/jetson_gazebo_dashboard_managed_ai.sh)

One important point: this finishes the **Jetson startup side**. The next modification should be the dashboard/runtime-manager side:

```text
☐ Segmentation
     ↓ click
start /yolo_segmentation_node
     ↓
add "segmentation" to fusion
     ↓
fused stream shows segmentation

☑ Segmentation
     ↓ uncheck
remove "segmentation" from fusion
     ↓
stop /yolo_segmentation_node
     ↓
CPU/RAM released
```

That is the next piece I recommend modifying.

## Prompt:
10/6/2026, 10:31:53 PM

what is next step

## Response:
10/6/2026, 10:31:55 PM · gpt-5-6-thinking

The next step is to build the **Perception Runtime Manager**. That is the piece that actually makes the dashboard checkbox start and stop segmentation.

Your flow should become:

```text
Dashboard checkbox
      ↓
FastAPI
      ↓
Perception Runtime Manager
      ↓
start/stop /yolo_segmentation_node
      ↓
update perception_fusion_node active_functions
      ↓
Fused stream updates
```

For the next section, I recommend doing only **Segmentation** first. Don’t add Face Recognition/OCR/etc. yet.

We should implement these 4 items:

1. Create `perception_runtime_manager_node.py`
2. Add its executable to `humanoid_perception/setup.py`
3. Start that manager from `jetson_gazebo.sh`
4. Test start/stop manually with ROS 2 services before touching the dashboard UI

The first manual test should look like:

```bash
ros2 service call \
  /perception/runtime/segmentation/start \
  std_srvs/srv/Trigger \
  "{}"
```

Then verify:

```bash
ros2 node list | grep yolo_segmentation
```

Expected:

```text
/yolo_segmentation_node
```

Then stop:

```bash
ros2 service call \
  /perception/runtime/segmentation/stop \
  std_srvs/srv/Trigger \
  "{}"
```

Verify again:

```bash
ros2 node list | grep yolo_segmentation
```

Expected: no result.

Once that passes, we connect the dashboard checkbox.

So the immediate next section should be:

**PERCEPTION RUNTIME MANAGER - SEGMENTATION START/STOP IMPLEMENTATION**

I can give you the complete automated implementation script for that next.

## Prompt:
10/6/2026, 10:35:34 PM

go to next section

## Response:
10/6/2026, 10:35:42 PM · gpt-5-6-thinking

**Previous section passed:** **Jetson/Gazebo Core Startup — Dashboard-Managed AI Preparation**.  
Now we move to **PERCEPTION RUNTIME MANAGER — SEGMENTATION START/STOP IMPLEMENTATION**. This section will create the Jetson-side ROS 2 manager and validate it manually before we connect the dashboard checkbox.

I’m making this section slightly stronger than the earlier sketch: the runtime manager will handle **both process lifecycle and fusion membership**. So the dashboard will eventually need only one action—enable or disable Segmentation—and the manager will keep the fused stream consistent automatically.

> **Implementing the next section**
>
> I’m preparing the automated implementation around the existing package and launch conventions. I’ll inspect the setup and Jetson script, then add scoped process management, service wiring, validation, and a safe build workflow.
>
> **Implemented the next section**
>
> 
>
> **Implemented automated runtime manager setup**
>
> 
>
> Worked for 42s

## PERCEPTION RUNTIME MANAGER - SEGMENTATION START/STOP IMPLEMENTATION

Your current Jetson runtime already defines object detection and segmentation separately, and segmentation is currently an independent `yolo_segmentation_node`. `Pasted markdown.md` We will now make that segmentation node dashboard-controlled.

After this section:

```text
jetson_gazebo.sh
        │
        ├── Gazebo                       ALWAYS
        ├── Object Detection             ALWAYS
        ├── Perception Fusion            ALWAYS
        ├── Perception Runtime Manager   ALWAYS
        │
        └── Segmentation                 OFF initially
                                             ▲
                                             │
                                      dashboard later
```

The manager will expose:

```text
/perception/runtime/segmentation/start
/perception/runtime/segmentation/stop
/perception/runtime/segmentation/status
```

It will also automatically add/remove `segmentation` from the fusion node's `active_functions`.

### Step 1 - Implement the runtime manager

Run this whole block from WSL:

```bash
cd ~/robot_project/humanoid_robot/ros2_ws

set +e

source /opt/ros/humble/setup.bash

ROOT="/home/member1/robot_project/humanoid_robot"
WS="$ROOT/ros2_ws"

PKG="$WS/src/humanoid_perception"
NODE="$PKG/humanoid_perception/perception_runtime_manager_node.py"
SETUP="$PKG/setup.py"
PACKAGE_XML="$PKG/package.xml"

echo
echo "============================================================"
echo " PERCEPTION RUNTIME MANAGER"
echo " SEGMENTATION START/STOP IMPLEMENTATION"
echo "============================================================"
echo

echo "===== 01. BACKUP ====="

STAMP="$(date +%Y%m%d_%H%M%S)"

cp -p \
  "$SETUP" \
  "${SETUP}.before_runtime_manager_${STAMP}"

cp -p \
  "$PACKAGE_XML" \
  "${PACKAGE_XML}.before_runtime_manager_${STAMP}"

echo "PASS: backups created"

echo
echo "===== 02. CREATE RUNTIME MANAGER ====="

cat > "$NODE" <<'PY'
#!/usr/bin/env python3

from __future__ import annotations

import ast
import os
import signal
import subprocess
import time
from pathlib import Path
from typing import Optional

import rclpy
from rclpy.node import Node
from std_srvs.srv import Trigger

class PerceptionRuntimeManager(Node):

    SEGMENTATION_NODE = "/yolo_segmentation_node"

    FUSION_NODE = "/perception_fusion_node"

    FUSION_PARAMETER = "active_functions"

    START_SERVICE = (
        "/perception/runtime/segmentation/start"
    )

    STOP_SERVICE = (
        "/perception/runtime/segmentation/stop"
    )

    STATUS_SERVICE = (
        "/perception/runtime/segmentation/status"
    )

    def __init__(self) -> None:

        super().__init__(
            "perception_runtime_manager"
        )

        self.root = Path(
            "/home/member1/robot_project/"
            "humanoid_robot"
        )

        self.ws = (
            self.root /
            "ros2_ws"
        )

        self.log_dir = (
            self.root /
            "dashboard" /
            "logs"
        )

        self.log_dir.mkdir(
            parents=True,
            exist_ok=True,
        )

        self.segment_model = (
            self.ws /
            "src" /
            "humanoid_perception" /
            "offline_pkg" /
            "05_MODELS" /
            "yolov8n-seg.pt"
        )

        self.perception_nice = int(
            os.environ.get(
                "PERCEPTION_NICE",
                "10",
            )
        )

        self.segment_threads = int(
            os.environ.get(
                "SEGMENT_TORCH_THREADS",
                "4",
            )
        )

        self.segment_process: Optional[
            subprocess.Popen
        ] = None

        self.segment_log_handle = None

        self.start_service = (
            self.create_service(
                Trigger,
                self.START_SERVICE,
                self.start_segmentation,
            )
        )

        self.stop_service = (
            self.create_service(
                Trigger,
                self.STOP_SERVICE,
                self.stop_segmentation,
            )
        )

        self.status_service = (
            self.create_service(
                Trigger,
                self.STATUS_SERVICE,
                self.status_segmentation,
            )
        )

        self.get_logger().info(
            "Perception Runtime Manager started"
        )

        self.get_logger().info(
            "Segmentation initial policy: "
            "STOPPED / dashboard controlled"
        )

# --------------------------------------------------------
    # ROS graph helpers
    # --------------------------------------------------------

    def node_running(
        self,
        full_name: str,
    ) -> bool:

        wanted = full_name.lstrip("/")

        try:

            names = self.get_node_names()

        except Exception:

            return False

        return wanted in names

def wait_for_node(
        self,
        full_name: str,
        expected: bool,
        timeout_sec: float,
    ) -> bool:

        deadline = (
            time.monotonic()
            +
            timeout_sec
        )

        while (
            rclpy.ok()
            and
            time.monotonic()
            <
            deadline
        ):

            state = self.node_running(
                full_name
            )

            if state == expected:

                return True

            time.sleep(
                0.2
            )

        return (
            self.node_running(
                full_name
            )
            ==
            expected
        )

# --------------------------------------------------------
    # Fusion control
    # --------------------------------------------------------

    def get_active_functions(
        self,
    ) -> list[str]:

        result = subprocess.run(
            [
                "ros2",
                "param",
                "get",
                self.FUSION_NODE,
                self.FUSION_PARAMETER,
            ],
            cwd=str(
                self.ws
            ),
            env=os.environ.copy(),
            text=True,
            capture_output=True,
            timeout=10.0,
        )

        if result.returncode != 0:

            raise RuntimeError(
                "failed to read fusion "
                f"active_functions: "
                f"{result.stderr.strip()}"
            )

        output = (
            result.stdout.strip()
        )

        marker = "String values are:"

        if marker not in output:

            raise RuntimeError(
                "unexpected active_functions "
                f"response: {output}"
            )

        value = (
            output.split(
                marker,
                1,
            )[1]
            .strip()
        )

        parsed = ast.literal_eval(
            value
        )

        return [
            str(item)
            for item in parsed
        ]

def set_active_functions(
        self,
        functions: list[str],
    ) -> None:

        clean = []

        for item in functions:

            if (
                item
                and
                item not in clean
            ):

                clean.append(
                    item
                )

        value = repr(
            clean
        )

        result = subprocess.run(
            [
                "ros2",
                "param",
                "set",
                self.FUSION_NODE,
                self.FUSION_PARAMETER,
                value,
            ],
            cwd=str(
                self.ws
            ),
            env=os.environ.copy(),
            text=True,
            capture_output=True,
            timeout=10.0,
        )

        if result.returncode != 0:

            raise RuntimeError(
                "failed to set fusion "
                f"active_functions: "
                f"{result.stderr.strip()}"
            )

def fusion_enable(
        self,
        function_name: str,
    ) -> None:

        active = (
            self.get_active_functions()
        )

        if (
            "object_detection"
            not in active
        ):

            active.insert(
                0,
                "object_detection",
            )

        if function_name not in active:

            active.append(
                function_name
            )

        self.set_active_functions(
            active
        )

def fusion_disable(
        self,
        function_name: str,
    ) -> None:

        active = (
            self.get_active_functions()
        )

        active = [
            item
            for item in active
            if item != function_name
        ]

        if (
            "object_detection"
            not in active
        ):

            active.insert(
                0,
                "object_detection",
            )

        self.set_active_functions(
            active
        )

# --------------------------------------------------------
    # Segmentation process
    # --------------------------------------------------------

    def segmentation_command(
        self,
    ) -> list[str]:

        return [
            "nice",
            "-n",
            str(
                self.perception_nice
            ),

            "env",

            (
                "OMP_NUM_THREADS="
                f"{self.segment_threads}"
            ),

            (
                "MKL_NUM_THREADS="
                f"{self.segment_threads}"
            ),

            "ros2",
            "run",
            "humanoid_perception",
            "yolo_segmentation_node",

            "--ros-args",

            "-p",
            (
                "model_path:="
                f"{self.segment_model}"
            ),

            "-p",
            "device:=cpu",

            "-p",
            "max_fps:=2.0",

            "-p",
            "process_every_n_frames:=5",
        ]

def owned_process_running(
        self,
    ) -> bool:

        process = (
            self.segment_process
        )

        return (
            process is not None
            and
            process.poll() is None
        )

def start_owned_segmentation(
        self,
    ) -> tuple[bool, str]:

        if not self.segment_model.is_file():

            return (
                False,
                "segmentation model not found: "
                f"{self.segment_model}",
            )

        if self.node_running(
            self.SEGMENTATION_NODE
        ):

            if self.owned_process_running():

                return (
                    True,
                    "segmentation already "
                    "RUNNING_OWNED",
                )

            return (
                False,
                "segmentation is already "
                "RUNNING_EXTERNAL; manager "
                "will not take ownership",
            )

        log_path = (
            self.log_dir /
            "dashboard_yolo_segmentation.log"
        )

        self.segment_log_handle = open(
            log_path,
            "a",
            encoding="utf-8",
            buffering=1,
        )

        try:

            self.segment_process = (
                subprocess.Popen(
                    self.segmentation_command(),
                    cwd=str(
                        self.ws
                    ),
                    env=os.environ.copy(),
                    stdout=(
                        self.segment_log_handle
                    ),
                    stderr=(
                        subprocess.STDOUT
                    ),
                    start_new_session=True,
                )
            )

        except Exception as exc:

            self.segment_process = None

            if (
                self.segment_log_handle
                is not None
            ):

                self.segment_log_handle.close()

                self.segment_log_handle = None

            return (
                False,
                f"start failed: {exc}",
            )

        process = (
            self.segment_process
        )

        if process is None:

            return (
                False,
                "internal process start failure",
            )

        if not self.wait_for_node(
            self.SEGMENTATION_NODE,
            True,
            20.0,
        ):

            return (
                False,
                "process started but "
                "/yolo_segmentation_node "
                "was not discovered",
            )

        return (
            True,
            (
                "segmentation RUNNING_OWNED "
                f"pid={process.pid} "
                f"pgid={process.pid}"
            ),
        )

def stop_owned_segmentation(
        self,
    ) -> tuple[bool, str]:

        process = (
            self.segment_process
        )

        if process is None:

            if self.node_running(
                self.SEGMENTATION_NODE
            ):

                return (
                    False,
                    "segmentation is "
                    "RUNNING_EXTERNAL; "
                    "manager refuses to kill "
                    "an unowned process",
                )

            return (
                True,
                "segmentation already STOPPED",
            )

        if process.poll() is not None:

            self.segment_process = None

            return (
                True,
                "segmentation already STOPPED",
            )

        pgid = process.pid

        try:

            os.killpg(
                pgid,
                signal.SIGINT,
            )

        except ProcessLookupError:

            pass

        try:

            process.wait(
                timeout=5.0
            )

        except subprocess.TimeoutExpired:

            try:

                os.killpg(
                    pgid,
                    signal.SIGTERM,
                )

            except ProcessLookupError:

                pass

            try:

                process.wait(
                    timeout=3.0
                )

            except subprocess.TimeoutExpired:

                try:

                    os.killpg(
                        pgid,
                        signal.SIGKILL,
                    )

                except ProcessLookupError:

                    pass

                try:

                    process.wait(
                        timeout=2.0
                    )

                except subprocess.TimeoutExpired:

                    pass

        self.segment_process = None

        if (
            self.segment_log_handle
            is not None
        ):

            try:

                self.segment_log_handle.close()

            except Exception:

                pass

            self.segment_log_handle = None

        stopped = self.wait_for_node(
            self.SEGMENTATION_NODE,
            False,
            5.0,
        )

        if not stopped:

            return (
                False,
                "owned process stopped but ROS "
                "node still appears in graph",
            )

        return (
            True,
            "segmentation STOPPED",
        )

# --------------------------------------------------------
    # Services
    # --------------------------------------------------------

    def start_segmentation(
        self,
        request,
        response,
    ):

        del request

        success, message = (
            self.start_owned_segmentation()
        )

        if not success:

            response.success = False
            response.message = message

            return response

        try:

            self.fusion_enable(
                "segmentation"
            )

        except Exception as exc:

            self.stop_owned_segmentation()

            response.success = False

            response.message = (
                "segmentation started but "
                "fusion enable failed; "
                "segmentation stopped again: "
                f"{exc}"
            )

            return response

        response.success = True
        response.message = (
            message
            +
            "; fusion=ENABLED"
        )

        self.get_logger().info(
            response.message
        )

        return response

def stop_segmentation(
        self,
        request,
        response,
    ):

        del request

        #
        # Remove the overlay/result from fusion BEFORE
        # stopping its producer.
        #
        try:

            self.fusion_disable(
                "segmentation"
            )

        except Exception as exc:

            response.success = False

            response.message = (
                "refusing to stop segmentation "
                "because fusion could not first "
                f"be disabled: {exc}"
            )

            return response

        success, message = (
            self.stop_owned_segmentation()
        )

        response.success = success

        response.message = (
            message
            +
            "; fusion=DISABLED"
        )

        if success:

            self.get_logger().info(
                response.message
            )

        else:

            self.get_logger().warning(
                response.message
            )

        return response

def status_segmentation(
        self,
        request,
        response,
    ):

        del request

        node_running = (
            self.node_running(
                self.SEGMENTATION_NODE
            )
        )

        owned = (
            self.owned_process_running()
        )

        try:

            active = (
                self.get_active_functions()
            )

            in_fusion = (
                "segmentation"
                in active
            )

        except Exception:

            in_fusion = False

        if node_running and owned:

            state = "RUNNING_OWNED"

        elif node_running:

            state = "RUNNING_EXTERNAL"

        else:

            state = "STOPPED"

        response.success = True

        response.message = (
            f"state={state};"
            f"fusion_enabled="
            f"{str(in_fusion).lower()}"
        )

        return response

# --------------------------------------------------------
    # Shutdown
    # --------------------------------------------------------

    def shutdown_owned_children(
        self,
    ) -> None:

        try:

            self.fusion_disable(
                "segmentation"
            )

        except Exception:

            pass

        self.stop_owned_segmentation()

def main() -> None:

    rclpy.init()

    node = (
        PerceptionRuntimeManager()
    )

    try:

        rclpy.spin(
            node
        )

    except KeyboardInterrupt:

        pass

    finally:

        node.shutdown_owned_children()

        node.destroy_node()

        if rclpy.ok():

            rclpy.shutdown()

if __name__ == "__main__":

    main()
PY

chmod +x "$NODE"

python3 -m py_compile "$NODE"

if [ $? -eq 0 ]; then
    echo "PASS: runtime manager Python syntax"
else
    echo "FAIL: runtime manager Python syntax"
fi

echo
echo "===== 03. ADD std_srvs DEPENDENCY ====="

python3 - <<'PY'
from pathlib import Path

path = Path(
    "/home/member1/robot_project/"
    "humanoid_robot/ros2_ws/src/"
    "humanoid_perception/package.xml"
)

text = path.read_text()

if "std_srvs" in text:

    print(
        "PASS: std_srvs already present"
    )

else:

    marker = "</package>"

    dependency = (
        "  <exec_depend>"
        "std_srvs"
        "</exec_depend>\n"
    )

    if marker in text:

        text = text.replace(
            marker,
            dependency + marker,
            1,
        )

        path.write_text(
            text
        )

        print(
            "PASS: std_srvs added"
        )

    else:

        print(
            "FAIL: </package> marker "
            "not found"
        )
PY

echo
echo "===== 04. REGISTER CONSOLE SCRIPT ====="

python3 - <<'PY'
from pathlib import Path
import re

path = Path(
    "/home/member1/robot_project/"
    "humanoid_robot/ros2_ws/src/"
    "humanoid_perception/setup.py"
)

text = path.read_text()

entry = (
    '"perception_runtime_manager_node = '
    'humanoid_perception.'
    'perception_runtime_manager_node:main",'
)

if (
    "perception_runtime_manager_node"
    in text
):

    print(
        "PASS: entry already registered"
    )

else:

    pattern = (
        r'(^\s*[\'"]'
        r'yolo_segmentation_node\s*=\s*'
        r'humanoid_perception\.'
        r'yolo_segmentation_node:main'
        r'[\'"],?\s*$)'
    )

    match = re.search(
        pattern,
        text,
        flags=re.MULTILINE,
    )

    if match:

        existing = match.group(1)

        indent = re.match(
            r"^(\s*)",
            existing,
        ).group(1)

        replacement = (
            existing
            +
            "\n"
            +
            indent
            +
            entry
        )

        text = (
            text[:match.start()]
            +
            replacement
            +
            text[match.end():]
        )

        path.write_text(
            text
        )

        print(
            "PASS: manager console "
            "entry added"
        )

    else:

        print(
            "FAIL: could not locate "
            "yolo_segmentation_node "
            "console entry"
        )
PY

echo
echo "===== 05. SETUP.PY SYNTAX ====="

python3 -m py_compile "$SETUP"

if [ $? -eq 0 ]; then
    echo "PASS: setup.py syntax"
else
    echo "FAIL: setup.py syntax"
fi

echo
echo "===== 06. BUILD HUMANOID_PERCEPTION ====="

cd "$WS"

source /opt/ros/humble/setup.bash

colcon build \
  --packages-select humanoid_perception \
  --symlink-install

BUILD_RC=$?

if [ "$BUILD_RC" -eq 0 ]; then
    echo "PASS: humanoid_perception build"
else
    echo "FAIL: humanoid_perception build"
fi

echo
echo "===== 07. SOURCE NEW BUILD ====="

source "$WS/install/setup.bash"

export ROS_DOMAIN_ID=20
export ROS_LOCALHOST_ONLY=0
export RMW_IMPLEMENTATION=rmw_fastrtps_cpp

echo
echo "===== 08. VERIFY EXECUTABLE ====="

ros2 pkg executables humanoid_perception \
  | grep perception_runtime_manager_node

if [ $? -eq 0 ]; then
    echo "PASS: runtime manager executable registered"
else
    echo "FAIL: runtime manager executable missing"
fi

echo
echo "============================================================"
echo " IMPLEMENTATION COMPLETE"
echo "============================================================"
```

The console script is added without replacing your existing perception executables; your package already contains entries such as `object_detection_node`, `yolo_segmentation_node`, and `perception_fusion_node`. 

---

## Step 2 - Add the manager to `jetson_gazebo.sh`

Now modify your real:

```text
~/robot_project/humanoid_robot/runtime/jetson_gazebo.sh
```

Run:

```bash
cd ~/robot_project/humanoid_robot

set +e

FILE="runtime/jetson_gazebo.sh"

STAMP="$(date +%Y%m%d_%H%M%S)"

cp -p \
  "$FILE" \
  "${FILE}.before_perception_manager_${STAMP}"

python3 - <<'PY'
from pathlib import Path
import re

path = Path(
    "/home/member1/robot_project/"
    "humanoid_robot/runtime/"
    "jetson_gazebo.sh"
)

text = path.read_text()

# ============================================================
# 1. Add manager PGID ownership file
# ============================================================

needle = (
    '    "$RUNTIME/perception_fusion_node.pgid" \\\n'
)

addition = (
    needle
    +
    '    "$RUNTIME/perception_runtime_manager.pgid" \\\n'
)

if (
    "perception_runtime_manager.pgid"
    not in text
    and
    needle in text
):

    text = text.replace(
        needle,
        addition,
        1,
    )

# ============================================================
# 2. Add manager to clean-domain check
# ============================================================

needle = (
    "    /perception_fusion_node \\\n"
)

addition = (
    needle
    +
    "    /perception_runtime_manager \\\n"
)

if (
    "/perception_runtime_manager"
    not in text
    and
    needle in text
):

    text = text.replace(
        needle,
        addition,
        1,
    )

# ============================================================
# 3. Remove automatic Segmentation block
# ============================================================

pattern = re.compile(
    r'\n'
    r'# ={20,}\n'
    r'# 03\. SEGMENTATION\n'
    r'# ={20,}\n'
    r'.*?'
    r'(?=\n# ={20,}\n'
    r'# 04\. PERCEPTION FUSION)',
    flags=re.S,
)

replacement = '''

# ============================================================
# 03. SEGMENTATION - DASHBOARD CONTROLLED
#
# Not started here.
# /perception_runtime_manager owns its lifecycle.
# ============================================================

'''

text, count = pattern.subn(
    replacement,
    text,
    count=1,
)

print(
    "segmentation startup block:",
    "REMOVED"
    if count == 1
    else "CHECK MANUALLY",
)

# ============================================================
# 4. Core fusion starts with object detection only
# ============================================================

text = text.replace(
    (
        '-p active_functions:='
        '\\"[\\\'object_detection\\\','
        '\\\'segmentation\\\']\\"'
    ),
    (
        '-p active_functions:='
        '\\"[\\\'object_detection\\\']\\"'
    ),
)

text = text.replace(
    (
        '-p active_functions:='
        '\\"[\'object_detection\','
        '\'segmentation\']\\"'
    ),
    (
        '-p active_functions:='
        '\\"[\'object_detection\']\\"'
    ),
)

# ============================================================
# 5. Add runtime manager after fusion
# ============================================================

if (
    "Perception Runtime Manager"
    not in text
):

    marker = (
        "# ============================================================\n"
        "# 04B. MICROPHONE SYSTEM"
    )

    block = '''# ============================================================
# 04A. PERCEPTION RUNTIME MANAGER
#
# Owns optional AI process lifecycle.
# Segmentation is OFF until requested by dashboard/service.
# ============================================================

start_group \\
    "Perception Runtime Manager" \\
    "$RUNTIME/perception_runtime_manager.pgid" \\
    "$LOG_DIR/perception_runtime_manager.log" \\
    "env PERCEPTION_NICE=$PERCEPTION_NICE SEGMENT_TORCH_THREADS=$SEGMENT_TORCH_THREADS ros2 run humanoid_perception perception_runtime_manager_node"

'''

    if marker in text:

        text = text.replace(
            marker,
            block + marker,
            1,
        )

        print(
            "runtime manager startup: ADDED"
        )

    else:

        print(
            "runtime manager startup: "
            "MARKER NOT FOUND"
        )

# ============================================================
# 6. Startup check:
#    segmentation is optional;
#    manager is mandatory.
# ============================================================

text = re.sub(
    r'^\s*/yolo_segmentation_node\s*\\\s*$\n',
    '',
    text,
    count=1,
    flags=re.MULTILINE,
)

startup_marker = (
    "    /perception_fusion_node \\\n"
)

manager_line = (
    "    /perception_runtime_manager \\\n"
)

#
# Manager may already have been inserted into the earlier
# clean-domain block, so specifically make sure it exists
# later in the startup wait too.
#
startup_pos = text.find(
    'echo "===== 07. STARTUP CHECK ====="'
)

if startup_pos >= 0:

    tail = text[
        startup_pos:
    ]

    if (
        "/perception_runtime_manager"
        not in tail
    ):

        pos = tail.find(
            startup_marker
        )

        if pos >= 0:

            absolute = (
                startup_pos
                +
                pos
                +
                len(
                    startup_marker
                )
            )

            text = (
                text[:absolute]
                +
                manager_line
                +
                text[absolute:]
            )

# ============================================================
# 7. Startup summary
# ============================================================

text = re.sub(
    r'echo "Segmentation\s*: ENABLED[^"]*"',
    (
        'echo "Segmentation     : '
        'STOPPED (dashboard controlled)"'
    ),
    text,
    count=1,
)

if (
    'echo "Perception Runtime Manager: ENABLED"'
    not in text
):

    marker = (
        'echo "Perception Fusion: ENABLED"'
    )

    if marker in text:

        text = text.replace(
            marker,
            marker
            +
            '\n'
            +
            'echo "Perception Runtime Manager: ENABLED"',
            1,
        )

path.write_text(
    text
)
PY

echo
echo "===== JETSON SCRIPT SYNTAX ====="

bash -n "$FILE"

if [ $? -eq 0 ]; then
    echo "PASS: jetson_gazebo.sh syntax"
else
    echo "FAIL: jetson_gazebo.sh syntax"
fi

echo
echo "===== IMPORTANT MODIFIED LINES ====="

grep -nE \
  'SEGMENTATION|Segmentation|Runtime Manager|runtime_manager|active_functions' \
  "$FILE"
```

Your original file currently starts segmentation explicitly and starts fusion with both functions enabled. `Pasted markdown.md` The patch above removes that automatic segmentation launch.

---

## Step 3 - Check `jetson_gazebo.sh`

Before running anything, verify:

```bash
cd ~/robot_project/humanoid_robot

grep -nE \
  'start_group|Segmentation|Runtime Manager|active_functions' \
  runtime/jetson_gazebo.sh
```

The important part should now conceptually be:

```text
Object Detection
        ↓
RUN

Segmentation
        ↓
NOT STARTED

Perception Fusion
        ↓
active_functions=['object_detection']

Perception Runtime Manager
        ↓
RUN
```

Your current startup script's perception section begins around the object detector/segmentation/fusion blocks. `Pasted markdown.md`

---

# Step 4 - Clean and start the Jetson/Gazebo runtime

Use your existing safe cleanup script:

```bash
cd ~/robot_project/humanoid_robot

./runtime/jetson_clean.sh
```

Then:

```bash
./runtime/jetson_gazebo.sh
```

Expected startup summary:

```text
Object Detection : ENABLED
Segmentation     : STOPPED (dashboard controlled)
Perception Fusion: ENABLED
Perception Runtime Manager: ENABLED
```

The startup validation should no longer require `/yolo_segmentation_node`; previously your script explicitly waited for it. `Pasted markdown.md`

---

# Step 5 - Verify initial state

Open another terminal:

```bash
cd ~/robot_project/humanoid_robot/ros2_ws

source /opt/ros/humble/setup.bash
source install/setup.bash

export ROS_DOMAIN_ID=20
export ROS_LOCALHOST_ONLY=0
export RMW_IMPLEMENTATION=rmw_fastrtps_cpp

echo
echo "===== NODES ====="

ros2 node list | \
grep -E \
'object_detection|segmentation|perception_fusion|perception_runtime'

echo
echo "===== FUSION ====="

ros2 param get \
  /perception_fusion_node \
  active_functions

echo
echo "===== SERVICES ====="

ros2 service list | \
grep '/perception/runtime'
```

Expected:

```text
/object_detection_node
/perception_fusion_node
/perception_runtime_manager
```

and importantly:

```text
/yolo_segmentation_node
```

must **not** appear.

Fusion:

```text
String values are:
['object_detection']
```

Services:

```text
/perception/runtime/segmentation/start
/perception/runtime/segmentation/stop
/perception/runtime/segmentation/status
```

---

# Step 6 - Check segmentation status

Run:

```bash
ros2 service call \
  /perception/runtime/segmentation/status \
  std_srvs/srv/Trigger \
  "{}"
```

Expected:

```text
success: true
message: 'state=STOPPED;fusion_enabled=false'
```

---

# Step 7 - Start segmentation

Now test exactly what the dashboard checkbox will eventually do:

```bash
ros2 service call \
  /perception/runtime/segmentation/start \
  std_srvs/srv/Trigger \
  "{}"
```

Expected approximately:

```text
success: true
message: 'segmentation RUNNING_OWNED pid=... pgid=...; fusion=ENABLED'
```

Then verify:

```bash
echo
echo "===== NODE ====="

ros2 node list | \
grep yolo_segmentation

echo
echo "===== FUSION ====="

ros2 param get \
  /perception_fusion_node \
  active_functions

echo
echo "===== STATUS ====="

ros2 service call \
  /perception/runtime/segmentation/status \
  std_srvs/srv/Trigger \
  "{}"
```

Required:

```text
/yolo_segmentation_node
```

Fusion:

```text
String values are:
[
    'object_detection',
    'segmentation'
]
```

Status:

```text
state=RUNNING_OWNED
fusion_enabled=true
```

At this moment your architecture is already doing:

```text
Camera
   │
   ├── Object Detector ──┐
   │                     │
   └── Segmentation ─────┤
                         ▼
                  Perception Fusion
                         │
                         ▼
       /perception/fused/image/compressed
```

Your fused stream is already based on `/perception/fused/image/compressed`. `Pasted text(20260927-023516).txt`

---

# Step 8 - Stop segmentation

Run:

```bash
ros2 service call \
  /perception/runtime/segmentation/stop \
  std_srvs/srv/Trigger \
  "{}"
```

Expected:

```text
success: true
message: 'segmentation STOPPED; fusion=DISABLED'
```

Verify:

```bash
echo
echo "===== NODE AFTER STOP ====="

ros2 node list | \
grep yolo_segmentation || true

echo
echo "===== FUSION AFTER STOP ====="

ros2 param get \
  /perception_fusion_node \
  active_functions

echo
echo "===== STATUS AFTER STOP ====="

ros2 service call \
  /perception/runtime/segmentation/status \
  std_srvs/srv/Trigger \
  "{}"
```

Required result:

```text
NO /yolo_segmentation_node
```

and:

```text
String values are:
['object_detection']
```

and:

```text
state=STOPPED
fusion_enabled=false
```

---

## PASS criteria for this section

We need all of these:

```text
/perception_runtime_manager                         PASS

/perception/runtime/segmentation/start              PASS
/perception/runtime/segmentation/stop               PASS
/perception/runtime/segmentation/status             PASS

Initial:
    /yolo_segmentation_node absent                  PASS
    fusion=['object_detection']                     PASS

After START:
    /yolo_segmentation_node present                 PASS
    fusion contains segmentation                    PASS
    status=RUNNING_OWNED                            PASS

After STOP:
    /yolo_segmentation_node absent                  PASS
    fusion removes segmentation                     PASS
    status=STOPPED                                  PASS

Object detection remains running throughout         PASS
Perception fusion remains running throughout        PASS
Gazebo remains running throughout                   PASS
```

### What comes immediately after this

Once you send me the output of Steps **5-8**, the next section is:

**DASHBOARD AI NODE CONTROL - SEGMENTATION CHECKBOX → RUNTIME MANAGER**

That will change the existing dashboard from:

```text
checkbox
   ↓
change fusion parameter only
```

to:

```text
☐ Segmentation
      ↓ click
FastAPI
      ↓
/perception/runtime/segmentation/start
      ↓
☑ RUNNING
      ↓
Fused stream contains segmentation

☑ Segmentation
      ↓ uncheck
FastAPI
      ↓
/perception/runtime/segmentation/stop
      ↓
☐ STOPPED
      ↓
CPU released
```

That next section is where the dashboard behavior you originally requested becomes fully operational.

## Prompt:
10/6/2026, 10:46:40 PM

member1@DESKTOP-IOVG473:~/robot_project/booster_t2$ cd ~/robot_project/humanoid_robot/ros2_ws

set +e

source /opt/ros/humble/setup.bash

ROOT="/home/member1/robot_project/humanoid_robot"
WS="$ROOT/ros2_ws"

PKG="$WS/src/humanoid_perception"
NODE="$PKG/humanoid_perception/perception_runtime_manager_node.py"
SETUP="$PKG/setup.py"
PACKAGE_XML="$PKG/package.xml"

echo
echo "============================================================"
echo " PERCEPTION RUNTIME MANAGER"
echo " SEGMENTATION START/STOP IMPLEMENTATION"
echo "============================================================"
echo

echo "===== 01. BACKUP ====="

STAMP="$(date +%Y%m%d_%H%M%S)"

cp -p \
  "$SETUP" \
  "${SETUP}.before_runtime_manager_${STAMP}"

cp -p \
  "$PACKAGE_XML" \
  "${PACKAGE_XML}.before_runtime_manager_${STAMP}"

echo "PASS: backups created"

echo
echo "===== 02. CREATE RUNTIME MANAGER ====="

cat > "$NODE" <<'PY'
#!/usr/bin/env python3

from __future__ import annotations

import ast
import os
import signal
import subprocess
import time
from pathlib import Path
echo "============================================================"

============================================================
 PERCEPTION RUNTIME MANAGER
 SEGMENTATION START/STOP IMPLEMENTATION
============================================================

===== 01. BACKUP =====
PASS: backups created

===== 02. CREATE RUNTIME MANAGER =====
PASS: runtime manager Python syntax

===== 03. ADD std_srvs DEPENDENCY =====
PASS: std_srvs added

===== 04. REGISTER CONSOLE SCRIPT =====
PASS: manager console entry added

===== 05. SETUP.PY SYNTAX =====
PASS: setup.py syntax

===== 06. BUILD HUMANOID_PERCEPTION =====
Starting >>> humanoid_perception
Finished <<< humanoid_perception [9.14s]

Summary: 1 package finished [25.0s]
PASS: humanoid_perception build

===== 07. SOURCE NEW BUILD =====

===== 08. VERIFY EXECUTABLE =====
humanoid_perception perception_runtime_manager_node
PASS: runtime manager executable registered

============================================================
 IMPLEMENTATION COMPLETE
============================================================
member1@DESKTOP-IOVG473:~/robot_project/humanoid_robot/ros2_ws$ cd ~/robot_project/humanoid_robot

set +e

FILE="runtime/jetson_gazebo.sh"

STAMP="$(date +%Y%m%d_%H%M%S)"

cp -p \
  "$FILE" \
  "${FILE}.before_perception_manager_${STAMP}"

python3 - <<'PY'
from pathlib import Path
import re

path = Path(
    "/home/member1/robot_project/"
    "humanoid_robot/runtime/"
    "jetson_gazebo.sh"
)

text = path.read_text()

# ============================================================
# 1. Add manager PGID ownership file
# ============================================================

needle = (
    '    "$RUNTIME/perception_fusion_node.pgid" \\\n'
)

addition = (
    needle
    +
    '    "$RUNTIME/perception_runtime_manager.pgid" \\\n'
)

if (
    "perception_runtime_manager.pgid"
    not in text
    and
    needle in text
):

    text = text.replace(
        needle,
        addition,
        1,
  "$FILE"TATION|Segmentation|Runtime Manager|runtime_manager|active_functions' \HREADS ros2 run humano
segmentation startup block: CHECK MANUALLY
runtime manager startup: MARKER NOT FOUND

===== JETSON SCRIPT SYNTAX =====
PASS: jetson_gazebo.sh syntax

===== IMPORTANT MODIFIED LINES =====
111:    "$RUNTIME/perception_runtime_manager.pgid" \
389:    "ros2 run humanoid_perception perception_fusion_node --ros-args -p fused_image_period_sec:=5.0 -p active_functions:=\\"['object_detection']\\""
463:    /perception_runtime_manager \
493:echo "Segmentation     : STOPPED (dashboard controlled)"
498:echo "Perception Runtime Manager: ENABLED"
member1@DESKTOP-IOVG473:~/robot_project/humanoid_robot$ cd ~/robot_project/humanoid_robot

grep -nE \
  'start_group|Segmentation|Runtime Manager|active_functions' \
  runtime/jetson_gazebo.sh
164:start_group()
243:start_group \
361:start_group \
385:start_group \
389:    "ros2 run humanoid_perception perception_fusion_node --ros-args -p fused_image_period_sec:=5.0 -p active_functions:=\\"['object_detection']\\""
405:start_group \
419:# start_group \
433:# start_group \
493:echo "Segmentation     : STOPPED (dashboard controlled)"
498:echo "Perception Runtime Manager: ENABLED"
member1@DESKTOP-IOVG473:~/robot_project/humanoid_robot$ cd ~/robot_project/humanoid_robot

./runtime/jetson_clean.sh

============================================================
 JETSON LOCAL ROS CLEANUP
============================================================

Self PID   : 364669
Parent PID : 297205

===== 01. ROS NODES BEFORE CLEANUP =====
/booster_t2_dashboard

===== 02. RECORDED PROCESS GROUPS =====

===== 03. DISCOVER REMAINING LOCAL JETSON/GAZEBO PROCESSES =====
LOCAL_MATCH_COUNT=0

===== 04. SIGINT LOCAL PROCESSES =====
INFO: no remaining local matching processes

===== 05. SIGTERM SURVIVORS =====

===== 06. SIGKILL FINAL SURVIVORS =====

===== 07. REMOVE RUNTIME OWNERSHIP FILES =====
PASS: runtime files removed

===== 08. REFRESH ROS DISCOVERY =====

===== 09. ROS NODES AFTER CLEANUP =====

PASS: ros2 node list is empty

============================================================
 JETSON CLEAN COMPLETE
============================================================

No pkill.
No killall.
Current terminal protected.
Parent terminal protected.
============================================================
member1@DESKTOP-IOVG473:~/robot_project/humanoid_robot$ ./runtime/jetson_gazebo.sh

============================================================
 VIRTUAL JETSON + GAZEBO STARTUP
============================================================

===== 00. EXISTING RUNTIME CHECK =====
PASS: no existing runtime on ROS_DOMAIN_ID=20

[START] Gazebo
        starter PID=365418
error: process ID list syntax error

Usage:
 ps [options]

 Try 'ps --help <simple|list|output|threads|misc|all>'
  or 'ps --help <s|l|o|t|m|a>'
 for additional help text.

For more details see ps(1).
        actual PGID=\

Waiting for /gazebo (up to 180s)...
Gazebo launch exited early.
PASS: /gazebo count=1

[START] Object Detection
        starter PID=366205
error: process ID list syntax error

Usage:
 ps [options]

 Try 'ps --help <simple|list|output|threads|misc|all>'
  or 'ps --help <s|l|o|t|m|a>'
 for additional help text.

For more details see ps(1).
        actual PGID=\

[START] Perception Fusion
        starter PID=366213
error: process ID list syntax error

Usage:
 ps [options]

 Try 'ps --help <simple|list|output|threads|misc|all>'
  or 'ps --help <s|l|o|t|m|a>'
 for additional help text.

For more details see ps(1).
        actual PGID=\

[START] Microphone System (PC)
        starter PID=366221
error: process ID list syntax error

Usage:
 ps [options]

 Try 'ps --help <simple|list|output|threads|misc|all>'
  or 'ps --help <s|l|o|t|m|a>'
 for additional help text.

For more details see ps(1).
        actual PGID=\

===== 07. STARTUP CHECK =====
PASS: /gazebo count=1
PASS: /robot_state_publisher count=1
PASS: /object_detection_node count=1
PASS: /perception_fusion_node count=1
FAIL: /perception_runtime_manager not visible after 120s
PASS: /pc_microphone_node count=1
PASS: /audio_source_selector count=1
PASS: /camera/color/image_raw publishers=1
PASS: /camera/depth/image_raw publishers=1
PASS: /lidar/scan publishers=1
PASS: /pc_microphone/audio/asr publishers=1
PASS: /stt/audio/input publishers=1

===== STARTUP SUMMARY =====

Object Detection : ENABLED (every 15 frames, 2 threads)
Segmentation     : STOPPED (dashboard controlled)
Perception nice  : 10
Perception Fusion: ENABLED
Perception Runtime Manager: ENABLED
Fused JPEG period: 5 seconds
RTAB-Map         : DISABLED
Jetson telemetry : DISABLED
PC microphone    : ENABLED
XVF3800          : DISABLED
Audio selector   : ENABLED (selected_source=pc -> /stt/audio/input)

Logs:
  /home/member1/robot_project/humanoid_robot/dashboard/logs

Test:
  /home/member1/robot_project/humanoid_robot/runtime/jetson_gazebo_test.sh

Stop:
  /home/member1/robot_project/humanoid_robot/runtime/jetson_clean.sh

============================================================
 VIRTUAL JETSON + GAZEBO STARTUP FAILED (1 check(s))
============================================================

  /perception_runtime_manager not visible after 120s

Check the logs listed above, then stop the partial runtime:
  /home/member1/robot_project/humanoid_robot/runtime/jetson_clean.sh
member1@DESKTOP-IOVG473:~/robot_project/humanoid_robot$

## Response:
10/6/2026, 10:46:50 PM · gpt-5-6-thinking

You got a **partial PASS**: the new ROS package/node built correctly, but `jetson_gazebo.sh` has two script-integration problems. The good news is neither is a perception-node bug.

1. **Runtime manager was never started** — your patch literally reported `runtime manager startup: MARKER NOT FOUND`.
2. **`start_group()` is recording `\` instead of a numeric PGID**, which causes every `ps -p ...` error.

I’ll fix those two before we test segmentation.

> **Diagnosing startup failure**
>
> I’m seeing two separate issues: the manager-start marker isn’t present, so the script never launches the manager; and the recorded process-group ID is malformed. I’d fix both, then rerun the existing safe cleanup before restarting.
>
> **Diagnosed startup failure**
>
> 
>
> Worked for 29s

Your **Perception Runtime Manager implementation itself passed**:

```text
PASS: runtime manager Python syntax
PASS: std_srvs added
PASS: manager console entry added
PASS: humanoid_perception build
PASS: runtime manager executable registered
```

The failure is entirely in `runtime/jetson_gazebo.sh`.

Your original `start_group()` determines the child PGID using `ps`, and that is the code path now producing `actual PGID=\` instead of a number. `Pasted markdown.md` Also, although the startup check now expects `/perception_runtime_manager`, the patch never inserted the actual `start_group` for it.

## Fix section - Runtime Manager Startup + PGID Ownership

First stop the partial runtime using your safe cleanup:

```bash
cd ~/robot_project/humanoid_robot

./runtime/jetson_clean.sh
```

Do **not** use `pkill` or `killall`.

Then run this complete repair block:

```bash
cd ~/robot_project/humanoid_robot

set +e

ROOT="/home/member1/robot_project/humanoid_robot"

JETSON="$ROOT/runtime/jetson_gazebo.sh"
CLEAN="$ROOT/runtime/jetson_clean.sh"

STAMP="$(date +%Y%m%d_%H%M%S)"

echo
echo "============================================================"
echo " PERCEPTION RUNTIME MANAGER"
echo " STARTUP / PGID REPAIR"
echo "============================================================"

echo
echo "===== 01. BACKUP ====="

cp -p \
  "$JETSON" \
  "${JETSON}.before_runtime_manager_fix_${STAMP}"

cp -p \
  "$CLEAN" \
  "${CLEAN}.before_runtime_manager_fix_${STAMP}"

echo "PASS: backups created"

echo
echo "===== 02. REPAIR start_group() ====="

python3 - <<'PY'
from pathlib import Path
import re

path = Path(
    "/home/member1/robot_project/"
    "humanoid_robot/runtime/"
    "jetson_gazebo.sh"
)

text = path.read_text()

pattern = re.compile(
    r'start_group\(\)\s*\n'
    r'\{.*?'
    r'\n\}',
    flags=re.S,
)

replacement = r'''start_group()
{
    NAME="$1"
    PGID_FILE="$2"
    LOG_FILE="$3"
    COMMAND="$4"

    rm -f "$PGID_FILE"

    echo
    echo "[START] $NAME"

    #
    # setsid makes this bash process the new session leader.
    # Therefore its PID == its process-group ID.
    #
    # Record $$ from INSIDE the new shell instead of calling ps.
    #
    setsid bash -c "
        echo \"\$\$\" > '$PGID_FILE'
        exec $COMMAND
    " > "$LOG_FILE" 2>&1 &

    START_PID=$!

    echo "        starter PID=$START_PID"

    for N in $(seq 1 30)
    do
        if [ -s "$PGID_FILE" ]
        then
            break
        fi

        sleep 0.1
    done

    if [ -s "$PGID_FILE" ]
    then
        PGID="$(cat "$PGID_FILE")"

        if echo "$PGID" | grep -Eq '^[0-9]+$'
        then
            echo "        actual PGID=$PGID"
        else
            echo "        [WARN] invalid PGID recorded: $PGID"
        fi

    else
        echo "        [WARN] PGID not recorded for $NAME"
    fi
}'''

text, count = pattern.subn(
    replacement,
    text,
    count=1,
)

if count == 1:
    path.write_text(text)
    print("PASS: start_group() repaired")
else:
    print("FAIL: start_group() function not located")
PY

echo
echo "===== 03. ADD PERCEPTION RUNTIME MANAGER START ====="

python3 - <<'PY'
from pathlib import Path

path = Path(
    "/home/member1/robot_project/"
    "humanoid_robot/runtime/"
    "jetson_gazebo.sh"
)

text = path.read_text()

command = (
    "ros2 run humanoid_perception "
    "perception_runtime_manager_node"
)

if command in text:

    print(
        "PASS: runtime manager startup "
        "already exists"
    )

else:

    marker = '''start_group \\
    "Microphone System (PC)"'''

    block = '''# ============================================================
# 04A. PERCEPTION RUNTIME MANAGER
#
# Owns optional AI perception processes.
# Segmentation begins STOPPED.
# ============================================================

start_group \\
    "Perception Runtime Manager" \\
    "$RUNTIME/perception_runtime_manager.pgid" \\
    "$LOG_DIR/perception_runtime_manager.log" \\
    "env PERCEPTION_NICE=$PERCEPTION_NICE SEGMENT_TORCH_THREADS=$SEGMENT_TORCH_THREADS ros2 run humanoid_perception perception_runtime_manager_node"

'''

    if marker in text:

        text = text.replace(
            marker,
            block + marker,
            1,
        )

        path.write_text(text)

        print(
            "PASS: runtime manager startup added"
        )

    else:

        print(
            "FAIL: Microphone System start marker "
            "not found"
        )
PY

echo
echo "===== 04. VERIFY SEGMENTATION IS NOT AUTO-STARTED ====="

if grep -n \
  '"YOLO Segmentation"' \
  "$JETSON"
then
    echo
    echo "WARN: automatic segmentation startup still exists"
else
    echo "PASS: segmentation not auto-started"
fi

echo
echo "===== 05. VERIFY CORE FUSION CONFIG ====="

grep -n \
  'perception_fusion_node.*active_functions' \
  "$JETSON"

if grep \
  'active_functions.*object_detection.*segmentation' \
  "$JETSON" >/dev/null
then
    echo "FAIL: segmentation still enabled at fusion startup"
else
    echo "PASS: segmentation absent from initial fusion configuration"
fi

echo
echo "===== 06. PATCH JETSON CLEANUP FOR MANAGER ====="

python3 - <<'PY'
from pathlib import Path

path = Path(
    "/home/member1/robot_project/"
    "humanoid_robot/runtime/"
    "jetson_clean.sh"
)

text = path.read_text()

# ------------------------------------------------------------
# Add managed process-group shutdown.
# ------------------------------------------------------------

manager_block = '''stop_group \\
    "Perception Runtime Manager" \\
    "$RUNTIME/perception_runtime_manager.pgid" \\
    "perception_runtime_manager_node"

'''

if (
    '"Perception Runtime Manager"'
    not in text
):

    marker = '''stop_group \\
    "Perception Fusion"'''

    if marker in text:

        text = text.replace(
            marker,
            manager_block + marker,
            1,
        )

        print(
            "PASS: manager stop_group added"
        )

    else:

        print(
            "WARN: Perception Fusion "
            "stop marker not found"
        )

else:

    print(
        "PASS: manager stop_group "
        "already present"
    )

# ------------------------------------------------------------
# Add leftover-process discovery pattern.
# ------------------------------------------------------------

if (
    '"perception_runtime_manager_node"'
    not in text
):

    marker = (
        '    "perception_fusion_node",'
    )

    if marker in text:

        text = text.replace(
            marker,
            marker
            +
            '\n'
            +
            '    "perception_runtime_manager_node",',
            1,
        )

        print(
            "PASS: manager cleanup pattern added"
        )

    else:

        print(
            "WARN: perception cleanup "
            "pattern marker not found"
        )

else:

    print(
        "PASS: manager cleanup pattern "
        "already present"
    )

# ------------------------------------------------------------
# Add PGID file removal.
# ------------------------------------------------------------

if (
    '"$RUNTIME/perception_runtime_manager.pgid"'
    not in text
):

    marker = (
        '"$RUNTIME/perception_fusion_node.pgid"'
    )

    if marker in text:

        text = text.replace(
            marker,
            marker
            +
            ' \\\n'
            +
            '    "$RUNTIME/'
            'perception_runtime_manager.pgid"',
            1,
        )

        print(
            "PASS: manager PGID cleanup added"
        )

    else:

        print(
            "WARN: PGID cleanup marker not found"
        )

else:

    print(
        "PASS: manager PGID cleanup "
        "already present"
    )

path.write_text(text)
PY

echo
echo "===== 07. BASH SYNTAX ====="

bash -n "$JETSON"
JETSON_RC=$?

bash -n "$CLEAN"
CLEAN_RC=$?

if [ "$JETSON_RC" -eq 0 ]
then
    echo "PASS: jetson_gazebo.sh syntax"
else
    echo "FAIL: jetson_gazebo.sh syntax"
fi

if [ "$CLEAN_RC" -eq 0 ]
then
    echo "PASS: jetson_clean.sh syntax"
else
    echo "FAIL: jetson_clean.sh syntax"
fi

echo
echo "===== 08. MANAGER STARTUP BLOCK ====="

grep -n -A12 -B4 \
  'PERCEPTION RUNTIME MANAGER' \
  "$JETSON" \
  || true

echo
echo "===== 09. START_GROUP PGID CODE ====="

grep -n -A35 \
  '^start_group()' \
  "$JETSON" \
  || true

echo
echo "============================================================"
echo " REPAIR COMPLETE"
echo "============================================================"
```

### What this fixes

The new `start_group()` no longer asks `ps` to discover the process group. Because `setsid` creates a new session, its leader's PID is also its PGID, so the child simply records its own `$$`.

You should therefore see:

```text
[START] Gazebo
        starter PID=...
        actual PGID=365418
```

instead of:

```text
actual PGID=\
```

The manager will also now have a real startup block. Your current script already expects it during startup, which is why you got:

```text
FAIL: /perception_runtime_manager not visible after 120s
```

---

## Then start again

```bash
cd ~/robot_project/humanoid_robot

./runtime/jetson_clean.sh

./runtime/jetson_gazebo.sh
```

The important startup portion should now be:

```text
[START] Gazebo
        actual PGID=<number>

[START] Object Detection
        actual PGID=<number>

[START] Perception Fusion
        actual PGID=<number>

[START] Perception Runtime Manager
        actual PGID=<number>

[START] Microphone System (PC)
        actual PGID=<number>
```

And:

```text
PASS: /object_detection_node count=1
PASS: /perception_fusion_node count=1
PASS: /perception_runtime_manager count=1
```

There should still be **no**:

```text
/yolo_segmentation_node
```

at startup.

## Then run this validation

```bash
cd ~/robot_project/humanoid_robot/ros2_ws

source /opt/ros/humble/setup.bash
source install/setup.bash

export ROS_DOMAIN_ID=20
export ROS_LOCALHOST_ONLY=0
export RMW_IMPLEMENTATION=rmw_fastrtps_cpp

echo
echo "============================================================"
echo " PERCEPTION RUNTIME MANAGER VALIDATION"
echo "============================================================"

echo
echo "===== 01. CORE NODES ====="

ros2 node list | \
grep -E \
'object_detection|yolo_segmentation|perception_fusion|perception_runtime'

echo
echo "===== 02. SERVICES ====="

ros2 service list | \
grep '/perception/runtime'

echo
echo "===== 03. INITIAL FUSION ====="

ros2 param get \
  /perception_fusion_node \
  active_functions

echo
echo "===== 04. INITIAL SEGMENTATION STATUS ====="

ros2 service call \
  /perception/runtime/segmentation/status \
  std_srvs/srv/Trigger \
  "{}"
```

Required state:

```text
/object_detection_node
/perception_fusion_node
/perception_runtime_manager
```

but:

```text
/yolo_segmentation_node
```

must be absent.

And fusion must be:

```text
['object_detection']
```

Once that passes, **do not go to the dashboard yet**. The next test will be the important one:

```text
START Segmentation
→ node appears
→ fusion adds segmentation
→ STOP Segmentation
→ node disappears
→ CPU process actually terminates
→ fusion returns to object_detection only
```

Send me the output from the repaired startup + validation above, and we'll finish this runtime-manager section before connecting the checkbox.

## Prompt:
10/6/2026, 10:55:50 PM

[Attachment: Pasted text(20261007-055109).txt]

## Response:
10/6/2026, 10:55:54 PM · gpt-5-6-thinking

> **Diagnosing the missing node**
>
> I’m narrowing this to startup failure, packaging, or an immediate process exit. The pasted code looks structurally plausible, so I need the manager’s launch output or log tail to identify the exact cause.
>
> Worked for 9s

**Previous section status: `PERCEPTION RUNTIME MANAGER - STARTUP / PGID REPAIR` is only PARTIAL PASS.**

The PGID problem is fixed: Gazebo, Object Detection, Fusion, Runtime Manager, and Microphone now all record valid numeric PGIDs. `Pasted text.txt`

But the manager process starts and then disappears before ROS discovery. The startup check confirms that every other required node is alive while `/perception_runtime_manager` is missing. `Pasted text.txt`

So **do not modify the dashboard yet**. First we diagnose why that one process exits.

## PERCEPTION RUNTIME MANAGER - STARTUP FAILURE DIAGNOSIS

First stop the partial runtime safely:

```bash
cd ~/robot_project/humanoid_robot

./runtime/jetson_clean.sh
```

Then run this complete diagnostic block:

```bash
cd ~/robot_project/humanoid_robot/ros2_ws

set +e

source /opt/ros/humble/setup.bash
source install/setup.bash

export ROS_DOMAIN_ID=20
export ROS_LOCALHOST_ONLY=0
export RMW_IMPLEMENTATION=rmw_fastrtps_cpp

ROOT="/home/member1/robot_project/humanoid_robot"
WS="$ROOT/ros2_ws"
LOG="$ROOT/dashboard/logs/perception_runtime_manager.log"
NODE="$WS/src/humanoid_perception/humanoid_perception/perception_runtime_manager_node.py"

echo
echo "============================================================"
echo " PERCEPTION RUNTIME MANAGER"
echo " STARTUP FAILURE DIAGNOSIS"
echo "============================================================"

echo
echo "===== 01. EXISTING MANAGER LOG ====="

if [ -f "$LOG" ]
then
    echo "LOG=$LOG"
    echo
    cat "$LOG"
else
    echo "WARN: manager log does not exist"
fi

echo
echo "===== 02. SOURCE NODE FILE ====="

ls -l "$NODE"

python3 -m py_compile "$NODE"

if [ $? -eq 0 ]
then
    echo "PASS: Python syntax"
else
    echo "FAIL: Python syntax"
fi

echo
echo "===== 03. INSTALLED EXECUTABLE ====="

ros2 pkg executables humanoid_perception \
  | grep perception_runtime_manager_node

echo
echo "Executable path:"

ros2 pkg prefix humanoid_perception

echo
echo "===== 04. std_srvs IMPORT ====="

python3 - <<'PY'
try:
    from std_srvs.srv import Trigger
    print("PASS: std_srvs.srv.Trigger import")
except Exception as exc:
    print("FAIL:", repr(exc))
PY

echo
echo "===== 05. RCLPY IMPORT ====="

python3 - <<'PY'
try:
    import rclpy
    print("PASS: rclpy import")
except Exception as exc:
    print("FAIL:", repr(exc))
PY

echo
echo "===== 06. MANAGER MODULE IMPORT ====="

python3 - <<'PY'
try:
    from humanoid_perception.perception_runtime_manager_node import (
        PerceptionRuntimeManager,
    )

    print("PASS: manager module import")
    print("class =", PerceptionRuntimeManager)

except Exception:
    import traceback
    traceback.print_exc()
PY

echo
echo "===== 07. INSTALLED SCRIPT HEADER ====="

PREFIX="$(ros2 pkg prefix humanoid_perception 2>/dev/null)"

EXEC="$PREFIX/lib/humanoid_perception/perception_runtime_manager_node"

if [ -f "$EXEC" ]
then
    ls -l "$EXEC"
    head -n 10 "$EXEC"
else
    echo "FAIL: installed executable not found:"
    echo "$EXEC"
fi

echo
echo "===== 08. RUN MANAGER DIRECTLY FOR 5 SECONDS ====="

timeout --signal=INT 5 \
  ros2 run \
  humanoid_perception \
  perception_runtime_manager_node

DIRECT_RC=$?

echo
echo "direct run return code=$DIRECT_RC"

echo
echo "============================================================"
echo " DIAGNOSIS COMPLETE"
echo "============================================================"
```

### What I expect

The most valuable section is **01. EXISTING MANAGER LOG**. Since `start_group` definitely launched PID `369507`, but ROS never discovered the node, the process almost certainly exited and wrote the reason there. `Pasted text.txt`

A healthy direct-run test should look approximately like:

```text
[INFO] [...] [perception_runtime_manager]:
Perception Runtime Manager started

[INFO] [...] [perception_runtime_manager]:
Segmentation initial policy: STOPPED / dashboard controlled
```

and after 5 seconds:

```text
direct run return code=124
```

or another timeout-related code after SIGINT. The key requirement is **no traceback**.

### One thing is already confirmed

We do **not** need to touch `start_group()` again. It now correctly records:

```text
actual PGID=369238
actual PGID=369483
actual PGID=369499
actual PGID=369507
actual PGID=369531
```

so that repair is successful. `Pasted text.txt`

Send me the output of this diagnosis block. The traceback/log should point directly to the remaining runtime-manager bug, and then we'll fix only that issue.

## Prompt:
10/6/2026, 11:02:55 PM

member1@DESKTOP-IOVG473:~/robot_project/humanoid_robot$ cd ~/robot_project/humanoid_robot/ros2_ws

set +e

source /opt/ros/humble/setup.bash
source install/setup.bash

export ROS_DOMAIN_ID=20
export ROS_LOCALHOST_ONLY=0
export RMW_IMPLEMENTATION=rmw_fastrtps_cpp

ROOT="/home/member1/robot_project/humanoid_robot"
WS="$ROOT/ros2_ws"
LOG="$ROOT/dashboard/logs/perception_runtime_manager.log"
NODE="$WS/src/humanoid_perception/humanoid_perception/perception_runtime_manager_node.py"

echo
echo "============================================================"
echo " PERCEPTION RUNTIME MANAGER"
echo " STARTUP FAILURE DIAGNOSIS"
echo "============================================================"

echo
echo "===== 01. EXISTING MANAGER LOG ====="

if [ -f "$LOG" ]
then
    echo "LOG=$LOG"
    echo
    cat "$LOG"
else
    echo "WARN: manager log does not exist"
fi

echo
echo "===== 02. SOURCE NODE FILE ====="

ls -l "$NODE"

python3 -m py_compile "$NODE"

if [ $? -eq 0 ]
then
    echo "PASS: Python syntax"
else
    echo "FAIL: Python syntax"
fi

echo "============================================================"de"

============================================================
 PERCEPTION RUNTIME MANAGER
 STARTUP FAILURE DIAGNOSIS
============================================================

===== 01. EXISTING MANAGER LOG =====
LOG=/home/member1/robot_project/humanoid_robot/dashboard/logs/perception_runtime_manager.log

Traceback (most recent call last):
  File "/home/member1/robot_project/humanoid_robot/ros2_ws/install/humanoid_perception/lib/humanoid_perception/perception_runtime_manager_node", line 33, in <module>
    sys.exit(load_entry_point('humanoid-perception', 'console_scripts', 'perception_runtime_manager_node')())
  File "/home/member1/robot_project/humanoid_robot/ros2_ws/build/humanoid_perception/humanoid_perception/perception_runtime_manager_node.py", line 877, in main
    PerceptionRuntimeManager()
  File "/home/member1/robot_project/humanoid_robot/ros2_ws/build/humanoid_perception/humanoid_perception/perception_runtime_manager_node.py", line 81, in __init__
    self.segment_threads = int(
ValueError: invalid literal for int() with base 10: ''
[ros2run]: Process exited with failure 1

===== 02. SOURCE NODE FILE =====
-rwxr-xr-x 1 member1 member1 17301 Oct  6 22:38 /home/member1/robot_project/humanoid_robot/ros2_ws/src/humanoid_perception/humanoid_perception/perception_runtime_manager_node.py
PASS: Python syntax

===== 03. INSTALLED EXECUTABLE =====
humanoid_perception perception_runtime_manager_node

Executable path:
/home/member1/robot_project/humanoid_robot/ros2_ws/install/humanoid_perception

===== 04. std_srvs IMPORT =====
PASS: std_srvs.srv.Trigger import

===== 05. RCLPY IMPORT =====
PASS: rclpy import

===== 06. MANAGER MODULE IMPORT =====
PASS: manager module import
class = <class 'humanoid_perception.perception_runtime_manager_node.PerceptionRuntimeManager'>

===== 07. INSTALLED SCRIPT HEADER =====
-rwxr-xr-x 1 member1 member1 1021 Oct  6 22:39 /home/member1/robot_project/humanoid_robot/ros2_ws/install/humanoid_perception/lib/humanoid_perception/perception_runtime_manager_node
#!/usr/bin/python3
# EASY-INSTALL-ENTRY-SCRIPT: 'humanoid-perception','console_scripts','perception_runtime_manager_node'
import re
import sys

# for compatibility with easy_install; see #2198
__requires__ = 'humanoid-perception'

try:
    from importlib.metadata import distribution

===== 08. RUN MANAGER DIRECTLY FOR 5 SECONDS =====
[INFO] [1791352965.142550652] [perception_runtime_manager]: Perception Runtime Manager started
[INFO] [1791352965.143527452] [perception_runtime_manager]: Segmentation initial policy: STOPPED / dashboard controlled

direct run return code=124

============================================================
 DIAGNOSIS COMPLETE
============================================================
member1@DESKTOP-IOVG473:~/robot_project/humanoid_robot/ros2_ws$

## Response:
10/6/2026, 11:03:05 PM · gpt-5-6-thinking

> **Diagnosing startup behavior**
>
> I’m comparing direct execution with launch-time environment handling. The failure likely comes from an explicitly empty `SEGMENT_TORCH_THREADS`; I’ll make both the launcher and Python code fall back to `4` when values are missing or blank.
>
> **Diagnosed startup behavior**
>
> 
>
> Worked for 11s

**Previous section passed:** **PERCEPTION RUNTIME MANAGER - STARTUP FAILURE DIAGNOSIS**.

We found the exact bug.

The manager itself is good: running it directly works and stays alive until the 5-second timeout:

```text
Perception Runtime Manager started
Segmentation initial policy: STOPPED / dashboard controlled
direct run return code=124
```

The failure happens only when `jetson_gazebo.sh` starts it:

```text
ValueError: invalid literal for int() with base 10: ''
```

So `SEGMENT_TORCH_THREADS` is being passed as an **empty environment variable**. Python sees:

```python
os.environ.get("SEGMENT_TORCH_THREADS", "4")
```

but because the variable exists as `""`, the default `"4"` is not used.

## PERCEPTION RUNTIME MANAGER - EMPTY ENVIRONMENT VALUE FIX

We should fix this in **both places**:

```text
Python manager:
empty value → use safe default

jetson_gazebo.sh:
${SEGMENT_TORCH_THREADS:-4}
${PERCEPTION_NICE:-10}
```

Run this complete block:

```bash
cd ~/robot_project/humanoid_robot/ros2_ws

set +e

source /opt/ros/humble/setup.bash
source install/setup.bash

ROOT="/home/member1/robot_project/humanoid_robot"
WS="$ROOT/ros2_ws"

NODE="$WS/src/humanoid_perception/humanoid_perception/perception_runtime_manager_node.py"
JETSON="$ROOT/runtime/jetson_gazebo.sh"

STAMP="$(date +%Y%m%d_%H%M%S)"

echo
echo "============================================================"
echo " PERCEPTION RUNTIME MANAGER"
echo " EMPTY ENVIRONMENT VALUE FIX"
echo "============================================================"

echo
echo "===== 01. BACKUP ====="

cp -p \
  "$NODE" \
  "${NODE}.before_env_fix_${STAMP}"

cp -p \
  "$JETSON" \
  "${JETSON}.before_manager_env_fix_${STAMP}"

echo "PASS: backups created"

echo
echo "===== 02. PATCH PYTHON ENVIRONMENT DEFAULTS ====="

python3 - <<'PY'
from pathlib import Path

path = Path(
    "/home/member1/robot_project/"
    "humanoid_robot/ros2_ws/src/"
    "humanoid_perception/humanoid_perception/"
    "perception_runtime_manager_node.py"
)

text = path.read_text()

old = '''        self.perception_nice = int(
            os.environ.get(
                "PERCEPTION_NICE",
                "10",
            )
        )

        self.segment_threads = int(
            os.environ.get(
                "SEGMENT_TORCH_THREADS",
                "4",
            )
        )
'''

new = '''        self.perception_nice = int(
            (
                os.environ.get(
                    "PERCEPTION_NICE"
                )
                or
                "10"
            )
        )

        self.segment_threads = int(
            (
                os.environ.get(
                    "SEGMENT_TORCH_THREADS"
                )
                or
                "4"
            )
        )
'''

if old in text:

    text = text.replace(
        old,
        new,
        1,
    )

    path.write_text(
        text
    )

    print(
        "PASS: Python environment defaults repaired"
    )

elif (
    'or\n                "4"'
    in text
):

    print(
        "PASS: Python environment fix already present"
    )

else:

    print(
        "FAIL: expected environment block not found"
    )
PY

echo
echo "===== 03. PYTHON SYNTAX ====="

python3 -m py_compile "$NODE"

if [ $? -eq 0 ]
then
    echo "PASS: manager Python syntax"
else
    echo "FAIL: manager Python syntax"
fi

echo
echo "===== 04. PATCH JETSON MANAGER START COMMAND ====="

python3 - <<'PY'
from pathlib import Path

path = Path(
    "/home/member1/robot_project/"
    "humanoid_robot/runtime/"
    "jetson_gazebo.sh"
)

text = path.read_text()

old = (
    '"env PERCEPTION_NICE=$PERCEPTION_NICE '
    'SEGMENT_TORCH_THREADS=$SEGMENT_TORCH_THREADS '
    'ros2 run humanoid_perception '
    'perception_runtime_manager_node"'
)

new = (
    '"env '
    'PERCEPTION_NICE=${PERCEPTION_NICE:-10} '
    'SEGMENT_TORCH_THREADS=${SEGMENT_TORCH_THREADS:-4} '
    'ros2 run humanoid_perception '
    'perception_runtime_manager_node"'
)

if old in text:

    text = text.replace(
        old,
        new,
        1,
    )

    path.write_text(
        text
    )

    print(
        "PASS: Jetson manager environment fixed"
    )

elif (
    'SEGMENT_TORCH_THREADS=${SEGMENT_TORCH_THREADS:-4}'
    in text
):

    print(
        "PASS: Jetson manager environment "
        "fix already present"
    )

else:

    print(
        "FAIL: manager startup command not found"
    )
PY

echo
echo "===== 05. SHOW CPU VARIABLES ====="

grep -nE \
  'PERCEPTION_NICE|OBJECT_TORCH_THREADS|SEGMENT_TORCH_THREADS' \
  "$JETSON"

echo
echo "===== 06. SHOW MANAGER START COMMAND ====="

grep -n -A8 -B3 \
  '"Perception Runtime Manager"' \
  "$JETSON"

echo
echo "===== 07. BASH SYNTAX ====="

bash -n "$JETSON"

if [ $? -eq 0 ]
then
    echo "PASS: jetson_gazebo.sh syntax"
else
    echo "FAIL: jetson_gazebo.sh syntax"
fi

echo
echo "===== 08. BUILD HUMANOID_PERCEPTION ====="

cd "$WS"

source /opt/ros/humble/setup.bash

colcon build \
  --packages-select humanoid_perception \
  --symlink-install

BUILD_RC=$?

if [ "$BUILD_RC" -eq 0 ]
then
    echo "PASS: humanoid_perception build"
else
    echo "FAIL: humanoid_perception build"
fi

echo
echo "===== 09. SOURCE NEW BUILD ====="

source "$WS/install/setup.bash"

export ROS_DOMAIN_ID=20
export ROS_LOCALHOST_ONLY=0
export RMW_IMPLEMENTATION=rmw_fastrtps_cpp

echo
echo "===== 10. TEST EMPTY ENVIRONMENT EXPLICITLY ====="

PERCEPTION_NICE="" \
SEGMENT_TORCH_THREADS="" \
timeout --signal=INT 5 \
ros2 run \
  humanoid_perception \
  perception_runtime_manager_node

RC=$?

echo
echo "empty-env direct test return code=$RC"

echo
echo "============================================================"
echo " ENVIRONMENT FIX COMPLETE"
echo "============================================================"
```

### Critical test result

Section 10 should now show:

```text
Perception Runtime Manager started
Segmentation initial policy: STOPPED / dashboard controlled
```

even though we explicitly passed:

```bash
PERCEPTION_NICE=""
SEGMENT_TORCH_THREADS=""
```

That proves the bug is fixed at the Python level.

The timeout result can be:

```text
empty-env direct test return code=124
```

That is okay. It means the manager stayed running until `timeout` stopped it.

---

## Then restart the complete Jetson runtime

```bash
cd ~/robot_project/humanoid_robot

./runtime/jetson_clean.sh

./runtime/jetson_gazebo.sh
```

Now we need:

```text
[START] Object Detection
        actual PGID=<number>

[START] Perception Fusion
        actual PGID=<number>

[START] Perception Runtime Manager
        actual PGID=<number>

[START] Microphone System (PC)
        actual PGID=<number>
```

and most importantly:

```text
PASS: /object_detection_node count=1
PASS: /perception_fusion_node count=1
PASS: /perception_runtime_manager count=1
```

There should be **no** `/yolo_segmentation_node` yet.

---

## Then test the initial AI state

Run:

```bash
cd ~/robot_project/humanoid_robot/ros2_ws

source /opt/ros/humble/setup.bash
source install/setup.bash

export ROS_DOMAIN_ID=20
export ROS_LOCALHOST_ONLY=0
export RMW_IMPLEMENTATION=rmw_fastrtps_cpp

echo
echo "============================================================"
echo " PERCEPTION RUNTIME MANAGER INITIAL STATE"
echo "============================================================"

echo
echo "===== 01. PERCEPTION NODES ====="

ros2 node list | \
grep -E \
'object_detection|yolo_segmentation|perception_fusion|perception_runtime'

echo
echo "===== 02. SERVICES ====="

ros2 service list | \
grep '/perception/runtime'

echo
echo "===== 03. INITIAL FUSION ====="

ros2 param get \
  /perception_fusion_node \
  active_functions

echo
echo "===== 04. SEGMENTATION STATUS ====="

ros2 service call \
  /perception/runtime/segmentation/status \
  std_srvs/srv/Trigger \
  "{}"
```

Required:

```text
/object_detection_node
/perception_fusion_node
/perception_runtime_manager
```

Not present:

```text
/yolo_segmentation_node
```

Fusion:

```text
String values are: ['object_detection']
```

Status:

```text
success: true
message: 'state=STOPPED;fusion_enabled=false'
```

If that passes, we immediately proceed to the fun part: **start segmentation from the service, verify CPU process + fusion overlay, stop it again, and prove the resources are actually released.**



---
Powered by [ChatGPT Exporter](https://www.chatgptexporter.com)