from dataclasses import dataclass

@dataclass
class Decimal32:
    binary: str
    hexadecimal: str
    sign: str
    combination: str
    exponent_continuation: str
    coefficient_continuation: str
