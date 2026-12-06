from decimal import Decimal

import pytest

from decimal32.subtraction import subtract

# rounding mode keys, same as the ones round_number() returns
CHOP, UP, DOWN, EVEN = "chopping", "round_up", "round_down", "ties_to_even"
MODES = [CHOP, UP, DOWN, EVEN]

# IDs refer to the .decTest files
#   subxNNN   subtract.decTest, copied as is
#   subxNNN~  subtract.decTest, adapted to 7 digits (decTest uses 9 digits)
#   decsNNN   dsEncode.decTest
#   no ID     extra case, not in decTest


def check(result, expected, label=""):
    """Compare sign, coefficient and exponent (Decimal == ignores trailing zeros)."""
    want = Decimal(expected)

    if want.is_nan():
        assert result.kind == "qnan", f"{label}: expected NaN, got {result.kind}"
    elif want.is_infinite():
        assert result.kind == "inf", f"{label}: expected {expected}, got {result.kind}"
        assert result.sign == int(want.is_signed()), f"{label}: wrong sign"
    else:
        t = want.as_tuple()
        wanted = (t.sign, int("".join(map(str, t.digits))), t.exponent)
        got = (result.sign, result.coefficient, result.exponent)
        assert got == wanted, f"{label}: expected {expected} {wanted}, got {got}"


def hex_of(result):
    return result.hex.upper().replace("0X", "").replace(" ", "")


# ---------- normal cases (subtract.decTest) ----------

NORMAL = [
    # subx001-007
    ("subx001", "0", "0", "0"),
    ("subx002", "1", "1", "0"),
    ("subx003", "1", "2", "-1"),
    ("subx004", "2", "1", "1"),
    ("subx005", "2", "2", "0"),
    ("subx006", "3", "2", "1"),
    ("subx007", "2", "3", "-1"),
    # negative first operand, subx011-017
    ("subx011", "-0", "0", "-0"),
    ("subx012", "-1", "1", "-2"),
    ("subx013", "-1", "2", "-3"),
    ("subx014", "-2", "1", "-3"),
    ("subx015", "-2", "2", "-4"),
    ("subx016", "-3", "2", "-5"),
    ("subx017", "-2", "3", "-5"),
    # negative second operand, subx021-027
    ("subx021", "0", "-0", "0"),
    ("subx022", "1", "-1", "2"),
    ("subx023", "1", "-2", "3"),
    ("subx024", "2", "-1", "3"),
    ("subx025", "2", "-2", "4"),
    ("subx026", "3", "-2", "5"),
    ("subx027", "2", "-3", "5"),
    # different signs and magnitudes, subx030-038
    ("subx030", "11", "1", "10"),
    ("subx031", "10", "1", "9"),
    ("subx032", "9", "1", "8"),
    ("subx033", "1", "1", "0"),
    ("subx034", "0", "1", "-1"),
    ("subx035", "-1", "1", "-2"),
    ("subx036", "-9", "1", "-10"),
    ("subx037", "-10", "1", "-11"),
    ("subx038", "-11", "1", "-12"),
    # fractions, subx040-046
    ("subx040", "5.75", "3.3", "2.45"),
    ("subx041", "5", "-3", "8"),
    ("subx042", "-5", "-3", "-2"),
    ("subx043", "-7", "2.5", "-9.5"),
    ("subx044", "0.7", "0.3", "0.4"),
    ("subx045", "1.3", "0.3", "1.0"),
    ("subx046", "1.25", "1.25", "0.00"),
    # decimal point and trailing zeros, subx090-108
    ("subx090", "00.0", "0.0", "0.0"),
    ("subx091", "00.0", "0.00", "0.00"),
    ("subx092", "0.00", "00.0", "0.00"),
    ("subx095", "3", ".3", "2.7"),
    ("subx096", "3.", ".3", "2.7"),
    ("subx097", "3.0", ".3", "2.7"),
    ("subx098", "3.00", ".3", "2.70"),
    ("subx099", "3", "3", "0"),
    ("subx100", "3", "+3", "0"),
    ("subx101", "3", "-3", "6"),
    ("subx102", "3", "0.3", "2.7"),
    ("subx105", "3.00", "0.3", "2.70"),
    ("subx108", "3", "-3.0", "6.0"),
    # close operands, subx120-130
    ("subx120", "10.23456784", "10.23456789", "-5E-8"),
    ("subx121", "10.23456785", "10.23456789", "-4E-8"),
    ("subx122", "10.23456786", "10.23456789", "-3E-8"),
    ("subx123", "10.23456787", "10.23456789", "-2E-8"),
    ("subx124", "10.23456788", "10.23456789", "-1E-8"),
    ("subx125", "10.23456789", "10.23456789", "0E-8"),
    ("subx126", "10.23456790", "10.23456789", "1E-8"),
    ("subx127", "10.23456791", "10.23456789", "2E-8"),
    ("subx128", "10.23456792", "10.23456789", "3E-8"),
    ("subx129", "10.23456793", "10.23456789", "4E-8"),
    ("subx130", "10.23456794", "10.23456789", "5E-8"),
    # small differences around 1, subx142-143
    ("subx142", "1", "0.999999999", "1E-9"),
    ("subx143", "0.999999999", "1", "-1E-9"),
]


