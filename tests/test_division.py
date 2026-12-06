from decimal import Decimal

import pytest

from decimal32.division import divide

# rounding mode keys, same as the ones round_number() returns
CHOP, UP, DOWN, EVEN = "chopping", "round_up", "round_down", "ties_to_even"
MODES = [CHOP, UP, DOWN, EVEN]

# IDs refer to the .decTest files
#   divxNNN   divide.decTest, copied as is (result also valid in Decimal32)
#   divxNNN~  divide.decTest, adapted to Decimal32 (decTest uses 9+ digits and a
#             bigger exponent range)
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


# ---------- normal cases, exact results (divide.decTest) ----------

NORMAL = [
    # sanity checks, divx001-019
    ("divx001", "1", "1", "1"),
    ("divx002", "2", "1", "2"),
    ("divx003", "1", "2", "0.5"),
    ("divx004", "2", "2", "1"),
    ("divx005", "0", "1", "0"),
    ("divx006", "0", "2", "0"),
    ("divx009", "3", "3", "1"),
    ("divx010", "2.4", "1", "2.4"),
    ("divx011", "2.4", "-1", "-2.4"),
    ("divx012", "-2.4", "1", "-2.4"),
    ("divx013", "-2.4", "-1", "2.4"),
    ("divx014", "2.40", "1", "2.40"),
    ("divx015", "2.400", "1", "2.400"),
    ("divx016", "2.4", "2", "1.2"),
    ("divx017", "2.400", "2", "1.200"),
    ("divx018", "2.", "2", "1"),
    ("divx019", "20", "20", "1"),
    # scaling, divx020-033
    ("divx020", "187", "187", "1"),
    ("divx021", "5", "2", "2.5"),
    ("divx022", "50", "20", "2.5"),
    ("divx023", "500", "200", "2.5"),
    ("divx024", "50.0", "20.0", "2.5"),
    ("divx025", "5.00", "2.00", "2.5"),
    ("divx026", "5", "2.0", "2.5"),
    ("divx028", "5", "0.20", "25"),
    ("divx030", "10", "1", "10"),
    ("divx032", "1000", "1", "1000"),
    ("divx033", "1000", "100", "10"),
    # powers of two, divx035-046
    ("divx035", "1", "2", "0.5"),
    ("divx036", "1", "4", "0.25"),
    ("divx037", "1", "8", "0.125"),
    ("divx038", "1", "16", "0.0625"),
    ("divx039", "1", "32", "0.03125"),
    ("divx040", "1", "64", "0.015625"),
    ("divx041", "1", "-2", "-0.5"),
    ("divx043", "1", "-8", "-0.125"),
    ("divx046", "1", "-64", "-0.015625"),
    ("divx047", "-1", "2", "-0.5"),
    ("divx058", "-1", "-64", "0.015625"),
    # exponents, divx095, divx120-133
    ("divx095", "1", "1E-8", "1E+8"),
    ("divx099", "1", "1E-12", "1E+12"),
    ("divx120", "3E+1", "0.001", "3E+4"),
    ("divx121", "2.200", "2", "1.100"),
    ("divx133", "12345", "5", "2469"),
    # trailing zeros, divx511-557
    ("divx511", "1", "2", "0.5"),
    ("divx512", "1.0", "2", "0.5"),
    ("divx513", "1.00", "2", "0.50"),
    ("divx514", "1.000", "2", "0.500"),
    ("divx518", "1.0000000", "2", "0.5000000"),
    ("divx519", "1.00", "2.00", "0.5"),
    ("divx521", "2", "1", "2"),
    ("divx522", "2", "1.0", "2"),
    ("divx528", "2", "1.0000000", "2"),
    ("divx529", "2.00", "1.00", "2"),
    ("divx530", "2.40", "2", "1.20"),
    ("divx531", "2.40", "4", "0.60"),
    ("divx532", "2.40", "10", "0.24"),
    ("divx533", "2.40", "2.0", "1.2"),
    ("divx536", "2.40", "2.00", "1.2"),
    ("divx539", "0.9", "0.1", "9"),
    ("divx540", "0.9", "0.01", "9E+1"),
    ("divx541", "0.9", "0.001", "9E+2"),
    ("divx545", "5", "20", "0.25"),
    ("divx547", "2.400", "2", "1.200"),
    ("divx548", "2.400", "2.0", "1.20"),
    ("divx549", "2.400", "2.400", "1"),
    ("divx550", "240", "1", "240"),
    ("divx552", "240", "100", "2.4"),
    ("divx553", "240", "1000", "0.24"),
    ("divx557", "2400", "1000", "2.4"),
    # positive exponents, divx590-597 (precision 7 in decTest)
    ("divx590", "2.4E+6", "2", "1.2E+6"),
    ("divx591", "2.40E+6", "2", "1.20E+6"),
    ("divx593", "2.4000E+6", "2", "1.2000E+6"),
    ("divx594", "24E+5", "2", "1.2E+6"),
    ("divx597", "24000E+2", "2", "1.2000E+6"),
    # SQL proposal examples, divx1024-1033 (precision 7 in decTest)
    ("divx1024", "100E-2", "1000E-3", "1"),
    ("divx1026", "2400E-3", "2E0", "1.200"),
    ("divx1030", "5E0", "2E-1", "25"),
    ("divx1032", "480E-2", "3E0", "1.60"),
    ("divx1033", "47E-1", "2E0", "2.35"),
]


