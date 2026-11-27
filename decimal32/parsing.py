import re

"number parser for rounding"
def rounding_parse_number (text, base = 10):
    """
        - split num string into sign, digits, point
        - digits have no leading zeroes
        - point is how many of those digits are before the decimal point

    """
    d = "01" if base == 2 else "0-9"
    m = re.fullmatch(rf"([+-]?)(?=\.?[{d}])([{d}]*)\.?([{d}]*)", text.strip())
    if not m:
        raise ValueError("invalid number")
    sign, whole, fractional = m.groups()

    raw = whole + fractional
    digits = raw.lstrip("0")
    point = len(whole) - (len(raw) - len(digits))
    
    return sign == "-", digits, point
