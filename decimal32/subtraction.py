
from decimal import Decimal

from .arithmetic import (
    ROUND_DOWN,
    encode_result,
    hex_to_decimal,
    parse_decimal,
    parts,
    round_result,
)
from .models import Decimal32Result


def subtract(
    a: str,
    b: str,
    input_type: str = "decimal",
    mode: str = "ties_to_even"
) -> Decimal32Result:
    """
    Perform Decimal32 subtraction using the selected rounding method.
    """
    if input_type == "hex":
        return subtract_hex(a, b, mode)

    return subtract_decimal(a, b, mode)


def subtract_decimal(a: str, b: str, mode: str) -> Decimal32Result:

    steps = []

    # convert both input strings into Decimal values
    x = parse_decimal(a)
    y = parse_decimal(b)

    steps.append(f"A = {a.strip()}, B = {b.strip()}")

    return _subtract(x, y, mode, steps)


def subtract_hex(a: str, b: str, mode: str) -> Decimal32Result:
    steps = []

    x = hex_to_decimal(a, steps)
    y = hex_to_decimal(b, steps)

    return _subtract(x, y, mode, steps)


def _subtract(x: Decimal, y: Decimal, mode: str, steps: list[str]) -> Decimal32Result:
    """
    Perform the actual subtraction after both operands have been converted
    into Decimal values.
    """

    # handle NaN operands
    if x.is_nan() or y.is_nan():
        steps.append("A NaN operand -> NaN")
        return encode_result(Decimal("NaN"), steps)

    # handle infinite operands
    if x.is_infinite() or y.is_infinite():

        # subtracting infinities with the same sign is undefined
        if (
            x.is_infinite()
            and y.is_infinite()
            and x.is_signed() == y.is_signed()
        ):
            steps.append("Infinity - Infinity is undefined -> NaN")
            return encode_result(Decimal("NaN"), steps)

        # otherwise, the infinite operand determines the result's sign
        negative = x.is_signed() if x.is_infinite() else not y.is_signed()

        steps.append("An infinite operand decides the result")

        return encode_result(
            Decimal("-Infinity" if negative else "Infinity"),
            steps
        )

    # separate each operand into its sign, coefficient, and exponent.
    sign_x, cx, ex = parts(x)
    sign_y, cy, ey = parts(y)

    # subtraction is equivalent to adding the negative of the second operand
    # flip the sign of the second operand
    sign_y = 1 - sign_y

    # align both operands to the smaller exponent
    # this allows their integer coefficients to be added directly
    e = min(ex, ey)

    cx *= 10 ** (ex - e)
    cy *= 10 ** (ey - e)

    steps.append(
        f"Align to exponent {e}: "
        f"A = {cx}, B = {cy} (x 10^{e}); B's sign is flipped"
    )

    # apply the signs to the coefficients then add the integers
    signed_x = -cx if sign_x else cx
    signed_y = -cy if sign_y else cy
    total = signed_x + signed_y

    steps.append(f"Add: {signed_x} + {signed_y} = {total} (x 10^{e})")

    # determine the sign of the result
    # a non-zero total takes its own sign
    # an exact zero keeps the sign both addends share (-0 + -0 = -0)
    # addends of opposite sign give +0, except when rounding toward
    # -infinity, which gives -0 (IEEE 754, section 6.3)
    if total != 0:
        sign = 1 if total < 0 else 0
    elif sign_x == sign_y:
        sign = sign_x
    else:
        sign = 1 if mode == ROUND_DOWN else 0

    # round the result to Decimal32 precision then encode
    return encode_result(
        round_result(sign, abs(total), e, mode, steps),
        steps
    )
