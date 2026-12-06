"""Arithmetic tests for decimal32 subtraction and division."""
import random
import re
import unittest
from decimal import Decimal

from decimal32.decoder import decode_decimal32
from decimal32.division import divide
from decimal32.subtraction import subtract
from ref_decimal32 import ROUNDING, oracle, operand_hex, to_decimal

MODES = list(ROUNDING)
CHOP, UP, DOWN, EVEN = MODES


def op(text):
    """Parse decimal text into an operand tuple."""
    t = text.strip().lower()
    if t == "nan":
        return ("nan",)
    if t in ("inf", "-inf"):
        return ("inf", int(t.startswith("-")))
    d = Decimal(text).as_tuple()
    return ("fin", d.sign, int("".join(map(str, d.digits))), d.exponent)


def sub(a, b, mode=EVEN):
    """Subtract two decimal values using the selected rounding mode."""
    return subtract(operand_hex(op(a)), operand_hex(op(b)), "hex", mode)


def div(a, b, mode=EVEN):
    """Divide two decimal values using the selected rounding mode."""
    return divide(operand_hex(op(a)), operand_hex(op(b)), "hex", mode)


class Base(unittest.TestCase):
    def value(self, r):
        """Convert a finite or zero result to Decimal."""
        self.assertIn(r.kind, ("finite", "zero"), r.decimal)
        return Decimal(r.decimal)

    def check(self, r, expected, sign=None):
        """Assert a result matches the expected value and optional sign."""
        if expected in ("Infinity", "-Infinity"):
            self.assertEqual((r.kind, r.decimal), ("inf", expected))
        elif expected == "NaN":
            self.assertIn(r.kind, ("qnan", "snan"))
        else:
            self.assertEqual(self.value(r), Decimal(expected))
            if sign is not None:
                self.assertEqual(r.sign, sign)


class SubtractBasics(Base):
    def test_simple(self):
        """Test subtraction of two positive integers."""
        self.check(sub("5", "3"), "2")

    def test_negative_result(self):
        """Test subtraction that produces a negative result."""
        self.check(sub("3", "5"), "-2")

    def test_both_negative(self):
        """Test subtraction of two negative values."""
        self.check(sub("-3", "-5"), "2")

    def test_subtract_negative(self):
        """Test subtracting a negative value."""
        self.check(sub("3", "-5"), "8")

    def test_decimals(self):
        """Test subtraction of decimal values."""
        self.check(sub("0.3", "0.1"), "0.2")

    def test_exact_big_gap(self):
        """Test subtraction across distant magnitudes."""
        self.check(sub("1000000", "0.1"), "999999.9")

    def test_decimal_input_matches_hex_input(self):
        """Check that decimal and hexadecimal inputs produce the same results."""
        for a, b in [("5", "3"), ("1234567", "0.5"), ("-0.001", "99")]:
            for m in MODES:
                self.assertEqual(
                    subtract(a, b, "decimal", m).hex,
                    sub(a, b, m).hex, (a, b, m))


class SubtractRounding(Base):
    def test_tie_goes_to_even_down(self):
        """Test ties-to-even selecting the lower even value."""
        self.check(sub("1234567", "0.5", EVEN), "1234566")

    def test_tie_goes_to_even_up(self):
        """Test ties-to-even selecting the upper even value."""
        self.check(sub("1234568", "0.5", EVEN), "1234568")

    def test_tie_chop(self):
        """Test chopped subtraction of an exact tie."""
        self.check(sub("1234567", "0.5", CHOP), "1234566")

    def test_tie_round_up(self):
        """Test round-up subtraction of an exact tie."""
        self.check(sub("1234567", "0.5", UP), "1234567")

    def test_tie_round_down(self):
        """Test round-down subtraction of an exact tie."""
        self.check(sub("1234567", "0.5", DOWN), "1234566")

    def test_negative_tie_directions(self):
        """Test tie rounding directions for negative results."""
        self.check(sub("-1234567", "0.5", CHOP), "-1234567")
        self.check(sub("-1234567", "0.5", UP), "-1234567")
        self.check(sub("-1234567", "0.5", DOWN), "-1234568")
        self.check(sub("-1234567", "0.5", EVEN), "-1234568")

    def test_just_above_and_below_half(self):
        """Test values immediately above and below a rounding midpoint."""
        self.check(sub("1234567", "0.51", EVEN), "1234566")
        self.check(sub("1234567", "0.49", EVEN), "1234567")

    def test_sticky_digit_matters(self):
        """Test that discarded sticky digits affect rounding."""
        self.check(sub("1", "1E-8", EVEN), "1")
        self.check(sub("1", "1E-8", CHOP), "0.9999999")
        self.check(sub("1", "1E-8", DOWN), "0.9999999")
        self.check(sub("1", "1E-8", UP), "1")

    def test_carry_out_of_top_digit(self):
        """Test carry beyond the leading coefficient digit."""
        r = sub("9999999", "-0.6", EVEN)
        self.check(r, "10000000")

    def test_far_apart_exponents(self):
        """Test subtraction of values with distant exponents."""
        self.check(sub("1", "1E-90", CHOP), "0.9999999")
        self.check(sub("1", "1E-90", UP), "1")
        self.check(sub("1E+90", "1E-90", DOWN), "9.999999E+89")


