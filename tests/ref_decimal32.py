"""Independent reference helpers for decimal32 tests."""
from decimal import (Context, Decimal, ROUND_CEILING, ROUND_DOWN, ROUND_FLOOR,
                     ROUND_HALF_EVEN)

BIAS = 101
MIN_EXP, MAX_EXP, MAX_COEF = -101, 90, 9_999_999


def _b4(n):
    """Convert a number to four binary digits."""
    return [int(c) for c in format(n, "04b")]


def dpd_encode(d1, d2, d3):
    """Encode three decimal digits as a 10-bit DPD declet."""
    a, b, c, d = _b4(d1); e, f, g, h = _b4(d2); i, j, k, m = _b4(d3)
    table = {
        (0, 0, 0): (b, c, d, f, g, h, 0, j, k, m),
        (0, 0, 1): (b, c, d, f, g, h, 1, 0, 0, m),
        (0, 1, 0): (b, c, d, j, k, h, 1, 0, 1, m),
        (1, 0, 0): (j, k, d, f, g, h, 1, 1, 0, m),
        (1, 1, 0): (j, k, d, 0, 0, h, 1, 1, 1, m),
        (1, 0, 1): (f, g, d, 0, 1, h, 1, 1, 1, m),
        (0, 1, 1): (b, c, d, 1, 0, h, 1, 1, 1, m),
        (1, 1, 1): (0, 0, d, 1, 1, h, 1, 1, 1, m),
    }
    bits = table[(a, e, i)]
    return int("".join(map(str, bits)), 2)


def encode_word(sign, coef, exp):
    """Build a decimal32 word from sign, coefficient, and exponent."""
    assert 0 <= coef <= MAX_COEF and MIN_EXP <= exp <= MAX_EXP
    digits = f"{coef:07d}"
    lead = int(digits[0])
    hi = dpd_encode(*(int(x) for x in digits[1:4]))
    lo = dpd_encode(*(int(x) for x in digits[4:7]))
    biased = exp + BIAS
    msb, cont = biased >> 6, biased & 0x3F
    comb = (msb << 3) | lead if lead < 8 else (0b11 << 3) | (msb << 1) | (lead - 8)
    return (sign << 31) | (comb << 26) | (cont << 20) | (hi << 10) | lo


def special_word(kind, sign=0, payload=0):
    """Build an infinity or NaN decimal32 word."""
    if kind == "inf":
        return (sign << 31) | (0b11110 << 26)
    w = (sign << 31) | (0b11111 << 26) | payload
    return w | (1 << 25) if kind == "snan" else w


def word_hex(w):
    """Format a decimal32 word as hexadecimal."""
    return format(w, "08X")


ROUNDING = {
    "chopping": ROUND_DOWN,
    "round_up": ROUND_CEILING,
    "round_down": ROUND_FLOOR,
    "ties_to_even": ROUND_HALF_EVEN,
}


def context(mode):
    """Create the decimal32 context for a rounding mode."""
    return Context(prec=7, rounding=ROUNDING[mode], Emin=-95, Emax=96,
                   clamp=1, traps=[])


def to_decimal(op):
    """Convert an operand tuple to a Decimal value."""
    if op[0] == "nan":
        return Decimal("NaN")
    if op[0] == "inf":
        return Decimal("-Infinity" if op[1] else "Infinity")
    _, s, c, e = op
    return Decimal((s, tuple(int(x) for x in str(c)), e))


def operand_hex(op):
    """Convert an operand tuple to its hexadecimal decimal32 word."""
    if op[0] == "nan":
        return word_hex(special_word("qnan"))
    if op[0] == "inf":
        return word_hex(special_word("inf", op[1]))
    return word_hex(encode_word(op[1], op[2], op[3]))


def oracle(op_name, a, b, mode):
    """Calculate the reference subtraction or division result."""
    ctx = context(mode)
    x, y = to_decimal(a), to_decimal(b)
    r = ctx.subtract(x, y) if op_name == "sub" else ctx.divide(x, y)
    if r.is_nan():
        return ("nan", None, None)
    if r.is_infinite():
        return ("inf", int(r.is_signed()), None)
    return ("finite", int(r.is_signed()), r)