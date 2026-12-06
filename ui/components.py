"""UI components + integration layer for the Decimal32 floating-point machine.

Streamlit pages: Conversion, Rounding, Arithmetic
"""
from __future__ import annotations

import importlib
import sys
from dataclasses import dataclass, field, replace
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import List, Optional, Tuple

import streamlit as st


# ════════════════════════════════════════════════════════════════════════════
# 1. LOADER - locate and import the project's own modules
# ════════════════════════════════════════════════════════════════════════════
_UI_DIR = Path(__file__).resolve().parent


def _find_core_dir() -> Path:
    """Folder that holds encoder.py / decoder.py (ui's parent, or a sibling)."""
    base = _UI_DIR.parent
    candidates = [base] + sorted(
        p for p in base.iterdir() if p.is_dir() and p != _UI_DIR
    )
    for folder in candidates:
        if (folder / "encoder.py").exists() and (folder / "decoder.py").exists():
            return folder
    raise ImportError(
        "Could not find encoder.py / decoder.py next to the 'ui' folder. "
        "Put the 'ui' folder inside your project folder."
    )


class _Core:
    """Namespace holding the project's modules."""
    loaded = False
    error: Optional[str] = None


def _load_core() -> None:
    if _Core.loaded:
        return
    try:
        core_dir = _find_core_dir()
        # `rounding.py` does `from parsing import ...` (absolute) while
        # encoder/decoder use relative imports (`from .models import ...`),
        # so both the folder itself and its parent must be importable.
        for p in (core_dir, core_dir.parent):
            if str(p) not in sys.path:
                sys.path.append(str(p))
        pkg = core_dir.name
        _Core.constants = importlib.import_module(f"{pkg}.constants")
        _Core.models = importlib.import_module(f"{pkg}.models")
        _Core.encoder = importlib.import_module(f"{pkg}.encoder")
        _Core.decoder = importlib.import_module(f"{pkg}.decoder")
        _Core.rounding = importlib.import_module(f"{pkg}.rounding")
        _Core.pkg = pkg
        _Core.loaded = True
    except Exception as exc:  # shown nicely by main()
        _Core.error = f"{type(exc).__name__}: {exc}"


# Decimal32 parameters (values come from the project's constants.py)
def _prec() -> int:
    return _Core.constants.DECIMAL32_PRECISION          # 7


def _bias() -> int:
    return _Core.constants.EXPONENT_BIAS                # 101


EMIN_Q = -101      # smallest exponent of the coefficient (tiny / subnormal)
EMAX_Q = 90        # largest exponent of the coefficient (clamp)

MODES = {
    "Round to nearest, ties to even": "even",
    "Chopping (toward zero)": "chop",
    "Round up (toward +∞)": "up",
    "Round down (toward −∞)": "down",
}
MODE_LABEL = {v: k for k, v in MODES.items()}


# ════════════════════════════════════════════════════════════════════════════
# 2. CORE LOGIC
# ════════════════════════════════════════════════════════════════════════════
@dataclass
class Rounded:
    kind: str                  # "finite" | "zero" | "inf"
    sign: int
    coef: int = 0
    exp: int = 0
    inexact: bool = False
    overflow: bool = False
    underflow: bool = False
    clamped: bool = False
    notes: List[str] = field(default_factory=list)


def _short(s: str, limit: int = 40) -> str:
    return s if len(s) <= limit else s[:limit] + f"…({len(s)} digits)"


