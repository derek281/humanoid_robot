from humanoid_bms.backend.i2c import _to_int16


def test_int16_positive():
    assert _to_int16(5000) == 5000


def test_int16_negative():
    assert _to_int16(0xEC78) == -5000


def test_int16_minus_one():
    assert _to_int16(0xFFFF) == -1
