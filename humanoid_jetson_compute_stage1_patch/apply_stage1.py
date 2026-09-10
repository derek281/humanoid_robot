#!/usr/bin/env python3
"""Install Humanoid Jetson compute Stage-1 files.

Safe installer:
- no shell strict mode
- no process killing
- no build execution
- preserves backups under /tmp
"""

from pathlib import Path
import shutil
import sys
import time

project = Path(
    sys.argv[1]
    if len(sys.argv) > 1
    else "/home/member1/robot_project/humanoid_robot"
).expanduser().resolve()

ws = project / "ros2_ws"

package = ws / "src/humanoid_compute"
bridge = (
    ws
    / "src/humanoid_dashboard_bridge"
    / "humanoid_dashboard_bridge"
    / "jetson_compute_snapshot_bridge.py"
)

payload = Path(__file__).resolve().parent / "files"

if not package.exists():
    raise SystemExit(
        "ERROR: humanoid_compute package does not exist. "
        "Create it first with ros2 pkg create."
    )

stamp = str(int(time.time()))

for path in [
    package / "setup.py",
    package / "package.xml",
    package / "humanoid_compute/jetson_compute_monitor.py",
    bridge,
]:
    if path.exists():
        backup = Path(
            "/tmp/"
            + path.name
            + ".before_jetson_compute_"
            + stamp
        )
        shutil.copy2(
            path,
            backup,
        )
        print(
            "BACKUP:",
            backup,
        )

(package / "humanoid_compute").mkdir(
    parents=True,
    exist_ok=True,
)

shutil.copy2(
    payload / "jetson_compute_monitor.py",
    package
    / "humanoid_compute"
    / "jetson_compute_monitor.py",
)

shutil.copy2(
    payload / "setup.py",
    package / "setup.py",
)

shutil.copy2(
    payload / "package.xml",
    package / "package.xml",
)

if not bridge.parent.exists():
    raise SystemExit(
        "ERROR: dashboard bridge package not found"
    )

shutil.copy2(
    payload / "jetson_compute_snapshot_bridge.py",
    bridge,
)

print()
print("PASS: jetson_compute_monitor.py installed")
print("PASS: humanoid_compute setup.py installed")
print("PASS: humanoid_compute package.xml installed")
print("PASS: dashboard Jetson bridge switched to canonical topic")
print()
print("NEXT: build humanoid_compute + humanoid_dashboard_bridge")
