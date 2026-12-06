"""Decoder tests for decimal32 values and formats."""
import random
import re
import unittest
from decimal import Decimal

from decimal32.decoder import (_plain, _scientific, decode_decimal32,
                               dpd_decode, to_operand)
from decimal32.encoder import convert_decimal_to_single_precision as encode
from decimal32.models import Decimal32
from ref_decimal32 import (dpd_encode, encode_word, special_word, word_hex)


class KnownVectors(unittest.TestCase):
    def check(self, word, decimal, kind="finite"):
        """Decode a word and assert its decimal value and kind."""
        r = decode_decimal32(word)
        self.assertEqual((r.decimal, r.kind), (decimal, kind))

    def test_one(self):
        """Test decoding positive one."""
        self.check("22500001", "1")

    def test_minus_one(self):
        """Test decoding negative one."""
        self.check("A2500001", "-1")

    def test_zero(self):
        """Test decoding positive zero."""
        self.check("22500000", "0", "zero")

    def test_max(self):
        """Test decoding the largest finite coefficient and exponent."""
        r = decode_decimal32("77F3FCFF")
        self.assertEqual((r.coefficient, r.exponent), (9999999, 90))
    def test_inf(self):
        """Test decoding positive infinity."""
        self.check("78000000", "Infinity", "inf")

    def test_neg_inf(self):
        """Test decoding negative infinity."""
        self.check("F8000000", "-Infinity", "inf")

    def test_qnan(self):
        """Test decoding a quiet NaN."""
        self.check("7C000000", "NaN", "qnan")

    def test_snan(self):
        """Test decoding a signaling NaN."""
        self.check("7E000000", "sNaN", "snan")


class InputFormats(unittest.TestCase):
    def test_binary_spaced(self):
        """Test decoding a spaced 32-bit binary string."""
        b = "0 01000 100101 0000000000 0000000001"
        self.assertEqual(decode_decimal32(b).decimal, "1")

    def test_hex_prefix(self):
        """Test decoding a hexadecimal word with a prefix."""
        self.assertEqual(decode_decimal32("0x22500001").decimal, "1")

    def test_bad_input(self):
        """Test rejection of invalid and out-of-range input."""
        for bad in ["", "xyz", "1" * 20, "123456789"]:
            with self.assertRaises(ValueError):
                decode_decimal32(bad)

    def test_operand(self):
        """Test conversion of a hexadecimal word to an operand tuple."""
        self.assertEqual(to_operand("A2500001"), (1, 1, 0))


class DPD(unittest.TestCase):
    def test_all_1000_digit_triples_reachable(self):
        """Test that all 1000 decimal triples have unique DPD encodings."""
        self.assertEqual(len({dpd_decode(d) for d in range(1024)}), 1000)


class RoundTrip(unittest.TestCase):
    def test_against_encoder(self):
        """Test decoding words produced by the project encoder."""
        random.seed(1)
        for _ in range(5000):
            c = random.randint(1, 9999999)
            e = random.randint(-101, 90)
            s = random.choice([0, 1])
            v = Decimal((s, tuple(int(x) for x in str(c)), e))
            w = encode(v)
            r = decode_decimal32(w)
            self.assertEqual((r.sign, r.coefficient, r.exponent), (s, c, e))
            self.assertEqual(r.hex, w.hexadecimal)

    def test_leading_digit_8_9(self):
        """Test decoding coefficients with leading digits eight and nine."""
        for c in (8000000, 9999999, 8888888, 9000001):
            r = decode_decimal32(encode(Decimal(c)))
            self.assertEqual(r.coefficient, c)


class DPDReference(unittest.TestCase):
    def test_known_declets(self):
        """Test known DPD encodings against the independent encoder."""
        for digits, declet in [("000", 0x000), ("001", 0x001), ("009", 0x009),
                               ("010", 0x010), ("080", 0x00A), ("100", 0x080),
                               ("999", 0x0FF)]:
            self.assertEqual(dpd_decode(declet), digits, digits)
            self.assertEqual(dpd_encode(*map(int, digits)), declet, digits)

    def test_every_triple_round_trips(self):
        """Test DPD encoding and decoding for every three-digit triple."""
        for n in range(1000):
            d = f"{n:03d}"
            self.assertEqual(dpd_decode(dpd_encode(*map(int, d))), d)

    def test_non_canonical_declets(self):
        """Test decoding behavior for non-canonical DPD declets."""
        noncanon = [d for d in range(1024)
                    if dpd_encode(*map(int, dpd_decode(d))) != d]
        self.assertEqual(len(noncanon), 24)
        for d in noncanon:
            twin = d & ~0b1100000000
            self.assertEqual(dpd_decode(d), dpd_decode(twin), format(d, "010b"))

    def test_decoder_digits_always_valid(self):
        """Check that every DPD declet decodes to three decimal digits."""
        for d in range(1024):
            out = dpd_decode(d)
            self.assertRegex(out, r"^\d{3}$")


