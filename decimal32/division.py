from decimal import Decimal

from .arithmetic import (
    MIN_EXPONENT,
    encode_result,
    hex_to_decimal,
    parse_decimal,
    parts,
    round_result,
)
from .models import Decimal32Result


def divide(
    a: str,
    b: str,
    input_type: str = "decimal",
    mode: str = "ties_to_even",
) -> Decimal32Result:
    """
    Divide two operands using the selected rounding method.
    """
    if input_type == "hex":
        return divide_hex(a, b, mode)

    return divide_decimal(a, b, mode)


def divide_decimal(a: str, b: str, mode: str) -> Decimal32Result:
    steps = []

    x = parse_decimal(a)
    y = parse_decimal(b)

    steps.append(f"A = {a.strip()}, B = {b.strip()}")

    return _divide(x, y, mode, steps)


def divide_hex(a: str, b: str, mode: str) -> Decimal32Result:
    """Decode hexadecimal operands and perform division."""
    steps = []

    x = hex_to_decimal(a, steps)
    y = hex_to_decimal(b, steps)

    return _divide(x, y, mode, steps)


def _divide(
    x: Decimal,
    y: Decimal,
    mode: str,
    steps: list[str],
) -> Decimal32Result:
    """
    Perform the actual division after both operands have been converted
    into Decimal values.
    """
    # determine the result sign using the operand signs
    sign = int(x.is_signed() != y.is_signed())
    inf = Decimal("-Infinity" if sign else "Infinity")

    # handle NaN operands
    if x.is_nan() or y.is_nan():
        steps.append("A NaN operand -> NaN")
        return encode_result(Decimal("NaN"), steps)

    # handle an infinite dividend
    if x.is_infinite():
        steps.append(
            "Infinity / Infinity is undefined -> NaN"
            if y.is_infinite()
            else "Infinity / finite -> Infinity"
        )
        return encode_result(
            Decimal("NaN") if y.is_infinite() else inf,
            steps,
        )

    # handle an infinite divisor
    if y.is_infinite():
        steps.append("finite / Infinity -> 0")
        return encode_result(
            Decimal((sign, (0,), MIN_EXPONENT)),
            steps,
        )

    # handle division by zero
    if y.is_zero():
        steps.append(
            "0 / 0 is undefined -> NaN"
            if x.is_zero()
            else "non-zero / 0 -> Infinity"
        )
        return encode_result(
            Decimal("NaN") if x.is_zero() else inf,
            steps,
        )

    # both operands are finite and the divisor is non-zero from here on
    # so separate each into its coefficient and exponent
    _, cx, ex = parts(x)
    _, cy, ey = parts(y)

    # handle a zero dividend
    if x.is_zero():
        steps.append("0 / non-zero -> 0")
        return encode_result(
            round_result(sign, 0, ex - ey, mode, steps),
            steps,
        )

    steps.append(f"Sign = {sign}, exponent = {ex} - ({ey}) = {ex - ey}")

    # scale the dividend so the quotient has at least 9 digits:
    # 7 kept + guard + round. any remainder becomes the sticky flag
    scale = max(0, len(str(cy)) - len(str(cx)) + 9)

    quotient, remainder = divmod(cx * 10 ** scale, cy)
    exponent = ex - ey - scale

    steps.append(
        f"({cx} x 10^{scale}) / {cy} = "
        f"{quotient} remainder {remainder} (x 10^{exponent})"
    )

    # remove unnecessary trailing zeros from an exact quotient
    if remainder == 0:
        while exponent < ex - ey and quotient % 10 == 0:
            quotient //= 10
            exponent += 1

    # round the quotient and encode the final result
    return encode_result(
        round_result(
            sign,
            quotient,
            exponent,
            mode,
            steps,
            remainder != 0,
        ),
        steps,
    )