@pytest.mark.parametrize("case_id,a,b,expected", NORMAL, ids=[c[0] for c in NORMAL])
def test_normal(case_id, a, b, expected):
    check(divide(a, b, mode=EVEN), expected, f"{case_id}: {a} / {b}")


# ---------- results that need rounding to 7 digits ----------
# adapted from divx102-108, divx130-132, divx500, divx1050-1051
# expected order: chopping, round up, round down, ties to even

ROUNDING = [
    ("divx102~ 1/3", "1", "3", ("0.3333333", "0.3333334", "0.3333333", "0.3333333")),
    ("divx105~ 1/6", "1", "6", ("0.1666666", "0.1666667", "0.1666666", "0.1666667")),
    ("divx106~ 1/7", "1", "7", ("0.1428571", "0.1428572", "0.1428571", "0.1428571")),
    ("divx108~ 1/9", "1", "9", ("0.1111111", "0.1111112", "0.1111111", "0.1111111")),
    ("divx500~ 1/9.9", "1", "9.9", ("0.1010101", "0.1010102", "0.1010101", "0.1010101")),
    ("divx1050~ 5/9", "5", "9", ("0.5555555", "0.5555556", "0.5555555", "0.5555556")),
    ("divx1051~ 5/11", "5", "11", ("0.4545454", "0.4545455", "0.4545454", "0.4545455")),
    ("divx130~", "12345", "4.999", ("2469.493", "2469.494", "2469.493", "2469.494")),
    ("divx132~", "12345", "4.9", ("2519.387", "2519.388", "2519.387", "2519.388")),
    # extra: negative results, the direction of round up/down flips
    ("negative -1/3", "-1", "3", ("-0.3333333", "-0.3333333", "-0.3333334", "-0.3333333")),
    ("negative 1/-6", "1", "-6", ("-0.1666666", "-0.1666666", "-0.1666667", "-0.1666667")),
    # extra: exact result with 7 or fewer digits, no mode changes it
    ("exact 1/8", "1", "8", ("0.125", "0.125", "0.125", "0.125")),
]


@pytest.mark.parametrize("case_id,a,b,expected", ROUNDING, ids=[c[0] for c in ROUNDING])
def test_rounding_modes(case_id, a, b, expected):
    for mode, want in zip(MODES, expected):
        check(divide(a, b, mode=mode), want, f"{case_id}: {a} / {b} [{mode}]")


# ---------- operands or results with more than 7 digits ----------
# adapted from divx070-082 and divx401-411

PRECISION = [
    ("divx070~", "9999999", "1", ("9999999",) * 4),
    ("divx071~", "9999999.4", "1", ("9999999", "1.000000E+7", "9999999", "9999999")),
    ("divx072~ tie, carries", "9999999.5", "1", ("9999999", "1.000000E+7", "9999999", "1.000000E+7")),
    ("divx073~", "9999999.9", "1", ("9999999", "1.000000E+7", "9999999", "1.000000E+7")),
    ("divx082~", "99999999", "1", ("9.999999E+7", "1.000000E+8", "9.999999E+7", "1.000000E+8")),
    ("divx401~", "12345678000", "1", ("1.234567E+10", "1.234568E+10", "1.234567E+10", "1.234568E+10")),
    ("divx402~", "1", "12345678000", ("8.100000E-11", "8.100001E-11", "8.100000E-11", "8.100001E-11")),
    ("divx411~", "12345696", "1", ("1.234569E+7", "1.234570E+7", "1.234569E+7", "1.234570E+7")),
]