def round_to_decimal32(sign: int, n: int, e: int, mode: str,
                       sticky: bool = False) -> Rounded:
    """Round the exact value (-1)^sign * n * 10^e to a decimal32 value.

    `sticky` means "the true value is slightly larger in magnitude than n*10^e"
    (used by division, where we only keep a truncated quotient).
    """
    prec = _prec()
    max_coef = 10 ** prec - 1
    r = Rounded("finite", sign)

    # ---- zero -------------------------------------------------------------
    if n == 0:
        ef = min(max(e, EMIN_Q), EMAX_Q)
        r.kind, r.exp = "zero", ef
        if ef != e:
            r.clamped = True
            r.notes.append(f"Zero exponent {e} is outside [{EMIN_Q}, {EMAX_Q}] -> clamped to {ef}.")
        else:
            r.notes.append("Exact result is zero - nothing to round.")
        return r

    # ---- how many digits must go ------------------------------------------
    digits = len(str(n))
    ef = max(e + max(digits - prec, 0), EMIN_Q)
    drop = ef - e
    q = n

    if drop <= 0:
        r.notes.append(f"Exact result {n} x 10^{e} already fits in {prec} digits - no rounding needed.")
    else:
        if drop > digits:                       # far below the smallest subnormal
            q, rem, cmp = 0, n, -1
        else:
            div = 10 ** drop
            q, rem = divmod(n, div)
            twice = 2 * rem
            cmp = (twice > div) - (twice < div)
            if cmp == 0 and sticky:
                cmp = 1
        r.inexact = rem > 0 or sticky
        why = (f"{digits} digits > {prec}" if digits > prec
               else f"exponent would drop below {EMIN_Q}")
        discarded = _short(str(rem).zfill(drop))
        r.notes.append(
            f"Exact result {_short(str(n))} x 10^{e}  ({why}) -> discard {drop} digit(s)."
        )
        r.notes.append(
            f"Kept part = {q}, discarded part = {discarded}"
            + (" (+ more non-zero digits)" if sticky else "")
            + f"  ->  {'below' if cmp < 0 else 'exactly' if cmp == 0 else 'above'} one half."
        )
        if not r.inexact:
            r.notes.append("Discarded digits are all zero -> result is exact.")
            inc = False
        elif mode == "chop":
            inc = False
        elif mode == "up":
            inc = sign == 0
        elif mode == "down":
            inc = sign == 1
        else:
            inc = cmp > 0 or (cmp == 0 and q % 2 == 1)
        if r.inexact:
            r.notes.append(
                f"{MODE_LABEL[mode]}: "
                + ("increment the kept digits by 1." if inc else "keep the digits as they are.")
            )
        if r.inexact and inc:
            q += 1
            if q >= 10 ** prec:
                q //= 10
                ef += 1
                r.notes.append(f"Carry gave 10^{prec}; renormalised to {q} x 10^{ef}.")

    # ---- rounded to zero (underflow) ---------------------------------------
    if q == 0:
        r.kind, r.coef, r.exp = "zero", 0, ef
        r.underflow = True
        r.notes.append("Result rounded to zero (underflow).")
        return r

    if r.inexact and ef + len(str(q)) - 1 < -95:
        r.underflow = True
        r.notes.append("Result is subnormal and inexact (underflow).")

    # ---- exponent too large: clamp or overflow -----------------------------
    if ef > EMAX_Q:
        need = ef - EMAX_Q
        if need <= prec and q * 10 ** need <= max_coef:
            q, ef = q * 10 ** need, EMAX_Q
            r.clamped = True
            r.notes.append(f"Exponent too large -> clamped: pad coefficient with zeros ({q} x 10^{ef}).")
        else:
            r.overflow = r.inexact = True
            to_inf = (mode == "even"
                      or (mode == "up" and sign == 0)
                      or (mode == "down" and sign == 1))
            if to_inf:
                r.kind, r.coef, r.exp = "inf", 0, 0
                r.notes.append(f"OVERFLOW -> {'-' if sign else '+'}Infinity ({MODE_LABEL[mode]}).")
            else:
                r.coef, r.exp = max_coef, EMAX_Q
                r.notes.append(f"OVERFLOW -> largest finite number {max_coef} x 10^{EMAX_Q} ({MODE_LABEL[mode]}).")
            return r

    r.coef, r.exp = q, ef
    return r


def _to_python_decimal(r: Rounded) -> Decimal:
    if r.kind == "inf":
        return Decimal("-Infinity" if r.sign else "Infinity")
    return Decimal((r.sign, tuple(int(c) for c in str(r.coef)), r.exp))


def _encode_decimal(d: Decimal):
    """Project encoder + IEEE signalling-NaN bit (encoder always writes quiet NaN)."""
    word = _Core.encoder.convert_decimal_to_single_precision(d)
    if d.is_snan():
        expc = "1" + word.exponent_continuation[1:]
        binary = word.sign + word.combination + expc + word.coefficient_continuation
        word = replace(word, binary=binary, exponent_continuation=expc,
                       hexadecimal=format(int(binary, 2), "08X"))
    return word