class SubtractZeroSigns(Base):
    def test_x_minus_x_is_plus_zero(self):
        """Test that exact subtraction produces positive zero in these modes."""
        for m in (CHOP, UP, EVEN):
            self.check(sub("5", "5", m), "0", sign=0)

    def test_x_minus_x_is_minus_zero_when_rounding_down(self):
        """Test that round-down produces negative zero for exact subtraction."""
        self.check(sub("5", "5", DOWN), "0", sign=1)

    def test_zero_cases(self):
        """Test signed-zero combinations."""
        self.check(sub("0", "0"), "0", sign=0)
        self.check(sub("-0", "0"), "0", sign=1)
        self.check(sub("0", "-0"), "0", sign=0)
        self.check(sub("-0", "-0"), "0", sign=0)
        self.check(sub("-0", "-0", DOWN), "0", sign=1)

    def test_zero_minus_x(self):
        """Test subtraction with zero as the first operand."""
        self.check(sub("0", "7"), "-7")
        self.check(sub("0", "-7"), "7")


class SubtractSpecials(Base):
    def test_inf_minus_finite(self):
        """Test infinity minus a finite value."""
        self.check(sub("Inf", "1"), "Infinity")

    def test_finite_minus_inf(self):
        """Test a finite value minus infinity."""
        self.check(sub("1", "Inf"), "-Infinity")

    def test_finite_minus_neginf(self):
        """Test a finite value minus negative infinity."""
        self.check(sub("1", "-Inf"), "Infinity")

    def test_inf_minus_neginf(self):
        """Test infinity minus negative infinity."""
        self.check(sub("Inf", "-Inf"), "Infinity")

    def test_neginf_minus_inf(self):
        """Test negative infinity minus infinity."""
        self.check(sub("-Inf", "Inf"), "-Infinity")

    def test_inf_minus_inf(self):
        """Test infinity minus infinity."""
        self.check(sub("Inf", "Inf"), "NaN")

    def test_neginf_minus_neginf(self):
        """Test negative infinity minus itself."""
        self.check(sub("-Inf", "-Inf"), "NaN")

    def test_nan_first(self):
        """Test a NaN as the first operand."""
        self.check(sub("NaN", "1"), "NaN")

    def test_nan_second(self):
        """Test a NaN as the second operand."""
        self.check(sub("1", "NaN"), "NaN")

    def test_nan_and_inf(self):
        """Test subtraction of NaN and infinity."""
        self.check(sub("NaN", "Inf"), "NaN")

    def test_overflow(self):
        """Test subtraction overflow under different rounding modes."""
        a, b = "9999999E+90", "-9999999E+90"
        self.check(sub(a, b, EVEN), "Infinity")
        self.check(sub(a, b, UP), "Infinity")
        self.check(sub(a, b, DOWN), "9999999E+90")
        self.check(sub(a, b, CHOP), "9999999E+90")
        self.check(sub(b, a, DOWN), "-Infinity")
        self.check(sub(b, a, UP), "-9999999E+90")

    def test_underflow_to_zero_or_min(self):
        """Test subtraction at the smallest representable exponent."""
        self.check(sub("1E-101", "0"), "1E-101")
        self.check(sub("0", "1E-101", EVEN), "-1E-101")


