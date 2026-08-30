from .base import BmsBackend, BmsSample


class VirtualBmsBackend(BmsBackend):
    def __init__(
        self,
        voltage_v: float,
        current_a: float,
        percentage: float,
        temperature_c: float,
    ) -> None:
        self._voltage_v = float(voltage_v)
        self._current_a = float(current_a)
        self._percentage = float(percentage)
        self._temperature_c = float(temperature_c)

    def read_sample(self) -> BmsSample:
        return BmsSample(
            voltage_v=self._voltage_v,
            current_a=self._current_a,
            percentage=self._percentage,
            temperature_c=self._temperature_c,
        )
