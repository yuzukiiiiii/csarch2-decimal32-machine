# helper functions for both subtraction and division

from decimal import Decimal, InvalidOperation

from .constants import DECIMAL32_PRECISION
from .decoder import decode_decimal32
from .encoder import convert_decimal_to_single_precision
from .rounding import round_number

# Decimal32 exponent limits for a 7-digit coefficient
MIN_EXPONENT = -101
MAX_EXPONENT = 90

# rounding mode keys; these must match the keys returned by round_number()
CHOP = "chopping"
ROUND_UP = "round_up"        # toward +infinity
ROUND_DOWN = "round_down"    # toward -infinity
TIES_TO_EVEN = "ties_to_even"


def parse_decimal(text: str) -> Decimal:
    try:
        return Decimal(text.strip())
    except InvalidOperation:
        raise ValueError(f"Invalid decimal number: '{text}'")

def hex_to_decimal(text: str, steps: list[str]) -> Decimal:
    r = decode_decimal32(text)

    if r.kind == "inf":
        value = Decimal("-Infinity" if r.sign else "Infinity")
    elif r.kind in ("qnan", "snan"):
        value = Decimal("NaN")
    else:
        value = Decimal((
            r.sign, 
            tuple(int(c) for c in str(r.coefficient)), 
            r.exponent
        ))
    # record the decoding operation for step-by-step output
    steps.append(f"Decode {r.hex} -> {r.decimal}")

    return value

def parts(value: Decimal) -> tuple[int, int, int]:
    "Separate a finite Decimal into its sign, coefficient, and exponent"
    
    t = value.as_tuple()
    return (
        t.sign, 
        int("".join(map(str, t.digits))), 
        t.exponent
    )