class DivideBasics(Base):
    def test_exact(self):
        """Test exact integer division."""
        self.check(div("6", "3"), "2")

    def test_exact_decimal(self):
        """Test exact division producing a decimal fraction."""
        self.check(div("1", "8"), "0.125")

    def test_signs(self):
        """Test division signs for positive and negative operands."""
        self.check(div("-6", "3"), "-2")
        self.check(div("6", "-3"), "-2")
        self.check(div("-6", "-3"), "2")
    def test_decimal_input_matches_hex_input(self):
        """Check that decimal and hexadecimal inputs produce the same results."""
        for a, b in [("1", "3"), ("22", "7"), ("-5", "0.3")]:
            for m in MODES:
                self.assertEqual(divide(a, b, "decimal", m).hex, div(a, b, m).hex, (a, b, m))


class DivideRounding(Base):
    def test_one_third(self):
        """Test division by three under every rounding mode."""
        for m, want in [(CHOP, "0.3333333"), (UP, "0.3333334"),
                        (DOWN, "0.3333333"), (EVEN, "0.3333333")]:
            self.check(div("1", "3", m), want)

    def test_two_thirds(self):
        """Test division of two by three under every rounding mode."""
        for m, want in [(CHOP, "0.6666666"), (UP, "0.6666667"),
                        (DOWN, "0.6666666"), (EVEN, "0.6666667")]:
            self.check(div("2", "3", m), want)

    def test_negative_one_third(self):
        """Test negative division by three under every rounding mode."""
        for m, want in [(CHOP, "-0.3333333"), (UP, "-0.3333333"),
                        (DOWN, "-0.3333334"), (EVEN, "-0.3333333")]:
            self.check(div("-1", "3", m), want)

    def test_exact_tie_in_division(self):
        """Test exact division results that end with a tie."""
        self.check(div("1234567", "2"), "617283.5")
        self.check(div("3", "16"), "0.1875")

    def test_sticky_breaks_a_false_tie(self):
        """Test that a remainder prevents a false ties-to-even result."""
        self.check(div("1", "7", EVEN), "0.1428571")
        self.check(div("1", "7", UP), "0.1428572")
        self.check(div("1", "6", EVEN), "0.1666667")


class DivideSpecials(Base):
    def test_div_by_zero(self):
        """Test division by positive and negative zero."""
        self.check(div("1", "0"), "Infinity")
        self.check(div("-1", "0"), "-Infinity")
        self.check(div("1", "-0"), "-Infinity")
        self.check(div("-1", "-0"), "Infinity")

    def test_zero_over_zero(self):
        """Test zero divided by zero."""
        self.check(div("0", "0"), "NaN")

    def test_inf_over_inf(self):
        """Test infinity divided by infinity."""
        self.check(div("Inf", "Inf"), "NaN")

    def test_inf_over_neginf(self):
        """Test infinity divided by negative infinity."""
        self.check(div("Inf", "-Inf"), "NaN")

    def test_inf_over_finite(self):
        """Test infinity divided by finite values."""
        self.check(div("Inf", "2"), "Infinity")
        self.check(div("Inf", "-2"), "-Infinity")
        self.check(div("-Inf", "-2"), "Infinity")
    def test_inf_over_zero(self):
        """Test infinity divided by zero."""
        self.check(div("Inf", "0"), "Infinity")

    def test_finite_over_inf(self):
        """Test finite values divided by infinity."""
        self.check(div("5", "Inf"), "0", sign=0)
        self.check(div("-5", "Inf"), "0", sign=1)
        self.check(div("5", "-Inf"), "0", sign=1)
    def test_zero_over_inf(self):
        """Test positive zero divided by infinity."""
        self.check(div("0", "Inf"), "0", sign=0)

    def test_zero_over_finite(self):
        """Test positive and negative zero divided by finite values."""
        self.check(div("0", "5"), "0", sign=0)
        self.check(div("-0", "5"), "0", sign=1)
        self.check(div("0", "-5"), "0", sign=1)
    def test_nan_operands(self):
        """Test division when a NaN operand is present."""
        self.check(div("NaN", "1"), "NaN")
        self.check(div("1", "NaN"), "NaN")
        self.check(div("NaN", "0"), "NaN")

    def test_overflow(self):
        """Test division overflow under different rounding modes."""
        a, b = "9999999E+90", "0.1"
        self.check(div(a, b, EVEN), "Infinity")
        self.check(div(a, b, UP), "Infinity")
        self.check(div(a, b, CHOP), "9999999E+90")
        self.check(div(a, b, DOWN), "9999999E+90")
        self.check(div("-" + a, b, DOWN), "-Infinity")
        self.check(div("-" + a, b, UP), "-9999999E+90")

    def test_underflow(self):
        """Test division results below the smallest representable value."""
        self.check(div("1E-101", "10", CHOP), "0")
        self.check(div("1E-101", "10", EVEN), "0")
        self.check(div("1E-101", "10", UP), "1E-101")
        self.check(div("-1E-101", "10", DOWN), "-1E-101")
        self.check(div("1E-101", "2", EVEN), "0")
        self.check(div("3E-101", "2", EVEN), "2E-101")


