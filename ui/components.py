"""UI components for the Decimal32 floating-point machine (Streamlit).

The UI contains no number-crunching of its own.  It calls the project's modules:

    encoder.py      convert_decimal_to_single_precision()
    decoder.py      decode_decimal32()
    rounding.py     round_number()
    arithmetic.py   round_result(), encode_result()
    subtraction.py  subtract(a, b, input_type, mode)
    division.py     divide(a, b, input_type, mode)
"""
from __future__ import annotations

import importlib
import sys
from dataclasses import replace
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import List, Optional

import streamlit as st

# ════════════════════════════════════════════════════════════════════════════
# Loader - find the project folder and import its modules
# ════════════════════════════════════════════════════════════════════════════
_UI_DIR = Path(__file__).resolve().parent


def _find_core_dir() -> Path:
    """Folder holding encoder.py / decoder.py (the parent of `ui`, or a sibling)."""
    base = _UI_DIR.parent
    candidates = [base] + sorted(p for p in base.iterdir() if p.is_dir() and p != _UI_DIR)
    for folder in candidates:
        if (folder / "encoder.py").exists() and (folder / "decoder.py").exists():
            return folder
    raise ImportError("Could not find encoder.py / decoder.py. "
                      "Put the 'ui' folder inside your project folder.")


class _Core:
    loaded = False
    error: Optional[str] = None


def _load_core() -> None:
    if _Core.loaded:
        return
    try:
        core_dir = _find_core_dir()
        # the project modules use relative imports (`from .models import ...`),
        # so the project folder must be importable as a package
        if str(core_dir.parent) not in sys.path:
            sys.path.append(str(core_dir.parent))
        pkg = core_dir.name
        for name in ("constants", "models", "encoder", "decoder", "rounding",
                     "arithmetic", "subtraction", "division"):
            setattr(_Core, name, importlib.import_module(f"{pkg}.{name}"))
        _Core.loaded = True
    except Exception as exc:  # reported by main()
        _Core.error = f"{type(exc).__name__}: {exc}"


# keys are the ones used by arithmetic.py / round_number()
MODES = {
    "Round to nearest, ties to even": "ties_to_even",
    "Chopping (toward zero)": "chopping",
    "Round up (toward +∞)": "round_up",
    "Round down (toward −∞)": "round_down",
}


# ════════════════════════════════════════════════════════════════════════════
# Integration helpers (thin wrappers around the project's functions)
# ════════════════════════════════════════════════════════════════════════════
def convert_decimal(text: str, mode: str):
    """Decimal text -> (Decimal32Result, steps).  Rounds with `mode` if needed."""
    t = (text or "").strip()
    if not t:
        raise ValueError("Please enter a number.")
    try:
        d = Decimal(t)
    except InvalidOperation:
        raise ValueError(f"'{t}' is not a valid decimal number.") from None

    steps: List[str] = [f"Input: {t}"]
    if d.is_nan():
        steps.append("Signaling NaN." if d.is_snan() else "Quiet NaN.")
        if d.as_tuple().digits:
            steps.append("NaN payload is not preserved by the encoder (payload = 0).")
    elif d.is_infinite():
        steps.append("Infinity -> combination field 11110.")
    else:
        tup = d.as_tuple()
        coefficient = int("".join(map(str, tup.digits)) or "0")
        # arithmetic.round_result rounds to 7 digits / clamps the exponent
        d = _Core.arithmetic.round_result(tup.sign, coefficient, tup.exponent, mode, steps)

    word = _Core.encoder.convert_decimal_to_single_precision(d)
    if d.is_snan():  # the encoder writes every NaN as quiet; set the signaling bit
        expc = "1" + word.exponent_continuation[1:]
        binary = word.sign + word.combination + expc + word.coefficient_continuation
        word = replace(word, binary=binary, exponent_continuation=expc,
                       hexadecimal=format(int(binary, 2), "08X"))
    result = _Core.decoder.decode_decimal32(word.binary)
    return result, steps


def run_arithmetic(op: str, a: str, b: str, input_type: str, mode: str):
    """Call subtract()/divide() from subtraction.py / division.py."""
    fn = _Core.subtraction.subtract if op == "subtract" else _Core.division.divide
    return fn(a, b, input_type, mode)


# ════════════════════════════════════════════════════════════════════════════
# UI
# ════════════════════════════════════════════════════════════════════════════
_CSS = """
<style>
.block-container {padding-top: 2rem; max-width: 1100px;}
h1, h2, h3 {letter-spacing: -0.01em;}
div[data-testid="stCodeBlock"] pre {font-size: 0.95rem;}
.d32-hint {opacity: .7; font-size: .85rem;}
</style>
"""


def _field_table(res) -> None:
    bits = res.binary.replace(" ", "")
    sign, comb, expc, coef = bits[0], bits[1:6], bits[6:12], bits[12:]
    if res.kind == "inf":
        m = ("11110 = Infinity", "ignored", "ignored")
    elif res.kind in ("qnan", "snan"):
        m = ("11111 = NaN",
             "first bit 1 -> signaling" if res.kind == "snan" else "first bit 0 -> quiet",
             "NaN payload")
    else:
        m = ("2 exponent MSBs + leading digit",
             "low 6 bits of the biased exponent",
             "digits 2-7 as two DPD declets")
    st.table([
        {"Field": "Sign (1)", "Bits": sign, "Meaning": "1 = negative" if sign == "1" else "0 = positive"},
        {"Field": "Combination (5)", "Bits": comb, "Meaning": m[0]},
        {"Field": "Exponent continuation (6)", "Bits": expc, "Meaning": m[1]},
        {"Field": "Coefficient continuation (20)", "Bits": f"{coef[:10]} {coef[10:]}", "Meaning": m[2]},
    ])


