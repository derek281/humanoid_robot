Yes. To open your **Dashboard 02** after rebooting/reopening WSL2, start it in this order:

```text
1. ROS 2 virtual/dashboard bridge
2. FastAPI backend
3. Vite frontend
4. Open http://localhost:4173
```

MuJoCo is **not required** to open or use Dashboard 02.

## Terminal 2 — Start the ROS 2 Dashboard bridge

```bash
cd /home/member1/robot_project/humanoid_robot/ros2_ws

set +e

source /opt/ros/humble/setup.bash
source /home/member1/robot_project/humanoid_robot/ros2_ws/install/setup.bash


echo "============================================================"
echo "DASHBOARD ROS STARTUP"
echo "============================================================"


# Find the current Layer 02-70 cumulative launch.
find \
  /home/member1/robot_project/humanoid_robot/ros2_ws/src/humanoid_dashboard_bridge/launch \
  -maxdepth 1 \
  -type f \
  -name 'layer02_70*.launch.py' \
  -printf '%f\n'
```

If this shows your `02-70` launch file, start that file with:

```bash
ros2 launch \
  humanoid_dashboard_bridge \
  <THE_LAYER02_70_LAUNCH_FILE_SHOWN_ABOVE>
```

For example, if the result is:

```text
layer02_70_distributed_health.launch.py
```

then run:

```bash
ros2 launch \
  humanoid_dashboard_bridge \
  layer02_70_distributed_health.launch.py
```

Keep **Terminal 2 running**.

You can verify the major topics in another terminal:

```bash
source /opt/ros/humble/setup.bash
source /home/member1/robot_project/humanoid_robot/ros2_ws/install/setup.bash

ros2 topic list | grep dashboard_bridge
```

You should see topics for RealSense, LiDAR, IMU, microphone, speaker, BMS, NanoPC, Jetson and distributed health.

---

## Terminal 3 — Start FastAPI backend

Open another WSL terminal:

```bash
cd /home/member1/robot_project/humanoid_robot/dashboard/backend

set +e

source /opt/ros/humble/setup.bash
source /home/member1/robot_project/humanoid_robot/ros2_ws/install/setup.bash


echo "============================================================"
echo "DASHBOARD BACKEND STARTUP"
echo "============================================================"


python3 -m uvicorn \
  app.main:app \
  --host 0.0.0.0 \
  --port 8000
```

Keep **Terminal 3 running**.

Then check it from another terminal:

```bash
curl -s \
  http://127.0.0.1:8000/api/connection/status \
  | python3 -m json.tool
```

The backend should return JSON.

You can also check distributed health:

```bash
curl -s \
  http://127.0.0.1:8000/api/distributed/health/status \
  | python3 -m json.tool
```

Expected eventually:

```text
NanoPC       online
Jetson       online
Distributed  READY
```

---

## Terminal 5 — Start the frontend

```bash
cd /home/member1/robot_project/humanoid_robot/dashboard/frontend

set +e

export PATH="$HOME/.local/opt/node/bin:$PATH"


echo "============================================================"
echo "DASHBOARD FRONTEND STARTUP"
echo "============================================================"


npm run dev \
  -- \
  --host 0.0.0.0 \
  --port 4173 \
  --strictPort
```

Keep **Terminal 5 running**.

Expected:

```text
VITE ... ready

Local:   http://localhost:4173/
Network: http://172.19.x.x:4173/
```

Your WSL IP can change after restarting WSL, so for the browser on the same Windows Development PC, use:

```text
http://localhost:4173
```

rather than relying on the WSL IP.

## Open Dashboard in Windows

Open Chrome/Edge and enter:

```text
http://localhost:4173
```

Your normal startup arrangement is therefore:

```text
Terminal 2
ROS 2 dashboard bridge
        │
        ▼
Terminal 3
FastAPI :8000
        │
        ▼
Terminal 5
Vite :4173
        │
        ▼
Windows Browser
http://localhost:4173
```

You do **not** need to run:

```text
npm run build
colcon build
pytest
MuJoCo
```

every time you open the dashboard. Those are development/validation operations, not normal startup.

If you have changed ROS source code since the last build, then rebuild first with:

```bash
cd /home/member1/robot_project/humanoid_robot/ros2_ws

source /opt/ros/humble/setup.bash

colcon build \
  --symlink-install \
  --packages-select humanoid_dashboard_bridge

source install/setup.bash
```

Otherwise, simply start the three processes above.
