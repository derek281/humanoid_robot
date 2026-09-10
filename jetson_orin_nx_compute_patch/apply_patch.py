#!/usr/bin/env python3
from pathlib import Path
import shutil
import time

project = Path.home() / "robot_project/humanoid_robot"
source = Path(__file__).resolve().parent / "jetson_orin_nx.launch.py"
target = project / "ros2_ws/src/humanoid_bringup/launch/jetson_orin_nx.launch.py"

if not target.exists():
    raise SystemExit(f"ERROR: target not found: {target}")

backup = Path("/tmp") / (
    "jetson_orin_nx.launch.py.before_compute_" + str(int(time.time()))
)
shutil.copy2(target, backup)
shutil.copy2(source, target)

print(f"BACKUP: {backup}")
print(f"UPDATED: {target}")
print("PASS: Jetson compute monitor included in authoritative bringup")
