from .parsing import rounding_parse_number


def round_number (text, n, base = 10):
    """
        Demonstrate rounding methods
        a. Input: A number in either decimal or binary format.
        b. Input: The target number of digits to be rounded.
        c. Output: The rounded results using all four methods: chopping, round-up, round-down, and round-to-nearest ties-to-even.

    """

    if n < 1:
        raise ValueError("ERROR: target number of digits to rounded must be at least 1")
    negative, digits, point = rounding_parse_number(text, base)
    sign = "-" if negative else ""

    names = ("chopping", "round_up", "round_down", "ties_to_even")
    if not digits:
        return {name: sign + "0" for name in names}

    kept = int(digits[:n].ljust(n, "0"), base)
    rest = digits[n:].rstrip("0")
    half = "1" if base == 2 else "5"

    add_one = {
        "chopping": False,
        "round_up": bool(rest) and not negative,
        "round_down": bool(rest) and negative,
        "ties_to_even": rest > half or (rest == half and kept % 2 == 1)
    }

    def build (value, p):
        s = format(value, "b" if base == 2 else "d")
        if len(s) > n:
            s, p = s[:n], p + 1
        if p <= 0:
            return sign + "0." + "0" * -p + s
        if p >= n:
            return sign + s + "0" * (p - n)
        return sign + s[:p] + "." + s[p:]

    return {name: build(kept + add_one[name], point) for name in names}

"FOR TESTING IN COMMAND PROMPT"
if __name__ == "__main__":
    while True:
        text = input("\nInput a number in decimal or binary: ").strip()
        """if text.lower() == "q":
            break
        """
        try:
            base = int(input("Base (10 or 2): "))
            if base not in (2, 10):
                raise ValueError("base must be 10 or 2")
            n = int(input("target number of digits to be rounded: "))
            for name, result in round_number(text, n, base).items():
                print(f"  {name:10} {result}")
        except ValueError as error:
            print("Error:", error)
