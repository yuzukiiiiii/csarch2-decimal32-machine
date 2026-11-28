from dataclasses import dataclass, field
from typing import List, Union

from .constants import (
    DECIMAL32_BITS,
    DECIMAL32_PRECISION,
    EXPONENT_BIAS,
)
from .models import Decimal32

BIAS = EXPONENT_BIAS
PRECISION = DECIMAL32_PRECISION

# result container 
@dataclass
class Decimal32Result:
    kind: str                    # "finite" | "zero" | "inf" | "qnan" | "snan"
    sign: int                    
    coefficient: int = 0         
    exponent: int = 0            
    digits: str = ""             # 7-digit coefficient string
    binary: str = ""             # 32-bit string, grouped  s | comb | expc | coef
    hex: str = ""                
    decimal: str = ""            
    scientific: str = ""        
    steps: List[str] = field(default_factory=list)  # for the UI / video


# input normalising
# turns input into 32 bits
def _to_bits(value: Union[str, int, Decimal32]) -> str:
    """Return exactly 32 chars of '0'/'1'."""
    if isinstance(value, Decimal32):          # output of the encoder
        return value.binary
    if isinstance(value, int):
        if not 0 <= value <= 0xFFFFFFFF:
            raise ValueError("Integer must fit in 32 bits.")
        return format(value, "032b")

    s = value.strip().replace(" ", "").replace("_", "")
    if s.lower().startswith("0x"):
        s = s[2:]
        if not s or any(c not in "0123456789abcdefABCDEF" for c in s):
            raise ValueError("Invalid hex input.")
        if len(s) > 8:
            raise ValueError("Hex input is longer than 8 digits (32 bits).")
        return format(int(s, 16), "032b")

    if all(c in "01" for c in s) and len(s) == DECIMAL32_BITS:
        return s
    if len(s) <= 8 and s and all(c in "0123456789abcdefABCDEF" for c in s):
        # treat as hex 
        return format(int(s, 16), "032b")
    raise ValueError("Input must be 32 binary digits or up to 8 hex digits.")


# turn DPD (Densely Packed Decimal) declet into 3 digits
def dpd_decode(declet: int) -> str:
    """10-bit declet -> 3-digit string where bits are p q r s t u v w x y."""
    # split 10 bits into letters
    p = (declet >> 9) & 1
    q = (declet >> 8) & 1
    r = (declet >> 7) & 1
    s = (declet >> 6) & 1
    t = (declet >> 5) & 1
    u = (declet >> 4) & 1
    v = (declet >> 3) & 1
    w = (declet >> 2) & 1
    x = (declet >> 1) & 1
    y = declet & 1

    # flag bits: v, w, x determine which digits are 8/9
    # Output bits: digit1 = a b c d, digit2 = e f g h, digit3 = i j k m
    if v == 0:                        # all three digits 0-7
        a, b, c, d = 0, p, q, r
        e, f, g, h = 0, s, t, u
        i, j, k, m = 0, w, x, y
    elif (w, x) == (0, 0):            # only digit 3 is 8/9
        a, b, c, d = 0, p, q, r
        e, f, g, h = 0, s, t, u
        i, j, k, m = 1, 0, 0, y
    elif (w, x) == (0, 1):            # only digit 2 is 8/9
        a, b, c, d = 0, p, q, r
        e, f, g, h = 1, 0, 0, u
        i, j, k, m = 0, s, t, y
    elif (w, x) == (1, 0):            # only digit 1 is 8/9
        a, b, c, d = 1, 0, 0, r
        e, f, g, h = 0, s, t, u
        i, j, k, m = 0, p, q, y
    else:                             # w = x = 1 : two or three digits are 8/9
        if (s, t) == (0, 0):          # digits 1 and 2 big
            a, b, c, d = 1, 0, 0, r
            e, f, g, h = 1, 0, 0, u
            i, j, k, m = 0, p, q, y
        elif (s, t) == (0, 1):        # digits 1 and 3 big
            a, b, c, d = 1, 0, 0, r
            e, f, g, h = 0, p, q, u
            i, j, k, m = 1, 0, 0, y
        elif (s, t) == (1, 0):        # digits 2 and 3 big
            a, b, c, d = 0, p, q, r
            e, f, g, h = 1, 0, 0, u
            i, j, k, m = 1, 0, 0, y
        else:                         # all three big (pq ignored: non-canonical ok)
            a, b, c, d = 1, 0, 0, r
            e, f, g, h = 1, 0, 0, u
            i, j, k, m = 1, 0, 0, y

    # rebuilt the 4 bit digits
    d1 = a * 8 + b * 4 + c * 2 + d
    d2 = e * 8 + f * 4 + g * 2 + h
    d3 = i * 8 + j * 4 + k * 2 + m
    return f"{d1}{d2}{d3}"


