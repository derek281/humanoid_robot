#!/usr/bin/env python3

import json
import math
import os
import platform
import shutil
import socket
import time
from pathlib import Path
from typing import Optional

import rclpy
from rclpy.node import Node
from rclpy.executors import ExternalShutdownException
from std_msgs.msg import String


class NanoPcComputeMonitor(Node):

    def __init__(self) -> None:
        super().__init__("nanopc_compute_monitor")

        self.declare_parameter(
            "runtime_mode",
            "virtual",
        )

        self.declare_parameter(
            "output_topic",
            "/humanoid/compute/nanopc",
        )
        self.declare_parameter(
            "publish_rate_hz",
            2.0,
        )
        self.declare_parameter(
            "disk_path",
            "/",
        )
        self.declare_parameter(
            "target",
            "NanoPC T6",
        )
        self.declare_parameter(
            "role",
            "CONTROL_SAFETY_AUTHORITY",
        )
        self.declare_parameter(
            "soc",
            "Rockchip RK3588",
        )

        self.declare_parameter(
            "warning_temperature_c",
            75.0,
        )
        self.declare_parameter(
            "critical_temperature_c",
            85.0,
        )

        # Keep these false for the current WinDevPC test.
        # Change them only when running on the physical NanoPC T6.
        self.declare_parameter(
            "simulation_only",
            True,
        )
        self.declare_parameter(
            "physical_nanopc",
            False,
        )
        self.declare_parameter(
            "physical_transport",
            False,
        )

        self.output_topic = str(
            self.get_parameter(
                "output_topic"
            ).value
        )

        self.publish_rate_hz = float(
            self.get_parameter(
                "publish_rate_hz"
            ).value
        )

        self.disk_path = str(
            self.get_parameter(
                "disk_path"
            ).value
        )

        if (
            not math.isfinite(self.publish_rate_hz)
            or self.publish_rate_hz <= 0.0
        ):
            raise RuntimeError(
                "publish_rate_hz must be > 0"
            )

        self.runtime_mode = str(
            self.get_parameter(
                "runtime_mode"
            ).value
        ).strip().lower()

        if self.runtime_mode not in (
            "virtual",
            "real",
        ):
            raise RuntimeError(
                "runtime_mode must be virtual or real"
            )

        self.publisher = self.create_publisher(
            String,
            self.output_topic,
            10,
        )

        self.sequence = 0

        self.previous_cpu_total: Optional[int] = None
        self.previous_cpu_idle: Optional[int] = None

        self.last_publish_monotonic: Optional[float] = None
        self.observed_rate_hz: Optional[float] = None

        self.timer = self.create_timer(
            1.0 / self.publish_rate_hz,
            self.publish_telemetry,
        )

        self.get_logger().info(
            "NanoPC T6 compute monitor started"
        )
        self.get_logger().info(
            f"output_topic={self.output_topic}"
        )
        self.get_logger().info(
            f"configured_rate_hz={self.publish_rate_hz:.2f}"
        )
        self.get_logger().info(
            "metrics_source=Linux /proc + /sys"
        )

    def read_cpu_percent(
        self,
    ) -> Optional[float]:

        try:
            line = (
                Path("/proc/stat")
                .read_text()
                .splitlines()[0]
            )

            fields = line.split()

            if (
                not fields
                or fields[0] != "cpu"
            ):
                return None

            values = [
                int(value)
                for value in fields[1:]
            ]

            if len(values) < 4:
                return None

            idle = values[3]

            if len(values) > 4:
                idle += values[4]

            total = sum(values)

            if (
                self.previous_cpu_total is None
                or self.previous_cpu_idle is None
            ):
                self.previous_cpu_total = total
                self.previous_cpu_idle = idle
                return None

            total_delta = (
                total
                - self.previous_cpu_total
            )

            idle_delta = (
                idle
                - self.previous_cpu_idle
            )

            self.previous_cpu_total = total
            self.previous_cpu_idle = idle

            if total_delta <= 0:
                return None

            busy_delta = (
                total_delta
                - idle_delta
            )

            value = (
                100.0
                * busy_delta
                / total_delta
            )

            return max(
                0.0,
                min(
                    100.0,
                    value,
                ),
            )

        except (
            OSError,
            ValueError,
            IndexError,
        ):
            return None

    @staticmethod
    def read_ram_percent(
    ) -> Optional[float]:

        try:
            values = {}

            for line in (
                Path("/proc/meminfo")
                .read_text()
                .splitlines()
            ):
                if ":" not in line:
                    continue

                key, raw = line.split(
                    ":",
                    1,
                )

                fields = raw.strip().split()

                if fields:
                    values[key] = float(
                        fields[0]
                    )

            total = values.get(
                "MemTotal"
            )

            available = values.get(
                "MemAvailable"
            )

            if (
                total is None
                or available is None
                or total <= 0.0
            ):
                return None

            return (
                100.0
                * (total - available)
                / total
            )

        except (
            OSError,
            ValueError,
        ):
            return None

    def read_disk_percent(
        self,
    ) -> Optional[float]:

        try:
            usage = shutil.disk_usage(
                self.disk_path
            )

            if usage.total <= 0:
                return None

            return (
                100.0
                * usage.used
                / usage.total
            )

        except OSError:
            return None

    @staticmethod
    def read_uptime_sec(
    ) -> Optional[float]:

        try:
            return float(
                Path("/proc/uptime")
                .read_text()
                .split()[0]
            )

        except (
            OSError,
            ValueError,
            IndexError,
        ):
            return None

    @staticmethod
    def read_load_1m(
    ) -> Optional[float]:

        try:
            return float(
                Path("/proc/loadavg")
                .read_text()
                .split()[0]
            )

        except (
            OSError,
            ValueError,
            IndexError,
        ):
            return None

    @staticmethod
    def read_temperature_c(
    ) -> Optional[float]:

        temperatures = []

        try:
            zones = sorted(
                Path(
                    "/sys/class/thermal"
                ).glob(
                    "thermal_zone*"
                )
            )
        except OSError:
            return None

        for zone in zones:
            temp_file = zone / "temp"

            if not temp_file.exists():
                continue

            try:
                raw = float(
                    temp_file
                    .read_text()
                    .strip()
                )
            except (
                OSError,
                ValueError,
            ):
                continue

            value = (
                raw / 1000.0
                if raw > 1000.0
                else raw
            )

            if (
                math.isfinite(value)
                and -20.0 <= value <= 150.0
            ):
                temperatures.append(
                    value
                )

        if not temperatures:
            return None

        # Do not assume a fixed thermal_zone number.
        # Use the hottest valid zone.
        return max(
            temperatures
        )

    def get_thermal_state(
        self,
        temperature_c: Optional[float],
    ) -> str:

        if temperature_c is None:
            return "UNKNOWN"

        warning = float(
            self.get_parameter(
                "warning_temperature_c"
            ).value
        )

        critical = float(
            self.get_parameter(
                "critical_temperature_c"
            ).value
        )

        if temperature_c >= critical:
            return "CRITICAL"

        if temperature_c >= warning:
            return "WARNING"

        return "NORMAL"

    @staticmethod
    def safe_number(
        value: Optional[float],
    ) -> Optional[float]:

        if (
            value is None
            or not math.isfinite(value)
        ):
            return None

        return float(value)

    def update_rate(
        self,
    ) -> None:

        now = time.monotonic()

        if self.last_publish_monotonic is not None:
            period = (
                now
                - self.last_publish_monotonic
            )

            if period > 0.0:
                rate = 1.0 / period

                if self.observed_rate_hz is None:
                    self.observed_rate_hz = rate
                else:
                    self.observed_rate_hz = (
                        0.9
                        * self.observed_rate_hz
                        +
                        0.1
                        * rate
                    )

        self.last_publish_monotonic = now

    def publish_telemetry(
        self,
    ) -> None:

        self.update_rate()

        cpu_percent = (
            self.read_cpu_percent()
        )

        ram_percent = (
            self.read_ram_percent()
        )

        disk_percent = (
            self.read_disk_percent()
        )

        temperature_c = (
            self.read_temperature_c()
        )

        load_1m = (
            self.read_load_1m()
        )

        uptime_sec = (
            self.read_uptime_sec()
        )

        thermal_state = (
            self.get_thermal_state(
                temperature_c
            )
        )

        payload = {
            "schema_version":
                "humanoid.compute.nanopc.v1",

            "timestamp_unix":
                time.time(),

            "sequence":
                self.sequence,

            "online":
                True,

            "runtime_mode":
                self.runtime_mode,

            "target":
                str(
                    self.get_parameter(
                        "target"
                    ).value
                ),

            "hostname":
                socket.gethostname(),

            "role":
                str(
                    self.get_parameter(
                        "role"
                    ).value
                ),

            "soc":
                str(
                    self.get_parameter(
                        "soc"
                    ).value
                ),

            "architecture":
                platform.machine(),

            "cpu_cores":
                os.cpu_count(),

            "cpu_percent":
                self.safe_number(
                    cpu_percent
                ),

            "ram_percent":
                self.safe_number(
                    ram_percent
                ),

            "temperature_c":
                self.safe_number(
                    temperature_c
                ),

            "disk_percent":
                self.safe_number(
                    disk_percent
                ),

            "load_1m":
                self.safe_number(
                    load_1m
                ),

            "uptime_sec":
                self.safe_number(
                    uptime_sec
                ),

            "thermal_state":
                thermal_state,

            # Generic Linux does not expose one universal
            # RK3588 throttling flag, so do not fake it.
            "throttled":
                None,

            "throttling_verified":
                False,

            "configured_rate_hz":
                self.publish_rate_hz,

            "observed_rate_hz":
                self.safe_number(
                    self.observed_rate_hz
                ),

            "host_metrics":
                True,

            "simulation_only":
                bool(
                    self.get_parameter(
                        "simulation_only"
                    ).value
                ),

            "virtual_fixture":
                False,

            "physical_nanopc":
                bool(
                    self.get_parameter(
                        "physical_nanopc"
                    ).value
                ),

            # Monitoring node never commands hardware.
            "physical_output":
                False,

            "physical_transport":
                bool(
                    self.get_parameter(
                        "physical_transport"
                    ).value
                ),
        }

        message = String()

        message.data = json.dumps(
            payload,
            separators=(
                ",",
                ":",
            ),
            allow_nan=False,
        )

        self.publisher.publish(
            message
        )

        self.sequence += 1


def main(
    args=None,
) -> None:

    rclpy.init(
        args=args
    )

    node = NanoPcComputeMonitor()

    try:
        rclpy.spin(
            node
        )

    except (KeyboardInterrupt, ExternalShutdownException):
        pass

    finally:
        node.destroy_node()

        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