def round_result(sign: int, 
                 coefficient: int, 
                 exponent: int, 
                 mode: str, 
                 steps: list[str], 
                 sticky:bool =False
) -> Decimal:
    """
    Round a decimal value to Decimal32's 7 digit
    
    The value is represented as: sign x coefficient x 10^exponent

    G (Guard): First discarded digit.
    R (Round): Second discarded digit.
    S (Sticky): 1 if any digits after G and R are nonzero.

    The coefficient must contain the retained digits and at least
    two additional digits when G and R are needed.

    sticky indicates whether additional nonzero digits exist beyond
    the digits available in coefficient.
    """

    # zero does not need significant digit rounding
    if coefficient == 0:
        
        return Decimal((
            sign,
            (0,),
            min(max(exponent, MIN_EXPONENT), MAX_EXPONENT)
        ))

    digits = str(coefficient)

    # determine how many digits must be removed
    # remove extra digits if the coefficient has more than 7
    # remove more digits if the exponent is below -101
    # never remove a negative number of digits
    drop = max(
        len(digits) - DECIMAL32_PRECISION,
        MIN_EXPONENT - exponent,
        0
    )

    # calculate how many digits will remain after removing extra digits
    keep = len(digits) - drop

    # every digit is discarded: the result is either 0 or one unit (1 x 10^-101)
    # keep == 0 means the value is at least 0.1 unit, keep < 0 means below 0.1 unit
    if keep < 1:
        half = 5 * 10 ** (len(digits) - 1)  # exactly 0.5 unit
        one_unit = {
            CHOP: False,
            ROUND_UP: sign == 0,
            ROUND_DOWN: sign == 1,
        }.get(
            mode,  # ties_to_even: above half goes up, an exact tie goes to even (0)
            keep == 0 and (coefficient > half or (coefficient == half and sticky)),
        )
        steps.append(
            f"Below the smallest Decimal32 value ({mode}) -> "
            f"{int(one_unit)} x 10^{MIN_EXPONENT}"
        )
        return Decimal((sign, (int(one_unit),), MIN_EXPONENT))

    if drop > 0 or sticky:
        # identify the first two discarded digits
        guard = int(digits[keep]) if drop >= 1 else 0
        round_digit = int(digits[keep + 1]) if drop >= 2 else 0

        # check whether any remaining discarded digits are nonzero
        # also consider any additional nonzero digits from division
        remaining_digits = digits[keep + 2:] if drop > 2 else ""

        sticky_bit = int(
            any(digit != "0" for digit in remaining_digits) or sticky
        )

        # reconstruct the available digits for the rounding function
        rounding_digits = (
            digits[:keep]
            + (str(guard) if drop >= 1 else "")
            + (str(round_digit) if drop >= 2 else "")
            + (str(sticky_bit) if sticky_bit else "")
        )

        # convert the digits into a Decimal value
        # exponent is adjusted for the number of added digits
        rounding_exponent = exponent - (len(rounding_digits) - len(digits))

        rounding_value = Decimal((
            sign,
            tuple(int(c) for c in rounding_digits),
            rounding_exponent
        ))


        # exponent of the last kept digit, before rounding
        position = exponent + drop

        # apply the selected rounding method
        rounded = Decimal(
            round_number(format(rounding_value, "f"), keep)[mode]
        )

        # extract the rounded coefficient and exponent
        coefficient = int("".join(map(str, rounded.as_tuple().digits)))
        exponent = rounded.as_tuple().exponent

        
        # a carry (9.89 -> 10) can shorten the coefficient and raise the exponent
        # keep the exponent at the rounding position, the value stays the same
        if exponent > position:
            coefficient *= 10 ** (exponent - position)
            exponent = position

        # record the GRS values and rounding result
        steps.append(
            f"GRS: G={guard}, R={round_digit}, S={sticky_bit}"
        )

        steps.append(
            f"Round to {keep} digits ({mode}): "
            f"{digits[:keep]} -> {rounded}"
        )

        # remove extra trailing zeros if rounding produced
        # a coefficient with more than 7 digits
        # increase the exponent to preserve numerical value
        while (
            coefficient % 10 == 0
            and len(str(coefficient)) > DECIMAL32_PRECISION
        ):
            coefficient //= 10
            exponent += 1

    else:
        steps.append(
            f"{coefficient} has at most "
            f"{DECIMAL32_PRECISION} digits -> no rounding needed"
        )

    # if the exponent is too large, move zeros into coefficient
    # while keeping the coefficient within 7 digits
    while (
        exponent > MAX_EXPONENT
        and coefficient < 10 ** (DECIMAL32_PRECISION - 1)
    ):
        coefficient *= 10
        exponent -= 1


    # if the exponent is still too large, the value overflows
    # modes that round toward zero for this sign stop at the largest finite value
    if exponent > MAX_EXPONENT:
        if mode == CHOP or (mode == ROUND_UP and sign) or (mode == ROUND_DOWN and not sign):
            steps.append(f"Overflow ({mode}) -> largest finite value")
            return Decimal((sign, (9,) * DECIMAL32_PRECISION, MAX_EXPONENT))

        steps.append("Overflow -> Infinity")
        return Decimal("-Infinity" if sign else "Infinity")

    return Decimal((
        sign,
        tuple(int(c) for c in str(coefficient)),
        exponent
    ))

def encode_result(value: Decimal, steps: list[str]) -> list[str]:
    
    encoded = convert_decimal_to_single_precision(value)

    # decode the result again to obtain a consistent result object
    result = decode_decimal32(encoded)

    # attach the operations performed and the final representation
    # so the UI can display the complete step-by-step solution
    result.steps = steps + [
        (f"Decimal32: sign {encoded.sign} | "
        f"combination {encoded.combination} | "
        f"exponent continuation {encoded.exponent_continuation} | "
        f"coefficient continuation "
        f"{encoded.coefficient_continuation[:10]} "
        f"{encoded.coefficient_continuation[10:]}"),

        f"Binary: {result.binary}",
        f"Hex: {result.hex}",
        f"Decimal: {result.decimal}",
    ]

    return result