@pytest.mark.parametrize("case_id,a,b,expected", NORMAL, ids=[c[0] for c in NORMAL])
def test_normal(case_id, a, b, expected):
    check(subtract(a, b, mode=EVEN), expected, f"{case_id}: {a} - {b}")


# ---------- rounding to 7 digits ----------
# adapted from subx500-564. "down" in decTest is chopping.
# expected order: chopping, round up, round down, ties to even

ROUNDING = [
    ("subx524~", "1234567", "0.4", ("1234566", "1234567", "1234566", "1234567")),
    ("subx528~ tie", "1234567", "0.5", ("1234566", "1234567", "1234566", "1234566")),
    ("subx541~ tie", "1234568", "0.5", ("1234567", "1234568", "1234567", "1234568")),
    ("subx530~", "1234567", "0.500001", ("1234566", "1234567", "1234566", "1234566")),
    ("subx508~", "1234567", "-0.5", ("1234567", "1234568", "1234567", "1234568")),
    ("subx524~ negative", "0.4", "1234567", ("-1234566", "-1234566", "-1234567", "-1234567")),
    ("subx528~ negative tie", "0.5", "1234567", ("-1234566", "-1234566", "-1234567", "-1234566")),
    # extra: sticky bit decides the tie
    ("sticky below half", "1234567", "0.5000001", ("1234566", "1234567", "1234566", "1234566")),
    ("sticky above half", "1234567", "0.4999999", ("1234566", "1234567", "1234566", "1234567")),
    # extra: rounding carries into an 8th digit
    ("carry", "9999999", "-0.5", ("9999999", "1.000000E+7", "9999999", "1.000000E+7")),
    # extra: 191 digits when aligned
    ("far apart exponents", "1E+90", "1E-101", ("9.999999E+89", "1.000000E+90", "9.999999E+89", "1.000000E+90")),
]


@pytest.mark.parametrize("case_id,a,b,expected", ROUNDING, ids=[c[0] for c in ROUNDING])
def test_rounding_modes(case_id, a, b, expected):
    for mode, want in zip(MODES, expected):
        check(subtract(a, b, mode=mode), want, f"{case_id}: {a} - {b} [{mode}]")


# ---------- operands with more than 7 digits ----------
# subx670-674~ (inputs must not be rounded first), sub731-742~

LONG = [
    ("subx670~", "1234567", "1234566.1", "0.9"),
    ("subx671~", "1234567", "1234566.9", "0.1"),
    ("subx672~", "1234567", "1234567.1", "-0.1"),
    ("subx673~", "1234567", "1234567.5", "-0.5"),
    ("subx674~", "1234567", "1234567.9", "-0.9"),
    ("sub731~", "1234567000", "0", "1.234567E+9"),
    ("sub737~", "12345678", "0", "1.234568E+7"),
    ("sub738~", "0", "12345678", "-1.234568E+7"),
    ("sub741~ tie", "123456785", "0", "1.234568E+8"),
]


@pytest.mark.parametrize("case_id,a,b,expected", LONG, ids=[c[0] for c in LONG])
def test_long_operands(case_id, a, b, expected):
    check(subtract(a, b, mode=EVEN), expected, f"{case_id}: {a} - {b}")


# ---------- special cases: infinity and NaN (subx780-853) ----------

