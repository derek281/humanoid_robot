# robocopy
``` powersell
$src="G:\Other computers\My PC\01.complete\00.MyProject\robot_project\02_OFFLINE_PACKAGE_LIBRARY\01_APT_DEB\UBUNTU2204_AMD64_ROS2_HUMBLE\Debs"
$dst="D:\01.complete\00.MyProject\robot_project\02_OFFLINE_PACKAGE_LIBRARY\01_APT_DEB\UBUNTU2204_AMD64_ROS2_HUMBLE\Debs"
robocopy "$src" "$dst" /E /XC /XO /R:1 /W:1 /MT:8 /COPY:DAT /DCOPY:DAT /TEE
```
$dst="G:\Other computers\My PC\01.complete\00.MyProject\robot_project\02_OFFLINE_PACKAGE_LIBRARY\01_APT_DEB\UBUNTU2204_AMD64_ROS2_HUMBLE\Debs"
$src="D:\01.complete\00.MyProject\robot_project\02_OFFLINE_PACKAGE_LIBRARY\01_APT_DEB\UBUNTU2204_AMD64_ROS2_HUMBLE\Debs"
robocopy "$src" "$dst" /E /XC /XO /R:1 /W:1 /MT:8 /COPY:DAT /DCOPY:DAT /TEE

$src="G:\Other computers\My PC\01.complete\00.MyProject\robot_project\02_OFFLINE_PACKAGE_LIBRARY\02_PYTHON_WHEELS"
$dst="D:\01.complete\00.MyProject\robot_project\02_OFFLINE_PACKAGE_LIBRARY\02_PYTHON_WHEELS"
robocopy "$src" "$dst" /MIR /TEE

$src="G:\Other computers\My PC\01.complete\00.MyProject\robot_project\02_OFFLINE_PACKAGE_LIBRARY\01_APT_DEB\UBUNTU2204_AMD64_ROS2_HUMBLE\Debs"
$dst="D:\01.complete\00.MyProject\robot_project\02_OFFLINE_PACKAGE_LIBRARY\01_APT_DEB\UBUNTU2204_AMD64_ROS2_HUMBLE\Debs"
robocopy "$src" "$dst" /MIR /TEE

# install Python wheel on offline mode

``` bash
WHEEL_REPO="/mnt/d/01.complete/00.MyProject/robot_project/02_OFFLINE_PACKAGE_LIBRARY/02_PYTHON_WHEELS/UBUNTU2204_AMD64_ROS2_HUMBLE/PY310/wheel"


find "$WHEEL_REPO" -maxdepth 1 -type f -name '*.whl' -printf '%f\n' | sort


python3.10 -m pip install \
  --no-index \
  --find-links="$WHEEL_REPO" \
  --upgrade \
  pip setuptools wheel mujoco
```

# install deb packages on offline mode

```bash
REPO="/mnt/d/01.complete/00.MyProject/robot_project/02_OFFLINE_PACKAGE_LIBRARY/01_APT_DEB/UBUNTU2204_AMD64_ROS2_HUMBLE/Debs"


command -v dpkg-scanpackages
dpkg-scanpackages --multiversion . /dev/null > Packages

awk '
  /^Filename: / {
    path = substr($0, 11)

    if (substr(path, 1, 1) == "/") {
      print "Filename: " path
      next
    }

    while (substr(path, 1, 2) == "./") {
      path = substr(path, 3)
    }

    print "Filename: ./" path
    next
  }

  { print }
' Packages.raw > Packages

rm -f Packages.raw

gzip -9c Packages > Packages.gz

echo "deb [trusted=yes] file:$REPO ./" | sudo tee /etc/apt/sources.list.d/robot-offline.list

APT_LOCAL=(-o Dir::Etc::sourcelist=/etc/apt/sources.list.d/robot-offline.list -o Dir::Etc::sourceparts=- -o APT::Get::List-Cleanup=0)

REPO="/mnt/d/01.complete/00.MyProject/robot_project/02_OFFLINE_PACKAGE_LIBRARY/01_APT_DEB/UBUNTU2204_AMD64_ROS2_HUMBLE/debs"

LOCAL_LIST="/etc/apt/sources.list.d/robot-offline.list"

echo "deb [trusted=yes] file:$REPO ./" |
sudo tee "$LOCAL_LIST"

APT_LOCAL=(
  -o "Dir::Etc::sourcelist=$LOCAL_LIST"
  -o "Dir::Etc::sourceparts=-"
  -o "Acquire::Languages=none"
)

sudo apt-get "${APT_LOCAL[@]}" update

sudo apt-get "${APT_LOCAL[@]}" install -y \
  ros-humble-mujoco-ros2-control \
  ros-humble-mujoco-ros2-control-demos

  cd "$REPO" || exit 1

rm -f Packages Packages.gz

dpkg-scanpackages . /dev/null > Packages
gzip -9c Packages > Packages.gz
```