class IndependentRoundTrip(unittest.TestCase):
    def test_random_words(self):
        """Test random words encoded independently of the project encoder."""
        rng = random.Random(7)
        for _ in range(20000):
            s, c, e = rng.randint(0, 1), rng.randint(0, 9_999_999), rng.randint(-101, 90)
            w = word_hex(encode_word(s, c, e))
            r = decode_decimal32(w)
            self.assertEqual((r.sign, r.coefficient, r.exponent), (s, c, e), w)
            self.assertEqual(r.hex, w)
            self.assertEqual(r.kind, "zero" if c == 0 else "finite")

    def test_every_exponent_with_extreme_coefficients(self):
        """Test every exponent with selected minimum and maximum coefficients."""
        for e in range(-101, 91):
            for c in (0, 1, 7999999, 8000000, 9999999):
                r = decode_decimal32(word_hex(encode_word(0, c, e)))
                self.assertEqual((r.coefficient, r.exponent), (c, e))

    def test_value_matches_python_decimal(self):
        """Check decoded plain and scientific values against Python Decimal."""
        rng = random.Random(11)
        for _ in range(3000):
            s, c, e = rng.randint(0, 1), rng.randint(0, 9_999_999), rng.randint(-101, 90)
            r = decode_decimal32(word_hex(encode_word(s, c, e)))
            want = Decimal((s, tuple(int(x) for x in str(c)), e))
            self.assertEqual(Decimal(r.decimal), want)
            self.assertEqual(Decimal(r.scientific), want)


class Edges(unittest.TestCase):
    def test_negative_zero(self):
        """Test decoding negative zero."""
        r = decode_decimal32(word_hex(encode_word(1, 0, 0)))
        self.assertEqual((r.kind, r.decimal, r.sign), ("zero", "-0", 1))

    def test_zero_with_exponent(self):
        """Test a zero word with a large exponent."""
        r = decode_decimal32(word_hex(encode_word(0, 0, 90)))
        self.assertEqual(r.kind, "zero")
        self.assertEqual(Decimal(r.decimal), 0)

    def test_smallest_positive(self):
        """Test the smallest positive decimal32 value."""
        r = decode_decimal32("00000001")
        self.assertEqual((r.coefficient, r.exponent), (1, -101))
        self.assertEqual(Decimal(r.decimal), Decimal("1E-101"))

    def test_largest_negative(self):
        """Test the largest negative coefficient and exponent."""
        r = decode_decimal32("F7F3FCFF")
        self.assertEqual((r.sign, r.coefficient, r.exponent), (1, 9999999, 90))

    def test_infinity_ignores_trailing_bits(self):
        """Test that trailing payload bits do not affect infinity."""
        self.assertEqual(decode_decimal32("78000001").kind, "inf")
        self.assertEqual(decode_decimal32("7BFFFFFF").kind, "inf")

    def test_signed_specials(self):
        """Test sign handling for quiet and signaling NaNs."""
        self.assertEqual(decode_decimal32(word_hex(special_word("qnan", 1))).decimal, "NaN")
        r = decode_decimal32(word_hex(special_word("snan", 1)))
        self.assertEqual((r.kind, r.decimal, r.sign), ("snan", "sNaN", 1))

    def test_nan_payload(self):
        """Test decoding and reconstructing a NaN payload."""
        payload = (dpd_encode(1, 2, 3) << 10) | dpd_encode(4, 5, 6)
        for kind in ("qnan", "snan"):
            r = decode_decimal32(word_hex(special_word(kind, 0, payload)))
            self.assertEqual((r.kind, r.digits), (kind, "123456"))

    def test_nan_payload_zero(self):
        """Test decoding a NaN with an empty payload."""
        self.assertEqual(decode_decimal32("7C000000").digits, "000000")