SPECIAL = [
    ("subx781", "-Inf", "1000", "-Infinity"),
    ("subx783", "-Inf", "-0", "-Infinity"),
    ("subx787", "-1000", "Inf", "-Infinity"),
    ("subx790", "0", "Inf", "-Infinity"),
    ("subx788", "-Inf", "Inf", "-Infinity"),
    ("subx801", "Inf", "1000", "Infinity"),
    ("subx806", "Inf", "-1000", "Infinity"),
    ("subx807", "Inf", "-Inf", "Infinity"),
    ("subx808", "-1000", "-Inf", "Infinity"),
    ("subx813", "1", "-Inf", "Infinity"),
    ("subx800", "Inf", "Inf", "NaN"),
    ("subx809", "-Inf", "-Inf", "NaN"),
    ("subx821", "NaN", "Inf", "NaN"),
    ("subx823", "NaN", "1", "NaN"),
    ("subx833", "-0", "NaN", "NaN"),
    ("subx822", "-NaN", "1000", "NaN"),
    ("subx841", "sNaN", "Inf", "NaN"),
    ("subx843", "sNaN", "1", "NaN"),
    ("subx850", "NaN", "sNaN", "NaN"),
]


@pytest.mark.parametrize("case_id,a,b,expected", SPECIAL, ids=[c[0] for c in SPECIAL])
def test_infinity_and_nan(case_id, a, b, expected):
    check(subtract(a, b, mode=EVEN), expected, f"{case_id}: {a} - {b}")


# ---------- sign of zero ----------
# subx011 and subx021 are in decTest. Rounding toward -infinity gives -0
# for x - x (IEEE 754 6.3); that is not in this decTest file.

ZERO_SIGN = [
    ("subx011", "-0", "0", ("-0", "-0", "-0", "-0")),
    ("subx021", "0", "-0", ("0", "0", "0", "0")),
    ("0 - 0", "0", "0", ("0", "0", "-0", "0")),
    ("5 - 5", "5", "5", ("0", "0", "-0", "0")),
    ("-5 - -5", "-5", "-5", ("0", "0", "-0", "0")),
    ("-0 - -0", "-0", "-0", ("0", "0", "-0", "0")),
]


@pytest.mark.parametrize("case_id,a,b,expected", ZERO_SIGN, ids=[c[0] for c in ZERO_SIGN])
def test_sign_of_zero(case_id, a, b, expected):
    for mode, want in zip(MODES, expected):
        check(subtract(a, b, mode=mode), want, f"{case_id}: {a} - {b} [{mode}]")


# ---------- overflow ----------
# adapted from subx712-727. chopping and the modes that round toward zero
# give the largest finite number (9.999999E+96) instead of Infinity.

OVERFLOW = [
    ("subx712~", "9.999999E+96", "-9.999999E+96", ("9.999999E+96", "Infinity", "9.999999E+96", "Infinity")),
    ("subx713~", "9999999E+90", "-1E+90", ("9.999999E+96", "Infinity", "9.999999E+96", "Infinity")),
    ("subx722~", "1E+97", "0", ("9.999999E+96", "Infinity", "9.999999E+96", "Infinity")),
    ("subx723~", "-9.999999E+96", "1", ("-9.999999E+96", "-9.999999E+96", "-Infinity", "-9.999999E+96")),
    ("subx720~", "1", "9.999999E+96", ("-9.999998E+96", "-9.999998E+96", "-9.999999E+96", "-9.999999E+96")),
    ("max + 0.4E+90", "9999999E+90", "-0.4E+90", ("9.999999E+96", "Infinity", "9.999999E+96", "9.999999E+96")),
    ("max + 0.5E+90", "9999999E+90", "-0.5E+90", ("9.999999E+96", "Infinity", "9.999999E+96", "Infinity")),
]


@pytest.mark.parametrize("case_id,a,b,expected", OVERFLOW, ids=[c[0] for c in OVERFLOW])
def test_overflow(case_id, a, b, expected):
    for mode, want in zip(MODES, expected):
        check(subtract(a, b, mode=mode), want, f"{case_id}: {a} - {b} [{mode}]")


# ---------- exponent clamping (dsEncode.decTest) ----------

CLAMP = [
    ("decs035", "1.23E+96", "0", "1.230000E+96"),
    ("decs037", "1E+96", "0", "1.000000E+96"),
    ("decs415~", "0E+96", "0E+95", "0E+90"),
    ("decs400~", "0E-400", "0E-400", "0E-101"),
]


