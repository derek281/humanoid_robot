"""Receive-only ENCOS Type-1 observer for Dashboard calibration.

This module NEVER transmits CAN frames.  It only decodes feedback already
present on can0/can1 or vcan0/vcan1 so CAN port + motor ID can be identified.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
import os
from pathlib import Path
import socket
import struct
import threading
import time
from typing import Dict, Optional, Tuple


_CAN_FRAME = struct.Struct("=IB3x8s")
_CAN_SFF_MASK = 0x7FF

POS_MIN = -12.5
POS_MAX = 12.5
VEL_MIN = -18.0
VEL_MAX = 18.0
CUR_MIN = -30.0
CUR_MAX = 30.0


def _scale(raw: int, lo: float, hi: float, raw_max: int) -> float:
    return lo + float(raw) * (hi - lo) / float(raw_max)


def _temp(raw: int) -> float:
    return (float(raw) - 50.0) / 2.0


@dataclass(frozen=True)
class MotorSample:
    can_number: int
    can_interface: str
    motor_id: int
    raw_position_rad: float
    raw_velocity_rad_s: float
    raw_current_a: float
    motor_temperature_c: float
    mos_temperature_c: float
    fault_code: int
    received_monotonic: float
    received_unix: float
    rx_count: int


class EncosCanObserver:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._states: Dict[Tuple[int, int], MotorSample] = {}
        self._interfaces: Dict[int, Optional[str]] = {0: None, 1: None}
        self._errors: Dict[int, Optional[str]] = {0: None, 1: None}
        self._started = False

    @staticmethod
    def _exists(name: str) -> bool:
        return Path(f"/sys/class/net/{name}").exists()

    @staticmethod
    def _up(name: str) -> bool:
        try:
            return Path(
                f"/sys/class/net/{name}/operstate"
            ).read_text().strip() in {"up", "unknown"}
        except Exception:
            return False

    def _select_interface(self, can_number: int) -> Optional[str]:
        explicit = os.getenv(
            f"ENCOS_CAN{can_number}_INTERFACE", ""
        ).strip()

        if explicit:
            return explicit if self._exists(explicit) else None

        mode = os.getenv("HUMANOID_RUNTIME_MODE", "").strip().lower()
        real = f"can{can_number}"
        virtual = f"vcan{can_number}"

        if mode in {"actual", "hardware", "physical"}:
            order = (real, virtual)
        elif mode in {"mujoco", "simulation", "sim"}:
            order = (virtual, real)
        elif self._exists(real) and self._up(real):
            order = (real, virtual)
        else:
            order = (virtual, real)

        for name in order:
            if self._exists(name):
                return name
        return None

    @staticmethod
    def _decode(payload: bytes) -> Optional[dict]:
        if len(payload) != 8:
            return None

        # ENCOS Type-1 feedback.
        if (int(payload[0]) >> 5) != 1:
            return None

        pr = (int(payload[1]) << 8) | int(payload[2])
        vr = (int(payload[3]) << 4) | (int(payload[4]) >> 4)
        cr = ((int(payload[4]) & 0x0F) << 8) | int(payload[5])

        return {
            "fault_code": int(payload[0]) & 0x1F,
            "raw_position_rad": _scale(pr, POS_MIN, POS_MAX, 65535),
            "raw_velocity_rad_s": _scale(vr, VEL_MIN, VEL_MAX, 4095),
            "raw_current_a": _scale(cr, CUR_MIN, CUR_MAX, 4095),
            "motor_temperature_c": _temp(int(payload[6])),
            "mos_temperature_c": _temp(int(payload[7])),
        }

    def ensure_started(self) -> None:
        with self._lock:
            if self._started:
                return
            self._started = True
            selected = {
                0: self._select_interface(0),
                1: self._select_interface(1),
            }
            self._interfaces.update(selected)

        for can_number, interface in selected.items():
            if interface is None:
                with self._lock:
                    self._errors[can_number] = "CAN_INTERFACE_NOT_FOUND"
                continue

            threading.Thread(
                target=self._run,
                args=(can_number, interface),
                name=f"dashboard-encos-rx-{interface}",
                daemon=True,
            ).start()

    def _run(self, can_number: int, interface: str) -> None:
        sock: Optional[socket.socket] = None
        rx_count = 0

        try:
            sock = socket.socket(
                socket.AF_CAN,
                socket.SOCK_RAW,
                socket.CAN_RAW,
            )
            sock.settimeout(0.50)
            sock.bind((interface,))

            with self._lock:
                self._errors[can_number] = None

            while True:
                try:
                    raw_frame = sock.recv(_CAN_FRAME.size)
                except socket.timeout:
                    continue

                if len(raw_frame) < _CAN_FRAME.size:
                    continue

                can_id_raw, dlc, data = _CAN_FRAME.unpack(
                    raw_frame[:_CAN_FRAME.size]
                )

                motor_id = int(can_id_raw) & _CAN_SFF_MASK
                if motor_id <= 0 or motor_id >= 0x7FF:
                    continue

                decoded = self._decode(data[:min(int(dlc), 8)])
                if decoded is None:
                    continue

                rx_count += 1
                sample = MotorSample(
                    can_number=can_number,
                    can_interface=interface,
                    motor_id=motor_id,
                    raw_position_rad=float(decoded["raw_position_rad"]),
                    raw_velocity_rad_s=float(decoded["raw_velocity_rad_s"]),
                    raw_current_a=float(decoded["raw_current_a"]),
                    motor_temperature_c=float(decoded["motor_temperature_c"]),
                    mos_temperature_c=float(decoded["mos_temperature_c"]),
                    fault_code=int(decoded["fault_code"]),
                    received_monotonic=time.monotonic(),
                    received_unix=time.time(),
                    rx_count=rx_count,
                )

                with self._lock:
                    self._states[(can_number, motor_id)] = sample

        except Exception as exc:
            with self._lock:
                self._errors[can_number] = (
                    f"{type(exc).__name__}: {exc}"
                )
        finally:
            if sock is not None:
                try:
                    sock.close()
                except Exception:
                    pass

    def get(self, can_number: int, motor_id: int) -> dict:
        self.ensure_started()
        now = time.monotonic()

        with self._lock:
            sample = self._states.get((int(can_number), int(motor_id)))
            interface = self._interfaces.get(int(can_number))
            error = self._errors.get(int(can_number))

        if sample is None:
            return {
                "ok": True,
                "available": False,
                "fresh": False,
                "can_number": int(can_number),
                "can_interface": interface,
                "motor_id": int(motor_id),
                "raw_position_rad": None,
                "raw_velocity_rad_s": None,
                "raw_current_a": None,
                "motor_temperature_c": None,
                "mos_temperature_c": None,
                "fault_code": None,
                "age_sec": None,
                "observer_error": error,
                "source": "PASSIVE_ENCOS_TYPE1_RX",
                "can_transmit": False,
            }

        age_sec = max(0.0, now - sample.received_monotonic)
        result = asdict(sample)
        result.pop("received_monotonic", None)

        return {
            "ok": True,
            "available": True,
            "fresh": age_sec < 1.0,
            **result,
            "age_sec": age_sec,
            "observer_error": error,
            "source": "PASSIVE_ENCOS_TYPE1_RX",
            "can_transmit": False,
        }

    def status(self) -> dict:
        self.ensure_started()
        now = time.monotonic()

        with self._lock:
            fresh = sum(
                1
                for sample in self._states.values()
                if now - sample.received_monotonic < 1.0
            )

            return {
                "interfaces": dict(self._interfaces),
                "errors": dict(self._errors),
                "sample_count": len(self._states),
                "fresh_sample_count": fresh,
                "can_transmit": False,
            }


encos_can_observer = EncosCanObserver()