class MoreInputFormats(unittest.TestCase):
    def dec(self, v):
        """Decode an input value and return its normalized hexadecimal word."""
        return decode_decimal32(v).hex

    def test_same_word_every_format(self):
        """Test equivalent hexadecimal, spaced, binary, and integer inputs."""
        want = "22500001"
        for v in ["22500001", "0x22500001", "0X22500001", "2250 0001", "2250_0001",
                  " 22500001 ", 0x22500001,
                  "00100010010100000000000000000001",
                  "0 01000 100101 0000000000 0000000001"]:
            self.assertEqual(self.dec(v), want, v)

    def test_lowercase_hex(self):
        """Test lowercase hexadecimal input with and without a prefix."""
        self.assertEqual(self.dec("a2500001"), "A2500001")
        self.assertEqual(self.dec("0xa2500001"), "A2500001")

    def test_short_hex_is_zero_padded(self):
        """Test that short hexadecimal input is padded to 32 bits."""
        self.assertEqual(self.dec("1"), "00000001")
        self.assertEqual(self.dec("0x1"), "00000001")

    def test_decimal32_object_input(self):
        """Test decoding a Decimal32 object."""
        w = encode(Decimal("1"))
        self.assertIsInstance(w, Decimal32)
        self.assertEqual(decode_decimal32(w).hex, "22500001")

    def test_int_bounds(self):
        """Test integer zero, maximum, and out-of-range values."""
        self.assertEqual(self.dec(0), "00000000")
        self.assertEqual(self.dec(0xFFFFFFFF), "FFFFFFFF")
        for bad in (-1, 2 ** 32):
            with self.assertRaises(ValueError):
                decode_decimal32(bad)

    def test_more_bad_input(self):
        """Test additional malformed and ambiguous input strings."""
        for bad in ["0x", "0xG1", "0x123456789", "1" * 31, "1" * 33,
                    "0 01000 100101 0000000000", "12345678Z", "2250-0001"]:
            with self.assertRaises(ValueError, msg=repr(bad)):
                decode_decimal32(bad)

    def test_eight_binary_looking_chars_are_read_as_hex(self):
        """Test that an eight-character binary-looking string is read as hex."""
        self.assertEqual(self.dec("10101010"), "10101010")


class Formatting(unittest.TestCase):
    def test_plain(self):
        """Test plain formatting across signs and exponents."""
        self.assertEqual(_plain(0, 123, -2), "1.23")
        self.assertEqual(_plain(1, 123, -2), "-1.23")
        self.assertEqual(_plain(0, 123, 2), "12300")
        self.assertEqual(_plain(0, 5, -3), "0.005")
        self.assertEqual(_plain(0, 5, 0), "5")
        self.assertEqual(_plain(0, 1234567, -7), "0.1234567")
        self.assertEqual(_plain(0, 0, -2), "0.00")

    def test_plain_zero_with_positive_exponent(self):
        """Test plain formatting of positive-exponent zeros."""
        self.assertEqual(_plain(0, 0, 2), "0")
        self.assertEqual(_plain(1, 0, 90), "-0")

    def test_scientific(self):
        """Test scientific formatting across signs and exponent ranges."""
        self.assertEqual(_scientific(0, 1, 0), "1E+0")
        self.assertEqual(_scientific(0, 123, -2), "1.23E+0")
        self.assertEqual(_scientific(1, 5, -3), "-5E-3")
        self.assertEqual(_scientific(0, 9999999, 90), "9.999999E+96")
        self.assertEqual(_scientific(0, 1, -101), "1E-101")
        self.assertEqual(_scientific(0, 1234567, -101), "1.234567E-95")

    def test_grouped_binary(self):
        """Test grouped binary formatting and exact bit fields."""
        r = decode_decimal32("A2500001")
        self.assertRegex(r.binary, r"^[01] [01]{5} [01]{6} [01]{10} [01]{10}$")
        self.assertEqual(r.binary, "1 01000 100101 0000000000 0000000001")


class Steps(unittest.TestCase):
    def joined(self, v):
        """Join the decoder steps for a word into a string."""
        return "\n".join(decode_decimal32(v).steps)

    def test_finite_steps(self):
        """Test that finite decoding reports each major step."""
        s = self.joined("22500001")
        for needle in ("Input bits", "Hex", "Sign", "Combination", "Exp. cont.",
                       "Biased exponent", "Real exponent   = 101 - 101 = 0",
                       "Declet 1", "Declet 2", "Coefficient", "Value ="):
            self.assertIn(needle, s)

    def test_leading_digit_8_or_9_branch(self):
        """Test decoder steps for leading digits eight and nine."""
        self.assertIn("G0G1 = 11", self.joined(word_hex(encode_word(0, 9000000, 0))))
        self.assertIn("G0G1 = 01", self.joined("22500001"))

    def test_special_steps(self):
        """Test special-value decoding steps."""
        self.assertIn("Infinity", self.joined("78000000"))
        self.assertIn("quiet", self.joined("7C000000"))
        self.assertIn("signaling", self.joined("7E000000"))

    def test_steps_end_with_value_for_finite(self):
        """Test that finite decoding ends with the decimal value."""
        self.assertTrue(decode_decimal32("22500001").steps[-1].startswith("Value ="))


class ToOperand(unittest.TestCase):
    def test_values(self):
        """Test conversion of finite words to operand tuples."""
        self.assertEqual(to_operand("22500001"), (0, 1, 0))
        self.assertEqual(to_operand("A2500001"), (1, 1, 0))
        self.assertEqual(to_operand("77F3FCFF"), (0, 9999999, 90))
        self.assertEqual(to_operand(word_hex(encode_word(1, 0, -5))), (1, 0, -5))

    def test_specials_raise(self):
        """Test that special values cannot be converted to operands."""
        for w in ("78000000", "F8000000", "7C000000", "7E000000"):
            with self.assertRaises(ValueError, msg=w):
                to_operand(w)


if __name__ == "__main__":
    unittest.main()