@pytest.mark.parametrize("case_id,a,b,expected", CLAMP, ids=[c[0] for c in CLAMP])
def test_clamping(case_id, a, b, expected):
    check(subtract(a, b, mode=EVEN), expected, f"{case_id}: {a} - {b}")


# ---------- subnormals and underflow ----------
# adapted from subx1010-1118. smallest exponent is -101, so smallest value is 1E-101

SUBNORMAL = [
    ("subx1011~", "0", "0.1E-95", ("-1E-96",) * 4),
    ("smallest value", "0", "1E-101", ("-1E-101",) * 4),
    ("subx1017~", "0", "6E-102", ("-0E-101", "-0E-101", "-1E-101", "-1E-101")),
    ("subx1018~", "0", "4E-102", ("-0E-101", "-0E-101", "-1E-101", "-0E-101")),
    ("subx1018~ tie", "0", "5E-102", ("-0E-101", "-0E-101", "-1E-101", "-0E-101")),
    ("subx1020~", "0", "1E-103", ("-0E-101", "-0E-101", "-1E-101", "-0E-101")),
    ("subx1037~", "0", "-6E-102", ("0E-101", "1E-101", "0E-101", "1E-101")),
    ("subx1056~", "1E-101", "1.4E-101", ("-0E-101", "-0E-101", "-1E-101", "-0E-101")),
    ("subx1111~", "1.2345678E-96", "1.2345671E-96", ("0E-101", "1E-101", "0E-101", "0E-101")),
    ("subx1115~", "1.2345678E-96", "1.2315678E-96", ("3.00E-99",) * 4),
]


@pytest.mark.parametrize("case_id,a,b,expected", SUBNORMAL, ids=[c[0] for c in SUBNORMAL])
def test_subnormal(case_id, a, b, expected):
    for mode, want in zip(MODES, expected):
        check(subtract(a, b, mode=mode), want, f"{case_id}: {a} - {b} [{mode}]")


# ---------- hex input (values from dsEncode.decTest) ----------

HEX = [
    ("decs056 123 - 49", "225000A3", "22500049", "22500074"),
    ("decs702 10 - 9", "22500010", "22500009", "22500001"),
    ("decs701 9 - 10", "22500009", "22500010", "A2500001"),
    ("decs002 -7.50 - -7.50", "A23003D0", "A23003D0", "22300000"),
    ("decs428 -0 - 0", "A2500000", "22500000", "A2500000"),
    ("decs036 clamped", "47F4C000", "22500000", "47F4C000"),
    ("decs032 overflow", "77F3FCFF", "F7F3FCFF", "78000000"),
    ("decs500 Inf - 1", "78000000", "22500001", "78000000"),
    ("decs500 1 - Inf", "22500001", "78000000", "F8000000"),
    ("decs500 Inf - Inf", "78000000", "78000000", "7C000000"),
]


@pytest.mark.parametrize("case_id,a,b,expected", HEX, ids=[c[0] for c in HEX])
def test_hex_input(case_id, a, b, expected):
    result = subtract(a, b, input_type="hex", mode=EVEN)
    assert hex_of(result) == expected, f"{case_id}: got {hex_of(result)}"


def test_decimal_input_hex_output():
    assert hex_of(subtract("123", "49")) == "22500074"
    assert hex_of(subtract("1", "Inf")) == "F8000000"


# ---------- other input formats ----------

FORMATS = [
    ("subx702~", "12E+3", "-3456", "15456"),
    ("exponent form", "1E+2", "1E+1", "9E+1"),
    ("plus signs", "+7", "+2", "5"),
    ("spaces", "  5 ", "3", "2"),
]


@pytest.mark.parametrize("case_id,a,b,expected", FORMATS, ids=[c[0] for c in FORMATS])
def test_input_formats(case_id, a, b, expected):
    check(subtract(a, b, mode=EVEN), expected, f"{case_id}: {a!r} - {b!r}")


@pytest.mark.parametrize("a,b", [("abc", "1"), ("1", "1,5"), ("", "1")])
def test_invalid_input(a, b):
    with pytest.raises(ValueError):
        subtract(a, b)


# ---------- output ----------

def test_output_fields():
    result = subtract("123", "49")

    assert result.steps
    assert len(result.binary.replace(" ", "").replace("|", "")) == 32
    assert hex_of(result) == "22500074"
    assert Decimal(str(result.decimal)) == Decimal("74")