@pytest.mark.parametrize("case_id,a,b,expected", PRECISION, ids=[c[0] for c in PRECISION])
def test_long_operands_and_results(case_id, a, b, expected):
    for mode, want in zip(MODES, expected):
        check(divide(a, b, mode=mode), want, f"{case_id}: {a} / {b} [{mode}]")


# ---------- zero dividend: exponent is the difference of the exponents ----------
# divx090-094, divx301-346 (divide into 0), divx484-489 (RMS table, Decimal32 context)

ZERO = [
    ("divx090", "0.", "1", "0"),
    ("divx091", ".0", "1", "0.0"),
    ("divx092", "0.00", "1", "0.00"),
    ("divx093", "0.00E+9", "1", "0E+7"),
    ("divx094", "0.0000E-50", "1", "0E-54"),
    ("divx301", "0", "7", "0"),
    ("divx302", "0", "7E-5", "0E+5"),
    ("divx303", "0", "7E-1", "0E+1"),
    ("divx304", "0", "7E+1", "0.0"),
    ("divx305", "0", "7E+5", "0.00000"),
    ("divx307", "0", "7E+7", "0E-7"),
    ("divx310", "0", "70E+0", "0"),
    ("divx322", "0", "700E+77", "0E-77"),
    ("divx331", "0E-3", "7E-5", "0E+2"),
    ("divx332", "0E-3", "7E-1", "0.00"),
    ("divx334", "0E-3", "7E+5", "0E-8"),
    ("divx336", "0E-1", "7E-1", "0"),
    ("divx339", "0E+1", "7E-5", "0E+6"),
    ("divx341", "0E+1", "7E+1", "0"),
    ("divx346", "0E+3", "7E+5", "0.00"),
    ("divx484", "0e5", "1e3", "0E+2"),
    ("divx486", "0e5", "10e2", "0E+3"),
    ("divx488", "0e5", "100e1", "0E+4"),
    # exponent clamping (adapted from divx355 and divx383, whose context differs)
    ("divx383~ 0E+96 / 1 clamps to 0E+90", "0E+96", "1", "0E+90"),
    ("divx355~ 0E-101 / 10 stays 0E-101", "0E-101", "10", "0E-101"),
    # extra: sign of a zero quotient is the xor of the operand signs
    ("-0 / 5", "-0", "5", "-0"),
    ("0 / -5", "0", "-5", "-0"),
    ("-0 / -5", "-0", "-5", "0"),
]


@pytest.mark.parametrize("case_id,a,b,expected", ZERO, ids=[c[0] for c in ZERO])
def test_zero_dividend(case_id, a, b, expected):
    check(divide(a, b, mode=EVEN), expected, f"{case_id}: {a} / {b}")


# ---------- special cases: division by zero, Infinity, NaN ----------

SPECIAL = [
    # nonzero / 0 is Infinity, divx745-778
    ("divx745", "-1", "0", "-Infinity"),
    ("divx746", "-1", "-0", "Infinity"),
    ("divx747", "1", "0", "Infinity"),
    ("divx748", "1", "-0", "-Infinity"),
    ("divx755", "-1.0", "0", "-Infinity"),
    ("divx758", "1.0", "-0", "-Infinity"),
    ("divx765", "-1", "0.0", "-Infinity"),
    ("divx768", "1", "-0.0", "-Infinity"),
    ("divx775", "-1.0", "0.0", "-Infinity"),
    ("divx776", "-1.0", "-0.0", "Infinity"),
    # 0 / 0 is NaN, divx732-736
    ("divx732", "00.00", "0.000", "NaN"),
    ("divx733", "00.00", "0E-3", "NaN"),
    ("divx734", "0", "-0", "NaN"),
    ("divx735", "-0", "0", "NaN"),
    ("divx736", "-0", "-0", "NaN"),
    # Infinity dividend, divx780-815
    ("divx780", "Inf", "-Inf", "NaN"),
    ("divx781", "Inf", "-1000", "-Infinity"),
    ("divx782", "Inf", "-1", "-Infinity"),
    ("divx783", "Inf", "-0", "-Infinity"),
    ("divx784", "Inf", "0", "Infinity"),
    ("divx785", "Inf", "1", "Infinity"),
    ("divx786", "Inf", "1000", "Infinity"),
    ("divx787", "Inf", "Inf", "NaN"),
    ("divx789", "-Inf", "Inf", "NaN"),
    ("divx800", "-Inf", "-Inf", "NaN"),
    ("divx801", "-Inf", "-1000", "Infinity"),
    ("divx803", "-Inf", "-0", "Infinity"),
    ("divx804", "-Inf", "0", "-Infinity"),
    ("divx806", "-Inf", "1000", "-Infinity"),
    # finite / Infinity is a zero with the smallest exponent. decTest shows
    # 0E-398 (its Etiny), which is 0E-101 in Decimal32
    ("divx788~", "-1000", "Inf", "-0E-101"),
    ("divx790~", "-1", "Inf", "-0E-101"),
    ("divx791~", "-0", "Inf", "-0E-101"),
    ("divx792~", "0", "Inf", "0E-101"),
    ("divx793~", "1", "Inf", "0E-101"),
    ("divx794~", "1000", "Inf", "0E-101"),
    ("divx810~", "-1", "-Inf", "0E-101"),
    ("divx811~", "-0", "-Inf", "0E-101"),
    ("divx812~", "0", "-Inf", "-0E-101"),
    ("divx814~", "1000", "-Inf", "-0E-101"),
    # quiet NaN operands, divx821-837
    ("divx821", "NaN", "-Inf", "NaN"),
    ("divx824", "NaN", "-0", "NaN"),
    ("divx826", "NaN", "1", "NaN"),
    ("divx828", "NaN", "Inf", "NaN"),
    ("divx829", "NaN", "NaN", "NaN"),
    ("divx830", "-Inf", "NaN", "NaN"),
    ("divx834", "0", "NaN", "NaN"),
    ("divx836", "1000", "NaN", "NaN"),
    # signaling NaN operands give a quiet NaN, divx841-859
    ("divx841", "sNaN", "-Inf", "NaN"),
    ("divx845", "sNaN", "0", "NaN"),
    ("divx849", "sNaN", "sNaN", "NaN"),
    ("divx851", "-Inf", "sNaN", "NaN"),
    ("divx855", "0", "sNaN", "NaN"),
    ("divx858", "Inf", "sNaN", "NaN"),
]


