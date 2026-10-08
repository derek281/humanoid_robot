# 07 Audio Driver

**User:** Anonymous  
**Created:** 10/5/2026 0:40:31  
**Updated:** 10/5/2026 3:33:24  
**Exported:** 10/7/2026 17:32:12  
**Link:** [https://chatgpt.com/g/g-p-6a8f938a17cc8191bda026d5bf25bc4c-humanoid-robot/c/6ac3546e-9024-83e9-98bb-5099d312a6e7](https://chatgpt.com/g/g-p-6a8f938a17cc8191bda026d5bf25bc4c-humanoid-robot/c/6ac3546e-9024-83e9-98bb-5099d312a6e7)  

## Prompt:
10/5/2026, 12:40:30 AM

I will develop the Audio Driver node for  PC's Speaker, I will use it STT.

## Response:
10/5/2026, 12:40:32 AM · gpt-5-6-thinking

Yes. For **STT (Speech-to-Text)**, the Audio Driver should capture audio from the **PC microphone**, not the PC speaker.

For your Humanoid Robot project, I recommend keeping this separate from the existing Jetson/ReSpeaker XVF3800 driver:

```text
WinDevPC
  │
  │ Physical PC microphone
  ▼
WSL2 Ubuntu 22.04
  │
  ▼
PC Microphone Audio Driver
  │
  ├── /pc_microphone/audio/raw
  │       PCM audio
  │
  ├── /pc_microphone/audio/stt
  │       mono, 16 kHz, int16
  │
  └── /pc_microphone/status
          driver/device status
          ↓
      STT / ASR Node
          ↓
      /speech/transcript
```

Your existing `humanoid_microphone` is for the **Jetson + ReSpeaker XVF3800**, so I would **not replace it**. We can extend the package with a separate PC-specific node, for example:

```text
~/robot_project/humanoid_robot/ros2_ws/src/humanoid_microphone/

├── humanoid_microphone/
│   ├── microphone_array_node.py       # existing XVF3800
│   ├── microphone_supervisor_node.py
│   └── pc_microphone_node.py          # NEW
│
├── launch/
│   ├── microphone.launch.py
│   └── pc_microphone.launch.py        # NEW
│
├── config/
│   └── pc_microphone.yaml             # NEW
│
├── package.xml
└── setup.py
```

For STT, I suggest this canonical output:

```text
Device:
    PC microphone

Capture:
    native microphone format

STT stream:
    1 channel
    16000 Hz
    signed 16-bit PCM
    little endian

ROS topic:
    /pc_microphone/audio/stt

Message:
    audio_common_msgs/msg/AudioData
```

Then later:

```text
PC Microphone
      ↓
pc_microphone_node
      ↓
/pc_microphone/audio/stt
      ↓
STT node
 (Whisper / other ASR)
      ↓
/speech/transcript
      ↓
Dialogue / AI
```

One important point for your setup is **WSL2 microphone access**. Before implementing the ROS 2 node, we should first validate that Ubuntu in WSL2 can actually see and record from the Windows-connected microphone.

So I recommend beginning with:

**LAYER 02-06-PC.01 - WinDevPC Microphone WSL2 Audio Access and Offline Dependency Setup**

using your existing workspace:

```text
~/robot_project/humanoid_robot/ros2_ws
```

and offline packages:

```text
~/robot_project/offline_packages
```

After that passes, we build `pc_microphone_node` and publish the 16-kHz mono STT stream.

## Prompt:
10/5/2026, 12:41:27 AM

right
I will audio driver node for PC microphone

he path is ~/robot/project/humanoid_robot.
I have already develop humanoid_microphone.
but it is only for Jetson reSpeaker XVF3800.

if I have install packages ,I will download first,.and install, My download folder is ~/robot_project/offline_packages

At this time I will develop for microphone connected pc, not resPEAKER

member1@DESKTOP-IOVG473:~/robot_project/humanoid_robot$ python3 - <<'PY'
from pathlib import Path
import os
import shutil
import subprocess

root = Path.home() / "robot/project/humanoid_robot/ros2_ws"
pkg = root / "src/humanoid_microphone"

print("===== WSL AUDIO ENVIRONMENT =====")
for key in ("WSL_DISTRO_NAME", "PULSE_SERVER", "XDG_RUNTIME_DIR"):
    print(f"{key}={os.environ.get(key, '(unset)')}")

print("\n===== MICROPHONE PACKAGE =====")
print(pkg)
if pkg.is_dir():
    files = sorted(
        p for p in pkg.rglob("*")
        if p.is_file()
        and not any(x in p.relative_to(pkg).parts
                    for x in (".git", "__pycache__", "build", "install"))
    )
    for p in files:
        print(p.relative_to(pkg))

    print("\n===== PACKAGE AND IMPLEMENTATION =====")
    selected = [
        p for p in files
        if p.name in ("package.xml", "setup.py", "setup.cfg", "CMakeLists.txt")
        or p.suffix in (".py", ".cpp", ".hpp", ".yaml", ".msg")
    ]
    for p in selected[:20]:
        print(f"\n--- {p.relative_to(pkg)} ---")
        try:
            lines = p.read_text().splitlines()
            print("\n".join(lines[:220]))
            if len(lines) > 220:
                print(f"[remaining {len(lines) - 220} lines omitted]")
        except (OSError, UnicodeError) as e:
            print(f"Cannot read: {e}")
else:
    print("FAIL: package directory does not exist.")

print("\n===== AUDIO MESSAGE DEFINITIONS =====")
src = root / "src"
if src.is_dir():
    for p in sorted(src.rglob("*.msg")):
        if any(word in p.name.lower() for word in ("audio", "microphone")):
            print(f"\n--- {p.relative_to(src)} ---")
            print(p.read_text())

print("\n===== AUDIO DEVICE TOOLS =====")
checks = [
PY  print(f"{name}: {'available' if find_spec(name) else 'missing'}")
===== WSL AUDIO ENVIRONMENT =====
WSL_DISTRO_NAME=ubuntu-22.04
PULSE_SERVER=unix:/mnt/wslg/PulseServer
XDG_RUNTIME_DIR=/run/user/1000

===== MICROPHONE PACKAGE =====
/home/member1/robot/project/humanoid_robot/ros2_ws/src/humanoid_microphone
FAIL: package directory does not exist.

===== AUDIO MESSAGE DEFINITIONS =====

===== AUDIO DEVICE TOOLS =====

$ pactl info
Timed out.

$ pactl list short sources

Connection failure: Connection refused
pa_context_connect() failed: Connection refused

Return code: 1

$ arecord -l

arecord: device_list:274: no soundcards found...

Return code: 0

$ arecord -L
null
    Discard all samples (playback) or generate zero samples (capture)

Return code: 0

===== PYTHON AUDIO DEPENDENCIES =====
rclpy: available
numpy: available
sounddevice: missing
pyaudio: available
member1@DESKTOP-IOVG473:~/robot_project/humanoid_robot$ cd ros2_ws
member1@DESKTOP-IOVG473:~/robot_project/humanoid_robot/ros2_ws$ python3 - <<'PY'
from pathlib import Path
import os
import shutil
import subprocess

root = Path.home() / "robot/project/humanoid_robot/ros2_ws"
pkg = root / "src/humanoid_microphone"

print("===== WSL AUDIO ENVIRONMENT =====")
for key in ("WSL_DISTRO_NAME", "PULSE_SERVER", "XDG_RUNTIME_DIR"):
    print(f"{key}={os.environ.get(key, '(unset)')}")

print("\n===== MICROPHONE PACKAGE =====")
print(pkg)
if pkg.is_dir():
    files = sorted(
        p for p in pkg.rglob("*")
        if p.is_file()
        and not any(x in p.relative_to(pkg).parts
                    for x in (".git", "__pycache__", "build", "install"))
    )
    for p in files:
        print(p.relative_to(pkg))

    print("\n===== PACKAGE AND IMPLEMENTATION =====")
    selected = [
        p for p in files
        if p.name in ("package.xml", "setup.py", "setup.cfg", "CMakeLists.txt")
        or p.suffix in (".py", ".cpp", ".hpp", ".yaml", ".msg")
    ]
    for p in selected[:20]:
        print(f"\n--- {p.relative_to(pkg)} ---")
        try:
            lines = p.read_text().splitlines()
            print("\n".join(lines[:220]))
            if len(lines) > 220:
                print(f"[remaining {len(lines) - 220} lines omitted]")
        except (OSError, UnicodeError) as e:
            print(f"Cannot read: {e}")
else:
    print("FAIL: package directory does not exist.")

print("\n===== AUDIO MESSAGE DEFINITIONS =====")
src = root / "src"
if src.is_dir():
    for p in sorted(src.rglob("*.msg")):
        if any(word in p.name.lower() for word in ("audio", "microphone")):
            print(f"\n--- {p.relative_to(src)} ---")
            print(p.read_text())

print("\n===== AUDIO DEVICE TOOLS =====")
checks = [
PY  print(f"{name}: {'available' if find_spec(name) else 'missing'}")
===== WSL AUDIO ENVIRONMENT =====
WSL_DISTRO_NAME=ubuntu-22.04
PULSE_SERVER=unix:/mnt/wslg/PulseServer
XDG_RUNTIME_DIR=/run/user/1000

===== MICROPHONE PACKAGE =====
/home/member1/robot/project/humanoid_robot/ros2_ws/src/humanoid_microphone
FAIL: package directory does not exist.

===== AUDIO MESSAGE DEFINITIONS =====

===== AUDIO DEVICE TOOLS =====

$ pactl info

Connection failure: Connection refused
pa_context_connect() failed: Connection refused

Return code: 1

$ pactl list short sources

Connection failure: Connection refused
pa_context_connect() failed: Connection refused

Return code: 1

$ arecord -l

arecord: device_list:274: no soundcards found...

Return code: 0

$ arecord -L
null
    Discard all samples (playback) or generate zero samples (capture)

Return code: 0

===== PYTHON AUDIO DEPENDENCIES =====
rclpy: available
numpy: available
sounddevice: missing
pyaudio: available
member1@DESKTOP-IOVG473:~/robot_project/humanoid_robot/ros2_ws$

## Response:
10/5/2026, 12:41:34 AM · gpt-5-6-thinking

Your test already found the first two blockers: the script is checking the **wrong workspace path**, and WSL currently cannot reach the Windows audio server. We should fix those before adding any ROS 2 microphone code.

> **Checking audio setup**
>
> I’m treating this as a path and connectivity issue, not a Python-package problem. I’ll use the confirmed path `~/robot_project/humanoid_robot`, inspect WSLg’s audio socket, and avoid installing anything until the service responds.
>
> **Searched 1 website**
>
> 
>
> Worked for 26s

Your target is now clear:

**PC-connected microphone → WSL2 → ROS 2 Audio Driver → STT**

This is separate from the existing **Jetson + ReSpeaker XVF3800** path.

Also, your actual workspace shown by the shell is:

```text
/home/member1/robot_project/humanoid_robot
```

not:

```text
/home/member1/robot/project/humanoid_robot
```

That path typo is why your previous script reported that `humanoid_microphone` did not exist.

Your audio result shows a second, separate problem: WSLg is configured with `PULSE_SERVER=unix:/mnt/wslg/PulseServer`, but `pactl` gets **Connection refused**. WSLg normally exposes the Windows microphone as a PulseAudio source called `RDPSource`; ordinary WSL2 does not need to show a physical ALSA sound card through `arecord -l`. ([GitHub](https://github.com/microsoft/WSL/discussions/9624?utm_source=chatgpt.com))

There are also current WSLg reports in 2026 of PulseAudio becoming unavailable or unresponsive, so we should qualify the WSLg audio transport itself before touching your ROS node. ([GitHub](https://github.com/microsoft/wslg/issues/1482?utm_source=chatgpt.com))

## LAYER 02-06-PC.01 - PC MICROPHONE / WSLg AUDIO ACCESS VALIDATION

Do **not install anything yet**. You already have `PyAudio`, `numpy`, `rclpy`, `pactl`, and `arecord`. First run this corrected diagnostic from your real project directory:

```bash
cd ~/robot_project/humanoid_robot

echo
echo "============================================================"
echo " LAYER 02-06-PC.01 - PC MICROPHONE / WSLg AUDIO ACCESS"
echo "============================================================"
echo

echo "===== 01. WORKSPACE ====="
pwd

echo
echo "===== 02. FIND EXISTING HUMANOID_MICROPHONE ====="
find ~/robot_project/humanoid_robot \
  -maxdepth 5 \
  -type d \
  -name humanoid_microphone \
  -print 2>/dev/null

echo
echo "===== 03. ROS2_WS SOURCE PACKAGES ====="
if [ -d ~/robot_project/humanoid_robot/ros2_ws/src ]; then
    find ~/robot_project/humanoid_robot/ros2_ws/src \
      -maxdepth 1 \
      -mindepth 1 \
      -type d \
      -printf '%f\n' \
      | sort
else
    echo "FAIL: ros2_ws/src not found"
fi

echo
echo "===== 04. WSLg ENVIRONMENT ====="
printf 'WSL_DISTRO_NAME=%s\n' "${WSL_DISTRO_NAME:-UNSET}"
printf 'PULSE_SERVER=%s\n' "${PULSE_SERVER:-UNSET}"
printf 'XDG_RUNTIME_DIR=%s\n' "${XDG_RUNTIME_DIR:-UNSET}"
printf 'DISPLAY=%s\n' "${DISPLAY:-UNSET}"
printf 'WAYLAND_DISPLAY=%s\n' "${WAYLAND_DISPLAY:-UNSET}"

echo
echo "===== 05. WSLg DIRECTORY ====="
ls -ld /mnt/wslg 2>&1
ls -l /mnt/wslg/PulseServer 2>&1

echo
echo "===== 06. WSLg VERSION ====="
if [ -f /mnt/wslg/versions.txt ]; then
    cat /mnt/wslg/versions.txt
else
    echo "versions.txt not found"
fi

echo
echo "===== 07. WSLg PULSEAUDIO LOG - LAST 80 LINES ====="
if [ -f /mnt/wslg/pulseaudio.log ]; then
    tail -n 80 /mnt/wslg/pulseaudio.log
else
    echo "/mnt/wslg/pulseaudio.log not found"
fi

echo
echo "===== 08. PULSE SERVER CONNECTION ====="
timeout 5 pactl info 2>&1
echo "pactl_info_rc=$?"

echo
echo "===== 09. PULSE SOURCES ====="
timeout 5 pactl list short sources 2>&1
echo "pactl_sources_rc=$?"

echo
echo "===== 10. PULSE SINKS ====="
timeout 5 pactl list short sinks 2>&1
echo "pactl_sinks_rc=$?"

echo
echo "===== 11. AUDIO PACKAGES ====="
dpkg -l 2>/dev/null | grep -E \
  'pulseaudio-utils|libpulse|alsa-utils|libasound2|libasound2-plugins|portaudio|pyaudio' \
  || true

echo
echo "===== 12. PYTHON DEPENDENCIES ====="
python3 - <<'PY'
import importlib.util

for name in ("rclpy", "numpy", "pyaudio", "sounddevice"):
    print(f"{name:12s}:",
          "INSTALLED" if importlib.util.find_spec(name) else "MISSING")
PY

echo
echo "===== 13. PyAudio HOST API / DEVICE ENUMERATION ====="
python3 - <<'PY'
import pyaudio

p = pyaudio.PyAudio()

print("PyAudio version:", pyaudio.__version__)
print("Host API count:", p.get_host_api_count())
print("Device count:", p.get_device_count())

print()
print("HOST APIs")
for i in range(p.get_host_api_count()):
    try:
        print(i, p.get_host_api_info_by_index(i))
    except Exception as e:
        print(i, "ERROR:", e)

print()
print("DEVICES")
for i in range(p.get_device_count()):
    try:
        d = p.get_device_info_by_index(i)
        print(
            f"[{i}] "
            f"name={d.get('name')} | "
            f"inputs={d.get('maxInputChannels')} | "
            f"outputs={d.get('maxOutputChannels')} | "
            f"default_rate={d.get('defaultSampleRate')}"
        )
    except Exception as e:
        print(i, "ERROR:", e)

try:
    print()
    print("DEFAULT INPUT")
    print(p.get_default_input_device_info())
except Exception as e:
    print("NO DEFAULT INPUT:", e)

p.terminate()
PY

echo
echo "============================================================"
echo " LAYER 02-06-PC.01 DIAGNOSTIC COMPLETE"
echo "============================================================"
```

### What we want to see

The important PASS state is approximately:

```text
PULSE_SERVER=unix:/mnt/wslg/PulseServer

pactl info
    Server Name: pulseaudio
    Default Source: RDPSource
    Default Sink: RDPSink

pactl list short sources
    ...
    RDPSource
```

WSLg itself launches an RDP-backed PulseAudio source named `RDPSource` and sink named `RDPSink`. ([GitHub](https://github.com/microsoft/wslg/blob/main/WSLGd/main.cpp?utm_source=chatgpt.com))

Do **not** worry if this remains:

```text
arecord -l
no soundcards found
```

That by itself does not mean the PC microphone cannot be used. WSLg routes Windows audio through PulseAudio/RDP instead of presenting the Windows microphone as a native Linux hardware card. ([GitHub](https://github.com/microsoft/WSL/discussions/9624?utm_source=chatgpt.com))

### Current status

Based on what you already posted:

```text
ROS 2                 PASS
numpy                  PASS
PyAudio                PASS
sounddevice            NOT INSTALLED
PULSE_SERVER           configured
WSLg Pulse connection  FAIL
PC microphone access   NOT YET QUALIFIED
```

So **we do not need `sounddevice` now**. I recommend using your already-installed **PyAudio** for the PC microphone node unless testing gives us a reason to change it.

And we will respect your offline-package rule:

```text
Need package
    ↓
download package/dependencies first
    ↓
~/robot_project/offline_packages
    ↓
verify files
    ↓
install offline
```

No `apt install` or `pip install` should be done until the required package files are downloaded there first.

Once **02-06-PC.01** passes, the implementation will be:

```text
Windows PC microphone
        │
        ▼
WSLg / RDPSource
        │
        ▼
PyAudio
        │
        ▼
pc_microphone_driver_node
        │
        ├── raw/native capture
        │
        ├── 16 kHz
        ├── mono
        └── signed PCM16
                │
                ▼
       /pc_microphone/audio/stt
                │
                ▼
             STT node
```

We will keep the existing ReSpeaker implementation intact and add the PC microphone as a **separate driver/node**, not convert the XVF3800 driver into a PC driver.

---

**Sources:**

- [Question: Is it possible to run pyaudio on Ubuntu 22.04 under WSL2 with Windows 11? · microsoft WSL · Discussion #9624 · GitHub](https://github.com/microsoft/WSL/discussions/9624?utm_source=chatgpt.com)

## Prompt:
10/5/2026, 12:44:51 AM

[Attachment: Pasted text(20261005-074425).txt]

## Response:
10/5/2026, 12:44:53 AM · gpt-5-6-thinking

> **Troubleshooting audio**
>
> Section 02 -06-PC.01 has not passed. The failure is PulseAudio refusing WSLg’s connection, not missing packages. I’m resetting WSLg, then I’ll rerun the audio test before advancing.
>
> **Troubleshot audio**
>
> 
>
> **Searched 1 website**
>
> 
>
> Worked for 28s

Your diagnostic is clear: **LAYER 02-06-PC.01 - PC MICROPHONE / WSLg AUDIO ACCESS has NOT passed yet.**

The good news is that your actual project path is now confirmed correctly as `/home/member1/robot_project/humanoid_robot`, and the existing `humanoid_microphone` package is present at `ros2_ws/src/humanoid_microphone`. `Pasted text.txt`

The blocker is specifically the WSLg PulseAudio server. Your environment points to `unix:/mnt/wslg/PulseServer`, the socket exists, and WSLg 1.0.73.2 is installed, but every `pactl` connection is refused. `Pasted text.txt` `Pasted text.txt`

The log also shows that the WSLg RDP microphone source itself connected at least once:

```text
[rdp-source] ... RDP Source - Connected to fd 26
```

so Windows-to-WSLg microphone forwarding is being created, but the PulseAudio service/socket has become unusable. `Pasted text.txt`

This matches current WSLg audio failures reported in 2026, where `RDPSource`/`RDPSink` can stop responding even though WSLg is otherwise running. ([GitHub](https://github.com/microsoft/wslg/issues/1482?utm_source=chatgpt.com))

## Remediation for LAYER 02-06-PC.01

Do **not install any Linux packages** yet. Your required audio client packages are already present, including `pulseaudio-utils`, `libpulse`, PortAudio, and `python3-pyaudio`. `Pasted text.txt`

First close any work you have open in WSL terminals. Then, from **Windows PowerShell**, not from inside Ubuntu, run:

```powershell
wsl --shutdown
```

This intentionally stops all WSL distributions, so use it only after saving your work.

Then reopen Ubuntu 22.04 and run this single validation block:

```bash
cd ~/robot_project/humanoid_robot

echo
echo "============================================================"
echo " LAYER 02-06-PC.01 - WSLg AUDIO RESTART VALIDATION"
echo "============================================================"

echo
echo "===== 01. ENVIRONMENT ====="
printf 'PULSE_SERVER=%s\n' "${PULSE_SERVER:-UNSET}"
printf 'DISPLAY=%s\n' "${DISPLAY:-UNSET}"
printf 'WAYLAND_DISPLAY=%s\n' "${WAYLAND_DISPLAY:-UNSET}"

echo
echo "===== 02. SOCKET ====="
ls -l /mnt/wslg/PulseServer 2>&1

echo
echo "===== 03. PULSE SERVER ====="
timeout 5 pactl info 2>&1
echo "rc=$?"

echo
echo "===== 04. SOURCES ====="
timeout 5 pactl list short sources 2>&1
echo "rc=$?"

echo
echo "===== 05. SINKS ====="
timeout 5 pactl list short sinks 2>&1
echo "rc=$?"

echo
echo "===== 06. RDP SOURCE SEARCH ====="
timeout 5 pactl list short sources 2>/dev/null | grep -iE 'RDPSource|rdp|source' || true

echo
echo "===== 07. PYAUDIO ENUMERATION ====="
python3 - <<'PY'
import pyaudio

p = pyaudio.PyAudio()

print("device_count =", p.get_device_count())

for i in range(p.get_device_count()):
    d = p.get_device_info_by_index(i)
    print(
        f"[{i}] "
        f"name={d.get('name')} "
        f"inputs={d.get('maxInputChannels')} "
        f"outputs={d.get('maxOutputChannels')} "
        f"rate={d.get('defaultSampleRate')}"
    )

try:
    print("default_input =", p.get_default_input_device_info())
except Exception as e:
    print("default_input = NONE:", e)

p.terminate()
PY

echo
echo "============================================================"
echo " VALIDATION COMPLETE"
echo "============================================================"
```

### PASS condition

We specifically want:

```text
pactl info
    rc=0

Default Source: RDPSource
```

and:

```text
pactl list short sources
...
RDPSource
```

WSLg explicitly creates PulseAudio devices named `RDPSink` and `RDPSource`, so `RDPSource` is the correct microphone endpoint for your PC-connected Windows microphone. ([GitHub](https://github.com/microsoft/wslg/blob/main/WSLGd/main.cpp?utm_source=chatgpt.com))

Your current PyAudio result of:

```text
Device count: 0
defaultInputDevice: -1
```

is expected while PulseAudio is inaccessible. `Pasted text.txt`

One architecture adjustment is important: **do not rely directly on PyAudio yet**. Your installed PortAudio currently exposes only ALSA and OSS, and both have zero devices. Even after WSLg recovers, the cleanest PC microphone path may be:

```text
Windows microphone
       ↓
WSLg RDPSource
       ↓
PulseAudio
       ↓
parec / libpulse
       ↓
pc_microphone_driver_node
       ↓
/pc_microphone/audio/stt
```

rather than:

```text
PyAudio → ALSA hardware
```

because WSLg's microphone is a PulseAudio/RDP virtual source, not a Linux ALSA sound card.

So we will **not modify `humanoid_microphone` yet**. First get `pactl info` and `RDPSource` working. Once this validation passes, the next section should be:

**LAYER 02-06-PC.02 - PC MICROPHONE LIVE PCM CAPTURE VALIDATION**

where we record several seconds directly from `RDPSource`, verify non-zero PCM data, sample rate/channels, and only then implement the ROS 2 PC microphone driver.

---

**Sources:**

- [WSLg PulseAudio connects successfully but audio streams time out (paplay) and microphone capture produces empty recordings · Issue #1482 · microsoft/wslg](https://github.com/microsoft/wslg/issues/1482?utm_source=chatgpt.com)

## Prompt:
10/5/2026, 12:46:05 AM

member1@DESKTOP-IOVG473:~/robot_project/humanoid_robot$ cd ~/robot_project/humanoid_robot

echo
echo "============================================================"
echo " LAYER 02-06-PC.01 — WSLg AUDIO RESTART VALIDATION"
echo "============================================================"

echo
echo "===== 01. ENVIRONMENT ====="
printf 'PULSE_SERVER=%s\n' "${PULSE_SERVER:-UNSET}"
printf 'DISPLAY=%s\n' "${DISPLAY:-UNSET}"
printf 'WAYLAND_DISPLAY=%s\n' "${WAYLAND_DISPLAY:-UNSET}"

echo
echo "===== 02. SOCKET ====="
ls -l /mnt/wslg/PulseServer 2>&1

echo
echo "===== 03. PULSE SERVER ====="
timeout 5 pactl info 2>&1
echo "rc=$?"

echo
echo "===== 04. SOURCES ====="
timeout 5 pactl list short sources 2>&1
echo "rc=$?"

echo
echo "===== 05. SINKS ====="
timeout 5 pactl list short sinks 2>&1
echo "rc=$?"

echo
echo "===== 06. RDP SOURCE SEARCH ====="
timeout 5 pactl list short sources 2>/dev/null | grep -iE 'RDPSource|rdp|source' || true

echo
echo "===== 07. PYAUDIO ENUMERATION ====="
python3 - <<'PY'
import pyaudio

p = pyaudio.PyAudio()

print("device_count =", p.get_device_count())

for i in range(p.get_device_count()):
    d = p.get_device_info_by_index(i)
    print(
        f"[{i}] "
        f"name={d.get('name')} "
        f"inputs={d.get('maxInputChannels')} "
        f"outputs={d.get('maxOutputChannels')} "
        f"rate={d.get('defaultSampleRate')}"
echo "============================================================"

============================================================
 LAYER 02-06-PC.01 — WSLg AUDIO RESTART VALIDATION
============================================================

===== 01. ENVIRONMENT =====
PULSE_SERVER=unix:/mnt/wslg/PulseServer
DISPLAY=:0
WAYLAND_DISPLAY=wayland-0

===== 02. SOCKET =====
srwxrwxrwx 1 member1 member1 0 Oct  4 14:38 /mnt/wslg/PulseServer

===== 03. PULSE SERVER =====
Connection failure: Connection refused
pa_context_connect() failed: Connection refused
rc=1

===== 04. SOURCES =====
Connection failure: Connection refused
pa_context_connect() failed: Connection refused
rc=1

===== 05. SINKS =====
Connection failure: Connection refused
pa_context_connect() failed: Connection refused
rc=1

===== 06. RDP SOURCE SEARCH =====

===== 07. PYAUDIO ENUMERATION =====
ALSA lib confmisc.c:855:(parse_card) cannot find card '0'
ALSA lib conf.c:5182:(_snd_config_evaluate) function snd_func_card_inum returned error: No such file or directory
ALSA lib confmisc.c:422:(snd_func_concat) error evaluating strings
ALSA lib conf.c:5182:(_snd_config_evaluate) function snd_func_concat returned error: No such file or directory
ALSA lib confmisc.c:1334:(snd_func_refer) error evaluating name
ALSA lib conf.c:5182:(_snd_config_evaluate) function snd_func_refer returned error: No such file or directory
ALSA lib conf.c:5705:(snd_config_expand) Evaluate error: No such file or directory
ALSA lib pcm.c:2664:(snd_pcm_open_noupdate) Unknown PCM sysdefault
ALSA lib confmisc.c:855:(parse_card) cannot find card '0'
ALSA lib conf.c:5182:(_snd_config_evaluate) function snd_func_card_inum returned error: No such file or directory
ALSA lib confmisc.c:422:(snd_func_concat) error evaluating strings
ALSA lib conf.c:5182:(_snd_config_evaluate) function snd_func_concat returned error: No such file or directory
ALSA lib confmisc.c:1334:(snd_func_refer) error evaluating name
ALSA lib conf.c:5182:(_snd_config_evaluate) function snd_func_refer returned error: No such file or directory
ALSA lib conf.c:5705:(snd_config_expand) Evaluate error: No such file or directory
ALSA lib pcm.c:2664:(snd_pcm_open_noupdate) Unknown PCM sysdefault
ALSA lib pcm.c:2664:(snd_pcm_open_noupdate) Unknown PCM cards.pcm.front
ALSA lib pcm.c:2664:(snd_pcm_open_noupdate) Unknown PCM cards.pcm.rear
ALSA lib pcm.c:2664:(snd_pcm_open_noupdate) Unknown PCM cards.pcm.center_lfe
ALSA lib pcm.c:2664:(snd_pcm_open_noupdate) Unknown PCM cards.pcm.side
ALSA lib pcm.c:2664:(snd_pcm_open_noupdate) Unknown PCM cards.pcm.surround21
ALSA lib pcm.c:2664:(snd_pcm_open_noupdate) Unknown PCM cards.pcm.surround21
ALSA lib pcm.c:2664:(snd_pcm_open_noupdate) Unknown PCM cards.pcm.surround40
ALSA lib pcm.c:2664:(snd_pcm_open_noupdate) Unknown PCM cards.pcm.surround41
ALSA lib pcm.c:2664:(snd_pcm_open_noupdate) Unknown PCM cards.pcm.surround50
ALSA lib pcm.c:2664:(snd_pcm_open_noupdate) Unknown PCM cards.pcm.surround51
ALSA lib pcm.c:2664:(snd_pcm_open_noupdate) Unknown PCM cards.pcm.surround71
ALSA lib pcm.c:2664:(snd_pcm_open_noupdate) Unknown PCM cards.pcm.iec958
ALSA lib pcm.c:2664:(snd_pcm_open_noupdate) Unknown PCM cards.pcm.iec958
ALSA lib pcm.c:2664:(snd_pcm_open_noupdate) Unknown PCM cards.pcm.iec958
ALSA lib pcm.c:2664:(snd_pcm_open_noupdate) Unknown PCM cards.pcm.hdmi
ALSA lib pcm.c:2664:(snd_pcm_open_noupdate) Unknown PCM cards.pcm.hdmi
ALSA lib pcm.c:2664:(snd_pcm_open_noupdate) Unknown PCM cards.pcm.modem
ALSA lib pcm.c:2664:(snd_pcm_open_noupdate) Unknown PCM cards.pcm.modem
ALSA lib pcm.c:2664:(snd_pcm_open_noupdate) Unknown PCM cards.pcm.phoneline
ALSA lib pcm.c:2664:(snd_pcm_open_noupdate) Unknown PCM cards.pcm.phoneline
ALSA lib confmisc.c:855:(parse_card) cannot find card '0'
ALSA lib conf.c:5182:(_snd_config_evaluate) function snd_func_card_inum returned error: No such file or directory
ALSA lib confmisc.c:422:(snd_func_concat) error evaluating strings
ALSA lib conf.c:5182:(_snd_config_evaluate) function snd_func_concat returned error: No such file or directory
ALSA lib confmisc.c:1334:(snd_func_refer) error evaluating name
ALSA lib conf.c:5182:(_snd_config_evaluate) function snd_func_refer returned error: No such file or directory
ALSA lib conf.c:5705:(snd_config_expand) Evaluate error: No such file or directory
ALSA lib pcm.c:2664:(snd_pcm_open_noupdate) Unknown PCM default
ALSA lib confmisc.c:855:(parse_card) cannot find card '0'
ALSA lib conf.c:5182:(_snd_config_evaluate) function snd_func_card_inum returned error: No such file or directory
ALSA lib confmisc.c:422:(snd_func_concat) error evaluating strings
ALSA lib conf.c:5182:(_snd_config_evaluate) function snd_func_concat returned error: No such file or directory
ALSA lib confmisc.c:1334:(snd_func_refer) error evaluating name
ALSA lib conf.c:5182:(_snd_config_evaluate) function snd_func_refer returned error: No such file or directory
ALSA lib conf.c:5705:(snd_config_expand) Evaluate error: No such file or directory
ALSA lib pcm.c:2664:(snd_pcm_open_noupdate) Unknown PCM default
ALSA lib confmisc.c:855:(parse_card) cannot find card '0'
ALSA lib conf.c:5182:(_snd_config_evaluate) function snd_func_card_id returned error: No such file or directory
ALSA lib confmisc.c:422:(snd_func_concat) error evaluating strings
ALSA lib conf.c:5182:(_snd_config_evaluate) function snd_func_concat returned error: No such file or directory
ALSA lib confmisc.c:1334:(snd_func_refer) error evaluating name
ALSA lib conf.c:5182:(_snd_config_evaluate) function snd_func_refer returned error: No such file or directory
ALSA lib conf.c:5705:(snd_config_expand) Evaluate error: No such file or directory
ALSA lib pcm.c:2664:(snd_pcm_open_noupdate) Unknown PCM dmix
device_count = 0
default_input = NONE: No Default Input Device Available

============================================================
 VALIDATION COMPLETE
============================================================
member1@DESKTOP-IOVG473:~/robot_project/humanoid_robot$

## Response:
10/5/2026, 12:46:10 AM · gpt-5-6-thinking

The restart did not fix it. The important result is: **WSLg’s PulseAudio socket exists, but no PulseAudio server is accepting connections**, and PyAudio still sees zero devices. We should now diagnose/recover WSLg itself, not install ROS or audio packages.

> **Searched 1 website**
>
> 
>
> Worked for 19s

**LAYER 02-06-PC.01 - PC MICROPHONE / WSLg AUDIO ACCESS is still FAIL.**

Your latest test confirms:

```text
PULSE_SERVER=unix:/mnt/wslg/PulseServer
PulseServer socket exists
pactl info                FAIL: connection refused
pactl list sources        FAIL: connection refused
PyAudio device_count      0
default input             NONE
```

So the problem is **not ROS 2**, **not `humanoid_microphone`**, and **not a missing Python package**. It is the WSLg PulseAudio service itself.

This is especially significant because your WSLg version is `1.0.73.2`, and a September 13, 2026 WSLg bug report describes audio becoming unresponsive on exactly WSLg `1.0.73.2`; another 2026 report also documents RDP audio/microphone failures. ([GitHub](https://github.com/microsoft/wslg/issues/1508?utm_source=chatgpt.com))

WSLg is designed to launch PulseAudio with:

```text
module-rdp-sink   sink_name=RDPSink
module-rdp-source source_name=RDPSource
module-native-protocol-unix socket=/mnt/wslg/PulseServer
```

so your `/mnt/wslg/PulseServer` really should have a live PulseAudio process behind it. ([GitHub](https://github.com/microsoft/wslg/blob/main/WSLGd/main.cpp?utm_source=chatgpt.com))

## Next section: LAYER 02-06-PC.01A - WSLg Process Health Diagnosis

Do **not install or modify anything yet**.

Run this from WSL:

```bash
cd ~/robot_project/humanoid_robot

echo
echo "============================================================"
echo " LAYER 02-06-PC.01A - WSLg PROCESS HEALTH DIAGNOSIS"
echo "============================================================"

echo
echo "===== 01. WSL VERSION FROM WINDOWS ====="
powershell.exe -NoProfile -Command "wsl --version" 2>&1 || true

echo
echo "===== 02. WINDOWS VERSION ====="
powershell.exe -NoProfile -Command "cmd /c ver" 2>&1 || true

echo
echo "===== 03. WSLg VERSION ====="
cat /mnt/wslg/versions.txt 2>&1 || true

echo
echo "===== 04. WSLg PROCESSES ====="
ps -ef | grep -E \
  '[p]ulseaudio|[w]eston|[w]slg|[m]stsc|[F]reeRDP' \
  || true

echo
echo "===== 05. PULSEAUDIO PROCESS EXACTLY ====="
pgrep -a pulseaudio || true

echo
echo "===== 06. WSLg SOCKETS ====="
ls -la /mnt/wslg | grep -E \
  'Pulse|pulse|RDP|wayland|X11' \
  || true

echo
echo "===== 07. SOCKET LISTENERS ====="
command -v ss >/dev/null 2>&1 && \
ss -xlpn 2>&1 | grep -E \
  'PulseServer|PulseAudioRDP|wayland' \
  || true

echo
echo "===== 08. PULSEAUDIO LOG ====="
if [ -f /mnt/wslg/pulseaudio.log ]; then
    tail -n 120 /mnt/wslg/pulseaudio.log
fi

echo
echo "===== 09. STDERR LOG ====="
if [ -f /mnt/wslg/stderr.log ]; then
    tail -n 120 /mnt/wslg/stderr.log
fi

echo
echo "===== 10. WESTON LOG ====="
if [ -f /mnt/wslg/weston.log ]; then
    tail -n 120 /mnt/wslg/weston.log
fi

echo
echo "===== 11. SOCKET CONNECT TEST ====="
python3 - <<'PY'
import os
import socket

path = "/mnt/wslg/PulseServer"

print("path_exists =", os.path.exists(path))

s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
s.settimeout(2.0)

try:
    s.connect(path)
    print("socket_connect = PASS")
except Exception as e:
    print("socket_connect = FAIL")
    print("error =", repr(e))
finally:
    s.close()
PY

echo
echo "===== 12. DIRECT PACTL ====="
PULSE_SERVER=unix:/mnt/wslg/PulseServer \
timeout 5 pactl info 2>&1
echo "rc=$?"

echo
echo "============================================================"
echo " LAYER 02-06-PC.01A DIAGNOSTIC COMPLETE"
echo "============================================================"
```

The most important outputs will be these three:

```text
pgrep -a pulseaudio
ss -xlpn | grep PulseServer
socket_connect = ...
```

If `pgrep` shows **no WSLg PulseAudio process** while `/mnt/wslg/PulseServer` still exists, then we have a **stale socket**.

If PulseAudio exists but no process owns `PulseServer`, then WSLg's PulseAudio initialization failed.

If PulseAudio owns it but the socket still refuses connections, we are likely hitting the current WSLg 1.0.73.2 audio failure rather than a project configuration problem. ([GitHub](https://github.com/microsoft/wslg/issues/1508?utm_source=chatgpt.com))

Do **not** manually start Ubuntu's own:

```text
pulseaudio --start
```

yet. That could create a second PulseAudio server and hide the real WSLg problem.

And do not modify `humanoid_microphone` yet.

Once **02-06-PC.01A** tells us which WSLg component is dead, we'll repair that first and only proceed to:

**LAYER 02-06-PC.02 - PC Microphone Live PCM Capture Validation**

after `RDPSource` becomes visible.

---

**Sources:**

- [Audio hangs after Windows App disconnect: Weston semaphore wait and PulseAudio blocked socket read · Issue #1508 · microsoft/wslg](https://github.com/microsoft/wslg/issues/1508?utm_source=chatgpt.com)

## Prompt:
10/5/2026, 12:49:59 AM

[Attachment: Pasted text(20261005-074903).txt]

## Response:
10/5/2026, 12:50:01 AM · gpt-5-6-thinking

The diagnosis gives us a much sharper result: the Pulse sockets are listening, but the WSLg audio endpoint is effectively hung. More importantly, the socket timestamps stayed at **Oct 4 14:38–14:39**, while your logs continued through **Oct 5 00:48**—so the WSLg session was not actually rebuilt.

> **Diagnosing stale WSLg state**
>
> I’m noticing the socket timestamps are old while the listener remains present, suggesting WSLg hasn’t fully restarted. I’d first run `wsl --shutdown` from Windows PowerShell, then launch WSL again and retest audio.
>
> **Diagnosed stale WSLg state**
>
> 
>
> **Searched 2 websites**
>
> 
>
> Worked for 28s

**LAYER 02-06-PC.01A - WSLg PROCESS HEALTH DIAGNOSIS is complete.**

The result is:

```text
WSL/WSLg installed correctly        PASS
PulseServer socket exists           PASS
RDP source/sink sockets exist       PASS
PulseServer listener exists         PASS
pactl connection                    FAIL
direct UNIX socket connection       FAIL / EAGAIN
PC microphone access               FAIL
```

Your socket table shows active listeners for `/mnt/wslg/PulseServer`, `/mnt/wslg/PulseAudioRDPSource`, and `/mnt/wslg/PulseAudioRDPSink`. `Pasted text.txt` But the direct client connection still fails and `pactl` is refused. `Pasted text.txt`

One correction to my previous diagnosis: the absence of `pulseaudio` in `ps` inside your Ubuntu distribution does **not** prove WSLg PulseAudio is absent, because WSLg runs its audio components in the WSLg system distribution. Microsoft’s WSLg code explicitly creates `RDPSink`, `RDPSource`, and `/mnt/wslg/PulseServer`. ([GitHub](https://github.com/microsoft/wslg/blob/main/WSLGd/main.cpp?utm_source=chatgpt.com))

The stronger clue is that your `/mnt/wslg` audio sockets are still timestamped around **Oct 4 14:38-14:39**, while the current Weston log continues into **Oct 5 00:48**. `Pasted text.txt` `Pasted text.txt` That strongly suggests the WSL environment was not fully torn down and rebuilt.

Microsoft documents `wsl --shutdown` as the command that terminates all WSL distributions and the WSL2 VM, and recommends verifying with `wsl --list --running`. ([Microsoft Learn](https://learn.microsoft.com/en-us/%20%20windows/wsl/basic-commands?utm_source=chatgpt.com))

## LAYER 02-06-PC.01B - FULL WSLg RESTART VERIFICATION

This part must be done from **Windows PowerShell**, not from the Ubuntu shell.

First save your WSL work and close every Ubuntu/WSL terminal.

Then open **Windows PowerShell** and run:

```powershell
Write-Host ""
Write-Host "============================================================"
Write-Host " LAYER 02-06-PC.01B - FULL WSLg RESTART"
Write-Host "============================================================"

Write-Host ""
Write-Host "===== 01. CURRENT RUNNING DISTROS ====="
wsl --list --running

Write-Host ""
Write-Host "===== 02. SHUTDOWN ALL WSL ====="
wsl --shutdown

Start-Sleep -Seconds 10

Write-Host ""
Write-Host "===== 03. VERIFY ALL WSL STOPPED ====="
wsl --list --running

Write-Host ""
Write-Host "============================================================"
Write-Host " EXPECTED: There are no running distributions."
Write-Host "============================================================"
```

The required result is:

```text
There are no running distributions.
```

Do **not** reopen Ubuntu until you see that.

Then start Ubuntu again:

```powershell
wsl -d ubuntu-22.04
```

Once the Ubuntu prompt appears, run:

```bash
cd ~/robot_project/humanoid_robot

echo
echo "============================================================"
echo " LAYER 02-06-PC.01B - NEW WSLg SESSION VALIDATION"
echo "============================================================"

echo
echo "===== 01. WSLg SOCKET TIMES ====="
stat \
  /mnt/wslg/PulseServer \
  /mnt/wslg/PulseAudioRDPSource \
  /mnt/wslg/PulseAudioRDPSink \
  2>&1 | grep -E 'File:|Modify:|Change:'

echo
echo "===== 02. PULSE SERVER ====="
timeout 5 pactl info 2>&1
echo "rc=$?"

echo
echo "===== 03. SOURCES ====="
timeout 5 pactl list short sources 2>&1
echo "rc=$?"

echo
echo "===== 04. SINKS ====="
timeout 5 pactl list short sinks 2>&1
echo "rc=$?"

echo
echo "===== 05. RDP SOURCE ====="
timeout 5 pactl list short sources 2>/dev/null | \
grep -i 'RDPSource' || true

echo
echo "===== 06. SOCKET CONNECTION ====="
python3 - <<'PY'
import socket

path = "/mnt/wslg/PulseServer"

s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
s.settimeout(2)

try:
    s.connect(path)
    print("PulseServer socket_connect = PASS")
except Exception as e:
    print("PulseServer socket_connect = FAIL")
    print("error =", repr(e))
finally:
    s.close()
PY

echo
echo "============================================================"
echo " VALIDATION COMPLETE"
echo "============================================================"
```

The key PASS result is:

```text
pactl info
rc=0
```

and preferably:

```text
pactl list short sources
...
RDPSource
```

WSLg's official architecture uses an RDP-backed PulseAudio **source** for microphone/audio input, which is exactly the path we need for your PC microphone. ([GitHub](https://github.com/microsoft/wslg/blob/main/README.md?plain=1&utm_source=chatgpt.com))

If `wsl --list --running` shows a distribution immediately restarting after `wsl --shutdown`, tell me exactly which distribution appears-especially if it is related to Docker Desktop. Then we'll isolate that before proceeding.

We still should **not install any package or modify `humanoid_microphone`** yet. After this passes, we move to:

**LAYER 02-06-PC.02 - PC MICROPHONE LIVE PCM CAPTURE VALIDATION**.

---

**Sources:**

- [wslg/WSLGd/main.cpp at main · microsoft/wslg · GitHub](https://github.com/microsoft/wslg/blob/main/WSLGd/main.cpp?utm_source=chatgpt.com)
- [Basic commands for WSL | Microsoft Learn](https://learn.microsoft.com/en-us/%20%20windows/wsl/basic-commands?utm_source=chatgpt.com)

## Prompt:
10/5/2026, 12:53:41 AM

member1@DESKTOP-IOVG473:/mnt/c/Users/kkkkk$ cd ~/robot_project/humanoid_robot

echo
echo "============================================================"
echo " LAYER 02-06-PC.01B — NEW WSLg SESSION VALIDATION"
echo "============================================================"

echo
echo "===== 01. WSLg SOCKET TIMES ====="
stat \
  /mnt/wslg/PulseServer \
  /mnt/wslg/PulseAudioRDPSource \
  /mnt/wslg/PulseAudioRDPSink \
  2>&1 | grep -E 'File:|Modify:|Change:'

echo
echo "===== 02. PULSE SERVER ====="
timeout 5 pactl info 2>&1
echo "rc=$?"

echo
echo "===== 03. SOURCES ====="
timeout 5 pactl list short sources 2>&1
echo "rc=$?"

echo
echo "===== 04. SINKS ====="
timeout 5 pactl list short sinks 2>&1
echo "rc=$?"

echo
echo "===== 05. RDP SOURCE ====="
timeout 5 pactl list short sources 2>/dev/null | \
grep -i 'RDPSource' || true

echo
echo "===== 06. SOCKET CONNECTION ====="
python3 - <<'PY'
import socket

path = "/mnt/wslg/PulseServer"

s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
s.settimeout(2)

echo "============================================================"

============================================================
 LAYER 02-06-PC.01B — NEW WSLg SESSION VALIDATION
============================================================

===== 01. WSLg SOCKET TIMES =====
  File: /mnt/wslg/PulseServer
Modify: 2026-10-05 00:52:40.564613900 -0700
Change: 2026-10-05 00:52:40.564613900 -0700
  File: /mnt/wslg/PulseAudioRDPSource
Modify: 2026-10-05 00:52:37.748613900 -0700
Change: 2026-10-05 00:52:37.748613900 -0700
  File: /mnt/wslg/PulseAudioRDPSink
Modify: 2026-10-05 00:52:38.336613900 -0700
Change: 2026-10-05 00:52:38.336613900 -0700

===== 02. PULSE SERVER =====
Server String: unix:/mnt/wslg/PulseServer
Library Protocol Version: 35
Server Protocol Version: 35
Is Local: yes
Client Index: 0
Tile Size: 65472
User Name: wslg
Host Name: DESKTOP-IOVG473
Server Name: pulseaudio
Server Version: 17.0-25-gc3305
Default Sample Specification: s16le 2ch 44100Hz
Default Channel Map: front-left,front-right
Default Sink: RDPSink
Default Source: RDPSource
Cookie: 9870:6593
rc=0

===== 03. SOURCES =====
1       RDPSink.monitor module-rdp-sink.c       s16le 2ch 44100Hz       SUSPENDED
2       RDPSource       module-rdp-source.c     s16le 1ch 44100Hz       SUSPENDED
rc=0

===== 04. SINKS =====
1       RDPSink module-rdp-sink.c       s16le 2ch 44100Hz       SUSPENDED
rc=0

===== 05. RDP SOURCE =====
2       RDPSource       module-rdp-source.c     s16le 1ch 44100Hz       SUSPENDED

===== 06. SOCKET CONNECTION =====
PulseServer socket_connect = PASS

============================================================
 VALIDATION COMPLETE
============================================================
member1@DESKTOP-IOVG473:~/robot_project/humanoid_robot$

## Response:
10/5/2026, 12:53:45 AM · gpt-5-6-thinking

**LAYER 02-06-PC.01B - NEW WSLg SESSION VALIDATION: PASS.**

Your PC microphone path is now visible correctly through WSLg:

```text
Default Source: RDPSource
RDPSource: s16le 1ch 44100Hz
pactl rc=0
PulseServer socket_connect = PASS
```

So the architecture is now confirmed as:

```text
Windows PC Microphone
        ↓
WSLg
        ↓
RDPSource
        ↓
PulseAudio
        ↓
ROS 2 PC Microphone Driver
        ↓
STT
```

The `SUSPENDED` state is normal while nothing is actively recording.

## Previous section passed
**LAYER 02-06-PC.01B - NEW WSLg SESSION VALIDATION**

## Next section
**LAYER 02-06-PC.02 - PC MICROPHONE LIVE PCM CAPTURE VALIDATION**

We should now capture directly from `RDPSource`, first at its native format:

```text
44100 Hz
mono
signed 16-bit little-endian
```

Run:

```bash
cd ~/robot_project/humanoid_robot

echo
echo "============================================================"
echo " LAYER 02-06-PC.02 - PC MICROPHONE LIVE PCM CAPTURE"
echo "============================================================"
echo

TEST_DIR=/tmp/humanoid_pc_microphone_test
mkdir -p "$TEST_DIR"

RAW_FILE="$TEST_DIR/pc_microphone.raw"
WAV_FILE="$TEST_DIR/pc_microphone.wav"

rm -f "$RAW_FILE" "$WAV_FILE"

echo "===== 01. VERIFY RDP SOURCE ====="
pactl list short sources

echo
echo "===== 02. SOURCE DETAILS ====="
pactl list sources | grep -A35 -B5 "Name: RDPSource" || true

echo
echo "===== 03. RECORD 5 SECONDS FROM PC MICROPHONE ====="
echo "Speak clearly into the PC microphone during this capture."

timeout 5 parec \
  --device=RDPSource \
  --format=s16le \
  --rate=44100 \
  --channels=1 \
  > "$RAW_FILE"

echo
echo "===== 04. RAW FILE ====="
ls -lh "$RAW_FILE"

echo
echo "===== 05. RAW FILE SIZE ====="
BYTES=$(stat -c '%s' "$RAW_FILE" 2>/dev/null || echo 0)
echo "bytes=$BYTES"

EXPECTED=$((44100 * 1 * 2 * 5))
echo "expected_approx_bytes=$EXPECTED"

echo
echo "===== 06. NON-ZERO PCM TEST ====="
python3 - "$RAW_FILE" <<'PY'
import sys
from pathlib import Path
import array
import math

path = Path(sys.argv[1])

if not path.exists():
    print("FAIL: raw audio file does not exist")
else:
    data = path.read_bytes()
    print("byte_count =", len(data))

    if len(data) < 2:
        print("FAIL: no PCM samples captured")
    else:
        usable = len(data) - (len(data) % 2)

        samples = array.array("h")
        samples.frombytes(data[:usable])

        if sys.byteorder != "little":
            samples.byteswap()

        if not samples:
            print("FAIL: sample array empty")
        else:
            peak = max(abs(x) for x in samples)
            rms = math.sqrt(
                sum(float(x) * float(x) for x in samples) / len(samples)
            )

            nonzero = sum(1 for x in samples if x != 0)

            print("sample_count =", len(samples))
            print("nonzero_samples =", nonzero)
            print("peak =", peak)
            print("rms =", round(rms, 2))

            if peak == 0:
                print("FAIL: captured audio is all zero")
            else:
                print("PASS: non-zero microphone PCM detected")
PY

echo
echo "===== 07. CREATE WAV FOR PLAYBACK TEST ====="
python3 - "$RAW_FILE" "$WAV_FILE" <<'PY'
import sys
import wave
from pathlib import Path

raw_path = Path(sys.argv[1])
wav_path = Path(sys.argv[2])

data = raw_path.read_bytes()

with wave.open(str(wav_path), "wb") as wf:
    wf.setnchannels(1)
    wf.setsampwidth(2)
    wf.setframerate(44100)
    wf.writeframes(data)

print("created:", wav_path)
PY

echo
echo "===== 08. WAV FILE ====="
ls -lh "$WAV_FILE"

echo
echo "===== 09. WAV HEADER ====="
python3 - "$WAV_FILE" <<'PY'
import sys
import wave

with wave.open(sys.argv[1], "rb") as wf:
    print("channels =", wf.getnchannels())
    print("sample_width =", wf.getsampwidth())
    print("sample_rate =", wf.getframerate())
    print("frames =", wf.getnframes())
    print("duration_sec =", round(wf.getnframes() / wf.getframerate(), 3))
PY

echo
echo "===== 10. SOURCE STATE AFTER CAPTURE ====="
pactl list short sources

echo
echo "============================================================"
echo " LAYER 02-06-PC.02 CAPTURE COMPLETE"
echo "============================================================"
```

While this runs, speak into the microphone for the five seconds.

The approximate raw size should be:

```text
44100 samples/sec
× 1 channel
× 2 bytes/sample
× 5 sec
= 441000 bytes
```

A result slightly different from exactly `441000` bytes is acceptable because `timeout` controls process duration rather than exact frame count.

The important PASS result is:

```text
byte_count > 0
peak > 0
rms > 0
PASS: non-zero microphone PCM detected
```

If that passes, we will then do **LAYER 02-06-PC.03 - STT Audio Format Conversion Validation**, converting the native `44.1 kHz mono PCM16` stream into the canonical:

```text
16000 Hz
mono
PCM16
```

before implementing the ROS 2 PC microphone driver node.

## Prompt:
10/5/2026, 12:58:39 AM

member1@DESKTOP-IOVG473:~$ cd ~/robot_project/humanoid_robot

echo
echo "============================================================"
echo " LAYER 02-06-PC.02 — PC MICROPHONE LIVE PCM CAPTURE"
echo "============================================================"
echo

TEST_DIR=/tmp/humanoid_pc_microphone_test
mkdir -p "$TEST_DIR"

RAW_FILE="$TEST_DIR/pc_microphone.raw"
WAV_FILE="$TEST_DIR/pc_microphone.wav"

rm -f "$RAW_FILE" "$WAV_FILE"

echo "===== 01. VERIFY RDP SOURCE ====="
pactl list short sources

echo
echo "===== 02. SOURCE DETAILS ====="
pactl list sources | grep -A35 -B5 "Name: RDPSource" || true

echo
echo "===== 03. RECORD 5 SECONDS FROM PC MICROPHONE ====="
echo "Speak clearly into the PC microphone during this capture."

timeout 5 parec \
  --device=RDPSource \
  --format=s16le \
echo "============================================================"(), 3))

============================================================
 LAYER 02-06-PC.02 — PC MICROPHONE LIVE PCM CAPTURE
============================================================

===== 01. VERIFY RDP SOURCE =====
1       RDPSink.monitor module-rdp-sink.c       s16le 2ch 44100Hz       SUSPENDED
2       RDPSource       module-rdp-source.c     s16le 1ch 44100Hz       SUSPENDED

===== 02. SOURCE DETAILS =====
        Formats:
                pcm

Source #2
        State: SUSPENDED
        Name: RDPSource
        Description: RDP Source
        Driver: module-rdp-source.c
        Sample Specification: s16le 1ch 44100Hz
        Channel Map: mono
        Owner Module: 20
        Mute: no
        Volume: mono: 65536 / 100% / 0.00 dB
                balance 0.00
        Base Volume: 65536 / 100% / 0.00 dB
        Monitor of Sink: n/a
        Latency: 0 usec, configured 0 usec
        Flags: DECIBEL_VOLUME LATENCY
        Properties:
                device.description = "RDP Source"
                device.class = "abstract"
                device.icon_name = "audio-input-microphone"
        Formats:
                pcm

===== 03. RECORD 5 SECONDS FROM PC MICROPHONE =====
Speak clearly into the PC microphone during this capture.

===== 04. RAW FILE =====
-rw-r--r-- 1 member1 member1 411K Oct  5 00:55 /tmp/humanoid_pc_microphone_test/pc_microphone.raw

===== 05. RAW FILE SIZE =====
bytes=420714
expected_approx_bytes=441000

===== 06. NON-ZERO PCM TEST =====
byte_count = 420714
sample_count = 210357
nonzero_samples = 198150
peak = 32767
rms = 309.68
PASS: non-zero microphone PCM detected

===== 07. CREATE WAV FOR PLAYBACK TEST =====
created: /tmp/humanoid_pc_microphone_test/pc_microphone.wav

===== 08. WAV FILE =====
-rw-r--r-- 1 member1 member1 411K Oct  5 00:55 /tmp/humanoid_pc_microphone_test/pc_microphone.wav

===== 09. WAV HEADER =====
channels = 1
sample_width = 2
sample_rate = 44100
frames = 210357
duration_sec = 4.77

===== 10. SOURCE STATE AFTER CAPTURE =====
1       RDPSink.monitor module-rdp-sink.c       s16le 2ch 44100Hz       SUSPENDED
2       RDPSource       module-rdp-source.c     s16le 1ch 44100Hz       IDLE

============================================================
 LAYER 02-06-PC.02 CAPTURE COMPLETE
============================================================
member1@DESKTOP-IOVG473:~/robot_project/humanoid_robot$ cd ~/robot_project/humanoid_robot

echo
echo "============================================================"
echo " LAYER 02-06-PC.02 — PC MICROPHONE LIVE PCM CAPTURE"
echo "============================================================"
echo

TEST_DIR=/tmp/humanoid_pc_microphone_test
mkdir -p "$TEST_DIR"

RAW_FILE="$TEST_DIR/pc_microphone.raw"
WAV_FILE="$TEST_DIR/pc_microphone.wav"

rm -f "$RAW_FILE" "$WAV_FILE"

echo "===== 01. VERIFY RDP SOURCE ====="
pactl list short sources

echo
echo "===== 02. SOURCE DETAILS ====="
pactl list sources | grep -A35 -B5 "Name: RDPSource" || true

echo
echo "===== 03. RECORD 5 SECONDS FROM PC MICROPHONE ====="
echo "Speak clearly into the PC microphone during this capture."

timeout 5 parec \
  --device=RDPSource \
  --format=s16le \
echo "============================================================"(), 3))

============================================================
 LAYER 02-06-PC.02 — PC MICROPHONE LIVE PCM CAPTURE
============================================================

===== 01. VERIFY RDP SOURCE =====
1       RDPSink.monitor module-rdp-sink.c       s16le 2ch 44100Hz       SUSPENDED
2       RDPSource       module-rdp-source.c     s16le 1ch 44100Hz       SUSPENDED

===== 02. SOURCE DETAILS =====
        Formats:
                pcm

Source #2
        State: SUSPENDED
        Name: RDPSource
        Description: RDP Source
        Driver: module-rdp-source.c
        Sample Specification: s16le 1ch 44100Hz
        Channel Map: mono
        Owner Module: 20
        Mute: no
        Volume: mono: 65536 / 100% / 0.00 dB
                balance 0.00
        Base Volume: 65536 / 100% / 0.00 dB
        Monitor of Sink: n/a
        Latency: 0 usec, configured 0 usec
        Flags: DECIBEL_VOLUME LATENCY
        Properties:
                device.description = "RDP Source"
                device.class = "abstract"
                device.icon_name = "audio-input-microphone"
        Formats:
                pcm

===== 03. RECORD 5 SECONDS FROM PC MICROPHONE =====
Speak clearly into the PC microphone during this capture.

===== 04. RAW FILE =====
-rw-r--r-- 1 member1 member1 415K Oct  5 00:55 /tmp/humanoid_pc_microphone_test/pc_microphone.raw

===== 05. RAW FILE SIZE =====
bytes=424242
expected_approx_bytes=441000

===== 06. NON-ZERO PCM TEST =====
byte_count = 424242
sample_count = 212121
nonzero_samples = 203872
peak = 32768
rms = 5131.33
PASS: non-zero microphone PCM detected

===== 07. CREATE WAV FOR PLAYBACK TEST =====
created: /tmp/humanoid_pc_microphone_test/pc_microphone.wav

===== 08. WAV FILE =====
-rw-r--r-- 1 member1 member1 415K Oct  5 00:55 /tmp/humanoid_pc_microphone_test/pc_microphone.wav

===== 09. WAV HEADER =====
channels = 1
sample_width = 2
sample_rate = 44100
frames = 212121
duration_sec = 4.81

===== 10. SOURCE STATE AFTER CAPTURE =====
1       RDPSink.monitor module-rdp-sink.c       s16le 2ch 44100Hz       SUSPENDED
2       RDPSource       module-rdp-source.c     s16le 1ch 44100Hz       IDLE

============================================================
 LAYER 02-06-PC.02 CAPTURE COMPLETE
============================================================
member1@DESKTOP-IOVG473:~/robot_project/humanoid_robot$ cd ~/robot_project/humanoid_robot

echo
echo "============================================================"
echo " LAYER 02-06-PC.02 — PC MICROPHONE LIVE PCM CAPTURE"
echo "============================================================"
echo

TEST_DIR=/tmp/humanoid_pc_microphone_test
mkdir -p "$TEST_DIR"

RAW_FILE="$TEST_DIR/pc_microphone.raw"
WAV_FILE="$TEST_DIR/pc_microphone.wav"

rm -f "$RAW_FILE" "$WAV_FILE"

echo "===== 01. VERIFY RDP SOURCE ====="
pactl list short sources

echo
echo "===== 02. SOURCE DETAILS ====="
pactl list sources | grep -A35 -B5 "Name: RDPSource" || true

echo
echo "===== 03. RECORD 5 SECONDS FROM PC MICROPHONE ====="
echo "Speak clearly into the PC microphone during this capture."

timeout 5 parec \
  --device=RDPSource \
  --format=s16le \
echo "============================================================"(), 3))

## Response:
10/5/2026, 12:58:50 AM · gpt-5-6-thinking

**LAYER 02-06-PC.02 - PC MICROPHONE LIVE PCM CAPTURE VALIDATION: PASS.**

Both successful runs confirm the Windows-connected PC microphone is reaching WSL correctly through `RDPSource`:

```text
RDPSource
Format:       s16le
Channels:     1 mono
Native rate:  44100 Hz
Mute:         no
Volume:       100%
```

The strongest evidence is your captured PCM:

```text
Run 1:
  bytes               = 420714
  samples             = 210357
  nonzero_samples     = 198150
  peak                = 32767
  rms                 = 309.68
  duration            = 4.77 s
  PASS

Run 2:
  bytes               = 424242
  samples             = 212121
  nonzero_samples     = 203872
  peak                = 32768
  rms                 = 5131.33
  duration            = 4.81 s
  PASS
```

The second run especially shows substantial microphone signal. `peak=32768` is valid in your test because `abs(-32768)` becomes `32768`; the underlying PCM sample is still valid signed 16-bit audio.

The slightly shorter `4.77-4.81 s` duration is also acceptable because `timeout 5` terminates `parec` around five seconds rather than guaranteeing exactly 220,500 frames.

So our confirmed path is now:

```text
PC microphone
      ↓
Windows audio subsystem
      ↓
WSLg RDP audio forwarding
      ↓
RDPSource
      ↓
PulseAudio
      ↓
parec
      ↓
valid PCM16 mono audio
```

## Previous section passed

**LAYER 02-06-PC.02 - PC MICROPHONE LIVE PCM CAPTURE VALIDATION**

## Next section

**LAYER 02-06-PC.03 - STT-FORMAT 16 kHz MONO PCM16 CAPTURE VALIDATION**

Before writing the ROS node, we should check an important simplification: **PulseAudio can perform the 44.1 kHz → 16 kHz resampling itself**.

If this works, our ROS driver does not need a separate resampling library such as SciPy, FFmpeg, or `sounddevice`. That is preferable for your offline architecture.

Run this:

```bash
cd ~/robot_project/humanoid_robot

echo
echo "============================================================"
echo " LAYER 02-06-PC.03 - STT-FORMAT 16 kHz PCM CAPTURE"
echo "============================================================"
echo

TEST_DIR=/tmp/humanoid_pc_microphone_test
mkdir -p "$TEST_DIR"

RAW_FILE="$TEST_DIR/pc_microphone_16k.raw"
WAV_FILE="$TEST_DIR/pc_microphone_16k.wav"

rm -f "$RAW_FILE" "$WAV_FILE"

echo "===== 01. VERIFY INPUT SOURCE ====="
pactl list short sources

echo
echo "===== 02. RECORD STT FORMAT ====="
echo "Speak clearly for approximately five seconds."
echo
echo "Requested format:"
echo "  source   = RDPSource"
echo "  encoding = signed PCM16 little-endian"
echo "  channels = 1"
echo "  rate     = 16000 Hz"
echo

timeout 5 parec \
  --device=RDPSource \
  --format=s16le \
  --rate=16000 \
  --channels=1 \
  > "$RAW_FILE"

echo
echo "===== 03. CAPTURE FILE ====="

ls -lh "$RAW_FILE"

BYTES=$(stat -c '%s' "$RAW_FILE" 2>/dev/null || echo 0)

echo "bytes=$BYTES"

EXPECTED=$((16000 * 1 * 2 * 5))

echo "expected_approx_bytes=$EXPECTED"

echo
echo "===== 04. PCM SIGNAL VALIDATION ====="

python3 - "$RAW_FILE" <<'PY'
import sys
from pathlib import Path
import array
import math

path = Path(sys.argv[1])

if not path.exists():
    print("FAIL: audio file not found")
else:
    data = path.read_bytes()

    print("byte_count =", len(data))

    usable = len(data) - (len(data) % 2)

    if usable == 0:
        print("FAIL: no PCM samples")
    else:
        samples = array.array("h")
        samples.frombytes(data[:usable])

        if sys.byteorder != "little":
            samples.byteswap()

        count = len(samples)
        nonzero = sum(1 for x in samples if x != 0)
        peak = max(abs(int(x)) for x in samples)

        rms = math.sqrt(
            sum(float(x) * float(x) for x in samples) / count
        )

        duration = count / 16000.0

        print("sample_count =", count)
        print("nonzero_samples =", nonzero)
        print("peak =", peak)
        print("rms =", round(rms, 2))
        print("duration_sec =", round(duration, 3))

        print()

        if count == 0:
            print("FAIL: empty capture")
        elif nonzero == 0:
            print("FAIL: all samples are zero")
        elif peak == 0:
            print("FAIL: no microphone signal")
        else:
            print("PASS: valid 16 kHz mono PCM16 microphone audio")
PY

echo
echo "===== 05. CREATE 16 kHz WAV ====="

python3 - "$RAW_FILE" "$WAV_FILE" <<'PY'
import sys
import wave
from pathlib import Path

raw_path = Path(sys.argv[1])
wav_path = Path(sys.argv[2])

data = raw_path.read_bytes()

with wave.open(str(wav_path), "wb") as wf:
    wf.setnchannels(1)
    wf.setsampwidth(2)
    wf.setframerate(16000)
    wf.writeframes(data)

print("created =", wav_path)
PY

echo
echo "===== 06. VALIDATE WAV CONTRACT ====="

python3 - "$WAV_FILE" <<'PY'
import sys
import wave

with wave.open(sys.argv[1], "rb") as wf:

    channels = wf.getnchannels()
    width = wf.getsampwidth()
    rate = wf.getframerate()
    frames = wf.getnframes()

    duration = frames / rate if rate else 0

    print("channels =", channels)
    print("sample_width_bytes =", width)
    print("sample_rate =", rate)
    print("frames =", frames)
    print("duration_sec =", round(duration, 3))

    print()
    print("===== STT CONTRACT =====")

    ok = True

    if channels == 1:
        print("mono                 PASS")
    else:
        print("mono                 FAIL")
        ok = False

    if width == 2:
        print("PCM16                PASS")
    else:
        print("PCM16                FAIL")
        ok = False

    if rate == 16000:
        print("16000 Hz             PASS")
    else:
        print("16000 Hz             FAIL")
        ok = False

    if frames > 0:
        print("audio frames         PASS")
    else:
        print("audio frames         FAIL")
        ok = False

    print()

    if ok:
        print("OVERALL STT FORMAT = PASS")
    else:
        print("OVERALL STT FORMAT = FAIL")
PY

echo
echo "===== 07. FINAL SOURCE STATE ====="

pactl list short sources

echo
echo "============================================================"
echo " LAYER 02-06-PC.03 VALIDATION COMPLETE"
echo "============================================================"
```

For five seconds of 16-kHz mono PCM16, approximately:

```text
16000 samples/sec
× 1 channel
× 2 bytes
× 5 seconds
= 160000 bytes
```

Again, somewhat less than exactly `160000` is normal because we're using `timeout`.

The required result is:

```text
PASS: valid 16 kHz mono PCM16 microphone audio

mono                 PASS
PCM16                PASS
16000 Hz             PASS
audio frames         PASS

OVERALL STT FORMAT = PASS
```

If that passes, we can lock the PC microphone driver contract to:

```text
Input:
    WSLg PulseAudio RDPSource
    native 44100-Hz mono PCM

Driver capture request:
    16000 Hz
    1 channel
    s16le

ROS output:
    16000-Hz mono PCM16
          ↓
        STT
```

That means **no new audio/resampling package needs to be downloaded or installed** for this part.

After 02-06-PC.03 passes, the next step will be the actual implementation:

**LAYER 02-06-PC.04 - ROS 2 PC MICROPHONE AUDIO DRIVER NODE IMPLEMENTATION**

We will add the PC-specific node alongside your existing XVF3800 implementation and leave the Jetson/ReSpeaker path unchanged.

## Prompt:
10/5/2026, 1:00:25 AM

member1@DESKTOP-IOVG473:~/robot_project/humanoid_robot$ cd ~/robot_project/humanoid_robot

echo
echo "============================================================"
echo " LAYER 02-06-PC.03 — STT-FORMAT 16 kHz PCM CAPTURE"
echo "============================================================"
echo

TEST_DIR=/tmp/humanoid_pc_microphone_test
mkdir -p "$TEST_DIR"

RAW_FILE="$TEST_DIR/pc_microphone_16k.raw"
WAV_FILE="$TEST_DIR/pc_microphone_16k.wav"

rm -f "$RAW_FILE" "$WAV_FILE"

echo "===== 01. VERIFY INPUT SOURCE ====="
pactl list short sources

echo
echo "===== 02. RECORD STT FORMAT ====="
echo "Speak clearly for approximately five seconds."
echo
echo "Requested format:"
echo "  source   = RDPSource"
echo "  encoding = signed PCM16 little-endian"
echo "  channels = 1"
echo "  rate     = 16000 Hz"
echo

echo "============================================================"

============================================================
 LAYER 02-06-PC.03 — STT-FORMAT 16 kHz PCM CAPTURE
============================================================

===== 01. VERIFY INPUT SOURCE =====
1       RDPSink.monitor module-rdp-sink.c       s16le 2ch 44100Hz       SUSPENDED
2       RDPSource       module-rdp-source.c     s16le 1ch 44100Hz       IDLE

===== 02. RECORD STT FORMAT =====
Speak clearly for approximately five seconds.

Requested format:
  source   = RDPSource
  encoding = signed PCM16 little-endian
  channels = 1
  rate     = 16000 Hz

===== 03. CAPTURE FILE =====
-rw-r--r-- 1 member1 member1 249K Oct  5 01:00 /tmp/humanoid_pc_microphone_test/pc_microphone_16k.raw
bytes=254060
expected_approx_bytes=160000

===== 04. PCM SIGNAL VALIDATION =====
byte_count = 254060
sample_count = 127030
nonzero_samples = 122642
peak = 32768
rms = 923.82
duration_sec = 7.939

PASS: valid 16 kHz mono PCM16 microphone audio

===== 05. CREATE 16 kHz WAV =====
created = /tmp/humanoid_pc_microphone_test/pc_microphone_16k.wav

===== 06. VALIDATE WAV CONTRACT =====
channels = 1
sample_width_bytes = 2
sample_rate = 16000
frames = 127030
duration_sec = 7.939

===== STT CONTRACT =====
mono                 PASS
PCM16                PASS
16000 Hz             PASS
audio frames         PASS

OVERALL STT FORMAT = PASS

===== 07. FINAL SOURCE STATE =====
1       RDPSink.monitor module-rdp-sink.c       s16le 2ch 44100Hz       SUSPENDED
2       RDPSource       module-rdp-source.c     s16le 1ch 44100Hz       IDLE

============================================================
 LAYER 02-06-PC.03 VALIDATION COMPLETE
============================================================
member1@DESKTOP-IOVG473:~/robot_project/humanoid_robot$

## Response:
10/5/2026, 1:00:48 AM · gpt-5-6-thinking

**Previous section passed: LAYER 02-06-PC.03 - STT-FORMAT 16 kHz MONO PCM16 CAPTURE VALIDATION.**

Your actual STT audio contract is now proven:

```text
Source     : RDPSource
Encoding   : signed PCM16 little-endian
Channels   : 1
Sample rate: 16000 Hz
Signal     : non-zero
Result     : PASS
```

There is one small observation: the capture contained `127030` samples, which at 16 kHz equals `7.939 s`, although `timeout 5` was used. That does **not invalidate the audio-format test**; it indicates `parec`/WSLg did not terminate exactly at five seconds. For a continuously running ROS driver this is not a problem, but we will design shutdown explicitly instead of relying on `timeout`.

## Next section - LAYER 02-06-PC.04 - ROS 2 PC MICROPHONE DRIVER IMPLEMENTATION

Before editing, I want to preserve your existing **Jetson + ReSpeaker XVF3800 implementation exactly as it is**.

I recommend this architecture:

```text
humanoid_microphone
│
├── Existing ReSpeaker XVF3800 nodes
│       Jetson only
│
└── NEW pc_microphone_driver_node
        WinDevPC only
        │
        ├── PulseAudio RDPSource
        ├── parec subprocess
        ├── 16000 Hz
        ├── mono
        ├── PCM16
        └── ROS audio publication
```

We do **not** need `sounddevice`, SciPy, FFmpeg, or another resampling package. PulseAudio has already demonstrated that it can supply the required 16-kHz stream.

However, before I give you the implementation, we need the exact existing package/message contract so that I don't invent a duplicate message type or break your XVF3800 nodes.

Run this **read-only source audit**:

```bash
cd ~/robot_project/humanoid_robot/ros2_ws

source /opt/ros/humble/setup.bash
[ -f install/setup.bash ] && source install/setup.bash

export ROS_DOMAIN_ID=20
export ROS_LOCALHOST_ONLY=0

echo
echo "============================================================"
echo " PREVIOUS SECTION PASSED"
echo " LAYER 02-06-PC.03 - STT-FORMAT 16 kHz MONO PCM16 CAPTURE"
echo "============================================================"

echo
echo "============================================================"
echo " LAYER 02-06-PC.04 - ROS 2 PC MICROPHONE DRIVER SOURCE AUDIT"
echo "============================================================"

echo
echo "===== 01. HUMANOID_MICROPHONE PACKAGE TREE ====="

find src/humanoid_microphone \
  -type f \
  ! -path '*/__pycache__/*' \
  | sort

echo
echo "===== 02. PACKAGE.XML ====="

sed -n '1,260p' \
  src/humanoid_microphone/package.xml

echo
echo "===== 03. CMAKE / SETUP FILES ====="

for f in \
  src/humanoid_microphone/CMakeLists.txt \
  src/humanoid_microphone/setup.py \
  src/humanoid_microphone/setup.cfg
do
    if [ -f "$f" ]; then
        echo
        echo "----- $f -----"
        sed -n '1,320p' "$f"
    fi
done

echo
echo "===== 04. EXISTING MICROPHONE IMPLEMENTATIONS ====="

find src/humanoid_microphone \
  -type f \
  \( -name '*.py' -o \
     -name '*.cpp' -o \
     -name '*.hpp' -o \
     -name '*.h' \) \
  ! -path '*/__pycache__/*' \
  -print0 |
while IFS= read -r -d '' f; do
    echo
    echo "============================================================"
    echo " FILE: $f"
    echo "============================================================"
    sed -n '1,420p' "$f"
done

echo
echo "===== 05. MICROPHONE CONFIGURATION ====="

find src/humanoid_microphone \
  -type f \
  \( -name '*.yaml' -o \
     -name '*.yml' -o \
     -name '*.json' \) \
  -print0 |
while IFS= read -r -d '' f; do
    echo
    echo "----- $f -----"
    cat "$f"
done

echo
echo "===== 06. MICROPHONE LAUNCH FILES ====="

find src/humanoid_microphone \
  -type f \
  -name '*launch*.py' \
  -print0 |
while IFS= read -r -d '' f; do
    echo
    echo "----- $f -----"
    sed -n '1,320p' "$f"
done

echo
echo "===== 07. HUMANOID AUDIO MESSAGE PACKAGE ====="

if [ -d src/humanoid_audio_msgs ]; then
    find src/humanoid_audio_msgs \
      -type f \
      ! -path '*/__pycache__/*' \
      | sort

    echo
    echo "===== MESSAGE DEFINITIONS ====="

    find src/humanoid_audio_msgs \
      -type f \
      \( -name '*.msg' -o \
         -name '*.srv' -o \
         -name '*.action' \) \
      -print0 |
    while IFS= read -r -d '' f; do
        echo
        echo "----- $f -----"
        cat "$f"
    done
else
    echo "FAIL: humanoid_audio_msgs source package not found"
fi

echo
echo "===== 08. CURRENT MICROPHONE ROS TOPICS IN SOURCE ====="

grep -RInE \
  '/microphone|audio/raw|audio/asr|/asr|conference|vad|doa' \
  src/humanoid_microphone \
  src/humanoid_audio_msgs \
  2>/dev/null \
  | head -n 250 || true

echo
echo "===== 09. EXISTING EXECUTABLES ====="

ros2 pkg executables humanoid_microphone 2>/dev/null || true

echo
echo "===== 10. INSTALLED MESSAGE INTERFACES ====="

ros2 interface list 2>/dev/null | \
grep -E 'humanoid_audio_msgs|audio_common_msgs' || true

echo
echo "===== 11. PAREC CONTRACT ====="

command -v parec
parec --version 2>&1 | head -n 5

echo
echo "===== 12. LIVE PC AUDIO SOURCE ====="

pactl info 2>/dev/null | \
grep -E 'Server Name|Default Source' || true

pactl list short sources 2>/dev/null || true

echo
echo "============================================================"
echo " LAYER 02-06-PC.04 SOURCE AUDIT COMPLETE"
echo "============================================================"
```

This next audit determines three things I do not want to guess:

```text
1. Existing humanoid_microphone language/build type
   Python? C++? mixed?

2. Existing audio message contract
   humanoid_audio_msgs?
   std_msgs/UInt8MultiArray?
   another custom message?

3. Existing ReSpeaker topic names
   especially:
   /microphone_array/audio/raw
   /microphone_array/audio/asr
   /microphone_array/conference
```

### Intended PC driver contract

Unless the existing source shows a better established convention, the new driver will use:

```text
Node:
    /pc_microphone_driver

Physical input:
    Windows-connected PC microphone

Linux transport:
    WSLg PulseAudio

Pulse source:
    RDPSource

Capture command:
    parec
      --device=RDPSource
      --format=s16le
      --rate=16000
      --channels=1

ROS output:
    /pc_microphone/audio/raw
        or existing project's equivalent

STT output stream:
    /pc_microphone/audio/asr
        16000 Hz
        mono
        PCM16
```

And importantly:

```text
Jetson / XVF3800                           WinDevPC / PC microphone
────────────────                           ─────────────────────────
existing microphone_array_node             NEW pc_microphone_driver_node
         │                                            │
         │                                            │
         └────── unchanged                 RDPSource / PulseAudio
                                                      │
                                                      ▼
                                                STT-ready PCM
```

I favor keeping the **same `humanoid_microphone` ROS package** while creating a separate executable/node and configuration inside it. That preserves one logical microphone subsystem without mixing the runtime behavior of the two physical devices.

No package installation is required at this point, so your `~/robot_project/offline_packages` repository remains untouched. After this source audit, we can write the actual node against your existing interfaces rather than guessing them.

## Prompt:
10/5/2026, 1:07:22 AM

[Attachment: Pasted text(20261005-080705).txt]

## Response:
10/5/2026, 1:07:23 AM · gpt-5-6-thinking

**Previous section passed: LAYER 02-06-PC.04 - ROS 2 PC MICROPHONE DRIVER SOURCE AUDIT.**

The audit gives us a clean implementation path. Your existing `humanoid_microphone` package is C++/`ament_cmake`, already depends on `rclcpp` and `humanoid_audio_msgs`, and the existing XVF3800 implementation should remain untouched. `Pasted text.txt`

Your existing audio contract is also exactly what we need: `humanoid_audio_msgs/msg/AudioFrame` contains timestamp, sample rate, channels, samples-per-channel, encoding, and raw bytes. `Pasted text.txt` The ReSpeaker driver already publishes 16-kHz `AudioFrame` streams and the supervisor expects 320 samples/frame, i.e. 20-ms frames at 50 Hz. `Pasted text.txt`

And the PC side is ready: `parec` exists and WSLg currently exposes `RDPSource` successfully. `Pasted text.txt`

So we do **not need any new package download or installation**.

# LAYER 02-06-PC.05 - PC MICROPHONE ROS 2 DRIVER IMPLEMENTATION

For the PC microphone, I recommend **not reusing `/microphone_array/...`**, because those topics semantically belong to the XVF3800 and include array-specific functions such as DoA and VAD.

Use:

```text id="84czzi"
/pc_microphone/audio/asr
```

with:

```text id="pwg80v"
humanoid_audio_msgs/msg/AudioFrame

sample_rate         = 16000
channels            = 1
samples_per_channel = 320
encoding            = "S16_LE"
data size           = 640 bytes
rate                = ~50 Hz
```

Architecture:

```text id="unugsg"
Windows microphone
      ↓
WSLg
      ↓
RDPSource
      ↓
PulseAudio
      ↓
parec
  16 kHz / mono / S16_LE
      ↓
pc_microphone_driver
      ↓
humanoid_audio_msgs/AudioFrame
      ↓
/pc_microphone/audio/asr
      ↓
STT node
```

The existing XVF3800 remains:

```text id="g2861p"
Jetson
  ↓
ReSpeaker XVF3800
  ↓
microphone_array_broadcaster
  ├── /microphone_array/audio/asr
  ├── /microphone_array/audio/conference
  ├── /microphone_array/audio/raw
  ├── /microphone_array/doa
  └── /microphone_array/vad
```

The current ReSpeaker broadcaster explicitly owns those array topics. `Pasted text.txt`

Run this implementation block:

```bash id="nuqh0t"
cd ~/robot_project/humanoid_robot/ros2_ws

source /opt/ros/humble/setup.bash
[ -f install/setup.bash ] && source install/setup.bash

export ROS_DOMAIN_ID=20
export ROS_LOCALHOST_ONLY=0

echo
echo "============================================================"
echo " PREVIOUS SECTION PASSED"
echo " LAYER 02-06-PC.04 - ROS 2 PC MICROPHONE DRIVER SOURCE AUDIT"
echo "============================================================"

echo
echo "============================================================"
echo " LAYER 02-06-PC.05 - PC MICROPHONE ROS 2 DRIVER IMPLEMENTATION"
echo "============================================================"

echo
echo "===== 01. CREATE PC MICROPHONE DRIVER ====="

cat > src/humanoid_microphone/src/pc_microphone_driver.cpp <<'CPP'
#include <cerrno>
#include <chrono>
#include <csignal>
#include <cstdint>
#include <cstring>
#include <memory>
#include <stdexcept>
#include <string>
#include <thread>
#include <vector>

#include <sys/types.h>
#include <sys/wait.h>
#include <unistd.h>

#include "rclcpp/rclcpp.hpp"
#include "humanoid_audio_msgs/msg/audio_frame.hpp"

using humanoid_audio_msgs::msg::AudioFrame;

class PcMicrophoneDriver : public rclcpp::Node
{
public:
  PcMicrophoneDriver()
  : Node("pc_microphone_driver")
  {
    source_device_ =
      declare_parameter<std::string>(
        "source_device",
        "RDPSource");

    sample_rate_ =
      declare_parameter<int>(
        "sample_rate",
        16000);

    channels_ =
      declare_parameter<int>(
        "channels",
        1);

    samples_per_frame_ =
      declare_parameter<int>(
        "samples_per_frame",
        320);

    encoding_ =
      declare_parameter<std::string>(
        "encoding",
        "S16_LE");

    frame_id_ =
      declare_parameter<std::string>(
        "frame_id",
        "pc_microphone");

    output_topic_ =
      declare_parameter<std::string>(
        "output_topic",
        "/pc_microphone/audio/asr");

    reconnect_delay_ms_ =
      declare_parameter<int>(
        "reconnect_delay_ms",
        1000);

    if (sample_rate_ <= 0) {
      throw std::runtime_error(
        "sample_rate must be > 0");
    }

    if (channels_ != 1) {
      throw std::runtime_error(
        "PC STT microphone currently requires channels=1");
    }

    if (samples_per_frame_ <= 0) {
      throw std::runtime_error(
        "samples_per_frame must be > 0");
    }

    if (encoding_ != "S16_LE") {
      throw std::runtime_error(
        "PC microphone currently requires encoding=S16_LE");
    }

    frame_bytes_ =
      static_cast<size_t>(
        samples_per_frame_) *
      static_cast<size_t>(
        channels_) *
      sizeof(int16_t);

    publisher_ =
      create_publisher<AudioFrame>(
        output_topic_,
        rclcpp::SensorDataQoS());

    running_ = true;

    capture_thread_ =
      std::thread(
        &PcMicrophoneDriver::capture_loop,
        this);

    RCLCPP_INFO(
      get_logger(),
      "========================================");

    RCLCPP_INFO(
      get_logger(),
      "PC microphone driver started");

    RCLCPP_INFO(
      get_logger(),
      "PulseAudio source: %s",
      source_device_.c_str());

    RCLCPP_INFO(
      get_logger(),
      "Output: %s",
      output_topic_.c_str());

    RCLCPP_INFO(
      get_logger(),
      "Format: %d Hz, %d ch, %s",
      sample_rate_,
      channels_,
      encoding_.c_str());

    RCLCPP_INFO(
      get_logger(),
      "Frame: %d samples/channel, %zu bytes, %.1f Hz",
      samples_per_frame_,
      frame_bytes_,
      static_cast<double>(sample_rate_) /
      static_cast<double>(samples_per_frame_));

    RCLCPP_INFO(
      get_logger(),
      "========================================");
  }

~PcMicrophoneDriver() override
  {
    running_ = false;

    stop_capture_process();

    if (capture_thread_.joinable()) {
      capture_thread_.join();
    }
  }

private:
  bool start_capture_process()
  {
    int pipe_fd[2];

    if (pipe(pipe_fd) != 0) {
      RCLCPP_ERROR(
        get_logger(),
        "pipe() failed: %s",
        std::strerror(errno));

      return false;
    }

    const pid_t pid = fork();

    if (pid < 0) {
      RCLCPP_ERROR(
        get_logger(),
        "fork() failed: %s",
        std::strerror(errno));

      close(pipe_fd[0]);
      close(pipe_fd[1]);

      return false;
    }

    if (pid == 0) {
      close(pipe_fd[0]);

      if (dup2(pipe_fd[1], STDOUT_FILENO) < 0) {
        _exit(126);
      }

      close(pipe_fd[1]);

      const std::string rate =
        std::to_string(sample_rate_);

      const std::string channels =
        std::to_string(channels_);

      const std::string device_arg =
        "--device=" + source_device_;

      const std::string rate_arg =
        "--rate=" + rate;

      const std::string channels_arg =
        "--channels=" + channels;

      execlp(
        "parec",
        "parec",
        device_arg.c_str(),
        "--format=s16le",
        rate_arg.c_str(),
        channels_arg.c_str(),
        static_cast<char *>(nullptr));

      _exit(127);
    }

    close(pipe_fd[1]);

    capture_pid_ = pid;
    capture_fd_ = pipe_fd[0];

    RCLCPP_INFO(
      get_logger(),
      "parec capture started, pid=%d",
      static_cast<int>(capture_pid_));

    return true;
  }

void stop_capture_process()
  {
    if (capture_fd_ >= 0) {
      close(capture_fd_);
      capture_fd_ = -1;
    }

    if (capture_pid_ > 0) {
      const pid_t pid = capture_pid_;

      kill(pid, SIGTERM);

      int status = 0;

      for (int i = 0; i < 20; ++i) {
        const pid_t result =
          waitpid(
            pid,
            &status,
            WNOHANG);

        if (result == pid) {
          capture_pid_ = -1;
          return;
        }

        std::this_thread::sleep_for(
          std::chrono::milliseconds(25));
      }

      kill(pid, SIGKILL);

      waitpid(
        pid,
        &status,
        0);

      capture_pid_ = -1;
    }
  }

bool read_exact_frame(
    std::vector<uint8_t> & buffer)
  {
    size_t offset = 0;

    while (
      running_ &&
      rclcpp::ok() &&
      offset < buffer.size())
    {
      const ssize_t count =
        read(
          capture_fd_,
          buffer.data() + offset,
          buffer.size() - offset);

      if (count > 0) {
        offset +=
          static_cast<size_t>(count);

        continue;
      }

      if (count == 0) {
        RCLCPP_WARN(
          get_logger(),
          "parec stream closed");

        return false;
      }

      if (errno == EINTR) {
        continue;
      }

      RCLCPP_WARN(
        get_logger(),
        "parec read failed: %s",
        std::strerror(errno));

      return false;
    }

    return
      running_ &&
      rclcpp::ok() &&
      offset == buffer.size();
  }

void publish_frame(
    std::vector<uint8_t> && data)
  {
    AudioFrame msg;

    msg.header.stamp =
      now();

    msg.header.frame_id =
      frame_id_;

    msg.sample_rate =
      static_cast<uint32_t>(
        sample_rate_);

    msg.channels =
      static_cast<uint16_t>(
        channels_);

    msg.samples_per_channel =
      static_cast<uint32_t>(
        samples_per_frame_);

    msg.encoding =
      encoding_;

    msg.data =
      std::move(data);

    publisher_->publish(
      std::move(msg));

    ++frames_published_;
  }

void capture_loop()
  {
    while (
      running_ &&
      rclcpp::ok())
    {
      if (!start_capture_process()) {
        std::this_thread::sleep_for(
          std::chrono::milliseconds(
            reconnect_delay_ms_));

        continue;
      }

      std::vector<uint8_t>
        frame(frame_bytes_);

      while (
        running_ &&
        rclcpp::ok())
      {
        if (!read_exact_frame(frame)) {
          break;
        }

        publish_frame(
          std::vector<uint8_t>(
            frame.begin(),
            frame.end()));
      }

      stop_capture_process();

      if (
        running_ &&
        rclcpp::ok())
      {
        RCLCPP_WARN(
          get_logger(),
          "PC microphone capture disconnected; "
          "retrying in %d ms",
          reconnect_delay_ms_);

        std::this_thread::sleep_for(
          std::chrono::milliseconds(
            reconnect_delay_ms_));
      }
    }
  }

std::string source_device_;
  std::string encoding_;
  std::string frame_id_;
  std::string output_topic_;

  int sample_rate_{16000};
  int channels_{1};
  int samples_per_frame_{320};
  int reconnect_delay_ms_{1000};

  size_t frame_bytes_{640};

  std::atomic<bool> running_{false};

  std::thread capture_thread_;

  pid_t capture_pid_{-1};
  int capture_fd_{-1};

  uint64_t frames_published_{0};

  rclcpp::Publisher<AudioFrame>::SharedPtr
    publisher_;
};

int main(int argc, char * argv[])
{
  rclcpp::init(argc, argv);

  auto node =
    std::make_shared<
      PcMicrophoneDriver>();

  rclcpp::spin(node);

  rclcpp::shutdown();

  return 0;
}
CPP

echo
echo "===== 02. CREATE PC MICROPHONE CONFIG ====="

cat > src/humanoid_microphone/config/pc_microphone.yaml <<'YAML'
pc_microphone_driver:
  ros__parameters:

    # Windows microphone forwarded into WSLg.
    source_device: "RDPSource"

    # Canonical STT format.
    sample_rate: 16000
    channels: 1
    samples_per_frame: 320
    encoding: "S16_LE"

    # ROS metadata.
    frame_id: "pc_microphone"

    # Keep PC microphone separate from XVF3800 array topics.
    output_topic: "/pc_microphone/audio/asr"

    # Reconnect if WSLg/PulseAudio capture disappears.
    reconnect_delay_ms: 1000
YAML

echo
echo "===== 03. CREATE PC MICROPHONE LAUNCH FILE ====="

cat > src/humanoid_microphone/launch/pc_microphone.launch.py <<'PY'
import os

from ament_index_python.packages import get_package_share_directory

from launch import LaunchDescription
from launch_ros.actions import Node

def generate_launch_description():

    share_dir = get_package_share_directory(
        'humanoid_microphone'
    )

    config = os.path.join(
        share_dir,
        'config',
        'pc_microphone.yaml'
    )

    return LaunchDescription([
        Node(
            package='humanoid_microphone',
            executable='pc_microphone_driver',
            name='pc_microphone_driver',
            output='screen',
            parameters=[config],
        ),
    ])
PY

echo
echo "===== 04. PATCH CMAKE SAFELY ====="

python3 - <<'PY'
from pathlib import Path

path = Path(
    "src/humanoid_microphone/CMakeLists.txt"
)

text = path.read_text()

block = r'''

# =========================================================
# WinDevPC WSLg / PulseAudio PC microphone
# =========================================================

add_executable(
  pc_microphone_driver
  src/pc_microphone_driver.cpp
)

ament_target_dependencies(
  pc_microphone_driver
  rclcpp
  humanoid_audio_msgs
)

target_link_libraries(
  pc_microphone_driver
  Threads::Threads
)
'''

if "add_executable(\n  pc_microphone_driver" not in text:
    marker = (
        "# =========================================================\n"
        "# Install\n"
        "# ========================================================="
    )

    if marker not in text:
        raise RuntimeError(
            "CMake install marker not found; "
            "no changes made"
        )

    text = text.replace(
        marker,
        block + "\n" + marker,
        1
    )

if "    pc_microphone_driver\n" not in text:
    marker = (
        "    microphone_array_acceptance\n"
        "  DESTINATION"
    )

    if marker not in text:
        raise RuntimeError(
            "CMake target install list not found; "
            "manual review required"
        )

    text = text.replace(
        marker,
        "    microphone_array_acceptance\n"
        "    pc_microphone_driver\n"
        "  DESTINATION",
        1
    )

path.write_text(text)

print("CMakeLists.txt patched")
PY

echo
echo "===== 05. VERIFY SOURCE CHANGES ====="

grep -n -A25 -B5 \
  'pc_microphone_driver' \
  src/humanoid_microphone/CMakeLists.txt

echo
cat src/humanoid_microphone/config/pc_microphone.yaml

echo
sed -n '1,220p' \
  src/humanoid_microphone/launch/pc_microphone.launch.py

echo
echo "===== 06. BUILD ====="

source /opt/ros/humble/setup.bash

colcon build \
  --packages-select \
  humanoid_audio_msgs \
  humanoid_microphone \
  --symlink-install

BUILD_RC=$?

echo
echo "build_rc=$BUILD_RC"

echo
echo "===== 07. SOURCE RESULT ====="

if [ "$BUILD_RC" -eq 0 ]; then

    source install/setup.bash

    echo
    echo "===== EXECUTABLE ====="

    ros2 pkg executables humanoid_microphone | \
      grep pc_microphone_driver || true

    echo
    echo "===== INSTALLED CONFIG ====="

    ls -l \
      install/humanoid_microphone/share/humanoid_microphone/config/pc_microphone.yaml \
      2>/dev/null || true

    echo
    echo "===== INSTALLED LAUNCH ====="

    ls -l \
      install/humanoid_microphone/share/humanoid_microphone/launch/pc_microphone.launch.py \
      2>/dev/null || true

else

    echo
    echo "FAIL: humanoid_microphone build failed."
    echo "Do not proceed to runtime validation."

fi

echo
echo "============================================================"
echo " LAYER 02-06-PC.05 IMPLEMENTATION COMPLETE"
echo "============================================================"
```

### Expected build result

We want:

```text id="xarg10"
Summary:
  humanoid_audio_msgs finished
  humanoid_microphone finished

build_rc=0
```

and:

```text id="ivmxg9"
humanoid_microphone pc_microphone_driver
```

There is one minor source detail in my implementation worth explaining: I deliberately used a **specific child PID** for `parec`, rather than commands such as `pkill parec` or `pkill -f ...`. Therefore shutting down this node can only terminate the `parec` process that **this node created**; it cannot terminate your terminal or an unrelated audio process.

After the build passes, **do not start the old `microphone_array_supervisor` for this PC microphone**. Its current contract requires ASR + conference + 4-channel raw + DoA + VAD, which is specifically designed around the XVF3800. The audit confirms those five inputs are required by that supervisor. `Pasted text.txt`

The PC microphone currently has one purpose:

```text id="n6k1nv"
PC microphone
       ↓
/pc_microphone/audio/asr
       ↓
STT
```

That separation is preferable to fabricating fake conference/raw/DoA/VAD information from a normal PC microphone.

Once the build reports `build_rc=0`, the next section is **LAYER 02-06-PC.06 - LIVE ROS 2 PC MICROPHONE DRIVER VALIDATION**, where we will verify the node, topic type, 50-Hz publication rate, 320-sample frames, 640-byte payloads, timestamps, and live speech PCM before connecting the STT node.

## Prompt:
10/5/2026, 1:11:33 AM

member1@DESKTOP-IOVG473:~/robot_project/humanoid_robot/ros2_ws$ cd ..
member1@DESKTOP-IOVG473:~/robot_project/humanoid_robot$ code .
member1@DESKTOP-IOVG473:~/robot_project/humanoid_robot$ cd ~/robot_project/humanoid_robot/ros2_ws

source /opt/ros/humble/setup.bash
[ -f install/setup.bash ] && source install/setup.bash

export ROS_DOMAIN_ID=20
export ROS_LOCALHOST_ONLY=0

echo
echo "============================================================"
echo " PREVIOUS SECTION PASSED"
echo " LAYER 02-06-PC.04 — ROS 2 PC MICROPHONE DRIVER SOURCE AUDIT"
echo "============================================================"

echo
echo "============================================================"
echo " LAYER 02-06-PC.05 — PC MICROPHONE ROS 2 DRIVER IMPLEMENTATION"
echo "============================================================"

echo
echo "===== 01. CREATE PC MICROPHONE DRIVER ====="

cat > src/humanoid_microphone/src/pc_microphone_driver.cpp <<'CPP'
#include <cerrno>
#include <chrono>
#include <csignal>
#include <cstdint>
#include <cstring>
#include <memory>
#include <stdexcept>
#include <string>
#include <thread>
#include <vector>

#include <sys/types.h>
#include <sys/wait.h>
echo "============================================================"pc_microphone.launch.py \

============================================================
 PREVIOUS SECTION PASSED
 LAYER 02-06-PC.04 — ROS 2 PC MICROPHONE DRIVER SOURCE AUDIT
============================================================

============================================================
 LAYER 02-06-PC.05 — PC MICROPHONE ROS 2 DRIVER IMPLEMENTATION
============================================================

===== 01. CREATE PC MICROPHONE DRIVER =====

===== 02. CREATE PC MICROPHONE CONFIG =====

===== 03. CREATE PC MICROPHONE LAUNCH FILE =====

===== 04. PATCH CMAKE SAFELY =====
CMakeLists.txt patched

===== 05. VERIFY SOURCE CHANGES =====
158-# =========================================================
159-# WinDevPC WSLg / PulseAudio PC microphone
160-# =========================================================
161-
162-add_executable(
163:  pc_microphone_driver
164:  src/pc_microphone_driver.cpp
165-)
166-
167-ament_target_dependencies(
168:  pc_microphone_driver
169-  rclcpp
170-  humanoid_audio_msgs
171-)
172-
173-target_link_libraries(
174:  pc_microphone_driver
175-  Threads::Threads
176-)
177-
178-# =========================================================
179-# Install
180-# =========================================================
181-
182-install(
183-  TARGETS
184-    microphone_array_virtual_fixture
185-    microphone_array_broadcaster
186-    microphone_array_usb_control_probe
187-    microphone_array_supervisor
188-    microphone_array_acceptance
189:    pc_microphone_driver
190-  DESTINATION
191-    lib/${PROJECT_NAME}
192-)
193-
194-
195-install(
196-  DIRECTORY
197-    config
198-    launch
199-  DESTINATION
200-    share/${PROJECT_NAME}
201-)
202-
203-
204-ament_package()

pc_microphone_driver:
  ros__parameters:

    # Windows microphone forwarded into WSLg.
    source_device: "RDPSource"

    # Canonical STT format.
    sample_rate: 16000
    channels: 1
    samples_per_frame: 320
    encoding: "S16_LE"

    # ROS metadata.
    frame_id: "pc_microphone"

    # Keep PC microphone separate from XVF3800 array topics.
    output_topic: "/pc_microphone/audio/asr"

    # Reconnect if WSLg/PulseAudio capture disappears.
    reconnect_delay_ms: 1000

import os

from ament_index_python.packages import get_package_share_directory

from launch import LaunchDescription
from launch_ros.actions import Node

def generate_launch_description():

    share_dir = get_package_share_directory(
        'humanoid_microphone'
    )

    config = os.path.join(
        share_dir,
        'config',
        'pc_microphone.yaml'
    )

    return LaunchDescription([
        Node(
            package='humanoid_microphone',
            executable='pc_microphone_driver',
            name='pc_microphone_driver',
            output='screen',
            parameters=[config],
        ),
    ])

===== 06. BUILD =====
[44.109s] WARNING:colcon.colcon_core.package_selection:Some selected packages are already built in one or more underlay workspaces:
        'humanoid_audio_msgs' is in: /home/member1/robot_project/humanoid_robot/ros2_ws/install/humanoid_audio_msgs
If a package in a merged underlay workspace is overridden and it installs headers, then all packages in the overlay must sort their include directories by workspace order. Failure to do so may result in build failures or undefined behavior at run time.
If the overridden package is used by another package in any underlay, then the overriding package in the overlay must be API and ABI compatible or undefined behavior at run time may occur.

If you understand the risks and want to override a package anyways, add the following to the command line:
        --allow-overriding humanoid_audio_msgs

This may be promoted to an error in a future release of colcon-override-check.
Starting >>> humanoid_audio_msgs
--- stderr: humanoid_audio_msgs
failed to create symbolic link '/home/member1/robot_project/humanoid_robot/ros2_ws/build/humanoid_audio_msgs/ament_cmake_python/humanoid_audio_msgs/humanoid_audio_msgs' because existing path cannot be removed: Is a directory
gmake[2]: *** [CMakeFiles/ament_cmake_python_symlink_humanoid_audio_msgs.dir/build.make:70: CMakeFiles/ament_cmake_python_symlink_humanoid_audio_msgs] Error 1
gmake[1]: *** [CMakeFiles/Makefile2:440: CMakeFiles/ament_cmake_python_symlink_humanoid_audio_msgs.dir/all] Error 2
gmake[1]: *** Waiting for unfinished jobs....
gmake: *** [Makefile:146: all] Error 2
---
Failed   <<< humanoid_audio_msgs [17.0s, exited with code 2]

Summary: 0 packages finished [44.3s]
  1 package failed: humanoid_audio_msgs
  1 package had stderr output: humanoid_audio_msgs
  1 package not processed

build_rc=2

===== 07. SOURCE RESULT =====

FAIL: humanoid_microphone build failed.
Do not proceed to runtime validation.

============================================================
 LAYER 02-06-PC.05 IMPLEMENTATION COMPLETE
============================================================
member1@DESKTOP-IOVG473:~/robot_project/humanoid_robot/ros2_ws$

## Response:
10/5/2026, 1:11:45 AM · gpt-5-6-thinking

Your **previous passed section remains: LAYER 02-06-PC.04 — ROS 2 PC MICROPHONE DRIVER SOURCE AUDIT**.

**LAYER 02-06-PC.05 — PC MICROPHONE ROS 2 DRIVER IMPLEMENTATION has NOT passed yet.**

The source implementation itself was created successfully. The failure is from rebuilding `humanoid_audio_msgs`, not from `pc_microphone_driver.cpp`:

```text
failed to create symbolic link
.../build/humanoid_audio_msgs/ament_cmake_python/humanoid_audio_msgs/humanoid_audio_msgs
because existing path cannot be removed: Is a directory
```

You did **not modify `humanoid_audio_msgs`**, and it is already installed in the workspace. So there is no reason to rebuild it now.

Run only the `humanoid_microphone` build:

```bash
cd ~/robot_project/humanoid_robot/ros2_ws

source /opt/ros/humble/setup.bash
[ -f install/setup.bash ] && source install/setup.bash

export ROS_DOMAIN_ID=20
export ROS_LOCALHOST_ONLY=0

echo
echo "============================================================"
echo " PREVIOUS SECTION PASSED"
echo " LAYER 02-06-PC.04 — ROS 2 PC MICROPHONE DRIVER SOURCE AUDIT"
echo "============================================================"

echo
echo "============================================================"
echo " LAYER 02-06-PC.05 — PC MICROPHONE DRIVER BUILD RETRY"
echo "============================================================"

echo
echo "===== 01. VERIFY EXISTING AUDIO MESSAGE PACKAGE ====="

ros2 pkg prefix humanoid_audio_msgs || true

echo
echo "===== 02. VERIFY AUDIOFRAME INTERFACE ====="

ros2 interface show \
  humanoid_audio_msgs/msg/AudioFrame || true

echo
echo "===== 03. VERIFY NEW SOURCE ====="

ls -l \
  src/humanoid_microphone/src/pc_microphone_driver.cpp \
  src/humanoid_microphone/config/pc_microphone.yaml \
  src/humanoid_microphone/launch/pc_microphone.launch.py

echo
echo "===== 04. BUILD ONLY HUMANOID_MICROPHONE ====="

colcon build \
  --packages-select humanoid_microphone \
  --symlink-install

BUILD_RC=$?

echo
echo "build_rc=$BUILD_RC"

if [ "$BUILD_RC" -eq 0 ]; then

    echo
    echo "===== 05. SOURCE NEW BUILD ====="

    source install/setup.bash

    echo
    echo "===== 06. VERIFY EXECUTABLE ====="

    ros2 pkg executables humanoid_microphone | \
      grep pc_microphone_driver || true

    echo
    echo "===== 07. VERIFY INSTALLED LAUNCH ====="

    ls -l \
      install/humanoid_microphone/share/humanoid_microphone/launch/pc_microphone.launch.py \
      2>/dev/null || true

    echo
    echo "===== 08. VERIFY INSTALLED CONFIG ====="

    ls -l \
      install/humanoid_microphone/share/humanoid_microphone/config/pc_microphone.yaml \
      2>/dev/null || true

    echo
    echo "===== 09. CHECK ROS PACKAGE PREFIX ====="

    ros2 pkg prefix humanoid_microphone || true

    echo
    echo "============================================================"
    echo " LAYER 02-06-PC.05 BUILD RETRY COMPLETE"
    echo " Expected status: PASS"
    echo "============================================================"

else

    echo
    echo "============================================================"
    echo " LAYER 02-06-PC.05 BUILD RETRY FAILED"
    echo " Do not start the driver yet."
    echo "============================================================"

fi
```

### Why this is the correct fix

Your dependency already exists:

```text
install/humanoid_audio_msgs
```

and `humanoid_microphone` merely consumes:

```cpp
#include "humanoid_audio_msgs/msg/audio_frame.hpp"
```

Therefore the correct dependency path is:

```text
already-built humanoid_audio_msgs
              ↓
       humanoid_microphone
              ↓
      pc_microphone_driver
```

There is no need to regenerate `AudioFrame.msg`.

The `colcon` warning about overriding `humanoid_audio_msgs` occurred because the command asked it to rebuild a package that was already sourced from the same workspace. The actual fatal error was an old build artifact colliding with `ament_cmake_python`'s desired symlink.

### Expected PASS

You should get something similar to:

```text
Starting >>> humanoid_microphone
Finished <<< humanoid_microphone

Summary: 1 package finished
build_rc=0
```

followed by:

```text
humanoid_microphone pc_microphone_driver
```

If this succeeds, **LAYER 02-06-PC.05 — PC MICROPHONE ROS 2 DRIVER IMPLEMENTATION will PASS**, and we can immediately proceed to **LAYER 02-06-PC.06 — LIVE ROS 2 PC MICROPHONE DRIVER VALIDATION**.

Do not delete or clean `humanoid_audio_msgs` yet; there is no reason to disturb the already-working message package unless the microphone-only build reveals an actual dependency problem.

## Prompt:
10/5/2026, 1:14:37 AM

member1@DESKTOP-IOVG473:~/robot_project/booster_t2$ cd ~/robot_project/humanoid_robot/ros2_ws

source /opt/ros/humble/setup.bash
[ -f install/setup.bash ] && source install/setup.bash

export ROS_DOMAIN_ID=20
export ROS_LOCALHOST_ONLY=0

echo
echo "============================================================"
echo " PREVIOUS SECTION PASSED"
echo " LAYER 02-06-PC.04 — ROS 2 PC MICROPHONE DRIVER SOURCE AUDIT"
echo "============================================================"

echo
echo "============================================================"
echo " LAYER 02-06-PC.05 — PC MICROPHONE DRIVER BUILD RETRY"
echo "============================================================"

echo
echo "===== 01. VERIFY EXISTING AUDIO MESSAGE PACKAGE ====="

ros2 pkg prefix humanoid_audio_msgs || true

echo
echo "===== 02. VERIFY AUDIOFRAME INTERFACE ====="

ros2 interface show \
  humanoid_audio_msgs/msg/AudioFrame || true

echo
echo "===== 03. VERIFY NEW SOURCE ====="

ls -l \
  src/humanoid_microphone/src/pc_microphone_driver.cpp \
  src/humanoid_microphone/config/pc_microphone.yaml \
  src/humanoid_microphone/launch/pc_microphone.launch.py

echo
echo "===== 04. BUILD ONLY HUMANOID_MICROPHONE ====="

colcon build \
  --packages-select humanoid_microphone \
fi  echo "============================================================"icrophone.yaml \.py \

============================================================
 PREVIOUS SECTION PASSED
 LAYER 02-06-PC.04 — ROS 2 PC MICROPHONE DRIVER SOURCE AUDIT
============================================================

============================================================
 LAYER 02-06-PC.05 — PC MICROPHONE DRIVER BUILD RETRY
============================================================

===== 01. VERIFY EXISTING AUDIO MESSAGE PACKAGE =====
/home/member1/robot_project/humanoid_robot/ros2_ws/install/humanoid_audio_msgs

===== 02. VERIFY AUDIOFRAME INTERFACE =====
std_msgs/Header header
        builtin_interfaces/Time stamp
                int32 sec
                uint32 nanosec
        string frame_id

uint32 sample_rate
uint16 channels
uint32 samples_per_channel
string encoding

uint8[] data

===== 03. VERIFY NEW SOURCE =====
-rw-r--r-- 1 member1 member1  480 Oct  5 01:09 src/humanoid_microphone/config/pc_microphone.yaml
-rw-r--r-- 1 member1 member1  629 Oct  5 01:09 src/humanoid_microphone/launch/pc_microphone.launch.py
-rw-r--r-- 1 member1 member1 8190 Oct  5 01:09 src/humanoid_microphone/src/pc_microphone_driver.cpp

===== 04. BUILD ONLY HUMANOID_MICROPHONE =====
Starting >>> humanoid_microphone
Finished <<< humanoid_microphone [15.9s]

Summary: 1 package finished [16.4s]

build_rc=0

===== 05. SOURCE NEW BUILD =====

===== 06. VERIFY EXECUTABLE =====
humanoid_microphone pc_microphone_driver

===== 07. VERIFY INSTALLED LAUNCH =====
lrwxrwxrwx 1 member1 member1 105 Oct  5 01:14 install/humanoid_microphone/share/humanoid_microphone/launch/pc_microphone.launch.py -> /home/member1/robot_project/humanoid_robot/ros2_ws/src/humanoid_microphone/launch/pc_microphone.launch.py

===== 08. VERIFY INSTALLED CONFIG =====
lrwxrwxrwx 1 member1 member1 100 Oct  5 01:14 install/humanoid_microphone/share/humanoid_microphone/config/pc_microphone.yaml -> /home/member1/robot_project/humanoid_robot/ros2_ws/src/humanoid_microphone/config/pc_microphone.yaml

===== 09. CHECK ROS PACKAGE PREFIX =====
/home/member1/robot_project/humanoid_robot/ros2_ws/install/humanoid_microphone

============================================================
 LAYER 02-06-PC.05 BUILD RETRY COMPLETE
 Expected status: PASS
============================================================
member1@DESKTOP-IOVG473:~/robot_project/humanoid_robot/ros2_ws$

## Response:
10/5/2026, 1:14:40 AM · gpt-5-6-thinking

**Previous section passed: LAYER 02-06-PC.05 - PC MICROPHONE ROS 2 DRIVER IMPLEMENTATION.**

Your result is clean:

```text
humanoid_microphone build     PASS
build_rc                      0
pc_microphone_driver          installed
pc_microphone.launch.py       installed
pc_microphone.yaml            installed
package prefix                correct
```

So we can now move to the live runtime test.

## LAYER 02-06-PC.06 - LIVE ROS 2 PC MICROPHONE DRIVER VALIDATION

This section will verify:

```text
node exists
topic exists
type = humanoid_audio_msgs/msg/AudioFrame
rate ≈ 50 Hz
sample_rate = 16000
channels = 1
samples_per_channel = 320
encoding = S16_LE
payload = 640 bytes
timestamps advance
audio data is non-zero
```

Open **Terminal 1** and run the driver:

```bash
cd ~/robot_project/humanoid_robot/ros2_ws

source /opt/ros/humble/setup.bash
source install/setup.bash

export ROS_DOMAIN_ID=20
export ROS_LOCALHOST_ONLY=0

echo
echo "============================================================"
echo " PREVIOUS SECTION PASSED"
echo " LAYER 02-06-PC.05 - PC MICROPHONE ROS 2 DRIVER IMPLEMENTATION"
echo "============================================================"

echo
echo "============================================================"
echo " LAYER 02-06-PC.06 - LIVE PC MICROPHONE DRIVER"
echo "============================================================"

ros2 launch humanoid_microphone pc_microphone.launch.py
```

Leave Terminal 1 running.

Then open **Terminal 2** and run this validation:

```bash
cd ~/robot_project/humanoid_robot/ros2_ws

source /opt/ros/humble/setup.bash
source install/setup.bash

export ROS_DOMAIN_ID=20
export ROS_LOCALHOST_ONLY=0

echo
echo "============================================================"
echo " LAYER 02-06-PC.06 - LIVE ROS 2 PC MICROPHONE VALIDATION"
echo "============================================================"

echo
echo "===== 01. NODE ====="

ros2 node list | \
grep -E '^/pc_microphone_driver$' || true

echo
echo "===== 02. TOPIC ====="

ros2 topic list | \
grep -E '^/pc_microphone/audio/asr$' || true

echo
echo "===== 03. TOPIC TYPE ====="

ros2 topic type \
  /pc_microphone/audio/asr || true

echo
echo "===== 04. TOPIC INFO ====="

ros2 topic info \
  /pc_microphone/audio/asr \
  --verbose || true

echo
echo "===== 05. ONE FRAME ====="

timeout 5 ros2 topic echo \
  /pc_microphone/audio/asr \
  humanoid_audio_msgs/msg/AudioFrame \
  --once || true

echo
echo "===== 06. TOPIC RATE ====="

timeout 6 ros2 topic hz \
  /pc_microphone/audio/asr || true

echo
echo "===== 07. PROGRAMMATIC FRAME CONTRACT ====="

python3 - <<'PY'
import math
import rclpy

from rclpy.node import Node
from humanoid_audio_msgs.msg import AudioFrame

class Checker(Node):

    def __init__(self):
        super().__init__('pc_microphone_frame_checker')

        self.count = 0
        self.first_stamp_ns = None
        self.last_stamp_ns = None
        self.failures = []

        self.sub = self.create_subscription(
            AudioFrame,
            '/pc_microphone/audio/asr',
            self.callback,
            10
        )

    def callback(self, msg):

        self.count += 1

        stamp_ns = (
            int(msg.header.stamp.sec) * 1_000_000_000 +
            int(msg.header.stamp.nanosec)
        )

        if self.first_stamp_ns is None:
            self.first_stamp_ns = stamp_ns

        if self.last_stamp_ns is not None:
            if stamp_ns <= self.last_stamp_ns:
                self.failures.append(
                    'timestamp is not monotonic'
                )

        self.last_stamp_ns = stamp_ns

        if msg.sample_rate != 16000:
            self.failures.append(
                f'sample_rate={msg.sample_rate}'
            )

        if msg.channels != 1:
            self.failures.append(
                f'channels={msg.channels}'
            )

        if msg.samples_per_channel != 320:
            self.failures.append(
                f'samples_per_channel='
                f'{msg.samples_per_channel}'
            )

        if msg.encoding != 'S16_LE':
            self.failures.append(
                f'encoding={msg.encoding}'
            )

        if len(msg.data) != 640:
            self.failures.append(
                f'payload_bytes={len(msg.data)}'
            )

rclpy.init()

node = Checker()

deadline_ns = (
    node.get_clock().now().nanoseconds +
    3_000_000_000
)

while (
    rclpy.ok()
    and node.get_clock().now().nanoseconds <
        deadline_ns
    and node.count < 100
):
    rclpy.spin_once(
        node,
        timeout_sec=0.1
    )

print("frames_received =", node.count)

if node.count > 1:
    elapsed = (
        node.last_stamp_ns -
        node.first_stamp_ns
    ) / 1e9

    rate = (
        (node.count - 1) / elapsed
        if elapsed > 0 else 0.0
    )

    print(
        "timestamp_rate_hz =",
        round(rate, 2)
    )
else:
    print(
        "timestamp_rate_hz = unavailable"
    )

if node.failures:
    print("CONTRACT = FAIL")

    for item in sorted(set(node.failures)):
        print(" -", item)

else:
    if node.count >= 20:
        print("CONTRACT = PASS")
    else:
        print(
            "CONTRACT = FAIL: "
            "insufficient frames"
        )

node.destroy_node()

rclpy.shutdown()
PY

echo
echo "===== 08. LIVE PCM SIGNAL TEST ====="
echo "Speak into the PC microphone now."

python3 - <<'PY'
import array
import math
import rclpy
import time

from rclpy.node import Node
from humanoid_audio_msgs.msg import AudioFrame

class SignalChecker(Node):

    def __init__(self):
        super().__init__(
            'pc_microphone_signal_checker'
        )

        self.frames = 0
        self.samples = []
        self.start = time.monotonic()

        self.sub = self.create_subscription(
            AudioFrame,
            '/pc_microphone/audio/asr',
            self.callback,
            10
        )

    def callback(self, msg):

        if msg.encoding != 'S16_LE':
            return

        data = bytes(msg.data)

        usable = len(data) - (
            len(data) % 2
        )

        values = array.array('h')

        values.frombytes(
            data[:usable]
        )

        self.samples.extend(
            int(x) for x in values
        )

        self.frames += 1

rclpy.init()

node = SignalChecker()

deadline = time.monotonic() + 3.0

while (
    rclpy.ok()
    and time.monotonic() < deadline
):
    rclpy.spin_once(
        node,
        timeout_sec=0.1
    )

print("frames =", node.frames)
print("samples =", len(node.samples))

if node.samples:

    nonzero = sum(
        1
        for x in node.samples
        if x != 0
    )

    peak = max(
        abs(x)
        for x in node.samples
    )

    rms = math.sqrt(
        sum(
            float(x) * float(x)
            for x in node.samples
        ) /
        len(node.samples)
    )

    print(
        "nonzero_samples =",
        nonzero
    )

    print(
        "peak =",
        peak
    )

    print(
        "rms =",
        round(rms, 2)
    )

    if (
        nonzero > 0
        and peak > 0
        and rms > 0
    ):
        print(
            "LIVE_PCM = PASS"
        )
    else:
        print(
            "LIVE_PCM = FAIL"
        )

else:
    print(
        "LIVE_PCM = FAIL: no samples"
    )

node.destroy_node()

rclpy.shutdown()
PY

echo
echo "===== 09. ACTIVE PAREC PROCESS ====="

pgrep -a parec || true

echo
echo "===== 10. WSLg SOURCE STATE ====="

pactl list short sources

echo
echo "============================================================"
echo " LAYER 02-06-PC.06 VALIDATION COMPLETE"
echo "============================================================"
```

While **section 08** runs, speak clearly into the PC microphone.

### PASS criteria

You should see approximately:

```text
/pc_microphone_driver

/pc_microphone/audio/asr

humanoid_audio_msgs/msg/AudioFrame
```

The message should contain:

```text
sample_rate: 16000
channels: 1
samples_per_channel: 320
encoding: S16_LE
data: [...]
```

And the important validation lines should be:

```text
frames_received = ...
timestamp_rate_hz = approximately 50
CONTRACT = PASS

LIVE_PCM = PASS
```

`ros2 topic hz` does not have to be exactly `50.000 Hz`; normal scheduler and DDS jitter is acceptable.

When finished, stop **Terminal 1 with `Ctrl+C`**. Do not use a broad process-kill command.

If this passes, the next section is:

**LAYER 02-06-PC.07 - PC MICROPHONE DRIVER RECONNECT / SHUTDOWN / FAULT VALIDATION**

After that, we can connect `/pc_microphone/audio/asr` directly to the STT layer.

## Prompt:
10/5/2026, 1:18:06 AM

member1@DESKTOP-IOVG473:~$ cd ~/robot_project/humanoid_robot/ros2_ws

source /opt/ros/humble/setup.bash
source install/setup.bash

export ROS_DOMAIN_ID=20
export ROS_LOCALHOST_ONLY=0

echo
echo "============================================================"
echo " LAYER 02-06-PC.06 — LIVE ROS 2 PC MICROPHONE VALIDATION"
echo "============================================================"

echo
echo "===== 01. NODE ====="

ros2 node list | \
grep -E '^/pc_microphone_driver$' || true

echo
echo "===== 02. TOPIC ====="

ros2 topic list | \
grep -E '^/pc_microphone/audio/asr$' || true

echo
echo "===== 03. TOPIC TYPE ====="

ros2 topic type \
  /pc_microphone/audio/asr || true

echo
echo "===== 04. TOPIC INFO ====="

ros2 topic info \
  /pc_microphone/audio/asr \
  --verbose || true

echo
echo "===== 05. ONE FRAME ====="

timeout 5 ros2 topic echo \
  /pc_microphone/audio/asr \
  humanoid_audio_msgs/msg/AudioFrame \
  --once || true

echo
echo "============================================================"

============================================================
 LAYER 02-06-PC.06 — LIVE ROS 2 PC MICROPHONE VALIDATION
============================================================

===== 01. NODE =====
/pc_microphone_driver

===== 02. TOPIC =====
/pc_microphone/audio/asr

===== 03. TOPIC TYPE =====
humanoid_audio_msgs/msg/AudioFrame

===== 04. TOPIC INFO =====
Type: humanoid_audio_msgs/msg/AudioFrame

Publisher count: 1

Node name: pc_microphone_driver
Node namespace: /
Topic type: humanoid_audio_msgs/msg/AudioFrame
Endpoint type: PUBLISHER
GID: 01.0f.88.23.80.10.d0.5d.00.00.00.00.00.00.12.03.00.00.00.00.00.00.00.00
QoS profile:
  Reliability: BEST_EFFORT
  History (Depth): UNKNOWN
  Durability: VOLATILE
  Lifespan: Infinite
  Deadline: Infinite
  Liveliness: AUTOMATIC
  Liveliness lease duration: Infinite

Subscription count: 0

===== 05. ONE FRAME =====
header:
  stamp:
    sec: 1791188225
    nanosec: 299282124
  frame_id: pc_microphone
sample_rate: 16000
channels: 1
samples_per_channel: 320
encoding: S16_LE
data:
- 252
- 255
- 230
- 255
- 239
- 255
- 2
- 0
- 6
- 0
- 254
- 255
- 9
- 0
- 23
- 0
- 9
- 0
- 252
- 255
- 6
- 0
- 7
- 0
- 246
- 255
- 250
- 255
- 9
- 0
- 12
- 0
- 5
- 0
- 251
- 255
- 14
- 0
- 13
- 0
- 239
- 255
- 255
- 255
- 16
- 0
- 253
- 255
- 250
- 255
- 4
- 0
- 4
- 0
- 253
- 255
- 243
- 255
- 247
- 255
- 6
- 0
- 247
- 255
- 226
- 255
- 240
- 255
- 239
- 255
- 227
- 255
- 237
- 255
- 249
- 255
- 250
- 255
- 236
- 255
- 236
- 255
- 246
- 255
- 228
- 255
- 218
- 255
- 239
- 255
- 250
- 255
- 245
- 255
- 249
- 255
- 254
- 255
- 250
- 255
- 234
- 255
- 228
- 255
- 238
- 255
- 236
- 255
- 237
- 255
- 251
- 255
- 254
- 255
- 242
- 255
- 230
- 255
- 234
- 255
- 235
- 255
- 226
- 255
- 233
- 255
- 247
- 255
- '...'
---

===== 06. TOPIC RATE =====
average rate: 50.118
        min: 0.017s max: 0.023s std dev: 0.00093s window: 52
average rate: 50.100
        min: 0.017s max: 0.023s std dev: 0.00087s window: 103
average rate: 50.093
        min: 0.017s max: 0.023s std dev: 0.00083s window: 154
average rate: 50.106
        min: 0.017s max: 0.023s std dev: 0.00079s window: 205

===== 07. PROGRAMMATIC FRAME CONTRACT =====
[WARN] [1791188232.494761638] [pc_microphone_frame_checker]: New publisher discovered on topic '/pc_microphone/audio/asr', offering incompatible QoS. No messages will be received from it. Last incompatible policy: RELIABILITY
frames_received = 0
timestamp_rate_hz = unavailable
CONTRACT = FAIL: insufficient frames

===== 08. LIVE PCM SIGNAL TEST =====
Speak into the PC microphone now.
[WARN] [1791188236.188368059] [pc_microphone_signal_checker]: New publisher discovered on topic '/pc_microphone/audio/asr', offering incompatible QoS. No messages will be received from it. Last incompatible policy: RELIABILITY
frames = 0
samples = 0
LIVE_PCM = FAIL: no samples

===== 09. ACTIVE PAREC PROCESS =====
4237 parec --device=RDPSource --format=s16le --rate=16000 --channels=1

===== 10. WSLg SOURCE STATE =====
1       RDPSink.monitor module-rdp-sink.c       s16le 2ch 44100Hz       SUSPENDED
2       RDPSource       module-rdp-source.c     s16le 1ch 44100Hz       RUNNING

============================================================
 LAYER 02-06-PC.06 VALIDATION COMPLETE
============================================================
member1@DESKTOP-IOVG473:~/robot_project/humanoid_robot/ros2_ws$

## Response:
10/5/2026, 1:18:16 AM · gpt-5-6-thinking

**Previous section passed: LAYER 02-06-PC.05 - PC MICROPHONE ROS 2 DRIVER IMPLEMENTATION.**

**LAYER 02-06-PC.06 is not a driver failure.** The driver itself is working correctly. The only failure is in the two Python validation subscribers because they used the default ROS 2 reliable QoS, while your microphone publisher correctly uses `SensorDataQoS()` / `BEST_EFFORT`.

Your runtime evidence is already strong:

```text
Node                    /pc_microphone_driver
Topic                   /pc_microphone/audio/asr
Type                    humanoid_audio_msgs/msg/AudioFrame
Publisher count         1
Reliability             BEST_EFFORT
sample_rate             16000
channels                1
samples_per_channel     320
encoding                S16_LE
rate                    ~50.1 Hz
parec                   running
RDPSource               RUNNING
```

The exact error tells us the checker is wrong:

```text
offering incompatible QoS
Last incompatible policy: RELIABILITY
```

So **do not modify `pc_microphone_driver.cpp`**. We only need to correct the validation subscriber.

## LAYER 02-06-PC.06A - CORRECTED SENSOR QoS VALIDATION

Run this in Terminal 2 while the driver remains running in Terminal 1:

```bash
cd ~/robot_project/humanoid_robot/ros2_ws

source /opt/ros/humble/setup.bash
source install/setup.bash

export ROS_DOMAIN_ID=20
export ROS_LOCALHOST_ONLY=0

echo
echo "============================================================"
echo " PREVIOUS SECTION PASSED"
echo " LAYER 02-06-PC.05 - PC MICROPHONE ROS 2 DRIVER IMPLEMENTATION"
echo "============================================================"

echo
echo "============================================================"
echo " LAYER 02-06-PC.06A - CORRECTED SENSOR QoS VALIDATION"
echo "============================================================"

echo
echo "===== 01. VERIFY PUBLISHER QoS ====="

ros2 topic info \
  /pc_microphone/audio/asr \
  --verbose

echo
echo "===== 02. FRAME CONTRACT WITH SENSOR QoS ====="

python3 - <<'PY'
import rclpy

from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from humanoid_audio_msgs.msg import AudioFrame

class Checker(Node):

    def __init__(self):
        super().__init__(
            'pc_microphone_frame_checker'
        )

        self.count = 0
        self.first_stamp_ns = None
        self.last_stamp_ns = None
        self.failures = []

        self.sub = self.create_subscription(
            AudioFrame,
            '/pc_microphone/audio/asr',
            self.callback,
            qos_profile_sensor_data
        )

    def callback(self, msg):

        self.count += 1

        stamp_ns = (
            int(msg.header.stamp.sec) *
            1_000_000_000 +
            int(msg.header.stamp.nanosec)
        )

        if self.first_stamp_ns is None:
            self.first_stamp_ns = stamp_ns

        if self.last_stamp_ns is not None:
            if stamp_ns <= self.last_stamp_ns:
                self.failures.append(
                    'timestamp_not_monotonic'
                )

        self.last_stamp_ns = stamp_ns

        if msg.header.frame_id != 'pc_microphone':
            self.failures.append(
                f'frame_id={msg.header.frame_id}'
            )

        if msg.sample_rate != 16000:
            self.failures.append(
                f'sample_rate={msg.sample_rate}'
            )

        if msg.channels != 1:
            self.failures.append(
                f'channels={msg.channels}'
            )

        if msg.samples_per_channel != 320:
            self.failures.append(
                f'samples_per_channel='
                f'{msg.samples_per_channel}'
            )

        if msg.encoding != 'S16_LE':
            self.failures.append(
                f'encoding={msg.encoding}'
            )

        if len(msg.data) != 640:
            self.failures.append(
                f'payload_bytes={len(msg.data)}'
            )

rclpy.init()

node = Checker()

deadline_ns = (
    node.get_clock().now().nanoseconds +
    3_000_000_000
)

while (
    rclpy.ok()
    and
    node.get_clock().now().nanoseconds <
    deadline_ns
    and
    node.count < 100
):
    rclpy.spin_once(
        node,
        timeout_sec=0.1
    )

print("frames_received =", node.count)

if node.count > 1:

    elapsed = (
        node.last_stamp_ns -
        node.first_stamp_ns
    ) / 1e9

    rate = (
        (node.count - 1) / elapsed
        if elapsed > 0.0
        else 0.0
    )

    print(
        "timestamp_rate_hz =",
        round(rate, 3)
    )

else:
    rate = 0.0
    print(
        "timestamp_rate_hz = unavailable"
    )

if node.count < 20:
    node.failures.append(
        'insufficient_frames'
    )

if node.count > 1:
    if not (40.0 <= rate <= 60.0):
        node.failures.append(
            f'rate_out_of_range={rate:.3f}'
        )

print()

if node.failures:
    print("CONTRACT = FAIL")

    for item in sorted(
        set(node.failures)
    ):
        print(" -", item)

else:
    print("CONTRACT = PASS")

node.destroy_node()
rclpy.shutdown()
PY

echo
echo "===== 03. LIVE PCM SIGNAL TEST WITH SENSOR QoS ====="
echo "Speak clearly into the PC microphone for about 3 seconds."

python3 - <<'PY'
import array
import math
import time

import rclpy

from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from humanoid_audio_msgs.msg import AudioFrame

class SignalChecker(Node):

    def __init__(self):
        super().__init__(
            'pc_microphone_signal_checker'
        )

        self.frames = 0
        self.samples = []

        self.sub = self.create_subscription(
            AudioFrame,
            '/pc_microphone/audio/asr',
            self.callback,
            qos_profile_sensor_data
        )

    def callback(self, msg):

        if msg.encoding != 'S16_LE':
            return

        data = bytes(msg.data)

        usable = (
            len(data) -
            (len(data) % 2)
        )

        values = array.array('h')

        values.frombytes(
            data[:usable]
        )

        self.samples.extend(
            int(x)
            for x in values
        )

        self.frames += 1

rclpy.init()

node = SignalChecker()

deadline = (
    time.monotonic() + 3.0
)

while (
    rclpy.ok()
    and
    time.monotonic() < deadline
):
    rclpy.spin_once(
        node,
        timeout_sec=0.1
    )

print(
    "frames =",
    node.frames
)

print(
    "samples =",
    len(node.samples)
)

if node.samples:

    nonzero = sum(
        1
        for x in node.samples
        if x != 0
    )

    peak = max(
        abs(int(x))
        for x in node.samples
    )

    rms = math.sqrt(
        sum(
            float(x) * float(x)
            for x in node.samples
        ) /
        len(node.samples)
    )

    print(
        "nonzero_samples =",
        nonzero
    )

    print(
        "peak =",
        peak
    )

    print(
        "rms =",
        round(rms, 2)
    )

    print()

    if (
        node.frames >= 20
        and
        nonzero > 0
        and
        peak > 0
        and
        rms > 0.0
    ):
        print(
            "LIVE_PCM = PASS"
        )
    else:
        print(
            "LIVE_PCM = FAIL"
        )

else:
    print(
        "LIVE_PCM = FAIL: no samples"
    )

node.destroy_node()
rclpy.shutdown()
PY

echo
echo "===== 04. FINAL TOPIC RATE ====="

timeout 5 ros2 topic hz \
  /pc_microphone/audio/asr || true

echo
echo "===== 05. CAPTURE PROCESS ====="

pgrep -a parec || true

echo
echo "===== 06. PULSE SOURCE ====="

pactl list short sources

echo
echo "============================================================"
echo " LAYER 02-06-PC.06A VALIDATION COMPLETE"
echo "============================================================"
```

The expected result is now:

```text
frames_received = about 100
timestamp_rate_hz = about 50
CONTRACT = PASS

frames = about 150
samples = about 48000
nonzero_samples > 0
peak > 0
rms > 0
LIVE_PCM = PASS
```

Your driver already demonstrated the correct topic format and a stable ~50.1 Hz stream, so I expect this corrected test to pass.

The QoS relationship should remain:

```text
pc_microphone_driver
    Publisher:
    SensorDataQoS
    BEST_EFFORT
          │
          ▼
STT subscriber
    SensorDataQoS
    BEST_EFFORT
```

That is appropriate for live microphone frames: if one real-time frame is lost, we generally don't want DDS reliability retransmissions creating an expanding audio backlog.

If **02-06-PC.06A** passes, then we can mark the whole **LAYER 02-06-PC.06 - LIVE ROS 2 PC MICROPHONE DRIVER VALIDATION** as PASS and continue to **LAYER 02-06-PC.07 - DRIVER DISCONNECT, RECONNECT, AND CLEAN SHUTDOWN VALIDATION**.

## Prompt:
10/5/2026, 1:19:15 AM

tell me the XVF's node name and topic name

## Response:
10/5/2026, 1:19:19 AM · gpt-5-6-thinking

For the existing **ReSpeaker XVF3800** path in `humanoid_microphone`, the main ROS 2 node is:

```text
/microphone_array_broadcaster
```

The related supervisor/control nodes are:

```text
/microphone_array_supervisor
/microphone_array_usb_control_probe
```

Your XVF3800 publishes these main topics:

```text
/microphone_array/audio/conference
/microphone_array/audio/asr
/microphone_array/audio/raw
/microphone_array/doa
/microphone_array/vad
```

The important STT topic is:

```text
/microphone_array/audio/asr
```

The existing broadcaster explicitly creates those publishers in the source. `Pasted text.txt`

The supervisor listens to the same topics and exposes:

```text
/microphone/get_status
```

as the microphone status service. `Pasted text.txt`

So the two microphone paths are now:

```text
XVF3800 / Jetson
    /microphone_array_broadcaster
        └── /microphone_array/audio/asr

PC microphone / WinDevPC
    /pc_microphone_driver
        └── /pc_microphone/audio/asr
```

That separation is correct and avoids topic conflicts.

## Prompt:
10/5/2026, 1:21:13 AM

then STT 's subscribe topic is confilc

## Response:
10/5/2026, 1:21:28 AM · gpt-5-6-thinking

Yes - **if your STT node is hard-coded to subscribe to only one microphone topic, we need to resolve that architecture now.**

Currently you have two valid ASR audio sources:

```text
Jetson / XVF3800
/microphone_array/audio/asr

WinDevPC / PC microphone
/pc_microphone/audio/asr
```

The XVF3800 ASR topic is already part of the existing microphone-array contract. `Pasted text.txt`

The clean design is **not** to make both microphones publish the same topic. Instead, give the STT layer one canonical input:

```text
XVF3800
/microphone_array/audio/asr
          │
          ├──────────────┐
                         ▼
                   audio source selector
                         │
PC microphone            │
/pc_microphone/audio/asr ┘
                         │
                         ▼
                /stt/audio/input
                         │
                         ▼
                      STT node
                         │
                         ▼
                /speech/transcript
```

So I recommend this final contract:

```text
INPUT SOURCES

XVF3800:
    /microphone_array/audio/asr

PC microphone:
    /pc_microphone/audio/asr

CANONICAL STT INPUT:

    /stt/audio/input

STT OUTPUT:

    /speech/transcript
```

Only **one selected microphone** should be forwarded to `/stt/audio/input` at a time.

For example:

```text
microphone_source = "xvf3800"

    /microphone_array/audio/asr
                ↓
         /stt/audio/input

microphone_source = "pc"

    /pc_microphone/audio/asr
                ↓
         /stt/audio/input
```

This is better than making STT directly subscribe to both because it keeps STT independent of hardware.

It also gives you a clean future architecture:

```text
              ┌─ XVF3800 / Jetson
              │
              ├─ PC microphone
              │
              ├─ USB microphone
              │
              └─ Bluetooth microphone
                       ↓
              microphone selector
                       ↓
                /stt/audio/input
                       ↓
                     STT
```

And importantly, **do not change the XVF3800 topic**. It is already used by your existing supervisor, which expects `/microphone_array/audio/asr`. `Pasted text.txt`

So I would slightly revise our PC development roadmap:

```text
02-06-PC.06   Validate PC microphone ROS stream
02-06-PC.07   PC microphone reconnect/shutdown
02-06-PC.08   Microphone source selector
02-06-PC.09   Canonical /stt/audio/input validation
02-06-PC.10   STT integration
```

The selector should use `humanoid_audio_msgs/msg/AudioFrame` end-to-end, because both your existing XVF3800 path and new PC path already use that exact message contract. `Pasted text.txt`

So yes: **you caught an important architecture issue.** We should add the selector before integrating STT.

## Prompt:
10/5/2026, 1:24:49 AM

tell me audio source selector

## Response:
10/5/2026, 1:24:56 AM · gpt-5-6-thinking

An **audio source selector** is a small ROS 2 node that sits between your microphones and the STT node.

Its job is simple:

```text
XVF3800 ASR audio ─────────┐
                          │
                          ▼
                    AUDIO SELECTOR
                          │
PC microphone ASR ────────┘
                          │
                          ▼
                  /stt/audio/input
                          │
                          ▼
                        STT
```

For your project, I recommend:

```text
Node:
/audio_source_selector

Inputs:
/microphone_array/audio/asr     ← XVF3800
/pc_microphone/audio/asr        ← PC microphone

Output:
/stt/audio/input

Message type:
humanoid_audio_msgs/msg/AudioFrame
```

The important point is that the selector subscribes to **both**, but republishes frames from **only one selected source**.

For example, when configured as:

```text
selected_source = "xvf3800"
```

the data path is:

```text
/microphone_array/audio/asr
             ↓
    /audio_source_selector
             ↓
      /stt/audio/input
             ↓
            STT
```

and PC microphone frames are ignored.

When configured as:

```text
selected_source = "pc"
```

the path becomes:

```text
/pc_microphone/audio/asr
             ↓
    /audio_source_selector
             ↓
      /stt/audio/input
             ↓
            STT
```

The XVF3800 continues publishing normally, but its frames are ignored by the selector.

This is especially clean in your project because both microphone ASR streams already use the same format:

```text
humanoid_audio_msgs/msg/AudioFrame

sample_rate:          16000
channels:             1
samples_per_channel:  320
encoding:             S16_LE
data:                 640 bytes
```

Your existing `AudioFrame` definition carries exactly those fields. `Pasted text.txt` And the XVF3800 supervisor already expects its ASR stream to be 16 kHz, mono, 320 samples/frame, and approximately 50 Hz. `Pasted text.txt`

So the selector does **not** need to convert audio. It is basically a controlled ROS relay.

I would implement three selector modes:

```text
selected_source = "xvf3800"
selected_source = "pc"
selected_source = "none"
```

`none` is useful because it lets you intentionally disconnect STT input without stopping either microphone driver.

The complete architecture would become:

```text
                 HUMANOID AUDIO ARCHITECTURE

        Jetson                            WinDevPC
          │                                  │
          │                                  │
     XVF3800                              PC Mic
          │                                  │
          ▼                                  ▼
microphone_array_broadcaster        pc_microphone_driver
          │                                  │
          ▼                                  ▼
/microphone_array/audio/asr      /pc_microphone/audio/asr
          │                                  │
          └──────────────┬───────────────────┘
                         │
                         ▼
                audio_source_selector
                         │
              selected_source
             ┌───────────┼───────────┐
             │           │           │
          xvF3800        pc         none
             │           │           │
             └───────────┴───────────┘
                         │
                         ▼
                  /stt/audio/input
                         │
                         ▼
                       STT
                         │
                         ▼
                 /speech/transcript
```

I would also make selection available as both a ROS parameter and a service later. For example:

```bash
ros2 param set \
  /audio_source_selector \
  selected_source pc
```

or:

```bash
ros2 param set \
  /audio_source_selector \
  selected_source xvf3800
```

Then you could eventually expose exactly the same switch on your dashboard:

```text
STT Microphone

(●) XVF3800
( ) PC Microphone
( ) Disabled
```

One important rule: **do not have both microphones merged simultaneously into `/stt/audio/input`**. That would interleave unrelated 20-ms PCM frames:

```text
XVF frame
PC frame
XVF frame
PC frame
...
```

and STT would hear corrupted/mixed timing. The selector must guarantee:

```text
ONE ACTIVE SOURCE
        ↓
ONE OUTPUT STREAM
        ↓
STT
```

So for your Humanoid Robot project, I recommend making the selector a separate C++ node inside `humanoid_microphone`, probably named:

```text
executable:
microphone_audio_source_selector

node:
/audio_source_selector
```

with:

```text
subscriptions:
  /microphone_array/audio/asr
  /pc_microphone/audio/asr

publisher:
  /stt/audio/input

parameter:
  selected_source = "xvf3800" | "pc" | "none"
```

This is the architecture I would use before implementing STT.

## Prompt:
10/5/2026, 1:38:19 AM

I will complete "/pc_microphone_node" node. by claude.
only develop /pc_microphone_node, do not modify others
give me prompt.

## Response:
10/5/2026, 1:38:22 AM · gpt-5-6-thinking

Use this prompt with Claude. It is intentionally strict so Claude only develops `/pc_microphone_node` and does not touch the XVF3800 path, selector, STT, or any other subsystem.

**document: Claude Prompt - PC Microphone Node Only**

You are working on my Humanoid Robot ROS 2 project.

Project workspace:

`~/robot_project/humanoid_robot/ros2_ws`

Environment:

- Ubuntu 22.04 under WSL2
- ROS 2 Humble
- `ROS_DOMAIN_ID=20`
- `ROS_LOCALHOST_ONLY=0`
- Build system: `ament_cmake`
- Language for this node: C++
- Existing package: `humanoid_microphone`
- Existing message package: `humanoid_audio_msgs`

IMPORTANT SCOPE RULE:

Develop ONLY the PC microphone node.

The final ROS 2 node name must be:

`/pc_microphone_node`

Do NOT modify any existing XVF3800/ReSpeaker implementation.

Do NOT modify:
- `/microphone_array_broadcaster`
- `/microphone_array_supervisor`
- `/microphone_array_usb_control_probe`
- XVF3800 topics
- XVF3800 launch files
- XVF3800 config files
- `humanoid_audio_msgs`
- STT implementation
- audio source selector
- dashboard
- other ROS packages
- any robot control, safety, motion, or perception code

Do not refactor unrelated code.

Do not rename existing nodes or topics.

Do not replace the existing microphone-array implementation.

The new PC microphone node must coexist independently with the XVF3800 implementation.

============================================================
CURRENT CONFIRMED PC MICROPHONE HARDWARE PATH
============================================================

The Windows PC microphone is accessible inside WSLg through PulseAudio.

Confirmed source:

`RDPSource`

Confirmed native PulseAudio source:

- source name: `RDPSource`
- native format: `s16le`
- channels: 1
- native sample rate: 44100 Hz

PulseAudio can successfully provide the STT format directly using:

`parec --device=RDPSource --format=s16le --rate=16000 --channels=1`

This has already been physically validated with real microphone audio.

Do not replace this working capture mechanism with ALSA, PyAudio, sounddevice, PortAudio, or another library.

Use `parec` / PulseAudio as the capture backend.

Do not add new dependencies unless absolutely required.

============================================================
FINAL NODE CONTRACT
============================================================

Node name:

`pc_microphone_node`

Expected ROS fully-qualified node name:

`/pc_microphone_node`

Executable name should preferably also be:

`pc_microphone_node`

Input:

WSLg PulseAudio source:

`RDPSource`

Output topic:

`/pc_microphone/audio/asr`

Message type:

`humanoid_audio_msgs/msg/AudioFrame`

Required output format:

- sample_rate: 16000
- channels: 1
- samples_per_channel: 320
- encoding: `S16_LE`
- payload: exactly 640 bytes/frame
- nominal publication rate: 50 Hz
- frame duration: 20 ms

Each output message must contain:

- current ROS timestamp in `header.stamp`
- `header.frame_id = "pc_microphone"`
- `sample_rate = 16000`
- `channels = 1`
- `samples_per_channel = 320`
- `encoding = "S16_LE"`
- exactly 640 bytes in `data`

Use:

`rclcpp::SensorDataQoS()`

for the publisher.

============================================================
EXISTING MESSAGE DEFINITION
============================================================

The existing message is:

`humanoid_audio_msgs/msg/AudioFrame`

Conceptually:

```text
std_msgs/Header header

uint32 sample_rate
uint16 channels
uint32 samples_per_channel
string encoding

uint8[] data
```

Do not modify this message.

============================================================
REQUIRED PARAMETERS
============================================================

The node should expose at least these ROS parameters:

```text
source_device: "RDPSource"
sample_rate: 16000
channels: 1
samples_per_frame: 320
encoding: "S16_LE"
frame_id: "pc_microphone"
output_topic: "/pc_microphone/audio/asr"
reconnect_delay_ms: 1000
```

Validate parameters during startup.

Invalid critical parameters should produce a clear error and prevent unsafe/invalid runtime behavior.

============================================================
CAPTURE PROCESS REQUIREMENTS
============================================================

Start a dedicated `parec` child process with arguments equivalent to:

```bash
parec \
  --device=RDPSource \
  --format=s16le \
  --rate=16000 \
  --channels=1
```

Capture its stdout through a pipe.

Do not use:
- `system()`
- shell pipelines
- `popen()` if a safer PID-controlled implementation is practical
- broad `pkill`
- `pkill -f`
- shell-wide process termination

The node must own the exact child PID it creates.

On shutdown, terminate only that owned child process.

Preferred implementation:

- `pipe()`
- `fork()`
- `dup2()`
- `execlp()` or equivalent
- store child PID
- read PCM from pipe
- graceful `SIGTERM`
- bounded wait
- `SIGKILL` only as a final fallback for that exact child PID
- `waitpid()` cleanup

Do not allow zombie child processes.

============================================================
FRAME ASSEMBLY
============================================================

At 16 kHz, mono, signed PCM16:

320 samples × 1 channel × 2 bytes = 640 bytes.

The capture stream may return partial reads.

Therefore:

- do not assume one `read()` returns exactly one frame
- accumulate bytes until exactly 640 bytes are available
- publish exactly one ROS AudioFrame for each complete 640-byte frame
- retain any incomplete data until the frame is complete
- never publish short frames
- never combine malformed data
- handle `EINTR`
- handle EOF
- handle capture-process failure cleanly

============================================================
RECONNECT BEHAVIOR
============================================================

If `parec` exits or the stream closes:

- do not crash the ROS node
- clean up the old child process
- log a warning
- wait `reconnect_delay_ms`
- restart the capture process
- resume publication automatically

Do not create multiple concurrent `parec` processes.

Ensure only one capture child exists at a time.

============================================================
THREADING / SHUTDOWN
============================================================

A background capture thread is acceptable.

The node must shut down cleanly with Ctrl+C.

On node destruction:

1. signal capture loop to stop
2. close owned pipe descriptors safely
3. terminate only the owned `parec` child
4. reap the child
5. join the capture thread
6. return control normally

Avoid deadlock conditions.

Avoid accessing destroyed ROS objects from the worker thread.

Do not use commands that could terminate the user's shell.

============================================================
LOGGING
============================================================

At startup log:

- node started
- source device
- output topic
- sample rate
- channels
- encoding
- samples/frame
- bytes/frame
- expected frame rate

When capture starts log the child PID.

When capture disconnects log a warning.

Avoid high-rate per-frame INFO logging.

============================================================
FILES YOU MAY MODIFY
============================================================

Only modify files directly necessary for `/pc_microphone_node`.

Prefer:

`src/humanoid_microphone/src/pc_microphone_node.cpp`

You may minimally modify:

`src/humanoid_microphone/CMakeLists.txt`

only to:
- add the new executable
- add required existing dependencies
- install the new executable

You may add:

`src/humanoid_microphone/config/pc_microphone.yaml`

You may add:

`src/humanoid_microphone/launch/pc_microphone.launch.py`

Do not modify unrelated existing CMake targets.

Do not change package dependencies unless this node genuinely requires them.

Do not modify `package.xml` unless absolutely necessary.

============================================================
EXISTING XVF3800 PATH MUST REMAIN UNCHANGED
============================================================

Existing XVF3800 node:

`/microphone_array_broadcaster`

Existing topics include:

```text
/microphone_array/audio/asr
/microphone_array/audio/conference
/microphone_array/audio/raw
/microphone_array/doa
/microphone_array/vad
```

Do not modify any of these.

The PC microphone remains completely separate:

```text
/pc_microphone_node
    ↓
/pc_microphone/audio/asr
```

============================================================
DO NOT IMPLEMENT AUDIO SOURCE SELECTOR
============================================================

There will later be a separate audio selector that may choose between:

```text
/microphone_array/audio/asr
/pc_microphone/audio/asr
```

and forward one selected stream to STT.

That selector is NOT part of this task.

Do not create `/stt/audio/input`.

Do not modify the STT subscriber.

Do not merge the two microphone streams.

============================================================
BUILD REQUIREMENTS
============================================================

Do not rebuild or modify `humanoid_audio_msgs`.

It already exists and is installed.

Build only:

```bash
colcon build \
  --packages-select humanoid_microphone \
  --symlink-install
```

Before building:

```bash
source /opt/ros/humble/setup.bash
source install/setup.bash
```

Do not delete the whole workspace build/install/log directories.

Do not clean unrelated packages.

============================================================
VALIDATION REQUIREMENTS
============================================================

After implementation and successful build, provide commands to validate:

1. Node exists:

```bash
ros2 node list
```

Expected:

```text
/pc_microphone_node
```

2. Topic exists:

```text
/pc_microphone/audio/asr
```

3. Topic type:

```text
humanoid_audio_msgs/msg/AudioFrame
```

4. Publisher QoS must be:

```text
BEST_EFFORT
VOLATILE
```

5. One frame must report:

```text
frame_id: pc_microphone
sample_rate: 16000
channels: 1
samples_per_channel: 320
encoding: S16_LE
```

and data size must equal:

```text
640 bytes
```

6. Topic rate should be approximately:

```text
50 Hz
```

7. Validate real PCM signal:
- receive AudioFrame using SensorDataQoS / BEST_EFFORT subscriber
- decode `uint8[] data` as little-endian signed int16 PCM
- calculate:
  - frame count
  - sample count
  - non-zero samples
  - peak
  - RMS
- speaking into the microphone should result in non-zero signal

IMPORTANT:

Any Python ROS 2 validation subscriber must use:

```python
from rclpy.qos import qos_profile_sensor_data
```

because the publisher is BEST_EFFORT.

Do not use the default reliable subscription QoS because it is incompatible with the SensorDataQoS publisher.

============================================================
CURRENTLY VALIDATED HARDWARE STATE
============================================================

The following has already passed:

```text
Default PulseAudio source: RDPSource
parec capture: PASS
16 kHz mono PCM16 capture: PASS
non-zero physical microphone audio: PASS
WSLg PulseServer: PASS
```

So do not troubleshoot or redesign those parts unless your node itself exposes a new failure.

============================================================
IMPORTANT DEVELOPMENT RULE
============================================================

Before modifying anything:

1. inspect current `pc_microphone`-related source files
2. show exactly what you plan to modify
3. verify that no XVF3800 files need modification
4. implement only the minimum necessary changes

After implementation:

1. show `git diff --stat`
2. show `git diff` only for files changed by this task
3. build only `humanoid_microphone`
4. validate the executable exists
5. provide runtime validation commands

Do NOT make a Git commit unless I explicitly ask you to commit.

============================================================
SUCCESS CONDITION
============================================================

The task is complete only when:

```text
/pc_microphone_node
```

runs successfully and publishes live physical PC microphone audio on:

```text
/pc_microphone/audio/asr
```

with:

```text
16000 Hz
mono
S16_LE
320 samples/frame
640 bytes/frame
~50 Hz
SensorDataQoS / BEST_EFFORT
```

and it cleanly recovers from a PulseAudio/parec disconnect without modifying or affecting any other microphone subsystem.

Stay strictly within the `/pc_microphone_node` scope.

This version also tells Claude not to touch the already-working XVF3800 path or build `humanoid_audio_msgs`.

## Prompt:
10/5/2026, 1:46:53 AM

then tell me about the topic /pc_microphone/audio/asr

## Response:
10/5/2026, 1:46:57 AM · gpt-5-6-thinking

`/pc_microphone/audio/asr` is the **ROS 2 audio output topic of your PC microphone node**, intended specifically for speech recognition.

Its role is:

```text
Windows PC microphone
        ↓
WSLg / PulseAudio
        ↓
RDPSource
        ↓
/pc_microphone_node
        ↓
/pc_microphone/audio/asr
        ↓
audio selector or STT
```

For your design, the topic should use:

```text
Topic:
/pc_microphone/audio/asr

Type:
humanoid_audio_msgs/msg/AudioFrame

QoS:
SensorDataQoS
BEST_EFFORT
VOLATILE
```

Each message should represent one 20 ms audio frame:

```text
sample_rate:          16000
channels:             1
samples_per_channel:  320
encoding:             S16_LE
data length:          640 bytes
```

Because:

```text
16000 samples/sec
÷ 50 frames/sec
= 320 samples/frame

320 samples
× 2 bytes/sample
= 640 bytes/frame
```

The existing `AudioFrame` message already contains exactly the required fields: header, sample rate, channels, samples per channel, encoding, and byte payload. `Pasted text.txt`

A typical message looks conceptually like:

```yaml
header:
  stamp:
    sec: 1791188225
    nanosec: 299282124
  frame_id: pc_microphone

sample_rate: 16000
channels: 1
samples_per_channel: 320
encoding: S16_LE

data:
  - 252
  - 255
  - 230
  - 255
  - ...
```

The `data` array is **not text**. It contains raw signed 16-bit little-endian PCM audio bytes. Every two bytes represent one sample.

For example:

```text
byte 0 + byte 1  → sample 0
byte 2 + byte 3  → sample 1
...
```

At 320 samples, one message carries exactly 20 ms of speech.

Also, this topic is intentionally different from:

```text
/microphone_array/audio/asr
```

That one belongs to the XVF3800/ReSpeaker path. The existing broadcaster publishes it as its ASR stream. `Pasted text.txt`

So the clean separation is:

```text
XVF3800:
/microphone_array/audio/asr

PC microphone:
/pc_microphone/audio/asr
```

Later, a selector can choose one of them and forward it to a canonical STT topic such as:

```text
/stt/audio/input
```

One more important point: your STT subscriber or selector must use **SensorDataQoS / BEST_EFFORT** when subscribing to `/pc_microphone/audio/asr`, otherwise it will not receive messages from the BEST_EFFORT publisher.

## Prompt:
10/5/2026, 2:08:57 AM

then I will develop the /audio_source_selector

## Response:
10/5/2026, 2:09:11 AM · gpt-5-6-thinking

Yes. That is the correct next component.

Develop `/audio_source_selector` as a **separate ROS 2 node**. Do not modify either microphone driver.

The final architecture should be:

```text
XVF3800
/microphone_array/audio/asr
             │
             │
             ▼
      /audio_source_selector
             │
             │
             ▼
      /stt/audio/input
             ▲
             │
             │
PC Microphone
/pc_microphone/audio/asr
```

The selector contract should be:

```text
Node:
/audio_source_selector

Subscriptions:
/microphone_array/audio/asr
/pc_microphone/audio/asr

Publisher:
/stt/audio/input

Message type:
humanoid_audio_msgs/msg/AudioFrame

QoS:
SensorDataQoS
BEST_EFFORT
VOLATILE
```

Use one parameter:

```text
selected_source
```

with exactly these values:

```text
"xvf3800"
"pc"
"none"
```

Behavior:

```text
selected_source = "xvf3800"

    XVF3800 frames  → forwarded
    PC frames       → ignored

selected_source = "pc"

    PC frames       → forwarded
    XVF3800 frames  → ignored

selected_source = "none"

    both inputs     → ignored
    STT receives no audio
```

Do **not** mix the streams.

Do not do this:

```text
XVF frame
PC frame
XVF frame
PC frame
        ↓
/stt/audio/input
```

That would create a corrupted audio stream.

The selector should simply republish the complete incoming `AudioFrame` unchanged:

```cpp
void xvFCallback(const AudioFrame::SharedPtr msg)
{
    if (selected_source_ == "xvf3800") {
        output_pub_->publish(*msg);
    }
}

void pcCallback(const AudioFrame::SharedPtr msg)
{
    if (selected_source_ == "pc") {
        output_pub_->publish(*msg);
    }
}
```

No resampling is needed because both ASR streams should already use the same contract:

```text
16000 Hz
1 channel
S16_LE
320 samples/frame
640 bytes/frame
~50 Hz
```

I recommend the executable also be:

```text
audio_source_selector
```

and configuration like:

```yaml
audio_source_selector:
  ros__parameters:

    selected_source: "pc"

    xvf3800_topic: "/microphone_array/audio/asr"
    pc_topic: "/pc_microphone/audio/asr"

    output_topic: "/stt/audio/input"
```

Then switching source would be:

```bash
ros2 param set \
  /audio_source_selector \
  selected_source pc
```

or:

```bash
ros2 param set \
  /audio_source_selector \
  selected_source xvf3800
```

or disable STT audio input:

```bash
ros2 param set \
  /audio_source_selector \
  selected_source none
```

I also recommend the selector validate every incoming frame before forwarding:

```text
sample_rate          == 16000
channels             == 1
samples_per_channel  == 320
encoding             == "S16_LE"
data.size()          == 640
```

If a malformed frame arrives, drop it and log a throttled warning rather than forwarding bad audio into STT.

So the clean responsibility boundary becomes:

```text
/pc_microphone_node
    capture PC microphone only

/microphone_array_broadcaster
    capture XVF3800 only

/audio_source_selector
    choose one audio source only

STT
    recognize whatever arrives on /stt/audio/input
```

That is the architecture I would use.

## Prompt:
10/5/2026, 2:12:47 AM

I will develop the /audio_source_selector by claude
give me prompt. do not modify the other.

## Response:
10/5/2026, 2:12:50 AM · gpt-5-6-thinking

Use this prompt with Claude. It is intentionally strict so Claude develops **only `/audio_source_selector`** and does not modify either microphone driver, STT, messages, dashboard, or any other subsystem.

**document: Claude Prompt - Audio Source Selector Only**

You are working on my Humanoid Robot ROS 2 project.

Project workspace:

`~/robot_project/humanoid_robot/ros2_ws`

Environment:

- Ubuntu 22.04 under WSL2
- ROS 2 Humble
- `ROS_DOMAIN_ID=20`
- `ROS_LOCALHOST_ONLY=0`
- Build system: `ament_cmake`
- Language for this node: C++
- Existing package: `humanoid_microphone`
- Existing message package: `humanoid_audio_msgs`

============================================================
STRICT SCOPE
============================================================

Develop ONLY this ROS 2 node:

`/audio_source_selector`

Do NOT modify any other existing subsystem.

Do NOT modify:

- `/pc_microphone_node`
- PC microphone driver implementation
- `/microphone_array_broadcaster`
- `/microphone_array_supervisor`
- `/microphone_array_usb_control_probe`
- XVF3800/ReSpeaker implementation
- XVF3800 launch/config files
- `humanoid_audio_msgs`
- STT implementation
- STT subscriber
- dashboard
- robot control
- motion
- safety
- perception
- speaker subsystem
- any unrelated ROS package

Do not refactor unrelated code.

Do not rename existing nodes.

Do not rename existing microphone topics.

Do not alter the data format produced by either microphone source.

============================================================
PURPOSE
============================================================

The system has two independent ASR-ready microphone streams.

XVF3800 / ReSpeaker input:

`/microphone_array/audio/asr`

PC microphone input:

`/pc_microphone/audio/asr`

Both use:

`humanoid_audio_msgs/msg/AudioFrame`

The selector must choose exactly ONE of those streams and republish it to:

`/stt/audio/input`

The STT system will later subscribe only to:

`/stt/audio/input`

The selector must NOT perform STT itself.

============================================================
FINAL NODE CONTRACT
============================================================

Node name:

`audio_source_selector`

Fully-qualified ROS node name:

`/audio_source_selector`

Preferred executable name:

`audio_source_selector`

Subscriptions:

`/microphone_array/audio/asr`

`/pc_microphone/audio/asr`

Publisher:

`/stt/audio/input`

Message type for both inputs and output:

`humanoid_audio_msgs/msg/AudioFrame`

Use:

`rclcpp::SensorDataQoS()`

for:
- XVF3800 subscriber
- PC microphone subscriber
- output publisher

This is important because the microphone publishers use BEST_EFFORT sensor QoS.

============================================================
SOURCE SELECTION
============================================================

Expose this ROS parameter:

`selected_source`

Allowed values:

`"xvf3800"`
`"pc"`
`"none"`

Default:

`"none"`

Behavior:

If:

`selected_source = "xvf3800"`

then:
- forward `/microphone_array/audio/asr`
- ignore `/pc_microphone/audio/asr`

If:

`selected_source = "pc"`

then:
- forward `/pc_microphone/audio/asr`
- ignore `/microphone_array/audio/asr`

If:

`selected_source = "none"`

then:
- ignore both inputs
- publish no audio

Never forward both streams simultaneously.

Never merge or interleave frames from both microphones.

============================================================
IMPORTANT NON-MIXING REQUIREMENT
============================================================

This is forbidden:

```text
XVF frame
PC frame
XVF frame
PC frame
```

on `/stt/audio/input`.

Exactly one source may be active at a time.

The selector must act as a controlled relay, not a mixer.

============================================================
EXPECTED AUDIO CONTRACT
============================================================

Both valid input streams are expected to contain:

```text
sample_rate: 16000
channels: 1
samples_per_channel: 320
encoding: "S16_LE"
data.size(): 640 bytes
```

This represents:

- 16 kHz
- mono
- signed PCM16 little-endian
- 20 ms/frame
- 320 samples/frame
- 640 bytes/frame
- approximately 50 Hz

============================================================
FRAME VALIDATION
============================================================

Before forwarding any frame, validate:

```text
msg.sample_rate == 16000
msg.channels == 1
msg.samples_per_channel == 320
msg.encoding == "S16_LE"
msg.data.size() == 640
```

If any field is invalid:

- drop the frame
- do not publish it
- log a warning
- avoid high-rate warning spam

Use throttled or otherwise rate-limited warning logging if practical.

Do not modify malformed frames in an attempt to repair them.

============================================================
FORWARDING REQUIREMENT
============================================================

For a valid frame from the selected source:

republish the complete `AudioFrame` unchanged.

Do not:
- resample
- alter PCM
- rewrite timestamps
- rewrite frame_id
- change encoding
- change payload
- create synthetic audio

The selector is not an audio processor.

Conceptually:

```cpp
void xv_callback(const AudioFrame::SharedPtr msg)
{
    if (selected_source_ == "xvf3800" &&
        valid_frame(*msg))
    {
        output_pub_->publish(*msg);
    }
}

void pc_callback(const AudioFrame::SharedPtr msg)
{
    if (selected_source_ == "pc" &&
        valid_frame(*msg))
    {
        output_pub_->publish(*msg);
    }
}
```

============================================================
RUNTIME PARAMETER SWITCHING
============================================================

The node must support changing:

`selected_source`

while running.

Examples:

```bash
ros2 param set \
  /audio_source_selector \
  selected_source pc
```

```bash
ros2 param set \
  /audio_source_selector \
  selected_source xvf3800
```

```bash
ros2 param set \
  /audio_source_selector \
  selected_source none
```

Do not require restarting the node to change source.

Validate parameter changes.

Reject invalid values such as:

```text
"both"
"auto"
"xvf"
"computer"
"abc"
```

Allowed values are exactly:

```text
xvf3800
pc
none
```

If an invalid parameter value is requested:
- reject it
- keep the previous valid source unchanged
- provide a clear reason

Use ROS 2 parameter callback support.

============================================================
THREAD SAFETY
============================================================

The selected source may be changed while subscriber callbacks are running.

Implement the source state safely.

Avoid data races.

A simple mutex or another clean thread-safe mechanism is acceptable.

Do not overengineer.

============================================================
OPTIONAL STATUS LOGGING
============================================================

At startup log:

```text
Audio source selector started
XVF3800 input: /microphone_array/audio/asr
PC input: /pc_microphone/audio/asr
Output: /stt/audio/input
Selected source: <value>
```

When `selected_source` changes, log:

```text
Audio source changed: pc
```

or equivalent.

Do not log every forwarded audio frame.

============================================================
OPTIONAL COUNTERS
============================================================

If useful, internally track:

```text
xvf_frames_received
pc_frames_received
frames_forwarded
frames_dropped_invalid
frames_ignored_unselected
```

Do not add new custom messages only for these counters.

Do not modify `humanoid_audio_msgs`.

============================================================
FILES YOU MAY MODIFY
============================================================

Prefer adding:

`src/humanoid_microphone/src/audio_source_selector.cpp`

You may minimally modify:

`src/humanoid_microphone/CMakeLists.txt`

ONLY to:

- add the new executable
- add existing dependencies
- install the executable

You may add:

`src/humanoid_microphone/config/audio_source_selector.yaml`

You may add:

`src/humanoid_microphone/launch/audio_source_selector.launch.py`

Do not modify unrelated existing targets.

Do not change existing XVF3800 config.

Do not change existing PC microphone config.

Do not modify `package.xml` unless absolutely necessary.

Since `rclcpp` and `humanoid_audio_msgs` already exist as package dependencies, a package.xml change should probably not be required.

============================================================
SUGGESTED CONFIG
============================================================

Create:

`src/humanoid_microphone/config/audio_source_selector.yaml`

with conceptually:

```yaml
audio_source_selector:
  ros__parameters:

    selected_source: "none"

    xvf3800_topic: "/microphone_array/audio/asr"

    pc_topic: "/pc_microphone/audio/asr"

    output_topic: "/stt/audio/input"

    expected_sample_rate: 16000
    expected_channels: 1
    expected_samples_per_channel: 320
    expected_encoding: "S16_LE"
```

You may also make the topic names configurable parameters.

============================================================
SUGGESTED LAUNCH
============================================================

Create:

`src/humanoid_microphone/launch/audio_source_selector.launch.py`

It should launch ONLY:

`audio_source_selector`

Do not launch:
- pc microphone node
- XVF3800 node
- STT
- supervisor
- any other process

============================================================
BUILD REQUIREMENTS
============================================================

Do not rebuild or modify `humanoid_audio_msgs`.

Build only:

```bash
colcon build \
  --packages-select humanoid_microphone \
  --symlink-install
```

Before building:

```bash
source /opt/ros/humble/setup.bash
source install/setup.bash
```

Do not clean the whole workspace.

Do not delete unrelated build/install/log directories.

Do not rebuild unrelated packages.

============================================================
VALIDATION REQUIREMENTS
============================================================

After implementation and build, provide commands to validate all of the following.

1. Node exists:

```bash
ros2 node list
```

Expected:

```text
/audio_source_selector
```

2. Output topic exists:

```text
/stt/audio/input
```

3. Output topic type:

```text
humanoid_audio_msgs/msg/AudioFrame
```

4. Verify QoS:

- subscriptions must be compatible with BEST_EFFORT microphone publishers
- output publisher should use SensorDataQoS / BEST_EFFORT

5. Test `selected_source=pc`

Set:

```bash
ros2 param set \
  /audio_source_selector \
  selected_source pc
```

Expected:

```text
/pc_microphone/audio/asr
        ↓
/audio_source_selector
        ↓
/stt/audio/input
```

Verify:
- messages appear on `/stt/audio/input`
- message contract is unchanged
- rate is approximately 50 Hz

6. Test `selected_source=xvf3800`

Set:

```bash
ros2 param set \
  /audio_source_selector \
  selected_source xvf3800
```

Expected:

```text
/microphone_array/audio/asr
        ↓
/audio_source_selector
        ↓
/stt/audio/input
```

7. Test `selected_source=none`

Set:

```bash
ros2 param set \
  /audio_source_selector \
  selected_source none
```

Expected:
- `/stt/audio/input` publisher may still exist
- no audio frames should be published

8. Test invalid parameter

Example:

```bash
ros2 param set \
  /audio_source_selector \
  selected_source both
```

Expected:
- parameter update rejected
- previously valid source remains active
- node does not crash

9. Verify no mixing

When selected source is `pc`:
- XVF frames must never appear on output

When selected source is `xvf3800`:
- PC frames must never appear on output

============================================================
IMPORTANT SOURCE IDENTIFICATION TEST
============================================================

Because both streams use the same message type and audio format, validate switching using the original message header/frame_id.

Do not rewrite the original `header.frame_id`.

For example, if PC input uses:

```text
frame_id: pc_microphone
```

then `/stt/audio/input` should preserve:

```text
frame_id: pc_microphone
```

when PC is selected.

When XVF3800 is selected, preserve the XVF frame_id exactly as received.

This helps prove the selector is forwarding the correct source.

============================================================
NO AUTOMATIC FAILOVER YET
============================================================

Do NOT implement automatic switching.

Do NOT automatically switch to PC if XVF3800 disappears.

Do NOT automatically switch to XVF3800 if PC disappears.

Do NOT select based on publisher count.

Do NOT select based on signal strength.

Do NOT implement priority logic.

Selection must be explicit through:

`selected_source`

Automatic failover can be a separate future section if required.

============================================================
NO STT MODIFICATIONS
============================================================

Do not implement STT.

Do not modify the existing STT node.

Do not make the selector interpret speech.

Do not publish transcript strings.

The selector output is ONLY:

`humanoid_audio_msgs/msg/AudioFrame`

on:

`/stt/audio/input`

============================================================
NO MICROPHONE DRIVER MODIFICATIONS
============================================================

The selector consumes existing streams only.

Do not modify:

`/pc_microphone_node`

or:

`/microphone_array_broadcaster`

Do not change:

`/pc_microphone/audio/asr`

Do not change:

`/microphone_array/audio/asr`

============================================================
DEVELOPMENT PROCEDURE
============================================================

Before changing anything:

1. inspect current `humanoid_microphone/CMakeLists.txt`
2. inspect whether any `audio_source_selector` files already exist
3. inspect current Git status
4. clearly list exactly which files you plan to create or modify
5. verify no existing microphone driver file needs modification

Then implement only the minimum required files.

After implementation:

1. show `git status --short`
2. show `git diff --stat`
3. show `git diff` only for files changed by this task
4. build only `humanoid_microphone`
5. verify executable exists
6. provide runtime validation commands

Do NOT make a Git commit unless I explicitly ask you to commit.

============================================================
SUCCESS CONDITION
============================================================

This task is complete only when:

```text
/audio_source_selector
```

successfully selects exactly one of:

```text
/microphone_array/audio/asr
/pc_microphone/audio/asr
```

and republishes only the selected valid audio stream unchanged to:

```text
/stt/audio/input
```

with:

```text
humanoid_audio_msgs/msg/AudioFrame
SensorDataQoS
BEST_EFFORT
```

and supports runtime switching between:

```text
xvf3800
pc
none
```

without modifying any other node or subsystem.

Stay strictly inside the `/audio_source_selector` scope.

This will keep Claude focused on the selector only and prevent it from changing either microphone implementation.

## Prompt:
10/5/2026, 2:54:44 AM

member1@DESKTOP-IOVG473:~/robot_project/humanoid_robot$ cd ~/robot_project/humanoid_robot/ros2_ws
source /opt/ros/humble/setup.bash && source install/setup.bash
export ROS_DOMAIN_ID=20 ROS_LOCALHOST_ONLY=0
member1@DESKTOP-IOVG473:~/robot_project/humanoid_robot/ros2_ws$ ros2 node list                                         # /audio_source_selector
ros2 topic info -v /stt/audio/input                    # AudioFrame, BEST_EFFORT, VOLATILE
ros2 topic info -v /pc_microphone/audio/asr            # selector subscription: BEST_EFFORT
ros2 topic info -v /microphone_array/audio/asr

ros2 param set /audio_source_selector selected_source pc
ros2 topic echo --qos-profile sensor_data /stt/audio/input --no-arr --once   # frame_id: pc_microphone
ros2 topic hz --qos-profile sensor_data /stt/audio/input                      # ~50 Hz

ros2 param set /audio_source_selector selected_source xvf3800                 # needs the XVF3800 running
ros2 topic echo --qos-profile sensor_data /stt/audio/input --no-arr --once   # frame_id: microphone_array_link

ros2 param set /audio_source_selector selected_source none
ros2 topic hz --qos-profile sensor_data /stt/audio/input                      # no messages

ros2 param set /audio_source_selector selected_source both                    # "Setting parameter failed: rejected ..."
ros2 param get /audio_source_selector selected_source                         # previous value unchanged
/audio_source_selector
/facial_expression_recognition_node
/fake_camera_node
/pc_microphone_node
Type: humanoid_audio_msgs/msg/AudioFrame

Publisher count: 1

Node name: audio_source_selector
Node namespace: /
Topic type: humanoid_audio_msgs/msg/AudioFrame
Endpoint type: PUBLISHER
GID: 01.0f.88.23.b6.0e.ac.81.00.00.00.00.00.00.12.03.00.00.00.00.00.00.00.00
QoS profile:
  Reliability: BEST_EFFORT
  History (Depth): UNKNOWN
  Durability: VOLATILE
  Lifespan: Infinite
  Deadline: Infinite
  Liveliness: AUTOMATIC
  Liveliness lease duration: Infinite

Subscription count: 0

Type: humanoid_audio_msgs/msg/AudioFrame

Publisher count: 1

Node name: pc_microphone_node
Node namespace: /
Topic type: humanoid_audio_msgs/msg/AudioFrame
Endpoint type: PUBLISHER
GID: 01.0f.88.23.ba.71.16.a8.00.00.00.00.00.00.12.03.00.00.00.00.00.00.00.00
QoS profile:
  Reliability: BEST_EFFORT
  History (Depth): UNKNOWN
  Durability: VOLATILE
  Lifespan: Infinite
  Deadline: Infinite
  Liveliness: AUTOMATIC
  Liveliness lease duration: Infinite

Subscription count: 1

Node name: audio_source_selector
Node namespace: /
Topic type: humanoid_audio_msgs/msg/AudioFrame
Endpoint type: SUBSCRIPTION
GID: 01.0f.88.23.b6.0e.ac.81.00.00.00.00.00.00.14.04.00.00.00.00.00.00.00.00
QoS profile:
  Reliability: BEST_EFFORT
  History (Depth): UNKNOWN
  Durability: VOLATILE
  Lifespan: Infinite
  Deadline: Infinite
  Liveliness: AUTOMATIC
  Liveliness lease duration: Infinite

Type: humanoid_audio_msgs/msg/AudioFrame

Publisher count: 0

Subscription count: 1

Node name: audio_source_selector
Node namespace: /
Topic type: humanoid_audio_msgs/msg/AudioFrame
Endpoint type: SUBSCRIPTION
GID: 01.0f.88.23.b6.0e.ac.81.00.00.00.00.00.00.13.04.00.00.00.00.00.00.00.00
QoS profile:
  Reliability: BEST_EFFORT
  History (Depth): UNKNOWN
  Durability: VOLATILE
  Lifespan: Infinite
  Deadline: Infinite
  Liveliness: AUTOMATIC
  Liveliness lease duration: Infinite

Set parameter successful
header:
  stamp:
    sec: 1791193977
    nanosec: 43708673
  frame_id: pc_microphone
sample_rate: 16000
channels: 1
samples_per_channel: 320
encoding: S16_LE
data: '<sequence type: uint8, length: 640>'
---
usage: ros2 [-h] [--use-python-default-buffering] Call `ros2 <command> -h` for more detailed usage. ...
ros2: error: unrecognized arguments: --qos-profile /stt/audio/input
Set parameter successful

^C^CTraceback (most recent call last):
  File "/opt/ros/humble/bin/ros2", line 33, in <module>
    sys.exit(load_entry_point('ros2cli==0.18.18', 'console_scripts', 'ros2')())
  File "/opt/ros/humble/lib/python3.10/site-packages/ros2cli/cli.py", line 52, in main
    add_subparsers_on_demand(
  File "/opt/ros/humble/lib/python3.10/site-packages/ros2cli/command/__init__.py", line 235, in add_subparsers_on_demand
    command_extensions = get_command_extensions(
  File "/opt/ros/humble/lib/python3.10/site-packages/ros2cli/command/__init__.py", line 57, in get_command_extensions
    extensions = instantiate_extensions(
  File "/opt/ros/humble/lib/python3.10/site-packages/ros2cli/plugin_system.py", line 40, in instantiate_extensions
    extension_types = load_entry_points(
  File "/opt/ros/humble/lib/python3.10/site-packages/ros2cli/entry_points.py", line 87, in load_entry_points
    for entry_point in get_entry_points(group_name).values():
  File "/opt/ros/humble/lib/python3.10/site-packages/ros2cli/entry_points.py", line 66, in get_entry_points
    entry_points_impl = importlib_metadata.entry_points()
  File "/usr/lib/python3.10/importlib/metadata/__init__.py", line 1021, in entry_points
    return SelectableGroups.load(eps).select(**params)
  File "/usr/lib/python3.10/importlib/metadata/__init__.py", line 459, in load
    ordered = sorted(eps, key=by_group)
  File "/usr/lib/python3.10/importlib/metadata/__init__.py", line 1018, in <genexpr>
    eps = itertools.chain.from_iterable(
  File "/usr/lib/python3.10/importlib/metadata/_itertools.py", line 16, in unique_everseen
    k = key(element)
  File "/usr/lib/python3.10/importlib/metadata/__init__.py", line 942, in _normalized_name
    pass_none(Prepared.normalize)(self._name_from_stem(stem))
  File "/usr/lib/python3.10/importlib/metadata/_functools.py", line 100, in pass_none
    def wrapper(param, *args, **kwargs):
  File "/usr/lib/python3.10/functools.py", line 52, in update_wrapper
    value = getattr(wrapped, attr)
KeyboardInterrupt

^CTraceback (most recent call last):
  File "/opt/ros/humble/bin/ros2", line 33, in <module>
    sys.exit(load_entry_point('ros2cli==0.18.18', 'console_scripts', 'ros2')())
  File "/opt/ros/humble/lib/python3.10/site-packages/ros2cli/cli.py", line 52, in main
    add_subparsers_on_demand(
  File "/opt/ros/humble/lib/python3.10/site-packages/ros2cli/command/__init__.py", line 235, in add_subparsers_on_demand
    command_extensions = get_command_extensions(
  File "/opt/ros/humble/lib/python3.10/site-packages/ros2cli/command/__init__.py", line 57, in get_command_extensions
    extensions = instantiate_extensions(
  File "/opt/ros/humble/lib/python3.10/site-packages/ros2cli/plugin_system.py", line 40, in instantiate_extensions
    extension_types = load_entry_points(
  File "/opt/ros/humble/lib/python3.10/site-packages/ros2cli/entry_points.py", line 87, in load_entry_points
    for entry_point in get_entry_points(group_name).values():
  File "/opt/ros/humble/lib/python3.10/site-packages/ros2cli/entry_points.py", line 66, in get_entry_points
    entry_points_impl = importlib_metadata.entry_points()
  File "/usr/lib/python3.10/importlib/metadata/__init__.py", line 1021, in entry_points
    return SelectableGroups.load(eps).select(**params)
  File "/usr/lib/python3.10/importlib/metadata/__init__.py", line 459, in load
    ordered = sorted(eps, key=by_group)
  File "/usr/lib/python3.10/importlib/metadata/__init__.py", line 1019, in <genexpr>
    dist.entry_points for dist in unique(distributions())
  File "/usr/lib/python3.10/importlib/metadata/__init__.py", line 631, in entry_points
    return EntryPoints._from_text_for(self.read_text('entry_points.txt'), self)
  File "/usr/lib/python3.10/importlib/metadata/__init__.py", line 381, in _from_text_for
    return cls(ep._for(dist) for ep in cls._from_text(text))
  File "/usr/lib/python3.10/importlib/metadata/__init__.py", line 381, in <genexpr>
    return cls(ep._for(dist) for ep in cls._from_text(text))
  File "/usr/lib/python3.10/importlib/metadata/__init__.py", line 389, in <genexpr>
    return (
  File "/usr/lib/python3.10/importlib/metadata/__init__.py", line 102, in <genexpr>
    return (
  File "/usr/lib/python3.10/importlib/metadata/__init__.py", line 110, in read
    lines = filter(filter_, map(str.strip, text.splitlines()))
KeyboardInterrupt

^C^Cmember1@DESKTOP-IOVG473:~/robot_project/humanoid_robot/ros2_ws$ ^C
member1@DESKTOP-IOVG473:~/robot_project/humanoid_robot/ros2_ws$

## Response:
10/5/2026, 2:54:51 AM · gpt-5-6-thinking

Your `/audio_source_selector` is **working correctly for the PC microphone path**.

From your output, these parts are confirmed:

```text
/audio_source_selector                         PASS

/stt/audio/input
  type: humanoid_audio_msgs/msg/AudioFrame     PASS
  publisher: audio_source_selector             PASS
  QoS: BEST_EFFORT / VOLATILE                  PASS

/pc_microphone/audio/asr
  publisher: pc_microphone_node                PASS
  selector subscription present                PASS
  QoS compatible                              PASS

selected_source = pc                           PASS

/stt/audio/input frame:
  frame_id: pc_microphone                      PASS
  sample_rate: 16000                           PASS
  channels: 1                                  PASS
  samples_per_channel: 320                     PASS
  encoding: S16_LE                             PASS
  payload length: 640                          PASS
```

So the PC route is proven:

```text
/pc_microphone_node
        ↓
/pc_microphone/audio/asr
        ↓
/audio_source_selector
        ↓
/stt/audio/input
```

The only command problem was this:

```bash
ros2 topic hz --qos-profile sensor_data /stt/audio/input
```

Your ROS 2 Humble `ros2 topic hz` does **not support `--qos-profile`** in that position/version, which is why you got:

```text
ros2: error: unrecognized arguments: --qos-profile /stt/audio/input
```

Use simply:

```bash
ros2 topic hz /stt/audio/input
```

Your `ros2 topic echo --qos-profile sensor_data ...` worked, so keep that for `echo`.

Also, this result is expected:

```text
/microphone_array/audio/asr

Publisher count: 0
Subscription count: 1
```

That means the selector is correctly subscribed to the XVF3800 topic, but the **XVF3800 broadcaster was not running**. Therefore after:

```bash
ros2 param set /audio_source_selector selected_source xvf3800
```

there was no audio available to forward.

The Ctrl+C Python tracebacks are not selector failures. You interrupted `ros2` while it was starting/loading plugins because the command was waiting for data that could never arrive from the absent XVF publisher.

So I would classify the current result as:

```text
AUDIO SOURCE SELECTOR VALIDATION

Node creation                     PASS
PC subscriber                     PASS
XVF subscriber                    PASS
Output publisher                  PASS
Sensor QoS                        PASS
PC selection                      PASS
PC frame forwarding               PASS
Frame preservation                PASS

XVF forwarding                    NOT TESTED
none mode                         NOT YET CONFIRMED
invalid-value rejection           NOT YET CONFIRMED
```

Use this corrected final validation block:

```bash
cd ~/robot_project/humanoid_robot/ros2_ws

source /opt/ros/humble/setup.bash
source install/setup.bash

export ROS_DOMAIN_ID=20
export ROS_LOCALHOST_ONLY=0

echo
echo "============================================================"
echo " AUDIO SOURCE SELECTOR - FINAL VALIDATION"
echo "============================================================"

echo
echo "===== 01. SELECTOR NODE ====="

ros2 node list | \
grep -E '^/audio_source_selector$' || true

echo
echo "===== 02. OUTPUT TOPIC ====="

ros2 topic info \
  /stt/audio/input \
  --verbose || true

echo
echo "===== 03. PC INPUT ====="

ros2 topic info \
  /pc_microphone/audio/asr \
  --verbose || true

echo
echo "===== 04. XVF3800 INPUT ====="

ros2 topic info \
  /microphone_array/audio/asr \
  --verbose || true

echo
echo "============================================================"
echo " TEST A - PC SOURCE"
echo "============================================================"

ros2 param set \
  /audio_source_selector \
  selected_source pc

echo
echo "===== CURRENT SOURCE ====="

ros2 param get \
  /audio_source_selector \
  selected_source

echo
echo "===== PC FORWARDED FRAME ====="

timeout 5 ros2 topic echo \
  --qos-profile sensor_data \
  /stt/audio/input \
  --no-arr \
  --once || true

echo
echo "===== PC OUTPUT RATE ====="

timeout 5 ros2 topic hz \
  /stt/audio/input || true

echo
echo "============================================================"
echo " TEST B - DISABLED SOURCE"
echo "============================================================"

ros2 param set \
  /audio_source_selector \
  selected_source none

echo
echo "===== CURRENT SOURCE ====="

ros2 param get \
  /audio_source_selector \
  selected_source

echo
echo "===== EXPECT NO OUTPUT FOR 3 SECONDS ====="

timeout 3 ros2 topic echo \
  --qos-profile sensor_data \
  /stt/audio/input \
  --no-arr \
  --once

NONE_RC=$?

echo
echo "none_echo_rc=$NONE_RC"

if [ "$NONE_RC" -eq 124 ]; then
    echo "NONE MODE = PASS"
    echo "No audio frame was forwarded."
else
    echo "NONE MODE = CHECK RESULT"
fi

echo
echo "============================================================"
echo " TEST C - INVALID SOURCE"
echo "============================================================"

echo
echo "===== CURRENT VALID SOURCE BEFORE INVALID TEST ====="

ros2 param get \
  /audio_source_selector \
  selected_source

echo
echo "===== TRY INVALID VALUE ====="

ros2 param set \
  /audio_source_selector \
  selected_source both || true

echo
echo "===== SOURCE AFTER INVALID TEST ====="

ros2 param get \
  /audio_source_selector \
  selected_source

echo
echo "============================================================"
echo " TEST D - XVF3800 AVAILABILITY"
echo "============================================================"

XVF_PUBS=$(
  ros2 topic info \
    /microphone_array/audio/asr 2>/dev/null |
  awk '/Publisher count:/ {print $3}'
)

echo "xvf_publisher_count=${XVF_PUBS:-unknown}"

if [ "${XVF_PUBS:-0}" -gt 0 ] 2>/dev/null; then

    echo
    echo "XVF3800 publisher detected."

    ros2 param set \
      /audio_source_selector \
      selected_source xvf3800

    echo
    echo "===== XVF3800 FORWARDED FRAME ====="

    timeout 5 ros2 topic echo \
      --qos-profile sensor_data \
      /stt/audio/input \
      --no-arr \
      --once || true

    echo
    echo "===== XVF3800 OUTPUT RATE ====="

    timeout 5 ros2 topic hz \
      /stt/audio/input || true

else

    echo
    echo "XVF3800 TEST = SKIPPED"
    echo "Reason: /microphone_array/audio/asr has no publisher."
    echo "Start /microphone_array_broadcaster before testing XVF forwarding."

fi

echo
echo "============================================================"
echo " RESTORE SAFE DEFAULT"
echo "============================================================"

ros2 param set \
  /audio_source_selector \
  selected_source none

ros2 param get \
  /audio_source_selector \
  selected_source

echo
echo "============================================================"
echo " AUDIO SOURCE SELECTOR VALIDATION COMPLETE"
echo "============================================================"
```

The key correction is:

```bash
ros2 topic hz /stt/audio/input
```

not:

```bash
ros2 topic hz --qos-profile sensor_data /stt/audio/input
```

Once `none` mode and invalid-value rejection pass, the selector is effectively complete for the PC path. The XVF branch can only be marked PASS after `/microphone_array_broadcaster` is actually running.

## Prompt:
10/5/2026, 3:04:44 AM

then I will make the microphone launch file.

## Response:
10/5/2026, 3:04:50 AM · gpt-5-6-thinking

Yes. The next clean step is to create a **microphone launch file**, but keep the machine ownership clear.

For **WinDevPC**, I recommend the launch file start only:

```text
/pc_microphone_node
/audio_source_selector
```

Do **not** start the XVF3800 broadcaster from this PC launch file, because that node belongs on the Jetson.

The architecture should be:

```text
Jetson Orin NX
────────────────────────────────
XVF3800
   ↓
/microphone_array_broadcaster
   ↓
/microphone_array/audio/asr

WinDevPC
────────────────────────────────
Windows PC microphone
   ↓
/pc_microphone_node
   ↓
/pc_microphone/audio/asr
                 │
                 │
XVF topic ───────┤
                 ▼
       /audio_source_selector
                 ↓
          /stt/audio/input
```

I suggest this launch file:

```text
src/humanoid_microphone/launch/
    pc_microphone_system.launch.py
```

It should launch:

```text
1. /pc_microphone_node
2. /audio_source_selector
```

with configuration files such as:

```text
config/pc_microphone.yaml
config/audio_source_selector.yaml
```

A good default is:

```yaml
selected_source: "pc"
```

if this launch file is specifically for the PC microphone environment.

If you want the safest startup behavior instead, use:

```yaml
selected_source: "none"
```

and then explicitly select the source:

```bash
ros2 param set \
  /audio_source_selector \
  selected_source pc
```

I prefer **`none` as the system-safe default**, because STT receives no audio until you deliberately choose a microphone.

Your launch relationship would be:

```text
pc_microphone_system.launch.py
│
├── pc_microphone_node
│     └── /pc_microphone/audio/asr
│
└── audio_source_selector
      ├── subscribes /pc_microphone/audio/asr
      ├── subscribes /microphone_array/audio/asr
      └── publishes /stt/audio/input
```

The launch file should **not** contain STT yet:

```text
DO NOT launch:
    STT node
    XVF3800 broadcaster
    microphone_array_supervisor
    speaker
    dashboard
    camera
    robot control
```

Keep it strictly microphone-input infrastructure.

Then later you can have a higher-level launch file such as:

```text
speech_system.launch.py
```

which launches:

```text
microphone system
      ↓
audio source selector
      ↓
STT
      ↓
speech transcript
```

So I recommend the hierarchy:

```text
Layer 1 - Hardware drivers

XVF3800:
    microphone_array_broadcaster

PC:
    pc_microphone_node

Layer 2 - Audio routing

    audio_source_selector

Layer 3 - Speech

    STT
```

That separation will make debugging much easier.

## Prompt:
10/5/2026, 3:29:35 AM

the launch file run the XVF and pc mic and audio select all

## Response:
10/5/2026, 3:29:41 AM · gpt-5-6-thinking

Yes. Then your **top-level microphone launch** should represent the complete microphone subsystem:

```text
microphone_system.launch.py
│
├── /microphone_array_broadcaster     ← XVF3800
│      └── /microphone_array/audio/asr
│
├── /pc_microphone_node               ← PC microphone
│      └── /pc_microphone/audio/asr
│
└── /audio_source_selector
       ├── subscribes /microphone_array/audio/asr
       ├── subscribes /pc_microphone/audio/asr
       └── publishes /stt/audio/input
```

There is one important deployment issue, though: **XVF3800 is physically on the Jetson, while `/pc_microphone_node` depends on WSLg `RDPSource` on WinDevPC.** A normal ROS 2 launch file starts processes on the machine where the launch command runs. Therefore one ordinary launch process on WinDevPC cannot locally start the physical Jetson XVF driver and vice versa. 

So I recommend making the launch file support enabling each component:

```text
enable_xvf3800:=true/false
enable_pc_microphone:=true/false
enable_selector:=true/false
selected_source:=none|pc|xvf3800
```

Then the same launch definition can be used appropriately.

For a **single-machine development/test environment**, it can launch all three:

```bash
ros2 launch humanoid_microphone microphone_system.launch.py \
  enable_xvf3800:=true \
  enable_pc_microphone:=true \
  enable_selector:=true \
  selected_source:=pc
```

For the actual distributed robot, use:

```text
JETSON
────────────────────────
microphone_system.launch.py
  enable_xvf3800:=true
  enable_pc_microphone:=false
  enable_selector:=false

              ROS 2 DDS
                  ↓

WINDEVPC
────────────────────────
microphone_system.launch.py
  enable_xvf3800:=false
  enable_pc_microphone:=true
  enable_selector:=true
```

The WinDevPC selector can still receive:

```text
/microphone_array/audio/asr
```

over ROS 2 DDS from the Jetson and:

```text
/pc_microphone/audio/asr
```

locally.

So the runtime architecture becomes:

```text
JETSON ORIN NX                         WINDEVPC / WSL2

XVF3800                               Windows Mic
   │                                      │
   ▼                                      ▼
/microphone_array_broadcaster       /pc_microphone_node
   │                                      │
   ▼                                      ▼
/microphone_array/audio/asr ─────DDS──► /audio_source_selector
                                          ▲
/pc_microphone/audio/asr ─────────────────┘
                                          │
                                          ▼
                                   /stt/audio/input
```

### Prompt rule for Claude

When you ask Claude to create this launch file, make the scope extremely narrow:

> Create only the unified microphone launch/configuration needed to launch the existing XVF3800 broadcaster, existing `/pc_microphone_node`, and existing `/audio_source_selector`. Do not modify any of those three nodes or their C++ source code. Do not modify `humanoid_audio_msgs`, STT, dashboard, supervisor, speaker, or any other subsystem.

I would name it:

```text
src/humanoid_microphone/launch/microphone_system.launch.py
```

and expose these arguments:

```text
enable_xvf3800
enable_pc_microphone
enable_selector
selected_source
```

This gives you one **master microphone launch definition** while still supporting the real Jetson + WinDevPC distributed architecture.

## Prompt:
10/5/2026, 3:31:27 AM

I will make it by claude, give me my prompt, do not modify the other files

## Response:
10/5/2026, 3:31:29 AM · gpt-5-6-thinking

Use this prompt with Claude. It is strict: **create only the unified microphone launch file; do not modify any other files.**

**document: Claude Prompt - Unified Microphone Launch File Only**

You are working on my Humanoid Robot ROS 2 project.

Workspace:

`~/robot_project/humanoid_robot/ros2_ws`

Environment:

- Ubuntu 22.04 under WSL2
- ROS 2 Humble
- `ROS_DOMAIN_ID=20`
- `ROS_LOCALHOST_ONLY=0`
- Existing package: `humanoid_microphone`
- Build system: `ament_cmake`

============================================================
STRICT SCOPE
============================================================

Create ONLY ONE new launch file:

`src/humanoid_microphone/launch/microphone_system.launch.py`

Do NOT modify any existing file.

Do NOT modify:

- `CMakeLists.txt`
- `package.xml`
- any `.cpp`
- any `.hpp`
- any existing `.yaml`
- any existing launch file
- `humanoid_audio_msgs`
- `/pc_microphone_node`
- `/microphone_array_broadcaster`
- `/audio_source_selector`
- `/microphone_array_supervisor`
- STT
- speaker
- dashboard
- robot control
- safety
- perception
- any other package

Do not rename any existing node.

Do not rename any existing topic.

Do not refactor anything.

This task is ONLY to create:

`microphone_system.launch.py`

============================================================
PURPOSE
============================================================

The launch file must be able to launch these three EXISTING nodes:

1. XVF3800 microphone node

Executable:

`microphone_array_broadcaster`

Node name:

`microphone_array_broadcaster`

Its ASR output topic is:

`/microphone_array/audio/asr`

Use existing config:

`config/microphone_broadcaster.yaml`

2. PC microphone node

Executable:

`pc_microphone_node`

Node name:

`pc_microphone_node`

Its output topic is:

`/pc_microphone/audio/asr`

Use existing config:

`config/pc_microphone.yaml`

3. Audio source selector

Executable:

`audio_source_selector`

Node name:

`audio_source_selector`

Inputs:

`/microphone_array/audio/asr`

`/pc_microphone/audio/asr`

Output:

`/stt/audio/input`

Use existing config:

`config/audio_source_selector.yaml`

============================================================
LAUNCH ARGUMENTS
============================================================

The launch file must expose exactly these useful arguments:

`enable_xvf3800`

Default:

`true`

`enable_pc_microphone`

Default:

`true`

`enable_selector`

Default:

`true`

`selected_source`

Default:

`none`

Allowed intended values for selected_source are:

`xvf3800`

`pc`

`none`

Do not implement selection logic in the launch file.

Simply pass:

`selected_source`

to the existing `/audio_source_selector` node as a ROS parameter override.

============================================================
CONDITIONAL STARTUP
============================================================

Use ROS 2 launch conditions.

When:

`enable_xvf3800:=true`

launch:

`microphone_array_broadcaster`

When:

`enable_pc_microphone:=true`

launch:

`pc_microphone_node`

When:

`enable_selector:=true`

launch:

`audio_source_selector`

When any corresponding argument is false, that node must not start.

Use appropriate ROS 2 Humble APIs, such as:

- `DeclareLaunchArgument`
- `LaunchConfiguration`
- `IfCondition`
- `Node`
- `get_package_share_directory`

============================================================
CONFIGURATION
============================================================

Resolve the package share directory with:

`get_package_share_directory('humanoid_microphone')`

Use these EXISTING config files:

`config/microphone_broadcaster.yaml`

`config/pc_microphone.yaml`

`config/audio_source_selector.yaml`

Do not create new YAML files.

Do not modify existing YAML files.

For the selector, load its existing YAML and additionally override:

`selected_source`

with the launch argument value.

Conceptually:

```python
parameters=[
    selector_config,
    {
        'selected_source':
            LaunchConfiguration('selected_source')
    }
]
```

============================================================
EXPECTED STRUCTURE
============================================================

The resulting launch relationship must be:

```text
microphone_system.launch.py
│
├── microphone_array_broadcaster
│     └── /microphone_array/audio/asr
│
├── pc_microphone_node
│     └── /pc_microphone/audio/asr
│
└── audio_source_selector
      ├── subscribes /microphone_array/audio/asr
      ├── subscribes /pc_microphone/audio/asr
      └── publishes /stt/audio/input
```

Do not launch STT.

Do not launch microphone supervisor.

Do not launch USB control probe.

Do not launch acceptance nodes.

Do not launch speaker nodes.

============================================================
DISTRIBUTED ROBOT NOTE
============================================================

The real robot architecture is distributed.

XVF3800 physically belongs to the Jetson.

PC microphone physically belongs to WinDevPC / WSL2.

Therefore this same launch file must support disabling individual components.

Example Jetson usage:

```bash
ros2 launch humanoid_microphone microphone_system.launch.py \
  enable_xvf3800:=true \
  enable_pc_microphone:=false \
  enable_selector:=false
```

Example WinDevPC usage:

```bash
ros2 launch humanoid_microphone microphone_system.launch.py \
  enable_xvf3800:=false \
  enable_pc_microphone:=true \
  enable_selector:=true \
  selected_source:=pc
```

For local development where all three components are available:

```bash
ros2 launch humanoid_microphone microphone_system.launch.py \
  enable_xvf3800:=true \
  enable_pc_microphone:=true \
  enable_selector:=true \
  selected_source:=pc
```

Do not add SSH, remote execution, or machine-management logic.

The launch file launches processes only on the machine where it is executed.

============================================================
NODE OUTPUT
============================================================

Set:

`output='screen'`

for all three nodes.

Do not add respawn behavior unless it is already required by the existing nodes.

Do not introduce namespaces.

Do not remap existing topics.

============================================================
DO NOT CHANGE TOPICS
============================================================

Keep exactly:

XVF3800:

`/microphone_array/audio/asr`

PC microphone:

`/pc_microphone/audio/asr`

Selector output:

`/stt/audio/input`

No remapping is required.

============================================================
NO NODE IMPLEMENTATION CHANGES
============================================================

The three nodes already exist.

Do not modify their source code.

Do not change:
- parameters inside their implementation
- QoS
- callbacks
- audio format
- topic names
- node names

This task is launch orchestration only.

============================================================
FILE CREATION
============================================================

Create exactly:

`src/humanoid_microphone/launch/microphone_system.launch.py`

Do not create any other file.

============================================================
BEFORE WRITING
============================================================

First inspect, read-only:

```bash
ls -l src/humanoid_microphone/launch
```

and verify the following existing files are present:

```text
config/microphone_broadcaster.yaml
config/pc_microphone.yaml
config/audio_source_selector.yaml
```

Also verify executables:

```bash
ros2 pkg executables humanoid_microphone
```

Confirm these exist:

```text
microphone_array_broadcaster
pc_microphone_node
audio_source_selector
```

If one does not exist, report it.

Do not modify another file to compensate.

============================================================
VALIDATE PYTHON SYNTAX
============================================================

After creating only the launch file, run:

```bash
python3 -m py_compile \
  src/humanoid_microphone/launch/microphone_system.launch.py
```

It must pass.

============================================================
BUILD
============================================================

Because the package already installs the entire `launch` directory, do not modify CMakeLists.txt.

Build only:

```bash
source /opt/ros/humble/setup.bash
source install/setup.bash

colcon build \
  --packages-select humanoid_microphone \
  --symlink-install
```

Do not rebuild unrelated packages.

Do not clean the workspace.

============================================================
POST-BUILD VALIDATION
============================================================

After build:

```bash
source install/setup.bash
```

Verify:

```bash
ls -l \
  install/humanoid_microphone/share/humanoid_microphone/launch/microphone_system.launch.py
```

Then verify launch arguments with:

```bash
ros2 launch humanoid_microphone \
  microphone_system.launch.py \
  --show-args
```

Expected arguments must include:

```text
enable_xvf3800
enable_pc_microphone
enable_selector
selected_source
```

============================================================
RUNTIME TEST 1 - PC + SELECTOR
============================================================

Run:

```bash
ros2 launch humanoid_microphone \
  microphone_system.launch.py \
  enable_xvf3800:=false \
  enable_pc_microphone:=true \
  enable_selector:=true \
  selected_source:=pc
```

Expected nodes:

```text
/pc_microphone_node
/audio_source_selector
```

Expected NOT running from this launch:

```text
/microphone_array_broadcaster
```

Expected route:

```text
/pc_microphone/audio/asr
        ↓
/audio_source_selector
        ↓
/stt/audio/input
```

============================================================
RUNTIME TEST 2 - XVF3800 + SELECTOR
============================================================

When XVF3800 hardware is available, run:

```bash
ros2 launch humanoid_microphone \
  microphone_system.launch.py \
  enable_xvf3800:=true \
  enable_pc_microphone:=false \
  enable_selector:=true \
  selected_source:=xvf3800
```

Expected route:

```text
/microphone_array/audio/asr
        ↓
/audio_source_selector
        ↓
/stt/audio/input
```

============================================================
RUNTIME TEST 3 - ALL THREE
============================================================

When both microphone backends are available on the same environment:

```bash
ros2 launch humanoid_microphone \
  microphone_system.launch.py \
  enable_xvf3800:=true \
  enable_pc_microphone:=true \
  enable_selector:=true \
  selected_source:=pc
```

Expected nodes:

```text
/microphone_array_broadcaster
/pc_microphone_node
/audio_source_selector
```

The selector must determine which existing audio stream is forwarded.

The launch file itself must not mix audio.

============================================================
GIT / CHANGE AUDIT
============================================================

Before and after implementation run:

```bash
git status --short
```

After implementation, the ONLY new/changed file from this task must be:

```text
src/humanoid_microphone/launch/microphone_system.launch.py
```

Show:

```bash
git diff -- \
  src/humanoid_microphone/launch/microphone_system.launch.py
```

Do not modify or stage any other file.

Do not commit.

Do not push.

============================================================
SUCCESS CONDITION
============================================================

The task passes only if exactly ONE file was created:

`src/humanoid_microphone/launch/microphone_system.launch.py`

and that launch file can conditionally start the three already-existing nodes:

```text
/microphone_array_broadcaster
/pc_microphone_node
/audio_source_selector
```

using:

```text
enable_xvf3800
enable_pc_microphone
enable_selector
selected_source
```

without modifying any existing source, config, CMake, package, message, STT, or other subsystem.

Stay strictly within this one-file launch task.

The key instruction is: **only `microphone_system.launch.py` may change**. Since your package already installs the whole `launch` directory, Claude should not need to touch `CMakeLists.txt`.



---
Powered by [ChatGPT Exporter](https://www.chatgptexporter.com)