@dataclass
class EncodeOutcome:
    word: object                      # models.Decimal32
    decoded: object                   # decoder.Decimal32Result
    notes: List[str]


def encode_decimal_text(text: str, mode: str) -> EncodeOutcome:
    """Decimal text -> decimal32 word (rounded with `mode` if needed)."""
    t = (text or "").strip()
    if not t:
        raise ValueError("Please enter a number.")
    try:
        d = Decimal(t)
    except InvalidOperation:
        raise ValueError(f"'{t}' is not a valid decimal number.") from None

    notes: List[str] = []
    if d.is_nan():
        if d.as_tuple().digits:
            notes.append("NaN payload is not preserved by the encoder (payload set to 0).")
        notes.append("Signaling NaN." if d.is_snan() else "Quiet NaN.")
        word = _encode_decimal(d)
    elif d.is_infinite():
        notes.append("Infinity: combination field = 11110.")
        word = _encode_decimal(d)
    else:
        tup = d.as_tuple()
        n = int("".join(map(str, tup.digits)) or "0")
        rounded = round_to_decimal32(tup.sign, n, tup.exponent, mode)
        notes.extend(rounded.notes)
        word = _encode_decimal(_to_python_decimal(rounded))
    return EncodeOutcome(word, _Core.decoder.decode_decimal32(word.binary), notes)


# ---------------------------------------------------------------------------
# arithmetic  (the maths lives in subtraction.py / division.py, not here)
# ---------------------------------------------------------------------------
# CONTRACT for the project's functions
#
#   subtraction.py :  def subtract(a, b, rounding): ...
#   division.py    :  def divide(a, b, rounding): ...
#
#   a, b      8-digit hex strings of decimal32 words, e.g. "22500001"
#             (decoder.to_operand(a) gives (sign, coefficient, exponent) for
#              finite values; special values must be handled by the function)
#   rounding  "even" | "chop" | "up" | "down"
#             (ties-to-even | chopping | round-up | round-down)
#
#   return    (result, steps)
#             result : a models.Decimal32, or an 8-digit hex / 32-bit binary string
#             steps  : list of str (one block each) or (title, [lines]) tuples
#             (a bare `result` with no steps is accepted too)
#
# Until those functions exist, the placeholders below are used and the UI
# shows a "not implemented yet" message.
def subtract(a: str, b: str, rounding: str):
    """PLACEHOLDER - replace by `subtract` in subtraction.py."""
    raise NotImplementedError("subtract() is not implemented yet in subtraction.py")


def divide(a: str, b: str, rounding: str):
    """PLACEHOLDER - replace by `divide` in division.py."""
    raise NotImplementedError("divide() is not implemented yet in division.py")


def _resolve(module_name: str, func_name: str, placeholder):
    """Use func_name from <project>/module_name.py if it exists, else the placeholder."""
    try:
        full = f"{_Core.pkg}.{module_name}"
        mod = sys.modules.get(full)
        mod = importlib.reload(mod) if mod else importlib.import_module(full)  # pick up edits
        fn = getattr(mod, func_name, None)
        return fn if callable(fn) else placeholder
    except ImportError:
        return placeholder


Step = Tuple[str, List[str]]


@dataclass
class Operand:
    label: str
    kind: str          # finite | zero | inf | qnan | snan
    word_hex: str
    lines: List[str]


@dataclass
class ArithResult:
    steps: List[Step]
    word: object       # models.Decimal32
    decoded: object    # decoder.Decimal32Result


def parse_operand(label: str, text: str, fmt: str, mode: str) -> Operand:
    """Decimal text or IEEE hex/bits -> decimal32 word, plus explanatory lines."""
    lines: List[str] = []
    if fmt == "decimal":
        enc = encode_decimal_text(text, mode)
        res = enc.decoded
        lines.append(f"{label} entered as decimal : {text.strip()}")
        lines += [f"  {n}" for n in enc.notes if "no rounding needed" not in n]
        lines.append(f"  stored as decimal32       : 0x{res.hex}")
    else:
        res = _Core.decoder.decode_decimal32(text)
        lines.append(f"{label} entered as IEEE hex/bits : {text.strip()}")
        lines += [f"  {s}" for s in res.steps]
    lines.append(f"  binary : {res.binary}")
    if res.kind in ("finite", "zero"):
        lines.append(f"  {label} = (-1)^{res.sign} x {res.coefficient} x 10^{res.exponent} = {res.decimal}")
    else:
        lines.append(f"  {label} = {res.decimal}  ({res.kind})")
    return Operand(label, res.kind, res.hex, lines)