@pytest.mark.parametrize("case_id,a,b,expected", SPECIAL, ids=[c[0] for c in SPECIAL])
def test_special_cases(case_id, a, b, expected):
    check(divide(a, b, mode=EVEN), expected, f"{case_id}: {a} / {b}")


# ---------- overflow ----------
# adapted from divx951, divx970-993. chopping and the modes that round
# toward zero give the largest finite number (9.999999E+96) instead of Infinity

OVERFLOW = [
    ("divx970~", "1E+90", "1E-90", ("9.999999E+96", "Infinity", "9.999999E+96", "Infinity")),
    ("divx984~", "9.999999E+90", "1E-10", ("9.999999E+96", "Infinity", "9.999999E+96", "Infinity")),
    ("divx985~ negative", "1E+96", "-1E-5", ("-9.999999E+96", "-9.999999E+96", "-Infinity", "-Infinity")),
    ("divx990~", "9.999999E+96", "0.5", ("9.999999E+96", "Infinity", "9.999999E+96", "Infinity")),
    ("divx992~", "9.999999E+96", "0.01", ("9.999999E+96", "Infinity", "9.999999E+96", "Infinity")),
    # extra: the largest value divided by 1 is exact, no overflow
    ("max / 1", "9.999999E+96", "1", ("9.999999E+96",) * 4),
    ("just below max", "9.999999E+96", "1.000001", ("9.999989E+96", "9.999990E+96", "9.999989E+96", "9.999989E+96")),
]


@pytest.mark.parametrize("case_id,a,b,expected", OVERFLOW, ids=[c[0] for c in OVERFLOW])
def test_overflow(case_id, a, b, expected):
    for mode, want in zip(MODES, expected):
        check(divide(a, b, mode=mode), want, f"{case_id}: {a} / {b} [{mode}]")


# ---------- subnormals and underflow ----------
# adapted from divx952-983 and divx1001-1003. smallest exponent is -101

