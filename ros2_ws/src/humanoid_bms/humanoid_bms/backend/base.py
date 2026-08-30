from dataclasses import dataclass, field
from typing import List, Optional


@dataclass
class BmsSample:
    voltage_v: float
    current_a: float
    percentage: Optional[float] = None
    temperature_c: Optional[float] = None
    cell_voltage_v: List[float] = field(default_factory=list)
    serial_number: str = ''


class BmsBackend:
    """Hardware abstraction for Layer 02-11 BMS transport/protocol backends."""

    def read_sample(self) -> BmsSample:
        raise NotImplementedError

    def close(self) -> None:
        pass