def _to_word(result):
    """Accept a Decimal32, or an 8-digit hex / 32-bit binary string."""
    if isinstance(result, str):
        bits = _Core.decoder._to_bits(result)
        return _encode_word_from_bits(bits)
    if hasattr(result, "binary"):
        return result
    raise TypeError("The arithmetic function must return a Decimal32 or a hex/binary string as its result.")


def _encode_word_from_bits(bits: str):
    return _Core.models.Decimal32(
        binary=bits, hexadecimal=format(int(bits, 2), "08X"), sign=bits[0],
        combination=bits[1:6], exponent_continuation=bits[6:12],
        coefficient_continuation=bits[12:])


def run_arithmetic(opname: str, a: Operand, b: Operand, mode: str) -> ArithResult:
    placeholder, module, func = OPERATIONS[opname]
    fn = _resolve(module, func, placeholder)
    out = fn(a.word_hex, b.word_hex, mode)
    result, raw_steps = (out if isinstance(out, tuple) and len(out) == 2 else (out, []))
    word = _to_word(result)
    steps: List[Step] = [("Decode the operands", a.lines + [""] + b.lines)]
    for i, st_ in enumerate(raw_steps or []):
        if isinstance(st_, tuple):
            steps.append((str(st_[0]), [str(x) for x in st_[1]]))
        else:
            steps.append((f"Step {i + 1}", str(st_).splitlines() or [""]))
    return ArithResult(steps, word, _Core.decoder.decode_decimal32(word.binary))


OPERATIONS = {
    "Subtraction  (A − B)": (subtract, "subtraction", "subtract"),
    "Division  (A ÷ B)": (divide, "division", "divide"),
}


# ════════════════════════════════════════════════════════════════════════════
# 3. UI
# ════════════════════════════════════════════════════════════════════════════
_CSS = """
<style>
.block-container {padding-top: 2rem; max-width: 1100px;}
h1, h2, h3 {letter-spacing: -0.01em;}
div[data-testid="stCodeBlock"] pre {font-size: 0.95rem;}
.d32-hint {opacity: .7; font-size: .85rem;}
</style>
"""


def _field_table(word, res) -> None:
    coef = word.coefficient_continuation
    if res.kind == "inf":
        meaning = {"c": "11110 = Infinity", "e": "ignored (000000)", "k": "ignored (all 0)"}
    elif res.kind in ("qnan", "snan"):
        meaning = {"c": "11111 = NaN",
                   "e": "first bit 1 -> signaling" if res.kind == "snan" else "first bit 0 -> quiet",
                   "k": "NaN payload"}
    else:
        meaning = {"c": "2 exponent MSBs + leading digit",
                   "e": "low 6 bits of biased exponent",
                   "k": "digits 2-7 as two DPD declets"}
    st.table([
        {"Field": "Sign", "Bits": word.sign, "Meaning": "1 = negative" if word.sign == "1" else "0 = positive"},
        {"Field": "Combination (5)", "Bits": word.combination, "Meaning": meaning["c"]},
        {"Field": "Exponent continuation (6)", "Bits": word.exponent_continuation, "Meaning": meaning["e"]},
        {"Field": "Coefficient continuation (20)", "Bits": f"{coef[:10]} {coef[10:]}", "Meaning": meaning["k"]},
    ])


def _show_encoding(word, res) -> None:
    """Decimal / binary / hex / field breakdown of a decimal32 word."""
    st.caption("Decimal")
    st.code(res.decimal, language=None)
    if res.scientific != res.decimal:
        st.caption("Scientific")
        st.code(res.scientific, language=None)
    st.caption("Binary   (sign | combination | exponent continuation | coefficient continuation)")
    st.code(res.binary, language=None)
    st.caption("Binary   (32 bits in groups of 4)")
    st.code(" ".join(word.binary[i:i + 4] for i in range(0, 32, 4)), language=None)
    st.caption("Hexadecimal")
    st.code(f"0x{res.hex}", language=None)
    with st.expander("Field breakdown"):
        _field_table(word, res)