UNDERFLOW = [
    ("divx960~ exact subnormal", "1E-60", "1E+41", ("1E-101",) * 4),
    ("divx967~ exact subnormal", "1E-100", "10", ("1E-101",) * 4),
    ("divx966~", "1E-60", "1E+47", ("0E-101", "1E-101", "0E-101", "0E-101")),
    ("divx968~", "1E-100", "100", ("0E-101", "1E-101", "0E-101", "0E-101")),
    ("divx952~ sticky bit", "0.100", "9E+99", ("1E-101", "2E-101", "1E-101", "1E-101")),
    ("divx953~", "9E-100", "9.100", ("9E-101", "1.0E-100", "9E-101", "1.0E-100")),
    ("divx954~", "-1.23456789", "9E+99", ("-1.3E-100", "-1.3E-100", "-1.4E-100", "-1.4E-100")),
    # sign of a zero that comes from underflow, divx980-983
    ("divx980~", "1E-100", "1E+9", ("0E-101", "1E-101", "0E-101", "0E-101")),
    ("divx981~", "1E-100", "-1E+9", ("-0E-101", "-0E-101", "-1E-101", "-0E-101")),
    ("divx982~", "-1E-100", "1E+9", ("-0E-101", "-0E-101", "-1E-101", "-0E-101")),
    ("divx983~", "-1E-100", "-1E+9", ("0E-101", "1E-101", "0E-101", "0E-101")),
    # double rounding of subnormals, divx1001-1003
    ("divx1001~", "1.234564E-96", "1", ("1.23456E-96", "1.23457E-96", "1.23456E-96", "1.23456E-96")),
    ("divx1002~ tie", "1.234565E-96", "1", ("1.23456E-96", "1.23457E-96", "1.23456E-96", "1.23456E-96")),
    ("divx1003~", "1.234566E-96", "1", ("1.23456E-96", "1.23457E-96", "1.23456E-96", "1.23457E-96")),
    # extra: exactly half of the smallest unit (tie goes to even, which is 0)
    ("half unit 5E-101 / 10", "5E-101", "10", ("0E-101", "1E-101", "0E-101", "0E-101")),
    ("0.6 unit 6E-101 / 10", "6E-101", "10", ("0E-101", "1E-101", "0E-101", "1E-101")),
]


@pytest.mark.parametrize("case_id,a,b,expected", UNDERFLOW, ids=[c[0] for c in UNDERFLOW])
def test_underflow(case_id, a, b, expected):
    for mode, want in zip(MODES, expected):
        check(divide(a, b, mode=mode), want, f"{case_id}: {a} / {b} [{mode}]")


# ---------- hex input (values from dsEncode.decTest) ----------

HEX = [
    ("decs701,010,158 9 / -0.750", "22500009", "A22003D0", "A2500012"),
    ("decs753,058,718 888 / 12", "2250036E", "22500012", "22500074"),
    ("decs753,718,058 888 / 74", "2250036E", "22500074", "22500012"),
    ("decs056,156,160 123 / -123", "225000A3", "A25000A3", "A2500001"),
    ("decs002,060 -7.50 / -7.50", "A23003D0", "A23003D0", "22500001"),
    ("decs500 Inf / 1 (cf. divx785)", "78000000", "22500001", "78000000"),
    ("decs404 1 / Inf (cf. divx793)", "22500001", "78000000", "00000000"),
    ("decs421 -1 / Inf (cf. divx790)", "A2500001", "78000000", "80000000"),
    ("decs500 1 / 0 (cf. divx747)", "22500001", "22500000", "78000000"),
    ("decs510 0 / 0 (cf. divx732)", "22500000", "22500000", "7C000000"),
    ("decs510 Inf / Inf (cf. divx787)", "78000000", "78000000", "7C000000"),
]


@pytest.mark.parametrize("case_id,a,b,expected", HEX, ids=[c[0].split(" ")[0] + f"-{i}" for i, c in enumerate(HEX)])
def test_hex_input(case_id, a, b, expected):
    result = divide(a, b, input_type="hex", mode=EVEN)
    assert hex_of(result) == expected, f"{case_id}: got {hex_of(result)}"


def test_decimal_input_hex_output():
    assert hex_of(divide("888", "12")) == "22500074"
    assert hex_of(divide("1", "0")) == "78000000"


# ---------- other input formats ----------

FORMATS = [
    ("exponent form", "12E+3", "3", "4E+3"),
    ("spaces", "  5 ", "2", "2.5"),
    ("plus signs", "+7", "+2", "3.5"),
    ("trailing point", "1.", "4", "0.25"),
]


@pytest.mark.parametrize("case_id,a,b,expected", FORMATS, ids=[c[0] for c in FORMATS])
def test_input_formats(case_id, a, b, expected):
    check(divide(a, b, mode=EVEN), expected, f"{case_id}: {a!r} / {b!r}")


@pytest.mark.parametrize("a,b", [("abc", "1"), ("1", "1,5"), ("", "1")])
def test_invalid_input(a, b):
    with pytest.raises(ValueError):
        divide(a, b)


# ---------- output ----------

def test_output_fields():
    result = divide("1", "3")

    assert result.steps
    assert any("remainder" in s for s in result.steps)
    assert len(result.binary.replace(" ", "").replace("|", "")) == 32
    assert Decimal(str(result.decimal)) == Decimal("0.3333333")