def _show_encoding(res) -> None:
    """Decimal / binary / hex view of a Decimal32Result."""
    bits = res.binary.replace(" ", "")
    st.caption("Decimal")
    st.code(res.decimal, language=None)
    if res.scientific != res.decimal:
        st.caption("Scientific")
        st.code(res.scientific, language=None)
    st.caption("Binary   (sign | combination | exponent continuation | coefficient continuation)")
    st.code(res.binary, language=None)
    st.caption("Binary   (32 bits in groups of 4)")
    st.code(" ".join(bits[i:i + 4] for i in range(0, 32, 4)), language=None)
    st.caption("Hexadecimal")
    st.code(f"0x{res.hex}", language=None)
    with st.expander("Field breakdown"):
        _field_table(res)


def _mode_select(key: str, label: str = "Rounding method") -> str:
    return MODES[st.selectbox(label, list(MODES), key=key)]


def _numbered(lines: List[str]) -> str:
    return "\n".join(f"{i:>2}. {line}" for i, line in enumerate(lines, start=1))


# ---- page 1 ----------------------------------------------------------------
def page_conversion() -> None:
    st.header("1 · Decimal → Decimal32")
    st.write("Convert a decimal number to its IEEE 754 decimal single-precision (decimal32) encoding.")
    text = st.text_input("Decimal number", value="-123.456", key="conv_text",
                         help="Also accepts: Infinity, -Infinity, NaN, sNaN, 1.5E+10, 0E-101")
    st.markdown('<div class="d32-hint">Try: 0.1 · 1234567.8 · 9.999999E96 · 1E-101 · -0 · Infinity · NaN · sNaN</div>',
                unsafe_allow_html=True)
    mode = _mode_select("conv_mode", "Rounding method (used only if the number needs more than 7 digits)")
    try:
        res, steps = convert_decimal(text, mode)
    except (ValueError, ArithmeticError) as exc:
        st.error(str(exc))
        return
    st.subheader("Result")
    _show_encoding(res)
    with st.expander("Notes (rounding / special cases)", expanded=True):
        st.code(_numbered(steps), language=None)
    with st.expander("Decoding the result back (verification)"):
        st.code("\n".join(res.steps), language=None)


# ---- page 2 ----------------------------------------------------------------
_ROUND_NAMES = {
    "chopping": "Chopping (toward zero)",
    "round_up": "Round-up (toward +∞)",
    "round_down": "Round-down (toward −∞)",
    "ties_to_even": "Round to nearest, ties-to-even",
}


def page_rounding() -> None:
    st.header("2 · Rounding methods")
    st.write("Round a decimal or binary number to a chosen number of digits using all four methods.")
    c1, c2, c3 = st.columns([3, 2, 2])
    text = c1.text_input("Number", value="12.3456789", key="rnd_text")
    base_label = c2.radio("Format", ["Decimal", "Binary"], horizontal=True, key="rnd_base")
    n = int(c3.number_input("Target number of digits", min_value=1, value=5, step=1, key="rnd_n"))
    base = 10 if base_label == "Decimal" else 2
    try:
        results = _Core.rounding.round_number(text, n, base)
    except ValueError as exc:
        st.error(f"Error: {exc}")
        return
    st.subheader("Results")
    for col, (key, value) in zip(st.columns(4), results.items()):
        col.caption(_ROUND_NAMES.get(key, key))
        col.code(value, language=None)
    st.caption(f"Input: {text.strip()}  ({base_label.lower()}) rounded to {n} digit(s).")


# ---- page 3 ----------------------------------------------------------------
_OPS = {"Subtraction  (A − B)": "subtract", "Division  (A ÷ B)": "divide"}


def page_arithmetic() -> None:
    st.header("3 · Arithmetic (subtraction & division)")
    c1, c2 = st.columns(2)
    op = _OPS[c1.radio("Operation", list(_OPS), horizontal=True, key="ar_op")]
    fmt = c2.radio("Operand format", ["Decimal", "IEEE hexadecimal"], horizontal=True, key="ar_fmt")
    mode = _mode_select("ar_mode")
    input_type = "decimal" if fmt == "Decimal" else "hex"

    hex_mode = input_type == "hex"
    defaults = ("0x22500000", "0x22000003") if hex_mode else ("100", "3")
    hint = "8 hex digits (0x optional) or 32 binary digits" if hex_mode else "e.g. 12.5, -0, Infinity, NaN"
    ca, cb = st.columns(2)
    a = ca.text_input("Operand A", value=defaults[0], key=f"ar_a_{input_type}", help=hint)
    b = cb.text_input("Operand B", value=defaults[1], key=f"ar_b_{input_type}", help=hint)

    try:
        res = run_arithmetic(op, a, b, input_type, mode)
    except (ValueError, ArithmeticError) as exc:
        st.error(str(exc))
        return
    st.subheader("Final result")
    _show_encoding(res)
    st.subheader("Step-by-step solution")
    st.code(_numbered(res.steps), language=None)


# ---- app shell ---------------------------------------------------------------
def main() -> None:
    st.set_page_config(page_title="Decimal32 Machine", page_icon="🔢", layout="wide")
    st.markdown(_CSS, unsafe_allow_html=True)
    _load_core()
    st.title("Decimal32 Floating-Point Machine")
    st.caption("IEEE 754 decimal single-precision · 7 digits · exponent bias 101 · DPD coefficient")
    if not _Core.loaded:
        st.error("Could not load the project modules.")
        st.code(_Core.error or "unknown error")
        st.stop()
    tab1, tab2, tab3 = st.tabs(["1 · Conversion", "2 · Rounding", "3 · Arithmetic"])
    with tab1:
        page_conversion()
    with tab2:
        page_rounding()
    with tab3:
        page_arithmetic()
