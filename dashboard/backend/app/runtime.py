from __future__ import annotations

import asyncio
import math
import time

from .database import JOINTS, STATE_JOINTS, list_poses


from .joint_limits import validate_joint_command
from .calibration_state import calibration_state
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

    def apply_calibration(
        self,
        *,
        joint: str,
        q_des: float,
        kp: float,
        kd: float,
        tau_ff: float,
    ):
        state_allowed, state_reason = (
            calibration_state.can_command(joint)
        )

        if not state_allowed:
            return {
                "accepted": False,
                "reason": state_reason,
            }

        valid, reason = validate_joint_command(
            joint,
            q_des=q_des,
            kp=kp,
            kd=kd,
            tau_ff=tau_ff,
        )

        if not valid:
            return {
                "accepted": False,
                "reason": reason,
            }

        self.q_des[joint] = q_des
        self.kp[joint] = kp
        self.kd[joint] = kd
        self.tau_ff[joint] = tau_ff

        return {
            "accepted": True,
            "reason": "simulation calibration applied",
        }

    def reset_calibration_joint(
        self,
        joint: str,
    ):
        """Return one simulated calibration joint to neutral defaults.

        This is an internal simulation cleanup operation used when
        calibration mode exits.

        It bypasses the external calibration-state gate intentionally
        because EXIT must be able to remove a stale calibration command.
        """

        if joint not in self.q_des:
            return {
                "accepted": False,
                "reason": f"unknown joint: {joint}",
            }

        self.q_des[joint] = 0.0
        self.kp[joint] = default_sim_kp(joint)
        self.kd[joint] = default_sim_kd(joint)
        self.tau_ff[joint] = 0.0

        return {
            "accepted": True,
            "reason": (
                f"simulation calibration state reset "
                f"for {joint}"
            ),
        }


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
        import json
        import time
        from pathlib import Path

        snapshot_path = Path(
            "/tmp/humanoid_dashboard/bms_telemetry.json"
        )

        unavailable = {
            "percentage": 0.0,
            "voltage": 0.0,
            "current": 0.0,
            "temperature": 0.0,
            "state": "UNAVAILABLE",
            "bms_ok": False,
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
            return unavailable

        try:
            timestamp = float(
                data.get("timestamp_unix", 0.0)
            )

            age_sec = time.time() - timestamp

            # BMS normally publishes at approximately 10 Hz.
            # Never display stale battery data as live data.
            if age_sec < -1.0 or age_sec > 3.0:
                return unavailable

            status_code = int(
                data.get("power_supply_status", 0)
            )

            state_map = {
                0: "UNKNOWN",
                1: "CHARGING",
                2: "DISCHARGING",
                3: "NOT_CHARGING",
                4: "FULL",
            }

            return {
                "percentage": float(
                    data.get("percentage", 0.0)
                ),
                "voltage": float(
                    data.get("voltage_v", 0.0)
                ),
                "current": float(
                    data.get("current_a", 0.0)
                ),
                "temperature": float(
                    data.get("temperature_c", 0.0)
                ),
                "state": state_map.get(
                    status_code,
                    "UNKNOWN",
                ),
                "bms_ok": bool(
                    data.get("present", False)
                ),
            }

        except (
            TypeError,
            ValueError,
        ):
            return unavailable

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
