import math
from typing import Optional

from .base import BmsBackend, BmsSample

try:
    from smbus2 import SMBus
except ImportError:  # Allows virtual backend/tests without smbus2 installed.
    SMBus = None


def _to_int16(value: int) -> int:
    value &= 0xFFFF
    return value - 0x10000 if value & 0x8000 else value


class I2cBmsBackend(BmsBackend):
    """
    Configurable I2C/SMBus word-register backend.

    Default registers follow the common Smart Battery System (SBS) layout:
      Temperature               0x08 (0.1 K)
      Voltage                   0x09 (mV)
      Current                   0x0A (signed mA)
      RelativeStateOfCharge     0x0D (%)

    The register addresses and scales are ROS parameters, so a future BMS can
    be supported without changing the canonical /battery/status contract.
    """

    def __init__(
        self,
        bus: int,
        address: int,
        voltage_register: int,
        current_register: int,
        voltage_scale: float,
        current_scale: float,
        current_signed: bool,
        soc_register: int = -1,
        soc_scale: float = 0.01,
        temperature_register: int = -1,
        temperature_scale: float = 0.1,
        temperature_offset_c: float = -273.15,
    ) -> None:
        if SMBus is None:
            raise RuntimeError(
                'smbus2 is not installed. Install Ubuntu package python3-smbus2.'
            )
        if not (0 <= address <= 0x7F):
            raise ValueError(f'I2C address must be 7-bit (0..0x7F), got {address:#x}')

        self.bus_number = int(bus)
        self.address = int(address)
        self.voltage_register = int(voltage_register)
        self.current_register = int(current_register)
        self.voltage_scale = float(voltage_scale)
        self.current_scale = float(current_scale)
        self.current_signed = bool(current_signed)
        self.soc_register = int(soc_register)
        self.soc_scale = float(soc_scale)
        self.temperature_register = int(temperature_register)
        self.temperature_scale = float(temperature_scale)
        self.temperature_offset_c = float(temperature_offset_c)
        self._bus: Optional[SMBus] = None

    def _ensure_open(self) -> None:
        if self._bus is None:
            self._bus = SMBus(self.bus_number)

    def _read_word(self, register: int) -> int:
        self._ensure_open()
        return int(self._bus.read_word_data(self.address, register)) & 0xFFFF

    def read_sample(self) -> BmsSample:
        raw_voltage = self._read_word(self.voltage_register)
        raw_current = self._read_word(self.current_register)

        current_count = _to_int16(raw_current) if self.current_signed else raw_current

        voltage_v = raw_voltage * self.voltage_scale
        current_a = current_count * self.current_scale

        percentage = None
        if self.soc_register >= 0:
            raw_soc = self._read_word(self.soc_register)
            percentage = raw_soc * self.soc_scale
            if not math.isfinite(percentage):
                percentage = None

        temperature_c = None
        if self.temperature_register >= 0:
            raw_temp = self._read_word(self.temperature_register)
            temperature_c = (
                raw_temp * self.temperature_scale + self.temperature_offset_c
            )
            if not math.isfinite(temperature_c):
                temperature_c = None

        return BmsSample(
            voltage_v=voltage_v,
            current_a=current_a,
            percentage=percentage,
            temperature_c=temperature_c,
        )

    def close(self) -> None:
        if self._bus is not None:
            self._bus.close()
            self._bus = None
