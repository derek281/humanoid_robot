from __future__ import annotations

import asyncio
import math
import time

from .database import JOINTS, STATE_JOINTS, list_poses


from .joint_limits import validate_joint_command
from .control_contract import default_sim_kd, default_sim_kp


class Runtime:
    def __init__(self):
        # ------------------------------------------------------------
        # Base velocity command state
        # ------------------------------------------------------------
        self.vx = 0.0
        self.vy = 0.0
        self.wz = 0.0

        # ------------------------------------------------------------
        # Command arbitration
        # ------------------------------------------------------------
        self.command_source = "NONE"
        self.command_timestamp = time.monotonic()
        self.command_timeout_sec = 0.50

        self.command_priorities = {
            "NONE": 0,
            "DASHBOARD": 10,
            "ACTION": 20,
            "JOYSTICK": 30,
            "STOP": 100,
        }

        # ------------------------------------------------------------
        # Robot / action state
        # ------------------------------------------------------------
        self.robot_mode = "STANDING"
        self.action_task = None

        self.action_state = {
            "state": "IDLE",
            "action_name": None,
            "step_index": 0,
            "step_count": 0,
            "progress": 0.0,
        }

        # ------------------------------------------------------------
        # Joint state
        #
        # q     = simulated measured joint position
        # q_des = desired joint position
        # ------------------------------------------------------------
        self.q = {
            name: 0.0
            for name in STATE_JOINTS
        }

        self.dq = {
            name: 0.0
            for name in STATE_JOINTS
        }

        self.effort = {
            name: 0.0
            for name in STATE_JOINTS
        }

        self.q_des = {
            name: 0.0
            for name in JOINTS
        }

        # Latest ROS /joint_states reception status.
        self.ros_joint_stamp = 0.0
        self.ros_joint_active = False
        self.ros_joint_timeout_sec = 0.50

        # ------------------------------------------------------------
        # Simulated joint-control parameters
        # ------------------------------------------------------------
        self.kp = {
            name: default_sim_kp(name)
            for name in JOINTS
        }

        self.kd = {
            name: default_sim_kd(name)
            for name in JOINTS
        }

        self.tau_ff = {
            name: 0.0
            for name in JOINTS
        }

        self.start = time.monotonic()

        # Layer 09-10.60E.26D.8F:
        # dashboard-only ENCOS auxiliary telemetry.
        self.current_a = {
            name: None
            for name in JOINTS
        }

        self.estimated_torque_raw_nm = {
            name: None
            for name in JOINTS
        }

        self.motor_temperature_c = {
            name: None
            for name in JOINTS
        }

        self.mos_temperature_c = {
            name: None
            for name in JOINTS
        }

        self.ros_joint_aux_stamp = 0.0
        self.ros_joint_aux_active = False
        self.ros_joint_aux_timeout_sec = 0.75

        # Fail closed until real torque constants are verified.
        self.torque_constants_verified = False

    # ==============================================================
    # Calibration
    # ==============================================================




    # ==============================================================
    # Command arbitration
    # ==============================================================

    def command_priority(self, source: str) -> int:
        return self.command_priorities.get(
            source.upper(),
            -1,
        )

    def set_velocity_command(
        self,
        *,
        source: str,
        vx: float,
        vy: float,
        wz: float,
    ):
        source = source.upper()

        if source not in self.command_priorities:
            return {
                "accepted": False,
                "reason": "unknown command source",
            }

        current_priority = self.command_priority(
            self.command_source
        )

        incoming_priority = self.command_priority(source)

        now = time.monotonic()

        current_expired = (
            now - self.command_timestamp
            > self.command_timeout_sec
        )

        if (
            self.command_source != "NONE"
            and not current_expired
            and incoming_priority < current_priority
        ):
            return {
                "accepted": False,
                "reason": (
                    f"{source} priority "
                    f"{incoming_priority} < "
                    f"{self.command_source} priority "
                    f"{current_priority}"
                ),
            }

        self.command_source = source
        self.command_timestamp = now

        self.vx = vx
        self.vy = vy
        self.wz = wz

        return {
            "accepted": True,
            "reason": "accepted",
        }

    def stop_command(self):
        self.vx = 0.0
        self.vy = 0.0
        self.wz = 0.0

        self.command_source = "STOP"
        self.command_timestamp = time.monotonic()

    def apply_command_watchdog(self):
        if self.command_source in {
            "NONE",
            "STOP",
        }:
            return

        age = (
            time.monotonic()
            - self.command_timestamp
        )

        if age > self.command_timeout_sec:
            self.vx = 0.0
            self.vy = 0.0
            self.wz = 0.0

            self.command_source = "NONE"

    # ==============================================================
    # ROS joint-state input
    # ==============================================================

    def update_joint_states(
        self,
        names,
        positions,
        velocities=None,
        efforts=None,
    ):
        """Update measured state from ROS /joint_states.

        ROS canonical joint names use the '_joint' suffix, for example:

            left_hip_yaw_joint

        The current dashboard contract uses:

            left_hip_yaw

        Therefore canonical ROS names are translated before storing them.
        Unknown joints are intentionally ignored.
        """

        velocities = velocities or []
        efforts = efforts or []

        accepted = 0

        for i, ros_name in enumerate(names):

            # ------------------------------------------------------------
            # ROS canonical name -> dashboard name
            #
            # left_hip_yaw_joint -> left_hip_yaw
            # left_knee_joint    -> left_knee
            # ------------------------------------------------------------
            if ros_name.endswith("_joint"):
                name = ros_name[:-6]
            else:
                name = ros_name

            if name not in self.q:
                continue

            if i < len(positions):
                self.q[name] = float(
                    positions[i]
                )

            if i < len(velocities):
                self.dq[name] = float(
                    velocities[i]
                )

            if i < len(efforts):
                self.effort[name] = float(
                    efforts[i]
                )

            accepted += 1

        if accepted > 0:
            self.ros_joint_stamp = (
                time.monotonic()
            )

            self.ros_joint_active = True

        return accepted
        """Update measured joint state from ROS /joint_states."""

        velocities = velocities or []
        efforts = efforts or []

        accepted = 0

        for i, name in enumerate(names):
            if name not in self.q:
                continue

            if i < len(positions):
                self.q[name] = float(
                    positions[i]
                )

            if i < len(velocities):
                self.dq[name] = float(
                    velocities[i]
                )

            if i < len(efforts):
                self.effort[name] = float(
                    efforts[i]
                )

            accepted += 1

        if accepted > 0:
            self.ros_joint_stamp = (
                time.monotonic()
            )
            self.ros_joint_active = True

        return accepted

    def update_joint_aux_states(
        self,
        names,
        currents=None,
        estimated_torques=None,
        motor_temperatures=None,
        mos_temperatures=None,
    ):
        # /joint_states remains canonical for q/dq.
        currents = currents or []
        estimated_torques = (
            estimated_torques or []
        )
        motor_temperatures = (
            motor_temperatures or []
        )
        mos_temperatures = (
            mos_temperatures or []
        )

        accepted = 0

        def finite_or_none(value):
            if value is None:
                return None

            try:
                number = float(value)
            except (TypeError, ValueError):
                return None

            if not math.isfinite(number):
                return None

            return number

        for i, ros_name in enumerate(names):

            if ros_name.endswith("_joint"):
                name = ros_name[:-6]
            else:
                name = ros_name

            if name not in self.q:
                continue

            if i < len(currents):
                self.current_a[name] = (
                    finite_or_none(
                        currents[i]
                    )
                )

            if i < len(estimated_torques):
                self.estimated_torque_raw_nm[name] = (
                    finite_or_none(
                        estimated_torques[i]
                    )
                )

            if i < len(motor_temperatures):
                self.motor_temperature_c[name] = (
                    finite_or_none(
                        motor_temperatures[i]
                    )
                )

            if i < len(mos_temperatures):
                self.mos_temperature_c[name] = (
                    finite_or_none(
                        mos_temperatures[i]
                    )
                )

            accepted += 1

        if accepted > 0:
            self.ros_joint_aux_stamp = (
                time.monotonic()
            )

            self.ros_joint_aux_active = True

        return accepted

    def ros_joint_aux_state_is_fresh(
        self,
    ) -> bool:

        if not self.ros_joint_aux_active:
            return False

        return (
            time.monotonic()
            - self.ros_joint_aux_stamp
            <= self.ros_joint_aux_timeout_sec
        )

    def ros_joint_state_is_fresh(self) -> bool:
        if not self.ros_joint_active:
            return False

        return (
            time.monotonic()
            - self.ros_joint_stamp
            <= self.ros_joint_timeout_sec
        )

    # ==============================================================
    # Telemetry
    # ==============================================================


    def _battery_telemetry(self):
        """
        Read the canonical physical-BMS dashboard snapshot.

        Contract:

            /humanoid/state/power
                ->
            /dashboard_bms_snapshot_bridge
                ->
            /tmp/humanoid_dashboard/bms_telemetry.json

        Missing/invalid measurements remain None.  Never convert unavailable
        physical measurements to numeric zero, because zero is a legitimate
        electrical value and would misrepresent the state of the BMS.
        """

        import json
        from pathlib import Path
        import time

        snapshot_path = Path(
            "/tmp/humanoid_dashboard/bms_telemetry.json"
        )

        unavailable = {
            "percentage": None,
            "voltage": None,
            "current": None,
            "temperature": None,
            "state": "UNAVAILABLE",
            "bms_ok": False,
            "present": False,
            "input_fresh": False,
            "state_valid": False,
            "health_state": 0,
            "health_state_name": "UNKNOWN",
            "status_message": "BMS telemetry unavailable.",
        }

        try:
            data = json.loads(
                snapshot_path.read_text()
            )

        except (
            FileNotFoundError,
            OSError,
            json.JSONDecodeError,
        ):
            return dict(unavailable)

        power = data.get("power")

        if not isinstance(power, dict):
            power = data.get("battery")

        if not isinstance(power, dict):
            return dict(unavailable)

        def optional_float(value):
            if value is None:
                return None

            try:
                return float(value)

            except (
                TypeError,
                ValueError,
            ):
                return None

        percentage = optional_float(
            power.get("percentage")
        )

        voltage = optional_float(
            power.get("voltage_v")
        )

        current = optional_float(
            power.get("current_a")
        )

        temperature = optional_float(
            power.get("temperature_c")
        )

        present = bool(
            power.get(
                "present",
                False,
            )
        )

        input_fresh = bool(
            power.get(
                "input_fresh",
                False,
            )
        )

        state_valid = bool(
            power.get(
                "state_valid",
                False,
            )
        )

        try:
            health_state = int(
                power.get(
                    "health_state",
                    0,
                )
            )

        except (
            TypeError,
            ValueError,
        ):
            health_state = 0

        health_state_name = str(
            power.get(
                "health_state_name",
                "UNKNOWN",
            )
            or
            "UNKNOWN"
        )

        status_message = str(
            power.get(
                "status_message",
                "",
            )
            or
            ""
        )

        power_received = bool(
            data.get(
                "power_received",
                False,
            )
        )

        receive_age = data.get(
            "power_receive_age_sec"
        )

        try:
            receive_age = (
                None
                if receive_age is None
                else float(receive_age)
            )

        except (
            TypeError,
            ValueError,
        ):
            receive_age = None

        snapshot_fresh = (
            power_received
            and
            receive_age is not None
            and
            receive_age >= 0.0
            and
            receive_age <= 3.0
        )

        bms_ok = bool(
            snapshot_fresh
            and
            input_fresh
            and
            state_valid
            and
            present
            and
            health_state_name == "NORMAL"
        )

        if not snapshot_fresh:
            state = "STALE"

        elif health_state_name not in (
            "",
            "UNKNOWN",
        ):
            state = health_state_name

        elif state_valid:
            state = "NORMAL"

        else:
            state = "INVALID"

        return {
            "percentage": percentage,
            "voltage": voltage,
            "current": current,
            "temperature": temperature,

            "state": state,
            "bms_ok": bms_ok,

            "present": present,
            "input_fresh": input_fresh,
            "state_valid": state_valid,

            "health_state": health_state,
            "health_state_name":
                health_state_name,

            "status_message":
                status_message,
        }

    def telemetry(self):
        # Capture command age BEFORE watchdog cleanup.
        #
        # apply_command_watchdog() may zero the command and change
        # command_source after timeout. The safety result must still
        # report that the command lease actually expired.
        command_age_sec = (
            time.monotonic()
            - self.command_timestamp
        )

        watchdog_ok = (
            command_age_sec
            <= self.command_timeout_sec
        )

        self.apply_command_watchdog()

        t = time.monotonic() - self.start

        rows = []

        ros_joint_fresh = (
            self.ros_joint_state_is_fresh()
        )

        for i, name in enumerate(STATE_JOINTS):
            if ros_joint_fresh:
                # Measured state comes from ROS /joint_states.
                q = self.q[name]
                dq = self.dq[name]
            else:
                if name in self.q_des:
                    self.q[name] += (
                        0.15
                        * (
                            self.q_des[name]
                            - self.q[name]
                        )
                    )

                    q = self.q[name]

                    dq = (
                        self.q_des[name]
                        - q
                    ) * 2.0

                else:
                    # Monitor-only joint:
                    # hold last received measured state.
                    q = self.q[name]
                    dq = self.dq[name]

            commandable = name in self.q_des

            if commandable:
                q_des = self.q_des[name]
                kp = self.kp[name]
                kd = self.kd[name]
                ff = self.tau_ff[name]

                tau = (
                    kp
                    * (
                        q_des
                        - q
                    )
                    - kd * dq
                    + ff
                )

            else:
                q_des = q
                kp = 0.0
                kd = 0.0
                ff = 0.0
                tau = 0.0

            rows.append(
                {
                    "name": name,
                    "q": q,
                    "q_des": q_des,
                    "commandable": commandable,
                    "dq": dq,
                    "dq_des": 0.0,
                    "kp": kp,
                    "kd": kd,
                    "tau_ff": ff,
                    "tau_cmd": tau,
                    "tau_measured": (
                        self.effort[name]
                        if ros_joint_fresh
                        else tau * 0.96
                    ),
                    "current_a": (
                        self.current_a.get(name)
                        if self.ros_joint_aux_state_is_fresh()
                        else None
                    ),
                    "estimated_torque_raw_nm": (
                        self.estimated_torque_raw_nm.get(name)
                        if self.ros_joint_aux_state_is_fresh()
                        else None
                    ),
                    "estimated_torque_nm": (
                        self.estimated_torque_raw_nm.get(name)
                        if (
                            self.ros_joint_aux_state_is_fresh()
                            and self.torque_constants_verified
                        )
                        else None
                    ),
                    "torque_verified": bool(
                        self.ros_joint_aux_state_is_fresh()
                        and self.torque_constants_verified
                    ),
                    "motor_temperature_c": (
                        self.motor_temperature_c.get(name)
                        if self.ros_joint_aux_state_is_fresh()
                        else None
                    ),
                    "mos_temperature_c": (
                        self.mos_temperature_c.get(name)
                        if self.ros_joint_aux_state_is_fresh()
                        else None
                    ),
                    "joint_aux_fresh": bool(
                        self.ros_joint_aux_state_is_fresh()
                    ),
                    "temperature": (
                        float(
                            self.motor_temperature_c.get(name)
                        )
                        if (
                            self.ros_joint_aux_state_is_fresh()
                            and self.motor_temperature_c.get(name)
                            is not None
                        )
                        else 0.0
                    ),
                }
            )

        return {
            "connected": True,
            "timestamp": time.time(),
            "joint_state_source": (
                "ROS"
                if ros_joint_fresh
                else "INTERNAL_FALLBACK"
            ),
            "robot_mode": self.robot_mode,
            "command_source": self.command_source,
            "command": {
                "vx": self.vx,
                "vy": self.vy,
                "wz": self.wz,
            },
            "base": {
                "position": [
                    0.0,
                    0.0,
                    0.92
                    + 0.003 * math.sin(t),
                ],
                "quaternion": [
                    1.0,
                    0.0,
                    0.0,
                    0.0,
                ],
            },
            "battery": self._battery_telemetry(),
            "safety": {
                "safe": True,
                "estop_ok": True,
                "watchdog_ok": watchdog_ok,
                "fall_detector_ok": True,
            },
            "sensors": {
                "imu_hz": 249.9,
                "lidar_hz": 10.0,
                "rgb_fps": 30.0,
                "depth_fps": 30.0,
            },
            "compute": {
                "nanopc_cpu": 38,
                "nanopc_ram": 42,
                "nanopc_temp": 57,
                "jetson_cpu": 44,
                "jetson_gpu": 71,
                "jetson_temp": 62,
            },
            "joints": rows,
            "action_player": dict(
                self.action_state
            ),
        }

    # ==============================================================
    # Action simulation
    # ==============================================================

    async def play(self, action):
        poses = {
            p["id"]: p
            for p in list_poses()
        }

        self.action_state = {
            "state": "RUNNING",
            "action_name": action["name"],
            "step_index": 0,
            "step_count": len(
                action["steps"]
            ),
            "progress": 0.0,
        }

        self.robot_mode = "ACTION"

        try:
            for idx, step in enumerate(
                action["steps"],
                1,
            ):
                pose = poses[
                    step["pose_id"]
                ]

                start = dict(
                    self.q_des
                )

                target = {
                    j["joint_name"]:
                    j["position"]
                    for j in pose["joints"]
                }

                duration = max(
                    0.05,
                    float(
                        step["duration"]
                    ),
                )

                ticks = max(
                    2,
                    int(
                        duration * 50
                    ),
                )

                for k in range(ticks):
                    u = (
                        (k + 1)
                        / ticks
                    )

                    # Smoothstep / cubic interpolation.
                    s = (
                        u
                        * u
                        * (
                            3.0
                            - 2.0 * u
                        )
                    )

                    for name in JOINTS:
                        start_value = (
                            start.get(
                                name,
                                0.0,
                            )
                        )

                        target_value = (
                            target.get(
                                name,
                                start_value,
                            )
                        )

                        self.q_des[name] = (
                            start_value
                            * (
                                1.0 - s
                            )
                            + target_value
                            * s
                        )

                    self.action_state.update(
                        step_index=idx,
                        progress=(
                            idx
                            - 1
                            + (
                                (k + 1)
                                / ticks
                            )
                        )
                        / len(
                            action["steps"]
                        ),
                    )

                    await asyncio.sleep(
                        duration
                        / ticks
                    )

            self.action_state.update(
                state="COMPLETED",
                progress=1.0,
            )

        except asyncio.CancelledError:
            self.action_state.update(
                state="ABORTED"
            )
            raise

        finally:
            self.robot_mode = "STANDING"


runtime = Runtime()
