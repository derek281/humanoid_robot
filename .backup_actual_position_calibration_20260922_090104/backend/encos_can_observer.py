"""
Passive ENCOS SocketCAN observer.

This receives existing ENCOS Type-1 feedback frames and never transmits
a CAN frame. State is keyed by (can_number, motor_id), which lets the
Calibration Dashboard inspect a draft CAN/ID before saving the mapping.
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
_ENCOS_TYPE1 = 1

_POSITION_MIN_RAD = -12.5
_POSITION_MAX_RAD = 12.5
_POSITION_RAW_MAX = 65535.0


@dataclass(frozen=True)
class MotorSample:
    can_number: int
    can_interface: str
    motor_id: int
    raw_position_rad: float
    received_monotonic: float
    received_unix: float
    rx_count: int


class EncosCanObserver:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._states: Dict[
            Tuple[int, int],
            MotorSample,
        ] = {}
        self._interfaces: Dict[
            int,
            Optional[str],
        ] = {
            0: None,
            1: None,
        }
        self._errors: Dict[
            int,
            Optional[str],
        ] = {
            0: None,
            1: None,
        }
        self._threads: Dict[
            int,
            threading.Thread,
        ] = {}
        self._started = False

    @staticmethod
    def _interface_exists(
        name: str,
    ) -> bool:
        return Path(
            f"/sys/class/net/{name}"
        ).exists()

    def _select_interface(
        self,
        can_number: int,
    ) -> Optional[str]:
        configured = os.getenv(
            f"ENCOS_CAN{can_number}_INTERFACE",
            "",
        ).strip()

        if configured:
            return (
                configured
                if self._interface_exists(
                    configured
                )
                else None
            )

        # Current development uses actual+VCAN, therefore prefer vcan.
        # A real NanoPC with no vcan automatically falls back to can0/can1.
        for candidate in (
            f"vcan{can_number}",
            f"can{can_number}",
        ):
            if self._interface_exists(
                candidate
            ):
                return candidate

        return None

    @staticmethod
    def _decode_type1_position(
        payload: bytes,
    ) -> Optional[float]:
        if len(payload) != 8:
            return None

        if (
            int(payload[0]) >> 5
        ) != _ENCOS_TYPE1:
            return None

        raw = (
            (int(payload[1]) << 8)
            | int(payload[2])
        )

        return (
            _POSITION_MIN_RAD
            + float(raw)
            * (
                (
                    _POSITION_MAX_RAD
                    - _POSITION_MIN_RAD
                )
                / _POSITION_RAW_MAX
            )
        )

    def ensure_started(self) -> None:
        with self._lock:
            if self._started:
                return

            self._started = True

            selections = {
                0: self._select_interface(0),
                1: self._select_interface(1),
            }

            self._interfaces.update(
                selections
            )

        for can_number, interface in selections.items():
            if not interface:
                with self._lock:
                    self._errors[
                        can_number
                    ] = (
                        "CAN_INTERFACE_NOT_FOUND"
                    )
                continue

            thread = threading.Thread(
                target=self._run_bus,
                args=(
                    can_number,
                    interface,
                ),
                name=(
                    "dashboard-passive-encos-"
                    f"{interface}"
                ),
                daemon=True,
            )

            with self._lock:
                self._threads[
                    can_number
                ] = thread

            thread.start()

    def _run_bus(
        self,
        can_number: int,
        interface: str,
    ) -> None:
        sock: Optional[
            socket.socket
        ] = None

        rx_count = 0

        try:
            sock = socket.socket(
                socket.AF_CAN,
                socket.SOCK_RAW,
                socket.CAN_RAW,
            )

            sock.settimeout(
                0.50
            )

            sock.bind(
                (
                    interface,
                )
            )

            with self._lock:
                self._errors[
                    can_number
                ] = None

            while True:
                try:
                    frame = sock.recv(
                        _CAN_FRAME.size
                    )
                except socket.timeout:
                    continue

                if len(frame) < _CAN_FRAME.size:
                    continue

                (
                    can_id_raw,
                    dlc,
                    data,
                ) = _CAN_FRAME.unpack(
                    frame[
                        :_CAN_FRAME.size
                    ]
                )

                motor_id = (
                    int(can_id_raw)
                    & _CAN_SFF_MASK
                )

                if (
                    motor_id <= 0
                    or motor_id >= 0x7FF
                ):
                    continue

                payload = data[
                    :min(
                        int(dlc),
                        8,
                    )
                ]

                position = (
                    self._decode_type1_position(
                        payload
                    )
                )

                if position is None:
                    continue

                rx_count += 1

                sample = MotorSample(
                    can_number=can_number,
                    can_interface=interface,
                    motor_id=motor_id,
                    raw_position_rad=float(
                        position
                    ),
                    received_monotonic=(
                        time.monotonic()
                    ),
                    received_unix=(
                        time.time()
                    ),
                    rx_count=rx_count,
                )

                with self._lock:
                    self._states[
                        (
                            can_number,
                            motor_id,
                        )
                    ] = sample

        except Exception as exc:
            with self._lock:
                self._errors[
                    can_number
                ] = (
                    f"{type(exc).__name__}: "
                    f"{exc}"
                )

        finally:
            if sock is not None:
                try:
                    sock.close()
                except Exception:
                    pass

    def get(
        self,
        can_number: int,
        motor_id: int,
    ) -> dict:
        self.ensure_started()

        now = time.monotonic()

        with self._lock:
            sample = self._states.get(
                (
                    int(can_number),
                    int(motor_id),
                )
            )

            interface = (
                self._interfaces.get(
                    int(can_number)
                )
            )

            error = (
                self._errors.get(
                    int(can_number)
                )
            )

        if sample is None:
            return {
                "ok": True,
                "available": False,
                "fresh": False,
                "can_number": int(
                    can_number
                ),
                "can_interface": (
                    interface
                ),
                "motor_id": int(
                    motor_id
                ),
                "raw_position_rad": None,
                "age_sec": None,
                "observer_error": error,
                "source": (
                    "PASSIVE_SOCKETCAN_TYPE1"
                ),
                "can_transmit": False,
                "encos_query_sent": False,
                "motor_command_sent": False,
            }

        age_sec = max(
            0.0,
            now
            - sample.received_monotonic,
        )

        result = asdict(
            sample
        )

        result.pop(
            "received_monotonic",
            None,
        )

        return {
            "ok": True,
            "available": True,
            "fresh": (
                age_sec < 1.0
            ),
            **result,
            "age_sec": age_sec,
            "observer_error": error,
            "source": (
                "PASSIVE_SOCKETCAN_TYPE1"
            ),
            "can_transmit": False,
            "encos_query_sent": False,
            "motor_command_sent": False,
        }

    def status(self) -> dict:
        self.ensure_started()

        with self._lock:
            return {
                "interfaces": dict(
                    self._interfaces
                ),
                "errors": dict(
                    self._errors
                ),
                "sample_count": len(
                    self._states
                ),
                "can_transmit": False,
            }


encos_can_observer = EncosCanObserver()
