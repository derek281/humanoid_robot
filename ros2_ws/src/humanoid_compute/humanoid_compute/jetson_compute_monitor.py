"""Humanoid Jetson compute telemetry monitor.

Publishes canonical compute telemetry JSON on:
  /humanoid/compute/jetson

Modes:
  auto     - physical when NVIDIA tegrastats is available, else virtual
  virtual  - generic Linux CPU/RAM/disk + deterministic virtual GPU metrics
  physical - generic Linux CPU/RAM/disk + NVIDIA tegrastats GPU/temp/power

No actuator or safety authority.
"""

from __future__ import annotations

import json
import math
import os
import re
import shutil
import socket
import subprocess
import threading
import time
from pathlib import Path
from typing import Dict, Optional, Tuple

import rclpy
from rclpy.node import Node
from std_msgs.msg import String


DEFAULT_TOPIC = "/humanoid/compute/jetson"


def read_proc_stat() -> Optional[Tuple[int, int]]:
    try:
        line = Path("/proc/stat").read_text(
            encoding="utf-8"
        ).splitlines()[0]
        parts = line.split()
        if not parts or parts[0] != "cpu":
            return None
        values = [int(x) for x in parts[1:]]
        total = sum(values)
        idle = values[3]
        if len(values) > 4:
            idle += values[4]
        return total, idle
    except Exception:
        return None


def read_memory() -> Tuple[float, float, float]:
    try:
        values: Dict[str, int] = {}
        for line in Path("/proc/meminfo").read_text(
            encoding="utf-8"
        ).splitlines():
            if ":" not in line:
                continue
            key, value = line.split(":", 1)
            token = value.strip().split()[0]
            values[key] = int(token)

        total_kb = float(values.get("MemTotal", 0))
        available_kb = float(
            values.get(
                "MemAvailable",
                values.get("MemFree", 0),
            )
        )
        used_kb = max(0.0, total_kb - available_kb)

        percent = (
            100.0 * used_kb / total_kb
            if total_kb > 0.0
            else 0.0
        )

        return (
            percent,
            used_kb / 1024.0,
            total_kb / 1024.0,
        )
    except Exception:
        return 0.0, 0.0, 0.0


def read_thermal_c() -> Optional[float]:
    candidates = sorted(
        Path("/sys/class/thermal").glob(
            "thermal_zone*/temp"
        )
    )
    values = []

    for path in candidates:
        try:
            raw = float(
                path.read_text(
                    encoding="utf-8"
                ).strip()
            )
            if raw > 1000.0:
                raw /= 1000.0
            if 0.0 < raw < 150.0:
                values.append(raw)
        except Exception:
            continue

    if not values:
        return None

    return max(values)


def read_uptime_sec() -> float:
    try:
        return float(
            Path("/proc/uptime")
            .read_text(encoding="utf-8")
            .split()[0]
        )
    except Exception:
        return 0.0


def thermal_state(temp_c: float) -> str:
    if temp_c < 75.0:
        return "NORMAL"
    if temp_c < 85.0:
        return "WARM"
    if temp_c < 90.0:
        return "HOT"
    return "CRITICAL"


class TegraStatsReader:

    def __init__(self, interval_ms: int = 500):
        self._interval_ms = int(interval_ms)
        self._process = None
        self._thread = None
        self._stop = threading.Event()
        self._lock = threading.Lock()
        self._latest = ""

    @property
    def available(self) -> bool:
        return shutil.which("tegrastats") is not None

    def start(self) -> None:
        if not self.available:
            return

        try:
            self._process = subprocess.Popen(
                [
                    "tegrastats",
                    "--interval",
                    str(self._interval_ms),
                ],
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                bufsize=1,
            )
        except Exception:
            self._process = None
            return

        self._thread = threading.Thread(
            target=self._reader_loop,
            daemon=True,
        )
        self._thread.start()

    def _reader_loop(self) -> None:
        process = self._process
        if process is None or process.stdout is None:
            return

        while not self._stop.is_set():
            line = process.stdout.readline()
            if not line:
                if process.poll() is not None:
                    break
                time.sleep(0.05)
                continue

            with self._lock:
                self._latest = line.strip()

    def latest(self) -> str:
        with self._lock:
            return self._latest

    def stop(self) -> None:
        self._stop.set()

        process = self._process
        if process is not None:
            try:
                process.terminate()
            except Exception:
                pass

            try:
                process.wait(timeout=1.0)
            except Exception:
                try:
                    process.kill()
                except Exception:
                    pass

        self._process = None