```bash
 start aggregator
cd ~/robot_project/humanoid_robot/ros2_ws

source /opt/ros/humble/setup.bash
source install/setup.bash

ros2 run \
  humanoid_state_processing \
  humanoid_state_aggregator \
  --ros-args \
  -r __node:=humanoid_state_aggregator \
  -p use_sim_time:=true \
  -r /humanoid/state/synchronized:=/humanoid/state/synchronized/mujoco
```

## Runtime start

### Step 0 — Stop the incomplete runtime

``` bash
cd ~/robot_project/humanoid_robot/ros2_ws

source /opt/ros/humble/setup.bash
source install/setup.bash

pkill -INT -f '[j]oint_limit_checker_node' 2>/dev/null || true
pkill -INT -f '[a]simov_complete_layer03_pipeline.launch.py' 2>/dev/null || true
pkill -INT -f '[a]simov_mujoco_state_sensors.launch.py' 2>/dev/null || true

sleep 3

ros2 node list
```

### Terminal 1 — Start the MuJoCo control runtime

``` bash
cd ~/robot_project/humanoid_robot/ros2_ws
source ~/robot_project/humanoid_robot/.venv_mujoco/bin/activate

source /opt/ros/humble/setup.bash
source install/setup.bash

ros2 launch \
  humanoid_mujoco \
  asimov_mujoco_state_sensors.launch.py
```

```bash
cd ~/robot_project/humanoid_robot/ros2_ws
source /opt/ros/humble/setup.bash
source install/setup.bash

# Find executable
ros2 pkg executables humanoid_state_processing

# Check whether already running
ros2 node list | grep -i aggregator

# Run
ros2 run humanoid_state_processing \
  humanoid_state_aggregator \
  --ros-args \
  --params-file "$(ros2 pkg prefix humanoid_state_processing)/share/humanoid_state_processing/config/state_aggregator.yaml" \
  -p use_sim_time:=true
```





### Terminal 3 — Start the complete Layer 03 pipeline

``` bash
cd ~/robot_project/humanoid_robot/ros2_ws

source /opt/ros/humble/setup.bash
source install/setup.bash

ros2 launch \
  humanoid_state_estimation \
  asimov_complete_layer03_pipeline.launch.py \
  input_profile:=mujoco \
  use_sim_time:=true
```

```bash
cd ~/robot_project/humanoid_robot/ros2_ws

source /opt/ros/humble/setup.bash
source install/setup.bash

ros2 launch \
  humanoid_contact_estimation \
  contact_state_builder.launch.py \
  use_sim_time:=true
```

### Terminal 5 — Start the passive joint-limit checker

``` bash
cd ~/robot_project/humanoid_robot/ros2_ws

source ~/robot_project/humanoid_robot/.venv_mujoco/bin/activate
source /opt/ros/humble/setup.bash
source install/setup.bash

ros2 launch \
  humanoid_safety \
  joint_limit_checker_passive.launch.py \
  use_sim_time:=true
```
### Terminal 6 — Start the contact esimator node

``` bash
cd ~/robot_project/humanoid_robot/ros2_ws

source /opt/ros/humble/setup.bash
source install/setup.bash

ros2 launch \
  humanoid_contact_estimation \
  contact_state_builder.launch.py \
  config_file:="$HOME/robot_project/humanoid_robot/ros2_ws/src/humanoid_contact_estimation/config/contact_state_builder.yaml" \
  use_sim_time:=true
```

### Terminal 7 — Start the fall state detector node


``` bash
cd ~/robot_project/humanoid_robot/ros2_ws

source ~/robot_project/humanoid_robot/.venv_mujoco/bin/activate
source /opt/ros/humble/setup.bash
source install/setup.bash

ros2 launch \
  humanoid_fall_detection \
  fall_state_detector.launch.py \
  use_sim_time:=true
```

### Terminal 8 — Start effort limit checker passive

```bash
cd ~/robot_project/humanoid_robot/ros2_ws

source /opt/ros/humble/setup.bash
source install/setup.bash

ros2 launch \
  humanoid_safety \
  effort_limit_checker_passive.launch.py \
  use_sim_time:=true
```
git commit -m \
  "Layer 04-03.06: add deterministic effort limit fault validation"