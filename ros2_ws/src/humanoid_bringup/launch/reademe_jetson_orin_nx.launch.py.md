## Jetson bringup code — explanation

This file is a **ROS 2 launch file for the Jetson Orin NX**. Its job is to start the physical Jetson-owned hardware and perception nodes together from one command.

Conceptually:

```text
jetson_orin_nx.launch.py
        │
        ├── RealSense D435i
        ├── SLAMTEC LPX-T1M4
        ├── ReSpeaker XVF3800
        ├── Physical speaker
        └── YOLO object detection
```

It does **not** start NanoPC control/safety nodes and it does **not** launch fake/virtual fixtures.

The code starts with imports such as:

```python
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch_ros.actions import Node
```

These are ROS 2 launch-system classes. `LaunchDescription` is the final list of things ROS should start, `DeclareLaunchArgument` creates command-line options, and `Node` launches an individual ROS executable.

The helper:

```python
def include_launch(
    package_name: str,
    launch_filename: str,
):
```

is there so this top-level launch file can include launch files from other ROS packages.

For example:

```python
include_launch(
    "humanoid_realsense",
    "layer02_03_realsense.launch.py",
)
```

means:

```text
Find humanoid_realsense
        ↓
find its share directory
        ↓
find launch/layer02_03_realsense.launch.py
        ↓
include that launch file
```

This part:

```python
package_share = get_package_share_directory(
    package_name
)
```

asks ROS 2 where the installed package lives.

Then:

```python
launch_path = os.path.join(
    package_share,
    "launch",
    launch_filename,
)
```

constructs the actual path to the launch file.

Then:

```python
IncludeLaunchDescription(
    PythonLaunchDescriptionSource(
        launch_path
    )
)
```

tells ROS 2 to execute that other launch file as part of this one.

The main function:

```python
def generate_launch_description():
```

is the required entry point for a Python ROS 2 launch file. When you run:

```bash
ros2 launch humanoid_bringup jetson_orin_nx.launch.py
```

ROS calls this function.

The first major part creates enable/disable switches:

```python
enable_realsense = LaunchConfiguration(
    "enable_realsense"
)
```

and similarly:

```python
enable_lidar
enable_respeaker
enable_speaker
enable_object_detection
```

These allow you to start only selected hardware.

For example:

```bash
ros2 launch humanoid_bringup jetson_orin_nx.launch.py \
  enable_realsense:=false \
  enable_lidar:=true \
  enable_respeaker:=false \
  enable_speaker:=true \
  enable_object_detection:=false
```

would start only:

```text
LPX-T1M4
Speaker
```

This is very useful for physical bringup because you can test devices one at a time.

The speaker has an additional configurable parameter:

```python
speaker_alsa_device = LaunchConfiguration(
    "speaker_alsa_device"
)
```

with default:

```text
default
```

So you can later run:

```bash
ros2 launch humanoid_bringup jetson_orin_nx.launch.py \
  speaker_alsa_device:=hw:1,0
```

if your physical speaker uses a specific ALSA device.

The code then locates two speaker YAML files:

```python
speaker_config
speaker_supervisor_config
```

which resolve to something like:

```text
humanoid_speaker/
├── config/
│   ├── speaker.yaml
│   └── speaker_supervisor.yaml
```

The RealSense block:

```python
realsense_group = GroupAction(
    condition=IfCondition(
        enable_realsense
    ),
```

means the whole group only runs when:

```text
enable_realsense = true
```

Inside it:

```python
LogInfo(...)
```

prints a status message, and:

```python
include_launch(
    "humanoid_realsense",
    "layer02_03_realsense.launch.py",
)
```

starts your existing physical RealSense launch file.

So the data path becomes:

```text
D435i
   ↓
humanoid_realsense
   ↓
/camera/color/image_raw
/camera/depth/image_raw
...
```

The LiDAR block works the same way:

```python
include_launch(
    "humanoid_lidar",
    "layer02_04_lpx_t1.launch.py",
)
```

which starts the physical LPX-T1M4 stack.

Expected architecture:

```text
LPX-T1M4
   ↓
sllidar_node
   ↓
/lidar/scan
   ↓
lidar_supervisor_node
```

The ReSpeaker block is slightly different because it includes **two launch files**:

```python
microphone_physical_audio.launch.py
```

and:

```python
microphone_physical_control.launch.py
```

The first handles audio streaming, while the second handles the XVF3800 USB control interface.

Conceptually:

```text
ReSpeaker XVF3800
       │
       ├── USB audio
       │      ↓
       │ microphone_array_broadcaster
       │
       └── USB control
              ↓
         microphone_array_usb_control_probe
```

This is why the code has two `include_launch()` calls in the same `respeaker_group`.

The speaker block does not include another launch file. Instead, it launches the nodes directly:

```python
Node(
    package="humanoid_speaker",
    executable="speaker_output",
)
```

and:

```python
Node(
    package="humanoid_speaker",
    executable="speaker_supervisor",
)
```

The important part is:

```python
{
    "backend": "alsa",
    "device": speaker_alsa_device,
}
```

This explicitly forces:

```text
backend = alsa
```

so the physical Jetson bringup cannot accidentally use the virtual speaker backend.

The speaker path is therefore:

```text
/speaker/audio/playback
        ↓
speaker_output
        ↓
ALSA
        ↓
physical speaker
```

while:

```text
speaker_supervisor
```

monitors speaker health/state.

The YOLO block:

```python
include_launch(
    "humanoid_perception",
    "object_detection.launch.py",
)
```

is intended to start your object-detection launch file.

Its expected path is:

```text
humanoid_perception/
└── launch/
    └── object_detection.launch.py
```

and the intended runtime path is:

```text
RealSense
   ↓
/camera/color/image_raw
   ↓
object_detection_node
   ↓
├── /perception/objects
└── /perception/debug_image
```

One current issue from your Docker validation is that this launch file was not installed into the package share directory yet. So this part of the top-level bringup will fail until `humanoid_perception/setup.py` installs `object_detection.launch.py`.

The final section:

```python
return LaunchDescription(
    [
        ...
    ]
)
```

builds the complete launch plan.

It first declares arguments such as:

```python
DeclareLaunchArgument(
    "enable_realsense",
    default_value="true",
)
```

which gives these defaults:

```text
enable_realsense         true
enable_lidar             true
enable_respeaker         true
enable_speaker           true
enable_object_detection  true
speaker_alsa_device      default
```

Therefore, simply running:

```bash
ros2 launch humanoid_bringup jetson_orin_nx.launch.py
```

tries to start **all physical Jetson subsystems**.

The startup log block:

```python
LogInfo(
    msg=" HUMANOID ROBOT - JETSON ORIN NX"
)
```

does not start anything. It only prints a readable startup banner showing the intended physical configuration.

At the very bottom, these actions are added:

```python
realsense_group,
lidar_group,
respeaker_group,
speaker_group,
object_detection_group,
```

so ROS executes each enabled group.

The complete runtime flow is therefore:

```text
jetson_orin_nx.launch.py
        │
        ├── enable_realsense?
        │       ↓ yes
        │   D435i driver + supervisor
        │
        ├── enable_lidar?
        │       ↓ yes
        │   LPX-T1M4 driver + supervisor
        │
        ├── enable_respeaker?
        │       ↓ yes
        │   audio + USB control
        │
        ├── enable_speaker?
        │       ↓ yes
        │   speaker_output + supervisor
        │
        └── enable_object_detection?
                ↓ yes
            YOLO object detection
```

For your final robot architecture, this file is correctly positioned as a **Jetson physical-device/perception bringup**, while NanoPC T6 remains responsible for control, safety, ros2_control, motors, balance, E-stop, and related low-level authority.