def parse_tegrastats(
    line: str,
) -> Dict[str, Optional[float]]:

    result: Dict[str, Optional[float]] = {
        "gpu_percent": None,
        "cpu_temperature_c": None,
        "gpu_temperature_c": None,
        "power_w": None,
    }

    if not line:
        return result

    match = re.search(
        r"GR3D_FREQ\s+([0-9]+(?:\.[0-9]+)?)%",
        line,
    )
    if match:
        result["gpu_percent"] = float(match.group(1))

    match = re.search(
        r"(?:CPU|cpu)@([0-9]+(?:\.[0-9]+)?)C",
        line,
    )
    if match:
        result["cpu_temperature_c"] = float(
            match.group(1)
        )

    match = re.search(
        r"(?:GPU|gpu)@([0-9]+(?:\.[0-9]+)?)C",
        line,
    )
    if match:
        result["gpu_temperature_c"] = float(
            match.group(1)
        )

    match = re.search(
        r"VDD_IN\s+([0-9]+(?:\.[0-9]+)?)mW",
        line,
    )
    if match:
        result["power_w"] = (
            float(match.group(1)) / 1000.0
        )

    return result


class JetsonComputeMonitor(Node):

    def __init__(self) -> None:
        super().__init__("jetson_compute_monitor")

        self.declare_parameter(
            "topic",
            DEFAULT_TOPIC,
        )
        self.declare_parameter(
            "mode",
            "auto",
        )
        self.declare_parameter(
            "publish_rate_hz",
            2.0,
        )

        self.topic = str(
            self.get_parameter("topic").value
        )

        requested_mode = str(
            self.get_parameter("mode").value
        ).strip().lower()

        self.publish_rate_hz = float(
            self.get_parameter(
                "publish_rate_hz"
            ).value
        )

        if requested_mode not in (
            "auto",
            "virtual",
            "physical",
        ):
            raise ValueError(
                "mode must be auto, virtual, or physical"
            )

        if self.publish_rate_hz <= 0.0:
            raise ValueError(
                "publish_rate_hz must be > 0"
            )

        self.tegrastats = TegraStatsReader(
            interval_ms=max(
                100,
                int(
                    1000.0 /
                    self.publish_rate_hz
                ),
            )
        )

        self.tegrastats_available = (
            self.tegrastats.available
        )

        if requested_mode == "auto":
            self.mode = (
                "physical"
                if self.tegrastats_available
                else "virtual"
            )
        else:
            self.mode = requested_mode

        if (
            self.mode == "physical"
            and not self.tegrastats_available
        ):
            self.get_logger().warning(
                "physical mode requested but tegrastats "
                "was not found; GPU/Jetson-specific metrics "
                "will be unavailable"
            )

        if self.tegrastats_available:
            self.tegrastats.start()

        self.publisher = self.create_publisher(
            String,
            self.topic,
            10,
        )

        self.sequence = 0
        self._last_cpu = read_proc_stat()

        self.timer = self.create_timer(
            1.0 / self.publish_rate_hz,
            self._publish,
        )

        self.get_logger().info(
            "Jetson compute monitor started"
        )
        self.get_logger().info(
            f"topic={self.topic}"
        )
        self.get_logger().info(
            f"mode={self.mode}"
        )
        self.get_logger().info(
            "tegrastats="
            + (
                "available"
                if self.tegrastats_available
                else "unavailable"
            )
        )
        self.get_logger().info(
            f"publish_rate_hz={self.publish_rate_hz:.2f}"
        )

    def _cpu_percent(self) -> float:
        current = read_proc_stat()

        if current is None:
            return 0.0

        previous = self._last_cpu
        self._last_cpu = current

        if previous is None:
            return 0.0

        total_delta = current[0] - previous[0]
        idle_delta = current[1] - previous[1]

        if total_delta <= 0:
            return 0.0

        busy = (
            100.0
            * (total_delta - idle_delta)
            / total_delta
        )

        return max(
            0.0,
            min(100.0, busy),
        )

    def _virtual_metrics(
        self,
        now: float,
    ) -> Tuple[float, float, float]:

        gpu_percent = (
            35.0
            + 18.0
            * math.sin(now / 5.0)
        )

        gpu_temp = (
            45.0
            + 4.0
            * math.sin(now / 9.0)
        )

        power_w = (
            12.0
            + 2.0
            * math.sin(now / 7.0)
        )

        return (
            max(0.0, min(100.0, gpu_percent)),
            gpu_temp,
            power_w,
        )

    def _publish(self) -> None:
        now = time.time()

        cpu_percent = self._cpu_percent()

        (
            ram_percent,
            ram_used_mb,
            ram_total_mb,
        ) = read_memory()

        try:
            disk = shutil.disk_usage("/")
            disk_percent = (
                100.0 * disk.used / disk.total
                if disk.total > 0
                else 0.0
            )
        except Exception:
            disk_percent = 0.0

        try:
            load_1m, load_5m, load_15m = (
                os.getloadavg()
            )
        except Exception:
            load_1m = 0.0
            load_5m = 0.0
            load_15m = 0.0

        generic_temp = read_thermal_c()

        tegra = parse_tegrastats(
            self.tegrastats.latest()
        )

        if self.mode == "physical":
            gpu_percent = (
                tegra["gpu_percent"]
                if tegra["gpu_percent"] is not None
                else 0.0
            )

            cpu_temp = (
                tegra["cpu_temperature_c"]
                if tegra["cpu_temperature_c"] is not None
                else (
                    generic_temp
                    if generic_temp is not None
                    else 0.0
                )
            )

            gpu_temp = (
                tegra["gpu_temperature_c"]
                if tegra["gpu_temperature_c"] is not None
                else cpu_temp
            )

            power_w = (
                tegra["power_w"]
                if tegra["power_w"] is not None
                else 0.0
            )

            physical_jetson = (
                self.tegrastats_available
            )

            simulation_only = False
            virtual_fixture = False
            gpu_architecture = "NVIDIA Jetson Orin"
            gpu_source = (
                "tegrastats"
                if self.tegrastats_available
                else "unavailable"
            )

        else:
            (
                gpu_percent,
                gpu_temp,
                power_w,
            ) = self._virtual_metrics(now)

            cpu_temp = (
                generic_temp
                if generic_temp is not None
                else 44.0
            )

            physical_jetson = False
            simulation_only = True
            virtual_fixture = True
            gpu_architecture = (
                "Virtual NVIDIA Jetson Orin"
            )
            gpu_source = "virtual_fixture"

        hottest = max(
            float(cpu_temp),
            float(gpu_temp),
        )

        state = thermal_state(hottest)

        # This is an explicit estimate, not a hardware
        # throttling flag. It is kept boolean for the
        # existing dashboard display contract.
        throttled = state in (
            "HOT",
            "CRITICAL",
        )

        payload = {
            "schema_version":
                "humanoid.compute.jetson.v2",

            "timestamp_unix":
                now,

            "sequence":
                self.sequence,

            "online":
                True,

            "hostname":
                socket.gethostname(),

            "mode":
                self.mode,

            "cpu_percent":
                round(cpu_percent, 3),

            "gpu_percent":
                round(float(gpu_percent), 3),

            "ram_percent":
                round(ram_percent, 3),

            "disk_percent":
                round(disk_percent, 3),

            "cpu_temperature_c":
                round(float(cpu_temp), 3),

            "gpu_temperature_c":
                round(float(gpu_temp), 3),

            "gpu_architecture":
                gpu_architecture,

            "thermal_state":
                state,

            "throttled":
                throttled,

            "throttled_source":
                "temperature_policy_estimate",

            "power_w":
                round(float(power_w), 3),

            "ram_used_mb":
                round(ram_used_mb, 1),

            "ram_total_mb":
                round(ram_total_mb, 1),

            "load_1m":
                round(float(load_1m), 3),

            "load_5m":
                round(float(load_5m), 3),

            "load_15m":
                round(float(load_15m), 3),

            "uptime_sec":
                round(read_uptime_sec(), 1),

            "observed_rate_hz":
                self.publish_rate_hz,

            "metrics_source":
                (
                    "linux+tegrastats"
                    if self.mode == "physical"
                    else "linux+virtual_gpu_fixture"
                ),

            "gpu_source":
                gpu_source,

            "tegrastats_available":
                self.tegrastats_available,

            "simulation_only":
                simulation_only,

            "virtual_fixture":
                virtual_fixture,

            "physical_jetson":
                physical_jetson,

            "host_metrics":
                True,

            "actuator_authority":
                False,

            "physical_output":
                False,

            "physical_transport":
                physical_jetson,
        }

        message = String()
        message.data = json.dumps(
            payload,
            separators=(",", ":"),
        )

        self.publisher.publish(message)
        self.sequence += 1

    def destroy_node(self):
        self.tegrastats.stop()
        return super().destroy_node()


def main(args=None) -> None:
    rclpy.init(args=args)

    node = JetsonComputeMonitor()

    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()

        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