# formatting helpers
def _plain(sign: int, coefficient: int, exponent: int) -> str:
    """coefficient x 10^exponent written without an exponent."""
    digits = str(coefficient)
    if exponent >= 0:
        out = digits + "0" * exponent
    else:
        n = -exponent
        digits = digits.rjust(n + 1, "0")
        out = digits[:-n] + "." + digits[-n:]
    return ("-" if sign else "") + out


def _scientific(sign: int, coefficient: int, exponent: int) -> str:
    digits = str(coefficient)
    exp10 = exponent + len(digits) - 1
    mant = digits[0] + ("." + digits[1:] if len(digits) > 1 else "")
    return f"{'-' if sign else ''}{mant}E{exp10:+d}"


# main decoder
# splits bits into sign, combination, exponent continuation, and coefficient continuation
def decode_decimal32(value: Union[str, int, Decimal32]) -> Decimal32Result:
    bits = _to_bits(value)
    sign_b, comb, expc, coefc = bits[0], bits[1:6], bits[6:12], bits[12:]
    sign = int(sign_b)
    hex_str = format(int(bits, 2), "08X")
    grouped = f"{sign_b} {comb} {expc} {coefc[:10]} {coefc[10:]}"

    steps = [
        f"Input bits : {bits}",
        f"Hex        : {hex_str}",
        f"Sign       : {sign_b}  ({'negative' if sign else 'positive'})",
        f"Combination: {comb}",
        f"Exp. cont. : {expc}",
        f"Coef. cont.: {coefc[:10]} {coefc[10:]}  (2 declets)",
    ]

    res = Decimal32Result(kind="finite", sign=sign, binary=grouped, hex=hex_str)

    # special values
    if comb == "11110":
        res.kind = "inf"
        res.decimal = "-Infinity" if sign else "Infinity"
        res.scientific = res.decimal
        steps.append("Combination = 11110  ->  Infinity")
        res.steps = steps
        return res

    if comb == "11111":
        res.kind = "snan" if expc[0] == "1" else "qnan"
        res.decimal = res.scientific = "sNaN" if res.kind == "snan" else "NaN"
        steps.append(
            "Combination = 11111  ->  NaN "
            f"({'signaling' if res.kind == 'snan' else 'quiet'}, "
            f"first exp. bit = {expc[0]})"
        )
        # payload = remaining coefficient continuation (informational)
        res.digits = dpd_decode(int(coefc[:10], 2)) + dpd_decode(int(coefc[10:], 2))
        res.steps = steps
        return res

    # finite numbers
    g = [int(c) for c in comb]
    if (g[0], g[1]) != (1, 1):
        exp_msb = g[0] * 2 + g[1]
        lead = g[2] * 4 + g[3] * 2 + g[4]                # 0..7
        steps.append(f"G0G1 = {comb[:2]} != 11 -> exp MSBs = {comb[:2]}, "
                     f"leading digit = 0{comb[2:]} = {lead}")
    else:
        exp_msb = g[2] * 2 + g[3]
        lead = 8 + g[4]                                  # 8 or 9
        steps.append(f"G0G1 = 11 -> exp MSBs = {comb[2:4]}, "
                     f"leading digit = 100{comb[4]} = {lead}")

    # join top 2 bits of exponent with 6-bit exponent continuation
    biased = (exp_msb << 6) | int(expc, 2)
    exponent = biased - BIAS
    steps.append(f"Biased exponent = {exp_msb:02b}{expc} = {biased}")
    steps.append(f"Real exponent   = {biased} - {BIAS} = {exponent}")

    d_hi = dpd_decode(int(coefc[:10], 2))
    d_lo = dpd_decode(int(coefc[10:], 2))
    steps.append(f"Declet 1 {coefc[:10]} -> {d_hi}")
    steps.append(f"Declet 2 {coefc[10:]} -> {d_lo}")

    digits = f"{lead}{d_hi}{d_lo}"
    coefficient = int(digits)
    steps.append(f"Coefficient = {lead} {d_hi} {d_lo} = {digits}")

    res.digits = digits
    res.coefficient = coefficient
    res.exponent = exponent

    if coefficient == 0:
        res.kind = "zero"

    res.decimal = _plain(sign, coefficient, exponent)
    res.scientific = _scientific(sign, coefficient, exponent)
    steps.append(
        f"Value = (-1)^{sign} x {coefficient} x 10^{exponent} = {res.decimal}"
    )
    res.steps = steps
    return res

# Convenience for arithmetic modules (subtraction.py / division.py)
def to_operand(value: Union[str, int, Decimal32]):
    """Return (sign, coefficient, exponent) for a finite decimal32 word."""
    r = decode_decimal32(value)
    if r.kind not in ("finite", "zero"):
        raise ValueError(f"Special value ({r.kind}) -- handle separately.")
    return r.sign, r.coefficient, r.exponent