class OutputFormat(Base):
    BIN = re.compile(r"^[01] [01]{5} [01]{6} [01]{10} [01]{10}$")

    def test_binary_spacing_and_hex(self):
        """Check binary field spacing and eight-digit hexadecimal output."""
        for r in (sub("5", "3"), div("1", "3"), sub("Inf", "1"), div("1", "0"), div("0", "0")):
            self.assertRegex(r.binary, self.BIN)
            self.assertRegex(r.hex, r"^[0-9A-F]{8}$")

    def test_steps_present_and_end_with_final_result(self):
        """Check that calculation steps include intermediate and final values."""
        for r in (sub("1234567", "0.5"), div("1", "3"), sub("Inf", "Inf"), div("1", "0")):
            self.assertGreater(len(r.steps), 2)
            self.assertTrue(r.steps[-1].startswith("Decimal:"))
            self.assertTrue(any(s.startswith("Hex:") for s in r.steps))

    def test_rounding_step_reported_when_rounding(self):
        """Check that rounding calculations report GRS digits."""
        steps = " ".join(sub("1234567", "0.5").steps)
        self.assertIn("GRS", steps)

    def test_bad_decimal_input(self):
        """Check rejection of invalid decimal input strings."""
        for bad in ("abc", "", "1,5"):
            with self.assertRaises(ValueError):
                subtract(bad, "1", "decimal", EVEN)
            with self.assertRaises(ValueError):
                divide("1", bad, "decimal", EVEN)

    def test_bad_hex_input(self):
        """Check rejection of invalid hexadecimal input."""
        with self.assertRaises(ValueError):
            subtract("ZZZZ", "22500001", "hex", EVEN)


def rand_operand(rng, near=None):
    """Generate a random finite or special decimal32 operand."""
    r = rng.random()
    if r < 0.04:
        return ("inf", rng.choice([0, 1]))
    if r < 0.06:
        return ("nan",)
    s = rng.choice([0, 1])
    if r < 0.12:
        return ("fin", s, 0, rng.randint(-101, 90))
    c = rng.choice([rng.randint(1, 9_999_999), rng.randint(1, 99),
                    10 ** rng.randint(0, 6), 9_999_999 - rng.randint(0, 3),
                    5 * 10 ** rng.randint(0, 6), 1_000_000 + rng.randint(0, 3)])
    if near is not None and near[0] == "fin" and rng.random() < 0.5:
        e = max(-101, min(90, near[3] + rng.randint(-8, 8)))
    else:
        e = rng.choice([rng.randint(-8, 8), rng.randint(-101, 90),
                        rng.randint(-101, -90), rng.randint(80, 90)])
    return ("fin", s, c, e)


class Differential(Base):
    N = 1500

    def run_op(self, name, fn):
        """Compare one arithmetic operation with the reference oracle."""
        rng = random.Random(2026)
        for _ in range(self.N):
            a = rand_operand(rng)
            b = rand_operand(rng, near=a)
            for mode in MODES:
                with self.subTest(op=name, a=a, b=b, mode=mode):
                    got = fn(operand_hex(a), operand_hex(b), "hex", mode)
                    kind, sign, val = oracle(name, a, b, mode)
                    if kind == "nan":
                        self.assertIn(got.kind, ("qnan", "snan"))
                    elif kind == "inf":
                        self.assertEqual((got.kind, got.sign), ("inf", sign))
                    else:
                        self.assertIn(got.kind, ("finite", "zero"))
                        self.assertEqual(got.sign, sign)
                        self.assertEqual(Decimal(got.decimal), val)

    def test_subtraction(self):
        """Test subtraction against the independent oracle."""
        self.run_op("sub", subtract)

    def test_division(self):
        """Test division against the independent oracle."""
        self.run_op("div", divide)


if __name__ == "__main__":
    unittest.main()