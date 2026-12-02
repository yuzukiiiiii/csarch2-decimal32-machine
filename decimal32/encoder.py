from decimal import Decimal
from .models import Decimal32
from encodings.punycode import digits
from .constants import DPD_BITS_PER_GROUP, DPD_DIGITS_PER_GROUP, EXPONENT_BIAS, DECIMAL32_PRECISION 


def convert_decimal_to_single_precision(value: Decimal):
    """
    Main encoder function.

    Handles special cases, normalization, and
    construction of the Decimal32 representation.
    """
    if not isinstance(value, Decimal):
        raise ValueError("Input value must be a Decimal value")

    sign = "1" if value.is_signed() else "0"

    if value.is_nan():
        combination = "11111"
        exponent_continuation = "000000"
        coefficient_continuation = "00000000000000000000"

    elif value.is_infinite():
        combination = "11110"
        exponent_continuation = "000000"
        coefficient_continuation = "00000000000000000000"

    elif value.is_zero():
        exponent = value.as_tuple().exponent

        if not -101 <= exponent <= 90:
            raise ValueError("Exponent out of range for Decimal32 format")

        significand = "0000000"
        biased_exponent = exponent + EXPONENT_BIAS

        combination = get_combination_field(biased_exponent, significand)
        exponent_continuation = get_exponent_continuation(biased_exponent)
        coefficient_continuation = "0" * 20

    else:
        decimal_tuple = value.as_tuple()
        digits = "".join(str(digit) for digit in decimal_tuple.digits)
        exponent = decimal_tuple.exponent

        while len(digits) > DECIMAL32_PRECISION and digits.endswith("0"):
            digits = digits[:-1]
            exponent +=1

        while exponent < -101 and digits.endswith("0"):
            digits = digits[:-1]
            exponent += 1

        if len(digits) > DECIMAL32_PRECISION:
            raise ValueError("Cannot represent the value in Decimal32 format due to precision loss")

        if not -101 <= exponent <= 90:
            raise ValueError("Exponent out of range for Decimal32 format")

        significand = digits.zfill(DECIMAL32_PRECISION)

        biased_exponent = exponent + EXPONENT_BIAS

        combination = get_combination_field(biased_exponent, significand)
        exponent_continuation = get_exponent_continuation(biased_exponent)
        coefficient_continuation = encode_coefficient_continuation(significand)

    binary = (sign + combination + exponent_continuation + coefficient_continuation)

    hexadecimal = hex(int(binary, 2))[2:].upper().zfill(8)

    return Decimal32(
        binary= binary,
        hexadecimal= hexadecimal,
        sign= sign,
        combination= combination,
        exponent_continuation= exponent_continuation,
        coefficient_continuation= coefficient_continuation
    )

def get_combination_field(biased_exponent: int, significand: str) -> str:
    """Returns the 5-bit combination field."""

    if not isinstance(biased_exponent, int) or  isinstance(biased_exponent, bool):
        raise ValueError("Invalid biased exponent for combination field")

    if not 0 <= biased_exponent <= 191:
        raise ValueError("Biased exponent out of range for combination field")

    if(
        not isinstance(significand, str)
        or len(significand) != 7
        or any(digit not in '0123456789' for digit in significand)
    ):
        raise ValueError("Invalid significand for combination field")

    exponent_bits = format(biased_exponent, "08b")[:2] # Get the first 2 bits of the biased exponent
    first_digit = int(significand[0])

    if first_digit < 8:
        digit_bits = format(first_digit, "04b")
        combination = exponent_bits + digit_bits[1:]
    else:
        digit_bits = format(first_digit, "04b")
        combination = ("11" + exponent_bits + digit_bits[-1])
    return combination


def get_exponent_continuation(biased_exponent: int) -> str:
    """Returns the 6-bit exponent continuation."""
    
    if not isinstance(biased_exponent, int) or  isinstance(biased_exponent, bool):
        raise ValueError("Invalid biased exponent for exponent continuation")

    if not 0 <= biased_exponent <= 191:
        raise ValueError("Biased exponent out of range for exponent continuation")

    binary = format(biased_exponent, "08b")

    return binary[2:] #return the last 6 bits of the binary representation



def encode_dpd_group(digits: str) -> str:
    """Encodes three decimal digits into 10 DPD bits."""

    if (not isinstance(digits, str)
        or len(digits) != DPD_DIGITS_PER_GROUP
        or any(digit not in '0123456789' for digit in digits)):
        raise ValueError("Invalid digit string for DPD encoding")

    # convert to 4 bit BCD
    first = format(int(digits[0]), "04b")
    second = format(int(digits[1]), "04b")
    third = format(int(digits[2]), "04b")

    # separate bits
    a, b, c, d = first
    e, f, g, h = second
    i, j, k, m = third

    case = a + e + i

    dpd_lookup = {
        "000": "bcdfgh0jkm",
        "001": "bcdfgh100m",
        "010": "bcdjkh101m",
        "011": "bcd10h111m",
        "100": "jkdfgh110m",
        "101": "fgd01h111m",
        "110": "jkd00h111m",
        "111": "00d11h111m"
    }

    bit_values = {
        "a": a, "b": b, "c": c, "d": d,
        "e": e, "f": f, "g": g, "h": h,
        "i": i, "j": j, "k": k, "m": m
    }

    pattern = dpd_lookup[case]

    result = "".join(bit_values[bit] if bit in bit_values else bit for bit in pattern)

    assert len(result) == DPD_BITS_PER_GROUP

    return result


def encode_coefficient_continuation(significand: str) -> str:
    """Returns the 20-bit coefficient continuation."""

    if(not isinstance(significand, str)
        or len(significand) != 7
        or any(digit not in '0123456789' for digit in significand)):
        raise ValueError("Invalid significand string for coefficient continuation")

    remaining_digits = significand[1:]  # Exclude the first digit

    first_grp = remaining_digits[:3]
    second_grp = remaining_digits[3:6]

    first_encoded = encode_dpd_group(first_grp)
    second_encoded = encode_dpd_group(second_grp)

    result = first_encoded + second_encoded

    assert len(result) == 20

    return result
