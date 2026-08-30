import math

import pytest

import humanoid_bms.backend.i2c as i2c_module
from humanoid_bms.backend.i2c import I2cBmsBackend


class FakeSMBus:

    registers = {}
    opened_bus = None
    closed = False
    reads = []

    def __init__(self, bus_number):
        FakeSMBus.opened_bus = bus_number
        FakeSMBus.closed = False
        FakeSMBus.reads = []

    def read_word_data(self, address, register):

        FakeSMBus.reads.append(
            (address, register)
        )

        key = (address, register)

        if key not in FakeSMBus.registers:
            raise OSError(
                f"No fake register for {key}"
            )

        return FakeSMBus.registers[key]

    def close(self):
        FakeSMBus.closed = True


@pytest.fixture
def fake_smbus(monkeypatch):

    FakeSMBus.registers = {}
    FakeSMBus.opened_bus = None
    FakeSMBus.closed = False
    FakeSMBus.reads = []

    monkeypatch.setattr(
        i2c_module,
        "SMBus",
        FakeSMBus
    )

    return FakeSMBus


def make_backend():

    return I2cBmsBackend(
        bus=1,
        address=0x0B,

        voltage_register=0x09,
        current_register=0x0A,

        voltage_scale=0.001,
        current_scale=0.001,
        current_signed=True,

        soc_register=0x0D,
        soc_scale=0.01,

        temperature_register=0x08,
        temperature_scale=0.1,
        temperature_offset_c=-273.15,
    )


def test_complete_bms_sample(fake_smbus):

    # 50.400 V
    fake_smbus.registers[
        (0x0B, 0x09)
    ] = 50400

    # -5000 mA encoded as signed 16-bit
    fake_smbus.registers[
        (0x0B, 0x0A)
    ] = 0xEC78

    # 80 %
    fake_smbus.registers[
        (0x0B, 0x0D)
    ] = 80

    # 303.2 K = 30.05 C
    fake_smbus.registers[
        (0x0B, 0x08)
    ] = 3032

    backend = make_backend()

    sample = backend.read_sample()

    assert fake_smbus.opened_bus == 1

    assert sample.voltage_v == pytest.approx(
        50.4,
        abs=0.001
    )

    assert sample.current_a == pytest.approx(
        -5.0,
        abs=0.001
    )

    assert sample.percentage == pytest.approx(
        0.80,
        abs=0.001
    )

    assert sample.temperature_c == pytest.approx(
        30.05,
        abs=0.01
    )

    assert fake_smbus.reads == [
        (0x0B, 0x09),
        (0x0B, 0x0A),
        (0x0B, 0x0D),
        (0x0B, 0x08),
    ]

    backend.close()

    assert fake_smbus.closed is True


def test_positive_charging_current(fake_smbus):

    fake_smbus.registers[
        (0x0B, 0x09)
    ] = 52000

    fake_smbus.registers[
        (0x0B, 0x0A)
    ] = 3500

    fake_smbus.registers[
        (0x0B, 0x0D)
    ] = 90

    fake_smbus.registers[
        (0x0B, 0x08)
    ] = 2982

    backend = make_backend()

    sample = backend.read_sample()

    assert sample.voltage_v == pytest.approx(
        52.0
    )

    assert sample.current_a == pytest.approx(
        3.5
    )

    assert sample.percentage == pytest.approx(
        0.90
    )


def test_optional_soc_temperature_disabled(
    fake_smbus
):

    fake_smbus.registers[
        (0x0B, 0x09)
    ] = 48000

    fake_smbus.registers[
        (0x0B, 0x0A)
    ] = 0

    backend = I2cBmsBackend(
        bus=1,
        address=0x0B,

        voltage_register=0x09,
        current_register=0x0A,

        voltage_scale=0.001,
        current_scale=0.001,
        current_signed=True,

        soc_register=-1,
        temperature_register=-1,
    )

    sample = backend.read_sample()

    assert sample.voltage_v == pytest.approx(
        48.0
    )

    assert sample.current_a == pytest.approx(
        0.0
    )

    assert sample.percentage is None
    assert sample.temperature_c is None


def test_invalid_i2c_address(fake_smbus):

    with pytest.raises(ValueError):

        I2cBmsBackend(
            bus=1,
            address=0x80,

            voltage_register=0x09,
            current_register=0x0A,

            voltage_scale=0.001,
            current_scale=0.001,
            current_signed=True,
        )


def test_i2c_read_failure(fake_smbus):

    backend = make_backend()

    with pytest.raises(OSError):
        backend.read_sample()


def test_close_is_safe(fake_smbus):

    fake_smbus.registers[
        (0x0B, 0x09)
    ] = 50000

    fake_smbus.registers[
        (0x0B, 0x0A)
    ] = 0

    fake_smbus.registers[
        (0x0B, 0x0D)
    ] = 50

    fake_smbus.registers[
        (0x0B, 0x08)
    ] = 2982

    backend = make_backend()

    backend.read_sample()

    backend.close()
    backend.close()

    assert fake_smbus.closed is True