def _mode_select(key: str, label: str = "Rounding method") -> str:
    return MODES[st.selectbox(label, list(MODES), key=key)]


def _render_steps(steps: List[Step]) -> None:
    for i, (title, lines) in enumerate(steps, start=1):
        st.markdown(f"**{i}. {title}**")
        st.code("\n".join(lines), language=None)


# ---- page 1 ----------------------------------------------------------------
def page_conversion() -> None:
    st.header("1 · Decimal → Decimal32")
    st.write("Convert a decimal number to its IEEE 754 decimal single-precision "
             "(decimal32) encoding.")
    text = st.text_input("Decimal number", value="-123.456", key="conv_text",
                         help="Also accepts: Infinity, -Infinity, NaN, sNaN, 1.5E+10, 0E-101")
    st.markdown('<div class="d32-hint">Try: 0.1 · 1234567.8 · 9.999999E96 · 1E-101 · -0 · Infinity · NaN · sNaN</div>',
                unsafe_allow_html=True)
    mode = _mode_select("conv_mode", "Rounding method (used only if the number needs more than 7 digits)")
    try:
        out = encode_decimal_text(text, mode)
    except (ValueError, ArithmeticError) as exc:
        st.error(str(exc))
        return
    st.subheader("Result")
    _show_encoding(out.word, out.decoded)
    if out.notes:
        with st.expander("Notes (rounding / special cases)", expanded=True):
            st.code("\n".join(out.notes), language=None)
    with st.expander("How was it decoded back? (verification)"):
        st.code("\n".join(out.decoded.steps), language=None)


# ---- page 2 ----------------------------------------------------------------
_ROUND_NAMES = {
    "chopping": "Chopping (toward zero)",
    "round_up": "Round-up (toward +∞)",
    "round_down": "Round-down (toward −∞)",
    "ties_to_even": "Round to nearest, ties-to-even",
}


def page_rounding() -> None:
    st.header("2 · Rounding methods")
    st.write("Round a decimal or binary number to a chosen number of significant digits "
             "using all four methods.")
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
    cols = st.columns(4)
    for col, (key, value) in zip(cols, results.items()):
        col.caption(_ROUND_NAMES.get(key, key))
        col.code(value, language=None)
    st.caption(f"Input: {text.strip()}  ({base_label.lower()}) rounded to {n} significant digit(s).")


# ---- page 3 ----------------------------------------------------------------
def page_arithmetic() -> None:
    st.header("3 · Arithmetic (subtraction & division)")
    st.write("Operands can be decimal numbers or IEEE decimal32 hexadecimal words "
             "(8 hex digits, optionally 0x-prefixed; 32 binary digits also work).")
    opname = st.radio("Operation", list(OPERATIONS), horizontal=True, key="ar_op")
    mode = _mode_select("ar_mode")

    ca, cb = st.columns(2)
    inputs = []
    for col, label, default in ((ca, "A", "100"), (cb, "B", "3")):
        with col:
            st.markdown(f"**Operand {label}**")
            fmt = st.radio(f"Format of {label}", ["Decimal", "IEEE hexadecimal"], horizontal=True,
                           key=f"ar_fmt_{label}", label_visibility="collapsed")
            txt = st.text_input(f"Value of {label}", value=default, key=f"ar_val_{label}",
                                label_visibility="collapsed",
                                placeholder="e.g. 12.5   or   0x22500000")
            inputs.append((label, txt, "decimal" if fmt == "Decimal" else "hex"))

    try:
        a = parse_operand(*inputs[0], mode)
        b = parse_operand(*inputs[1], mode)
    except (ValueError, ArithmeticError) as exc:
        st.error(str(exc))
        return
    try:
        result = run_arithmetic(opname, a, b, mode)
    except NotImplementedError as exc:
        st.info(f"{exc}.  The operands were parsed correctly:")
        _render_steps([("Decode the operands", a.lines + [""] + b.lines)])
        return
    except Exception as exc:  # error inside the project's arithmetic code
        st.error(f"{type(exc).__name__}: {exc}")
        return

    st.subheader("Final result")
    _show_encoding(result.word, result.decoded)
    st.subheader("Step-by-step solution")
    _render_steps(result.steps)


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